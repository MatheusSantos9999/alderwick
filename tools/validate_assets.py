"""Validador de assets Hi-Bit 2D em Python puro + pygame-ce (sem NumPy/Pillow)."""

from __future__ import annotations

import argparse
import math
import pathlib
import sys
from dataclasses import dataclass

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.palettes import COLOR_THEMES, get_color_theme
from config.world import TILE_SIZE
from tools.asset_ops import ALPHA_OPAQUE, load_rgba, opaque_bbox, unique_opaque_colors
from tools.rgba_image import RgbaImage

DEFAULT_TILING_THRESHOLD: float = 48.0
MIN_TILING_STRIP_PX: int = 3
MAX_TILING_STRIP_PX: int = 5
TILING_AXIS_BOTH: str = "both"
TILING_AXIS_H: str = "h"
TILING_AXIS_V: str = "v"


@dataclass(frozen=True)
class ValidationConfig:
    """Regras ativadas na validacao de um tileset ou spritesheet Hi-Bit 2D."""

    cell_w: int = TILE_SIZE
    cell_h: int = TILE_SIZE
    max_colors: int = 0
    palette_name: str | None = None
    check_baseline: bool = False
    baseline_tol: int = 0
    check_tiling: bool = False
    tiling_axis: str = TILING_AXIS_BOTH
    tiling_threshold: float = DEFAULT_TILING_THRESHOLD
    tiling_cells: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True)
class ValidationReport:
    """Resultado consolidado da validacao de um asset Hi-Bit 2D."""

    passed: bool
    width: int
    height: int
    opaque_colors: int
    errors: tuple[str, ...]


