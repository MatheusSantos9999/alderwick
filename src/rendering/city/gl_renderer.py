"""Renderer OpenGL 3.30 Core da cidade em resolucao logica 960x540, JFA-SDF e viewport."""

from __future__ import annotations

import moderngl
import numpy as np
import pygame

from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.lighting import CITY_MAX_GPU_LIGHTS, FALLOFF_NORM_K
from config.performance import MAX_LIGHTS_HARD_CAP
from config.world import TILE_SIZE
from src.assets.shader_loader import ShaderLoader
from src.domain.world.schema import CityMap
from src.rendering.city.protocol import CityViewState
from src.rendering.city.sdf_baker import QUAD_VERTS, CitySdfBaker
from src.rendering.city.surface_painter import CitySurfacePainter

# Quad com UV invertida em Y para exibir superficies pygame top-down sem flip em CPU
UI_QUAD_VERTS: tuple[float, ...] = (
    -1.0, -1.0, 0.0, 1.0,
    1.0, -1.0, 1.0, 1.0,
    1.0, 1.0, 1.0, 0.0,
    -1.0, -1.0, 0.0, 1.0,
    1.0, 1.0, 1.0, 0.0,
    -1.0, 1.0, 0.0, 0.0,
)


def _surface_swizzle(surf: pygame.Surface, has_alpha: bool) -> str:
    """Deriva swizzle OpenGL (BGRA/BGR1 ou RGBA/RGB1) das mascaras da Surface."""
    rm, gm, bm, _ = surf.get_masks()
    a = "A" if has_alpha else "1"
    if rm == 0x00FF0000 and gm == 0x0000FF00 and bm == 0x000000FF:
        return f"BGR{a}"
    return f"RGB{a}"


