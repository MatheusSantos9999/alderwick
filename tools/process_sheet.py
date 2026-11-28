"""Processador de sheets do Nano Banana para pixel art 32-bit (modo tile e sprite)."""

from __future__ import annotations

import argparse
import pathlib
import sys
from dataclasses import dataclass

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np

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

MODE_TILE: str = "tile"
MODE_SPRITE: str = "sprite"
DEFAULT_BG_TOLERANCE: int = 48


@dataclass(frozen=True)
class ProcessConfig:
    """Parametros de corte, alinhamento e preservacao de cores de um sheet Nano Banana."""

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
    """Converte imagens brutas de IA em tilesets Hi-Bit 64x64 ou spritesheets sem jitter."""

    def __init__(self, config: ProcessConfig) -> None:
        """Armazena a configuracao de processamento e resolve paleta opcional.

        Args:
            config: Parametros de modo, grade, fundo e paleta opcional.
        """
        self._cfg = config
        self._theme = get_color_theme(config.palette_name) if config.palette_name else None

    def process_array(self, raw_rgba: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
        """Executa remocao de fundo, corte/alinhamento, reducao e preservacao de cores.

        Args:
            raw_rgba: Imagem bruta RGBA (H, W, 4) vinda do Nano Banana.

        Returns:
            Par (sheet_nativo_rgba, mascara_emissiva_opcional).
        """
        if self._cfg.mode == MODE_SPRITE:
            native = self._process_sprite_sheet(raw_rgba)
        else:
            native = self._process_tile_sheet(raw_rgba)
        styled = self._apply_optional_palette(native)
        emissive = self._build_emissive(styled)
        return (styled, emissive)

    def _process_tile_sheet(self, raw_rgba: np.ndarray) -> np.ndarray:
        """Fatia rigidamente na grade exata preservando emendas entre tiles vizinhos.

        Args:
            raw_rgba: Imagem bruta RGBA.

        Returns:
            Tileset reduzido na resolucao nativa (rows*cell_h, cols*cell_w, 4).
        """
        canvas = self._empty_output()
        for r, c, cell in self._iter_raw_cells(raw_rgba):
            clean = cell if self._cfg.keep_bg else remove_border_background(cell, self._cfg.bg_rgb, self._cfg.bg_tolerance)
            tile = downscale_pixel_art(clean, self._cfg.cell_w, self._cfg.cell_h)
            self._blit_cell(canvas, tile, r, c)
        return canvas

    def _process_sprite_sheet(self, raw_rgba: np.ndarray) -> np.ndarray:
        """Corrige grid drift centralizando X e alinhando a baseline inferior dos pes.

        Args:
            raw_rgba: Spritesheet bruto RGBA.

        Returns:
            Spritesheet alinhado sem tremor vertical ou escala pulsante.
        """
        crops = self._extract_sprite_crops(raw_rgba)
        scale = self._shared_sprite_scale(crops)
        canvas = self._empty_output()
        for (r, c), crop in crops.items():
            fitted = self._fit_sprite_into_cell(crop, scale)
            self._blit_cell(canvas, fitted, r, c)
        return canvas

    def _extract_sprite_crops(self, raw_rgba: np.ndarray) -> dict[tuple[int, int], np.ndarray]:
        """Limpa chroma-key por celula e recorta a bounding box opaca de cada quadro.

        Args:
            raw_rgba: Spritesheet bruto RGBA.

        Returns:
            Mapa (linha, coluna) -> recorte opaco RGBA.
        """
        crops: dict[tuple[int, int], np.ndarray] = {}
        for r, c, cell in self._iter_raw_cells(raw_rgba):
            clean = cell if self._cfg.keep_bg else remove_border_background(cell, self._cfg.bg_rgb, self._cfg.bg_tolerance)
            bbox = opaque_bbox(clean)
            if bbox is not None:
                x0, y0, x1, y1 = bbox
                crops[(r, c)] = clean[y0:y1, x0:x1]
        return crops

    def _shared_sprite_scale(self, crops: dict[tuple[int, int], np.ndarray]) -> float:
        """Calcula fator de escala unico para todo o sheet evitando efeito sanfona.

        Args:
            crops: Recortes opacos de todos os quadros nao vazios.

        Returns:
            Escala uniforme positiva aplicada a todos os quadros.
        """
        if not crops:
            return 1.0
        max_w = max(crop.shape[1] for crop in crops.values())
        max_h = max(crop.shape[0] for crop in crops.values())
        avail_w = max(1, self._cfg.cell_w - self._cfg.sprite_pad_x * 2)
        avail_h = max(1, self._cfg.cell_h - self._cfg.sprite_pad_top - self._cfg.baseline_margin)
        return min(avail_w / max_w, avail_h / max_h)

    def _fit_sprite_into_cell(self, crop: np.ndarray, scale: float) -> np.ndarray:
        """Reduz um quadro pela escala compartilhada alinhando centro X e pes na base.

        Args:
            crop: Recorte opaco RGBA do quadro.
            scale: Fator de escala compartilhado do sheet.

        Returns:
            Celula nativa (cell_h, cell_w, 4) pronta para composicao.
        """
        dst_w = max(1, min(self._cfg.cell_w, int(round(crop.shape[1] * scale))))
        dst_h = max(1, min(self._cfg.cell_h - self._cfg.baseline_margin, int(round(crop.shape[0] * scale))))
        sprite = downscale_pixel_art(crop, dst_w, dst_h)
        cell = np.zeros((self._cfg.cell_h, self._cfg.cell_w, 4), dtype=np.uint8)
        x0 = (self._cfg.cell_w - dst_w) // 2
        y0 = max(0, self._cfg.cell_h - self._cfg.baseline_margin - dst_h)
        cell[y0 : y0 + dst_h, x0 : x0 + dst_w] = sprite
        return cell

    def _iter_raw_cells(self, rgba: np.ndarray) -> list[tuple[int, int, np.ndarray]]:
        """Divide imagem de entrada em celulas (linha, coluna) aplicando cell_inset.

        Args:
            rgba: Imagem completa RGBA.

        Returns:
            Lista ordenada de tuplas (row, col, fatia_rgba).
        """
        h, w = rgba.shape[:2]
        xs = np.linspace(0, w, self._cfg.cols + 1, dtype=np.int32)
        ys = np.linspace(0, h, self._cfg.rows + 1, dtype=np.int32)
        return [
            (r, c, self._trim_cell_inset(rgba[ys[r] : ys[r + 1], xs[c] : xs[c + 1]]))
            for r in range(self._cfg.rows)
            for c in range(self._cfg.cols)
        ]

    def _trim_cell_inset(self, cell: np.ndarray) -> np.ndarray:
        """Recorta pequena margem perimetral da celula para eliminar linhas de grade da IA.

        Args:
            cell: Fatia bruta da celula RGBA.

        Returns:
            Celula recortada (ou original se cell_inset <= 0).
        """
        if self._cfg.cell_inset <= 0.0:
            return cell
        h, w = cell.shape[:2]
        dy = min(h // 4, int(round(h * self._cfg.cell_inset)))
        dx = min(w // 4, int(round(w * self._cfg.cell_inset)))
        return cell[dy : h - dy, dx : w - dx]

    def _empty_output(self) -> np.ndarray:
        """Aloca buffer transparente com o tamanho nativo final do sheet.

        Returns:
            Array zeros uint8 (rows*cell_h, cols*cell_w, 4).
        """
        out_h = self._cfg.rows * self._cfg.cell_h
        out_w = self._cfg.cols * self._cfg.cell_w
        return np.zeros((out_h, out_w, 4), dtype=np.uint8)

    def _blit_cell(self, canvas: np.ndarray, cell: np.ndarray, row: int, col: int) -> None:
        """Copia uma celula processada para sua posicao (row, col) no sheet final.

        Args:
            canvas: Buffer de destino mutavel.
            cell: Celula nativa (cell_h, cell_w, 4).
            row: Indice da linha.
            col: Indice da coluna.
        """
        y0, x0 = row * self._cfg.cell_h, col * self._cfg.cell_w
        canvas[y0 : y0 + self._cfg.cell_h, x0 : x0 + self._cfg.cell_w] = cell

    def _apply_optional_palette(self, rgba: np.ndarray) -> np.ndarray:
        """Preserva cores originais ricas (padrao) ou quantiza se --palette for pedido.

        Args:
            rgba: Sheet nativo RGBA.

        Returns:
            Sheet com alfa estritamente binario e cores ricas preservadas.
        """
        if self._theme is not None:
            return quantize_to_palette(rgba, self._theme.colors)
        return binarize_alpha(rgba)

    def _build_emissive(self, styled: np.ndarray) -> np.ndarray | None:
        """Extrai mascara emissiva por tema (quando definido) ou por brilho 32-bit.

        Args:
            styled: Sheet processado final.

        Returns:
            Array RGBA emissivo pronto para emissive_tex.
        """
        if self._theme is not None and self._theme.emissive_indices:
            return extract_emissive_mask(styled, self._theme.emissive_colors())
        return extract_bright_emissive_mask(styled, self._cfg.emissive_luma)


def build_parser() -> argparse.ArgumentParser:
    """Cria parser CLI para fatiamento de tilesets 64x64 e spritesheets Nano Banana.

    Returns:
        Instancia configurada de argparse.ArgumentParser.
    """
    parser = argparse.ArgumentParser(description="Processa sheets Nano Banana para pixel art 32-bit.")
    parser.add_argument("input", type=pathlib.Path, help="Imagem bruta (PNG/JPG) gerada no Nano Banana.")
    parser.add_argument("output", type=pathlib.Path, help="PNG nativo processado de saida.")
    parser.add_argument("--mode", choices=(MODE_TILE, MODE_SPRITE), default=MODE_TILE, help="tile=grade rigida; sprite=centraliza X e alinha baseline.")
    parser.add_argument("--cols", type=int, default=4, help="Numero de colunas da grade de entrada.")
    parser.add_argument("--rows", type=int, default=4, help="Numero de linhas da grade de entrada.")
    _add_format_args(parser)
    return parser


def _add_format_args(parser: argparse.ArgumentParser) -> None:
    """Registra argumentos de celula, chroma-key, paleta opcional e emissivo."""
    pal_choices = ("none", *sorted(COLOR_THEMES))
    parser.add_argument("--cell-w", type=int, default=TILE_SIZE, help="Largura nativa da celula em px (padrao 64).")
    parser.add_argument("--cell-h", type=int, default=TILE_SIZE, help="Altura nativa da celula em px (padrao 64).")
    parser.add_argument("--palette", choices=pal_choices, default="none", help="Tema cromatico opcional (padrao none = cores livres).")
    parser.add_argument("--keep-bg", action="store_true", help="Nao remove fundo (ideal para tilesets opacos).")
    parser.add_argument("--bg-hex", default="FF00FF", help="Cor hex chroma-key do fundo (padrao FF00FF).")
    parser.add_argument("--bg-tolerance", type=int, default=DEFAULT_BG_TOLERANCE, help="Tolerancia RGB do chroma-key.")
    parser.add_argument("--cell-inset", type=float, default=0.0, help="Fracao (ex.: 0.03) cortada das bordas contra linhas de grade.")
    parser.add_argument("--baseline-margin", type=int, default=0, help="Margem inferior da baseline no modo sprite.")
    parser.add_argument("--emit-emissive", type=pathlib.Path, default=None, help="Caminho opcional para salvar mascara emissiva.")


def config_from_args(args: argparse.Namespace) -> ProcessConfig:
    """Converte argumentos CLI em ProcessConfig imutavel.

    Args:
        args: Namespace retornado pelo argparse.

    Returns:
        Instancia ProcessConfig validada.
    """
    pal = None if args.palette == "none" else args.palette
    return ProcessConfig(
        mode=args.mode, cols=args.cols, rows=args.rows, cell_w=args.cell_w, cell_h=args.cell_h,
        palette_name=pal, keep_bg=args.keep_bg, bg_rgb=hex_to_rgb(args.bg_hex),
        bg_tolerance=args.bg_tolerance, cell_inset=args.cell_inset, baseline_margin=args.baseline_margin,
    )


def main() -> int:
    """Executa o processamento via linha de comando e imprime resumo de cores.

    Returns:
        Codigo de saida 0 em caso de sucesso.
    """
    args = build_parser().parse_args()
    cfg = config_from_args(args)
    out, emissive = SheetProcessor(cfg).process_array(load_rgba(args.input))
    save_rgba(out, args.output)
    if args.emit_emissive is not None and emissive is not None:
        save_rgba(emissive, args.emit_emissive)
    pal_tag = cfg.palette_name or "livre (32-bit)"
    print(f"[OK] {args.output} ({out.shape[1]}x{out.shape[0]}) | modo={cfg.mode} | cores={len(unique_opaque_colors(out))} | paleta={pal_tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
