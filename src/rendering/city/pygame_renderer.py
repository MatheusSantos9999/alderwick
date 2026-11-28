"""Visualizador pygame 2D com culling de chunks, dia/noite, luz aditiva e overlays."""

from __future__ import annotations

import pygame

from config.city import CHUNK_SIZE_TILES, DISTRICT_DEBUG_RGB
from config.npc import NPC_DEMO_COLORS
from config.world import TILE_SIZE
from src.domain.lighting_model import LightSource, NullShadowProvider, ShadowProvider
from src.domain.world.schema import CityMap
from src.rendering.city.chunk_cache import CityChunkCache
from src.rendering.city.protocol import CityViewState

LIGHTMAP_DIVISOR: int = 4
HUD_BG_RGBA: tuple[int, int, int, int] = (14, 16, 24, 210)
HUD_TEXT_RGB: tuple[int, int, int] = (242, 238, 224)
HUD_ACCENT_RGB: tuple[int, int, int] = (242, 206, 98)


class PygameCityRenderer:
    """Implementacao 2D simples de CityRenderer com chunks cacheados e ciclo dia/noite."""

    def __init__(
        self,
        screen: pygame.Surface,
        city: CityMap,
        tile_size: int = TILE_SIZE,
        shadow_provider: ShadowProvider | None = None,
    ) -> None:
        """Configura superficie de exibicao, cache de chunks, fontes e mapa de luz 2D."""
        self._screen = screen
        self._city = city
        self._tile_size = float(tile_size)
        self._shadows = shadow_provider or NullShadowProvider()
        self._cache = CityChunkCache(city, max(4, tile_size // 2))
        self._font = pygame.font.SysFont("consolas", 15, bold=True)
        self._font_sm = pygame.font.SysFont("consolas", 13)
        self._torch_cache: dict[tuple[int, tuple[int, int, int]], pygame.Surface] = {}

    def resize(self, width: int, height: int) -> None:
        """Atualiza referencia da superficie de tela apos redimensionamento."""
        _ = (width, height)
        self._screen = pygame.display.get_surface() or self._screen

    def release(self) -> None:
        """Limpa caches de superficies alocadas pelo renderer."""
        self._torch_cache.clear()

    def render(self, state: CityViewState) -> None:
        """Desenha chunks visiveis, janelas acesas, jogador, NPCs, luz dia/noite e HUD."""
        zoom = state.debug.zoom
        tile_px = max(4, int(round(self._tile_size * zoom)))
        self._cache.set_tile_px(tile_px)
        self._screen.fill((12, 14, 20))
        self._draw_visible_chunks(state, tile_px, zoom)
        self._draw_window_lights(state, tile_px, zoom)
        self._draw_entities(state, zoom)
        self._apply_day_night_lighting(state, zoom)
        self._draw_debug_overlays(state, tile_px, zoom)

    def _draw_visible_chunks(self, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Faz blit apenas dos chunks 16x16 dentro do frustum atual da camera."""
        sw, sh = self._screen.get_size()
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        chunk_px = CHUNK_SIZE_TILES * tile_px
        max_cx = (self._city.params.width - 1) // CHUNK_SIZE_TILES
        max_cy = (self._city.params.height - 1) // CHUNK_SIZE_TILES
        cx0, cx1 = max(0, int(cam_sx // chunk_px)), min(max_cx, int((cam_sx + sw) // chunk_px))
        cy0, cy1 = max(0, int(cam_sy // chunk_px)), min(max_cy, int((cam_sy + sh) // chunk_px))
        for cy in range(cy0, cy1 + 1):
            for cx in range(cx0, cx1 + 1):
                self._screen.blit(self._cache.get_chunk(cx, cy), (int(cx * chunk_px - cam_sx), int(cy * chunk_px - cam_sy)))

    def _draw_window_lights(self, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Acende marcadores quentes de janelas em edificios ativos na fase atual."""
        if state.ambient.emissive_gain < 0.25:
            return
        phase, sw, sh = state.clock.phase.value, self._screen.get_width(), self._screen.get_height()
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        for bp in self._city.poi_catalog.buildings:
            if phase in bp.emits_light_at:
                wx = int((bp.door_tile[0] + 0.5) * tile_px - cam_sx)
                wy = int((bp.door_tile[1] - 1.35) * tile_px - cam_sy)
                if -tile_px <= wx <= sw + tile_px and -tile_px <= wy <= sh + tile_px:
                    pygame.draw.rect(self._screen, (255, 224, 124), (wx - tile_px // 4, wy, max(3, tile_px // 2), max(3, tile_px // 3)))

    def _draw_entities(self, state: CityViewState, zoom: float) -> None:
        """Desenha jogador placeholder (circulo verde) e NPCs sinteticos se --demo-npcs."""
        self._draw_player(state, zoom)
        for idx, (npc_id, st) in enumerate(sorted(state.npc_states.items())):
            self._draw_npc_dot(npc_id, st.tile, st.activity_id, idx, state, zoom)
        for ev in state.social_events:
            sx = int((ev.tile[0] + 0.5) * self._tile_size * zoom - state.camera_x * zoom)
            sy = int((ev.tile[1] - 0.3) * self._tile_size * zoom - state.camera_y * zoom)
            self._screen.blit(self._font_sm.render(f"[{ev.event_id}]", True, HUD_ACCENT_RGB), (sx - 20, sy - 14))

    def _draw_player(self, state: CityViewState, zoom: float) -> None:
        """Desenha o explorador circular com contorno nitido e nucleo da tocha."""
        px = int((state.player_x - state.camera_x) * zoom)
        py = int((state.player_y - state.camera_y) * zoom)
        r = max(5, int(round(state.player_radius * zoom)))
        pygame.draw.circle(self._screen, (20, 18, 28), (px, py), r + 2)
        pygame.draw.circle(self._screen, (82, 206, 114), (px, py), r)
        if state.torch_enabled:
            pygame.draw.circle(self._screen, (255, 232, 132), (px, py), max(2, r // 3))

    def _draw_npc_dot(
        self,
        npc_id: str,
        tile: tuple[int, int],
        activity: str,
        idx: int,
        state: CityViewState,
        zoom: float,
    ) -> None:
        """Desenha ponto colorido de NPC sintetico com etiqueta legivel."""
        sx = int((tile[0] + 0.5) * self._tile_size * zoom - state.camera_x * zoom)
        sy = int((tile[1] + 0.5) * self._tile_size * zoom - state.camera_y * zoom)
        r = max(5, int(round(self._tile_size * 0.28 * zoom)))
        color = NPC_DEMO_COLORS[idx % len(NPC_DEMO_COLORS)]
        pygame.draw.circle(self._screen, (18, 18, 24), (sx, sy), r + 2)
        pygame.draw.circle(self._screen, color, (sx, sy), r)
        tag = f"{npc_id.replace('fixture_', '')}:{activity[:8]}"
        self._screen.blit(self._font_sm.render(tag, True, HUD_TEXT_RGB), (sx - 28, sy + r + 2))

    def _apply_day_night_lighting(self, state: CityViewState, zoom: float) -> None:
        """Aplica luz ambiente por multiplicacao e soma luzes aditivas (sem sombras)."""
        sw, sh = self._screen.get_size()
        lw, lh = max(1, sw // LIGHTMAP_DIVISOR), max(1, sh // LIGHTMAP_DIVISOR)
        lmap = pygame.Surface((lw, lh))
        rgb = tuple(min(255, max(0, int(round(c * 255.0)))) for c in state.ambient.effective_rgb)
        lmap.fill(rgb)
        for lt in state.lights:
            self._stamp_additive_light(lmap, lt, state, zoom)
        scaled = pygame.transform.smoothscale(lmap, (sw, sh))
        self._screen.blit(scaled, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    def _stamp_additive_light(
        self,
        lmap: pygame.Surface,
        lt: LightSource,
        state: CityViewState,
        zoom: float,
    ) -> None:
        """Carimba gradiente radial aditivo de uma fonte ativa no lightmap reduzido."""
        rad = max(4, int(round(lt.radius * zoom / LIGHTMAP_DIVISOR)))
        gain = lt.effective_intensity(state.elapsed_s)
        col = tuple(min(255, max(0, int(round(c * gain * 255.0)))) for c in lt.color)
        disc = self._get_radial_disc(rad, (col[0], col[1], col[2]))
        lx = int(round((lt.x - state.camera_x) * zoom / LIGHTMAP_DIVISOR)) - rad
        ly = int(round((lt.y - state.camera_y) * zoom / LIGHTMAP_DIVISOR)) - rad
        lmap.blit(disc, (lx, ly), special_flags=pygame.BLEND_RGB_ADD)

    def _get_radial_disc(self, radius: int, rgb: tuple[int, int, int]) -> pygame.Surface:
        """Retorna superficie cacheada de gradiente radial suave para luz aditiva 2D."""
        key = (radius, (rgb[0] // 8 * 8, rgb[1] // 8 * 8, rgb[2] // 8 * 8))
        if key not in self._torch_cache:
            self._torch_cache[key] = self._build_radial_disc(radius, rgb)
        return self._torch_cache[key]

    def _build_radial_disc(self, radius: int, rgb: tuple[int, int, int]) -> pygame.Surface:
        """Desenha 12 aneis concentricos de queda suave para composicao aditiva."""
        surf = pygame.Surface((radius * 2, radius * 2))
        for step in range(12, 0, -1):
            frac = step / 12.0
            fall = (1.0 - frac) ** 1.6
            col = (int(rgb[0] * fall), int(rgb[1] * fall), int(rgb[2] * fall))
            pygame.draw.circle(surf, col, (radius, radius), max(1, int(radius * frac)))
        return surf

    def _draw_debug_overlays(self, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Renderiza overlays opcionais F1..F4 e faixa de HUD (F5)."""
        if state.debug.show_grid:
            self._draw_grid_overlay(state, tile_px, zoom)
        if state.debug.show_districts:
            self._draw_districts_overlay(state, tile_px, zoom)
        if state.debug.show_collision:
            self._draw_collision_overlay(state, tile_px, zoom)
        if state.debug.show_pois:
            self._draw_pois_overlay(state, tile_px, zoom)
        if state.debug.show_hud:
            self._draw_hud(state)

    def _draw_grid_overlay(self, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Desenha linhas da grade de tiles na area visivel (F1)."""
        sw, sh = self._screen.get_size()
        ox, oy = -(int(state.camera_x * zoom) % tile_px), -(int(state.camera_y * zoom) % tile_px)
        for x in range(ox, sw, tile_px):
            pygame.draw.line(self._screen, (220, 220, 220), (x, 0), (x, sh), 1)
        for y in range(oy, sh, tile_px):
            pygame.draw.line(self._screen, (220, 220, 220), (0, y), (sw, y), 1)

    def _draw_districts_overlay(self, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Desenha contornos e nomes de cada distrito (F2)."""
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        for d in self._city.districts:
            r = d.bounds
            rect = pygame.Rect(int(r.x * tile_px - cam_sx), int(r.y * tile_px - cam_sy), r.w * tile_px, r.h * tile_px)
            col = DISTRICT_DEBUG_RGB.get(d.district_id, (255, 255, 255))
            pygame.draw.rect(self._screen, col, rect, 2)
            self._screen.blit(self._font.render(f"{d.district_id} ({d.role})", True, col), (rect.x + 6, rect.y + 6))

    def _draw_collision_overlay(self, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Destaca celulas solidas em vermelho e oclusores 3/4 em ciano (F3)."""
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        sw, sh = self._screen.get_size()
        x0, x1 = max(0, int(cam_sx // tile_px)), min(self._city.params.width - 1, int((cam_sx + sw) // tile_px))
        y0, y1 = max(0, int(cam_sy // tile_px)), min(self._city.params.height - 1, int((cam_sy + sh) // tile_px))
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                self._draw_collision_cell(tx, ty, int(tx * tile_px - cam_sx), int(ty * tile_px - cam_sy), tile_px)

    def _draw_collision_cell(self, tx: int, ty: int, sx: int, sy: int, tile_px: int) -> None:
        """Desenha retangulo de colisao (vermelho) ou oclusor (ciano) numa celula."""
        if self._city.occluders[ty][tx]:
            pygame.draw.rect(self._screen, (72, 232, 248), (sx + 1, sy + 1, tile_px - 2, tile_px - 2), 2)
        elif self._city.collision[ty][tx]:
            pygame.draw.rect(self._screen, (238, 76, 76), (sx + 1, sy + 1, tile_px - 2, tile_px - 2), 1)

    def _draw_pois_overlay(self, state: CityViewState, tile_px: int, zoom: float) -> None:
        """Exibe portas (amarelo) e POIs publicos com rotulo (F4)."""
        cam_sx, cam_sy = state.camera_x * zoom, state.camera_y * zoom
        for bp in self._city.poi_catalog.buildings:
            sx, sy = int((bp.door_tile[0] + 0.5) * tile_px - cam_sx), int((bp.door_tile[1] + 0.5) * tile_px - cam_sy)
            pygame.draw.circle(self._screen, (255, 224, 72), (sx, sy), max(3, tile_px // 5))
        for pp in self._city.poi_catalog.public_pois:
            sx, sy = int((pp.tile[0] + 0.5) * tile_px - cam_sx), int((pp.tile[1] + 0.5) * tile_px - cam_sy)
            pygame.draw.circle(self._screen, (242, 108, 226), (sx, sy), max(4, tile_px // 4))
            self._screen.blit(self._font_sm.render(pp.ref_type, True, (255, 190, 248)), (sx + 6, sy - 6))

    def _draw_hud(self, state: CityViewState) -> None:
        """Renderiza faixa HUD superior com relogio, fase, FPS, seed, hash e atalhos."""
        tx, ty = int(state.player_x // self._tile_size), int(state.player_y // self._tile_size)
        dist = self._city.district_at(tx, ty)
        paused_txt = " [PAUSADO]" if state.clock.paused else ""
        l1 = f"{state.clock.format_hhmm()} | {state.clock.phase.value} | Dia {state.clock.day_index} ({state.clock.speed_multiplier:.0f}x){paused_txt} | FPS: {state.fps:.0f} | Distrito: {dist} ({tx},{ty})"
        l2 = f"Seed: {self._city.params.seed} | SHA: {self._city.content_sha256[:12]} | Zoom: {state.debug.zoom:.2f}x | Tocha[L]: {'ON' if state.torch_enabled else 'OFF'} | NPCs: {len(state.npc_states)}"
        l3 = "WASD: andar | P: pausar | [ ]: -/+30m | T: vel. tempo | L: tocha | Z: zoom | F1: grade F2: distritos F3: colisao F4: POIs F5: HUD"
        panel = pygame.Surface((self._screen.get_width(), 64), pygame.SRCALPHA)
        panel.fill(HUD_BG_RGBA)
        self._screen.blit(panel, (0, 0))
        self._blit_hud_lines(l1, l2, l3)

    def _blit_hud_lines(self, l1: str, l2: str, l3: str) -> None:
        """Escreve as tres linhas informativas do HUD no topo da tela."""
        self._screen.blit(self._font.render(l1, True, HUD_ACCENT_RGB), (10, 6))
        self._screen.blit(self._font_sm.render(l2, True, HUD_TEXT_RGB), (10, 26))
        self._screen.blit(self._font_sm.render(l3, True, (176, 188, 206)), (10, 44))
