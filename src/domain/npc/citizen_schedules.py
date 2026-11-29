"""Templates de agendas 24h por arquetipo para os 30 cidadaos de Alderwick."""

from __future__ import annotations

from config.npc import Availability, InteractionPolicy
from src.domain.npc.models import ScheduleEntry, SpecialSchedule

EntrySpec = tuple[str, tuple[str, ...], str, Availability, InteractionPolicy]


def _e(
    phase: str,
    refs: tuple[str, ...],
    act: str,
    avail: Availability = Availability.FREE,
    pol: InteractionPolicy = InteractionPolicy.ANY,
) -> ScheduleEntry:
    """Constroi ScheduleEntry conciso para uma fase inteira do ciclo diario."""
    return ScheduleEntry(phase, None, None, refs, act, avail, pol)


ARCHETYPE_SCHEDULES: dict[str, tuple[ScheduleEntry, ...]] = {
    "innkeeper": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "TEND_BAR"),
        _e("TARDE", ("WORKPLACE",), "TEND_BAR"),
        _e("ENTARDECER", ("WORKPLACE",), "TEND_BAR"),
        _e("NOITE", ("WORKPLACE",), "TEND_BAR"),
    ),
    "blacksmith": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "FORGE_WORK", Availability.BUSY),
        _e("TARDE", ("WORKPLACE",), "FORGE_WORK"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "baker": (
        _e("MADRUGADA", ("WORKPLACE",), "BAKE_BREAD", Availability.BUSY, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "BAKE_BREAD"),
        _e("TARDE", ("WORKPLACE",), "BAKE_BREAD"),
        _e("ENTARDECER", ("PLAZA", "FOUNTAIN"), "STROLL_TOWN"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "shopkeeper": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "TEND_SHOP"),
        _e("TARDE", ("WORKPLACE",), "TEND_SHOP"),
        _e("ENTARDECER", ("PLAZA", "BENCH"), "STROLL_TOWN"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "market_vendor": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("STALL",), "MARKET_SELL"),
        _e("TARDE", ("STALL", "PLAZA"), "MARKET_SELL"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "guild_officer": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "GUILD_DUTY"),
        _e("TARDE", ("WORKPLACE",), "GUILD_DUTY"),
        _e("ENTARDECER", ("WORKPLACE",), "GUILD_DUTY"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "clockmaker": (
        _e("MADRUGADA", ("WORKPLACE",), "CLOCK_TEND", Availability.BUSY),
        _e("MANHA", ("WORKPLACE",), "CLOCK_TEND"),
        _e("TARDE", ("WORKPLACE",), "CLOCK_TEND"),
        _e("ENTARDECER", ("PLAZA",), "STROLL_TOWN"),
        _e("NOITE", ("WORKPLACE",), "CLOCK_TEND"),
    ),
    "cleric": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "PRAY_ALTAR"),
        _e("TARDE", ("FOUNTAIN", "PLAZA"), "STROLL_TOWN"),
        _e("ENTARDECER", ("WORKPLACE",), "PRAY_ALTAR"),
        _e("NOITE", ("WORKPLACE",), "PRAY_ALTAR"),
    ),
    "guard_captain": (
        _e("MADRUGADA", ("WORKPLACE",), "GUARD_DUTY"),
        _e("MANHA", ("WORKPLACE",), "GUARD_DUTY"),
        _e("TARDE", ("PLAZA", "MEETING_SPOT"), "PATROL_GATE"),
        _e("ENTARDECER", ("WORKPLACE",), "GUARD_DUTY"),
        _e("NOITE", ("WORKPLACE",), "GUARD_DUTY"),
    ),
    "guard_south": (
        _e("MADRUGADA", ("GATE_POST:0",), "PATROL_GATE"),
        _e("MANHA", ("GATE_POST:0",), "PATROL_GATE"),
        _e("TARDE", ("GATE_POST:0",), "PATROL_GATE"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("GATE_POST:0",), "PATROL_GATE"),
    ),
    "guard_north": (
        _e("MADRUGADA", ("GATE_POST:1",), "PATROL_GATE"),
        _e("MANHA", ("GATE_POST:1",), "PATROL_GATE"),
        _e("TARDE", ("GATE_POST:1",), "PATROL_GATE"),
        _e("ENTARDECER", ("GATE_POST:1",), "PATROL_GATE"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "guard_east": (
        _e("MADRUGADA", ("GATE_POST:2",), "PATROL_GATE"),
        _e("MANHA", ("GATE_POST:2",), "PATROL_GATE"),
        _e("TARDE", ("GATE_POST:2",), "PATROL_GATE"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("TAVERN",), "TAVERN_EVENING"),
    ),
    "guard_west": (
        _e("MADRUGADA", ("GATE_POST:3",), "PATROL_GATE"),
        _e("MANHA", ("GATE_POST:3",), "PATROL_GATE"),
        _e("TARDE", ("POOL_SPOT", "GATE_POST:3"), "PATROL_GATE"),
        _e("ENTARDECER", ("GATE_POST:3",), "PATROL_GATE"),
        _e("NOITE", ("GATE_POST:3",), "PATROL_GATE"),
    ),
    "child": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("PLAZA", "FOUNTAIN"), "PLAY_PLAZA"),
        _e("TARDE", ("FOUNTAIN", "POOL_SPOT", "PLAZA"), "PLAY_PLAZA"),
        _e("ENTARDECER", ("HOME",), "WAKE_CHORES"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "apprentice": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "FORGE_WORK"),
        _e("TARDE", ("STALL", "PLAZA"), "SHOP_ERRANDS"),
        _e("ENTARDECER", ("WORKPLACE",), "FORGE_WORK"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "laundress": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("POOL_SPOT",), "WASH_LINEN"),
        _e("TARDE", ("POOL_SPOT", "STALL"), "WASH_LINEN"),
        _e("ENTARDECER", ("FOUNTAIN", "BENCH"), "STROLL_TOWN"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "elder": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("BENCH", "PLAZA"), "TELL_TALES"),
        _e("TARDE", ("FOUNTAIN", "BENCH"), "REST_BENCH"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("TAVERN",), "TAVERN_EVENING"),
    ),
    "bard": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("PLAZA", "FOUNTAIN"), "PLAY_LUTE"),
        _e("TARDE", ("MEETING_SPOT", "BENCH"), "PLAY_LUTE"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("TAVERN",), "TAVERN_EVENING"),
    ),
    "laborer": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("STALL", "MEETING_SPOT"), "SHOP_ERRANDS"),
        _e("TARDE", ("MEETING_SPOT", "PLAZA"), "STROLL_TOWN"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("TAVERN",), "TAVERN_EVENING"),
    ),
    "hunter": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("MEETING_SPOT", "PLAZA"), "STROLL_TOWN"),
        _e("TARDE", ("WORKPLACE",), "GUILD_DUTY"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("TAVERN",), "TAVERN_EVENING"),
    ),
    "angler": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("POOL_SPOT",), "FISH_CANAL"),
        _e("TARDE", ("POOL_SPOT",), "FISH_CANAL"),
        _e("ENTARDECER", ("TAVERN",), "TAVERN_EVENING"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "artisan": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("STALL", "PLAZA"), "MARKET_SELL"),
        _e("TARDE", ("WORKPLACE",), "TEND_SHOP"),
        _e("ENTARDECER", ("PLAZA", "FOUNTAIN"), "STROLL_TOWN"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "scholar": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "READ_STUDY"),
        _e("TARDE", ("BENCH", "PLAZA"), "REST_BENCH"),
        _e("ENTARDECER", ("WORKPLACE",), "READ_STUDY"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
    "shop_helper": (
        _e("MADRUGADA", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
        _e("MANHA", ("WORKPLACE",), "READ_STUDY"),
        _e("TARDE", ("PLAZA", "STALL"), "SHOP_ERRANDS"),
        _e("ENTARDECER", ("WORKPLACE",), "TEND_SHOP"),
        _e("NOITE", ("HOME",), "SLEEP", Availability.SLEEPING, InteractionPolicy.NONE),
    ),
}


def schedule_for_archetype(archetype: str) -> tuple[tuple[ScheduleEntry, ...], tuple[SpecialSchedule, ...]]:
    """Retorna par (regular_schedule, special_schedules) para o arquetipo informado."""
    regular = ARCHETYPE_SCHEDULES.get(archetype, ARCHETYPE_SCHEDULES["laborer"])
    festival = SpecialSchedule(
        "moon_festival", 10, ("FESTIVAL",), None,
        (_e("NOITE", ("PLAZA", "FOUNTAIN"), "STROLL_TOWN"),),
    )
    return (regular, (festival,))
