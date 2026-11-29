"""Populacao deterministica de 30 cidadaos sincronizados entre cidade e interiores."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

from config.citizens import (
    ACTIVITY_LABELS_PT,
    CITIZEN_BLUEPRINTS,
    CITIZEN_INTERACT_RADIUS_TILES,
    INDOOR_ACTIVITIES,
    CitizenBlueprint,
)
from config.npc import Availability
from config.world import TILE_SIZE
from src.core.rng import DeterministicRNG
from src.domain.npc.citizen_schedules import schedule_for_archetype
from src.domain.npc.manager import NPCManager
from src.domain.npc.models import BehaviorState, InteractionRule, NpcDefinition, SocialEvent
from src.domain.time.clock import ClockTickReport, GameClock
from src.domain.world.interior_schema import InteriorMap
from src.domain.world.schema import BuildingSpec, CityMap

INDOOR_INTERACT_RADIUS_TILES: float = 2.35


@dataclass(frozen=True)
class VisibleCitizen:
    """DTO leve somente-leitura para renderizacao de NPCs em exteriores ou interiores."""

    npc_id: str
    name: str
    role: str
    activity_label: str
    tile: tuple[int, int]
    cloak_rgb: tuple[int, int, int]
    is_sleeping: bool


class CitizenPopulation:
    """Envolve NPCManager atribuindo casas, locais de trabalho, espalhamento e presenca interna."""

    def __init__(
        self,
        city: CityMap,
        rules: tuple[InteractionRule, ...],
        seed: int,
        clock: GameClock,
        blueprints: tuple[CitizenBlueprint, ...] = CITIZEN_BLUEPRINTS,
    ) -> None:
        """Constroi os 30 NpcDefinitions ligados aos edificios do mapa e inicializa rotinas."""
        self._city = city
        self._blueprints: dict[str, CitizenBlueprint] = {bp.npc_id: bp for bp in blueprints}
        self._building_ids: frozenset[str] = frozenset(b.building_id for b in city.buildings)
        self._defs = _bind_blueprints_to_city(city, blueprints)
        self._manager = NPCManager(city.poi_catalog, rules, DeterministicRNG(seed), self._defs)
        self._manager.initialize(clock)
        self._outdoor_tiles: dict[str, tuple[int, int]] = {}
        self._indoor_buildings: dict[str, str] = {}
        self._rebuild_placements()

    @property
    def blueprints(self) -> dict[str, CitizenBlueprint]:
        """Retorna mapa npc_id -> CitizenBlueprint com personalidade, cor e falas."""
        return self._blueprints

    @property
    def states(self) -> dict[str, BehaviorState]:
        """Expoe estados comportamentais atuais de todos os 30 cidadaos."""
        return self._manager.states

    @property
    def last_social_events(self) -> tuple[SocialEvent, ...]:
        """Expoe eventos sociais (CHAT, TRADE, TOAST, GUARD_CHECK) da ultima avaliacao."""
        return self._manager.last_social_events

    def on_clock_event(self, clock: GameClock, report: ClockTickReport) -> None:
        """Atualiza agendas no NPCManager e recalcula posicoes externas/internas quando mudam."""
        if self._manager.on_clock_event(clock, report):
            self._rebuild_placements()

    def building_of(self, npc_id: str) -> str | None:
        """Retorna building_id se o cidadao estiver dentro de um edificio agora, ou None."""
        return self._indoor_buildings.get(npc_id)

    def visible_in_exterior(self) -> tuple[VisibleCitizen, ...]:
        """Lista cidadaos atualmente ao ar livre em tiles distintos sem sobreposicao."""
        out: list[VisibleCitizen] = []
        for npc_id, tile in sorted(self._outdoor_tiles.items()):
            out.append(self._make_visible(npc_id, tile))
        return tuple(out)

    def visible_in_interior(self, room: InteriorMap) -> tuple[VisibleCitizen, ...]:
        """Lista cidadaos atualmente dentro deste InteriorMap distribuidos em ancoras livres."""
        inside = sorted(nid for nid, bid in self._indoor_buildings.items() if bid == room.building_id)
        if not inside:
            return ()
        ordered = self._prioritize_workers(inside, room.building_id)
        slots = _allocate_room_slots(room, len(ordered))
        return tuple(self._make_visible(nid, slots[i]) for i, nid in enumerate(ordered))

    def find_nearby_citizen(
        self,
        player_x: float,
        player_y: float,
        active_room: InteriorMap | None,
        tile_size: float = float(TILE_SIZE),
    ) -> tuple[CitizenBlueprint, BehaviorState, VisibleCitizen] | None:
        """Retorna o cidadao mais proximo dentro do raio de conversa (na rua ou interior)."""
        pool = self.visible_in_interior(active_room) if active_room is not None else self.visible_in_exterior()
        radius = INDOOR_INTERACT_RADIUS_TILES if active_room is not None else CITIZEN_INTERACT_RADIUS_TILES
        best = _closest_visible(pool, player_x / tile_size, player_y / tile_size, radius)
        if best is None:
            return None
        return (self._blueprints[best.npc_id], self._manager.states[best.npc_id], best)

    def _prioritize_workers(self, npc_ids: list[str], building_id: str) -> list[str]:
        """Coloca trabalhadores/donos do local primeiro para ocuparem atras do balcao/forja."""
        defs_by_id = {d.npc_id: d for d in self._defs}
        return sorted(npc_ids, key=lambda nid: (0 if defs_by_id[nid].work_ref == building_id else 1, nid))

    def _make_visible(self, npc_id: str, tile: tuple[int, int]) -> VisibleCitizen:
        """Converte estado de dominio + ficha do cidadao em DTO leve de renderizacao."""
        bp, st = self._blueprints[npc_id], self._manager.states[npc_id]
        act_lbl = ACTIVITY_LABELS_PT.get(st.activity_id, st.activity_id)
        return VisibleCitizen(npc_id, bp.name, bp.role, act_lbl, tile, bp.cloak_rgb, st.availability is Availability.SLEEPING)

    def _rebuild_placements(self) -> None:
        """Separa cidadaos internos (por building_id) e espalha cidadaos externos sem colisoes."""
        self._outdoor_tiles.clear()
        self._indoor_buildings.clear()
        used: set[tuple[int, int]] = set()
        for npc_id, st in sorted(self._manager.states.items()):
            bid = _extract_building_id(st.poi_id, self._building_ids)
            if bid is not None and st.activity_id in INDOOR_ACTIVITIES:
                self._indoor_buildings[npc_id] = bid
            else:
                self._outdoor_tiles[npc_id] = _find_free_city_tile(self._city, st.tile, used)


def _bind_blueprints_to_city(city: CityMap, blueprints: tuple[CitizenBlueprint, ...]) -> tuple[NpcDefinition, ...]:
    """Vincula deterministicamente casas e locais de trabalho reais do CityMap aos 30 cidadaos."""
    by_kind: dict[str, list[BuildingSpec]] = {}
    for b in sorted(city.buildings, key=lambda x: x.building_id):
        by_kind.setdefault(b.kind, []).append(b)
    houses = by_kind.get("HOUSE", []) or list(city.buildings)
    counts: dict[str, int] = {}
    return tuple(_make_definition(bp, idx, houses, by_kind, counts) for idx, bp in enumerate(blueprints))


def _make_definition(
    bp: CitizenBlueprint,
    idx: int,
    houses: list[BuildingSpec],
    by_kind: dict[str, list[BuildingSpec]],
    counts: dict[str, int],
) -> NpcDefinition:
    """Cria um NpcDefinition vinculando casa propria e edificio ou posto de trabalho."""
    home_id = houses[idx % len(houses)].building_id
    k_idx = counts.get(bp.work_kind or "", 0)
    if bp.work_kind:
        counts[bp.work_kind] = k_idx + 1
    work_ref = _resolve_work_binding(bp.work_kind, k_idx, by_kind)
    reg, spec = schedule_for_archetype(bp.archetype)
    return NpcDefinition(bp.npc_id, bp.numeric_id, bp.tags, home_id, work_ref, reg, spec)


def _resolve_work_binding(work_kind: str | None, idx: int, by_kind: dict[str, list[BuildingSpec]]) -> str | None:
    """Resolve work_kind em building_id concreto ou mantem ref publica (ex.: GATE_POST:0)."""
    if work_kind is None:
        return None
    if ":" in work_kind:
        return work_kind
    pool = by_kind.get(work_kind, [])
    return pool[idx % len(pool)].building_id if pool else work_kind


def _extract_building_id(poi_id: str, building_ids: frozenset[str]) -> str | None:
    """Extrai building_id canonico de poi_id ('bldg_01' ou 'bldg_01_slot_0')."""
    if poi_id in building_ids:
        return poi_id
    base = poi_id.split("_slot_", 1)[0]
    return base if base in building_ids else None


def _find_free_city_tile(city: CityMap, origin: tuple[int, int], used: set[tuple[int, int]]) -> tuple[int, int]:
    """Encontra tile caminhavel livre com respiro de 2 tiles (fallback para adjacente)."""
    w, h = city.params.width, city.params.height
    picked = _bfs_city_slot(city, origin, used, min_sep=2) or _bfs_city_slot(city, origin, used, min_sep=1)
    chosen = picked if picked is not None else origin
    used.add(chosen)
    return chosen


def _bfs_city_slot(
    city: CityMap,
    origin: tuple[int, int],
    used: set[tuple[int, int]],
    min_sep: int,
) -> tuple[int, int] | None:
    """Busca primeiro tile caminhavel respeitando distancia minima de outros NPCs."""
    w, h = city.params.width, city.params.height
    queue, seen = deque([origin]), {origin}
    while queue:
        tx, ty = queue.popleft()
        if 0 <= tx < w and 0 <= ty < h and city.collision[ty][tx] == 0 and _far_enough((tx, ty), used, min_sep):
            return (tx, ty)
        _enqueue_neighbors(tx, ty, w, h, seen, queue)
    return None


def _far_enough(pt: tuple[int, int], used: set[tuple[int, int]], min_sep: int) -> bool:
    """Verifica se pt mantem distancia de Chebyshev >= min_sep dos tiles ocupados."""
    return all(max(abs(pt[0] - ux), abs(pt[1] - uy)) >= min_sep for ux, uy in used)


def _enqueue_neighbors(tx: int, ty: int, w: int, h: int, seen: set[tuple[int, int]], queue: deque[tuple[int, int]]) -> None:
    """Adiciona vizinhos ortogonais e diagonais ordenados na busca por espaco livre."""
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        nx, ny = tx + dx, ty + dy
        if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and len(seen) < 64:
            seen.add((nx, ny))
            queue.append((nx, ny))


def _allocate_room_slots(room: InteriorMap, count: int) -> list[tuple[int, int]]:
    """Distribui NPCs nas ancoras (reservando interact_tile e porta livres para o jogador)."""
    ordered_anchors = list(room.npc_anchors[1:])
    slots: list[tuple[int, int]] = []
    forbidden = {room.entry_spawn_tile, room.exit_tile, room.interact_tile}
    for pt in ordered_anchors:
        if pt not in forbidden and pt not in slots and room.collision[pt[1]][pt[0]] == 0:
            slots.append(pt)
    if len(slots) < count:
        _fill_extra_room_tiles(room, slots, forbidden, count)
    return slots[:count]


def _fill_extra_room_tiles(room: InteriorMap, slots: list[tuple[int, int]], forbidden: set[tuple[int, int]], count: int) -> None:
    """Preenche vagas extras com espacamento natural sem colar todos na parede norte."""
    for min_sep in (2, 1):
        for ty in range(3, room.height - 2):
            for tx in range(1, room.width - 1):
                if len(slots) >= count:
                    return
                pt = (tx, ty)
                if room.collision[ty][tx] == 0 and pt not in forbidden and _far_enough(pt, set(slots), min_sep):
                    slots.append(pt)


def _closest_visible(
    pool: tuple[VisibleCitizen, ...],
    ptx: float,
    pty: float,
    radius: float,
) -> VisibleCitizen | None:
    """Seleciona cidadao visivel mais proximo dentro do raio de interacao em tiles."""
    best: VisibleCitizen | None = None
    best_dist = radius + 1e-6
    for cit in pool:
        d = math.hypot(ptx - (cit.tile[0] + 0.5), pty - (cit.tile[1] + 0.5))
        if d < best_dist:
            best, best_dist = cit, d
    return best
