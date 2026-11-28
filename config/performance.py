"""Constantes de desempenho, loop fixo e orcamento de GPU calibrados para Hi-Bit 2D."""

from __future__ import annotations

from dataclasses import dataclass

from config.display import QualityPreset

# Loop com passo fixo e protecao contra pausa modal de arraste no Windows
FIXED_TIMESTEP_S: float = 1.0 / 60.0
MAX_FRAME_DT_S: float = 0.1
MODAL_SPIKE_THRESHOLD_S: float = 0.25
FPS_SAMPLE_WINDOW: int = 120
MS_PER_SECOND: float = 1000.0

# Orcamento de performance (meta 60 FPS na Vega 8; RX 580 com ampla folga em 1080p)
TARGET_FPS: int = 60
TARGET_FRAME_MS: float = MS_PER_SECOND / TARGET_FPS
GPU_LIGHT_BUDGET_RX580_MS: float = 3.0

# Shadow map 1D na GPU: 128 passos mantem precisao sub-pixel em raios Hi-Bit (960x540)
SHADOW_1D_WIDTH: int = 256
SHADOW_RAY_STEPS: int = 128
MAX_LIGHTS_HARD_CAP: int = 8


@dataclass(frozen=True)
class QualityProfile:
    """Agrupa parametros de iluminacao associados a um preset de qualidade."""

    light_scale_pct: int
    soft_shadow_taps: int
    max_lights: int


QUALITY_PROFILES: dict[QualityPreset, QualityProfile] = {
    QualityPreset.LOW: QualityProfile(
        light_scale_pct=50,
        soft_shadow_taps=3,
        max_lights=4,
    ),
    QualityPreset.MEDIUM: QualityProfile(
        light_scale_pct=75,
        soft_shadow_taps=5,
        max_lights=6,
    ),
    QualityPreset.HIGH: QualityProfile(
        light_scale_pct=100,
        soft_shadow_taps=7,
        max_lights=8,
    ),
    QualityPreset.IGPU_SIM: QualityProfile(
        light_scale_pct=50,
        soft_shadow_taps=3,
        max_lights=4,
    ),
}
