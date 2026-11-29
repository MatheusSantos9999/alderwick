"""Cache de chunks 16x16 com sprites Hi-Bit 2D, autotiling de bordas e fallback."""

from __future__ import annotations

import pygame

from config.assets import (
    CELL_BENCH,
    CELL_BRIDGE_PLANKS,
    CELL_COBBLE,
    CELL_CRATE,
    CELL_DIRT,
    CELL_DOCK_VERT,
    CELL_EDGE_DIRT_COBBLE,
    CELL_EDGE_GRASS_DIRT,
    CELL_FORGE_GRATE,
    CELL_FOUNTAIN,
    CELL_GATE_PILLAR,
    CELL_GRASS_CLOVER,
    CELL_GRASS_TUFT,
    CELL_HANDCART,
    CELL_IRON_FENCE,
    CELL_LAUNDRY_DOCK,
    CELL_NOTICE_BOARD,
    CELL_PLAZA,
    CELL_QUAY_NORTH,
    CELL_ROOF_SLATE,
    CELL_ROOF_TERRA_RIDGE,
    CELL_ROOF_TERRA_SLOPE,
    CELL_SIDEWALK,
    CELL_STAIRS,
    CELL_STALL,
    CELL_STEP_STONES,
    CELL_STONE_WALL,
    CELL_TOWER_BELL,
    CELL_TOWER_LANCET,
    CELL_TREE,
    CELL_TUDOR_WALL,
    CELL_TUDOR_WIN_SHUT,
    CELL_WALL_BASE,
    CELL_WALL_BODY,
    CELL_WALL_TOP,
    CELL_WATER_BANK_E,
    CELL_WATER_BANK_N,
    CELL_WATER_BANK_S,
    CELL_WATER_FRAMES,
    CELL_WOOD_SHED,
    SheetCell,
)
from config.city import CHUNK_SIZE_TILES
from src.domain.world.manifest import TileId, tile_color_lookup
from src.domain.world.schema import CityMap
from src.rendering.city.atlas import CityAssetAtlas
from src.rendering.city.building_context import CityBuildingContext

STATIC_GROUND_CELLS: dict[int, SheetCell] = {
    int(TileId.GROUND_PLAZA): CELL_PLAZA,
    int(TileId.GROUND_SIDEWALK): CELL_SIDEWALK,
    int(TileId.GROUND_STEP_STONES): CELL_STEP_STONES,
    int(TileId.GROUND_STAIRS): CELL_STAIRS,
}

STATIC_PROP_CELLS: dict[int, SheetCell] = {
    int(TileId.PROP_FOUNTAIN): CELL_FOUNTAIN,
    int(TileId.PROP_BENCH): CELL_BENCH,
    int(TileId.PROP_STALL): CELL_STALL,
    int(TileId.PROP_TREE): CELL_TREE,
    int(TileId.PROP_CRATE): CELL_CRATE,
    int(TileId.PROP_SIGN): CELL_NOTICE_BOARD,
    int(TileId.PROP_LAUNDRY_DOCK): CELL_LAUNDRY_DOCK,
    int(TileId.PROP_WOOD_SHED): CELL_WOOD_SHED,
    int(TileId.PROP_HANDCART): CELL_HANDCART,
    int(TileId.PROP_IRON_FENCE): CELL_IRON_FENCE,
}

CURB_LIGHT_RGB: tuple[int, int, int] = (188, 178, 160)
CURB_DARK_RGB: tuple[int, int, int] = (68, 62, 56)


