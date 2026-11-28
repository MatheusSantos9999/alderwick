"""Medicao de tempo de GPU por estagio via moderngl ctx.query(time=True)."""

from __future__ import annotations

import contextlib
from collections import deque
from typing import Iterator

import moderngl

from config.performance import FPS_SAMPLE_WINDOW

STAGE_NAMES: tuple[str, ...] = (
    "scene",
    "shadow_1d",
    "light_accum",
    "composite",
    "present",
)
NS_PER_MS: float = 1_000_000.0


class GpuProfiler:
    """Gerencia timer queries reutilizaveis ativas apenas com HUD de diagnostico."""

    def __init__(self, ctx: moderngl.Context, enabled: bool = True) -> None:
        """Aloca uma query reutilizavel por estagio para evitar vazamento OpenGL.

        Args:
            ctx: Contexto ModernGL 3.30 Core ativo.
            enabled: Estado inicial de coleta das timer queries.
        """
        self._ctx = ctx
        self._enabled = enabled
        self._queries: dict[str, moderngl.Query] = {}
        self._samples: dict[str, deque[float]] = {
            name: deque(maxlen=FPS_SAMPLE_WINDOW) for name in STAGE_NAMES
        }
        self._touched: set[str] = set()
        self.rebuild_queries(ctx)

    @property
    def enabled(self) -> bool:
        """Indica se as timer queries OpenGL estao ativas neste quadro.

        Returns:
            True quando o diagnostico de GPU esta habilitado.
        """
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        """Liga ou desliga medicao de GPU limpando historico pendente.

        Args:
            enabled: Novo estado de diagnostico.
        """
        self._enabled = enabled
        self.reset()

    def rebuild_queries(self, ctx: moderngl.Context) -> None:
        """Cria ou recria os objetos Query no contexto informado (suporte Plano B).

        Args:
            ctx: Contexto ModernGL ativo.
        """
        self._ctx = ctx
        self._queries = {name: ctx.query(time=True) for name in STAGE_NAMES}
        self._touched.clear()

    @contextlib.contextmanager
    def stage(self, name: str) -> Iterator[None]:
        """Envolve um estagio GPU com timer query apenas se enabled for True.

        Args:
            name: Identificador do estagio em STAGE_NAMES.

        Yields:
            Bloco de comandos OpenGL do estagio.
        """
        if not self._enabled or name not in self._queries:
            yield
            return
        self._touched.add(name)
        with self._queries[name]:
            yield

    def collect(self) -> None:
        """Le tempos em ms dos estagios executados sem chamar ctx.finish()."""
        if not self._enabled:
            return
        for name in STAGE_NAMES:
            elapsed_ms = (
                self._queries[name].elapsed / NS_PER_MS if name in self._touched else 0.0
            )
            self._samples[name].append(elapsed_ms)
        self._touched.clear()

    def averages_ms(self) -> dict[str, float]:
        """Retorna media movel em milissegundos para cada estagio GPU.

        Returns:
            Dicionario estagio -> tempo medio em ms.
        """
        return {
            name: (sum(buf) / len(buf) if buf else 0.0)
            for name, buf in self._samples.items()
        }

    def total_ms(self) -> float:
        """Retorna soma dos tempos medios de todos os estagios GPU.

        Returns:
            Tempo total medio de GPU por quadro em ms.
        """
        return sum(self.averages_ms().values())

    def reset(self) -> None:
        """Limpa amostras acumuladas apos troca de modo ou preset."""
        for buf in self._samples.values():
            buf.clear()
        self._touched.clear()
