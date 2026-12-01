"""Operacoes de imagem RGBA em Python puro + pygame-ce para o pipeline de assets."""

from __future__ import annotations

import pathlib
from collections import deque
from typing import Sequence

from config.palettes import DEFAULT_CHROMA_KEY_RGB, RgbColor
from tools.rgba_image import RgbaImage

ALPHA_OPAQUE: int = 255
ALPHA_THRESHOLD: int = 128
HALO_TOLERANCE_SCALE: float = 1.45
HALO_PEEL_PASSES: int = 2
MAGENTA_BLEED_MARGIN: int = 35
DEFAULT_EMISSIVE_LUMA: int = 225
PERCEPTUAL_WEIGHTS: tuple[int, int, int] = (2, 4, 3)


def load_rgba(path: pathlib.Path) -> RgbaImage:
    """Carrega PNG/JPG/WEBP como RgbaImage uint8 (H, W, 4) via pygame-ce."""
    return RgbaImage.load(path)


def save_rgba(rgba: RgbaImage, path: pathlib.Path) -> None:
    """Salva RgbaImage como PNG sem perdas via pygame-ce."""
    rgba.save(path)


def opaque_bbox(rgba: RgbaImage) -> tuple[int, int, int, int] | None:
    """Calcula bounding box (x0, y0, x1, y1) dos pixels opacos da imagem."""
    w, h, d = rgba.width, rgba.height, rgba.data
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        row = y * w * 4
        for x in range(w):
            if d[row + x * 4 + 3] >= ALPHA_THRESHOLD:
                x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    return None if x1 < 0 else (x0, y0, x1 + 1, y1 + 1)


def unique_opaque_colors(rgba: RgbaImage) -> tuple[RgbColor, ...]:
    """Lista todas as cores RGB distintas entre pixels com alfa > 0."""
    d = rgba.data
    found = {(d[i], d[i + 1], d[i + 2]) for i in range(0, len(d), 4) if d[i + 3] > 0}
    return tuple(sorted(found))


def binarize_alpha(rgba: RgbaImage) -> RgbaImage:
    """Preserva cores RGB originais forcando alfa estritamente binario (0 ou 255)."""
    out = rgba.copy()
    d = out.data
    for i in range(0, len(d), 4):
        if d[i + 3] >= ALPHA_THRESHOLD:
            d[i + 3] = ALPHA_OPAQUE
        else:
            d[i : i + 4] = b"\x00\x00\x00\x00"
    return out


def remove_border_background(rgba: RgbaImage, bg_rgb: RgbColor, tolerance: int = 48) -> RgbaImage:
    """Remove fundo chroma-key por flood-fill das bordas sem corroer pixels internos."""
    out = rgba.copy()
    cand = _background_candidates(out, bg_rgb, tolerance)
    bg_mask = _flood_fill_border(cand, out.width, out.height)
    halo_tol = int(tolerance * HALO_TOLERANCE_SCALE)
    for _ in range(HALO_PEEL_PASSES):
        bg_mask = _peel_chroma_fringe(out, bg_mask, bg_rgb, halo_tol)
    _apply_bg_mask(out, bg_mask)
    return out


def _apply_bg_mask(img: RgbaImage, bg_mask: bytearray) -> None:
    """Zera pixels marcados na mascara de fundo e garante alfa 255 nos demais."""
    d = img.data
    for idx, is_bg in enumerate(bg_mask):
        off = idx * 4
        if is_bg:
            d[off : off + 4] = b"\x00\x00\x00\x00"
        else:
            d[off + 3] = ALPHA_OPAQUE


def _background_candidates(rgba: RgbaImage, bg_rgb: RgbColor, tolerance: int) -> bytearray:
    """Marca pixels transparentes ou dentro da tolerancia RGB do chroma-key."""
    d, (br, bg, bb) = rgba.data, bg_rgb
    n = rgba.width * rgba.height
    cand = bytearray(n)
    for idx in range(n):
        i = idx * 4
        if d[i + 3] < ALPHA_THRESHOLD or max(abs(d[i] - br), abs(d[i + 1] - bg), abs(d[i + 2] - bb)) <= tolerance:
            cand[idx] = 1
    return cand


