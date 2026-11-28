"""Subdominio puro de tempo ciclico e luz ambiente do ciclo dia/noite."""

from src.domain.time.ambient import AmbientState, ambient_at
from src.domain.time.celestial import CelestialState, celestial_at
from src.domain.time.clock import ClockTickReport, GameClock, phase_for_minute

__all__ = [
    "AmbientState",
    "CelestialState",
    "ClockTickReport",
    "GameClock",
    "ambient_at",
    "celestial_at",
    "phase_for_minute",
]
