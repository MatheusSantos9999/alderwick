"""Pipeline GPU de iluminacao 1D (oclusor -> shadow 1D -> aditivo -> composicao)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import moderngl

from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH, QualityPreset
from config.lighting import (
    FALLOFF_NORM_K,
    PCF_FAR_SPREAD_TEXELS,
    PCF_HALF_TAPS_BY_COUNT,
    PCF_NEAR_SPREAD_TEXELS,
    SHADOW_BIAS_NORM,
)
from config.performance import (
    MAX_LIGHTS_HARD_CAP,
    QUALITY_PROFILES,
    SHADOW_1D_WIDTH,
    SHADOW_RAY_STEPS,
    QualityProfile,
)
from config.world import TILE_SIZE
from src.assets.shader_loader import ShaderLoader
from src.core.byte_grid import ByteGrid, float32_bytes
from src.domain.explorer import LightingSandboxScene
from src.domain.lighting_model import ActiveLightSlot, AmbientProfile, CameraRect
from src.rendering.display.viewport import ViewportRect
from src.rendering.lighting.occluder_map import OccluderMapTexture
from src.rendering.lighting.profiler import GpuProfiler

QUAD_VERTICES: tuple[float, ...] = (
    -1.0, -1.0, 0.0, 0.0, 1.0, -1.0, 1.0, 0.0, 1.0, 1.0, 1.0, 1.0,
    -1.0, -1.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, -1.0, 1.0, 0.0, 1.0,
)
HUD_MARGIN_PX: int = 8
MIN_HUD_WINDOW_PX: int = 32


@dataclass(frozen=True)
class LightingRenderStats:
    """Metricas de iluminacao do ultimo quadro renderizado para o HUD."""

    active_lights: int
    shadow_rebuilds: int
    light_tex_size: tuple[int, int]
    soft_shadow_taps: int


class LightingPipeline:
    """Orquestra FBOs e shaders GLSL 3.30 Core do motor de shadow map 1D."""

    def __init__(
        self,
        ctx: moderngl.Context,
        profiler: GpuProfiler,
        shader_loader: ShaderLoader | None = None,
        quality: QualityPreset = QualityPreset.HIGH,
        light_scale_pct: int | None = None,
    ) -> None:
        """Compila shaders 3.30 Core e aloca FBOs de cena, shadow 1D e composicao.

        Args:
            ctx: Contexto ModernGL ativo.
            profiler: Profiler GPU por estagio.
            shader_loader: Carregador opcional de arquivos .glsl.
            quality: Preset inicial de qualidade grafica.
            light_scale_pct: Escala opcional da textura de luz (100/75/50).
        """
        self._ctx = ctx
        self._profiler = profiler
        self._loader = shader_loader or ShaderLoader()
        self._profile = QUALITY_PROFILES[quality]
        self._light_scale_pct = light_scale_pct or self._profile.light_scale_pct
        self._occluder_map = OccluderMapTexture(ctx, LOGICAL_WIDTH, LOGICAL_HEIGHT)
        self._init_gpu_objects()

    @property
    def profile(self) -> QualityProfile:
        """Retorna o perfil de qualidade atualmente ativo no pipeline.

        Returns:
            Instancia QualityProfile.
        """
        return self._profile

    @property
    def light_scale_pct(self) -> int:
        """Retorna escala percentual atual da textura de luz (100, 75 ou 50).

        Returns:
            Percentual inteiro da resolucao logica.
        """
        return self._light_scale_pct

    def configure_quality(
        self,
        profile: QualityProfile,
        light_scale_pct: int,
    ) -> None:
        """Atualiza preset de qualidade e recria light_fbo apenas se a escala mudar.

        Args:
            profile: Novo perfil (taps PCF e limite de luzes).
            light_scale_pct: Escala percentual da textura de luz.
        """
        self._profile = profile
        if light_scale_pct != self._light_scale_pct:
            self._light_scale_pct = light_scale_pct
            self._rebuild_light_fbo()

    def sync_occluder_grid(
        self,
        grid: ByteGrid,
        origin: tuple[float, float],
        world_size: tuple[float, float],
        version: int,
    ) -> bool:
        """Sincroniza camada 2D de oclusores de um mundo aberto (ex.: cidade 128x128).

        Args:
            grid: Matriz uint8 (H, W) de oclusores do mapa.
            origin: Origem (ox, oy) da janela de mundo em pixels.
            world_size: Dimensao (ww, wh) da janela de mundo em pixels.
            version: Versao da geometria de oclusores.

        Returns:
            True se houve novo upload na GPU.
        """
        return self._occluder_map.sync_grid(grid, origin, world_size, version)

    def render_lit_frame(
        self,
        albedo_tex: moderngl.Texture,
        emissive_tex: moderngl.Texture,
        ambient: AmbientProfile,
        slots: Sequence[ActiveLightSlot],
        camera: CameraRect,
        viewport: ViewportRect,
        win_size: tuple[int, int],
        elapsed_s: float,
    ) -> LightingRenderStats:
        """Aplica shadow map 1D, luzes aditivas, ciclo dia/noite e upscale sobre qualquer cena.

        Args:
            albedo_tex: Textura RGBA do albedo da cena (cidade, interior, etc.).
            emissive_tex: Textura RGBA da camada emissiva da cena.
            ambient: Estado ambiente (cor, intensidade e ganho emissivo do dia/noite).
            slots: Luzes ativas e visiveis selecionadas pelo LightCuller.
            camera: Retangulo visivel da camera no mundo aberto.
            viewport: Retangulo de exibicao calculado pelo DisplayManager.
            win_size: Dimensao atual da janela.
            elapsed_s: Tempo acumulado para oscilacao de chamas.

        Returns:
            LightingRenderStats com metricas de luzes e rebuilds 1D.
        """
        assert self._light_tex is not None
        rebuilds = self._pass_shadow_1d(slots)
        self._pass_light_accum(slots, camera, elapsed_s)
        self._pass_composite(ambient, albedo_tex, emissive_tex)
        self._pass_present(viewport, win_size)
        return LightingRenderStats(len(slots), rebuilds, self._light_tex.size, self._profile.soft_shadow_taps)

    def render_test_scene(
        self,
        scene: LightingSandboxScene,
        slots: Sequence[ActiveLightSlot],
        camera: CameraRect,
        viewport: ViewportRect,
        win_size: tuple[int, int],
        show_occluders: bool,
    ) -> LightingRenderStats:
        """Executa os 5 estagios GPU da cena de teste e apresenta na janela.

        Args:
            scene: Estado da cena de teste 3/4.
            slots: Luzes visiveis com indices e dirty flags do cache 1D.
            camera: Retangulo visivel da camera.
            viewport: Retangulo de exibicao calculado pelo DisplayManager.
            win_size: Tamanho atual (largura, altura) da janela.
            show_occluders: Se True, destaca camada de oclusores em ciano.

        Returns:
            LightingRenderStats com contadores de luzes e rebuilds do quadro.
        """
        self._occluder_map.sync(scene.occluders, scene.occluder_version)
        self._pass_test_scene(scene, slots, show_occluders)
        return self.render_lit_frame(
            self._albedo_tex, self._emissive_tex, scene.ambient, slots,
            camera, viewport, win_size, scene.elapsed_s,
        )

    def render_hud_overlay(
        self,
        hud_tex: moderngl.Texture,
        hud_size: tuple[int, int],
        win_size: tuple[int, int],
    ) -> None:
        """Desenha overlay de HUD em camada propria na resolucao nativa da janela.

        Args:
            hud_tex: Textura RGBA do HUD.
            hud_size: Dimensoes (largura, altura) da textura do HUD.
            win_size: Dimensoes atuais da janela.
        """
        win_w, win_h = win_size
        if win_w < MIN_HUD_WINDOW_PX or win_h < MIN_HUD_WINDOW_PX:
            return
        draw_w = min(hud_size[0], max(1, win_w - HUD_MARGIN_PX * 2))
        draw_h = min(hud_size[1], max(1, win_h - HUD_MARGIN_PX * 2))
        self._ctx.screen.use()
        self._ctx.viewport = (HUD_MARGIN_PX, max(0, win_h - HUD_MARGIN_PX - draw_h), draw_w, draw_h)
        self._blit_alpha(hud_tex)

    def render_fullscreen_overlay(
        self,
        overlay_tex: moderngl.Texture,
        win_size: tuple[int, int],
    ) -> None:
        """Desenha camada de menu UI em tela cheia na resolucao nativa da janela.

        Args:
            overlay_tex: Textura RGBA do menu com o tamanho da janela.
            win_size: Dimensoes (largura, altura) da janela atual.
        """
        win_w, win_h = win_size
        if win_w < MIN_HUD_WINDOW_PX or win_h < MIN_HUD_WINDOW_PX:
            return
        self._ctx.screen.use()
        self._ctx.viewport = (0, 0, win_w, win_h)
        self._blit_alpha(overlay_tex)

    def reload_gpu_resources(self) -> None:
        """Reconstroi shaders, FBOs e mapa de oclusores a partir da RAM (Plano B)."""
        self._occluder_map.reload(self._ctx)
        self._profiler.rebuild_queries(self._ctx)
        self._init_gpu_objects()

    def release(self) -> None:
        """Libera todos os recursos OpenGL alocados pelo pipeline."""
        self._occluder_map.release()
        self._release_render_targets()
        self._release_programs()

    def _init_gpu_objects(self) -> None:
        """Compila programas GLSL 3.30, cria VAOs e aloca FBOs do pipeline."""
        self._quad_vbo = self._ctx.buffer(float32_bytes(QUAD_VERTICES))
        self._compile_programs()
        self._create_vaos()
        self._create_render_targets()
        self._bind_static_uniforms()

    def _compile_programs(self) -> None:
        """Compila todos os shaders GLSL 3.30 Core incluindo variantes PCF 3/5/7."""
        sh_defs = {"SHADOW_RAY_STEPS": SHADOW_RAY_STEPS}
        self._prog_scene = self._loader.compile_program(self._ctx, "quad.vert.glsl", "test_scene.frag.glsl")
        self._prog_shadow = self._loader.compile_program(self._ctx, "quad.vert.glsl", "shadow_1d.frag.glsl", sh_defs)
        self._prog_light_by_taps = {
            taps: self._loader.compile_program(self._ctx, "light_quad.vert.glsl", "light_accum.frag.glsl", {"PCF_HALF_TAPS": h})
            for taps, h in PCF_HALF_TAPS_BY_COUNT.items()
        }
        self._prog_composite = self._loader.compile_program(self._ctx, "quad.vert.glsl", "composite.frag.glsl")
        self._prog_upscale = self._loader.compile_program(self._ctx, "quad.vert.glsl", "upscale.frag.glsl")

    def _create_vaos(self) -> None:
        """Vincula o VBO de quad compartilhado a cada programa compilado."""
        self._vao_scene = self._ctx.simple_vertex_array(self._prog_scene, self._quad_vbo, "in_pos", "in_uv")
        self._vao_shadow = self._ctx.simple_vertex_array(self._prog_shadow, self._quad_vbo, "in_pos", "in_uv")
        self._vao_light_by_taps = {
            taps: self._ctx.vertex_array(prog, [(self._quad_vbo, "2f 2x4", "in_pos")])
            for taps, prog in self._prog_light_by_taps.items()
        }
        self._vao_composite = self._ctx.simple_vertex_array(self._prog_composite, self._quad_vbo, "in_pos", "in_uv")
        self._vao_upscale = self._ctx.simple_vertex_array(self._prog_upscale, self._quad_vbo, "in_pos", "in_uv")

    def _create_render_targets(self) -> None:
        """Aloca FBOs de G-Buffer (albedo+emissivo), shadow atlas 1D, luz e composicao."""
        self._albedo_tex = self._make_tex((LOGICAL_WIDTH, LOGICAL_HEIGHT), 4, "f1", moderngl.NEAREST)
        self._emissive_tex = self._make_tex((LOGICAL_WIDTH, LOGICAL_HEIGHT), 4, "f1", moderngl.NEAREST)
        self._scene_fbo = self._ctx.framebuffer(color_attachments=[self._albedo_tex, self._emissive_tex])
        self._shadow_tex = self._make_tex((SHADOW_1D_WIDTH, MAX_LIGHTS_HARD_CAP), 1, "f2", moderngl.NEAREST)
        self._shadow_fbo = self._ctx.framebuffer(color_attachments=[self._shadow_tex])
        self._composite_tex = self._make_tex((LOGICAL_WIDTH, LOGICAL_HEIGHT), 4, "f1", moderngl.NEAREST)
        self._composite_fbo = self._ctx.framebuffer(color_attachments=[self._composite_tex])
        self._light_tex: moderngl.Texture | None = None
        self._light_fbo: moderngl.Framebuffer | None = None
        self._rebuild_light_fbo()

    def _rebuild_light_fbo(self) -> None:
        """Cria ou redimensiona o light_fbo conforme light_scale_pct (100/75/50%)."""
        if self._light_fbo is not None:
            self._light_fbo.release()
        if self._light_tex is not None:
            self._light_tex.release()
        lw = max(1, (LOGICAL_WIDTH * self._light_scale_pct) // 100)
        lh = max(1, (LOGICAL_HEIGHT * self._light_scale_pct) // 100)
        self._light_tex = self._make_tex((lw, lh), 4, "f2", moderngl.LINEAR)
        self._light_fbo = self._ctx.framebuffer(color_attachments=[self._light_tex])

    def _make_tex(self, size: tuple[int, int], comps: int, dtype: str, filt: int) -> moderngl.Texture:
        """Cria textura 2D clamped-to-edge com filtro e formato especificados.

        Args:
            size: Dimensoes (largura, altura).
            comps: Quantidade de canais.
            dtype: Tipo ModernGL ('f1' ou 'f2').
            filt: Filtro OpenGL (NEAREST ou LINEAR).

        Returns:
            Textura ModernGL configurada.
        """
        tex = self._ctx.texture(size, comps, dtype=dtype)
        tex.filter = (filt, filt)
        tex.repeat_x = False
        tex.repeat_y = False
        return tex

    def _bind_static_uniforms(self) -> None:
        """Configura samplers e constantes imutaveis nos shaders do pipeline."""
        self._prog_scene["u_occluder_tex"].value = 0
        self._prog_scene["u_logical_size"].value = (float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT))
        self._prog_scene["u_tile_size"].value = float(TILE_SIZE)
        self._prog_shadow["u_occluder_tex"].value = 0
        self._prog_shadow["u_occluder_origin"].value = self._occluder_map.world_origin
        self._prog_shadow["u_occluder_size"].value = self._occluder_map.world_size
        self._bind_post_and_light_uniforms()

    def _bind_post_and_light_uniforms(self) -> None:
        """Vincula samplers de composicao/upscale e constantes de todas as variantes PCF."""
        self._prog_composite["u_albedo_tex"].value = 0
        self._prog_composite["u_light_tex"].value = 1
        self._prog_composite["u_emissive_tex"].value = 2
        self._prog_upscale["u_tex"].value = 0
        for prog in self._prog_light_by_taps.values():
            self._bind_light_prog_constants(prog)

    def _bind_light_prog_constants(self, prog: moderngl.Program) -> None:
        """Define constantes fixas de shadow map 1D e falloff em uma variante PCF.

        Args:
            prog: Programa de acumulacao aditiva.
        """
        prog["u_shadow_atlas"].value = 0
        prog["u_logical_size"].value = (float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT))
        prog["u_max_slots"].value = MAX_LIGHTS_HARD_CAP
        prog["u_shadow_width"].value = SHADOW_1D_WIDTH
        prog["u_shadow_bias"].value = SHADOW_BIAS_NORM
        prog["u_falloff_k"].value = FALLOFF_NORM_K
        prog["u_pcf_near"].value = PCF_NEAR_SPREAD_TEXELS
        prog["u_pcf_far"].value = PCF_FAR_SPREAD_TEXELS

    def _pass_test_scene(
        self,
        scene: LightingSandboxScene,
        slots: Sequence[ActiveLightSlot],
        show_occluders: bool,
    ) -> None:
        """Estagio 1: renderiza albedo + emissivo da cena 3/4 no scene_fbo."""
        self._upload_scene_uniforms(scene, slots, show_occluders)
        with self._profiler.stage("scene"):
            self._scene_fbo.use()
            self._ctx.viewport = (0, 0, LOGICAL_WIDTH, LOGICAL_HEIGHT)
            self._occluder_map.texture.use(location=0)
            self._vao_scene.render(moderngl.TRIANGLES)

    def _upload_scene_uniforms(
        self,
        scene: LightingSandboxScene,
        slots: Sequence[ActiveLightSlot],
        show_occluders: bool,
    ) -> None:
        """Envia blocos 3/4, placeholder e marcadores emissivos para test_scene.frag."""
        markers = [(s.light.x, s.light.y) for s in slots] + [(0.0, 0.0)] * (MAX_LIGHTS_HARD_CAP - len(slots))
        colors = [s.light.color for s in slots] + [(0.0, 0.0, 0.0)] * (MAX_LIGHTS_HARD_CAP - len(slots))
        self._prog_scene["u_player_pos"].value = (scene.explorer.x, scene.explorer.y)
        self._prog_scene["u_player_radius"].value = scene.explorer.radius
        self._prog_scene["u_show_occluders"].value = 1 if show_occluders else 0
        self._prog_scene["u_light_marker_count"].value = len(slots)
        self._prog_scene["u_light_markers"].value = markers[:MAX_LIGHTS_HARD_CAP]
        self._prog_scene["u_light_marker_colors"].value = colors[:MAX_LIGHTS_HARD_CAP]
        self._prog_scene["u_blocks"].value = [(float(b.x), float(b.y), float(b.width), float(b.height)) for b in scene.blocks]
        self._prog_scene["u_block_heights"].value = [(float(b.front_height), float(b.roof_height)) for b in scene.blocks]

    def _pass_shadow_1d(self, slots: Sequence[ActiveLightSlot]) -> int:
        """Estagio 2: atualiza linhas 1D na GPU apenas para luzes com dirty flag."""
        dirty = [slot for slot in slots if slot.needs_shadow_rebuild]
        if not dirty:
            return 0
        with self._profiler.stage("shadow_1d"):
            self._shadow_fbo.use()
            self._occluder_map.texture.use(location=0)
            for slot in dirty:
                self._render_shadow_row(slot)
        return len(dirty)

    def _render_shadow_row(self, slot: ActiveLightSlot) -> None:
        """Renderiza uma unica linha 1D (256x1) no atlas para o slot informado.

        Args:
            slot: Luz ativa marcada para reconstrucao 1D.
        """
        self._ctx.viewport = (0, slot.slot_index, SHADOW_1D_WIDTH, 1)
        self._prog_shadow["u_occluder_origin"].value = self._occluder_map.world_origin
        self._prog_shadow["u_occluder_size"].value = self._occluder_map.world_size
        self._prog_shadow["u_light_pos"].value = (slot.light.x, slot.light.y)
        self._prog_shadow["u_light_radius"].value = slot.light.radius
        self._vao_shadow.render(moderngl.TRIANGLES)

    def _pass_light_accum(
        self,
        slots: Sequence[ActiveLightSlot],
        camera: CameraRect,
        elapsed_s: float,
    ) -> None:
        """Estagio 3: acumula luzes sombreadas com blending aditivo (GL_ONE, GL_ONE)."""
        assert self._light_fbo is not None and self._light_tex is not None
        prog = self._prog_light_by_taps[self._profile.soft_shadow_taps]
        vao = self._vao_light_by_taps[self._profile.soft_shadow_taps]
        prog["u_camera_origin"].value = (camera.x, camera.y)
        with self._profiler.stage("light_accum"):
            self._begin_additive_light_pass()
            for slot in slots:
                self._draw_single_light(prog, vao, slot, elapsed_s)
            self._ctx.disable(moderngl.BLEND)

    def _begin_additive_light_pass(self) -> None:
        """Prepara light_fbo limpo com blending aditivo puro e atlas 1D vinculado."""
        assert self._light_fbo is not None and self._light_tex is not None
        self._light_fbo.use()
        self._ctx.viewport = (0, 0, self._light_tex.width, self._light_tex.height)
        self._ctx.clear(0.0, 0.0, 0.0, 1.0)
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.ONE, moderngl.ONE)
        self._shadow_tex.use(location=0)

    def _draw_single_light(
        self,
        prog: moderngl.Program,
        vao: moderngl.VertexArray,
        slot: ActiveLightSlot,
        elapsed_s: float,
    ) -> None:
        """Envia uniformes da fonte atual e rasteriza apenas seu quadrado envolvente."""
        light = slot.light
        prog["u_light_pos"].value = (light.x, light.y)
        prog["u_light_radius"].value = light.radius
        prog["u_light_color"].value = light.color
        prog["u_light_intensity"].value = light.effective_intensity(elapsed_s)
        prog["u_slot_index"].value = slot.slot_index
        prog["u_casts_shadow"].value = 1 if light.casts_shadow else 0
        vao.render(moderngl.TRIANGLES)

    def _pass_composite(
        self,
        ambient: AmbientProfile,
        albedo_tex: moderngl.Texture,
        emissive_tex: moderngl.Texture,
    ) -> None:
        """Estagio 4: compoe albedo * safe(ambiente + light_accum) + emissivo na resolucao logica."""
        assert self._light_tex is not None
        self._prog_composite["u_ambient"].value = ambient.effective_rgb
        self._prog_composite["u_emissive_gain"].value = ambient.emissive_gain
        with self._profiler.stage("composite"):
            self._composite_fbo.use()
            self._ctx.viewport = (0, 0, LOGICAL_WIDTH, LOGICAL_HEIGHT)
            albedo_tex.use(location=0)
            self._light_tex.use(location=1)
            emissive_tex.use(location=2)
            self._vao_composite.render(moderngl.TRIANGLES)

    def _pass_present(self, viewport: ViewportRect, win_size: tuple[int, int]) -> None:
        """Estagio 5: limpa barras pretas e apresenta composite_tex em NEAREST."""
        with self._profiler.stage("present"):
            self._ctx.screen.use()
            self._ctx.viewport = (0, 0, max(1, win_size[0]), max(1, win_size[1]))
            self._ctx.clear(0.0, 0.0, 0.0, 1.0)
            self._ctx.viewport = viewport.as_gl_tuple()
            self._composite_tex.use(location=0)
            self._vao_upscale.render(moderngl.TRIANGLES)

    def _blit_alpha(self, texture: moderngl.Texture) -> None:
        """Desenha textura RGBA com alpha blending sobre o framebuffer ativo.

        Args:
            texture: Textura RGBA pronta para composicao de UI.
        """
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        texture.use(location=0)
        self._vao_upscale.render(moderngl.TRIANGLES)
        self._ctx.disable(moderngl.BLEND)

    def _release_render_targets(self) -> None:
        """Libera FBOs e texturas intermediarias do pipeline."""
        for obj in (
            self._light_fbo, self._light_tex, self._composite_fbo, self._composite_tex,
            self._shadow_fbo, self._shadow_tex, self._scene_fbo, self._emissive_tex, self._albedo_tex,
        ):
            if obj is not None:
                obj.release()

    def _release_programs(self) -> None:
        """Libera VAOs, VBO e programas GLSL compilados."""
        for vao in (self._vao_scene, self._vao_shadow, self._vao_composite, self._vao_upscale, *self._vao_light_by_taps.values()):
            vao.release()
        self._quad_vbo.release()
        for prog in (self._prog_scene, self._prog_shadow, self._prog_composite, self._prog_upscale, *self._prog_light_by_taps.values()):
            prog.release()
