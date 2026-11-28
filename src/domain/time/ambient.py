"""Interpolacao circular de luz ambiente (ambient_at) para ciclo dia/noite."""

from __future__ import annotations

from dataclasses import dataclass

from config.time import AMBIENT_KEYFRAMES, MINUTES_PER_DAY, AmbientKeyframe
from src.domain.lighting_model import AmbientProfile
from src.domain.time.clock import GameClock


@dataclass(frozen=True)
class AmbientState:
    """Cor, intensidade e ganho emissivo calculados para um instante do ciclo dia/noite."""

    color: tuple[float, float, float]
    intensity: float
    emissive_gain: float = 1.0

    @property
    def effective_rgb(self) -> tuple[float, float, float]:
        """Retorna tripla RGB multiplicada pela intensidade (pronta para shader/renderer)."""
        g = max(0.0, self.intensity)
        return (self.color[0] * g, self.color[1] * g, self.color[2] * g)

    def to_ambient_profile(self) -> AmbientProfile:
        """Converte AmbientState para AmbientProfile consumido pelo pipeline ModernGL 1D."""
        return AmbientProfile(rgb=self.color, emissive_gain=self.emissive_gain, intensity=self.intensity)


def _lerp(a: float, b: float, t: float) -> float:
    """Interpolacao linear simples entre a e b no parametro t em [0, 1]."""
    return a + (b - a) * t


def _find_bracket(minute: float, keyframes: tuple[AmbientKeyframe, ...]) -> tuple[AmbientKeyframe, AmbientKeyframe, float]:
    """Localiza o par de keyframes vizinhos (com laco 24h) e a fracao t em [0, 1]."""
    n = len(keyframes)
    for idx in range(n):
        kf_a = keyframes[idx]
        kf_b = keyframes[(idx + 1) % n]
        end_m = kf_b.minute if idx + 1 < n else kf_b.minute + float(MINUTES_PER_DAY)
        cur_m = minute if minute >= kf_a.minute else minute + float(MINUTES_PER_DAY)
        if kf_a.minute <= cur_m <= end_m:
            span = max(1e-6, end_m - kf_a.minute)
            return (kf_a, kf_b, (cur_m - kf_a.minute) / span)
    return (keyframes[0], keyframes[0], 0.0)


def ambient_at(
    clock: GameClock,
    keyframes: tuple[AmbientKeyframe, ...] = AMBIENT_KEYFRAMES,
) -> AmbientState:
    """Calcula AmbientState continuo por interpolacao linear circular em 24h.

    Args:
        clock: Relogio de dominio atual.
        keyframes: Keyframes ordenados definidos em config/time.py.

    Returns:
        AmbientState interpolado suavemente inclusive atraves da meia-noite.
    """
    kf_a, kf_b, t = _find_bracket(clock.minutes_of_day, keyframes)
    color = tuple(_lerp(kf_a.color[i], kf_b.color[i], t) for i in range(3))
    intensity = _lerp(kf_a.intensity, kf_b.intensity, t)
    emissive = _lerp(kf_a.emissive_gain, kf_b.emissive_gain, t)
    return AmbientState((color[0], color[1], color[2]), intensity, emissive)
