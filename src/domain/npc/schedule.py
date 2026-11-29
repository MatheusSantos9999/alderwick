"""Resolucao pura e deterministica de LocationRef, opening_hours e agendas de NPCs."""

from __future__ import annotations

from config.city import NS_NPC
from config.npc import RECENT_MEMORY_LIMIT, Availability, InteractionPolicy
from config.time import TimePhase
from src.core.rng import DeterministicRNG
from src.domain.npc.models import BehaviorState, NpcDefinition, ScheduleEntry
from src.domain.time.clock import GameClock
from src.domain.world.schema import BuildingPoi, PoiCatalog, PublicPoi

PHASE_ORDER: dict[str, int] = {p.value: idx for idx, p in enumerate(TimePhase)}


class PoiIndex:
    """Indice deterministico sobre poi.json para resolucao rapida de LocationRefs."""

    def __init__(self, catalog: PoiCatalog) -> None:
        """Indexa edificios por tipo/id e POIs publicos por ref_type em ordem estavel."""
        self._catalog = catalog
        self._by_building_id: dict[str, BuildingPoi] = {b.building_id: b for b in catalog.buildings}
        self._by_building_kind: dict[str, tuple[BuildingPoi, ...]] = _group_buildings(catalog.buildings)
        self._by_public_ref: dict[str, tuple[PublicPoi, ...]] = _group_public(catalog.public_pois)

    def resolve_candidates(
        self,
        ref: str,
        npc_def: NpcDefinition,
        phase: str,
    ) -> list[tuple[str, tuple[int, int]]]:
        """Resolve um LocationRef simbolico em pares (poi_id, tile) respeitando horarios.

        Args:
            ref: Referencia simbolica (HOME, WORKPLACE, PLAZA, TAVERN, GATE_POST:0...).
            npc_def: Definicao do NPC solicitante.
            phase: Fase atual do relogio para validar opening_hours.

        Returns:
            Lista ordenada de candidatos (poi_id, (tx, ty)).
        """
        if ref == "HOME":
            return self._resolve_assigned_building(npc_def.home_ref, is_home=True, phase=phase)
        if ref == "WORKPLACE" and npc_def.work_ref:
            return self._resolve_work_ref(npc_def.work_ref, phase)
        if ref == "TAVERN":
            return self._resolve_building_kind("TAVERN_INN", phase, check_hours=True)
        if ref.startswith("BUILDING:"):
            return self._resolve_building_kind(ref.split(":", 1)[1], phase, check_hours=True)
        return [(p.poi_id, p.tile) for p in self._by_public_ref.get(ref, ())]

    def fallback_spot(self) -> tuple[str, tuple[int, int]]:
        """Retorna POI publico garantido (PLAZA) como fallback quando local esta fechado."""
        plaza = self._by_public_ref.get("PLAZA", ())
        if plaza:
            return (plaza[0].poi_id, plaza[0].tile)
        first = self._catalog.public_pois[0]
        return (first.poi_id, first.tile)

    def _resolve_work_ref(self, work_ref: str, phase: str) -> list[tuple[str, tuple[int, int]]]:
        """Resolve referencia de trabalho (posto de guarda ou edificio de trabalho)."""
        if work_ref in self._by_public_ref:
            return [(p.poi_id, p.tile) for p in self._by_public_ref[work_ref]]
        return self._resolve_assigned_building(work_ref, is_home=False, phase=phase)

    def _resolve_assigned_building(self, ref: str, is_home: bool, phase: str) -> list[tuple[str, tuple[int, int]]]:
        """Resolve edificio proprio/trabalho ignorando restricao de visitante externo."""
        if ref in self._by_building_id:
            b = self._by_building_id[ref]
            slots = b.home_slots if is_home and b.home_slots else (b.work_slots or (b.door_tile,))
            return [(f"{b.building_id}_slot_{i}", xy) for i, xy in enumerate(slots)]
        kind = ref.split(":", 1)[1] if ":" in ref else ref
        return self._resolve_building_kind(kind, phase, check_hours=False)

    def _resolve_building_kind(self, kind: str, phase: str, check_hours: bool) -> list[tuple[str, tuple[int, int]]]:
        """Lista edificios de um tipo respeitando opening_hours quando aplicavel."""
        out: list[tuple[str, tuple[int, int]]] = []
        for b in self._by_building_kind.get(kind, ()):
            if check_hours and phase not in b.opening_hours:
                continue
            slot = b.work_slots[0] if b.work_slots else b.door_tile
            out.append((b.building_id, slot))
        return out