class ModernGLCityRenderer:
    """Renderiza cidade em 960x540 (JFA SDF + Sol/Lua) e escala pixel-perfect no viewport."""

    def __init__(
        self,
        ctx: moderngl.Context,
        city: CityMap,
        win_size: tuple[int, int],
        tile_size: int = TILE_SIZE,
        shader_loader: ShaderLoader | None = None,
        logical_size: tuple[int, int] = (LOGICAL_WIDTH, LOGICAL_HEIGHT),
    ) -> None:
        """Compila shaders, executa JFA 2D SDF uma vez e aloca buffers logicos e de janela."""
        self._ctx, self._city, self._tile_size = ctx, city, float(tile_size)
        self._logical_size = (max(64, logical_size[0]), max(64, logical_size[1]))
        self._world_size = (float(city.params.width * tile_size), float(city.params.height * tile_size))
        self._loader = shader_loader or ShaderLoader()
        self._baker = CitySdfBaker(ctx, city, self._world_size, self._loader)
        self._painter = CitySurfacePainter(city, self._tile_size, "GPU: JFA-SDF + Sol/Lua")
        self._init_gpu_objects(win_size)

    @property
    def baker(self) -> CitySdfBaker:
        """Expoe o CitySdfBaker (texturas SDF e heightmap) para testes e diagnostico."""
        return self._baker

    @property
    def logical_size(self) -> tuple[int, int]:
        """Retorna resolucao logica (padrao 960x540) usada nos passes de mundo e luz."""
        return self._logical_size

    def resize(self, width: int, height: int) -> None:
        """Recria apenas a camada nativa de HUD quando a janela muda de tamanho."""
        size = (max(64, width), max(64, height))
        if size == self._size:
            return
        self._hud_tex.release()
        self._allocate_hud_buffer(size)

    def render(self, state: CityViewState) -> None:
        """Executa passe 960x540 de luz/sombras, apresenta no viewport com barras e desenha HUD."""
        self._upload_world_surfaces(state)
        self._maybe_upload_world_overlays(state)
        self._maybe_upload_hud(state)
        self._render_lit_to_composite(state)
        self._present_to_screen(state)

    def render_overlay_texture(self, texture: moderngl.Texture) -> None:
        """Compoe textura RGBA padrao OpenGL (ex.: menu ESC) em resolucao nativa da janela."""
        self._ctx.screen.use()
        self._ctx.viewport = (0, 0, self._size[0], self._size[1])
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        texture.use(location=0)
        self._vao_overlay.render(moderngl.TRIANGLES)
        self._ctx.disable(moderngl.BLEND)

    def release(self) -> None:
        """Libera shaders, VAOs, VBOs, FBO logico, texturas e o baker JFA."""
        self._release_buffers()
        self._baker.release()
        for obj in (self._vao_lit, self._vao_ui, self._vao_overlay, self._vbo, self._vbo_ui, self._prog_lit, self._prog_ui):
            obj.release()

    def _init_gpu_objects(self, win_size: tuple[int, int]) -> None:
        """Compila shaders city_lit e upscale, cria VAOs e buffers logicos/nativos."""
        self._vbo = self._ctx.buffer(np.array(QUAD_VERTS, dtype="f4").tobytes())
        self._vbo_ui = self._ctx.buffer(np.array(UI_QUAD_VERTS, dtype="f4").tobytes())
        self._prog_lit = self._loader.compile_program(self._ctx, "quad.vert.glsl", "city_lit.frag.glsl")
        self._prog_ui = self._loader.compile_program(self._ctx, "quad.vert.glsl", "upscale.frag.glsl")
        self._vao_lit = self._ctx.simple_vertex_array(self._prog_lit, self._vbo, "in_pos", "in_uv")
        self._vao_ui = self._ctx.simple_vertex_array(self._prog_ui, self._vbo_ui, "in_pos", "in_uv")
        self._vao_overlay = self._ctx.simple_vertex_array(self._prog_ui, self._vbo, "in_pos", "in_uv")
        self._bind_static_uniforms()
        self._allocate_logical_buffers()
        self._allocate_hud_buffer((max(64, win_size[0]), max(64, win_size[1])))

    def _bind_static_uniforms(self) -> None:
        """Vincula samplers, u_tile_size dinamico e constantes fixas dos shaders."""
        self._prog_lit["u_albedo_tex"].value = 0
        self._prog_lit["u_emissive_tex"].value = 1
        self._prog_lit["u_sdf_tex"].value = 2
        self._prog_lit["u_height_tex"].value = 3
        self._prog_lit["u_world_size"].value = self._world_size
        self._prog_lit["u_tile_size"].value = self._tile_size
        self._prog_lit["u_falloff_k"].value = FALLOFF_NORM_K
        self._prog_ui["u_tex"].value = 0

    def _allocate_logical_buffers(self) -> None:
        """Aloca albedo, emissivo 1/2, overlays F1-F4 e FBO composto em self._logical_size."""
        lw, lh = self._logical_size
        em_size = (max(32, lw // 2), max(32, lh // 2))
        self._em_scale = em_size[0] / float(lw)
        self._albedo_surf = pygame.Surface((lw, lh), 0, 32)
        self._emissive_surf = pygame.Surface(em_size, 0, 32)
        self._world_ui_surf = pygame.Surface((lw, lh), pygame.SRCALPHA)
        self._albedo_tex = self._make_bgra_tex((lw, lh), self._albedo_surf, False, moderngl.NEAREST)
        self._emissive_tex = self._make_bgra_tex(em_size, self._emissive_surf, False, moderngl.LINEAR)
        self._world_ui_tex = self._make_bgra_tex((lw, lh), self._world_ui_surf, True, moderngl.NEAREST)
        self._init_composite_fbo(lw, lh)

    def _init_composite_fbo(self, lw: int, lh: int) -> None:
        """Aloca textura e FBO de composicao pixel-perfect na resolucao logica."""
        self._composite_tex = self._ctx.texture((lw, lh), 4)
        self._composite_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self._composite_tex.repeat_x, self._composite_tex.repeat_y = False, False
        self._composite_fbo = self._ctx.framebuffer(color_attachments=[self._composite_tex])
        self._emissive_dirty, self._world_ui_sig, self._world_ui_active = True, (), False

    def _allocate_hud_buffer(self, size: tuple[int, int]) -> None:
        """Aloca superficie e textura do HUD (F5) na resolucao nativa da janela."""
        self._size = size
        self._hud_surf = pygame.Surface(size, pygame.SRCALPHA)
        self._hud_tex = self._make_bgra_tex(size, self._hud_surf, True, moderngl.NEAREST)
        self._hud_sig: tuple[object, ...] = ()

    def _make_bgra_tex(
        self,
        size: tuple[int, int],
        surf: pygame.Surface,
        has_alpha: bool,
        filt: int,
    ) -> moderngl.Texture:
        """Cria textura RGBA 4-canais com swizzle de hardware para Surface 32-bit."""
        tex = self._ctx.texture(size, 4)
        tex.swizzle = _surface_swizzle(surf, has_alpha)
        tex.filter = (filt, filt)
        tex.repeat_x, tex.repeat_y = False, False
        return tex

    def _upload_world_surfaces(self, state: CityViewState) -> None:
        """Pinta e envia albedo (zero-copy) e emissivo 1/2 apenas quando ativo."""
        self._painter.paint_albedo(self._albedo_surf, state)
        self._albedo_tex.write(self._albedo_surf.get_view("0"))
        if state.ambient.emissive_gain > 0.01 or state.torch_enabled:
            self._painter.paint_emissive(self._emissive_surf, state, self._em_scale)
            self._emissive_tex.write(self._emissive_surf.get_view("0"))
            self._emissive_dirty = True
        elif self._emissive_dirty:
            self._emissive_surf.fill((0, 0, 0))
            self._emissive_tex.write(self._emissive_surf.get_view("0"))
            self._emissive_dirty = False

    def _maybe_upload_world_overlays(self, state: CityViewState) -> None:
        """Atualiza overlays F1..F4 e etiquetas de NPCs no espaco logico quando mudam."""
        d = state.debug
        self._world_ui_active = bool(d.show_grid or d.show_districts or d.show_collision or d.show_pois or state.npc_states)
        if not self._world_ui_active:
            return
        sig = (int(state.camera_x), int(state.camera_y), d.zoom_index, d.show_grid, d.show_districts, d.show_collision, d.show_pois, len(state.npc_states), len(state.social_events))
        if sig != self._world_ui_sig:
            self._world_ui_sig = sig
            self._world_ui_surf.fill((0, 0, 0, 0))
            self._painter.paint_world_overlays(self._world_ui_surf, state)
            self._world_ui_tex.write(self._world_ui_surf.get_view("0"))

    def _maybe_upload_hud(self, state: CityViewState) -> None:
        """Atualiza faixa superior do HUD (F5) a 4 Hz ou em mudancas discretas."""
        if not state.debug.show_hud:
            return
        ptx, pty = int(state.player_x // self._tile_size), int(state.player_y // self._tile_size)
        sig = (state.clock.format_hhmm(), state.clock.paused, state.clock.speed_multiplier, state.debug.zoom_index, state.torch_enabled, state.celestial.body, ptx, pty, int(state.elapsed_s * 4.0))
        if sig != self._hud_sig:
            self._hud_sig = sig
            self._hud_surf.fill((0, 0, 0, 0))
            self._painter.paint_hud(self._hud_surf, state)
            self._hud_tex.write(self._hud_surf.get_view("0"))

    def _render_lit_to_composite(self, state: CityViewState) -> None:
        """Executa city_lit.frag (JFA SDF + Sol/Lua + Skew) no FBO logico 960x540."""
        self._upload_lighting_uniforms(state)
        self._composite_fbo.use()
        self._ctx.viewport = (0, 0, self._logical_size[0], self._logical_size[1])
        self._ctx.disable(moderngl.BLEND)
        self._albedo_tex.use(location=0)
        self._emissive_tex.use(location=1)
        self._baker.sdf_texture.use(location=2)
        self._baker.height_texture.use(location=3)
        self._vao_lit.render(moderngl.TRIANGLES)

    def _present_to_screen(self, state: CityViewState) -> None:
        """Limpa barras pretas, escala composite_tex no viewport e compoe overlays e HUD."""
        self._ctx.screen.use()
        self._ctx.viewport = (0, 0, self._size[0], self._size[1])
        self._ctx.clear(0.0, 0.0, 0.0, 1.0)
        vp = state.viewport.as_gl_tuple() if state.viewport is not None else (0, 0, self._size[0], self._size[1])
        self._ctx.viewport = vp
        self._composite_tex.use(location=0)
        self._vao_overlay.render(moderngl.TRIANGLES)
        self._blit_ui_layers(state, vp)

    def _blit_ui_layers(self, state: CityViewState, vp: tuple[int, int, int, int]) -> None:
        """Desenha overlays logicos (F1-F4) no viewport e HUD (F5) na janela nativa."""
        if not self._world_ui_active and not state.debug.show_hud:
            return
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        if self._world_ui_active:
            self._ctx.viewport = vp
            self._world_ui_tex.use(location=0)
            self._vao_ui.render(moderngl.TRIANGLES)
        self._blit_native_hud(state)
        self._ctx.disable(moderngl.BLEND)

    def _blit_native_hud(self, state: CityViewState) -> None:
        """Compoe o HUD F5 em resolucao nativa da janela sobre o topo da tela."""
        if state.debug.show_hud:
            self._ctx.viewport = (0, 0, self._size[0], self._size[1])
            self._hud_tex.use(location=0)
            self._vao_ui.render(moderngl.TRIANGLES)

    def _upload_lighting_uniforms(self, state: CityViewState) -> None:
        """Envia camera, ambiente, Sol/Lua, entidades e luzes para city_lit.frag."""
        z = state.debug.zoom
        self._prog_lit["u_camera_origin"].value = (state.camera_x, state.camera_y)
        self._prog_lit["u_view_world_size"].value = (self._logical_size[0] / z, self._logical_size[1] / z)
        self._prog_lit["u_ambient_rgb"].value = state.ambient.effective_rgb
        self._prog_lit["u_emissive_gain"].value = state.ambient.emissive_gain
        self._upload_celestial_and_entities(state)
        self._upload_light_arrays(state)

    def _upload_celestial_and_entities(self, state: CityViewState) -> None:
        """Envia vetor solar/lunar e posicoes do jogador + NPCs para sombra direcional."""
        cel = state.celestial
        self._prog_lit["u_shadow_dir_2d"].value = cel.shadow_dir_2d
        self._prog_lit["u_shadow_length_scale"].value = cel.shadow_length_scale
        self._prog_lit["u_shadow_strength"].value = cel.shadow_strength
        self._prog_lit["u_shadow_tint"].value = cel.shadow_tint
        pos, rads = self._collect_shadow_entities(state)
        pad = MAX_LIGHTS_HARD_CAP - len(pos)
        self._prog_lit["u_entity_count"].value = len(pos)
        self._prog_lit["u_entity_pos"].value = pos + [(0.0, 0.0)] * pad
        self._prog_lit["u_entity_radius"].value = rads + [1.0] * pad

    def _collect_shadow_entities(self, state: CityViewState) -> tuple[list[tuple[float, float]], list[float]]:
        """Coleta jogador (slot 0) e ate 7 NPCs para projecao de sombra cisalhada."""
        pos: list[tuple[float, float]] = [(state.player_x, state.player_y)]
        rads: list[float] = [state.player_radius]
        npc_r = self._tile_size * 0.28
        for _, st in sorted(state.npc_states.items())[: MAX_LIGHTS_HARD_CAP - 1]:
            pos.append(((st.tile[0] + 0.5) * self._tile_size, (st.tile[1] + 0.5) * self._tile_size))
            rads.append(npc_r)
        return (pos, rads)

    def _upload_light_arrays(self, state: CityViewState) -> None:
        """Preenche arrays de ate 16 luzes locais (tocha + janelas/emissivos culled)."""
        lights = state.lights[:CITY_MAX_GPU_LIGHTS]
        pad = CITY_MAX_GPU_LIGHTS - len(lights)
        gain = state.ambient.emissive_gain
        self._prog_lit["u_light_count"].value = len(lights)
        self._prog_lit["u_light_pos"].value = [(lt.x, lt.y) for lt in lights] + [(0.0, 0.0)] * pad
        self._prog_lit["u_light_radius"].value = [lt.radius for lt in lights] + [1.0] * pad
        self._prog_lit["u_light_color"].value = [lt.color for lt in lights] + [(0.0, 0.0, 0.0)] * pad
        self._prog_lit["u_light_intensity"].value = [lt.effective_intensity(state.elapsed_s) * (gain if lt.active_phases else 1.0) for lt in lights] + [0.0] * pad
        self._prog_lit["u_light_casts_shadow"].value = [1 if lt.casts_shadow else 0 for lt in lights] + [0] * pad

    def _release_buffers(self) -> None:
        """Libera FBO composto e todas as texturas de mundo e HUD."""
        for obj in (self._composite_fbo, self._composite_tex, self._albedo_tex, self._emissive_tex, self._world_ui_tex, self._hud_tex):
            obj.release()
