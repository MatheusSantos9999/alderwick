"""Operacoes vetorizadas de imagem para o pipeline Nano Banana (pixel art 32-bit)."""

from __future__ import annotations

import pathlib
from collections import deque
from typing import Sequence

import numpy as np
from PIL import Image

from config.palettes import DEFAULT_CHROMA_KEY_RGB, RgbColor

ALPHA_OPAQUE: int = 255
ALPHA_THRESHOLD: int = 128
HALO_TOLERANCE_SCALE: float = 1.45
HALO_PEEL_PASSES: int = 2
MAGENTA_BLEED_MARGIN: int = 35
DEFAULT_EMISSIVE_LUMA: int = 225
PERCEPTUAL_WEIGHTS: tuple[int, int, int] = (2, 4, 3)


def load_rgba(path: pathlib.Path) -> np.ndarray:
    """Carrega uma imagem PNG/JPG/WEBP como array uint8 RGBA (altura, largura, 4).

    Args:
        path: Caminho do arquivo de entrada.

    Returns:
        Array NumPy uint8 de forma (H, W, 4).
    """
    with Image.open(path) as img:
        return np.array(img.convert("RGBA"), dtype=np.uint8)


def save_rgba(rgba: np.ndarray, path: pathlib.Path) -> None:
    """Salva array uint8 RGBA como PNG sem perdas criando diretorios pais.

    Args:
        rgba: Array NumPy uint8 (H, W, 4).
        path: Caminho do arquivo PNG de destino.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba.astype(np.uint8), mode="RGBA").save(path, format="PNG")


def opaque_bbox(rgba: np.ndarray) -> tuple[int, int, int, int] | None:
    """Calcula bounding box (x0, y0, x1, y1) dos pixels opacos da imagem.

    Args:
        rgba: Array RGBA uint8 (H, W, 4).

    Returns:
        Tupla (x0, y0, x1, y1) semi-aberta ou None se a celula estiver vazia.
    """
    ys, xs = np.nonzero(rgba[..., 3] >= ALPHA_THRESHOLD)
    if ys.size == 0:
        return None
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def unique_opaque_colors(rgba: np.ndarray) -> tuple[RgbColor, ...]:
    """Lista todas as cores RGB distintas entre pixels com alfa > 0.

    Args:
        rgba: Array RGBA uint8 (H, W, 4).

    Returns:
        Tupla ordenada de cores (R, G, B) unicas.
    """
    opaque = rgba[rgba[..., 3] > 0][:, :3]
    if opaque.size == 0:
        return ()
    uniq = np.unique(opaque, axis=0)
    return tuple((int(r), int(g), int(b)) for r, g, b in uniq)


def binarize_alpha(rgba: np.ndarray) -> np.ndarray:
    """Preserva todas as cores RGB originais forcando alfa estritamente binario (0/255).

    Args:
        rgba: Array RGBA uint8 (H, W, 4).

    Returns:
        Copia RGBA limpa sem semi-transparencia.
    """
    out = rgba.copy()
    keep = out[..., 3] >= ALPHA_THRESHOLD
    out[~keep] = (0, 0, 0, 0)
    out[keep, 3] = ALPHA_OPAQUE
    return out


def remove_border_background(
    rgba: np.ndarray,
    bg_rgb: RgbColor,
    tolerance: int = 48,
) -> np.ndarray:
    """Remove fundo chroma-key por flood-fill das bordas sem corroer pixels internos.

    Args:
        rgba: Array RGBA uint8 de entrada.
        bg_rgb: Cor RGB do chroma-key (padrao magenta #FF00FF).
        tolerance: Tolerancia maxima por canal RGB para casar o fundo.

    Returns:
        Copia RGBA com fundo zerado (0, 0, 0, 0) e alfa binario nos demais pixels.
    """
    out = rgba.copy()
    cand = _background_candidates(out, bg_rgb, tolerance)
    bg_mask = _flood_fill_border(cand)
    halo_tol = int(tolerance * HALO_TOLERANCE_SCALE)
    for _ in range(HALO_PEEL_PASSES):
        bg_mask |= _peel_chroma_fringe(out, bg_mask, bg_rgb, halo_tol)
    out[bg_mask] = (0, 0, 0, 0)
    out[~bg_mask, 3] = ALPHA_OPAQUE
    return out


def _background_candidates(rgba: np.ndarray, bg_rgb: RgbColor, tolerance: int) -> np.ndarray:
    """Marca pixels ja transparentes ou proximos a cor de fundo chroma-key.

    Args:
        rgba: Array RGBA uint8.
        bg_rgb: Cor de referencia do fundo.
        tolerance: Distancia maxima Chebyshev por canal.

    Returns:
        Mascara booleana (H, W).
    """
    rgb = rgba[..., :3].astype(np.int16)
    target = np.array(bg_rgb, dtype=np.int16)
    close_rgb = np.max(np.abs(rgb - target), axis=2) <= tolerance
    return close_rgb | (rgba[..., 3] < ALPHA_THRESHOLD)


def _flood_fill_border(candidates: np.ndarray) -> np.ndarray:
    """Executa flood-fill por segmentos horizontais a partir das 4 bordas da imagem.

    Args:
        candidates: Mascara booleana (H, W) de pixels elegiveis a fundo.

    Returns:
        Mascara booleana dos pixels conectados as bordas.
    """
    h, w = candidates.shape
    visited = np.zeros((h, w), dtype=bool)
    queue: deque[tuple[int, int]] = deque(_border_seeds(candidates))
    while queue:
        y, x = queue.popleft()
        if not visited[y, x] and candidates[y, x]:
            _fill_scanline(candidates, visited, queue, y, x)
    return visited


def _border_seeds(candidates: np.ndarray) -> list[tuple[int, int]]:
    """Coleta coordenadas elegiveis ao longo do perimetro externo da mascara.

    Args:
        candidates: Mascara booleana (H, W).

    Returns:
        Lista de sementes (y, x) na borda.
    """
    h, w = candidates.shape
    top = [(0, int(x)) for x in np.nonzero(candidates[0])[0]]
    bot = [(h - 1, int(x)) for x in np.nonzero(candidates[h - 1])[0]] if h > 1 else []
    left = [(int(y), 0) for y in np.nonzero(candidates[1:-1, 0])[0] + 1]
    right = [(int(y), w - 1) for y in np.nonzero(candidates[1:-1, w - 1])[0] + 1] if w > 1 else []
    return top + bot + left + right


def _fill_scanline(
    candidates: np.ndarray,
    visited: np.ndarray,
    queue: deque[tuple[int, int]],
    y: int,
    x: int,
) -> None:
    """Preenche todo o segmento continuo horizontal contendo (y, x) e enfileira vizinhos.

    Args:
        candidates: Mascara de candidatos.
        visited: Mascara mutavel de visitados.
        queue: Fila BFS de coordenadas.
        y: Linha atual.
        x: Coluna inicial dentro da linha.
    """
    h, w = candidates.shape
    x0, x1 = x, x
    while x0 > 0 and candidates[y, x0 - 1] and not visited[y, x0 - 1]:
        x0 -= 1
    while x1 + 1 < w and candidates[y, x1 + 1] and not visited[y, x1 + 1]:
        x1 += 1
    visited[y, x0 : x1 + 1] = True
    for ny in (y - 1, y + 1):
        if 0 <= ny < h:
            _enqueue_row_runs(candidates[ny], visited[ny], ny, x0, x1, queue)


def _enqueue_row_runs(
    row_cand: np.ndarray,
    row_vis: np.ndarray,
    ny: int,
    x0: int,
    x1: int,
    queue: deque[tuple[int, int]],
) -> None:
    """Enfileira apenas o inicio de cada trecho candidato nao visitado na linha vizinha.

    Args:
        row_cand: Linha booleana de candidatos.
        row_vis: Linha booleana de visitados.
        ny: Indice da linha vizinha.
        x0: Coluna inicial da faixa.
        x1: Coluna final inclusiva da faixa.
        queue: Fila BFS.
    """
    in_run = False
    for cx in range(x0, x1 + 1):
        valid = bool(row_cand[cx] and not row_vis[cx])
        if valid and not in_run:
            queue.append((ny, cx))
        in_run = valid


def _peel_chroma_fringe(
    rgba: np.ndarray,
    bg_mask: np.ndarray,
    bg_rgb: RgbColor,
    halo_tol: int,
) -> np.ndarray:
    """Remove halo anti-aliased ou sangramento magenta JPEG adjacente ao fundo.

    Args:
        rgba: Array RGBA uint8.
        bg_mask: Mascara atual do fundo removido.
        bg_rgb: Cor chroma-key de referencia.
        halo_tol: Tolerancia estendida aplicada apenas a borda direta do fundo.

    Returns:
        Mascara booleana de pixels de halo a limpar.
    """
    adj = _dilate_4(bg_mask) & ~bg_mask
    rgb = rgba[..., :3].astype(np.int16)
    target = np.array(bg_rgb, dtype=np.int16)
    near_bg = np.max(np.abs(rgb - target), axis=2) <= halo_tol
    if bg_rgb == DEFAULT_CHROMA_KEY_RGB:
        near_bg |= _magenta_jpeg_bleed(rgb)
    return adj & near_bg


def _magenta_jpeg_bleed(rgb: np.ndarray) -> np.ndarray:
    """Detecta pixels roxo-magenta de compressao JPEG (R e B muito acima de G).

    Args:
        rgb: Array int16 (H, W, 3).

    Returns:
        Mascara booleana de sangramento magenta.
    """
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return ((r - g) >= MAGENTA_BLEED_MARGIN) & ((b - g) >= MAGENTA_BLEED_MARGIN)


def _dilate_4(mask: np.ndarray) -> np.ndarray:
    """Dilata mascara booleana em 4-conectividade (cima, baixo, esquerda, direita).

    Args:
        mask: Mascara booleana (H, W).

    Returns:
        Mascara dilatada de mesmo formato.
    """
    out = mask.copy()
    out[1:, :] |= mask[:-1, :]
    out[:-1, :] |= mask[1:, :]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def downscale_pixel_art(rgba: np.ndarray, dst_w: int, dst_h: int) -> np.ndarray:
    """Reduz celula para resolucao pixel art via mediana central 3x3 sem borramento.

    Args:
        rgba: Array RGBA de entrada (src_h, src_w, 4).
        dst_w: Largura alvo em pixels nativos.
        dst_h: Altura alvo em pixels nativos.

    Returns:
        Array RGBA uint8 (dst_h, dst_w, 4) com alfa estritamente binario.
    """
    src_h, src_w = rgba.shape[:2]
    cy = np.clip(((np.arange(dst_h) + 0.5) * src_h / dst_h).astype(np.int32), 0, src_h - 1)
    cx = np.clip(((np.arange(dst_w) + 0.5) * src_w / dst_w).astype(np.int32), 0, src_w - 1)
    step_y, step_x = src_h // (dst_h * 4), src_w // (dst_w * 4)
    if step_y == 0 and step_x == 0:
        return binarize_alpha(rgba[cy[:, None], cx[None, :]])
    samples = _sample_3x3_grid(rgba, cy, cx, step_y, step_x)
    return _reduce_3x3_samples(samples, dst_h, dst_w)


def _sample_3x3_grid(
    rgba: np.ndarray,
    cy: np.ndarray,
    cx: np.ndarray,
    step_y: int,
    step_x: int,
) -> np.ndarray:
    """Coleta 9 amostras simetricas ao redor do centro de cada pixel alvo.

    Args:
        rgba: Array RGBA fonte.
        cy: Vetor de linhas centrais.
        cx: Vetor de colunas centrais.
        step_y: Deslocamento vertical da janela central.
        step_x: Deslocamento horizontal da janela central.

    Returns:
        Array (9, dst_h, dst_w, 4).
    """
    h, w = rgba.shape[:2]
    frames = [
        rgba[np.clip(cy + dy, 0, h - 1)[:, None], np.clip(cx + dx, 0, w - 1)[None, :]]
        for dy in (-step_y, 0, step_y)
        for dx in (-step_x, 0, step_x)
    ]
    return np.stack(frames, axis=0)


def _reduce_3x3_samples(samples: np.ndarray, dst_h: int, dst_w: int) -> np.ndarray:
    """Reduz 9 amostras por maioria de opacidade e mediana RGB sem halo de transparencia.

    Args:
        samples: Array (9, dst_h, dst_w, 4).
        dst_h: Altura alvo.
        dst_w: Largura alvo.

    Returns:
        Array RGBA uint8 (dst_h, dst_w, 4).
    """
    opaque = samples[..., 3] >= ALPHA_THRESHOLD
    keep = opaque.sum(axis=0) >= 5
    out = np.zeros((dst_h, dst_w, 4), dtype=np.uint8)
    if not np.any(keep):
        return out
    rgb_kept = samples[:, keep, :3].astype(np.float32)
    rgb_kept[~opaque[:, keep]] = np.nan
    out[keep, :3] = np.rint(np.nanmedian(rgb_kept, axis=0)).astype(np.uint8)
    out[keep, 3] = ALPHA_OPAQUE
    return out


def quantize_to_palette(rgba: np.ndarray, colors: Sequence[RgbColor]) -> np.ndarray:
    """Quantiza pixels opacos opcionalmente para uma paleta de referencia informada.

    Args:
        rgba: Array RGBA uint8 (H, W, 4).
        colors: Sequencia de cores RGB alvo.

    Returns:
        Array RGBA uint8 quantizado com alfa binario.
    """
    out = np.zeros_like(rgba)
    keep = rgba[..., 3] >= ALPHA_THRESHOLD
    if not np.any(keep):
        return out
    pal = np.array(colors, dtype=np.int32)
    nearest = _nearest_palette_indices(rgba[keep, :3].astype(np.int32), pal)
    out[keep, :3] = pal[nearest].astype(np.uint8)
    out[keep, 3] = ALPHA_OPAQUE
    return out


def _nearest_palette_indices(pixels: np.ndarray, palette: np.ndarray) -> np.ndarray:
    """Encontra indice da cor mais proxima usando distancia euclidiana ponderada.

    Args:
        pixels: Array int32 (N, 3) de pixels opacos.
        palette: Array int32 (K, 3) de cores da paleta.

    Returns:
        Vetor de indices mais proximos (N,).
    """
    diff = pixels[:, None, :] - palette[None, :, :]
    weights = np.array(PERCEPTUAL_WEIGHTS, dtype=np.int32)
    return np.argmin(np.sum((diff * diff) * weights, axis=2), axis=1)


def extract_emissive_mask(rgba: np.ndarray, emissive_colors: frozenset[RgbColor]) -> np.ndarray:
    """Extrai mascara RGBA contendo apenas pixels pertencentes as cores emissivas.

    Args:
        rgba: Array RGBA processado.
        emissive_colors: Conjunto de tuplas RGB emissivas.

    Returns:
        Array RGBA uint8 com pixels nao emissivos zerados.
    """
    out = np.zeros_like(rgba)
    if not emissive_colors:
        return out
    keep_alpha = rgba[..., 3] >= ALPHA_THRESHOLD
    for rgb in emissive_colors:
        match = keep_alpha & np.all(rgba[..., :3] == np.array(rgb, dtype=np.uint8), axis=2)
        out[match] = (*rgb, ALPHA_OPAQUE)
    return out


def extract_bright_emissive_mask(
    rgba: np.ndarray,
    min_luma: int = DEFAULT_EMISSIVE_LUMA,
) -> np.ndarray:
    """Extrai mascara emissiva por luminancia em modo full-color (chamas, lampioes, lua).

    Args:
        rgba: Array RGBA 32-bit com cores originais preservadas.
        min_luma: Limiar minimo de brilho (0..255) para classificar pixel como emissivo.

    Returns:
        Array RGBA uint8 contendo apenas os nucleos brilhantes emissivos.
    """
    out = np.zeros_like(rgba)
    rgb = rgba[..., :3].astype(np.float32)
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    bright = (rgba[..., 3] >= ALPHA_THRESHOLD) & (luma >= float(min_luma))
    out[bright] = rgba[bright]
    out[bright, 3] = ALPHA_OPAQUE
    return out
