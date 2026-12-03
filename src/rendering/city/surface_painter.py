"""Pintor 2D compartilhado de chunks reais, detalhes dinamicos travados, emissivos e HUD."""

from __future__ import annotations

import math

import pygame

from config.city import CHUNK_SIZE_TILES, DISTRICT_DEBUG_RGB
from config.npc import NPC_DEMO_COLORS
from config.world import PLAYER_VISUAL_HEIGHT_PX, PLAYER_VISUAL_WIDTH_PX
from src.domain.world.schema import CityMap
from src.rendering.city.atlas import CityAssetAtlas
from src.rendering.city.building_context import CityBuildingContext
from src.rendering.city.chunk_cache import CityChunkCache
from src.rendering.city.detail_painter import CityDetailPainter
from src.rendering.city.dialogue_painter import draw_citizen_nameplates, draw_dialogue_box
from src.rendering.city.interior_painter import InteriorSurfacePainter
from src.rendering.city.protocol import CityViewState, snap_camera_px
from src.rendering.city.trade_painter import draw_trade_panel
from src.rendering.city.traveler_sprite import draw_traveler_placeholder

HUD_BG_RGBA: tuple[int, int, int, int] = (14, 16, 24, 210)
HUD_TEXT_RGB: tuple[int, int, int] = (242, 238, 224)
HUD_ACCENT_RGB: tuple[int, int, int] = (242, 206, 98)