def _flood_fill_border(cand: bytearray, w: int, h: int) -> bytearray:
    """Executa flood-fill 4-conectado a partir das quatro bordas da imagem."""
    vis = bytearray(w * h)
    q = _border_seeds(cand, w, h, vis)
    while q:
        x, y = q.popleft()
        _visit_neighbors(x, y, w, h, cand, vis, q)
    return vis


def _border_seeds(cand: bytearray, w: int, h: int, vis: bytearray) -> deque[tuple[int, int]]:
    """Coleta sementes candidatas nas bordas da imagem marcando-as como visitadas."""
    q: deque[tuple[int, int]] = deque()
    coords = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(1, h - 1) for x in (0, w - 1)]
    for x, y in coords:
        idx = y * w + x
        if cand[idx] and not vis[idx]:
            vis[idx] = 1
            q.append((x, y))
    return q


def _visit_neighbors(x: int, y: int, w: int, h: int, cand: bytearray, vis: bytearray, q: deque[tuple[int, int]]) -> None:
    """Enfileira vizinhos 4-conectados elegiveis para expansao do flood-fill."""
    for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
        if 0 <= nx < w and 0 <= ny < h:
            idx = ny * w + nx
            if cand[idx] and not vis[idx]:
                vis[idx] = 1
                q.append((nx, ny))


def _peel_chroma_fringe(rgba: RgbaImage, bg_mask: bytearray, bg_rgb: RgbColor, halo_tol: int) -> bytearray:
    """Remove halo anti-aliased ou sangramento magenta adjacente ao fundo removido."""
    w, h = rgba.width, rgba.height
    out = bytearray(bg_mask)
    for y in range(h):
        for x in range(w):
            idx = y * w + x
            if not bg_mask[idx] and _has_bg_neighbor(bg_mask, x, y, w, h) and _is_fringe_pixel(rgba.data, idx * 4, bg_rgb, halo_tol):
                out[idx] = 1
    return out


def _has_bg_neighbor(mask: bytearray, x: int, y: int, w: int, h: int) -> bool:
    """Verifica se algum dos 4 vizinhos ortogonais pertence ao fundo."""
    if x > 0 and mask[y * w + x - 1]:
        return True
    if x + 1 < w and mask[y * w + x + 1]:
        return True
    if y > 0 and mask[(y - 1) * w + x]:
        return True
    return y + 1 < h and bool(mask[(y + 1) * w + x])


def _is_fringe_pixel(d: bytearray, off: int, bg_rgb: RgbColor, halo_tol: int) -> bool:
    """Testa proximidade ao chroma-key ou sangramento roxo-magenta JPEG."""
    r, g, b = d[off], d[off + 1], d[off + 2]
    if max(abs(r - bg_rgb[0]), abs(g - bg_rgb[1]), abs(b - bg_rgb[2])) <= halo_tol:
        return True
    return bg_rgb == DEFAULT_CHROMA_KEY_RGB and (r - g) >= MAGENTA_BLEED_MARGIN and (b - g) >= MAGENTA_BLEED_MARGIN


def downscale_pixel_art(rgba: RgbaImage, dst_w: int, dst_h: int) -> RgbaImage:
    """Reduz celula para resolucao pixel art via mediana central 3x3 sem borramento."""
    src_w, src_h = rgba.width, rgba.height
    step_x, step_y = src_w // (dst_w * 4), src_h // (dst_h * 4)
    out = RgbaImage(dst_w, dst_h)
    for dy in range(dst_h):
        cy = min(src_h - 1, int((dy + 0.5) * src_h / dst_h))
        for dx in range(dst_w):
            cx = min(src_w - 1, int((dx + 0.5) * src_w / dst_w))
            out.set(dx, dy, _sample_pixel(rgba, cx, cy, step_x, step_y))
    return out