class AssetValidator:
    """Aplica todas as checagens tecnicas exigidas antes de aceitar um asset."""

    def __init__(self, config: ValidationConfig) -> None:
        """Armazena criterios de validacao do asset."""
        self._cfg = config

    def validate_array(self, rgba: RgbaImage) -> ValidationReport:
        """Valida RgbaImage retornando relatorio estruturado com erros detalhados."""
        w, h = rgba.width, rgba.height
        errors: list[str] = []
        colors = unique_opaque_colors(rgba)
        self._check_dimensions(w, h, errors)
        self._check_binary_alpha(rgba, errors)
        self._check_optional_color_rules(colors, errors)
        if w > 0 and h > 0 and w % self._cfg.cell_w == 0 and h % self._cfg.cell_h == 0:
            self._check_cell_rules(rgba, errors)
        return ValidationReport(not errors, w, h, len(colors), tuple(errors))

    def _check_dimensions(self, width: int, height: int, errors: list[str]) -> None:
        """Verifica se largura e altura sao multiplos exatos da celula alvo."""
        if width <= 0 or height <= 0:
            errors.append(f"Dimensoes invalidas: {width}x{height}")
        if width % self._cfg.cell_w != 0 or height % self._cfg.cell_h != 0:
            errors.append(f"Dimensao {width}x{height} nao e multipla de {self._cfg.cell_w}x{self._cfg.cell_h}")

    def _check_binary_alpha(self, rgba: RgbaImage, errors: list[str]) -> None:
        """Garante alfa estritamente binario (apenas 0 ou 255, sem anti-aliasing)."""
        d = rgba.data
        bad = sum(1 for i in range(3, len(d), 4) if d[i] != 0 and d[i] != ALPHA_OPAQUE)
        if bad > 0:
            errors.append(f"Alfa nao binario detectado: {bad} pixel(s) com alfa entre 1 e 254")

    def _check_optional_color_rules(self, colors: tuple[tuple[int, int, int], ...], errors: list[str]) -> None:
        """Aplica teto de cores ou paleta nominal apenas se explicitamente solicitados."""
        if self._cfg.max_colors > 0 and len(colors) > self._cfg.max_colors:
            errors.append(f"Excesso de cores opacas: {len(colors)} (max {self._cfg.max_colors})")
        if self._cfg.palette_name is not None:
            allowed = set(get_color_theme(self._cfg.palette_name).colors)
            foreign = [c for c in colors if c not in allowed]
            if foreign:
                errors.append(f"{len(foreign)} cor(es) fora do tema '{self._cfg.palette_name}'")

    def _check_cell_rules(self, rgba: RgbaImage, errors: list[str]) -> None:
        """Dispara validacoes opcionais por celula (baseline de sprites e emendas de tiles)."""
        if self._cfg.check_baseline:
            self._check_sprite_baselines(rgba, errors)
        if self._cfg.check_tiling:
            self._check_seamless_edges(rgba, errors)

    def _check_sprite_baselines(self, rgba: RgbaImage, errors: list[str]) -> None:
        """Confirma que todos os quadros nao vazios compartilham a mesma linha dos pes."""
        bottoms = self._collect_cell_bottoms(rgba)
        if not bottoms:
            errors.append("Nenhum quadro opaco encontrado para validar baseline")
            return
        vals = sorted(bottoms.values())
        ref = vals[len(vals) // 2]
        for (r, c), bot in bottoms.items():
            if abs(bot - ref) > self._cfg.baseline_tol:
                errors.append(f"Desvio de baseline em ({r},{c}): base={bot}px, esperado={ref}px (tol {self._cfg.baseline_tol})")

    def _collect_cell_bottoms(self, rgba: RgbaImage) -> dict[tuple[int, int], int]:
        """Mede a coordenada Y do pixel opaco mais baixo de cada celula nao vazia."""
        rows, cols = rgba.height // self._cfg.cell_h, rgba.width // self._cfg.cell_w
        out: dict[tuple[int, int], int] = {}
        for r in range(rows):
            for c in range(cols):
                bbox = opaque_bbox(self._slice_cell(rgba, r, c))
                if bbox is not None:
                    out[(r, c)] = bbox[3] - 1
        return out

    def _check_seamless_edges(self, rgba: RgbaImage, errors: list[str]) -> None:
        """Verifica compatibilidade linha-a-linha nas faixas de borda de tiles continuos."""
        for r, c in self._tiling_targets(rgba):
            cell = self._slice_cell(rgba, r, c)
            if opaque_bbox(cell) is not None:
                self._validate_single_tile_edges(cell, r, c, errors)

    def _tiling_targets(self, rgba: RgbaImage) -> list[tuple[int, int]]:
        """Retorna lista de celulas (row, col) submetidas a checagem de emenda."""
        rows, cols = rgba.height // self._cfg.cell_h, rgba.width // self._cfg.cell_w
        if self._cfg.tiling_cells:
            return [(r, c) for r, c in self._cfg.tiling_cells if 0 <= r < rows and 0 <= c < cols]
        return [(r, c) for r in range(rows) for c in range(cols)]

    def _validate_single_tile_edges(self, cell: RgbaImage, r: int, c: int, errors: list[str]) -> None:
        """Avalia perfil mediano das bordas esquerda/direita e topo/base de um tile."""
        strip = max(MIN_TILING_STRIP_PX, min(MAX_TILING_STRIP_PX, min(cell.height, cell.width) // 10))
        if self._cfg.tiling_axis in (TILING_AXIS_BOTH, TILING_AXIS_H):
            h_diff = _horizontal_edge_delta(cell, strip)
            if h_diff > self._cfg.tiling_threshold:
                errors.append(f"Emenda horizontal brusca em ({r},{c}): delta={h_diff:.1f} > {self._cfg.tiling_threshold:.1f}")
        if self._cfg.tiling_axis in (TILING_AXIS_BOTH, TILING_AXIS_V):
            v_diff = _vertical_edge_delta(cell, strip)
            if v_diff > self._cfg.tiling_threshold:
                errors.append(f"Emenda vertical brusca em ({r},{c}): delta={v_diff:.1f} > {self._cfg.tiling_threshold:.1f}")

    def _slice_cell(self, rgba: RgbaImage, row: int, col: int) -> RgbaImage:
        """Recorta uma celula (row, col) do RgbaImage."""
        x0, y0 = col * self._cfg.cell_w, row * self._cfg.cell_h
        return rgba.crop(x0, y0, x0 + self._cfg.cell_w, y0 + self._cfg.cell_h)


def _median_rgb(samples: list[tuple[int, int, int, int]]) -> tuple[float, float, float]:
    """Calcula mediana por canal RGB de uma faixa curta de pixels."""
    n = len(samples)
    mid = n // 2
    rs = sorted(p[0] for p in samples)
    gs = sorted(p[1] for p in samples)
    bs = sorted(p[2] for p in samples)
    if n % 2 == 1:
        return (float(rs[mid]), float(gs[mid]), float(bs[mid]))
    return ((rs[mid - 1] + rs[mid]) * 0.5, (gs[mid - 1] + gs[mid]) * 0.5, (bs[mid - 1] + bs[mid]) * 0.5)


def _pair_edge_score(sa: list[tuple[int, int, int, int]], sb: list[tuple[int, int, int, int]], aa: int, ab: int) -> float:
    """Pontua diferenca entre duas faixas de borda considerando canal alfa."""
    if (aa == 0) != (ab == 0):
        return 255.0
    if aa == 0 and ab == 0:
        return 0.0
    ma, mb = _median_rgb(sa), _median_rgb(sb)
    return math.sqrt((ma[0] - mb[0]) ** 2 + (ma[1] - mb[1]) ** 2 + (ma[2] - mb[2]) ** 2)


def _horizontal_edge_delta(cell: RgbaImage, strip: int) -> float:
    """Compara faixas esquerda e direita linha-a-linha de um tile."""
    w, h = cell.width, cell.height
    total = 0.0
    for y in range(h):
        left = [cell.get(x, y) for x in range(strip)]
        right = [cell.get(w - strip + x, y) for x in range(strip)]
        total += _pair_edge_score(left, right, cell.get(0, y)[3], cell.get(w - 1, y)[3])
    return total / max(1, h)


def _vertical_edge_delta(cell: RgbaImage, strip: int) -> float:
    """Compara faixas superior e inferior coluna-a-coluna de um tile."""
    w, h = cell.width, cell.height
    total = 0.0
    for x in range(w):
        top = [cell.get(x, y) for y in range(strip)]
        bot = [cell.get(x, h - strip + y) for y in range(strip)]
        total += _pair_edge_score(top, bot, cell.get(x, 0)[3], cell.get(x, h - 1)[3])
    return total / max(1, w)


def parse_tiling_cells(spec: str) -> tuple[tuple[int, int], ...]:
    """Interpreta lista de celulas 'r,c;r,c' passada via --tiling-cells."""
    if not spec.strip():
        return ()
    pairs: list[tuple[int, int]] = []
    for token in spec.split(";"):
        r_str, c_str = token.strip().split(",")
        pairs.append((int(r_str), int(c_str)))
    return tuple(pairs)


def build_parser() -> argparse.ArgumentParser:
    """Cria parser CLI para validacao completa de tilesets 64x64 e spritesheets."""
    parser = argparse.ArgumentParser(description="Valida assets Hi-Bit 2D de Alderwick antes do uso no jogo.")
    parser.add_argument("input", type=pathlib.Path)
    parser.add_argument("--cell-w", type=int, default=TILE_SIZE)
    parser.add_argument("--cell-h", type=int, default=TILE_SIZE)
    parser.add_argument("--palette", choices=("none", *sorted(COLOR_THEMES)), default="none")
    _add_check_flags(parser)
    return parser


def _add_check_flags(parser: argparse.ArgumentParser) -> None:
    """Registra flags opcionais de limite de cores, baseline e emenda continua."""
    parser.add_argument("--max-colors", type=int, default=0)
    parser.add_argument("--check-baseline", action="store_true")
    parser.add_argument("--baseline-tol", type=int, default=0)
    parser.add_argument("--check-tiling", action="store_true")
    parser.add_argument("--tiling-axis", choices=(TILING_AXIS_BOTH, TILING_AXIS_H, TILING_AXIS_V), default=TILING_AXIS_BOTH)
    parser.add_argument("--tiling-threshold", type=float, default=DEFAULT_TILING_THRESHOLD)
    parser.add_argument("--tiling-cells", default="")


def config_from_args(args: argparse.Namespace) -> ValidationConfig:
    """Converte argumentos CLI em ValidationConfig imutavel."""
    return ValidationConfig(
        cell_w=args.cell_w, cell_h=args.cell_h, max_colors=args.max_colors,
        palette_name=None if args.palette == "none" else args.palette,
        check_baseline=args.check_baseline, baseline_tol=args.baseline_tol,
        check_tiling=args.check_tiling, tiling_axis=args.tiling_axis, tiling_threshold=args.tiling_threshold,
        tiling_cells=parse_tiling_cells(args.tiling_cells),
    )


def main() -> int:
    """Executa validacao CLI imprimindo relatorio PASS/FAIL e retornando 0 ou 1."""
    args = build_parser().parse_args()
    cfg = config_from_args(args)
    report = AssetValidator(cfg).validate_array(load_rgba(args.input))
    limit_txt = f"/{cfg.max_colors}" if cfg.max_colors > 0 else " (Hi-Bit livre)"
    print(f"Asset: {args.input} | {report.width}x{report.height} | Cores opacas: {report.opaque_colors}{limit_txt}")
    for err in report.errors:
        print(f"  [FAIL] {err}")
    print(f"VALIDACAO ASSET: {'PASS' if report.passed else 'FAIL'}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