class ScheduleResolver:
    """Resolve deterministicamente o BehaviorState de um NPC com memoria limitada."""

    @staticmethod
    def select_entry(
        npc_def: NpcDefinition,
        clock: GameClock,
        world_flags: frozenset[str],
    ) -> tuple[ScheduleEntry | None, str]:
        """Retorna a entrada ativa e a origem (REGULAR/SPECIAL) sem sortear destino."""
        return _select_schedule_entry(npc_def, clock, world_flags)

    @staticmethod
    def resolve(
        npc_def: NpcDefinition,
        clock: GameClock,
        world_flags: frozenset[str],
        poi_index: PoiIndex,
        recent_memory: tuple[str, ...],
        root_rng: DeterministicRNG,
    ) -> BehaviorState:
        """Funcao pura deterministica que avalia agendas especiais, regular e horarios.

        Args:
            npc_def: Definicao declarativa do NPC.
            clock: Relogio de dominio atual.
            world_flags: Flags ativas do mundo (ex.: CHUVA, FESTIVAL, ALERTA).
            poi_index: Indice de POIs carregado de poi.json.
            recent_memory: Historico curto dos ultimos POIs visitados pelo NPC.
            root_rng: PRNG raiz (usa fork isolado por NPC/dia/fase).

        Returns:
            BehaviorState completo pronto para o BehaviorController.
        """
        entry, source = _select_schedule_entry(npc_def, clock, world_flags)
        if entry is None:
            poi_id, tile = poi_index.fallback_spot()
            return BehaviorState(npc_def.npc_id, "PLAZA", poi_id, tile, "IDLE", Availability.FREE, InteractionPolicy.ANY, "FALLBACK")
        ref, poi_id, tile = _pick_destination(npc_def, entry, clock, poi_index, recent_memory, root_rng)
        return BehaviorState(npc_def.npc_id, ref, poi_id, tile, entry.activity_id, entry.availability, entry.interaction_policy, source)


def _select_schedule_entry(
    npc_def: NpcDefinition,
    clock: GameClock,
    world_flags: frozenset[str],
) -> tuple[ScheduleEntry | None, str]:
    """Avalia agendas especiais ordenadas por prioridade antes da agenda regular."""
    phase, minute, day = clock.phase.value, clock.integer_minute, clock.day_index
    specials = sorted(npc_def.special_schedules, key=lambda s: (-s.priority, s.schedule_id))
    for spec in specials:
        if not spec.is_eligible(world_flags, day):
            continue
        found = _first_matching_entry(spec.entries, phase, minute)
        if found is not None:
            return (found, f"SPECIAL:{spec.schedule_id}")
    return (_first_matching_entry(npc_def.regular_schedule, phase, minute), "REGULAR")


def _first_matching_entry(entries: tuple[ScheduleEntry, ...], phase: str, minute: int) -> ScheduleEntry | None:
    """Retorna a primeira entrada cuja fase/horario casa com o relogio."""
    for entry in entries:
        if entry.matches(phase, minute):
            return entry
    return None


def _pick_destination(
    npc_def: NpcDefinition,
    entry: ScheduleEntry,
    clock: GameClock,
    poi_index: PoiIndex,
    recent_memory: tuple[str, ...],
    root_rng: DeterministicRNG,
) -> tuple[str, str, tuple[int, int]]:
    """Seleciona destino entre candidatos filtrando repeticoes na memoria limitada."""
    cands = [(r, pid, xy) for r in entry.location_refs for pid, xy in poi_index.resolve_candidates(r, npc_def, clock.phase.value)]
    if not cands:
        return ("PLAZA", *poi_index.fallback_spot())
    recent = recent_memory[-RECENT_MEMORY_LIMIT:]
    pool = [c for c in cands if c[1] not in recent] or cands
    fork_idx = npc_def.numeric_id * 1009 + clock.day_index * 17 + PHASE_ORDER.get(clock.phase.value, 0)
    return root_rng.fork(NS_NPC, fork_idx).choice(pool)


def _group_buildings(items: tuple[BuildingPoi, ...]) -> dict[str, tuple[BuildingPoi, ...]]:
    """Agrupa BuildingPoi por kind mantendo ordem canonica por building_id."""
    buckets: dict[str, list[BuildingPoi]] = {}
    for b in items:
        buckets.setdefault(b.kind, []).append(b)
    return {k: tuple(v) for k, v in sorted(buckets.items())}


def _group_public(items: tuple[PublicPoi, ...]) -> dict[str, tuple[PublicPoi, ...]]:
    """Agrupa PublicPoi por ref_type mantendo ordem canonica por poi_id."""
    buckets: dict[str, list[PublicPoi]] = {}
    for p in items:
        buckets.setdefault(p.ref_type, []).append(p)
    return {k: tuple(v) for k, v in sorted(buckets.items())}
