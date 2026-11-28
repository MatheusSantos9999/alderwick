"""Controlador social de interacoes entre NPCs orientado por regras declarativas."""

from __future__ import annotations

from config.npc import Availability, InteractionPolicy
from src.domain.npc.models import BehaviorState, InteractionRule, NpcDefinition, SocialEvent
from src.domain.time.clock import GameClock


class SocialSystem:
    """Avalia pares elegiveis por tags, fase, distancia, cooldown e limite simultaneo."""

    def __init__(self, rules: tuple[InteractionRule, ...]) -> None:
        """Inicializa controlador social com regras declarativas e tabela de cooldowns."""
        self._rules = rules
        self._cooldown_until: dict[tuple[str, str, str], int] = {}

    def evaluate(
        self,
        clock: GameClock,
        defs_by_id: dict[str, NpcDefinition],
        states: dict[str, BehaviorState],
    ) -> tuple[SocialEvent, ...]:
        """Dispara eventos sociais genericos entre pares elegiveis no minuto atual.

        Args:
            clock: Relogio de dominio atual.
            defs_by_id: Definicoes de NPCs indexadas por npc_id.
            states: Estados atuais dos NPCs.

        Returns:
            Tupla ordenada de SocialEvent emitidos neste passo.
        """
        abs_min = clock.day_index * 1440 + clock.integer_minute
        npc_ids = sorted(states.keys())
        events: list[SocialEvent] = []
        active_by_rule: dict[str, int] = {}
        for i, id_a in enumerate(npc_ids):
            for id_b in npc_ids[i + 1 :]:
                ev = self._try_pair(clock, abs_min, defs_by_id[id_a], defs_by_id[id_b], states[id_a], states[id_b], active_by_rule)
                if ev is not None:
                    events.append(ev)
        return tuple(events)

    def _try_pair(
        self,
        clock: GameClock,
        abs_min: int,
        def_a: NpcDefinition,
        def_b: NpcDefinition,
        st_a: BehaviorState,
        st_b: BehaviorState,
        active_by_rule: dict[str, int],
    ) -> SocialEvent | None:
        """Testa regras em ordem deterministica retornando o primeiro evento elegivel."""
        if not _states_can_interact(st_a, st_b):
            return None
        dist = abs(st_a.tile[0] - st_b.tile[0]) + abs(st_a.tile[1] - st_b.tile[1])
        phase = clock.phase.value
        for rule in self._rules:
            if self._rule_matches(rule, def_a, def_b, phase, dist, abs_min, active_by_rule):
                return self._commit_event(clock, abs_min, rule, def_a.npc_id, def_b.npc_id, st_a.tile, active_by_rule)
        return None

    def _rule_matches(
        self,
        rule: InteractionRule,
        def_a: NpcDefinition,
        def_b: NpcDefinition,
        phase: str,
        dist: int,
        abs_min: int,
        active_by_rule: dict[str, int],
    ) -> bool:
        """Verifica fase, distancia, tags, cooldown e teto de interacoes simultaneas."""
        if phase not in rule.phases or dist > rule.max_distance_tiles:
            return False
        if active_by_rule.get(rule.rule_id, 0) >= rule.max_concurrent:
            return False
        if not _tags_match_pair(def_a.tags, def_b.tags, rule.tags_a, rule.tags_b):
            return False
        key = (rule.rule_id, def_a.npc_id, def_b.npc_id)
        return abs_min >= self._cooldown_until.get(key, -1)

    def _commit_event(
        self,
        clock: GameClock,
        abs_min: int,
        rule: InteractionRule,
        id_a: str,
        id_b: str,
        tile: tuple[int, int],
        active_by_rule: dict[str, int],
    ) -> SocialEvent:
        """Registra cooldown do par, incrementa contador simultaneo e cria SocialEvent."""
        self._cooldown_until[(rule.rule_id, id_a, id_b)] = abs_min + rule.cooldown_min
        active_by_rule[rule.rule_id] = active_by_rule.get(rule.rule_id, 0) + 1
        return SocialEvent(clock.day_index, clock.integer_minute, clock.phase.value, rule.rule_id, rule.event_id, id_a, id_b, tile)


def _states_can_interact(st_a: BehaviorState, st_b: BehaviorState) -> bool:
    """Confirma que ambos os NPCs estao acordados/disponiveis e aceitam interacao."""
    for st in (st_a, st_b):
        if st.availability is not Availability.FREE:
            return False
        if st.interaction_policy is InteractionPolicy.NONE:
            return False
    return True


def _tags_match_pair(
    tags_a: tuple[str, ...],
    tags_b: tuple[str, ...],
    req_a: tuple[str, ...],
    req_b: tuple[str, ...],
) -> bool:
    """Verifica casamento simetrico de tags entre (A, B) e (req_a, req_b)."""
    direct = any(t in req_a for t in tags_a) and any(t in req_b for t in tags_b)
    swapped = any(t in req_b for t in tags_a) and any(t in req_a for t in tags_b)
    return direct or swapped
