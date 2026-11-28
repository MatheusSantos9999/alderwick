"""Modelo astronomico puro (Sol e Lua de Prata) para sombras direcionais por hora do dia."""

from __future__ import annotations

import math
from dataclasses import dataclass

from config.lighting import (
    CELESTIAL_SOUTH_TILT,
    HORIZON_FADE_MINUTES,
    MOON_MAX_ELEVATION_DEG,
    MOON_MAX_SHADOW_STRENGTH,
    MOON_MIN_ELEVATION_DEG,
    MOONRISE_MINUTE,
    MOONSET_MINUTE,
    SHADOW_LENGTH_MAX,
    SHADOW_LENGTH_MIN,
    SUN_MAX_ELEVATION_DEG,
    SUN_MAX_SHADOW_STRENGTH,
    SUN_MIN_ELEVATION_DEG,
    SUNRISE_MINUTE,
    SUNSET_MINUTE,
)
from config.time import MINUTES_PER_DAY
from src.domain.time.clock import GameClock

SUN_DAWN_RGB: tuple[float, float, float] = (1.00, 0.72, 0.48)
SUN_NOON_RGB: tuple[float, float, float] = (1.00, 0.98, 0.92)
SUN_DUSK_RGB: tuple[float, float, float] = (1.00, 0.56, 0.34)
MOON_DIRECT_RGB: tuple[float, float, float] = (0.64, 0.76, 1.00)
DAY_SHADOW_TINT: tuple[float, float, float] = (0.36, 0.42, 0.58)
NIGHT_SHADOW_TINT: tuple[float, float, float] = (0.14, 0.17, 0.28)


@dataclass(frozen=True)
class CelestialState:
    """Direcao 3D, projecao de sombra 2D, forca e cor da fonte celeste atual."""

    body: str
    azimuth_rad: float
    elevation_rad: float
    light_dir_3d: tuple[float, float, float]
    shadow_dir_2d: tuple[float, float]
    shadow_length_scale: float
    shadow_strength: float
    direct_color: tuple[float, float, float]
    shadow_tint: tuple[float, float, float]


def celestial_at(clock: GameClock) -> CelestialState:
    """Calcula arco solar (05:30-19:30) ou lunar (20:00-05:00) continuo para o relogio.

    Args:
        clock: Relogio de dominio atual.

    Returns:
        CelestialState com vetor 3D, direcao de sombra 2D e intensidade sem saltos.
    """
    minute = clock.minutes_of_day % float(MINUTES_PER_DAY)
    if SUNRISE_MINUTE <= minute <= SUNSET_MINUTE:
        return _compute_sun_state(minute)
    return _compute_moon_state(minute)


def _compute_sun_state(minute: float) -> CelestialState:
    """Resolve arco solar de Leste (+X) passando ao Sul (+Y) ate Oeste (-X)."""
    span = SUNSET_MINUTE - SUNRISE_MINUTE
    u = (minute - SUNRISE_MINUTE) / span
    elev_deg = _arc_elevation_deg(u, SUN_MIN_ELEVATION_DEG, SUN_MAX_ELEVATION_DEG)
    fade = _horizon_fade(minute - SUNRISE_MINUTE, SUNSET_MINUTE - minute)
    color = _sun_color(u)
    return _build_state("SUN", u, elev_deg, SUN_MAX_SHADOW_STRENGTH * fade, color, DAY_SHADOW_TINT)


def _compute_moon_state(minute: float) -> CelestialState:
    """Resolve arco da Lua de Prata atravessando a meia-noite com transicao suave."""
    night_span = (float(MINUTES_PER_DAY) - MOONRISE_MINUTE) + MOONSET_MINUTE
    elapsed = (minute - MOONRISE_MINUTE) if minute >= MOONRISE_MINUTE else (minute + float(MINUTES_PER_DAY) - MOONRISE_MINUTE)
    if elapsed < 0.0 or elapsed > night_span:
        return _build_state("MOON", 0.5, MOON_MIN_ELEVATION_DEG, 0.0, MOON_DIRECT_RGB, NIGHT_SHADOW_TINT)
    u = elapsed / night_span
    elev_deg = _arc_elevation_deg(u, MOON_MIN_ELEVATION_DEG, MOON_MAX_ELEVATION_DEG)
    fade = _horizon_fade(elapsed, night_span - elapsed)
    return _build_state("MOON", u, elev_deg, MOON_MAX_SHADOW_STRENGTH * fade, MOON_DIRECT_RGB, NIGHT_SHADOW_TINT)


def _build_state(
    body: str,
    progress_u: float,
    elev_deg: float,
    strength: float,
    direct_color: tuple[float, float, float],
    shadow_tint: tuple[float, float, float],
) -> CelestialState:
    """Converte progresso [0,1] (Leste->Oeste) e elevacao em vetores 3D/2D normalizados."""
    elev = math.radians(elev_deg)
    lx, ly, lz = _arc_light_dir(progress_u, elev)
    az = math.atan2(ly, lx)
    hlen = max(1e-5, math.hypot(lx, ly))
    shadow_dir = (-lx / hlen, -ly / hlen)
    cot = math.cos(elev) / max(1e-4, math.sin(elev))
    length_scale = max(SHADOW_LENGTH_MIN, min(SHADOW_LENGTH_MAX, cot))
    return CelestialState(body, az, elev, (lx, ly, lz), shadow_dir, length_scale, strength, direct_color, shadow_tint)


def _arc_light_dir(progress_u: float, elev_rad: float) -> tuple[float, float, float]:
    """Calcula vetor unitario 3D apontando do chao para o astro (Leste=+X, Sul=+Y, Cima=+Z)."""
    horiz_x = math.cos(progress_u * math.pi)
    horiz_y = CELESTIAL_SOUTH_TILT * math.sin(progress_u * math.pi)
    hmag = max(1e-5, math.hypot(horiz_x, horiz_y))
    cos_e, sin_e = math.cos(elev_rad), math.sin(elev_rad)
    return ((horiz_x / hmag) * cos_e, (horiz_y / hmag) * cos_e, sin_e)


def _arc_elevation_deg(progress_u: float, min_deg: float, max_deg: float) -> float:
    """Retorna elevacao suave em arco senoidal entre min_deg nas bordas e max_deg no apice."""
    return min_deg + (max_deg - min_deg) * math.sin(max(0.0, min(1.0, progress_u)) * math.pi)


def _horizon_fade(dist_start: float, dist_end: float) -> float:
    """Atenua suavemente a forca da sombra perto do nascer/por do astro sem saltos."""
    edge = min(dist_start, dist_end)
    t = max(0.0, min(1.0, edge / HORIZON_FADE_MINUTES))
    return t * t * (3.0 - 2.0 * t)


def _sun_color(progress_u: float) -> tuple[float, float, float]:
    """Interpola cor solar de amanhecer dourado -> meio-dia neutro -> por do sol ambar."""
    if progress_u <= 0.5:
        t = progress_u * 2.0
        return tuple(SUN_DAWN_RGB[i] + (SUN_NOON_RGB[i] - SUN_DAWN_RGB[i]) * t for i in range(3))  # type: ignore[return-value]
    t = (progress_u - 0.5) * 2.0
    return tuple(SUN_NOON_RGB[i] + (SUN_DUSK_RGB[i] - SUN_NOON_RGB[i]) * t for i in range(3))  # type: ignore[return-value]
