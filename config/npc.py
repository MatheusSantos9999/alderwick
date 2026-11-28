"""Constantes travadas do framework vazio-seguro de NPCs e interacoes sociais."""

from __future__ import annotations

from enum import StrEnum

RECENT_MEMORY_LIMIT: int = 3
DEFAULT_INTERACTION_CHECK_STEP_MIN: int = 15
NPC_DEMO_COLORS: tuple[tuple[int, int, int], ...] = (
    (246, 198, 76),   # padeiro
    (96, 178, 246),   # guarda
    (118, 232, 138),  # crianca
    (234, 132, 192),  # estalajadeiro
    (232, 126, 86),   # bebado
)


class Availability(StrEnum):
    """Disponibilidade comportamental de um NPC na atividade atual."""

    FREE = "FREE"
    BUSY = "BUSY"
    SLEEPING = "SLEEPING"


class InteractionPolicy(StrEnum):
    """Politica de elegibilidade de interacao social do NPC na atividade atual."""

    ANY = "ANY"
    TAG_ONLY = "TAG_ONLY"
    NONE = "NONE"
