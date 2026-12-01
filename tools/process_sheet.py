"""Processador de sheets para pixel art 32-bit em Python puro + pygame-ce."""

from __future__ import annotations

import argparse
import pathlib
import sys
from dataclasses import dataclass

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.palettes import (
    COLOR_THEMES,
    DEFAULT_CHROMA_KEY_RGB,
    RgbColor,
    get_color_theme,
    hex_to_rgb,
)
from config.world import TILE_SIZE
from tools.asset_ops import (
    DEFAULT_EMISSIVE_LUMA,
    binarize_alpha,
    downscale_pixel_art,
    extract_bright_emissive_mask,
    extract_emissive_mask,
    load_rgba,
    opaque_bbox,
    quantize_to_palette,
    remove_border_background,
    save_rgba,
    unique_opaque_colors,
)
from tools.rgba_image import RgbaImage

MODE_TILE: str = "tile"
MODE_SPRITE: str = "sprite"
DEFAULT_BG_TOLERANCE: int = 48


@dataclass(frozen=True)
class ProcessConfig:
    """Parametros de corte, alinhamento e preservacao de cores de um sheet."""

    mode: str = MODE_TILE
    cols: int = 4
    rows: int = 4
    cell_w: int = TILE_SIZE
    cell_h: int = TILE_SIZE
    palette_name: str | None = None
    keep_bg: bool = False
    bg_rgb: RgbColor = DEFAULT_CHROMA_KEY_RGB
    bg_tolerance: int = DEFAULT_BG_TOLERANCE
    cell_inset: float = 0.0
    baseline_margin: int = 0
    sprite_pad_x: int = 1
    sprite_pad_top: int = 1
    emissive_luma: int = DEFAULT_EMISSIVE_LUMA


