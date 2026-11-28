"""Game loop com passo fixo, clamp de dt contra pausa modal e metricas de FPS."""

from __future__ import annotations

import time
from collections import deque
from typing import Callable

from config.display import HYBRID_SPIN_MARGIN_S
from config.performance import (
    FIXED_TIMESTEP_S,
    FPS_SAMPLE_WINDOW,
    MAX_FRAME_DT_S,
    MODAL_SPIKE_THRESHOLD_S,
    MS_PER_SECOND,
    TARGET_FPS,
)
from src.core.protocols import FrameCallbacks


class FrameMetrics:
    """Calcula FPS medio, frame time medio e p95 ignorando picos de arraste modal."""

    def __init__(self, window_size: int = FPS_SAMPLE_WINDOW) -> None:
        """Inicializa buffer circular de amostras de tempo de quadro.

        Args:
            window_size: Quantidade maxima de quadros mantidos no historico.
        """
        self._frame_ms: deque[float] = deque(maxlen=window_size)
        self._discarded_spikes: int = 0

    @property
    def discarded_spikes(self) -> int:
        """Retorna total de quadros descartados por pausa modal da janela.

        Returns:
            Contagem de picos ignorados.
        """
        return self._discarded_spikes

    def record(self, raw_dt_s: float) -> None:
        """Registra duracao real do quadro descartando pausas modais do Windows.

        Args:
            raw_dt_s: Delta de tempo bruto medido entre quadros em segundos.
        """
        if raw_dt_s <= 0.0:
            return
        if raw_dt_s >= MODAL_SPIKE_THRESHOLD_S:
            self._discarded_spikes += 1
            return
        self._frame_ms.append(raw_dt_s * MS_PER_SECOND)

    def average_frame_ms(self) -> float:
        """Retorna o tempo medio de quadro em milissegundos.

        Returns:
            Media em ms ou 0.0 se nao houver amostras.
        """
        if not self._frame_ms:
            return 0.0
        return sum(self._frame_ms) / len(self._frame_ms)

    def p95_frame_ms(self) -> float:
        """Retorna o percentil 95 do tempo de quadro em milissegundos.

        Returns:
            Percentil 95 em ms ou 0.0 se nao houver amostras.
        """
        if not self._frame_ms:
            return 0.0
        ordered = sorted(self._frame_ms)
        idx = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
        return ordered[idx]

    def fps(self) -> float:
        """Calcula FPS medio a partir do tempo medio de quadro.

        Returns:
            Quadros por segundo medios ou 0.0 se sem amostras.
        """
        avg_ms = self.average_frame_ms()
        return MS_PER_SECOND / avg_ms if avg_ms > 0.0 else 0.0

    def reset(self) -> None:
        """Limpa todas as amostras acumuladas de FPS e picos."""
        self._frame_ms.clear()
        self._discarded_spikes = 0


class GameLoop:
    """Executa simulacao em passo fixo com protecao de dt e limitador de FPS."""

    def __init__(
        self,
        callbacks: FrameCallbacks,
        fps_limit: int = 0,
        vsync_enabled: bool = False,
        clock_fn: Callable[[], float] = time.perf_counter,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        """Cria o gerenciador do loop principal com relogio injetavel para testes.

        Args:
            callbacks: Implementacao de poll_events, fixed_update e render.
            fps_limit: Teto de FPS (0 = ilimitado).
            vsync_enabled: Se True, evita duplo pacing com time.sleep a >= 60 FPS.
            clock_fn: Funcao de relogio monotonico em segundos.
            sleep_fn: Funcao de espera usada pelo limitador de FPS.
        """
        self._callbacks = callbacks
        self._fps_limit = max(0, fps_limit)
        self._vsync_enabled = vsync_enabled
        self._clock = clock_fn
        self._sleep = sleep_fn
        self._accumulator: float = 0.0
        self._last_time: float = self._clock()
        self.metrics = FrameMetrics()

    def set_fps_limit(self, fps_limit: int) -> None:
        """Atualiza o limite de quadros por segundo (0 desativa o limite).

        Args:
            fps_limit: Novo limite de FPS.
        """
        self._fps_limit = max(0, fps_limit)

    def set_pacing(self, fps_limit: int, vsync_enabled: bool) -> None:
        """Atualiza limitador de FPS e estado de VSync coordenando o pacing.

        Args:
            fps_limit: Limite escolhido pelo jogador (0 = ilimitado).
            vsync_enabled: Indica se VSync de hardware esta ativo.
        """
        self._fps_limit = max(0, fps_limit)
        self._vsync_enabled = vsync_enabled

    def reset_clock(self) -> None:
        """Sincroniza relogio interno e zera acumulador apos pausas longas."""
        self._last_time = self._clock()
        self._accumulator = 0.0

    def step(self) -> bool:
        """Executa uma iteracao completa do loop (entrada, fisica fixa e render).

        Returns:
            True para continuar rodando, False se encerramento foi solicitado.
        """
        frame_start = self._clock()
        raw_dt = max(0.0, frame_start - self._last_time)
        self._last_time = frame_start
        self.metrics.record(raw_dt)
        if not self._callbacks.poll_events():
            return False
        self._advance_fixed(min(raw_dt, MAX_FRAME_DT_S))
        self._callbacks.render(self._accumulator / FIXED_TIMESTEP_S)
        self._pace_frame(frame_start)
        return True

    def run(self) -> None:
        """Executa o loop continuamente ate o callback poll_events retornar False."""
        self.reset_clock()
        while self.step():
            continue

    def _advance_fixed(self, clamped_dt: float) -> None:
        """Acumula dt limitado e dispara passos fixos de simulacao.

        Args:
            clamped_dt: Delta de tempo ja limitado a MAX_FRAME_DT_S.
        """
        self._accumulator += clamped_dt
        while self._accumulator >= FIXED_TIMESTEP_S:
            self._callbacks.fixed_update(FIXED_TIMESTEP_S)
            self._accumulator -= FIXED_TIMESTEP_S

    def _pace_frame(self, frame_start: float) -> None:
        """Aplica espera hibrida sem competir com VSync de hardware no Windows.

        Args:
            frame_start: Instante inicial do quadro em segundos.
        """
        if self._fps_limit <= 0:
            return
        if self._vsync_enabled and self._fps_limit >= TARGET_FPS:
            return
        deadline = frame_start + (1.0 / float(self._fps_limit))
        coarse = deadline - self._clock() - HYBRID_SPIN_MARGIN_S
        if coarse > 0.0:
            self._sleep(coarse)
        while self._clock() < deadline:
            continue
