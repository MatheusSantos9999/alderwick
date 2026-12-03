"""Populacao deterministica de 30 cidadaos com movimentacao A* entre cidade e interiores."""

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
from src.domain.npc.movement import (
    ACTIVITY_ROAM_RADIUS,
    INDOOR_WALK_SPEED,
    CitizenMotion,
    speed_for_archetype,
    update_single_motion,
)
from src.domain.npc.pathfinding import GridAStarPathfinder, TilePos, find_grid_path
from src.domain.time.clock import ClockTickReport, GameClock
from src.domain.world.interior_schema import InteriorMap
from src.domain.world.schema import BuildingSpec, CityMap

INDOOR_INTERACT_RADIUS_TILES: float = 2.35


@dataclass(frozen=True)
class VisibleCitizen:
    """DTO leve somente-leitura para renderizacao continua de NPCs na cidade ou interior."""

    npc_id: str
    name: str
    role: str
    activity_label: str
    tile: TilePos
    cloak_rgb: tuple[int, int, int]
    is_sleeping: bool
    x: float = -1.0
    y: float = -1.0

    @property
    def world_tile_x(self) -> float:
        """Retorna coordenada continua X em tiles (padrao centro do tile)."""
        return self.x if self.x >= 0.0 else self.tile[0] + 0.5

    @property
    def world_tile_y(self) -> float:
        """Retorna coordenada continua Y em tiles (padrao centro do tile)."""
        return self.y if self.y >= 0.0 else self.tile[1] + 0.5


