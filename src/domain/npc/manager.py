"""Orquestrador vazio-seguro (NPCManager), ScheduleSystem e carregadores JSON."""

from __future__ import annotations

import json
import pathlib
from typing import Any

from config.npc import RECENT_MEMORY_LIMIT, Availability, InteractionPolicy
from src.core.rng import DeterministicRNG
from src.domain.npc.controller import (
    BehaviorController,
    NullPathfinder,
    Pathfinder,
    SimpleBehaviorController,
)
from src.domain.npc.models import (
    BehaviorState,
    InteractionRule,
    NpcDefinition,
    ScheduleEntry,
    SocialEvent,
    SpecialSchedule,
)
from src.domain.npc.schedule import PoiIndex, ScheduleResolver
from src.domain.npc.social import SocialSystem
from src.domain.time.clock import ClockTickReport, GameClock
from src.domain.world.schema import PoiCatalog


class ScheduleSystem:
    """Mantem memoria curta por NPC e delega resolucao pura ao ScheduleResolver."""

    def __init__(self, poi_index: PoiIndex, root_rng: DeterministicRNG) -> None:
        """Inicializa sistema de agenda com indice de POIs e PRNG deterministico."""
        self._poi_index = poi_index
        self._root_rng = root_rng
        self._memory: dict[str, list[str]] = {}

    def resolve_for(
        self,
        npc_def: NpcDefinition,
        clock: GameClock,
        world_flags: frozenset[str],
    ) -> BehaviorState:
        """Resolve estado do NPC atualizando sua memoria limitada de POIs recentes."""
        hist = tuple(self._memory.get(npc_def.npc_id, ()))
        state = ScheduleResolver.resolve(npc_def, clock, world_flags, self._poi_index, hist, self._root_rng)
        buf = self._memory.setdefault(npc_def.npc_id, [])
        if not buf or buf[-1] != state.poi_id:
            buf.append(state.poi_id)
            del buf[:-RECENT_MEMORY_LIMIT]
        return state


class NPCManager:
    """Coordena NPCs por evento de relogio funcionando perfeitamente com zero NPCs."""

    def __init__(
        self,
        poi_catalog: PoiCatalog,
        rules: tuple[InteractionRule, ...],
        root_rng: DeterministicRNG,
        npc_defs: tuple[NpcDefinition, ...] = (),
        controller: BehaviorController | None = None,
        pathfinder: Pathfinder | None = None,
    ) -> None:
        """Inicializa gerente vazio-seguro separando agenda, comportamento e social."""
        self._defs: dict[str, NpcDefinition] = {d.npc_id: d for d in sorted(npc_defs, key=lambda n: n.npc_id)}
        self._schedule = ScheduleSystem(PoiIndex(poi_catalog), root_rng)
        self._social = SocialSystem(rules)
        self._controller = controller or SimpleBehaviorController()
        self._pathfinder = pathfinder or NullPathfinder()
        self._states: dict[str, BehaviorState] = {}
        self._active_keys: dict[str, tuple[int, str, str, ScheduleEntry | None]] = {}
        self._last_flags: frozenset[str] = frozenset()
        self._last_social_events: tuple[SocialEvent, ...] = ()

    @property
    def states(self) -> dict[str, BehaviorState]:
        """Retorna mapa atual npc_id -> BehaviorState (vazio quando ha 0 NPCs)."""
        return dict(self._states)

    @property
    def last_social_events(self) -> tuple[SocialEvent, ...]:
        """Retorna eventos sociais emitidos na ultima avaliacao."""
        return self._last_social_events

    def initialize(self, clock: GameClock, world_flags: frozenset[str] = frozenset()) -> list[dict[str, Any]]:
        """Posiciona todos os NPCs carregados para o horario inicial do relogio."""
        if not self._defs:
            return []
        self._last_flags = world_flags
        return self._refresh_all(clock, world_flags)

    def on_clock_event(
        self,
        clock: GameClock,
        report: ClockTickReport,
        world_flags: frozenset[str] = frozenset(),
    ) -> list[dict[str, Any]]:
        """Reavalia agendas quando minuto, fase, dia ou flags mudam sem trocar destino igual."""
        flags_changed = world_flags != self._last_flags
        if not self._defs or (not report.phase_changed and not report.minute_changed and not report.day_changed and not flags_changed):
            return []
        self._last_flags = world_flags
        events = self._refresh_all(clock, world_flags)
        social = self._social.evaluate(clock, self._defs, self._states)
        self._last_social_events = social
        return events + [ev.to_event_dict() for ev in social]

    def _refresh_all(self, clock: GameClock, world_flags: frozenset[str]) -> list[dict[str, Any]]:
        """Reavalia agendas em ordem deterministica preservando destino se a agenda nao mudou."""
        out: list[dict[str, Any]] = []
        for npc_id, npc_def in self._defs.items():
            ev = self._maybe_refresh_npc(npc_id, npc_def, clock, world_flags)
            if ev is not None:
                out.append(ev)
        return out

    def _maybe_refresh_npc(
        self,
        npc_id: str,
        npc_def: NpcDefinition,
        clock: GameClock,
        world_flags: frozenset[str],
    ) -> dict[str, Any] | None:
        """Reavalia um NPC somente quando (dia, fase, origem, entrada) mudar."""
        entry, source = ScheduleResolver.select_entry(npc_def, clock, world_flags)
        key = (clock.day_index, clock.phase.value, source, entry)
        if npc_id in self._states and self._active_keys.get(npc_id) == key:
            return None
        self._active_keys[npc_id] = key
        return self._refresh_single(npc_id, npc_def, clock, world_flags)

    def _refresh_single(
        self,
        npc_id: str,
        npc_def: NpcDefinition,
        clock: GameClock,
        world_flags: frozenset[str],
    ) -> dict[str, Any] | None:
        """Atualiza um unico NPC retornando evento de log apenas quando houve mudanca."""
        prev = self._states.get(npc_id)
        t = self._schedule.resolve_for(npc_def, clock, world_flags)
        dest = self._pathfinder.compute_path(prev.tile if prev else t.tile, t.tile)[-1]
        resolved = BehaviorState(t.npc_id, t.location_ref, t.poi_id, dest, t.activity_id, t.availability, t.interaction_policy, t.source_schedule)
        nxt = self._controller.apply_target(prev, resolved)
        self._states[npc_id] = nxt
        changed = prev is None or prev.poi_id != nxt.poi_id or prev.activity_id != nxt.activity_id
        return nxt.to_event_dict(clock.day_index, clock.integer_minute, clock.phase.value) if changed else None