class SheetProcessor:
    """Converte imagens brutas em tilesets Hi-Bit 64x64 ou spritesheets sem jitter."""

    def __init__(self, config: ProcessConfig) -> None:
        """Armazena configuracao de processamento e resolve paleta opcional."""
        self._cfg = config
        self._theme = get_color_theme(config.palette_name) if config.palette_name else None

    def process_array(self, raw_rgba: RgbaImage) -> tuple[RgbaImage, RgbaImage | None]:
        """Executa remocao de fundo, corte/alinhamento, reducao e preservacao de cores."""
        native = self._process_sprite_sheet(raw_rgba) if self._cfg.mode == MODE_SPRITE else self._process_tile_sheet(raw_rgba)
        styled = self._apply_optional_palette(native)
        return (styled, self._build_emissive(styled))

    def _process_tile_sheet(self, raw_rgba: RgbaImage) -> RgbaImage:
        """Fatia rigidamente na grade exata preservando emendas entre tiles vizinhos."""
        canvas = self._empty_output()
        for r, c, cell in self._iter_raw_cells(raw_rgba):
            clean = cell if self._cfg.keep_bg else remove_border_background(cell, self._cfg.bg_rgb, self._cfg.bg_tolerance)
            tile = downscale_pixel_art(clean, self._cfg.cell_w, self._cfg.cell_h)
            canvas.blit(tile, c * self._cfg.cell_w, r * self._cfg.cell_h)
        return canvas

    def _process_sprite_sheet(self, raw_rgba: RgbaImage) -> RgbaImage:
        """Corrige grid drift centralizando X e alinhando a baseline inferior dos pes."""
        crops = self._extract_sprite_crops(raw_rgba)
        scale = self._shared_sprite_scale(crops)
        canvas = self._empty_output()
        for (r, c), crop in crops.items():
            canvas.blit(self._fit_sprite_into_cell(crop, scale), c * self._cfg.cell_w, r * self._cfg.cell_h)
        return canvas

    def _extract_sprite_crops(self, raw_rgba: RgbaImage) -> dict[tuple[int, int], RgbaImage]:
        """Limpa chroma-key por celula e recorta a bounding box opaca de cada quadro."""
        crops: dict[tuple[int, int], RgbaImage] = {}
        for r, c, cell in self._iter_raw_cells(raw_rgba):
            clean = cell if self._cfg.keep_bg else remove_border_background(cell, self._cfg.bg_rgb, self._cfg.bg_tolerance)
            bbox = opaque_bbox(clean)
            if bbox is not None:
                crops[(r, c)] = clean.crop(*bbox)
        return crops

    def _shared_sprite_scale(self, crops: dict[tuple[int, int], RgbaImage]) -> float:
        """Calcula fator de escala unico para todo o sheet evitando efeito sanfona."""
        if not crops:
            return 1.0
        max_w = max(crop.width for crop in crops.values())
        max_h = max(crop.height for crop in crops.values())
        avail_w = max(1, self._cfg.cell_w - self._cfg.sprite_pad_x * 2)
        avail_h = max(1, self._cfg.cell_h - self._cfg.sprite_pad_top - self._cfg.baseline_margin)
        return min(avail_w / max_w, avail_h / max_h)

    def _fit_sprite_into_cell(self, crop: RgbaImage, scale: float) -> RgbaImage:
        """Reduz um quadro pela escala compartilhada alinhando centro X e pes na base."""
        dst_w = max(1, min(self._cfg.cell_w, int(round(crop.width * scale))))
        dst_h = max(1, min(self._cfg.cell_h - self._cfg.baseline_margin, int(round(crop.height * scale))))
        sprite = downscale_pixel_art(crop, dst_w, dst_h)
        cell = RgbaImage(self._cfg.cell_w, self._cfg.cell_h)
        x0 = (self._cfg.cell_w - dst_w) // 2
        y0 = max(0, self._cfg.cell_h - self._cfg.baseline_margin - dst_h)
        cell.blit(sprite, x0, y0)
        return cell

    def _iter_raw_cells(self, rgba: RgbaImage) -> list[tuple[int, int, RgbaImage]]:
        """Divide imagem de entrada em celulas (linha, coluna) aplicando cell_inset."""
        xs = [int(i * rgba.width / self._cfg.cols) for i in range(self._cfg.cols + 1)]
        ys = [int(i * rgba.height / self._cfg.rows) for i in range(self._cfg.rows + 1)]
        return [
            (r, c, self._trim_cell_inset(rgba.crop(xs[c], ys[r], xs[c + 1], ys[r + 1])))
            for r in range(self._cfg.rows)
            for c in range(self._cfg.cols)
        ]

    def _trim_cell_inset(self, cell: RgbaImage) -> RgbaImage:
        """Recorta pequena margem perimetral da celula contra linhas de grade."""
        if self._cfg.cell_inset <= 0.0:
            return cell
        dy = min(cell.height // 4, int(round(cell.height * self._cfg.cell_inset)))
        dx = min(cell.width // 4, int(round(cell.width * self._cfg.cell_inset)))
        return cell.crop(dx, dy, cell.width - dx, cell.height - dy)

    def _empty_output(self) -> RgbaImage:
        """Aloca buffer transparente com o tamanho nativo final do sheet."""
        return RgbaImage(self._cfg.cols * self._cfg.cell_w, self._cfg.rows * self._cfg.cell_h)

    def _apply_optional_palette(self, rgba: RgbaImage) -> RgbaImage:
        """Preserva cores originais ricas (padrao) ou quantiza se --palette for pedido."""
        return quantize_to_palette(rgba, self._theme.colors) if self._theme is not None else binarize_alpha(rgba)

    def _build_emissive(self, styled: RgbaImage) -> RgbaImage | None:
        """Extrai mascara emissiva por tema (quando definido) ou por brilho 32-bit."""
        if self._theme is not None and self._theme.emissive_indices:
            return extract_emissive_mask(styled, self._theme.emissive_colors())
        return extract_bright_emissive_mask(styled, self._cfg.emissive_luma)


def build_parser() -> argparse.ArgumentParser:
    """Cria parser CLI para fatiamento de tilesets 64x64 e spritesheets."""
    parser = argparse.ArgumentParser(description="Processa sheets para pixel art 32-bit.")
    parser.add_argument("input", type=pathlib.Path, help="Imagem bruta (PNG/JPG).")
    parser.add_argument("output", type=pathlib.Path, help="PNG nativo processado de saida.")
    parser.add_argument("--mode", choices=(MODE_TILE, MODE_SPRITE), default=MODE_TILE)
    parser.add_argument("--cols", type=int, default=4)
    parser.add_argument("--rows", type=int, default=4)
    _add_format_args(parser)
    return parser


def _add_format_args(parser: argparse.ArgumentParser) -> None:
    """Registra argumentos de celula, chroma-key, paleta opcional e emissivo."""
    pal_choices = ("none", *sorted(COLOR_THEMES))
    parser.add_argument("--cell-w", type=int, default=TILE_SIZE)
    parser.add_argument("--cell-h", type=int, default=TILE_SIZE)
    parser.add_argument("--palette", choices=pal_choices, default="none")
    parser.add_argument("--keep-bg", action="store_true")
    parser.add_argument("--bg-hex", default="FF00FF")
    parser.add_argument("--bg-tolerance", type=int, default=DEFAULT_BG_TOLERANCE)
    parser.add_argument("--cell-inset", type=float, default=0.0)
    parser.add_argument("--baseline-margin", type=int, default=0)
    parser.add_argument("--emit-emissive", type=pathlib.Path, default=None)


def config_from_args(args: argparse.Namespace) -> ProcessConfig:
    """Converte argumentos CLI em ProcessConfig imutavel."""
    pal = None if args.palette == "none" else args.palette
    return ProcessConfig(
        mode=args.mode, cols=args.cols, rows=args.rows, cell_w=args.cell_w, cell_h=args.cell_h,
        palette_name=pal, keep_bg=args.keep_bg, bg_rgb=hex_to_rgb(args.bg_hex),
        bg_tolerance=args.bg_tolerance, cell_inset=args.cell_inset, baseline_margin=args.baseline_margin,
    )


def main() -> int:
    """Executa o processamento via linha de comando e imprime resumo de cores."""
    args = build_parser().parse_args()
    cfg = config_from_args(args)
    out, emissive = SheetProcessor(cfg).process_array(load_rgba(args.input))
    save_rgba(out, args.output)
    if args.emit_emissive is not None and emissive is not None:
        save_rgba(emissive, args.emit_emissive)
    pal_tag = cfg.palette_name or "livre (32-bit)"
    print(f"[OK] {args.output} ({out.width}x{out.height}) | modo={cfg.mode} | cores={len(unique_opaque_colors(out))} | paleta={pal_tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
