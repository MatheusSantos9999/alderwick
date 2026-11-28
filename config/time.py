"""Constantes travadas do ciclo dia/noite, fases horarias e keyframes de luz ambiente."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

MINUTES_PER_DAY: int = 1440
DAY_LENGTH_S: float = 240.0
DEFAULT_START_MINUTE: float = 480.0  # 08:00 (MANHA)
CLOCK_JUMP_STEP_MINUTES: float = 30.0
CLOCK_SPEED_OPTIONS: tuple[float, ...] = (1.0, 4.0, 12.0, 30.0)


class TimePhase(StrEnum):
    """Fases do ciclo diario definidas em dados para iluminacao e agendas de NPC."""

    MADRUGADA = "MADRUGADA"
    MANHA = "MANHA"
    TARDE = "TARDE"
    ENTARDECER = "ENTARDECER"
    NOITE = "NOITE"


@dataclass(frozen=True)
class PhaseWindow:
    """Faixa horaria [start_min, end_min) que define uma TimePhase em minutos do dia."""

    phase: TimePhase
    start_min: int
    end_min: int


@dataclass(frozen=True)
class AmbientKeyframe:
    """Ponto chave de cor ambiente, intensidade e ganho emissivo ao longo das 24h."""

    minute: float
    color: tuple[float, float, float]
    intensity: float
    emissive_gain: float


# Fases do dia definidas em DADOS cobrindo [0, 1440) continuamente sem lacunas
TIME_PHASE_WINDOWS: tuple[PhaseWindow, ...] = (
    PhaseWindow(TimePhase.MADRUGADA, 0, 300),      # 00:00 - 05:00
    PhaseWindow(TimePhase.MANHA, 300, 720),        # 05:00 - 12:00
    PhaseWindow(TimePhase.TARDE, 720, 1050),       # 12:00 - 17:30
    PhaseWindow(TimePhase.ENTARDECER, 1050, 1200), # 17:30 - 20:00
    PhaseWindow(TimePhase.NOITE, 1200, 1440),      # 20:00 - 24:00
)

# Keyframes ordenados para interpolacao linear circular em [0, 1440)
AMBIENT_KEYFRAMES: tuple[AmbientKeyframe, ...] = (
    AmbientKeyframe(0.0, (0.28, 0.34, 0.56), 0.44, 1.00),     # 00:00 noite profunda lunar
    AmbientKeyframe(240.0, (0.26, 0.32, 0.52), 0.42, 1.00),   # 04:00 fim da madrugada
    AmbientKeyframe(360.0, (0.92, 0.76, 0.68), 0.78, 0.45),   # 06:00 alvorecer dourado
    AmbientKeyframe(540.0, (0.99, 0.98, 0.95), 0.98, 0.10),   # 09:00 manha clara
    AmbientKeyframe(840.0, (1.00, 0.99, 0.94), 1.00, 0.05),   # 14:00 tarde plena
    AmbientKeyframe(1080.0, (0.98, 0.64, 0.44), 0.80, 0.65),  # 18:00 por do sol ambar
    AmbientKeyframe(1185.0, (0.46, 0.38, 0.62), 0.55, 0.95),  # 19:45 crepusculo violeta
    AmbientKeyframe(1290.0, (0.30, 0.36, 0.58), 0.46, 1.00),  # 21:30 noite prateada
)