class CitizenPopulation:
    """Coordena 30 cidadaos, agendas, caminhada A* continua e distribuicao em interiores."""

    def __init__(
        self,
        city: CityMap,
        rules: tuple[InteractionRule, ...],
        seed: int,
        clock: GameClock,
        blueprints: tuple[CitizenBlueprint, ...] = CITIZEN_BLUEPRINTS,
    ) -> None:
        """Constroi os 30 NpcDefinitions, pathfinder A* real e estado inicial de movimento."""
        self._city = city
        self._blueprints: dict[str, CitizenBlueprint] = {bp.npc_id: bp for bp in blueprints}
        self._building_ids: frozenset[str] = frozenset(b.building_id for b in city.buildings)
        self._defs = _bind_blueprints_to_city(city, blueprints)
        self._defs_by_id: dict[str, NpcDefinition] = {d.npc_id: d for d in self._defs}
        self._motion_rng = DeterministicRNG(seed).fork(9101, 0)
        self._init_manager_and_motion(rules, seed, clock)

    def _init_manager_and_motion(self, rules: tuple[InteractionRule, ...], seed: int, clock: GameClock) -> None:
        """Instancia NPCManager com A* e popula posicoes iniciais externas e internas."""
        pf = GridAStarPathfinder(self._city.collision)
        self._manager = NPCManager(self._city.poi_catalog, rules, DeterministicRNG(seed), self._defs, pathfinder=pf)
        self._manager.initialize(clock)
        self._outdoor_tiles: dict[str, TilePos] = {}
        self._outdoor_motion: dict[str, CitizenMotion] = {}
        self._indoor_buildings: dict[str, str] = {}
        self._indoor_motion: dict[str, dict[str, CitizenMotion]] = {}
        self._rebuild_placements(instant=True)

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

    def on_clock_event(self, clock: GameClock, report: ClockTickReport, instant: bool = True) -> None:
        """Atualiza agendas e recalcula posicoes (caminhando por A* quando instant=False)."""
        if self._manager.on_clock_event(clock, report):
            self._rebuild_placements(instant=instant)

    def step(self, dt: float, active_room: InteriorMap | None = None, paused_npc_id: str | None = None) -> None:
        """Avanca caminhada continua A* dos cidadaos ao ar livre e no interior ativo."""
        if dt <= 0.0:
            return
        self._step_outdoor_citizens(dt, paused_npc_id)
        if active_room is not None:
            self._step_indoor_citizens(active_room, dt, paused_npc_id)

    def building_of(self, npc_id: str) -> str | None:
        """Retorna building_id se o cidadao estiver dentro de um edificio agora, ou None."""
        return self._indoor_buildings.get(npc_id)

    def visible_in_exterior(self) -> tuple[VisibleCitizen, ...]:
        """Lista cidadaos ao ar livre em suas posicoes suaves atuais."""
        return tuple(self._make_visible_from_motion(nid, self._outdoor_motion[nid]) for nid in sorted(self._outdoor_tiles))

    def visible_in_interior(self, room: InteriorMap) -> tuple[VisibleCitizen, ...]:
        """Lista cidadaos dentro deste InteriorMap com suas posicoes continuas atuais."""
        motions = self._ensure_room_motions(room)
        return tuple(self._make_visible_from_motion(nid, motions[nid]) for nid in sorted(motions))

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

    def _step_outdoor_citizens(self, dt: float, paused_npc_id: str | None) -> None:
        """Avanca cada cidadao externo ao longo de patrulhas/passeios A* sem colisao."""
        occupied = {m.current_tile for m in self._outdoor_motion.values()}
        for nid in sorted(self._outdoor_tiles):
            if nid == paused_npc_id:
                continue
            motion = self._outdoor_motion[nid]
            st = self._manager.states[nid]
            radius = ACTIVITY_ROAM_RADIUS.get(st.activity_id, 4)
            blocked = occupied - {motion.current_tile}
            update_single_motion(self._city.collision, motion, dt, radius, blocked, self._motion_rng)
            self._outdoor_tiles[nid] = motion.current_tile

    def _step_indoor_citizens(self, room: InteriorMap, dt: float, paused_npc_id: str | None) -> None:
        """Movimenta suavemente clientes/visitantes acordados sem tirar mercadores do balcao."""
        motions = self._ensure_room_motions(room)
        base_blocked = {room.entry_spawn_tile, room.exit_tile, room.interact_tile}
        occupied = base_blocked | {m.current_tile for m in motions.values()}
        for nid, motion in sorted(motions.items()):
            if nid == paused_npc_id or self._is_stationary_indoor(nid, room.building_id):
                continue
            blocked = occupied - {motion.current_tile}
            update_single_motion(room.collision, motion, dt, 2, blocked, self._motion_rng, (3.2, 6.5))

    def _is_stationary_indoor(self, npc_id: str, building_id: str) -> bool:
        """Mantem cidadaos dormindo ou atendentes no posto principal estaveis e acessiveis."""
        st = self._manager.states[npc_id]
        if st.availability is Availability.SLEEPING:
            return True
        return self._defs_by_id[npc_id].work_ref == building_id

    def _ensure_room_motions(self, room: InteriorMap) -> dict[str, CitizenMotion]:
        """Garante slots de movimento sincronizados para os ocupantes atuais da sala."""
        inside = sorted(nid for nid, bid in self._indoor_buildings.items() if bid == room.building_id)
        existing = self._indoor_motion.get(room.building_id)
        if existing is not None and sorted(existing) == inside:
            return existing
        built = self._build_room_motions(room, inside)
        self._indoor_motion[room.building_id] = built
        return built

    def _build_room_motions(self, room: InteriorMap, inside: list[str]) -> dict[str, CitizenMotion]:
        """Distribui ocupantes da sala em ancoras livres criando seus estados de movimento."""
        if not inside:
            return {}
        ordered = self._prioritize_workers(inside, room.building_id)
        slots = _allocate_room_slots(room, len(ordered))
        return {
            nid: CitizenMotion(slots[i], slots[i][0] + 0.5, slots[i][1] + 0.5, INDOOR_WALK_SPEED, 2.0 + (i % 4))
            for i, nid in enumerate(ordered)
        }

    def _prioritize_workers(self, npc_ids: list[str], building_id: str) -> list[str]:
        """Coloca trabalhadores/donos do local primeiro para ocuparem atras do balcao/forja."""
        return sorted(npc_ids, key=lambda nid: (0 if self._defs_by_id[nid].work_ref == building_id else 1, nid))

    def _make_visible_from_motion(self, npc_id: str, motion: CitizenMotion) -> VisibleCitizen:
        """Converte estado de dominio e posicao continua em DTO imutavel de renderizacao."""
        bp, st = self._blueprints[npc_id], self._manager.states[npc_id]
        act_lbl = ACTIVITY_LABELS_PT.get(st.activity_id, st.activity_id)
        sleeping = st.availability is Availability.SLEEPING
        return VisibleCitizen(npc_id, bp.name, bp.role, act_lbl, motion.current_tile, bp.cloak_rgb, sleeping, motion.x, motion.y)

    def _rebuild_placements(self, instant: bool) -> None:
        """Separa cidadaos internos/externos preservando caminhada suave quando instant=False."""
        prev_motion = dict(self._outdoor_motion)
        self._outdoor_tiles.clear()
        self._outdoor_motion.clear()
        self._indoor_buildings.clear()
        self._indoor_motion.clear()
        used: set[TilePos] = set()
        for npc_id, st in sorted(self._manager.states.items()):
            self._assign_citizen_placement(npc_id, st, used, prev_motion, instant)

    def _assign_citizen_placement(
        self,
        npc_id: str,
        st: BehaviorState,
        used: set[TilePos],
        prev_motion: dict[str, CitizenMotion],
        instant: bool,
    ) -> None:
        """Atribui um cidadao a um edificio interno ou a um tile/trajeto externo caminhavel."""
        bid = _extract_building_id(st.poi_id, self._building_ids)
        if bid is not None and st.activity_id in INDOOR_ACTIVITIES:
            self._indoor_buildings[npc_id] = bid
            return
        goal = _find_free_city_tile(self._city, st.tile, used)
        self._outdoor_tiles[npc_id] = goal
        self._outdoor_motion[npc_id] = self._sync_outdoor_motion(npc_id, goal, prev_motion.get(npc_id), instant)

    def _sync_outdoor_motion(
        self,
        npc_id: str,
        goal: TilePos,
        prev: CitizenMotion | None,
        instant: bool,
    ) -> CitizenMotion:
        """Cria novo CitizenMotion ou traca caminho A* a partir da posicao atual."""
        speed = speed_for_archetype(self._blueprints[npc_id].archetype)
        if prev is None or instant:
            wait = 0.6 + (self._blueprints[npc_id].numeric_id % 7) * 0.45
            return CitizenMotion(goal, goal[0] + 0.5, goal[1] + 0.5, speed, wait)
        path = find_grid_path(self._city.collision, prev.current_tile, goal, max_nodes=2400)
        if path:
            return CitizenMotion(goal, prev.x, prev.y, speed, 1.5, list(path))
        return CitizenMotion(goal, goal[0] + 0.5, goal[1] + 0.5, speed, 1.5)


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


