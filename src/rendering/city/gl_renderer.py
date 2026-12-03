"""Renderer OpenGL 3.30 Core da cidade em 960x540, light_scale_pct, JFA-SDF e viewport."""

from __future__ import annotations

import moderngl
import pygame

from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.lighting import CITY_MAX_GPU_LIGHTS, FALLOFF_NORM_K
from config.performance import MAX_LIGHTS_HARD_CAP
from config.world import TILE_SIZE
from src.assets.shader_loader import ShaderLoader
from src.core.byte_grid import float32_bytes
from src.domain.world.interior_gen import build_interior_heightmap, build_interior_occluder_grid
from src.domain.world.interior_schema import InteriorMap
from src.domain.world.schema import CityMap
from src.rendering.city.protocol import CityViewState, snap_camera_px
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
    """Renderiza cidade em 960x540 com lightmap/emissivo escalaveis e viewport pixel-perfect."""

    def __init__(
        self,
        ctx: moderngl.Context,
        city: CityMap,
        win_size: tuple[int, int],
        tile_size: int = TILE_SIZE,
        shader_loader: ShaderLoader | None = None,
        logical_size: tuple[int, int] = (LOGICAL_WIDTH, LOGICAL_HEIGHT),
        light_scale_pct: int = 100,
    ) -> None:
        """Compila shaders, executa JFA 2D SDF uma vez e aloca buffers logicos e de janela."""
        self._ctx, self._city, self._tile_size = ctx, city, float(tile_size)
        self._logical_size = (max(64, logical_size[0]), max(64, logical_size[1]))
        self._light_scale_pct = max(25, min(100, int(light_scale_pct)))
        self._world_size = (float(city.params.width * tile_size), float(city.params.height * tile_size))
        self._loader = shader_loader or ShaderLoader()
        self._baker = CitySdfBaker(ctx, city, self._world_size, self._loader)
        self._interior_baker_id: str | None = None
        self._interior_baker: CitySdfBaker | None = None
        self._painter = CitySurfacePainter(city, self._tile_size, "GPU: JFA-SDF + Sol/Lua")
        self._init_gpu_objects(win_size)

    @property
    def baker(self) -> CitySdfBaker:
        """Expoe o CitySdfBaker (texturas SDF e heightmap) para testes e diagnostico."""
        return self._baker

    @property
    def logical_size(self) -> tuple[int, int]:
        """Retorna resolucao logica (padrao 960x540) usada nos passes de mundo e composicao."""
        return self._logical_size

    @property
    def light_scale_pct(self) -> int:
        """Retorna escala percentual atual da textura de luz e emissivo (100/75/50%)."""
        return self._light_scale_pct

    @property
    def light_tex_size(self) -> tuple[int, int]:
        """Retorna dimensoes (largura, altura) da textura de iluminacao escalada."""
        return self._light_tex.size

    @property
    def emissive_tex_size(self) -> tuple[int, int]:
        """Retorna dimensoes (largura, altura) da textura emissiva escalada."""
        return self._emissive_tex.size

    def set_light_scale_pct(self, pct: int) -> None:
        """Recria FBO de luz e buffer emissivo quando a Escala da luz muda (100/75/50%)."""
        clamped = max(25, min(100, int(pct)))
        if clamped == self._light_scale_pct:
            return
        self._light_scale_pct = clamped
        self._release_light_buffers()
        self._allocate_light_buffers()

    def resize(self, width: int, height: int) -> None:
        """Recria apenas a camada nativa de HUD quando a janela muda de tamanho."""
        size = (max(64, width), max(64, height))
        if size == self._size:
            return
        self._hud_tex.release()
        self._allocate_hud_buffer(size)

    def render(self, state: CityViewState) -> None:
        """Executa passe de luz escalado, compoe em 960x540, apresenta no viewport e desenha HUD."""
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
        """Libera shaders, VAOs, VBOs, FBOs, texturas e bakers JFA (cidade e interior)."""
        self._release_buffers()
        self._release_interior_baker()
        self._baker.release()
        objs = (self._vao_lit, self._vao_comp, self._vao_ui, self._vao_overlay, self._vbo, self._vbo_ui, self._prog_lit, self._prog_comp, self._prog_ui)
        for obj in objs:
            obj.release()

    def _release_interior_baker(self) -> None:
        """Libera o baker JFA-SDF do interior ativo, se existir."""
        if self._interior_baker is not None:
            self._interior_baker.release()
            self._interior_baker = None
            self._interior_baker_id = None

    def _active_sdf_context(self, room: InteriorMap | None) -> tuple[CitySdfBaker, tuple[float, float]]:
        """Retorna baker JFA-SDF e dimensao do mundo para o exterior ou interior ativo."""
        if room is None:
            return (self._baker, self._world_size)
        room_size = (float(room.width) * self._tile_size, float(room.height) * self._tile_size)
        if self._interior_baker is None or self._interior_baker_id != room.interior_id:
            self._release_interior_baker()
            self._interior_baker = CitySdfBaker.from_grids(
                self._ctx, build_interior_occluder_grid(room), build_interior_heightmap(room), room_size, self._loader
            )
            self._interior_baker_id = room.interior_id
        return (self._interior_baker, room_size)

    def _init_gpu_objects(self, win_size: tuple[int, int]) -> None:
        """Compila shaders city_lit, city_composite e upscale e aloca VAOs/buffers."""
        self._vbo = self._ctx.buffer(float32_bytes(QUAD_VERTS))
        self._vbo_ui = self._ctx.buffer(float32_bytes(UI_QUAD_VERTS))
        self._prog_lit = self._loader.compile_program(self._ctx, "quad.vert.glsl", "city_lit.frag.glsl")
        self._prog_comp = self._loader.compile_program(self._ctx, "quad.vert.glsl", "city_composite.frag.glsl")
        self._prog_ui = self._loader.compile_program(self._ctx, "quad.vert.glsl", "upscale.frag.glsl")
        self._create_vaos()
        self._bind_static_uniforms()
        self._allocate_logical_buffers()
        self._allocate_hud_buffer((max(64, win_size[0]), max(64, win_size[1])))

    def _create_vaos(self) -> None:
        """Cria VAOs de iluminacao, composicao, overlays top-down e overlay padrao OpenGL."""
        self._vao_lit = self._ctx.simple_vertex_array(self._prog_lit, self._vbo, "in_pos", "in_uv")
        self._vao_comp = self._ctx.simple_vertex_array(self._prog_comp, self._vbo, "in_pos", "in_uv")
        self._vao_ui = self._ctx.simple_vertex_array(self._prog_ui, self._vbo_ui, "in_pos", "in_uv")
        self._vao_overlay = self._ctx.simple_vertex_array(self._prog_ui, self._vbo, "in_pos", "in_uv")

    def _bind_static_uniforms(self) -> None:
        """Vincula samplers, u_tile_size dinamico e constantes fixas dos shaders."""
        self._prog_lit["u_albedo_tex"].value = 0
        self._prog_lit["u_emissive_tex"].value = 1
        self._prog_lit["u_sdf_tex"].value = 2
        self._prog_lit["u_height_tex"].value = 3
        self._prog_lit["u_world_size"].value = self._world_size
        self._prog_lit["u_tile_size"].value = self._tile_size
        self._prog_lit["u_falloff_k"].value = FALLOFF_NORM_K
        self._prog_lit["u_light_only"].value = 0
        self._bind_composite_uniforms()

    def _bind_composite_uniforms(self) -> None:
        """Vincula samplers e fade inicial dos shaders de composicao e apresentacao."""
        self._prog_comp["u_albedo_tex"].value = 0
        self._prog_comp["u_light_tex"].value = 1
        self._prog_comp["u_emissive_tex"].value = 2
        self._prog_comp["u_fade_alpha"].value = 0.0
        self._prog_ui["u_tex"].value = 0

    def _allocate_logical_buffers(self) -> None:
        """Aloca albedo, overlays F1-F4, FBO composto em 960x540 e buffers escalados de luz."""
        lw, lh = self._logical_size
        self._albedo_surf, self._world_ui_surf = pygame.Surface((lw, lh), 0, 32), pygame.Surface((lw, lh), pygame.SRCALPHA)
        self._albedo_tex = self._make_bgra_tex((lw, lh), self._albedo_surf, False, moderngl.NEAREST)
        self._world_ui_tex = self._make_bgra_tex((lw, lh), self._world_ui_surf, True, moderngl.NEAREST)
        self._composite_tex = self._ctx.texture((lw, lh), 4)
        self._composite_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self._composite_tex.repeat_x, self._composite_tex.repeat_y = False, False
        self._composite_fbo = self._ctx.framebuffer(color_attachments=[self._composite_tex])
        self._world_ui_sig, self._world_ui_active = (), False
        self._allocate_light_buffers()

    def _allocate_light_buffers(self) -> None:
        """Aloca light_fbo e buffer emissivo proporcionais a self._light_scale_pct."""
        lw, lh = self._logical_size
        sz = (max(32, (lw * self._light_scale_pct) // 100), max(32, (lh * self._light_scale_pct) // 100))
        self._em_scale = sz[0] / float(lw)
        self._emissive_surf = pygame.Surface(sz, 0, 32)
        self._emissive_tex = self._make_bgra_tex(sz, self._emissive_surf, False, moderngl.LINEAR)
        self._light_tex = self._ctx.texture(sz, 4, dtype="f2")
        self._light_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._light_tex.repeat_x, self._light_tex.repeat_y = False, False
        self._light_fbo = self._ctx.framebuffer(color_attachments=[self._light_tex])
        self._emissive_dirty = True

    def _release_light_buffers(self) -> None:
        """Libera FBO de luz e textura emissiva antes de recriar em nova escala."""
        for obj in (self._light_fbo, self._light_tex, self._emissive_tex):
            obj.release()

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
        """Pinta e envia albedo (zero-copy) e emissivo escalado apenas quando ativo."""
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
        """Atualiza overlays F1..F4 e etiquetas de cidadaos no espaco logico quando mudam."""
        d = state.debug
        self._world_ui_active = bool(state.visible_citizens) or (state.interior is None and bool(d.show_grid or d.show_districts or d.show_collision or d.show_pois or state.npc_states))
        if not self._world_ui_active:
            return
        sig = self._world_ui_signature(state)
        if sig != self._world_ui_sig:
            self._world_ui_sig = sig
            self._world_ui_surf.fill((0, 0, 0, 0))
            self._painter.paint_world_overlays(self._world_ui_surf, state)
            self._world_ui_tex.write(self._world_ui_surf.get_view("0"))

    def _world_ui_signature(self, state: CityViewState) -> tuple[object, ...]:
        """Monta assinatura leve para reenviar etiquetas/overlays quando atores se movem."""
        d = state.debug
        room_id = state.interior.interior_id if state.interior is not None else ""
        cits = tuple((c.npc_id, int(round(c.world_tile_x * 16)), int(round(c.world_tile_y * 16)), c.is_sleeping) for c in state.visible_citizens)
        return (int(state.camera_x), int(state.camera_y), d.zoom_index, d.show_grid, d.show_districts, d.show_collision, d.show_pois, room_id, cits, len(state.npc_states))

    def _maybe_upload_hud(self, state: CityViewState) -> None:
        """Atualiza faixa superior do HUD (F5), prompt, dialogo ou painel de trocas."""
        if not state.debug.show_hud and not state.interaction_prompt and state.dialogue is None and state.trade is None:
            return
        sig = self._hud_signature(state)
        if sig != self._hud_sig:
            self._hud_sig = sig
            self._hud_surf.fill((0, 0, 0, 0))
            self._painter.paint_hud(self._hud_surf, state)
            self._hud_tex.write(self._hud_surf.get_view("0"))

    def _hud_signature(self, state: CityViewState) -> tuple[object, ...]:
        """Monta assinatura discreta do HUD, prompt, dialogo e estado de trocas."""
        ptx, pty = int(state.player_x // self._tile_size), int(state.player_y // self._tile_size)
        room_id = state.interior.interior_id if state.interior is not None else ""
        dlg_sig = (state.dialogue.npc_id, state.dialogue.page_index) if state.dialogue is not None else None
        tr_sig = (state.trade.merchant_id, state.trade.mode, state.trade.selected_index, state.trade.player_gold, state.trade.status_message, len(state.trade.rows)) if state.trade is not None else None
        return (
            state.clock.format_hhmm(), state.clock.paused, state.clock.speed_multiplier, state.debug.zoom_index,
            state.debug.show_hud, state.torch_enabled, state.celestial.body, ptx, pty, room_id, state.player_gold,
            state.interaction_prompt, dlg_sig, tr_sig, len(state.visible_citizens), int(state.elapsed_s * 4.0),
        )

    def _render_lit_to_composite(self, state: CityViewState) -> None:
        """Calcula lightmap na Escala da luz e compoe albedo, emissivo e fade em 960x540."""
        self._render_lightmap_pass(state)
        self._composite_fbo.use()
        self._ctx.viewport = (0, 0, self._logical_size[0], self._logical_size[1])
        em_gain = max(state.ambient.emissive_gain, 0.72) if (state.torch_enabled and state.interior is None) else state.ambient.emissive_gain
        self._prog_comp["u_emissive_gain"].value = em_gain
        self._prog_comp["u_fade_alpha"].value = float(state.fade_alpha)
        self._albedo_tex.use(location=0)
        self._light_tex.use(location=1)
        self._emissive_tex.use(location=2)
        self._vao_comp.render(moderngl.TRIANGLES)

    def _render_lightmap_pass(self, state: CityViewState) -> None:
        """Executa city_lit.frag em modo lightmap-only usando SDF exterior ou do interior."""
        baker, world_size = self._active_sdf_context(state.interior)
        self._prog_lit["u_world_size"].value, self._prog_lit["u_light_only"].value = world_size, 1
        self._upload_lighting_uniforms(state)
        self._light_fbo.use()
        self._ctx.viewport = (0, 0, self._light_tex.width, self._light_tex.height)
        self._ctx.disable(moderngl.BLEND)
        self._bind_lit_textures(baker)
        self._vao_lit.render(moderngl.TRIANGLES)
        self._prog_lit["u_light_only"].value = 0

    def _bind_lit_textures(self, baker: CitySdfBaker) -> None:
        """Vincula albedo, emissivo, SDF e heightmap nos 4 samplers do shader de luz."""
        self._albedo_tex.use(location=0)
        self._emissive_tex.use(location=1)
        baker.sdf_texture.use(location=2)
        baker.height_texture.use(location=3)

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
        """Desenha overlays logicos (F1-F4/etiquetas) no viewport e HUD/dialogo/trocas."""
        has_hud = bool(state.debug.show_hud or state.interaction_prompt or state.dialogue is not None or state.trade is not None)
        if not self._world_ui_active and not has_hud:
            return
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        self._blit_world_ui_if_active(vp)
        self._blit_native_hud(state, has_hud)
        self._ctx.disable(moderngl.BLEND)

    def _blit_world_ui_if_active(self, vp: tuple[int, int, int, int]) -> None:
        """Compoe textura de overlays logicos F1..F4 no viewport ativo quando visiveis."""
        if self._world_ui_active:
            self._ctx.viewport = vp
            self._world_ui_tex.use(location=0)
            self._vao_ui.render(moderngl.TRIANGLES)

    def _blit_native_hud(self, state: CityViewState, has_hud: bool) -> None:
        """Compoe o HUD F5 e prompt contextual em resolucao nativa da janela."""
        _ = state
        if has_hud:
            self._ctx.viewport = (0, 0, self._size[0], self._size[1])
            self._hud_tex.use(location=0)
            self._vao_ui.render(moderngl.TRIANGLES)

    def _upload_lighting_uniforms(self, state: CityViewState) -> None:
        """Envia camera travada no mesmo pixel do albedo, ambiente, Sol/Lua e luzes."""
        z = state.debug.zoom
        cam_px, cam_py = snap_camera_px(state.camera_x, state.camera_y, z)
        self._prog_lit["u_camera_origin"].value = (cam_px / z, cam_py / z)
        self._prog_lit["u_view_world_size"].value = (self._logical_size[0] / z, self._logical_size[1] / z)
        self._prog_lit["u_ambient_rgb"].value = state.ambient.effective_rgb
        self._prog_lit["u_emissive_gain"].value = state.ambient.emissive_gain
        self._upload_celestial_and_entities(state)
        self._upload_light_arrays(state)

    def _upload_celestial_and_entities(self, state: CityViewState) -> None:
        """Envia vetor solar/lunar (desligado em interiores) e entidades de sombra."""
        cel = state.celestial
        self._prog_lit["u_shadow_dir_2d"].value = cel.shadow_dir_2d
        self._prog_lit["u_shadow_length_scale"].value = cel.shadow_length_scale
        self._prog_lit["u_shadow_strength"].value = 0.0 if state.interior is not None else cel.shadow_strength
        self._prog_lit["u_shadow_tint"].value = cel.shadow_tint
        pos, rads = self._collect_shadow_entities(state)
        pad = MAX_LIGHTS_HARD_CAP - len(pos)
        self._prog_lit["u_entity_count"].value = len(pos)
        self._prog_lit["u_entity_pos"].value = pos + [(0.0, 0.0)] * pad
        self._prog_lit["u_entity_radius"].value = rads + [1.0] * pad

    def _collect_shadow_entities(self, state: CityViewState) -> tuple[list[tuple[float, float]], list[float]]:
        """Coleta jogador (slot 0) e ate 7 NPCs mais proximos em coordenadas suaves."""
        pos: list[tuple[float, float]] = [(state.player_x, state.player_y)]
        rads: list[float] = [state.player_radius]
        npc_r = self._tile_size * 0.28
        pts = [(c.world_tile_x * self._tile_size, c.world_tile_y * self._tile_size) for c in state.visible_citizens] if state.visible_citizens else [((st.tile[0] + 0.5) * self._tile_size, (st.tile[1] + 0.5) * self._tile_size) for _, st in sorted(state.npc_states.items())]
        near = sorted(pts, key=lambda xy: (xy[0] - state.player_x) ** 2 + (xy[1] - state.player_y) ** 2)
        for wx, wy in near[: MAX_LIGHTS_HARD_CAP - 1]:
            pos.append((wx, wy))
            rads.append(npc_r)
        return (pos, rads)

    def _upload_light_arrays(self, state: CityViewState) -> None:
        """Preenche arrays de ate 16 luzes locais modulando janelas internas dia/noite."""
        lights = state.lights[:CITY_MAX_GPU_LIGHTS]
        pad = CITY_MAX_GPU_LIGHTS - len(lights)
        night_win = state.interior is not None and state.clock.phase.value in ("NOITE", "MADRUGADA")
        self._prog_lit["u_light_count"].value = len(lights)
        self._prog_lit["u_light_pos"].value = [(lt.x, lt.y) for lt in lights] + [(0.0, 0.0)] * pad
        self._prog_lit["u_light_radius"].value = [lt.radius for lt in lights] + [1.0] * pad
        self._prog_lit["u_light_color"].value = [self._light_rgb(lt, night_win) for lt in lights] + [(0.0, 0.0, 0.0)] * pad
        self._prog_lit["u_light_intensity"].value = [self._light_intensity(lt, state, night_win) for lt in lights] + [0.0] * pad
        self._prog_lit["u_light_casts_shadow"].value = [1 if lt.casts_shadow else 0 for lt in lights] + [0] * pad

    def _light_rgb(self, lt: object, night_win: bool) -> tuple[float, float, float]:
        """Retorna cor RGB da fonte adaptando janelas internas para luar suave a noite."""
        if night_win and "_w_" in lt.light_id:  # type: ignore[attr-defined]
            return (0.48, 0.58, 0.88)
        return lt.color  # type: ignore[attr-defined]

    def _light_intensity(self, lt: object, state: CityViewState, night_win: bool) -> float:
        """Calcula intensidade efetiva da luz respeitando fase ativa e horario da janela."""
        base = lt.effective_intensity(state.elapsed_s)  # type: ignore[attr-defined]
        if night_win and "_w_" in lt.light_id:  # type: ignore[attr-defined]
            return base * 0.45
        return base * (state.ambient.emissive_gain if lt.active_phases else 1.0)  # type: ignore[attr-defined]

    def _release_buffers(self) -> None:
        """Libera FBOs e todas as texturas de mundo, luz e HUD."""
        self._release_light_buffers()
        for obj in (self._composite_fbo, self._composite_tex, self._albedo_tex, self._world_ui_tex, self._hud_tex):
            obj.release()
