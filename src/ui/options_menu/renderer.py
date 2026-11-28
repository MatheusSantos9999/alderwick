"""Renderizador responsivo da camada independente de UI do menu de opcoes."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import moderngl
import pygame

from config.display import (
    UI_FONT_HEIGHT_DIVISOR,
    UI_HINT_FONT_SCALE,
    UI_MAX_FONT_PX,
    UI_MIN_FONT_PX,
    UI_TITLE_FONT_SCALE,
    UI_WINDOW_MARGIN_PX,
)
from src.ui.options_menu.model import MenuItem, MenuScreen, OptionsMenuState

BACKDROP_RGBA: tuple[int, int, int, int] = (10, 9, 18, 178)
PANEL_BG_RGBA: tuple[int, int, int, int] = (20, 18, 32, 240)
PANEL_BORDER_RGBA: tuple[int, int, int, int] = (232, 192, 74, 245)
DIVIDER_RGBA: tuple[int, int, int, int] = (120, 106, 86, 175)
ROW_SELECTED_RGBA: tuple[int, int, int, int] = (54, 46, 78, 242)
TITLE_RGB: tuple[int, int, int] = (242, 206, 98)
TEXT_RGB: tuple[int, int, int] = (238, 233, 218)
VALUE_RGB: tuple[int, int, int] = (156, 214, 236)
HINT_RGB: tuple[int, int, int] = (176, 170, 188)


@dataclass(frozen=True)
class MenuLayout:
    """Geometria calculada do painel, divisores, linhas e rodape sem estourar bordas."""

    panel: pygame.Rect
    pad_x: int
    row_pad: int
    title_y: int
    divider_top_y: int
    rows_top_y: int
    row_h: int
    row_gap: int
    divider_bot_y: int
    hint_y: int


@dataclass(frozen=True)
class _PanelMetrics:
    """Dimensoes medidas do conteudo antes do posicionamento centralizado."""

    need_w: int
    need_h: int
    pad_x: int
    pad_y: int
    row_pad: int
    title_h: int
    hint_h: int
    row_h: int
    row_gap: int
    rows_h: int
    section_gap: int


class OptionsMenuRenderer:
    """Desenha menus em resolucao nativa da janela com layout medido e cache RGBA."""

    def __init__(self, ctx: moderngl.Context | None) -> None:
        """Inicializa cache de textura, fontes dinamicas e caixas de clique.

        Args:
            ctx: Contexto ModernGL ativo (ou None em testes unitarios de layout).
        """
        if not pygame.font.get_init():
            pygame.font.init()
        self._ctx = ctx
        self._texture: moderngl.Texture | None = None
        self._cache_key: object = None
        self._row_rects: list[tuple[int, int, int, int]] = []
        self._font_px: int = 0
        self._sync_fonts(UI_MIN_FONT_PX)

    @property
    def texture(self) -> moderngl.Texture | None:
        """Retorna a textura RGBA pronta para overlay na resolucao da janela.

        Returns:
            Textura ModernGL ou None se nao renderizada.
        """
        return self._texture

    def hit_test(self, mouse_x: float, mouse_y: float) -> int | None:
        """Identifica qual linha do menu esta sob o cursor na resolucao da janela.

        Args:
            mouse_x: Coordenada X do mouse na janela.
            mouse_y: Coordenada Y do mouse na janela.

        Returns:
            Indice da linha atingida ou None se fora dos itens.
        """
        for idx, (rx, ry, rw, rh) in enumerate(self._row_rects):
            if rx <= mouse_x <= rx + rw and ry <= mouse_y <= ry + rh:
                return idx
        return None

    def ensure_texture(
        self,
        state: OptionsMenuState,
        win_size: tuple[int, int],
        remaining_s: float,
    ) -> moderngl.Texture | None:
        """Re-rasteriza a camada de UI apenas quando o estado ou a janela mudarem.

        Args:
            state: Estado atual do menu.
            win_size: Dimensoes (largura, altura) nativas da janela.
            remaining_s: Segundos restantes na tela de confirmacao.

        Returns:
            Textura RGBA atualizada ou None se o menu estiver fechado.
        """
        if not state.is_open:
            return None
        sec_tick = max(0, int(math.ceil(remaining_s))) if state.screen is MenuScreen.CONFIRM_DISPLAY else 0
        rows = state.items(remaining_s)
        key = (win_size, state.screen, state.selected_index, sec_tick, rows)
        if key != self._cache_key or self._texture is None:
            self._rebuild_texture(state, rows, win_size)
            self._cache_key = key
        return self._texture

    def render_surface(
        self,
        state: OptionsMenuState,
        rows: Sequence[MenuItem],
        win_size: tuple[int, int],
    ) -> tuple[pygame.Surface, MenuLayout]:
        """Rasteriza painel proporcional em Surface RGBA e retorna seu layout.

        Args:
            state: Estado atual do menu.
            rows: Linhas visiveis da tela ativa.
            win_size: Dimensoes nativas (largura, altura) da janela.

        Returns:
            Par (Surface RGBA, MenuLayout calculado).
        """
        win_w, win_h = max(1, win_size[0]), max(1, win_size[1])
        layout = self.compute_layout(state.title_text(), state.hint_text(), rows, (win_w, win_h))
        surface = pygame.Surface((win_w, win_h), pygame.SRCALPHA)
        surface.fill(BACKDROP_RGBA)
        self._draw_panel(surface, state, rows, layout)
        return (surface, layout)

    def compute_layout(
        self,
        title: str,
        hint: str,
        rows: Sequence[MenuItem],
        win_size: tuple[int, int],
    ) -> MenuLayout:
        """Calcula layout ajustando fonte automaticamente para nunca vazar bordas.

        Args:
            title: Titulo da tela.
            hint: Texto do rodape de atalhos.
            rows: Itens da tela atual.
            win_size: Dimensoes (largura, altura) da janela.

        Returns:
            MenuLayout proporcional garantido dentro da janela.
        """
        win_w, win_h = max(1, win_size[0]), max(1, win_size[1])
        max_w = max(64, win_w - min(UI_WINDOW_MARGIN_PX, win_w // 20) * 2)
        max_h = max(64, win_h - min(UI_WINDOW_MARGIN_PX, win_h // 20) * 2)
        target = max(UI_MIN_FONT_PX, min(UI_MAX_FONT_PX, win_h // UI_FONT_HEIGHT_DIVISOR))
        metrics = self._fit_fonts_to_bounds(title, hint, rows, target, max_w, max_h)
        return self._build_layout(metrics, win_w, win_h, max_w, max_h)

    def reload(self, ctx: moderngl.Context) -> None:
        """Atualiza contexto OpenGL e invalida cache de textura (Plano B).

        Args:
            ctx: Contexto ModernGL ativo.
        """
        self._ctx = ctx
        self._texture = None
        self._cache_key = None

    def release(self) -> None:
        """Libera textura RGBA do menu da VRAM."""
        if self._texture is not None:
            self._texture.release()
            self._texture = None
        self._cache_key = None

    def _sync_fonts(self, body_px: int) -> None:
        """Atualiza fontes de titulo, corpo e rodape quando o tamanho muda.

        Args:
            body_px: Tamanho desejado em pixels para a fonte do corpo.
        """
        clamped = max(8, min(UI_MAX_FONT_PX, body_px))
        if clamped == self._font_px:
            return
        self._font_px = clamped
        self._font_body = pygame.font.SysFont("consolas", clamped)
        self._font_title = pygame.font.SysFont("consolas", max(10, int(clamped * UI_TITLE_FONT_SCALE)), bold=True)
        self._font_hint = pygame.font.SysFont("consolas", max(8, int(clamped * UI_HINT_FONT_SCALE)))

    def _fit_fonts_to_bounds(
        self,
        title: str,
        hint: str,
        rows: Sequence[MenuItem],
        target_px: int,
        max_w: int,
        max_h: int,
    ) -> _PanelMetrics:
        """Reduz fonte proporcionalmente se o conteudo exceder a largura ou altura maxima."""
        self._sync_fonts(target_px)
        metrics = self._measure_content(title, hint, rows)
        if metrics.need_w <= max_w and metrics.need_h <= max_h:
            return metrics
        ratio = min(max_w / max(1, metrics.need_w), max_h / max(1, metrics.need_h))
        self._sync_fonts(max(8, int(self._font_px * ratio * 0.96)))
        return self._measure_content(title, hint, rows)

    def _measure_content(
        self,
        title: str,
        hint: str,
        rows: Sequence[MenuItem],
    ) -> _PanelMetrics:
        """Mede larguras e alturas reais de titulo, linhas e rodape na fonte ativa."""
        px = self._font_px
        pad_x, pad_y, row_pad = max(14, int(px * 1.4)), max(12, int(px * 0.95)), max(8, int(px * 0.5))
        row_h, row_gap = self._font_body.get_linesize() + max(8, int(px * 0.5)), max(3, int(px * 0.24))
        section_gap, col_gap = max(12, int(px * 0.85)), max(20, int(px * 2.0))
        rows_w = max((self._measure_row_width(r, col_gap, row_pad) for r in rows), default=0)
        content_w = max(self._font_title.size(title)[0], self._font_hint.size(hint)[0], rows_w)
        title_h, hint_h = self._font_title.get_linesize(), self._font_hint.get_linesize()
        rows_h = len(rows) * row_h + max(0, len(rows) - 1) * row_gap
        need_h = pad_y * 2 + title_h + section_gap * 2 + rows_h + hint_h
        return _PanelMetrics(content_w + pad_x * 2, need_h, pad_x, pad_y, row_pad, title_h, hint_h, row_h, row_gap, rows_h, section_gap)

    def _measure_row_width(self, item: MenuItem, col_gap: int, row_pad: int) -> int:
        """Calcula largura minima necessaria de uma linha (rotulo + valor opcional).

        Args:
            item: Linha de menu a medir.
            col_gap: Folga horizontal entre rotulo e valor.
            row_pad: Recuo interno lateral dentro da caixa da linha.

        Returns:
            Largura total em pixels.
        """
        lbl_w = self._font_body.size("> " + item.label)[0]
        if not item.value:
            return lbl_w + row_pad * 2
        val_txt = f"< {item.value} >" if item.adjustable else item.value
        val_w = self._font_body.size(val_txt)[0]
        return lbl_w + col_gap + val_w + row_pad * 2

    def _build_layout(
        self,
        m: _PanelMetrics,
        win_w: int,
        win_h: int,
        max_w: int,
        max_h: int,
    ) -> MenuLayout:
        """Centraliza o painel respeitando dimensoes medidas e margens da janela."""
        panel_w = min(max_w, max(m.need_w, int(win_w * 0.34)))
        panel_h = min(max_h, m.need_h)
        panel = pygame.Rect((win_w - panel_w) // 2, (win_h - panel_h) // 2, panel_w, panel_h)
        title_y = panel.top + m.pad_y
        rows_top_y = title_y + m.title_h + m.section_gap
        divider_top_y = title_y + m.title_h + m.section_gap // 2
        divider_bot_y = rows_top_y + m.rows_h + m.section_gap // 2
        hint_y = rows_top_y + m.rows_h + m.section_gap
        return MenuLayout(panel, m.pad_x, m.row_pad, title_y, divider_top_y, rows_top_y, m.row_h, m.row_gap, divider_bot_y, hint_y)

    def _rebuild_texture(
        self,
        state: OptionsMenuState,
        rows: tuple[MenuItem, ...],
        win_size: tuple[int, int],
    ) -> None:
        """Rasteriza painel completo e envia bytes RGBA invertidos para OpenGL."""
        assert self._ctx is not None
        surface, _ = self.render_surface(state, rows, win_size)
        self.release()
        raw = pygame.image.tobytes(surface, "RGBA", True)
        self._texture = self._ctx.texture(surface.get_size(), 4, data=raw)
        self._texture.filter = (moderngl.NEAREST, moderngl.NEAREST)

    def _draw_panel(
        self,
        surface: pygame.Surface,
        state: OptionsMenuState,
        rows: Sequence[MenuItem],
        layout: MenuLayout,
    ) -> None:
        """Desenha moldura dourada, titulo, divisores, linhas e rodape contido."""
        panel = layout.panel
        pygame.draw.rect(surface, PANEL_BG_RGBA, panel)
        pygame.draw.rect(surface, PANEL_BORDER_RGBA, panel, 2)
        title_surf = self._font_title.render(state.title_text(), True, TITLE_RGB)
        surface.blit(title_surf, (panel.centerx - title_surf.get_width() // 2, layout.title_y))
        self._draw_dividers(surface, layout)
        self._draw_rows(surface, state.selected_index, rows, layout)
        hint_surf = self._font_hint.render(state.hint_text(), True, HINT_RGB)
        surface.blit(hint_surf, (panel.centerx - hint_surf.get_width() // 2, layout.hint_y))

    def _draw_dividers(self, surface: pygame.Surface, layout: MenuLayout) -> None:
        """Desenha linhas sutis separando cabecalho, corpo e rodape."""
        left = layout.panel.left + layout.pad_x
        right = layout.panel.right - layout.pad_x
        pygame.draw.line(surface, DIVIDER_RGBA, (left, layout.divider_top_y), (right, layout.divider_top_y), 1)
        pygame.draw.line(surface, DIVIDER_RGBA, (left, layout.divider_bot_y), (right, layout.divider_bot_y), 1)

    def _draw_rows(
        self,
        surface: pygame.Surface,
        selected_idx: int,
        rows: Sequence[MenuItem],
        layout: MenuLayout,
    ) -> None:
        """Desenha cada linha de opcao e grava suas coordenadas para hit-test."""
        self._row_rects = []
        inner_x = layout.panel.left + layout.pad_x
        inner_w = layout.panel.width - layout.pad_x * 2
        step = layout.row_h + layout.row_gap
        for idx, item in enumerate(rows):
            rect = pygame.Rect(inner_x, layout.rows_top_y + idx * step, inner_w, layout.row_h)
            self._row_rects.append((rect.x, rect.y, rect.width, rect.height))
            self._draw_single_row(surface, item, rect, idx == selected_idx, layout.row_pad)

    def _draw_single_row(
        self,
        surface: pygame.Surface,
        item: MenuItem,
        rect: pygame.Rect,
        is_selected: bool,
        pad: int,
    ) -> None:
        """Desenha destaque da linha selecionada, rotulo a esquerda e valor a direita."""
        if is_selected:
            pygame.draw.rect(surface, ROW_SELECTED_RGBA, rect)
            pygame.draw.rect(surface, PANEL_BORDER_RGBA, rect, 1)
        prefix = "> " if is_selected else "  "
        color = TITLE_RGB if is_selected else TEXT_RGB
        lbl = self._font_body.render(prefix + item.label, True, color)
        surface.blit(lbl, (rect.left + pad, rect.centery - lbl.get_height() // 2))
        if item.value:
            self._blit_value(surface, item, rect, pad)

    def _blit_value(self, surface: pygame.Surface, item: MenuItem, rect: pygame.Rect, pad: int) -> None:
        """Renderiza o valor alinhado a direita dentro do retangulo da linha."""
        val_txt = f"< {item.value} >" if item.adjustable else item.value
        val = self._font_body.render(val_txt, True, VALUE_RGB)
        surface.blit(val, (rect.right - val.get_width() - pad, rect.centery - val.get_height() // 2))