def _find_free_city_tile(city: CityMap, origin: TilePos, used: set[TilePos]) -> TilePos:
    """Encontra tile caminhavel livre com respiro de 2 tiles (fallback para adjacente)."""
    picked = _bfs_city_slot(city, origin, used, min_sep=2) or _bfs_city_slot(city, origin, used, min_sep=1)
    chosen = picked if picked is not None else origin
    used.add(chosen)
    return chosen


def _bfs_city_slot(city: CityMap, origin: TilePos, used: set[TilePos], min_sep: int) -> TilePos | None:
    """Busca primeiro tile caminhavel respeitando distancia minima de outros NPCs."""
    w, h = city.params.width, city.params.height
    queue, seen = deque([origin]), {origin}
    while queue:
        tx, ty = queue.popleft()
        if 0 <= tx < w and 0 <= ty < h and city.collision[ty][tx] == 0 and _far_enough((tx, ty), used, min_sep):
            return (tx, ty)
        _enqueue_neighbors(tx, ty, w, h, seen, queue)
    return None


def _far_enough(pt: TilePos, used: set[TilePos], min_sep: int) -> bool:
    """Verifica se pt mantem distancia de Chebyshev >= min_sep dos tiles ocupados."""
    return all(max(abs(pt[0] - ux), abs(pt[1] - uy)) >= min_sep for ux, uy in used)


def _enqueue_neighbors(tx: int, ty: int, w: int, h: int, seen: set[TilePos], queue: deque[TilePos]) -> None:
    """Adiciona vizinhos ortogonais e diagonais ordenados na busca por espaco livre."""
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        nx, ny = tx + dx, ty + dy
        if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and len(seen) < 64:
            seen.add((nx, ny))
            queue.append((nx, ny))


def _allocate_room_slots(room: InteriorMap, count: int) -> list[TilePos]:
    """Distribui NPCs nas ancoras (reservando interact_tile e porta livres para o jogador)."""
    ordered_anchors = list(room.npc_anchors[1:])
    slots: list[TilePos] = []
    forbidden = {room.entry_spawn_tile, room.exit_tile, room.interact_tile}
    for pt in ordered_anchors:
        if pt not in forbidden and pt not in slots and room.collision[pt[1]][pt[0]] == 0:
            slots.append(pt)
    if len(slots) < count:
        _fill_extra_room_tiles(room, slots, forbidden, count)
    return slots[:count]


def _fill_extra_room_tiles(room: InteriorMap, slots: list[TilePos], forbidden: set[TilePos], count: int) -> None:
    """Preenche vagas extras com espacamento natural sem colar todos na parede norte."""
    for min_sep in (2, 1):
        for ty in range(3, room.height - 2):
            for tx in range(1, room.width - 1):
                if len(slots) >= count:
                    return
                pt = (tx, ty)
                if room.collision[ty][tx] == 0 and pt not in forbidden and _far_enough(pt, set(slots), min_sep):
                    slots.append(pt)


def _closest_visible(pool: tuple[VisibleCitizen, ...], ptx: float, pty: float, radius: float) -> VisibleCitizen | None:
    """Seleciona cidadao visivel mais proximo usando coordenadas continuas em tiles."""
    best: VisibleCitizen | None = None
    best_dist = radius + 1e-6
    for cit in pool:
        d = math.hypot(ptx - cit.world_tile_x, pty - cit.world_tile_y)
        if d < best_dist:
            best, best_dist = cit, d
    return best
