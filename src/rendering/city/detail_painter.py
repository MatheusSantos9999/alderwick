"""Pintor dinamico travado em pixel inteiro (zero tremor) de portas, placas, janelas e luzes."""

from __future__ import annotations

import math

import pygame

from config.assets import (
    CELL_BRAZIER,
    CELL_DOOR_DOUBLE_CLOSED,
    CELL_DOOR_DOUBLE_OPEN,
    CELL_DOOR_SINGLE_CLOSED,
    CELL_DOOR_SINGLE_OPEN,
    CELL_FORGE_GRATE,
    CELL_LAMP_FRAMES,
    CELL_TOWER_DIAL,
    CELL_TUDOR_WIN_LIT,
    DOOR_DOUBLE_TILE_SIZE,
    DOOR_PROXIMITY_TILES,
    DOOR_SINGLE_TILE_SIZE,
    LAMP_ANIM_HZ,
    LAMP_VISUAL_SCALE,
    PLAZA_LAMP_PHASES,
    SIGN_VISUAL_SCALE,
    SheetCell,
)
from src.domain.world.emissive_lights import StreetLightAnchor
from src.rendering.city.atlas import CityAssetAtlas
from src.rendering.city.building_context import BuildingVisualMeta, CityBuildingContext
from src.rendering.city.protocol import CityViewState, snap_camera_px


def compute_door_screen_pos(
    door_tile: tuple[int, int],
    tile_px: int,
    door_size: tuple[int, int],
    cam_px: int,
    cam_py: int,
) -> tuple[int, int]:
    """Calcula posicao inteira de tela da porta relativa ao mesmo cam_px dos chunks."""
    dx, dy = door_tile
    dw, dh = door_size
    wx = dx * tile_px + (tile_px - dw) // 2
    wy = (dy + 1) * tile_px - dh
    return (wx - cam_px, wy - cam_py)


def compute_sign_screen_pos(
    sign_tile: tuple[int, int],
    tile_px: int,
    sign_px: int,
    cam_px: int,
    cam_py: int,
) -> tuple[int, int]:
    """Calcula posicao inteira de tela da placa pendurada travada na parede."""
    tx, ty = sign_tile
    wx = tx * tile_px + (tile_px - sign_px) // 2
    wy = ty * tile_px + tile_px // 6 - sign_px // 3
    return (wx - cam_px, wy - cam_py)


