"""Gerador de folhas de inspecao NEAREST com grade, coordenadas e amostras de cor."""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np
from PIL import Image, ImageDraw

from config.palettes import RgbColor
from config.world import TILE_SIZE
from tools.asset_ops import ALPHA_OPAQUE, load_rgba, unique_opaque_colors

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
    """Constroi imagem de revisao visual NEAREST com grade, indices e amostras de cor."""

    def __init__(
        self,
        cell_w: int = TILE_SIZE,
        cell_h: int = TILE_SIZE,
        scale: int = DEFAULT_PREVIEW_SCALE,
        show_baseline: bool = False,
        baseline_margin: int = 0,
    ) -> None:
        """Configura escala de inspecao, tamanho da celula e guia de baseline.

        Args:
            cell_w: Largura nativa da celula em pixels (padrao 32).
            cell_h: Altura nativa da celula em pixels (padrao 32).
            scale: Fator inteiro de ampliacao NEAREST (padrao 3x para 32x32).
            show_baseline: Se True, desenha linha ciano de baseline em cada celula.
            baseline_margin: Margem inferior da baseline em pixels nativos.
        """
        self._cell_w = cell_w
        self._cell_h = cell_h
        self._scale = max(1, scale)
        self._show_baseline = show_baseline
        self._baseline_margin = baseline_margin

    def build_preview(self, rgba: np.ndarray) -> Image.Image:
        """Gera imagem PIL RGBA pronta para salvar e revisar pixel a pixel.

        Args:
            rgba: Array RGBA uint8 da folha nativa processada.

        Returns:
            PIL.Image em modo RGBA com xadrez, grade, rotulos e barra resumo.
        """
        h, w = rgba.shape[:2]
        scaled_w, scaled_h = w * self._scale, h * self._scale
        canvas = self._make_checkerboard(scaled_w, scaled_h)
        sprite_img = Image.fromarray(rgba, mode="RGBA").resize((scaled_w, scaled_h), Image.Resampling.NEAREST)
        canvas.alpha_composite(sprite_img)
        self._draw_grid_and_labels(canvas, w // self._cell_w, h // self._cell_h)
        alpha_ok = not bool(np.any((rgba[..., 3] != 0) & (rgba[..., 3] != ALPHA_OPAQUE)))
        return self._append_palette_strip(canvas, unique_opaque_colors(rgba), alpha_ok)

    def _make_checkerboard(self, width: int, height: int) -> Image.Image:
        """Cria fundo xadrez opaco para evidenciar pixels transparentes.

        Args:
            width: Largura em pixels da area ampliada.
            height: Altura em pixels da area ampliada.

        Returns:
            PIL.Image RGBA com padrao xadrez.
        """
        ys = np.arange(height)[:, None] // CHECKER_SIZE_PX
        xs = np.arange(width)[None, :] // CHECKER_SIZE_PX
        parity = ((ys + xs) & 1) == 0
        arr = np.empty((height, width, 4), dtype=np.uint8)
        arr[parity] = (*CHECKER_A_RGB, 255)
        arr[~parity] = (*CHECKER_B_RGB, 255)
        return Image.fromarray(arr, mode="RGBA")

    def _draw_grid_and_labels(self, canvas: Image.Image, cols: int, rows: int) -> None:
        """Desenha linhas da grade, rotulos (r,c) e guia opcional de baseline.

        Args:
            canvas: Imagem RGBA ampliada mutavel.
            cols: Quantidade de colunas.
            rows: Quantidade de linhas.
        """
        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        cw, ch = self._cell_w * self._scale, self._cell_h * self._scale
        for r in range(rows):
            for c in range(cols):
                self._draw_cell_guides(draw, c * cw, r * ch, cw, ch, r, c)
        canvas.alpha_composite(overlay)

    def _draw_cell_guides(
        self,
        draw: ImageDraw.ImageDraw,
        x0: int,
        y0: int,
        cw: int,
        ch: int,
        row: int,
        col: int,
    ) -> None:
        """Desenha contorno, etiqueta (row,col) e linha de baseline de uma celula."""
        draw.rectangle((x0, y0, x0 + cw - 1, y0 + ch - 1), outline=GRID_LINE_RGBA, width=1)
        if self._show_baseline:
            by = y0 + ch - (self._baseline_margin * self._scale) - 1
            draw.line((x0 + 1, by, x0 + cw - 2, by), fill=BASELINE_RGBA, width=1)
        tag = f"{row},{col}"
        draw.rectangle((x0 + 1, y0 + 1, x0 + 6 + len(tag) * 6, y0 + 13), fill=LABEL_BG_RGBA)
        draw.text((x0 + 3, y0 + 2), tag, fill=(*LABEL_TEXT_RGB, 255))

    def _append_palette_strip(
        self,
        top_img: Image.Image,
        colors: tuple[RgbColor, ...],
        alpha_ok: bool,
    ) -> Image.Image:
        """Adiciona rodape com total de cores 32-bit, status do alfa e amostras.

        Args:
            top_img: Folha ampliada com grade.
            colors: Cores opacas unicas encontradas na folha.
            alpha_ok: True se todos os pixels possuem alfa 0 ou 255.

        Returns:
            Imagem final combinada.
        """
        total_w = max(top_img.width, 380)
        out = Image.new("RGBA", (total_w, top_img.height + STRIP_HEIGHT_PX), (*STRIP_BG_RGB, 255))
        out.paste(top_img, (0, 0))
        self._draw_palette_strip(ImageDraw.Draw(out), top_img.height, colors, alpha_ok)
        return out

    def _draw_palette_strip(
        self,
        draw: ImageDraw.ImageDraw,
        y_top: int,
        colors: tuple[RgbColor, ...],
        alpha_ok: bool,
    ) -> None:
        """Desenha texto resumo e amostras representativas da gama de cores."""
        status = "Alfa OK" if alpha_ok else "ALFA INVALIDO"
        summary = f"Cores: {len(colors)} (32-bit) | {status} | {self._cell_w}x{self._cell_h} @ {self._scale}x"
        draw.text((8, y_top + 4), summary, fill=(*LABEL_TEXT_RGB, 255))
        for idx, rgb in enumerate(self._sample_swatches(colors)):
            sx = 8 + idx * (SWATCH_SIZE_PX + 3)
            draw.rectangle((sx, y_top + 21, sx + SWATCH_SIZE_PX, y_top + 21 + SWATCH_SIZE_PX), fill=(*rgb, 255), outline=(220, 220, 220, 255))

    def _sample_swatches(self, colors: tuple[RgbColor, ...]) -> tuple[RgbColor, ...]:
        """Seleciona ate MAX_SWATCHES cores distribuidas ao longo da paleta encontrada."""
        if len(colors) <= MAX_SWATCHES:
            return colors
        indices = np.linspace(0, len(colors) - 1, MAX_SWATCHES, dtype=int)
        return tuple(colors[int(i)] for i in indices)


def build_parser() -> argparse.ArgumentParser:
    """Cria parser CLI para gerar folha de inspecao NEAREST.

    Returns:
        Instancia argparse.ArgumentParser.
    """
    parser = argparse.ArgumentParser(description="Gera preview ampliado NEAREST com grade para revisao visual.")
    parser.add_argument("input", type=pathlib.Path, help="PNG nativo processado.")
    parser.add_argument("output", type=pathlib.Path, help="PNG de preview ampliado de saida.")
    parser.add_argument("--cell-w", type=int, default=TILE_SIZE, help="Largura da celula nativa (padrao 64).")
    parser.add_argument("--cell-h", type=int, default=TILE_SIZE, help="Altura da celula nativa (padrao 64).")
    parser.add_argument("--scale", type=int, default=DEFAULT_PREVIEW_SCALE, help="Escala inteira NEAREST (padrao 2).")
    parser.add_argument("--show-baseline", action="store_true", help="Exibe linha ciano de baseline dos pes.")
    parser.add_argument("--baseline-margin", type=int, default=0, help="Margem inferior da baseline em px nativos.")
    return parser


def main() -> int:
    """Executa geracao de preview via CLI salvando PNG sem perdas.

    Returns:
        Codigo de saida 0.
    """
    args = build_parser().parse_args()
    builder = SheetPreviewBuilder(args.cell_w, args.cell_h, args.scale, args.show_baseline, args.baseline_margin)
    preview = builder.build_preview(load_rgba(args.input))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    preview.save(args.output, format="PNG")
    print(f"[OK] Preview gerado: {args.output} ({preview.width}x{preview.height})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
