"""Testes headless do relogio de dominio (GameClock), fases nas bordas e ambient_at."""

from __future__ import annotations

from tests.unit_support import approx, make_load_tests, parametrize


from config.time import MINUTES_PER_DAY, TimePhase
from src.domain.time.ambient import ambient_at
from src.domain.time.clock import GameClock, phase_for_minute


@parametrize(
    ("minute", "expected"),
    [
        (0.0, TimePhase.MADRUGADA),
        (299.9, TimePhase.MADRUGADA),
        (300.0, TimePhase.MANHA),
        (719.9, TimePhase.MANHA),
        (720.0, TimePhase.TARDE),
        (1049.9, TimePhase.TARDE),
        (1050.0, TimePhase.ENTARDECER),
        (1199.9, TimePhase.ENTARDECER),
        (1200.0, TimePhase.NOITE),
        (1439.9, TimePhase.NOITE),
        (1440.0, TimePhase.MADRUGADA),
    ],
)
def test_time_phase_exact_boundaries(minute: float, expected: TimePhase) -> None:
    """Valida todas as bordas horarias entre as 5 fases e o laco em 1440 minutos."""
    assert phase_for_minute(minute) is expected


def test_clock_advance_pause_speed_and_midnight_rollover() -> None:
    """Confirma avanco proporcional a DAY_LENGTH_S, pausa, velocidade e virada de dia."""
    clock = GameClock(start_minute=1430.0, day_index=0, day_length_s=240.0)
    assert clock.format_hhmm() == "23:50"
    assert clock.phase is TimePhase.NOITE

    clock.toggle_pause()
    rep_paused = clock.advance(10.0)
    assert rep_paused.minute_changed is False and clock.integer_minute == 1430

    clock.toggle_pause()
    rep_roll = clock.jump_minutes(20.0)
    assert rep_roll.day_changed is True
    assert rep_roll.phase_changed is True
    assert clock.day_index == 1
    assert clock.format_hhmm() == "00:10"
    assert clock.phase is TimePhase.MADRUGADA


def test_ambient_at_interpolates_and_wraps_smoothly_across_midnight() -> None:
    """Valida contraste dia/noite, laco suave em 23:59 -> 00:01 e conversao AmbientProfile."""
    noon = ambient_at(GameClock(start_minute=840.0))
    dusk = ambient_at(GameClock(start_minute=1080.0))
    late_night = ambient_at(GameClock(start_minute=1439.0))
    just_midnight = ambient_at(GameClock(start_minute=0.0))
    after_midnight = ambient_at(GameClock(start_minute=1.0))

    assert noon.intensity > dusk.intensity > just_midnight.intensity
    assert dusk.color[0] > dusk.color[2]  # Entardecer ambar quente
    assert just_midnight.color[2] > just_midnight.color[0]  # Noite azul prateada

    # Continuidade suave atravessando a meia-noite (sem salto brusco!)
    for idx in range(3):
        assert abs(late_night.color[idx] - just_midnight.color[idx]) < 0.02
        assert abs(after_midnight.color[idx] - just_midnight.color[idx]) < 0.02
    assert abs(late_night.intensity - just_midnight.intensity) < 0.02

    profile = dusk.to_ambient_profile()
    assert profile.effective_rgb == approx(dusk.effective_rgb)
    assert MINUTES_PER_DAY == 1440


load_tests = make_load_tests(globals())
