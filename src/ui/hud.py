"""HUD de diagnostico em camada de UI propria (FPS, frame time e GPU por estagio)."""

from __future__ import annotations

import moderngl
import pygame

from config.lighting import HUD_REFRESH_INTERVAL_S
from src.core.loop import FrameMetrics
from src.core.settings import DisplaySettings
from src.rendering.display.viewport import ViewportRect
from src.rendering.lighting.pipeline import LightingRenderStats
from src.rendering.lighting.profiler import GpuProfiler

HUD_FONT_SIZE: int = 14
HUD_PADDING_PX: int = 8
HUD_BG_RGBA: tuple[int, int, int, int] = (12, 10, 20, 210)
HUD_BORDER_RGBA: tuple[int, int, int, int] = (232, 192, 74, 235)
HUD_TEXT_RGB: tuple[int, int, int] = (244, 239, 224)


class DiagnosticsHud:
    """Rasteriza metricas de desempenho em textura RGBA atualizada a 4 Hz."""

    def __init__(self, ctx: moderngl.Context) -> None:
        """Inicializa fonte monoespacada e estado de cache da textura do HUD.

        Args:
            ctx: Contexto ModernGL ativo.
        """
        if not pygame.font.get_init():
            pygame.font.init()
        self._ctx = ctx
        self._font = pygame.font.SysFont("consolas", HUD_FONT_SIZE)
        self._texture: moderngl.Texture | None = None
        self._size: tuple[int, int] = (1, 1)
        self._elapsed_since_refresh: float = HUD_REFRESH_INTERVAL_S

    @property
    def texture(self) -> moderngl.Texture | None:
        """Retorna a textura RGBA atual do HUD ou None antes da 1a atualizacao.

        Returns:
            Textura ModernGL ou None.
        """
        return self._texture

    @property
    def size(self) -> tuple[int, int]:
        """Retorna dimensoes atuais (largura, altura) do painel HUD.

        Returns:
            Tupla de inteiros em pixels da janela.
        """
        return self._size

    def maybe_refresh(
        self,
        dt: float,
        metrics: FrameMetrics,
        profiler: GpuProfiler,
        stats: LightingRenderStats,
        settings: DisplaySettings,
        viewport: ViewportRect,
        igpu_sim: bool,
    ) -> None:
        """Re-rasteriza o HUD apenas a cada HUD_REFRESH_INTERVAL_S segundos.

        Args:
            dt: Tempo decorrido em segundos.
            metrics: Metricas de FPS e frame time do GameLoop.
            profiler: Tempos medios de GPU por estagio.
            stats: Estatisticas do ultimo quadro de iluminacao.
            settings: Configuracoes de exibicao ativas.
            viewport: Viewport atual.
            igpu_sim: Indica se o modo --igpu-sim esta ativo.
        """
        self._elapsed_since_refresh += dt
        if self._elapsed_since_refresh < HUD_REFRESH_INTERVAL_S:
            return
        self._elapsed_since_refresh = 0.0
        lines = self._format_lines(metrics, profiler, stats, settings, viewport, igpu_sim)
        self._upload_lines(lines)

    def reload(self, ctx: moderngl.Context) -> None:
        """Atualiza referencia do contexto OpenGL e forca re-rasterizacao (Plano B).

        Args:
            ctx: Contexto ModernGL ativo.
        """
        self._ctx = ctx
        self._texture = None
        self._elapsed_since_refresh = HUD_REFRESH_INTERVAL_S

    def release(self) -> None:
        """Libera a textura RGBA do HUD da VRAM."""
        if self._texture is not None:
            self._texture.release()
            self._texture = None

    def _format_lines(
        self,
        metrics: FrameMetrics,
        profiler: GpuProfiler,
        stats: LightingRenderStats,
        settings: DisplaySettings,
        viewport: ViewportRect,
        igpu_sim: bool,
    ) -> list[str]:
        """Monta as linhas de texto exibidas no painel de diagnostico.

        Returns:
            Lista de strings legiveis para renderizacao.
        """
        g = profiler.averages_ms()
        tag = " [--igpu-sim]" if igpu_sim else ""
        return [
            f"GPU: {self._ctx.info.get('GL_RENDERER', '?')} | {settings.quality.value.upper()}{tag}",
            f"FPS: {metrics.fps():6.1f} | Frame: {metrics.average_frame_ms():5.2f} ms (p95: {metrics.p95_frame_ms():5.2f} ms)",
            f"GPU Total: {profiler.total_ms():5.3f} ms | cena={g['scene']:.3f} sh1d={g['shadow_1d']:.3f} luz={g['light_accum']:.3f} comp={g['composite']:.3f} pres={g['present']:.3f}",
            f"Luzes ativas: {stats.active_lights} (rebuilds 1D: {stats.shadow_rebuilds}) | LightTex: {stats.light_tex_size[0]}x{stats.light_tex_size[1]} | PCF: {stats.soft_shadow_taps} taps",
            f"Saída: {settings.mode.value} | Viewport: {viewport.width}x{viewport.height} ({viewport.scale_x:.2f}x {settings.scale_mode.value}) | VSync: {settings.vsync}",
            "Controles: [WASD/Setas] Mover  [L] 3/8 Luzes  [O] Oclusores  [F3] HUD  [R] Relatório  [ESC] Menu/Opções",
        ]

    def _upload_lines(self, lines: list[str]) -> None:
        """Desenha as linhas em Surface RGBA e envia para a textura OpenGL.

        Args:
            lines: Linhas de texto ja formatadas.
        """
        rendered = [self._font.render(line, True, HUD_TEXT_RGB) for line in lines]
        line_h = self._font.get_linesize()
        width = max(s.get_width() for s in rendered) + HUD_PADDING_PX * 2
        height = line_h * len(rendered) + HUD_PADDING_PX * 2
        surface = self._compose_surface(rendered, width, height, line_h)
        raw = pygame.image.tobytes(surface, "RGBA", True)
        self.release()
        self._texture = self._ctx.texture((width, height), 4, data=raw)
        self._texture.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self._size = (width, height)

    def _compose_surface(
        self,
        rendered: list[pygame.Surface],
        width: int,
        height: int,
        line_h: int,
    ) -> pygame.Surface:
        """Compone fundo semitransparente, borda dourada e linhas de texto.

        Args:
            rendered: Surfaces ja renderizadas de cada linha.
            width: Largura total do painel.
            height: Altura total do painel.
            line_h: Altura de cada linha.

        Returns:
            Surface RGBA finalizada.
        """
        surface = pygame.Surface((width, height), pygame.SRCALPHA)
        surface.fill(HUD_BG_RGBA)
        pygame.draw.rect(surface, HUD_BORDER_RGBA, (0, 0, width, height), 1)
        for idx, item in enumerate(rendered):
            surface.blit(item, (HUD_PADDING_PX, HUD_PADDING_PX + idx * line_h))
        return surface