def _sample_pixel(rgba: RgbaImage, cx: int, cy: int, step_x: int, step_y: int) -> tuple[int, int, int, int]:
    """Amostra ponto central ou reduz grade 3x3 por maioria de opacidade e mediana RGB."""
    if step_x == 0 and step_y == 0:
        px = rgba.get(cx, cy)
        return (px[0], px[1], px[2], ALPHA_OPAQUE) if px[3] >= ALPHA_THRESHOLD else (0, 0, 0, 0)
    ops = _collect_3x3_opaque(rgba, cx, cy, step_x, step_y)
    if len(ops) < 5:
        return (0, 0, 0, 0)
    mid = len(ops) // 2
    rs, gs, bs = sorted(p[0] for p in ops), sorted(p[1] for p in ops), sorted(p[2] for p in ops)
    return (rs[mid], gs[mid], bs[mid], ALPHA_OPAQUE)


def _collect_3x3_opaque(rgba: RgbaImage, cx: int, cy: int, sx: int, sy: int) -> list[tuple[int, int, int]]:
    """Coleta cores RGB opacas das 9 amostras simetricas ao redor de (cx, cy)."""
    w, h = rgba.width, rgba.height
    out: list[tuple[int, int, int]] = []
    for oy in (-sy, 0, sy):
        ny = max(0, min(h - 1, cy + oy))
        for ox in (-sx, 0, sx):
            px = rgba.get(max(0, min(w - 1, cx + ox)), ny)
            if px[3] >= ALPHA_THRESHOLD:
                out.append((px[0], px[1], px[2]))
    return out


def quantize_to_palette(rgba: RgbaImage, colors: Sequence[RgbColor]) -> RgbaImage:
    """Quantiza pixels opacos para a cor mais proxima na paleta informada."""
    out = RgbaImage(rgba.width, rgba.height)
    d, dst, cache = rgba.data, out.data, {}
    for i in range(0, len(d), 4):
        if d[i + 3] >= ALPHA_THRESHOLD:
            key = (d[i], d[i + 1], d[i + 2])
            mapped = cache.get(key) or _nearest_color(key, colors, cache)
            dst[i : i + 4] = bytes((*mapped, ALPHA_OPAQUE))
    return out


def _nearest_color(rgb: RgbColor, colors: Sequence[RgbColor], cache: dict[RgbColor, RgbColor]) -> RgbColor:
    """Seleciona cor da paleta com menor distancia perceptual ponderada e memoriza."""
    wr, wg, wb = PERCEPTUAL_WEIGHTS
    best = min(colors, key=lambda c: wr * (rgb[0] - c[0]) ** 2 + wg * (rgb[1] - c[1]) ** 2 + wb * (rgb[2] - c[2]) ** 2)
    cache[rgb] = best
    return best


def extract_emissive_mask(rgba: RgbaImage, emissive_colors: frozenset[RgbColor]) -> RgbaImage:
    """Extrai mascara RGBA contendo apenas pixels pertencentes as cores emissivas."""
    out = RgbaImage(rgba.width, rgba.height)
    if not emissive_colors:
        return out
    d, dst = rgba.data, out.data
    for i in range(0, len(d), 4):
        if d[i + 3] >= ALPHA_THRESHOLD and (d[i], d[i + 1], d[i + 2]) in emissive_colors:
            dst[i : i + 4] = bytes((d[i], d[i + 1], d[i + 2], ALPHA_OPAQUE))
    return out


def extract_bright_emissive_mask(rgba: RgbaImage, min_luma: int = DEFAULT_EMISSIVE_LUMA) -> RgbaImage:
    """Extrai mascara emissiva por luminancia em modo full-color (chamas, lampioes)."""
    out = RgbaImage(rgba.width, rgba.height)
    d, dst, lim = rgba.data, out.data, float(min_luma)
    for i in range(0, len(d), 4):
        if d[i + 3] >= ALPHA_THRESHOLD and (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) >= lim:
            dst[i : i + 4] = bytes((d[i], d[i + 1], d[i + 2], ALPHA_OPAQUE))
    return out
