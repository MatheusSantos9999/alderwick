"""Pintor 2D Hi-Bit de interiores semanticos, mascaras emissivas e moldura cutaway."""

from __future__ import annotations

import pygame

from config.interiors import (
    INTERIOR_CAP_RGB,
    INTERIOR_EMISSIVE_PROPS,
    INTERIOR_EMISSIVE_WALLS,
    INTERIOR_FLOOR_CELLS,
    INTERIOR_PROP_CELLS,
    INTERIOR_TRIM_RGB,
    INTERIOR_WALL_CELLS,
    WALL_MOUNTED_PROPS,
    InteriorFloor,
    InteriorProp,
    InteriorWall,
)
from config.world import PLAYER_VISUAL_HEIGHT_PX, PLAYER_VISUAL_WIDTH_PX
from src.domain.world.interior_schema import InteriorMap
from src.rendering.city.atlas import CityAssetAtlas
from src.rendering.city.protocol import CityViewState, snap_camera_px
from src.rendering.city.traveler_sprite import draw_traveler_placeholder

STONE_WALL_TRIM_RGB: tuple[int, int, int] = (72, 68, 76)
STONE_WALL_CAP_RGB: tuple[int, int, int] = (34, 34, 42)


class InteriorSurfacePainter:
    """Desenha piso, paredes cutaway, mobilia Y-sorted e emissivos reais de um InteriorMap."""

    def __init__(self, atlas: CityAssetAtlas, tile_size: float) -> None:
        """Compartilha o CityAssetAtlas ja carregado para desenhar todas as 6 folhas internas."""
        self._atlas = atlas
        self._tile_size = tile_size
        self._doormat_cache: dict[int, pygame.Surface] = {}

    def paint_albedo(self, target: pygame.Surface, room: InteriorMap, state: CityViewState) -> None:
        """Pinta interior completo sobre fundo cutaway preto com Y-sorting do jogador."""
        zoom = state.debug.zoom
        tile_px = max(4, int(round(self._tile_size * zoom)))
        cam_px, cam_py = snap_camera_px(state.camera_x, state.camera_y, zoom)
        target.fill((0, 0, 0))
        self._paint_floors_and_borders(target, room, tile_px, cam_px, cam_py)
        self._paint_north_wall(target, room, tile_px, cam_px, cam_py)
        self._paint_props_and_player(target, room, state, tile_px, zoom, cam_px, cam_py)

    def paint_emissive(self, target: pygame.Surface, room: InteriorMap, state: CityViewState, scale: float = 1.0) -> None:
        """Carimba mascaras emissivas reais de lareiras, forjas, janelas, velas e tocha."""
        target.fill((0, 0, 0))
        zoom = state.debug.zoom * scale
        tile_px = max(2, int(round(self._tile_size * zoom)))
        base_cx, base_cy = snap_camera_px(state.camera_x, state.camera_y, state.debug.zoom)
        cam_px, cam_py = int(round(base_cx * scale)), int(round(base_cy * scale))
        self._stamp_room_emissives(target, room, tile_px, cam_px, cam_py)
        self._draw_torch_core(target, state, zoom, cam_px, cam_py)

    def _paint_floors_and_borders(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        tile_px: int,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Desenha piso do salao, tapetes, cap superior e molduras cutaway laterais/sul."""
        for ty in range(room.height):
            for tx in range(room.width):
                sx, sy = tx * tile_px - cam_px, ty * tile_px - cam_py
                self._paint_cell_floor(surf, room, tx, ty, sx, sy, tile_px)

    def _paint_cell_floor(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        tx: int,
        ty: int,
        sx: int,
        sy: int,
        tile_px: int,
    ) -> None:
        """Escolhe piso ou borda cutaway para a celula (tx, ty) sem vazamento de madeira em pedra."""
        wall_id = InteriorWall(room.wall[ty][tx])
        if wall_id == InteriorWall.CAP_TOP:
            self._draw_top_cap(surf, room, tx, sx, sy, tile_px)
            return
        if wall_id in (InteriorWall.BORDER_LEFT, InteriorWall.BORDER_RIGHT, InteriorWall.BORDER_BOTTOM):
            self._draw_cutaway_border(surf, room, wall_id, tx, ty, sx, sy, tile_px)
            return
        self._draw_walkable_floor(surf, room, tx, ty, sx, sy, tile_px)

    def _draw_top_cap(self, surf: pygame.Surface, room: InteriorMap, tx: int, sx: int, sy: int, tile_px: int) -> None:
        """Desenha moldura superior fina logo acima da parede norte (estilo diorama SNES)."""
        if tx == 0 or tx == room.width - 1:
            return
        cap_h = max(4, tile_px // 5)
        cap_col = STONE_WALL_CAP_RGB if room.base_floor == InteriorFloor.STONE else INTERIOR_CAP_RGB
        trim_col = STONE_WALL_TRIM_RGB if room.base_floor == InteriorFloor.STONE else INTERIOR_TRIM_RGB
        pygame.draw.rect(surf, cap_col, (sx, sy + tile_px - cap_h, tile_px, cap_h))
        pygame.draw.rect(surf, trim_col, (sx, sy + tile_px - cap_h, tile_px, max(1, cap_h // 4)))

    def _draw_cutaway_border(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        wall_id: InteriorWall,
        tx: int,
        ty: int,
        sx: int,
        sy: int,
        tile_px: int,
    ) -> None:
        """Renderiza bordas laterais/sul usando arte nativa em madeira ou moldura limpa em pedra."""
        if (tx in (0, room.width - 1)) and ty in (1, room.height - 1):
            self._draw_corner_cap(surf, room, tx, ty, sx, sy, tile_px)
            return
        if room.base_floor == InteriorFloor.OAK:
            self._blit_cell(surf, INTERIOR_WALL_CELLS[wall_id], sx, sy, tile_px)
            self._mask_oak_outer_void(surf, wall_id, sx, sy, tile_px)
            return
        self._draw_stone_cutaway_edge(surf, wall_id, sx, sy, tile_px)

    def _mask_oak_outer_void(
        self,
        surf: pygame.Surface,
        wall_id: InteriorWall,
        sx: int,
        sy: int,
        tile_px: int,
    ) -> None:
        """Substitui a margem externa quase-preta da borda de madeira por preto puro."""
        pad = max(4, (tile_px * 3) // 10)
        if wall_id == InteriorWall.BORDER_LEFT:
            pygame.draw.rect(surf, (0, 0, 0), (sx, sy, pad, tile_px))
        elif wall_id == InteriorWall.BORDER_RIGHT:
            pygame.draw.rect(surf, (0, 0, 0), (sx + tile_px - pad, sy, pad, tile_px))
        else:
            pygame.draw.rect(surf, (0, 0, 0), (sx, sy + tile_px - pad, tile_px, pad))

    def _draw_corner_cap(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        tx: int,
        ty: int,
        sx: int,
        sy: int,
        tile_px: int,
    ) -> None:
        """Fecha quinas externas do contorno da sala com corte limpo em preto + viga."""
        half = tile_px // 2
        cap = STONE_WALL_CAP_RGB if room.base_floor == InteriorFloor.STONE else INTERIOR_CAP_RGB
        if ty == 1:
            rx = sx + half if tx == 0 else sx
            pygame.draw.rect(surf, cap, (rx, sy, half, tile_px))
        else:
            rx = sx + half if tx == 0 else sx
            pygame.draw.rect(surf, cap, (rx, sy, half, half))

    def _draw_stone_cutaway_edge(
        self,
        surf: pygame.Surface,
        wall_id: InteriorWall,
        sx: int,
        sy: int,
        tile_px: int,
    ) -> None:
        """Desenha borda cutaway em pedra harmonizada com piso de laje cinza."""
        half, trim = tile_px // 2, max(3, tile_px // 10)
        self._blit_cell(surf, INTERIOR_FLOOR_CELLS[InteriorFloor.STONE], sx, sy, tile_px)
        void_r, trim_r = self._stone_edge_rects(wall_id, sx, sy, tile_px, half, trim)
        pygame.draw.rect(surf, (0, 0, 0), void_r)
        pygame.draw.rect(surf, STONE_WALL_CAP_RGB, trim_r)

    def _stone_edge_rects(
        self,
        wall_id: InteriorWall,
        sx: int,
        sy: int,
        tile_px: int,
        half: int,
        trim: int,
    ) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
        """Calcula retangulos (vazio preto, moldura pedra) da borda lateral ou sul."""
        if wall_id == InteriorWall.BORDER_LEFT:
            return ((sx, sy, half, tile_px), (sx + half, sy, trim, tile_px))
        if wall_id == InteriorWall.BORDER_RIGHT:
            return ((sx + half, sy, tile_px - half, tile_px), (sx + half - trim, sy, trim, tile_px))
        return ((sx, sy + half, tile_px, tile_px - half), (sx, sy + half - trim, tile_px, trim))

    def _draw_walkable_floor(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        tx: int,
        ty: int,
        sx: int,
        sy: int,
        tile_px: int,
    ) -> None:
        """Desenha piso base, tapete decorativo ou tapete de saida invertido para o sul."""
        fl = InteriorFloor(room.floor[ty][tx])
        if fl == InteriorFloor.VOID:
            return
        if fl == InteriorFloor.DOORMAT:
            surf.blit(self._get_south_doormat(tile_px), (sx, sy))
            return
        self._blit_cell(surf, INTERIOR_FLOOR_CELLS[room.base_floor], sx, sy, tile_px)
        if fl != room.base_floor and fl in INTERIOR_FLOOR_CELLS:
            self._blit_cell(surf, INTERIOR_FLOOR_CELLS[fl], sx, sy, tile_px)

    def _get_south_doormat(self, tile_px: int) -> pygame.Surface:
        """Retorna tile de soleira/tapete de saida invertido em Y para abrir para o sul."""
        hit = self._doormat_cache.get(tile_px)
        if hit is not None:
            return hit
        sheet, r, c = INTERIOR_FLOOR_CELLS[InteriorFloor.DOORMAT]
        cell = self._atlas.get_cell(sheet, r, c, tile_px, tile_px, False)
        flipped = pygame.transform.flip(cell, False, True) if cell is not None else pygame.Surface((tile_px, tile_px))
        self._doormat_cache[tile_px] = flipped
        return flipped

    def _paint_north_wall(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        tile_px: int,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Desenha parede norte (linha 1) e adornos pendurados (quadros e estandartes)."""
        for tx in range(1, room.width - 1):
            wall_id = InteriorWall(room.wall[1][tx])
            sx, sy = tx * tile_px - cam_px, tile_px - cam_py
            if wall_id in INTERIOR_WALL_CELLS:
                self._blit_cell(surf, INTERIOR_WALL_CELLS[wall_id], sx, sy, tile_px)
            prop_id = InteriorProp(room.props[1][tx])
            if prop_id in WALL_MOUNTED_PROPS:
                self._blit_cell(surf, INTERIOR_PROP_CELLS[prop_id], sx, sy, tile_px)

    def _paint_props_and_player(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        state: CityViewState,
        tile_px: int,
        zoom: float,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Desenha mobilia, cidadaos internos e jogador ordenados por Y (3/4)."""
        player_row = int(state.player_y // self._tile_size)
        cits_by_row = _group_citizens_by_row(state.visible_citizens)
        drawn_player = False
        for ty in range(2, room.height - 1):
            if not drawn_player and player_row < ty:
                self._draw_player(surf, state, zoom, cam_px, cam_py)
                drawn_player = True
            self._paint_row_actors_and_props(surf, room, ty, cits_by_row.get(ty, ()), tile_px, zoom, cam_px, cam_py)
        if not drawn_player:
            self._draw_player(surf, state, zoom, cam_px, cam_py)

    def _paint_row_actors_and_props(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        ty: int,
        citizens: tuple[object, ...],
        tile_px: int,
        zoom: float,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Desenha props e cidadaos de uma fileira preservando sobreposicao natural."""
        self._paint_prop_row(surf, room, ty, tile_px, cam_px, cam_py)
        for cit in citizens:
            sx = int(round((cit.tile[0] + 0.5) * self._tile_size * zoom)) - cam_px  # type: ignore[attr-defined]
            sy = int(round((cit.tile[1] + 0.5) * self._tile_size * zoom)) - cam_py  # type: ignore[attr-defined]
            draw_traveler_placeholder(surf, sx, sy, zoom, cit.cloak_rgb)  # type: ignore[attr-defined]

    def _paint_prop_row(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        ty: int,
        tile_px: int,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Desenha toda a mobilia de uma fileira horizontal do salao."""
        for tx in range(1, room.width - 1):
            prop_id = InteriorProp(room.props[ty][tx])
            if prop_id != InteriorProp.EMPTY and prop_id not in WALL_MOUNTED_PROPS:
                self._blit_cell(surf, INTERIOR_PROP_CELLS[prop_id], tx * tile_px - cam_px, ty * tile_px - cam_py, tile_px)

    def _draw_player(self, surf: pygame.Surface, state: CityViewState, zoom: float, cam_px: int, cam_py: int) -> None:
        """Desenha silhueta humana ancorada pelos pes na coordenada exata do interior."""
        px = int(round(state.player_x * zoom)) - cam_px
        py = int(round(state.player_y * zoom)) - cam_py
        draw_traveler_placeholder(surf, px, py, zoom, (64, 152, 92))

    def _stamp_room_emissives(
        self,
        surf: pygame.Surface,
        room: InteriorMap,
        tile_px: int,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Carimba mascaras emissivas reais de lareiras, forjas, janelas, caldeiroes e velas."""
        for ty in range(room.height):
            for tx in range(room.width):
                sx, sy = tx * tile_px - cam_px, ty * tile_px - cam_py
                wall_id, prop_id = InteriorWall(room.wall[ty][tx]), InteriorProp(room.props[ty][tx])
                if wall_id in INTERIOR_EMISSIVE_WALLS:
                    self._blit_cell(surf, INTERIOR_WALL_CELLS[wall_id], sx, sy, tile_px, emissive=True)
                if prop_id in INTERIOR_EMISSIVE_PROPS:
                    self._blit_cell(surf, INTERIOR_PROP_CELLS[prop_id], sx, sy, tile_px, emissive=True)

    def _draw_torch_core(self, surf: pygame.Surface, state: CityViewState, zoom: float, cam_px: int, cam_py: int) -> None:
        """Desenha nucleo quente da tocha na mao do explorador quando ligada."""
        if not state.torch_enabled:
            return
        px = int(round(state.player_x * zoom)) - cam_px
        py = int(round(state.player_y * zoom)) - cam_py - max(3, int(round(PLAYER_VISUAL_HEIGHT_PX * 0.42 * zoom)))
        r = max(2, int(round(PLAYER_VISUAL_WIDTH_PX * 0.16 * zoom)))
        pygame.draw.circle(surf, (255, 228, 126), (px, py), r)

    def _blit_cell(
        self,
        surf: pygame.Surface,
        cell: tuple[str, int, int],
        sx: int,
        sy: int,
        tile_px: int,
        emissive: bool = False,
    ) -> None:
        """Faz blit seguro de uma celula do atlas compartilhado no tamanho tile_px."""
        img = self._atlas.get_cell(cell[0], cell[1], cell[2], tile_px, tile_px, emissive)
        if img is not None:
            surf.blit(img, (sx, sy))


def _group_citizens_by_row(citizens: tuple[object, ...]) -> dict[int, tuple[object, ...]]:
    """Agrupa cidadaos visiveis por fileira Y para ordenacao 3/4 com a mobilia."""
    buckets: dict[int, list[object]] = {}
    for cit in citizens:
        buckets.setdefault(int(cit.tile[1]), []).append(cit)  # type: ignore[attr-defined]
    return {row: tuple(items) for row, items in buckets.items()}
