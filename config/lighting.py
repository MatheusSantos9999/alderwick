"""Constantes de iluminacao 1D na GPU derivadas dinamicamente de config/."""

from __future__ import annotations

from config.world import TILE_SIZE

# Luz ambiente crepuscular padrao (ponto de extensao para ciclo dia/noite)
DEFAULT_AMBIENT_RGB: tuple[float, float, float] = (0.16, 0.19, 0.28)
DEFAULT_AMBIENT_INTENSITY: float = 1.0
DEFAULT_EMISSIVE_GAIN: float = 1.0

# Parametros do shadow map 1D e falloff normalizado independente de raio/resolucao
LIGHT_MOVE_EPSILON_PX: float = 0.25
SHADOW_BIAS_NORM: float = 0.010
FALLOFF_NORM_K: float = 6.0
PCF_NEAR_SPREAD_TEXELS: float = 0.6
PCF_FAR_SPREAD_TEXELS: float = 2.6

# Velocidade do explorador em tiles/segundo derivada de TILE_SIZE (5,25 tiles/s)
EXPLORER_TILES_PER_S: float = 5.25
EXPLORER_SPEED_PX_S: float = float(TILE_SIZE) * EXPLORER_TILES_PER_S
HUD_REFRESH_INTERVAL_S: float = 0.25

# Mapeamento de taps PCF -> half-taps constantes compilados no shader GLSL 3.30
PCF_HALF_TAPS_BY_COUNT: dict[int, int] = {
    3: 1,
    5: 2,
    7: 3,
}

# Parametros astronomicos do ciclo Solar/Lunar (Fase 4b — sombras direcionais)
SUNRISE_MINUTE: float = 330.0          # 05:30
SUNSET_MINUTE: float = 1170.0          # 19:30
MOONRISE_MINUTE: float = 1200.0        # 20:00
MOONSET_MINUTE: float = 300.0          # 05:00
SUN_MIN_ELEVATION_DEG: float = 14.0
SUN_MAX_ELEVATION_DEG: float = 68.0
MOON_MIN_ELEVATION_DEG: float = 18.0
MOON_MAX_ELEVATION_DEG: float = 52.0
CELESTIAL_SOUTH_TILT: float = 0.38
SUN_MAX_SHADOW_STRENGTH: float = 0.62
MOON_MAX_SHADOW_STRENGTH: float = 0.28
HORIZON_FADE_MINUTES: float = 45.0
SHADOW_LENGTH_MIN: float = 0.35
SHADOW_LENGTH_MAX: float = 3.20

# Resolucao e alturas normalizadas (0..255 R8) do heightmap 512x512 da cidade
HEIGHTMAP_SUBTILES: int = 4
HEIGHT_GROUND: int = 0
HEIGHT_PROP_LOW: int = 48
HEIGHT_PLAYER: int = 72
HEIGHT_WALL_PERIMETER: int = 115
HEIGHT_HOUSE_SMALL: int = 118
HEIGHT_BUILDING_MED: int = 148
HEIGHT_BUILDING_TALL: int = 172
HEIGHT_CLOCK_TOWER: int = 255

# Derramamento luminoso de janelas/objetos emissivos na cidade (JFA 2D SDF + LightCuller)
CITY_MAX_GPU_LIGHTS: int = 16
WINDOW_SPILL_RADIUS_TILES: float = 3.2
WINDOW_SPILL_LANDMARK_RADIUS_TILES: float = 3.8
WINDOW_SPILL_INTENSITY: float = 0.78
WINDOW_SPILL_LANDMARK_INTENSITY: float = 0.96
WINDOW_SPILL_COLOR: tuple[float, float, float] = (1.0, 0.76, 0.36)
WINDOW_SPILL_OFFSET_Y_TILES: float = 0.25
WINDOW_SPILL_FLICKER_AMP: float = 0.03
WINDOW_SPILL_FLICKER_SPEED: float = 4.5
WINDOW_SPILL_PHASE_STEP: float = 0.73
