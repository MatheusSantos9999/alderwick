"""Gerador de folhas de inspecao NEAREST com grade e amostras via pygame-ce."""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pygame

from config.palettes import RgbColor
from config.world import TILE_SIZE
from tools.asset_ops import ALPHA_OPAQUE, load_rgba, unique_opaque_colors
from tools.rgba_image import RgbaImage

DEFAULT_PREVIEW_SCALE: int = 2
CHECKER_SIZE_PX: int = 8
CHECKER_A_RGB: tuple[int, int, int] = (46, 46, 56)
CHECKER_B_RGB: tuple[int, int, int] = (64, 64, 76)
GRID_LINE_RGBA: tuple[int, int, int, int] = (232, 192, 74, 210)
BASELINE_RGBA: tuple[int, int, int, int] = (72, 224, 240, 215)
LABEL_BG_RGBA: tuple[int, int, int, int] = (14, 14, 22, 195)
LABEL_TEXT_RGB: tuple[int, int, int] = (244, 240, 226)
STRIP_BG_RGB: tuple[int, int, int] = (22, 20, 30)
STRIP_HEIGHT_PX: int = 44
SWATCH_SIZE_PX: int = 16
MAX_SWATCHES: int = 20


class SheetPreviewBuilder:
    """Constroi imagem de revisao visual NEAREST via pygame-ce sem Pillow nem NumPy."""

    def __init__(
        self,
        cell_w: int = TILE_SIZE,
        cell_h: int = TILE_SIZE,
        scale: int = DEFAULT_PREVIEW_SCALE,
        show_baseline: bool = False,
        baseline_margin: int = 0,
    ) -> None:
        """Configura escala de inspecao, tamanho da celula e guia de baseline."""
        self._cell_w, self._cell_h = cell_w, cell_h
        self._scale = max(1, scale)
        self._show_baseline, self._baseline_margin = show_baseline, baseline_margin
        pygame.font.init()
        self._font = pygame.font.SysFont("consolas", 11)

    def build_preview(self, rgba: RgbaImage) -> pygame.Surface:
        """Gera Surface RGBA pronta para salvar via pygame.image.save."""
        scaled_w, scaled_h = rgba.width * self._scale, rgba.height * self._scale
        canvas = self._make_checkerboard(scaled_w, scaled_h)
        sprite_surf = pygame.transform.scale(rgba.to_surface(), (scaled_w, scaled_h))
        canvas.blit(sprite_surf, (0, 0))
        self._draw_grid_and_labels(canvas, rgba.width // self._cell_w, rgba.height // self._cell_h)
        alpha_ok = all(rgba.data[i] in (0, ALPHA_OPAQUE) for i in range(3, len(rgba.data), 4))
        return self._append_palette_strip(canvas, unique_opaque_colors(rgba), alpha_ok)

    def _make_checkerboard(self, width: int, height: int) -> pygame.Surface:
        """Cria fundo xadrez opaco para evidenciar pixels transparentes."""
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        for y in range(0, height, CHECKER_SIZE_PX):
            for x in range(0, width, CHECKER_SIZE_PX):
                col = CHECKER_A_RGB if ((x // CHECKER_SIZE_PX) + (y // CHECKER_SIZE_PX)) % 2 == 0 else CHECKER_B_RGB
                pygame.draw.rect(surf, (*col, 255), (x, y, CHECKER_SIZE_PX, CHECKER_SIZE_PX))
        return surf

    def _draw_grid_and_labels(self, canvas: pygame.Surface, cols: int, rows: int) -> None:
        """Desenha linhas da grade, rotulos (r,c) e guia opcional de baseline."""
        overlay = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        cw, ch = self._cell_w * self._scale, self._cell_h * self._scale
        for r in range(rows):
            for c in range(cols):
                self._draw_cell_guides(overlay, c * cw, r * ch, cw, ch, r, c)
        canvas.blit(overlay, (0, 0))

    def _draw_cell_guides(self, overlay: pygame.Surface, x0: int, y0: int, cw: int, ch: int, row: int, col: int) -> None:
        """Desenha contorno, etiqueta (row,col) e linha de baseline de uma celula."""
        pygame.draw.rect(overlay, GRID_LINE_RGBA, (x0, y0, cw, ch), 1)
        if self._show_baseline:
            by = y0 + ch - (self._baseline_margin * self._scale) - 1
            pygame.draw.line(overlay, BASELINE_RGBA, (x0 + 1, by), (x0 + cw - 2, by), 1)
        tag = self._font.render(f"{row},{col}", True, LABEL_TEXT_RGB)
        pygame.draw.rect(overlay, LABEL_BG_RGBA, (x0 + 1, y0 + 1, tag.get_width() + 4, tag.get_height() + 2))
        overlay.blit(tag, (x0 + 3, y0 + 2))

    def _append_palette_strip(self, top_img: pygame.Surface, colors: tuple[RgbColor, ...], alpha_ok: bool) -> pygame.Surface:
        """Adiciona rodape com total de cores 32-bit, status do alfa e amostras."""
        total_w = max(top_img.get_width(), 380)
        out = pygame.Surface((total_w, top_img.get_height() + STRIP_HEIGHT_PX), pygame.SRCALPHA)
        out.fill((*STRIP_BG_RGB, 255))
        out.blit(top_img, (0, 0))
        self._draw_palette_strip(out, top_img.get_height(), colors, alpha_ok)
        return out

    def _draw_palette_strip(self, surf: pygame.Surface, y_top: int, colors: tuple[RgbColor, ...], alpha_ok: bool) -> None:
        """Desenha texto resumo e amostras representativas da gama de cores."""
        status = "Alfa OK" if alpha_ok else "ALFA INVALIDO"
        summary = f"Cores: {len(colors)} (32-bit) | {status} | {self._cell_w}x{self._cell_h} @ {self._scale}x"
        surf.blit(self._font.render(summary, True, LABEL_TEXT_RGB), (8, y_top + 4))
        for idx, rgb in enumerate(self._sample_swatches(colors)):
            sx = 8 + idx * (SWATCH_SIZE_PX + 3)
            pygame.draw.rect(surf, (*rgb, 255), (sx, y_top + 21, SWATCH_SIZE_PX, SWATCH_SIZE_PX))
            pygame.draw.rect(surf, (220, 220, 220, 255), (sx, y_top + 21, SWATCH_SIZE_PX, SWATCH_SIZE_PX), 1)

    def _sample_swatches(self, colors: tuple[RgbColor, ...]) -> tuple[RgbColor, ...]:
        """Seleciona ate MAX_SWATCHES cores distribuidas ao longo da paleta encontrada."""
        if len(colors) <= MAX_SWATCHES:
            return colors
        step = (len(colors) - 1) / float(MAX_SWATCHES - 1)
        return tuple(colors[int(round(i * step))] for i in range(MAX_SWATCHES))


def build_parser() -> argparse.ArgumentParser:
    """Cria parser CLI para gerar folha de inspecao NEAREST."""
    parser = argparse.ArgumentParser(description="Gera preview ampliado NEAREST com grade para revisao visual.")
    parser.add_argument("input", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--cell-w", type=int, default=TILE_SIZE)
    parser.add_argument("--cell-h", type=int, default=TILE_SIZE)
    parser.add_argument("--scale", type=int, default=DEFAULT_PREVIEW_SCALE)
    parser.add_argument("--show-baseline", action="store_true")
    parser.add_argument("--baseline-margin", type=int, default=0)
    return parser


def main() -> int:
    """Executa geracao de preview via CLI salvando PNG sem perdas."""
    args = build_parser().parse_args()
    builder = SheetPreviewBuilder(args.cell_w, args.cell_h, args.scale, args.show_baseline, args.baseline_margin)
    preview = builder.build_preview(load_rgba(args.input))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(preview, str(args.output))
    print(f"[OK] Preview salvo em {args.output} ({preview.get_width()}x{preview.get_height()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
