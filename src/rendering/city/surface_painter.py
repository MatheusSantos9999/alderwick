"""Pintor 2D compartilhado de chunks, janelas emissivas, entidades e overlays de debug."""

from __future__ import annotations

import math

import pygame

from config.city import CHUNK_SIZE_TILES, DISTRICT_DEBUG_RGB
from config.npc import NPC_DEMO_COLORS
from src.domain.world.schema import CityMap
from src.rendering.city.chunk_cache import CityChunkCache
from src.rendering.city.protocol import CityViewState

HUD_BG_RGBA: tuple[int, int, int, int] = (14, 16, 24, 210)
HUD_TEXT_RGB: tuple[int, int, int] = (242, 238, 224)
HUD_ACCENT_RGB: tuple[int, int, int] = (242, 206, 98)


class CitySurfacePainter:
    """Desenha albedo, emissivo e camada UI em superficies pygame para CPU ou ModernGL."""

    def __init__(self, city: CityMap, tile_size: float, backend_tag: str) -> None:
        """Inicializa cache de chunks 16x16 e fontes do HUD."""
        self._city = city
        self._tile_size = tile_size
        self._backend_tag = backend_tag
        self._cache = CityChunkCache(city, max(4, int(tile_size // 2)))
        self._font = pygame.font.SysFont("consolas", 15, bold=True)
        self._font_sm = pygame.font.SysFont("consolas", 13)

    def paint_albedo(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha chunks visiveis, jogador e NPCs na superficie de albedo limpa."""
        zoom = state.debug.zoom
        tile_px = max(4, int(round(self._tile_size * zoom)))
        self._cache.set_tile_px(tile_px)
        target.fill((12, 14, 20))
        self._draw_visible_chunks(target, state, tile_px, zoom)
        self._draw_player(target, state, zoom)
        self._draw_npcs(target, state, zoom)

    def paint_emissive(self, target: pygame.Surface, state: CityViewState, scale: float = 1.0) -> None:
        """Desenha janelas acesas e nucleo da tocha na camada emissiva pura."""
        target.fill((0, 0, 0))
        zoom = state.debug.zoom * scale
        tile_px = max(2, int(round(self._tile_size * zoom)))
        self._draw_emissive_windows(target, state, tile_px, zoom)
        if state.torch_enabled:
            px = int((state.player_x - state.camera_x) * zoom)
            py = int((state.player_y - state.camera_y) * zoom)
            r = max(2, int(round(state.player_radius * zoom)) // 3)
            pygame.draw.circle(target, (255, 228, 126), (px, py), r)

    def paint_ui_and_overlays(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha overlays F1..F4 e HUD F5 juntos (compatibilidade com captura direta)."""
        self.paint_world_overlays(target, state)
        self.paint_hud(target, state)

    def paint_world_overlays(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha overlays F1..F4 e etiquetas de NPCs alinhados ao viewport logico."""
        zoom = state.debug.zoom
        tile_px = max(4, int(round(self._tile_size * zoom)))
        self._paint_debug_layers(target, state, tile_px, zoom)
        self._draw_social_badges(target, state, zoom)

    def paint_hud(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha faixa superior do HUD (F5) em resolucao nativa da janela."""
        if state.debug.show_hud:
            self._draw_hud(target, state)

    def _paint_debug_layers(self, target: pygame.Surface, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Renderiza apenas os overlays de diagnostico F1..F4 atualmente ligados."""
        if state.debug.show_grid:
            self._draw_grid(target, state, tile_px, zoom)
        if state.debug.show_districts:
            self._draw_districts(target, state, tile_px, zoom)
        if state.debug.show_collision:
            self._draw_collision(target, state, tile_px, zoom)
        if state.debug.show_pois:
            self._draw_pois(target, state, tile_px, zoom)

    def _draw_visible_chunks(self, surf: pygame.Surface, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Faz blit apenas dos chunks 16x16 dentro da camera."""
        sw, sh = surf.get_size()
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        chunk_px = CHUNK_SIZE_TILES * tile_px
        max_cx, max_cy = (self._city.params.width - 1) // CHUNK_SIZE_TILES, (self._city.params.height - 1) // CHUNK_SIZE_TILES
        cx0, cx1 = max(0, int(cam_sx // chunk_px)), min(max_cx, int((cam_sx + sw) // chunk_px))
        cy0, cy1 = max(0, int(cam_sy // chunk_px)), min(max_cy, int((cam_sy + sh) // chunk_px))
        for cy in range(cy0, cy1 + 1):
            for cx in range(cx0, cx1 + 1):
                surf.blit(self._cache.get_chunk(cx, cy), (int(cx * chunk_px - cam_sx), int(cy * chunk_px - cam_sy)))

    def _draw_emissive_windows(self, surf: pygame.Surface, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Desenha retangulos quentes nas janelas de edificios ativos na fase atual."""
        phase, sw, sh = state.clock.phase.value, surf.get_width(), surf.get_height()
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        for bp in self._city.poi_catalog.buildings:
            if phase in bp.emits_light_at:
                wx = int((bp.door_tile[0] + 0.5) * tile_px - cam_sx)
                wy = int((bp.door_tile[1] - 1.35) * tile_px - cam_sy)
                if -tile_px <= wx <= sw + tile_px and -tile_px <= wy <= sh + tile_px:
                    pygame.draw.rect(surf, (255, 214, 108), (wx - tile_px // 4, wy, max(3, tile_px // 2), max(3, tile_px // 3)))

    def _draw_player(self, surf: pygame.Surface, state: CityViewState, zoom: float) -> None:
        """Desenha placeholder circular do jogador com contorno nitido."""
        px, py = int((state.player_x - state.camera_x) * zoom), int((state.player_y - state.camera_y) * zoom)
        r = max(5, int(round(state.player_radius * zoom)))
        pygame.draw.circle(surf, (20, 18, 28), (px, py), r + 2)
        pygame.draw.circle(surf, (82, 206, 114), (px, py), r)

    def _draw_npcs(self, surf: pygame.Surface, state: CityViewState, zoom: float) -> None:
        """Desenha pontos coloridos de NPCs sinteticos (--demo-npcs)."""
        r = max(5, int(round(self._tile_size * 0.28 * zoom)))
        for idx, (_, st) in enumerate(sorted(state.npc_states.items())):
            sx = int((st.tile[0] + 0.5) * self._tile_size * zoom - state.camera_x * zoom)
            sy = int((st.tile[1] + 0.5) * self._tile_size * zoom - state.camera_y * zoom)
            pygame.draw.circle(surf, (18, 18, 24), (sx, sy), r + 2)
            pygame.draw.circle(surf, NPC_DEMO_COLORS[idx % len(NPC_DEMO_COLORS)], (sx, sy), r)

    def _draw_social_badges(self, surf: pygame.Surface, state: CityViewState, zoom: float) -> None:
        """Desenha etiquetas de NPCs e eventos sociais na camada UI nitida."""
        r = max(5, int(round(self._tile_size * 0.28 * zoom)))
        for npc_id, st in sorted(state.npc_states.items()):
            sx = int((st.tile[0] + 0.5) * self._tile_size * zoom - state.camera_x * zoom)
            sy = int((st.tile[1] + 0.5) * self._tile_size * zoom - state.camera_y * zoom)
            tag = f"{npc_id.replace('fixture_', '')}:{st.activity_id[:8]}"
            surf.blit(self._font_sm.render(tag, True, HUD_TEXT_RGB), (sx - 28, sy + r + 2))
        for ev in state.social_events:
            sx = int((ev.tile[0] + 0.5) * self._tile_size * zoom - state.camera_x * zoom)
            sy = int((ev.tile[1] - 0.3) * self._tile_size * zoom - state.camera_y * zoom)
            surf.blit(self._font_sm.render(f"[{ev.event_id}]", True, HUD_ACCENT_RGB), (sx - 20, sy - 14))

    def _draw_grid(self, surf: pygame.Surface, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Desenha grade de tiles na area visivel (F1)."""
        sw, sh = surf.get_size()
        ox, oy = -(int(state.camera_x * zoom) % tile_px), -(int(state.camera_y * zoom) % tile_px)
        for x in range(ox, sw, tile_px):
            pygame.draw.line(surf, (220, 220, 220, 140), (x, 0), (x, sh), 1)
        for y in range(oy, sh, tile_px):
            pygame.draw.line(surf, (220, 220, 220, 140), (0, y), (sw, y), 1)

    def _draw_districts(self, surf: pygame.Surface, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Desenha contornos e nomes de cada distrito (F2)."""
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        for d in self._city.districts:
            r = d.bounds
            rect = pygame.Rect(int(r.x * tile_px - cam_sx), int(r.y * tile_px - cam_sy), r.w * tile_px, r.h * tile_px)
            col = DISTRICT_DEBUG_RGB.get(d.district_id, (255, 255, 255))
            pygame.draw.rect(surf, col, rect, 2)
            surf.blit(self._font.render(f"{d.district_id} ({d.role})", True, col), (rect.x + 6, rect.y + 6))

    def _draw_collision(self, surf: pygame.Surface, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Destaca celulas solidas (vermelho) e oclusores 3/4 (ciano) (F3)."""
        cam_sx, cam_sy, sw, sh = state.camera_x * zoom, state.camera_y * zoom, surf.get_width(), surf.get_height()
        x0, x1 = max(0, int(cam_sx // tile_px)), min(self._city.params.width - 1, int((cam_sx + sw) // tile_px))
        y0, y1 = max(0, int(cam_sy // tile_px)), min(self._city.params.height - 1, int((cam_sy + sh) // tile_px))
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                sx, sy = int(tx * tile_px - cam_sx), int(ty * tile_px - cam_sy)
                if self._city.occluders[ty][tx]:
                    pygame.draw.rect(surf, (72, 232, 248), (sx + 1, sy + 1, tile_px - 2, tile_px - 2), 2)
                elif self._city.collision[ty][tx]:
                    pygame.draw.rect(surf, (238, 76, 76), (sx + 1, sy + 1, tile_px - 2, tile_px - 2), 1)

    def _draw_pois(self, surf: pygame.Surface, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Exibe portas (amarelo) e POIs publicos com rotulo (F4)."""
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        for bp in self._city.poi_catalog.buildings:
            sx, sy = int((bp.door_tile[0] + 0.5) * tile_px - cam_sx), int((bp.door_tile[1] + 0.5) * tile_px - cam_sy)
            pygame.draw.circle(surf, (255, 224, 72), (sx, sy), max(3, tile_px // 5))
        for pp in self._city.poi_catalog.public_pois:
            sx, sy = int((pp.tile[0] + 0.5) * tile_px - cam_sx), int((pp.tile[1] + 0.5) * tile_px - cam_sy)
            pygame.draw.circle(surf, (242, 108, 226), (sx, sy), max(4, tile_px // 4))
            surf.blit(self._font_sm.render(pp.ref_type, True, (255, 190, 248)), (sx + 6, sy - 6))

    def _draw_hud(self, surf: pygame.Surface, state: CityViewState) -> None:
        """Desenha faixa superior do HUD com relogio, fase, FPS, seed, SHA e backend."""
        tx, ty = int(state.player_x // self._tile_size), int(state.player_y // self._tile_size)
        paused = " [PAUSADO]" if state.clock.paused else ""
        l1 = f"{state.clock.format_hhmm()} | {state.clock.phase.value} | Dia {state.clock.day_index} ({state.clock.speed_multiplier:.0f}x){paused} | FPS: {state.fps:.0f} | {self._city.district_at(tx, ty)} ({tx},{ty})"
        astro = f"{'Sol' if state.celestial.body == 'SUN' else 'Lua'} {math.degrees(state.celestial.elevation_rad):.0f}°"
        l2 = f"Seed: {self._city.params.seed} | SHA: {self._city.content_sha256[:12]} | Zoom: {state.debug.zoom:.2f}x | Tocha[L]: {'ON' if state.torch_enabled else 'OFF'} | {astro} | {self._backend_tag}"
        l3 = "WASD: andar | P: pausar | [ ]: -/+30m | T: vel. tempo | L: tocha | Z: zoom | F1-F5: debug | ESC: menu/opcoes"
        panel = pygame.Surface((surf.get_width(), 64), pygame.SRCALPHA)
        panel.fill(HUD_BG_RGBA)
        surf.blit(panel, (0, 0))
        self._blit_hud_text(surf, l1, l2, l3)

    def _blit_hud_text(self, surf: pygame.Surface, l1: str, l2: str, l3: str) -> None:
        """Escreve as tres linhas informativas do HUD no topo."""
        surf.blit(self._font.render(l1, True, HUD_ACCENT_RGB), (10, 6))
        surf.blit(self._font_sm.render(l2, True, HUD_TEXT_RGB), (10, 26))
        surf.blit(self._font_sm.render(l3, True, (176, 188, 206)), (10, 44))
