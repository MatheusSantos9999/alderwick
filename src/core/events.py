"""Barramento simples de eventos tipados para comunicacao sem acoplamento."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, TypeVar

EventT = TypeVar("EventT")


class EventBus:
    """Distribui eventos por tipo de classe para assinantes registrados."""

    def __init__(self) -> None:
        """Inicializa o registro interno vazio de ouvintes."""
        self._listeners: dict[type[Any], list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(
        self,
        event_type: type[EventT],
        handler: Callable[[EventT], None],
    ) -> None:
        """Registra um callback para determinado tipo de evento.

        Args:
            event_type: Classe do evento de interesse.
            handler: Funcao invocada quando o evento for publicado.
        """
        listeners = self._listeners[event_type]
        if handler not in listeners:
            listeners.append(handler)

    def unsubscribe(
        self,
        event_type: type[EventT],
        handler: Callable[[EventT], None],
    ) -> None:
        """Remove um callback previamente inscrito para o tipo informado.

        Args:
            event_type: Classe do evento.
            handler: Callback a remover.
        """
        listeners = self._listeners.get(event_type)
        if listeners and handler in listeners:
            listeners.remove(handler)

    def publish(self, event: object) -> None:
        """Dispara um evento para todos os ouvintes cadastrados do seu tipo.

        Args:
            event: Instancia do evento a publicar.
        """
        for handler in list(self._listeners.get(type(event), ())):
            handler(event)

    def clear(self) -> None:
        """Remove todos os ouvintes registrados no barramento."""
        self._listeners.clear()
