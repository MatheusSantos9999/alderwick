"""Constantes travadas de resolucao logica Hi-Bit 2D, modos de janela e opcoes de video."""

from __future__ import annotations

from enum import StrEnum

# Resolucao logica Hi-Bit 2D (16:9: escala inteira exata 2x em 1080p e 4x em 4K, zero barras)
LOGICAL_WIDTH: int = 960
LOGICAL_HEIGHT: int = 540
PIXEL_ASPECT: tuple[int, int] = (1, 1)

# Janela padrao segura (1x inteiro = 960x540, cabe com folga em qualquer monitor >= 720p)
DEFAULT_WINDOW_SCALE: int = 1
DEFAULT_WINDOW_SIZE: tuple[int, int] = (
    LOGICAL_WIDTH * DEFAULT_WINDOW_SCALE,
    LOGICAL_HEIGHT * DEFAULT_WINDOW_SCALE,
)
MIN_WINDOW_WIDTH: int = LOGICAL_WIDTH
MIN_WINDOW_HEIGHT: int = LOGICAL_HEIGHT
MAX_WINDOW_WIDTH: int = 7680
MAX_WINDOW_HEIGHT: int = 4320

# Presets obrigatorios de resolucao de saida (540p nativo, 720p, 900p, 1080p, 1440p, 4K)
RESOLUTION_PRESETS: tuple[tuple[int, int], ...] = (
    (960, 540),
    (1280, 720),
    (1600, 900),
    (1920, 1080),
    (2560, 1440),
    (3840, 2160),
)

# Limitadores de FPS (0 representa ilimitado) e escalas da textura de luz (%)
FPS_LIMIT_OPTIONS: tuple[int, ...] = (30, 60, 144, 0)
LIGHT_SCALE_OPTIONS: tuple[int, ...] = (100, 75, 50)

# Temporizador de confirmacao ao alterar resolucao/modo de video
CONFIRM_TIMEOUT_SECONDS: float = 10.0
DEFAULT_SETTINGS_FILENAME: str = "settings.json"
DEFAULT_WINDOW_TITLE: str = "Alderwick"

# Escala responsiva da camada independente de UI (legivel de 540p a 4K)
UI_MIN_FONT_PX: int = 10
UI_MAX_FONT_PX: int = 40
UI_FONT_HEIGHT_DIVISOR: int = 44
UI_TITLE_FONT_SCALE: float = 1.32
UI_HINT_FONT_SCALE: float = 0.74
UI_WINDOW_MARGIN_PX: int = 32
HYBRID_SPIN_MARGIN_S: float = 0.002


class DisplayMode(StrEnum):
    """Modos de exibicao suportados pelo gerenciador de janela OpenGL."""

    WINDOWED = "windowed"
    FULLSCREEN = "fullscreen"
    BORDERLESS = "borderless"


class ScaleMode(StrEnum):
    """Modos de escala da textura logica 960x540 para a janela de saida."""

    INTEGER = "integer"
    FIT = "fit"
    STRETCH = "stretch"


class QualityPreset(StrEnum):
    """Presets de qualidade grafica voltados a RX 580 e Ryzen 7 5700G."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    IGPU_SIM = "igpu_sim"
