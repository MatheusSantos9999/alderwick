"""Subdominio puro de NPCs (agendas regulares/especiais, social, controller e manager)."""

from src.domain.npc.controller import (
    BehaviorController,
    NullPathfinder,
    Pathfinder,
    SimpleBehaviorController,
)
from src.domain.npc.manager import (
    NPCManager,
    ScheduleSystem,
    load_interaction_rules,
    load_npc_directory,
    load_npc_file,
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

__all__ = [
    "BehaviorController",
    "BehaviorState",
    "InteractionRule",
    "NPCManager",
    "NpcDefinition",
    "NullPathfinder",
    "Pathfinder",
    "PoiIndex",
    "ScheduleEntry",
    "ScheduleResolver",
    "ScheduleSystem",
    "SimpleBehaviorController",
    "SocialEvent",
    "SocialSystem",
    "SpecialSchedule",
    "load_interaction_rules",
    "load_npc_directory",
    "load_npc_file",
]
