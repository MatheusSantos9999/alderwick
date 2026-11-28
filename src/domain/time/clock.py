"""Relogio de dominio puro (GameClock) com pausa, velocidade, avanco e eventos de fase."""

from __future__ import annotations

from dataclasses import dataclass

from config.time import (
    CLOCK_SPEED_OPTIONS,
    DAY_LENGTH_S,
    DEFAULT_START_MINUTE,
    MINUTES_PER_DAY,
    TIME_PHASE_WINDOWS,
    PhaseWindow,
    TimePhase,
)


@dataclass(frozen=True)
class ClockTickReport:
    """Resumo emitido ao avancar o relogio para orientar NPCs por evento (nao por frame)."""

    minute_changed: bool
    phase_changed: bool
    day_changed: bool
    previous_phase: TimePhase
    current_phase: TimePhase


def phase_for_minute(
    minute_of_day: float,
    windows: tuple[PhaseWindow, ...] = TIME_PHASE_WINDOWS,
) -> TimePhase:
    """Resolve a TimePhase correspondente a um minuto qualquer do ciclo de 24h.

    Args:
        minute_of_day: Minuto em [0, 1440) (qualquer valor e normalizado via modulo).
        windows: Tabela de faixas horarias definida em dados.

    Returns:
        TimePhase correspondente a faixa horaria.
    """
    norm = minute_of_day % float(MINUTES_PER_DAY)
    for win in windows:
        if win.start_min <= norm < win.end_min:
            return win.phase
    return windows[-1].phase


class GameClock:
    """Relogio ciclico puro independente de renderizacao e da geracao da cidade."""

    def __init__(
        self,
        start_minute: float = DEFAULT_START_MINUTE,
        day_index: int = 0,
        day_length_s: float = DAY_LENGTH_S,
    ) -> None:
        """Inicializa relogio no minuto e dia desejados.

        Args:
            start_minute: Minuto inicial do dia [0, 1440).
            day_index: Indice inicial do dia (>= 0).
            day_length_s: Duracao real em segundos de um dia completo de 24h.
        """
        if day_length_s <= 0.0:
            raise ValueError(f"day_length_s deve ser > 0, recebido {day_length_s}")
        self._minutes: float = start_minute % float(MINUTES_PER_DAY)
        self._day_index: int = max(0, day_index)
        self._day_length_s: float = day_length_s
        self._paused: bool = False
        self._speed_idx: int = 0

    @property
    def minutes_of_day(self) -> float:
        """Retorna minuto continuo atual dentro de [0, 1440)."""
        return self._minutes

    @property
    def integer_minute(self) -> int:
        """Retorna minuto inteiro truncado em [0, 1439]."""
        return int(self._minutes) % MINUTES_PER_DAY

    @property
    def day_index(self) -> int:
        """Retorna indice inteiro do dia atual (>= 0)."""
        return self._day_index

    @property
    def paused(self) -> bool:
        """Indica se a passagem automatica do tempo esta pausada."""
        return self._paused

    @property
    def speed_multiplier(self) -> float:
        """Retorna multiplicador atual de velocidade do relogio."""
        return CLOCK_SPEED_OPTIONS[self._speed_idx]

    @property
    def phase(self) -> TimePhase:
        """Retorna a TimePhase atual conforme TIME_PHASE_WINDOWS."""
        return phase_for_minute(self._minutes)

    def toggle_pause(self) -> bool:
        """Alterna estado de pausa do relogio e retorna novo estado."""
        self._paused = not self._paused
        return self._paused

    def cycle_speed(self) -> float:
        """Avanca para a proxima velocidade em CLOCK_SPEED_OPTIONS."""
        self._speed_idx = (self._speed_idx + 1) % len(CLOCK_SPEED_OPTIONS)
        return self.speed_multiplier

    def advance(self, dt_s: float) -> ClockTickReport:
        """Avanca o relogio proporcional a dt_s, retornando flags de mudanca de evento.

        Args:
            dt_s: Passo de tempo real em segundos.

        Returns:
            ClockTickReport sinalizando transicoes de minuto, fase ou dia.
        """
        if self._paused or dt_s <= 0.0:
            cur = self.phase
            return ClockTickReport(False, False, False, cur, cur)
        delta_min = (dt_s * self.speed_multiplier / self._day_length_s) * float(MINUTES_PER_DAY)
        return self.jump_minutes(delta_min)

    def jump_minutes(self, delta_minutes: float) -> ClockTickReport:
        """Desloca o relogio manualmente (rebobinar/avancar) com laco correto de dias.

        Args:
            delta_minutes: Minutos a somar (positivo avanca, negativo rebobina).

        Returns:
            ClockTickReport indicando mudancas observadas.
        """
        prev_min, prev_phase, prev_day = self.integer_minute, self.phase, self._day_index
        clamped = max(0.0, self._day_index * float(MINUTES_PER_DAY) + self._minutes + delta_minutes)
        self._day_index = int(clamped // float(MINUTES_PER_DAY))
        self._minutes = clamped % float(MINUTES_PER_DAY)
        cur_phase = self.phase
        return ClockTickReport(self.integer_minute != prev_min, cur_phase != prev_phase, self._day_index != prev_day, prev_phase, cur_phase)

    def format_hhmm(self) -> str:
        """Formata horario atual em relogio 24h 'HH:MM'."""
        total = self.integer_minute
        return f"{total // 60:02d}:{total % 60:02d}"
