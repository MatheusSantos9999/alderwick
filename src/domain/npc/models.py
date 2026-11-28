"""Modelos puros do framework de NPCs (agendas, comportamento e eventos sociais)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config.npc import Availability, InteractionPolicy


@dataclass(frozen=True)
class ScheduleEntry:
    """Entrada declarativa de agenda por fase do dia ou janela horaria."""

    phase: str | None
    start_min: int | None
    end_min: int | None
    location_refs: tuple[str, ...]
    activity_id: str
    availability: Availability
    interaction_policy: InteractionPolicy

    def matches(self, current_phase: str, minute_of_day: int) -> bool:
        """Verifica se a entrada se aplica a fase e minuto atuais do relogio."""
        if self.phase is not None and self.phase != current_phase:
            return False
        if self.start_min is not None and self.end_min is not None:
            return self.start_min <= minute_of_day < self.end_min
        return True


@dataclass(frozen=True)
class SpecialSchedule:
    """Agenda condicional de maior prioridade (CHUVA, FESTIVAL, ALERTA ou dia especifico)."""

    schedule_id: str
    priority: int
    required_flags: tuple[str, ...]
    day_index: int | None
    entries: tuple[ScheduleEntry, ...]

    def is_eligible(self, world_flags: frozenset[str], day_index: int) -> bool:
        """Retorna True se todas as flags obrigatorias e o day_index opcional casarem."""
        if self.day_index is not None and self.day_index != day_index:
            return False
        return all(flag in world_flags for flag in self.required_flags)


@dataclass(frozen=True)
class NpcDefinition:
    """Definicao de dados de um NPC carregada de JSON (nenhum enviado no jogo)."""

    npc_id: str
    numeric_id: int
    tags: tuple[str, ...]
    home_ref: str
    work_ref: str | None
    regular_schedule: tuple[ScheduleEntry, ...]
    special_schedules: tuple[SpecialSchedule, ...]


@dataclass(frozen=True)
class BehaviorState:
    """Estado comportamental resolvido deterministicamente para um NPC num instante."""

    npc_id: str
    location_ref: str
    poi_id: str
    tile: tuple[int, int]
    activity_id: str
    availability: Availability
    interaction_policy: InteractionPolicy
    source_schedule: str

    def to_event_dict(self, day_index: int, minute: int, phase: str) -> dict[str, Any]:
        """Serializa transicao de estado em dicionario canonico para log e SHA-256."""
        return {
            "kind": "STATE", "day": day_index, "minute": minute, "phase": phase,
            "npc_id": self.npc_id, "poi_id": self.poi_id,
            "tile": [self.tile[0], self.tile[1]], "activity_id": self.activity_id,
            "source": self.source_schedule,
        }


@dataclass(frozen=True)
class InteractionRule:
    """Regra declarativa de elegibilidade para interacoes entre pares de NPCs."""

    rule_id: str
    tags_a: tuple[str, ...]
    tags_b: tuple[str, ...]
    phases: tuple[str, ...]
    max_distance_tiles: int
    cooldown_min: int
    max_concurrent: int
    event_id: str


@dataclass(frozen=True)
class SocialEvent:
    """Evento social generico emitido entre dois NPCs (sem texto de dialogo)."""

    day_index: int
    minute: int
    phase: str
    rule_id: str
    event_id: str
    npc_a: str
    npc_b: str
    tile: tuple[int, int]

    def to_event_dict(self) -> dict[str, Any]:
        """Serializa evento social em dicionario JSON canonico para auditoria."""
        return {
            "kind": "SOCIAL", "day": self.day_index, "minute": self.minute,
            "phase": self.phase, "rule_id": self.rule_id, "event_id": self.event_id,
            "npc_a": self.npc_a, "npc_b": self.npc_b, "tile": [self.tile[0], self.tile[1]],
        }