def load_interaction_rules(path: pathlib.Path) -> tuple[InteractionRule, ...]:
    """Carrega regras declarativas de interacao social a partir de JSON."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        InteractionRule(
            r["rule_id"], tuple(r["tags_a"]), tuple(r["tags_b"]), tuple(r["phases"]),
            int(r["max_distance_tiles"]), int(r["cooldown_min"]), int(r["max_concurrent"]), r["event_id"],
        )
        for r in raw.get("rules", [])
    )


def load_npc_directory(directory: pathlib.Path) -> tuple[NpcDefinition, ...]:
    """Carrega todos os *.json em ordem alfabetica (retorna vazio se pasta estiver vazia)."""
    if not directory.exists():
        return ()
    files = sorted(directory.glob("*.json"), key=lambda p: p.name)
    return tuple(load_npc_file(p) for p in files)


def load_npc_file(path: pathlib.Path) -> NpcDefinition:
    """Carrega uma definicao NpcDefinition de um arquivo JSON."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    reg = tuple(_parse_entry(e) for e in raw.get("regular_schedule", []))
    spec = tuple(_parse_special(s) for s in raw.get("special_schedules", []))
    return NpcDefinition(
        raw["npc_id"], int(raw["numeric_id"]), tuple(raw["tags"]),
        raw["home_ref"], raw.get("work_ref"), reg, spec,
    )


def _parse_entry(e: dict[str, Any]) -> ScheduleEntry:
    """Converte entrada JSON de agenda em ScheduleEntry tipado."""
    return ScheduleEntry(
        e.get("phase"), e.get("start_min"), e.get("end_min"), tuple(e["location_refs"]),
        e["activity_id"], Availability(e["availability"]), InteractionPolicy(e["interaction_policy"]),
    )


def _parse_special(s: dict[str, Any]) -> SpecialSchedule:
    """Converte agenda especial condicional JSON em SpecialSchedule."""
    return SpecialSchedule(
        s["schedule_id"], int(s["priority"]), tuple(s.get("required_flags", [])),
        s.get("day_index"), tuple(_parse_entry(e) for e in s.get("entries", [])),
    )