class CityDetailPainter:
    """Desenha elementos arquitetonicos dinamicos e mascaras emissivas sem tremor de subpixel."""

    def __init__(
        self,
        atlas: CityAssetAtlas,
        context: CityBuildingContext,
        tile_size: float,
    ) -> None:
        """Armazena atlas Hi-Bit 2D, contexto de edificios e tamanho logico do tile."""
        self._atlas = atlas
        self._ctx = context
        self._tile_size = tile_size

    def paint_dynamic_albedo(
        self,
        surf: pygame.Surface,
        state: CityViewState,
        tile_px: int,
        zoom: float,
        cam_px: int | None = None,
        cam_py: int | None = None,
    ) -> None:
        """Desenha janelas acesas, portas, placas, mostrador e lampioes travados em cam_px."""
        if not self._atlas.available:
            return
        cx, cy = snap_camera_px(state.camera_x, state.camera_y, zoom) if cam_px is None or cam_py is None else (cam_px, cam_py)
        self._draw_buildings_albedo(surf, state, tile_px, cx, cy)
        self._draw_clock_dial(surf, tile_px, cx, cy, emissive=False)
        self._draw_street_lights(surf, state, tile_px, cx, cy, emissive=False)

    def paint_emissive_details(
        self,
        surf: pygame.Surface,
        state: CityViewState,
        tile_px: int,
        zoom: float,
        cam_px: int | None = None,
        cam_py: int | None = None,
    ) -> None:
        """Carimba mascaras emissivas pixel-perfeitas travadas no mesmo grid inteiro."""
        if not self._atlas.available:
            return
        cx, cy = snap_camera_px(state.camera_x, state.camera_y, zoom) if cam_px is None or cam_py is None else (cam_px, cam_py)
        self._draw_buildings_emissive(surf, state, tile_px, cx, cy)
        if self._tower_is_lit(state.clock.phase.value):
            self._draw_clock_dial(surf, tile_px, cx, cy, emissive=True)
        if state.clock.phase.value in PLAZA_LAMP_PHASES:
            self._draw_street_lights(surf, state, tile_px, cx, cy, emissive=True)

    def _draw_buildings_albedo(
        self,
        surf: pygame.Surface,
        state: CityViewState,
        tile_px: int,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Percorre apenas edificios visiveis pintando janelas ativas, porta e placa coerente."""
        phase, sw, sh = state.clock.phase.value, surf.get_width(), surf.get_height()
        for meta in self._ctx.buildings:
            if not self._rect_visible(meta, tile_px, cam_px, cam_py, sw, sh):
                continue
            if phase in meta.emits_light_at:
                for wx, wy in meta.window_tiles:
                    self._blit_tile_cell(surf, CELL_TUDOR_WIN_LIT, wx, wy, tile_px, cam_px, cam_py, False)
            self._draw_door(surf, meta, state, tile_px, cam_px, cam_py, emissive=False)
            self._draw_sign(surf, meta, tile_px, cam_px, cam_py)

    def _draw_buildings_emissive(
        self,
        surf: pygame.Surface,
        state: CityViewState,
        tile_px: int,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Carimba mascaras emissivas de janelas, forja e portas abertas visiveis."""
        phase, sw, sh = state.clock.phase.value, surf.get_width(), surf.get_height()
        for meta in self._ctx.buildings:
            if not self._rect_visible(meta, tile_px, cam_px, cam_py, sw, sh):
                continue
            if phase in meta.emits_light_at:
                self._blit_building_emissive_tiles(surf, meta, tile_px, cam_px, cam_py)
            if self._is_player_near_door(meta, state):
                self._draw_door(surf, meta, state, tile_px, cam_px, cam_py, emissive=True)

    def _blit_building_emissive_tiles(
        self,
        surf: pygame.Surface,
        meta: BuildingVisualMeta,
        tile_px: int,
        cam_px: int,
        cam_py: int,
    ) -> None:
        """Carimba vidro emissivo das janelas Tudor e grelha de fogo da ferraria."""
        for wx, wy in meta.window_tiles:
            self._blit_tile_cell(surf, CELL_TUDOR_WIN_LIT, wx, wy, tile_px, cam_px, cam_py, True)
        if meta.forge_tile is not None:
            fx, fy = meta.forge_tile
            self._blit_tile_cell(surf, CELL_FORGE_GRATE, fx, fy, tile_px, cam_px, cam_py, True)

    def _draw_door(
        self,
        surf: pygame.Surface,
        meta: BuildingVisualMeta,
        state: CityViewState,
        tile_px: int,
        cam_px: int,
        cam_py: int,
        emissive: bool,
    ) -> None:
        """Desenha porta simples ou dupla ancorada por subtracao inteira pura."""
        opened = self._is_player_near_door(meta, state)
        if emissive and not opened:
            return
        cell = self._door_cell(meta.is_double_door, opened)
        tw, th = DOOR_DOUBLE_TILE_SIZE if meta.is_double_door else DOOR_SINGLE_TILE_SIZE
        dw, dh = max(2, int(round(tile_px * tw))), max(3, int(round(tile_px * th)))
        sprite = self._atlas.get_cell(cell[0], cell[1], cell[2], dw, dh, emissive=emissive)
        if sprite is not None:
            surf.blit(sprite, compute_door_screen_pos(meta.spec.door_tile, tile_px, (dw, dh), cam_px, cam_py))

    def _draw_sign(self, surf: pygame.Surface, meta: BuildingVisualMeta, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Desenha placa pendurada coerente travada por subtracao inteira pura."""
        if meta.sign_tile is None or meta.sign_cell is None:
            return
        sz = max(4, int(round(tile_px * SIGN_VISUAL_SCALE)))
        sprite = self._atlas.get_cell(meta.sign_cell[0], meta.sign_cell[1], meta.sign_cell[2], sz, sz, emissive=False)
        if sprite is not None:
            surf.blit(sprite, compute_sign_screen_pos(meta.sign_tile, tile_px, sz, cam_px, cam_py))

    def _draw_clock_dial(self, surf: pygame.Surface, tile_px: int, cam_px: int, cam_py: int, emissive: bool) -> None:
        """Desenha o Mostrador Astronomico 2x2 centralizado na fachada da Torre do Relogio."""
        tower = self._ctx.clock_tower
        if tower is None:
            return
        r, size = tower.spec.bounds, max(4, tile_px * 2)
        sx, sy = (r.x + r.w // 2 - 1) * tile_px - cam_px, (r.y + 3) * tile_px - cam_py
        if sx + size < 0 or sy + size < 0 or sx > surf.get_width() or sy > surf.get_height():
            return
        sprite = self._atlas.get_cell(CELL_TOWER_DIAL[0], CELL_TOWER_DIAL[1], CELL_TOWER_DIAL[2], size, size, emissive=emissive)
        if sprite is not None:
            surf.blit(sprite, (sx, sy))

    def _draw_street_lights(
        self,
        surf: pygame.Surface,
        state: CityViewState,
        tile_px: int,
        cam_px: int,
        cam_py: int,
        emissive: bool,
    ) -> None:
        """Desenha lampioes animados (2 quadros) e braseiros da praca central e largos."""
        sw, sh = surf.get_width(), surf.get_height()
        frame = int(state.elapsed_s * LAMP_ANIM_HZ) % len(CELL_LAMP_FRAMES)
        for anchor in self._ctx.street_lights:
            self._blit_street_anchor(surf, anchor, frame, tile_px, cam_px, cam_py, sw, sh, emissive)

    def _blit_street_anchor(
        self,
        surf: pygame.Surface,
        anchor: StreetLightAnchor,
        frame: int,
        tile_px: int,
        cam_px: int,
        cam_py: int,
        sw: int,
        sh: int,
        emissive: bool,
    ) -> None:
        """Desenha um unico lampiao ou braseiro ancorado em pixel inteiro se estiver visivel."""
        cell = CELL_BRAZIER if anchor.kind == "BRAZIER" else CELL_LAMP_FRAMES[frame]
        sz = max(4, int(round(tile_px * (1.0 if anchor.kind == "BRAZIER" else LAMP_VISUAL_SCALE))))
        sx = anchor.tile[0] * tile_px + (tile_px - sz) // 2 - cam_px
        sy = (anchor.tile[1] + 1) * tile_px - sz - cam_py
        if sx + sz < 0 or sy + sz < 0 or sx > sw or sy > sh:
            return
        sprite = self._atlas.get_cell(cell[0], cell[1], cell[2], sz, sz, emissive=emissive)
        if sprite is not None:
            surf.blit(sprite, (sx, sy))

    def _blit_tile_cell(
        self,
        surf: pygame.Surface,
        cell: SheetCell,
        tx: int,
        ty: int,
        tile_px: int,
        cam_px: int,
        cam_py: int,
        emissive: bool,
    ) -> None:
        """Desenha uma celula 1x1 de atlas alinhada por subtracao inteira pura."""
        sprite = self._atlas.get_cell(cell[0], cell[1], cell[2], tile_px, tile_px, emissive=emissive)
        if sprite is not None:
            surf.blit(sprite, (tx * tile_px - cam_px, ty * tile_px - cam_py))

    def _door_cell(self, is_double: bool, opened: bool) -> SheetCell:
        """Seleciona variante fechada ou aberta da porta simples/dupla."""
        if is_double:
            return CELL_DOOR_DOUBLE_OPEN if opened else CELL_DOOR_DOUBLE_CLOSED
        return CELL_DOOR_SINGLE_OPEN if opened else CELL_DOOR_SINGLE_CLOSED

    def _is_player_near_door(self, meta: BuildingVisualMeta, state: CityViewState) -> bool:
        """Verifica se o jogador esta proximo a soleira externa da porta."""
        dx = (state.player_x / self._tile_size) - (meta.spec.door_outside_tile[0] + 0.5)
        dy = (state.player_y / self._tile_size) - (meta.spec.door_outside_tile[1] + 0.5)
        return math.hypot(dx, dy) <= DOOR_PROXIMITY_TILES

    def _tower_is_lit(self, phase: str) -> bool:
        """Retorna True quando o mostrador da Torre do Relogio deve emitir brilho."""
        return self._ctx.clock_tower is not None and phase in self._ctx.clock_tower.emits_light_at

    def _rect_visible(
        self,
        meta: BuildingVisualMeta,
        tile_px: int,
        cam_px: int,
        cam_py: int,
        sw: int,
        sh: int,
    ) -> bool:
        """Testa interseccao AABB do edificio (com folga de 1 tile) com a tela."""
        r = meta.spec.bounds
        x0, y0 = r.x * tile_px - cam_px - tile_px, r.y * tile_px - cam_py - tile_px
        x1, y1 = r.x2 * tile_px - cam_px + tile_px, r.y2 * tile_px - cam_py + tile_px
        return x1 >= 0 and y1 >= 0 and x0 <= sw and y0 <= sh