class CitySurfacePainter:
    """Desenha albedo, emissivo e camada UI em superficies pygame para CPU ou ModernGL."""

    def __init__(self, city: CityMap, tile_size: float, backend_tag: str) -> None:
        """Inicializa atlas Hi-Bit 2D, cache de chunks 16x16, pintor de detalhes e fontes."""
        self._city, self._tile_size, self._backend_tag = city, tile_size, backend_tag
        self._atlas = CityAssetAtlas()
        self._context = CityBuildingContext(city)
        self._cache = CityChunkCache(city, max(4, int(tile_size // 2)), self._atlas, self._context)
        self._details = CityDetailPainter(self._atlas, self._context, tile_size)
        self._interior_painter = InteriorSurfacePainter(self._atlas, tile_size)
        self._font = pygame.font.SysFont("consolas", 15, bold=True)
        self._font_sm = pygame.font.SysFont("consolas", 13)

    def paint_albedo(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha interior ativo ou cidade exterior no mesmo cam_px inteiro."""
        if state.interior is not None:
            self._interior_painter.paint_albedo(target, state.interior, state)
            return
        self._paint_city_albedo(target, state)

    def _paint_city_albedo(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha chunks exteriores, detalhes dinamicos e atores ordenados em Y."""
        zoom = state.debug.zoom
        tile_px = max(4, int(round(self._tile_size * zoom)))
        cam_px, cam_py = snap_camera_px(state.camera_x, state.camera_y, zoom)
        self._cache.set_tile_px(tile_px)
        target.fill((12, 14, 20))
        self._draw_visible_chunks(target, tile_px, cam_px, cam_py)
        self._details.paint_dynamic_albedo(target, state, tile_px, zoom, cam_px, cam_py)
        self._draw_actors_y_sorted(target, state, zoom, cam_px, cam_py)

    def paint_emissive(self, target: pygame.Surface, state: CityViewState, scale: float = 1.0) -> None:
        """Desenha mascaras emissivas reais do interior ou da cidade exterior."""
        if state.interior is not None:
            self._interior_painter.paint_emissive(target, state.interior, state, scale)
            return
        self._paint_city_emissive(target, state, scale)

    def _paint_city_emissive(self, target: pygame.Surface, state: CityViewState, scale: float) -> None:
        """Desenha mascaras emissivas exteriores e tocha travados ao cam_px escalado."""
        target.fill((0, 0, 0))
        zoom = state.debug.zoom * scale
        tile_px = max(2, int(round(self._tile_size * zoom)))
        base_cx, base_cy = snap_camera_px(state.camera_x, state.camera_y, state.debug.zoom)
        cam_px, cam_py = int(round(base_cx * scale)), int(round(base_cy * scale))
        if self._atlas.available:
            self._details.paint_emissive_details(target, state, tile_px, zoom, cam_px, cam_py)
        else:
            self._draw_fallback_emissive_windows(target, state, tile_px, cam_px, cam_py)
        self._draw_torch_emissive_core(target, state, zoom, cam_px, cam_py)

    def paint_ui_and_overlays(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha overlays F1..F4 e HUD F5 juntos (compatibilidade com captura direta)."""
        self.paint_world_overlays(target, state)
        self.paint_hud(target, state)

    def paint_world_overlays(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha overlays F1..F4 e etiquetas de cidadaos alinhados ao viewport logico."""
        zoom = state.debug.zoom
        tile_px = max(4, int(round(self._tile_size * zoom)))
        cam_px, cam_py = snap_camera_px(state.camera_x, state.camera_y, zoom)
        if state.interior is None:
            self._paint_debug_layers(target, state, tile_px, cam_px, cam_py)
        if state.visible_citizens:
            draw_citizen_nameplates(target, state.visible_citizens, self._tile_size, zoom, cam_px, cam_py, self._font_sm)
        elif state.interior is None:
            self._draw_social_badges(target, state, zoom, cam_px, cam_py)

    def paint_hud(self, target: pygame.Surface, state: CityViewState) -> None:
        """Desenha faixa superior do HUD (F5), painel de trocas, dialogo ou prompt."""
        if state.debug.show_hud:
            self._draw_hud(target, state)
        if state.trade is not None:
            draw_trade_panel(target, state.trade, self._font, self._font_sm)
        elif state.dialogue is not None:
            draw_dialogue_box(target, state.dialogue, self._font, self._font_sm, self._font_sm)
        elif state.interaction_prompt:
            self._draw_interaction_prompt(target, state.interaction_prompt)

    def _paint_debug_layers(self, target: pygame.Surface, state: CityViewState, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Renderiza apenas os overlays de diagnostico F1..F4 atualmente ligados."""
        if state.debug.show_grid:
            self._draw_grid(target, tile_px, cam_px, cam_py)
        if state.debug.show_districts:
            self._draw_districts(target, tile_px, cam_px, cam_py)
        if state.debug.show_collision:
            self._draw_collision(target, tile_px, cam_px, cam_py)
        if state.debug.show_pois:
            self._draw_pois(target, tile_px, cam_px, cam_py)

    def _draw_visible_chunks(self, surf: pygame.Surface, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Faz blit dos chunks 16x16 usando subtracao inteira pura contra cam_px."""
        sw, sh = surf.get_size()
        chunk_px = CHUNK_SIZE_TILES * tile_px
        max_cx, max_cy = (self._city.params.width - 1) // CHUNK_SIZE_TILES, (self._city.params.height - 1) // CHUNK_SIZE_TILES
        cx0, cx1 = max(0, cam_px // chunk_px), min(max_cx, (cam_px + sw) // chunk_px)
        cy0, cy1 = max(0, cam_py // chunk_px), min(max_cy, (cam_py + sh) // chunk_px)
        for cy in range(cy0, cy1 + 1):
            for cx in range(cx0, cx1 + 1):
                surf.blit(self._cache.get_chunk(cx, cy), (cx * chunk_px - cam_px, cy * chunk_px - cam_py))

    def _draw_torch_emissive_core(self, surf: pygame.Surface, state: CityViewState, zoom: float, cam_px: int, cam_py: int) -> None:
        """Desenha nucleo quente da tocha na altura da mao do personagem quando acesa."""
        if not state.torch_enabled:
            return
        px = int(round(state.player_x * zoom)) - cam_px
        py = int(round(state.player_y * zoom)) - cam_py - max(3, int(round(PLAYER_VISUAL_HEIGHT_PX * 0.42 * zoom)))
        r = max(2, int(round(PLAYER_VISUAL_WIDTH_PX * 0.16 * zoom)))
        pygame.draw.circle(surf, (255, 228, 126), (px, py), r)

    def _draw_fallback_emissive_windows(self, surf: pygame.Surface, state: CityViewState, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Fallback de retangulos quentes caso os PNGs do atlas nao estejam presentes."""
        phase, sw, sh = state.clock.phase.value, surf.get_width(), surf.get_height()
        for bp in self._city.poi_catalog.buildings:
            if phase in bp.emits_light_at:
                wx = bp.door_tile[0] * tile_px + tile_px // 2 - cam_px
                wy = int((bp.door_tile[1] - 1.35) * tile_px) - cam_py
                if -tile_px <= wx <= sw + tile_px and -tile_px <= wy <= sh + tile_px:
                    pygame.draw.rect(surf, (255, 214, 108), (wx - tile_px // 4, wy, max(3, tile_px // 2), max(3, tile_px // 3)))

    def _draw_actors_y_sorted(self, surf: pygame.Surface, state: CityViewState, zoom: float, cam_px: int, cam_py: int) -> None:
        """Desenha jogador e NPCs ordenados por Y continuo (perspectiva 3/4 correta)."""
        actors = [(state.player_y, state.player_x, (64, 152, 92)), *self._collect_npc_actors(state)]
        for wy, wx, rgb in sorted(actors, key=lambda item: item[0]):
            sx, sy = int(round(wx * zoom)) - cam_px, int(round(wy * zoom)) - cam_py
            draw_traveler_placeholder(surf, sx, sy, zoom, rgb)

    def _collect_npc_actors(self, state: CityViewState) -> list[tuple[float, float, tuple[int, int, int]]]:
        """Coleta tuplas (world_y, world_x, cloak_rgb) dos cidadaos ou fixtures ativos."""
        if state.visible_citizens:
            return [(c.world_tile_y * self._tile_size, c.world_tile_x * self._tile_size, c.cloak_rgb) for c in state.visible_citizens]
        return [
            ((st.tile[1] + 0.5) * self._tile_size, (st.tile[0] + 0.5) * self._tile_size, NPC_DEMO_COLORS[i % len(NPC_DEMO_COLORS)])
            for i, (_, st) in enumerate(sorted(state.npc_states.items()))
        ]

    def _draw_social_badges(self, surf: pygame.Surface, state: CityViewState, zoom: float, cam_px: int, cam_py: int) -> None:
        """Desenha etiquetas de NPCs e eventos sociais na camada UI nitida."""
        r = max(4, int(round(state.player_radius * zoom)))
        for npc_id, st in sorted(state.npc_states.items()):
            sx = int(round((st.tile[0] + 0.5) * self._tile_size * zoom)) - cam_px
            sy = int(round((st.tile[1] + 0.5) * self._tile_size * zoom)) - cam_py
            tag = f"{npc_id.replace('fixture_', '')}:{st.activity_id[:8]}"
            surf.blit(self._font_sm.render(tag, True, HUD_TEXT_RGB), (sx - 28, sy + r + 2))
        for ev in state.social_events:
            sx = int(round((ev.tile[0] + 0.5) * self._tile_size * zoom)) - cam_px
            sy = int(round((ev.tile[1] - 0.3) * self._tile_size * zoom)) - cam_py
            surf.blit(self._font_sm.render(f"[{ev.event_id}]", True, HUD_ACCENT_RGB), (sx - 20, sy - 14))

    def _draw_grid(self, surf: pygame.Surface, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Desenha grade de tiles na area visivel (F1)."""
        sw, sh = surf.get_size()
        ox, oy = -(cam_px % tile_px), -(cam_py % tile_px)
        for x in range(ox, sw, tile_px):
            pygame.draw.line(surf, (220, 220, 220, 140), (x, 0), (x, sh), 1)
        for y in range(oy, sh, tile_px):
            pygame.draw.line(surf, (220, 220, 220, 140), (0, y), (sw, y), 1)

    def _draw_districts(self, surf: pygame.Surface, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Desenha contornos e nomes de cada distrito (F2)."""
        for d in self._city.districts:
            r = d.bounds
            rect = pygame.Rect(r.x * tile_px - cam_px, r.y * tile_px - cam_py, r.w * tile_px, r.h * tile_px)
            col = DISTRICT_DEBUG_RGB.get(d.district_id, (255, 255, 255))
            pygame.draw.rect(surf, col, rect, 2)
            surf.blit(self._font.render(f"{d.district_id} ({d.role})", True, col), (rect.x + 6, rect.y + 6))

    def _draw_collision(self, surf: pygame.Surface, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Destaca celulas solidas (vermelho) e oclusores 3/4 (ciano) (F3)."""
        sw, sh = surf.get_width(), surf.get_height()
        x0, x1 = max(0, cam_px // tile_px), min(self._city.params.width - 1, (cam_px + sw) // tile_px)
        y0, y1 = max(0, cam_py // tile_px), min(self._city.params.height - 1, (cam_py + sh) // tile_px)
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                sx, sy = tx * tile_px - cam_px, ty * tile_px - cam_py
                if self._city.occluders[ty][tx]:
                    pygame.draw.rect(surf, (72, 232, 248), (sx + 1, sy + 1, tile_px - 2, tile_px - 2), 2)
                elif self._city.collision[ty][tx]:
                    pygame.draw.rect(surf, (238, 76, 76), (sx + 1, sy + 1, tile_px - 2, tile_px - 2), 1)

    def _draw_pois(self, surf: pygame.Surface, tile_px: int, cam_px: int, cam_py: int) -> None:
        """Exibe portas (amarelo) e POIs publicos com rotulo (F4)."""
        for bp in self._city.poi_catalog.buildings:
            sx, sy = bp.door_tile[0] * tile_px + tile_px // 2 - cam_px, bp.door_tile[1] * tile_px + tile_px // 2 - cam_py
            pygame.draw.circle(surf, (255, 224, 72), (sx, sy), max(3, tile_px // 5))
        for pp in self._city.poi_catalog.public_pois:
            sx, sy = pp.tile[0] * tile_px + tile_px // 2 - cam_px, pp.tile[1] * tile_px + tile_px // 2 - cam_py
            pygame.draw.circle(surf, (242, 108, 226), (sx, sy), max(4, tile_px // 4))
            surf.blit(self._font_sm.render(pp.ref_type, True, (255, 190, 248)), (sx + 6, sy - 6))

    def _draw_hud(self, surf: pygame.Surface, state: CityViewState) -> None:
        """Desenha faixa superior do HUD com local (exterior ou interior), relogio e atalhos."""
        tx, ty = int(state.player_x // self._tile_size), int(state.player_y // self._tile_size)
        loc = f"Interior: {state.interior.title}" if state.interior is not None else self._city.district_at(tx, ty)
        paused = " [PAUSADO]" if state.clock.paused else ""
        l1 = f"{state.clock.format_hhmm()} | {state.clock.phase.value} | Dia {state.clock.day_index} ({state.clock.speed_multiplier:.0f}x){paused} | FPS: {state.fps:.0f} | {loc} ({tx},{ty})"
        astro = "Interno (HDR)" if state.interior is not None else f"{'Sol' if state.celestial.body == 'SUN' else 'Lua'} {math.degrees(state.celestial.elevation_rad):.0f}°"
        l2 = f"Ouro: {state.player_gold}g | Zoom: {state.debug.zoom:.2f}x | Tocha[L]: {'ON' if state.torch_enabled else 'OFF'} | NPCs: {len(state.visible_citizens)}/{len(state.npc_states)} | {astro}"
        l3 = "WASD: andar | E: conversar/entrar | B: trocar com mercador | P: pausar | [ ]: -/+30m | T: vel. | L: tocha | Z: zoom | ESC: menu"
        self._blit_hud_panel(surf, l1, l2, l3)

    def _blit_hud_panel(self, surf: pygame.Surface, l1: str, l2: str, l3: str) -> None:
        """Desenha fundo translucido da barra superior e escreve as tres linhas de texto."""
        panel = pygame.Surface((surf.get_width(), 64), pygame.SRCALPHA)
        panel.fill(HUD_BG_RGBA)
        surf.blit(panel, (0, 0))
        self._blit_hud_text(surf, l1, l2, l3)

    def _draw_interaction_prompt(self, surf: pygame.Surface, prompt: str) -> None:
        """Desenha placa contextual dourada compacta na base da tela para portas/interacao."""
        txt = self._font.render(prompt, True, HUD_ACCENT_RGB)
        pad_x, pad_y = 14, 6
        box = pygame.Rect(0, 0, txt.get_width() + pad_x * 2, txt.get_height() + pad_y * 2)
        box.centerx, box.bottom = surf.get_width() // 2, surf.get_height() - 8
        pill = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.rect(pill, (16, 14, 22, 224), pill.get_rect(), border_radius=8)
        pygame.draw.rect(pill, (218, 178, 86, 235), pill.get_rect(), 2, border_radius=8)
        surf.blit(pill, box.topleft)
        surf.blit(txt, (box.x + pad_x, box.y + pad_y))

    def _blit_hud_text(self, surf: pygame.Surface, l1: str, l2: str, l3: str) -> None:
        """Escreve as tres linhas informativas do HUD no topo."""
        surf.blit(self._font.render(l1, True, HUD_ACCENT_RGB), (10, 6))
        surf.blit(self._font_sm.render(l2, True, HUD_TEXT_RGB), (10, 26))
        surf.blit(self._font_sm.render(l3, True, (176, 188, 206)), (10, 44))
