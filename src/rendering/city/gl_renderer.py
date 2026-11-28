"""Renderer OpenGL 3.30 Core da cidade com JFA 2D SDF, sombras Sol/Lua e upload zero-copy."""

from __future__ import annotations

import moderngl
import numpy as np
import pygame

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
    """Implementa CityRenderer em GPU com JFA SDF, sombras Sol/Lua e upload zero-copy BGRA."""

    def __init__(
        self,
        ctx: moderngl.Context,
        city: CityMap,
        win_size: tuple[int, int],
        tile_size: int = TILE_SIZE,
        shader_loader: ShaderLoader | None = None,
    ) -> None:
        """Compila shaders, executa JFA 2D SDF uma unica vez e aloca texturas de cena."""
        self._ctx = ctx
        self._city = city
        self._tile_size = float(tile_size)
        self._world_size = (float(city.params.width * tile_size), float(city.params.height * tile_size))
        self._loader = shader_loader or ShaderLoader()
        self._baker = CitySdfBaker(ctx, city, self._world_size, self._loader)
        self._painter = CitySurfacePainter(city, self._tile_size, "GPU: JFA-SDF + Sol/Lua")
        self._init_gpu_objects(win_size)

    @property
    def baker(self) -> CitySdfBaker:
        """Expoe o CitySdfBaker (texturas SDF e heightmap) para testes e diagnostico."""
        return self._baker

    def resize(self, width: int, height: int) -> None:
        """Recria superficies e texturas de upload quando a janela muda de tamanho."""
        size = (max(64, width), max(64, height))
        if size == self._size:
            return
        self._release_screen_textures()
        self._allocate_screen_buffers(size)

    def render(self, state: CityViewState) -> None:
        """Pinta albedo/emissivo zero-copy, executa city_lit.frag e compoe UI sob demanda."""
        self._upload_world_surfaces(state)
        self._maybe_upload_ui(state)
        self._render_lit_pass(state)
        if self._ui_has_content:
            self._render_ui_pass()

    def release(self) -> None:
        """Libera shaders, VAOs, VBOs, texturas e o baker JFA."""
        self._release_screen_textures()
        self._baker.release()
        for obj in (self._vao_lit, self._vao_ui, self._vao_overlay, self._vbo, self._vbo_ui, self._prog_lit, self._prog_ui):
            obj.release()

    def render_overlay_texture(self, texture: moderngl.Texture) -> None:
        """Compoe textura RGBA padrao OpenGL (ex.: menu de opcoes) sobre a janela."""
        self._ctx.screen.use()
        self._ctx.viewport = (0, 0, self._size[0], self._size[1])
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        texture.use(location=0)
        self._vao_overlay.render(moderngl.TRIANGLES)
        self._ctx.disable(moderngl.BLEND)

    def _init_gpu_objects(self, win_size: tuple[int, int]) -> None:
        """Compila shaders city_lit e upscale, cria VAOs e buffers iniciais."""
        self._vbo = self._ctx.buffer(np.array(QUAD_VERTS, dtype="f4").tobytes())
        self._vbo_ui = self._ctx.buffer(np.array(UI_QUAD_VERTS, dtype="f4").tobytes())
        self._prog_lit = self._loader.compile_program(self._ctx, "quad.vert.glsl", "city_lit.frag.glsl")
        self._prog_ui = self._loader.compile_program(self._ctx, "quad.vert.glsl", "upscale.frag.glsl")
        self._vao_lit = self._ctx.simple_vertex_array(self._prog_lit, self._vbo, "in_pos", "in_uv")
        self._vao_ui = self._ctx.simple_vertex_array(self._prog_ui, self._vbo_ui, "in_pos", "in_uv")
        self._vao_overlay = self._ctx.simple_vertex_array(self._prog_ui, self._vbo, "in_pos", "in_uv")
        self._bind_static_uniforms()
        self._allocate_screen_buffers((max(64, win_size[0]), max(64, win_size[1])))

    def _bind_static_uniforms(self) -> None:
        """Vincula samplers e constantes fixas dos shaders da cidade."""
        self._prog_lit["u_albedo_tex"].value = 0
        self._prog_lit["u_emissive_tex"].value = 1
        self._prog_lit["u_sdf_tex"].value = 2
        self._prog_lit["u_height_tex"].value = 3
        self._prog_lit["u_world_size"].value = self._world_size
        self._prog_lit["u_falloff_k"].value = FALLOFF_NORM_K
        self._prog_ui["u_tex"].value = 0

    def _allocate_screen_buffers(self, size: tuple[int, int]) -> None:
        """Aloca superficies 32-bit zero-copy, emissivo em meia resolucao e cache de UI."""
        self._size = size
        em_size = (max(32, size[0] // 2), max(32, size[1] // 2))
        self._em_scale = em_size[0] / float(size[0])
        self._albedo_surf = pygame.Surface(size, 0, 32)
        self._emissive_surf = pygame.Surface(em_size, 0, 32)
        self._ui_surf = pygame.Surface(size, pygame.SRCALPHA)
        self._albedo_tex = self._make_bgra_tex(size, self._albedo_surf, False, moderngl.NEAREST)
        self._emissive_tex = self._make_bgra_tex(em_size, self._emissive_surf, False, moderngl.LINEAR)
        self._ui_tex = self._make_bgra_tex(size, self._ui_surf, True, moderngl.NEAREST)
        self._emissive_dirty, self._ui_sig, self._ui_has_content = True, (), False

    def _make_bgra_tex(
        self,
        size: tuple[int, int],
        surf: pygame.Surface,
        has_alpha: bool,
        filt: int,
    ) -> moderngl.Texture:
        """Cria textura RGBA 4-canais com swizzle de hardware compatibilizado com Surface 32-bit."""
        tex = self._ctx.texture(size, 4)
        tex.swizzle = _surface_swizzle(surf, has_alpha)
        tex.filter = (filt, filt)
        tex.repeat_x, tex.repeat_y = False, False
        return tex

    def _upload_world_surfaces(self, state: CityViewState) -> None:
        """Pinta e envia albedo (zero-copy) e emissivo em meia resolucao apenas quando ativo."""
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

    def _maybe_upload_ui(self, state: CityViewState) -> None:
        """Atualiza camada de UI/HUD apenas quando estado muda ou no ritmo de 4 Hz."""
        d = state.debug
        self._ui_has_content = bool(d.show_hud or d.show_grid or d.show_districts or d.show_collision or d.show_pois or state.npc_states)
        if not self._ui_has_content:
            return
        sig = self._ui_signature(state)
        if sig != self._ui_sig:
            self._ui_sig = sig
            self._ui_surf.fill((0, 0, 0, 0))
            self._painter.paint_ui_and_overlays(self._ui_surf, state)
            self._ui_tex.write(self._ui_surf.get_view("0"))

    def _ui_signature(self, state: CityViewState) -> tuple[object, ...]:
        """Monta assinatura discreta de UI para evitar repintar texto do HUD 60x por segundo."""
        d = state.debug
        has_world_ui = bool(d.show_grid or d.show_districts or d.show_collision or d.show_pois or state.npc_states)
        cam_key = (int(state.camera_x), int(state.camera_y), len(state.social_events)) if has_world_ui else ()
        ptx, pty = int(state.player_x // self._tile_size), int(state.player_y // self._tile_size)
        return (
            state.clock.format_hhmm(), state.clock.paused, state.clock.speed_multiplier, d.zoom_index,
            state.torch_enabled, state.celestial.body, ptx, pty, d.show_grid, d.show_districts,
            d.show_collision, d.show_pois, d.show_hud, int(state.elapsed_s * 4.0), cam_key,
        )

    def _render_lit_pass(self, state: CityViewState) -> None:
        """Executa city_lit.frag com JFA SDF e heightfield Sol/Lua sobre a janela."""
        self._upload_lighting_uniforms(state)
        self._ctx.screen.use()
        self._ctx.viewport = (0, 0, self._size[0], self._size[1])
        self._ctx.disable(moderngl.BLEND)
        self._albedo_tex.use(location=0)
        self._emissive_tex.use(location=1)
        self._baker.sdf_texture.use(location=2)
        self._baker.height_texture.use(location=3)
        self._vao_lit.render(moderngl.TRIANGLES)

    def _upload_lighting_uniforms(self, state: CityViewState) -> None:
        """Envia camera, ambiente, Sol/Lua, entidades e luzes para city_lit.frag."""
        z = state.debug.zoom
        self._prog_lit["u_camera_origin"].value = (state.camera_x, state.camera_y)
        self._prog_lit["u_view_world_size"].value = (self._size[0] / z, self._size[1] / z)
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

    def _render_ui_pass(self) -> None:
        """Compoe HUD e overlays F1..F5 com alpha blending preservando nitidez total."""
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        self._ui_tex.use(location=0)
        self._vao_ui.render(moderngl.TRIANGLES)
        self._ctx.disable(moderngl.BLEND)

    def _release_screen_textures(self) -> None:
        """Libera texturas dependentes do tamanho da janela antes de recriar."""
        for tex in (self._albedo_tex, self._emissive_tex, self._ui_tex):
            tex.release()
