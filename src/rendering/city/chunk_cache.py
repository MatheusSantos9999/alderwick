"""Cache de chunks 16x16 tiles em superficies pygame para manter 60+ FPS no i3."""

from __future__ import annotations

import pygame

from config.city import CHUNK_SIZE_TILES
from src.domain.world.manifest import TileId, tile_color_lookup
from src.domain.world.schema import CityMap


class CityChunkCache:
    """Pre-renderiza chunks 16x16 sob demanda evitando desenhar 16.384 tiles por quadro."""

    def __init__(self, city: CityMap, tile_px: int) -> None:
        """Inicializa cache vazio para o tamanho de tile atual na tela.

        Args:
            city: Mapa carregado de city_v1.json.
            tile_px: Tamanho de exibicao de cada tile em pixels de tela.
        """
        self._city = city
        self._tile_px = max(4, tile_px)
        self._colors = tile_color_lookup()
        self._chunks: dict[tuple[int, int], pygame.Surface] = {}

    @property
    def tile_px(self) -> int:
        """Retorna tamanho de tile atual do cache em pixels."""
        return self._tile_px

    def set_tile_px(self, tile_px: int) -> None:
        """Limpa cache apenas quando o nivel de zoom muda o tamanho do tile."""
        clamped = max(4, tile_px)
        if clamped != self._tile_px:
            self._tile_px = clamped
            self._chunks.clear()

    def get_chunk(self, cx: int, cy: int) -> pygame.Surface:
        """Retorna superficie cacheada do chunk (cx, cy), construindo-a na 1a vez.

        Args:
            cx: Indice horizontal do chunk.
            cy: Indice vertical do chunk.

        Returns:
            pygame.Surface pronta para blit rapido.
        """
        key = (cx, cy)
        surf = self._chunks.get(key)
        if surf is None:
            surf = self._build_chunk(cx, cy)
            self._chunks[key] = surf
        return surf

    def _build_chunk(self, cx: int, cy: int) -> pygame.Surface:
        """Desenha todas as camadas (ground, structure, props) de um chunk 16x16."""
        px = self._tile_px
        x0, y0 = cx * CHUNK_SIZE_TILES, cy * CHUNK_SIZE_TILES
        cw = min(CHUNK_SIZE_TILES, self._city.params.width - x0)
        ch = min(CHUNK_SIZE_TILES, self._city.params.height - y0)
        surf = pygame.Surface((cw * px, ch * px))
        for ly in range(ch):
            for lx in range(cw):
                self._draw_tile(surf, x0 + lx, y0 + ly, lx * px, ly * px, px)
        return surf

    def _draw_tile(self, surf: pygame.Surface, tx: int, ty: int, sx: int, sy: int, px: int) -> None:
        """Desenha ground, estrutura com detalhe de placeholder e prop numa celula."""
        self._draw_ground_tile(surf, self._city.ground[ty][tx], sx, sy, px)
        s_id = self._city.structure[ty][tx]
        p_id = self._city.props[ty][tx]
        if s_id != int(TileId.EMPTY):
            self._draw_structure_tile(surf, s_id, sx, sy, px)
        if p_id != int(TileId.EMPTY):
            self._draw_prop_tile(surf, p_id, sx, sy, px)

    def _draw_ground_tile(self, surf: pygame.Surface, g_id: int, sx: int, sy: int, px: int) -> None:
        """Desenha piso base com junta sutil em lajes/paralelepipedos para leitura de movimento."""
        rgb = self._colors.get(g_id, (80, 80, 80))
        pygame.draw.rect(surf, rgb, (sx, sy, px, px))
        if px >= 16 and g_id in (int(TileId.GROUND_PLAZA), int(TileId.GROUND_COBBLE), int(TileId.GROUND_SIDEWALK)):
            seam = (max(0, rgb[0] - 14), max(0, rgb[1] - 14), max(0, rgb[2] - 14))
            pygame.draw.rect(surf, seam, (sx, sy, px, px), 1)

    def _draw_structure_tile(self, surf: pygame.Surface, s_id: int, sx: int, sy: int, px: int) -> None:
        """Desenha bloco estrutural com borda sutil para leitura arquitetonica imediata."""
        rgb = self._colors.get(s_id, (140, 140, 140))
        pygame.draw.rect(surf, rgb, (sx, sy, px, px))
        if px >= 12:
            dark = (max(0, rgb[0] - 28), max(0, rgb[1] - 28), max(0, rgb[2] - 28))
            pygame.draw.rect(surf, dark, (sx, sy, px, px), 1)
        if s_id in (int(TileId.DOOR_SINGLE), int(TileId.DOOR_DOUBLE)) and px >= 12:
            m = max(2, px // 4)
            pygame.draw.rect(surf, (62, 36, 20), (sx + m, sy + m // 2, px - m * 2, px - m // 2))

    def _draw_prop_tile(self, surf: pygame.Surface, p_id: int, sx: int, sy: int, px: int) -> None:
        """Desenha placeholder distinguivel para arvores, fontes, barracas e bancos."""
        rgb = self._colors.get(p_id, (200, 160, 80))
        pad = max(1, px // 6)
        if p_id in (int(TileId.PROP_TREE), int(TileId.PROP_FOUNTAIN)):
            pygame.draw.circle(surf, rgb, (sx + px // 2, sy + px // 2), max(2, px // 2 - pad))
        else:
            pygame.draw.rect(surf, rgb, (sx + pad, sy + pad, px - pad * 2, px - pad * 2))
