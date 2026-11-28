"""Interfaces de BehaviorController (pronta para Behavior Tree) e Pathfinder reservado."""

from __future__ import annotations

from typing import Protocol

from src.domain.npc.models import BehaviorState


class Pathfinder(Protocol):
    """Contrato reservado de pathfinding (substituivel por A* sem mexer no NPCManager)."""

    def compute_path(
        self,
        start: tuple[int, int],
        goal: tuple[int, int],
    ) -> tuple[tuple[int, int], ...]:
        """Calcula sequencia de tiles entre start e goal."""
        ...


class NullPathfinder:
    """Implementacao direta sem pathfinding (teleporte ao POI no demo/simulador)."""

    def compute_path(
        self,
        start: tuple[int, int],
        goal: tuple[int, int],
    ) -> tuple[tuple[int, int], ...]:
        """Retorna destino diretamente sem caminho intermediario.

        Args:
            start: Tile atual do NPC.
            goal: Tile alvo do POI resolvido.

        Returns:
            Tupla unitaria contendo apenas goal.
        """
        _ = start
        return (goal,)


class BehaviorController(Protocol):
    """Interface de controlador comportamental pronta para migrar para Behavior Tree."""

    def apply_target(self, current: BehaviorState | None, target: BehaviorState) -> BehaviorState:
        """Recebe novo alvo da agenda e retorna o estado efetivo executado pelo NPC."""
        ...


class SimpleBehaviorController:
    """Implementacao minima baseada em estado unico (ponte limpa para Behavior Tree)."""

    def apply_target(self, current: BehaviorState | None, target: BehaviorState) -> BehaviorState:
        """Adota diretamente o estado resolvido pela agenda.

        Args:
            current: Estado anterior do NPC (ou None).
            target: Novo estado desejado vindo do ScheduleSystem.

        Returns:
            Estado efetivo atualizado.
        """
        _ = current
        return target