class CityChunkCache:
    """Pre-renderiza chunks 16x16 sob demanda usando folhas Hi-Bit 2D ou placeholders."""

    def __init__(
        self,
        city: CityMap,
        tile_px: int,
        atlas: CityAssetAtlas | None = None,
        context: CityBuildingContext | None = None,
    ) -> None:
        """Inicializa cache de chunks para o tamanho de tile atual na tela."""
        self._city = city
        self._tile_px = max(4, tile_px)
        self._colors = tile_color_lookup()
        self._atlas = atlas if atlas is not None else CityAssetAtlas()
        self._ctx = context if context is not None else CityBuildingContext(city)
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
        """Retorna superficie cacheada do chunk (cx, cy), construindo-a na 1a vez."""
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
        """Desenha ground com bordas/meios-fios, estrutura contextual e prop."""
        g_id = self._city.ground[ty][tx]
        self._draw_ground_tile(surf, tx, ty, g_id, sx, sy, px)
        if g_id == int(TileId.GROUND_PLAZA) and px >= 16:
            self._draw_plaza_curb_edges(surf, tx, ty, sx, sy, px)
        s_id, p_id = self._city.structure[ty][tx], self._city.props[ty][tx]
        if s_id != int(TileId.EMPTY):
            self._draw_structure_tile(surf, tx, ty, s_id, sx, sy, px)
        if p_id != int(TileId.EMPTY):
            self._draw_prop_tile(surf, p_id, sx, sy, px)

    def _draw_ground_tile(self, surf: pygame.Surface, tx: int, ty: int, g_id: int, sx: int, sy: int, px: int) -> None:
        """Desenha piso real com transicoes de terreno ou fallback colorido."""
        cell = self._resolve_ground_cell(tx, ty, g_id) if self._atlas.available else None
        if cell is not None and self._blit_cell(surf, cell, sx, sy, px):
            return
        rgb = self._colors.get(g_id, (80, 80, 80))
        pygame.draw.rect(surf, rgb, (sx, sy, px, px))
        if px >= 16 and g_id in (int(TileId.GROUND_PLAZA), int(TileId.GROUND_COBBLE), int(TileId.GROUND_SIDEWALK)):
            seam = (max(0, rgb[0] - 14), max(0, rgb[1] - 14), max(0, rgb[2] - 14))
            pygame.draw.rect(surf, seam, (sx, sy, px, px), 1)

    def _draw_plaza_curb_edges(self, surf: pygame.Surface, tx: int, ty: int, sx: int, sy: int, px: int) -> None:
        """Aplica friso arquitetonico de meio-fio onde a praca encontra rua ou canteiro."""
        plaza_like, t = (int(TileId.GROUND_PLAZA), int(TileId.GROUND_STAIRS)), max(1, px // 16)
        if self._ground_at(tx, ty - 1) not in plaza_like:
            pygame.draw.rect(surf, CURB_DARK_RGB, (sx, sy, px, t))
            pygame.draw.rect(surf, CURB_LIGHT_RGB, (sx, sy + t, px, t))
        for dx, dy, rect in ((0, 1, (sx, sy + px - t, px, t)), (-1, 0, (sx, sy, t, px)), (1, 0, (sx + px - t, sy, t, px))):
            if self._ground_at(tx + dx, ty + dy) not in plaza_like:
                pygame.draw.rect(surf, CURB_DARK_RGB, rect)

    def _draw_structure_tile(self, surf: pygame.Surface, tx: int, ty: int, s_id: int, sx: int, sy: int, px: int) -> None:
        """Desenha muralha, telhado, fachada contextual ou fallback placeholder."""
        if self._atlas.available:
            cell = self._resolve_structure_cell(tx, ty, s_id)
            if cell is None or self._blit_cell(surf, cell, sx, sy, px):
                return
        rgb = self._colors.get(s_id, (140, 140, 140))
        pygame.draw.rect(surf, rgb, (sx, sy, px, px))
        if px >= 12:
            dark = (max(0, rgb[0] - 28), max(0, rgb[1] - 28), max(0, rgb[2] - 28))
            pygame.draw.rect(surf, dark, (sx, sy, px, px), 1)

    def _draw_prop_tile(self, surf: pygame.Surface, p_id: int, sx: int, sy: int, px: int) -> None:
        """Desenha prop urbano real (fonte, arvore, barraca, banco, carroca, lenha, cerca)."""
        cell = STATIC_PROP_CELLS.get(p_id) if self._atlas.available else None
        if cell is not None and self._blit_cell(surf, cell, sx, sy, px):
            return
        rgb = self._colors.get(p_id, (200, 160, 80))
        pad = max(1, px // 6)
        if p_id in (int(TileId.PROP_TREE), int(TileId.PROP_FOUNTAIN)):
            pygame.draw.circle(surf, rgb, (sx + px // 2, sy + px // 2), max(2, px // 2 - pad))
        else:
            pygame.draw.rect(surf, rgb, (sx + pad, sy + pad, px - pad * 2, px - pad * 2))

    def _resolve_ground_cell(self, tx: int, ty: int, g_id: int) -> SheetCell | None:
        """Escolhe o tile de terreno com transicoes grama->terra->rua, margens e ponte."""
        if g_id == int(TileId.GROUND_GRASS):
            return CELL_GRASS_CLOVER if (tx * 31 + ty * 17) % 5 == 0 else CELL_GRASS_TUFT
        if g_id == int(TileId.GROUND_DIRT):
            return CELL_EDGE_GRASS_DIRT if self._ground_at(tx, ty - 1) == int(TileId.GROUND_GRASS) else CELL_DIRT
        if g_id == int(TileId.GROUND_COBBLE):
            return CELL_EDGE_DIRT_COBBLE if self._ground_at(tx, ty - 1) == int(TileId.GROUND_DIRT) else CELL_COBBLE
        if g_id in (int(TileId.GROUND_WATER), int(TileId.GROUND_BRIDGE)):
            return self._resolve_water_cell(tx, ty) if g_id == int(TileId.GROUND_WATER) else self._resolve_bridge_cell(tx, ty)
        return STATIC_GROUND_CELLS.get(g_id)

    def _resolve_water_cell(self, tx: int, ty: int) -> SheetCell:
        """Escolhe cais de pedra ou margem natural onde a agua encontra terra/grama."""
        water_or_bridge = (int(TileId.GROUND_WATER), int(TileId.GROUND_BRIDGE))
        north = self._ground_at(tx, ty - 1)
        if north not in water_or_bridge:
            return CELL_WATER_BANK_S if north == int(TileId.GROUND_GRASS) else CELL_QUAY_NORTH
        if self._ground_at(tx, ty + 1) == int(TileId.GROUND_GRASS):
            return CELL_WATER_BANK_N
        if self._ground_at(tx - 1, ty) == int(TileId.GROUND_GRASS):
            return CELL_WATER_BANK_E
        return CELL_WATER_FRAMES[0]

    def _resolve_bridge_cell(self, tx: int, ty: int) -> SheetCell:
        """Usa pranchas de ponte no centro e postes de corrimao nas bordas laterais."""
        water = int(TileId.GROUND_WATER)
        if self._ground_at(tx - 1, ty) == water or self._ground_at(tx + 1, ty) == water:
            return CELL_DOCK_VERT
        return CELL_BRIDGE_PLANKS

    def _resolve_structure_cell(self, tx: int, ty: int, s_id: int) -> SheetCell | None:
        """Escolhe celula estrutural contextual (muralha, portao, telhado, fachada, torre)."""
        if s_id == int(TileId.WALL_PERIMETER):
            return self._resolve_wall_cell(tx, ty)
        if s_id == int(TileId.WALL_GATE_ARCH):
            return CELL_GATE_PILLAR if self._is_gate_flank(tx, ty) else None
        if s_id == int(TileId.ROOF_TERRACOTTA):
            is_top = ty == 0 or self._city.structure[ty - 1][tx] != int(TileId.ROOF_TERRACOTTA)
            return CELL_ROOF_TERRA_RIDGE if is_top else CELL_ROOF_TERRA_SLOPE
        if s_id == int(TileId.CLOCK_TOWER_BODY):
            return self._resolve_clock_tower_cell(tx, ty)
        return self._resolve_facade_cell(tx, ty, s_id)

    def _resolve_facade_cell(self, tx: int, ty: int, s_id: int) -> SheetCell | None:
        """Resolve fachadas Tudor, base de pedra, forja da ferraria e base sob portas."""
        if s_id == int(TileId.ROOF_SLATE):
            return CELL_ROOF_SLATE
        if s_id == int(TileId.WALL_TUDOR_FRONT):
            return CELL_TUDOR_WIN_SHUT if self._ctx.is_window_tile(tx, ty) else CELL_TUDOR_WALL
        if s_id == int(TileId.WALL_STONE_FRONT):
            return CELL_FORGE_GRATE if self._ctx.is_forge_tile(tx, ty) else CELL_STONE_WALL
        if s_id in (int(TileId.DOOR_SINGLE), int(TileId.DOOR_DOUBLE), int(TileId.CLOCK_TOWER_FACE)):
            return CELL_STONE_WALL
        return None

    def _resolve_wall_cell(self, tx: int, ty: int) -> SheetCell:
        """Seleciona topo ameado, corpo ou rodape da muralha de perimetro."""
        wall = int(TileId.WALL_PERIMETER)
        if ty == 0 or self._city.structure[ty - 1][tx] != wall:
            return CELL_WALL_TOP
        if ty + 1 >= self._city.params.height or self._city.structure[ty + 1][tx] != wall:
            return CELL_WALL_BASE
        return CELL_WALL_BODY

    def _is_gate_flank(self, tx: int, ty: int) -> bool:
        """Retorna True nos pilares laterais do arco de portao (centro permanece livre)."""
        wall, w, h = int(TileId.WALL_PERIMETER), self._city.params.width, self._city.params.height
        return (
            (tx > 0 and self._city.structure[ty][tx - 1] == wall)
            or (tx + 1 < w and self._city.structure[ty][tx + 1] == wall)
            or (ty > 0 and self._city.structure[ty - 1][tx] == wall)
            or (ty + 1 < h and self._city.structure[ty + 1][tx] == wall)
        )

    def _resolve_clock_tower_cell(self, tx: int, ty: int) -> SheetCell:
        """Compoe alvenaria gotica, campanario com sino e telhado de ardosia na Torre."""
        tower = self._ctx.clock_tower
        if tower is None:
            return CELL_STONE_WALL
        r, cx = tower.spec.bounds, tower.spec.bounds.x + tower.spec.bounds.w // 2
        if ty == r.y:
            return CELL_ROOF_SLATE
        if ty == r.y + 1 and tx in (cx - 1, cx):
            return CELL_TOWER_BELL
        return CELL_TOWER_LANCET if (tx in (r.x + 1, r.x2 - 2) and r.y + 1 <= ty <= r.y2 - 2) else CELL_STONE_WALL

    def _ground_at(self, tx: int, ty: int) -> int:
        """Consulta segura de TileId da camada ground respeitando limites do mapa."""
        if 0 <= tx < self._city.params.width and 0 <= ty < self._city.params.height:
            return self._city.ground[ty][tx]
        return int(TileId.EMPTY)

    def _blit_cell(self, surf: pygame.Surface, cell: SheetCell, sx: int, sy: int, px: int) -> bool:
        """Carimba uma celula do atlas na superficie do chunk retornando sucesso."""
        sprite = self._atlas.get_cell(cell[0], cell[1], cell[2], px, px, emissive=False)
        if sprite is None:
            return False
        surf.blit(sprite, (sx, sy))
        return True
