"""Gerador GPU de 2D SDF via Jump Flooding Algorithm (Rong & Tan, ACM I3D 2006)."""

from __future__ import annotations

import math
from typing import Sequence

import moderngl
import numpy as np

from src.assets.shader_loader import ShaderLoader
from src.domain.lighting_model import OccluderBox
from src.domain.world.heightmap import build_city_heightmap, build_city_occluder_grid
from src.domain.world.schema import CityMap

QUAD_VERTS: tuple[float, ...] = (
    -1.0, -1.0, 0.0, 0.0, 1.0, -1.0, 1.0, 0.0, 1.0, 1.0, 1.0, 1.0,
    -1.0, -1.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, -1.0, 1.0, 0.0, 1.0,
)


class CitySdfBaker:
    """Mantem texturas GPU da cidade: 2D SDF (R16F via JFA) e heightmap (R8)."""

    def __init__(
        self,
        ctx: moderngl.Context,
        city: CityMap,
        world_size: tuple[float, float],
        shader_loader: ShaderLoader | None = None,
    ) -> None:
        """Executa JFA uma unica vez no carregamento da cidade gerando sdf_tex e height_tex.

        Args:
            ctx: Contexto ModernGL 3.30 Core ativo.
            city: Mapa deterministico carregado de city_v1.json.
            world_size: Dimensao (largura, altura) total do mundo em pixels.
            shader_loader: Carregador opcional de arquivos .glsl.
        """
        self._init_from_grids(
            ctx, build_city_occluder_grid(city), build_city_heightmap(city), world_size, shader_loader
        )

    @classmethod
    def from_grids(
        cls,
        ctx: moderngl.Context,
        occ_grid: np.ndarray,
        h_grid: np.ndarray,
        world_size: tuple[float, float],
        shader_loader: ShaderLoader | None = None,
    ) -> CitySdfBaker:
        """Executa JFA 2D SDF diretamente sobre matrizes de oclusores/altura (ex.: interior)."""
        baker = cls.__new__(cls)
        baker._init_from_grids(ctx, occ_grid, h_grid, world_size, shader_loader)
        return baker

    def _init_from_grids(
        self,
        ctx: moderngl.Context,
        occ_grid: np.ndarray,
        h_grid: np.ndarray,
        world_size: tuple[float, float],
        shader_loader: ShaderLoader | None = None,
    ) -> None:
        """Envia matrizes uint8 para a GPU e executa o pipeline Jump Flooding uma vez."""
        self._ctx = ctx
        self._world_size = world_size
        self._loader = shader_loader or ShaderLoader()
        self._height_tex = self._upload_r8(h_grid, moderngl.LINEAR)
        self._occ_tex = self._upload_r8(occ_grid, moderngl.NEAREST)
        self._sdf_tex = self._bake_jfa_sdf(occ_grid.shape[1], occ_grid.shape[0])

    @property
    def sdf_texture(self) -> moderngl.Texture:
        """Retorna textura R16F LINEAR do campo de distancia 2D em pixels de mundo."""
        return self._sdf_tex

    @property
    def height_texture(self) -> moderngl.Texture:
        """Retorna textura R8 NEAREST com alturas fisicas da cidade (0..255)."""
        return self._height_tex

    def shadows_enabled(self) -> bool:
        """Implementa ShadowProvider confirmando sombras reais por GPU ativas."""
        return True

    def sync_occluders(self, occluders: Sequence[OccluderBox], version: int) -> None:
        """Mantem contrato ShadowProvider para futuras atualizacoes dinamicas."""
        _ = (occluders, version)

    def release(self) -> None:
        """Libera texturas R16F e R8 alocadas na GPU."""
        self._sdf_tex.release()
        self._occ_tex.release()
        self._height_tex.release()

    def _upload_r8(self, grid: np.ndarray, filt: int) -> moderngl.Texture:
        """Envia matriz uint8 invertida em Y (topo mundo = v_uv 1.0) para textura R8."""
        h, w = int(grid.shape[0]), int(grid.shape[1])
        data = np.ascontiguousarray(grid[::-1]).tobytes()
        tex = self._ctx.texture((w, h), 1, data=data)
        tex.filter = (filt, filt)
        tex.repeat_x = False
        tex.repeat_y = False
        return tex

    def _bake_jfa_sdf(self, width: int, height: int) -> moderngl.Texture:
        """Executa jfa_seed -> log2(N) passes ping-pong jfa_step -> jfa_to_sdf (R16F)."""
        vbo = self._ctx.buffer(np.array(QUAD_VERTS, dtype="f4").tobytes())
        ping, pong = self._make_rg16f_target(width, height), self._make_rg16f_target(width, height)
        sdf_tex, sdf_fbo = self._make_r16f_target(width, height)
        self._run_seed_pass(vbo, ping[1], width, height)
        final_tex = self._run_jfa_passes(vbo, ping, pong, width, height)
        self._run_to_sdf_pass(vbo, final_tex, sdf_fbo, width, height)
        self._ctx.screen.use()
        self._release_temp(vbo, ping, pong, sdf_fbo)
        return sdf_tex

    def _run_seed_pass(self, vbo: moderngl.Buffer, dst_fbo: moderngl.Framebuffer, w: int, h: int) -> None:
        """Marca texels solidos como sementes iniciais no buffer ping RG16F."""
        prog = self._loader.compile_program(self._ctx, "quad.vert.glsl", "jfa_seed.frag.glsl")
        vao = self._ctx.simple_vertex_array(prog, vbo, "in_pos", "in_uv")
        prog["u_occ_tex"].value = 0
        dst_fbo.use()
        self._ctx.viewport = (0, 0, w, h)
        self._occ_tex.use(location=0)
        vao.render(moderngl.TRIANGLES)
        vao.release()
        prog.release()

    def _run_jfa_passes(
        self,
        vbo: moderngl.Buffer,
        ping: tuple[moderngl.Texture, moderngl.Framebuffer],
        pong: tuple[moderngl.Texture, moderngl.Framebuffer],
        w: int,
        h: int,
    ) -> moderngl.Texture:
        """Executa passos halving N/2..1 do Jump Flooding alternando ping e pong."""
        prog = self._loader.compile_program(self._ctx, "quad.vert.glsl", "jfa_step.frag.glsl")
        vao = self._ctx.simple_vertex_array(prog, vbo, "in_pos", "in_uv")
        prog["u_seed_tex"].value = 0
        src, dst, step = ping, pong, 1 << max(0, int(math.ceil(math.log2(max(w, h)))) - 1)
        while step >= 1:
            self._step_once(prog, vao, src[0], dst[1], step, w, h)
            src, dst, step = dst, src, step // 2
        vao.release()
        prog.release()
        return src[0]

    def _step_once(
        self,
        prog: moderngl.Program,
        vao: moderngl.VertexArray,
        src_tex: moderngl.Texture,
        dst_fbo: moderngl.Framebuffer,
        step: int,
        w: int,
        h: int,
    ) -> None:
        """Dispara uma iteracao de salto do JFA sobre a textura de sementes."""
        prog["u_step_uv"].value = (float(step) / float(w), float(step) / float(h))
        dst_fbo.use()
        self._ctx.viewport = (0, 0, w, h)
        src_tex.use(location=0)
        vao.render(moderngl.TRIANGLES)

    def _run_to_sdf_pass(
        self,
        vbo: moderngl.Buffer,
        seed_tex: moderngl.Texture,
        sdf_fbo: moderngl.Framebuffer,
        w: int,
        h: int,
    ) -> None:
        """Converte sementes mais proximas em distancias em pixels de mundo (R16F)."""
        prog = self._loader.compile_program(self._ctx, "quad.vert.glsl", "jfa_to_sdf.frag.glsl")
        vao = self._ctx.simple_vertex_array(prog, vbo, "in_pos", "in_uv")
        prog["u_seed_tex"].value, prog["u_occ_tex"].value, prog["u_world_size"].value = 0, 1, self._world_size
        sdf_fbo.use()
        self._ctx.viewport = (0, 0, w, h)
        seed_tex.use(location=0)
        self._occ_tex.use(location=1)
        vao.render(moderngl.TRIANGLES)
        vao.release()
        prog.release()

    def _make_rg16f_target(self, w: int, h: int) -> tuple[moderngl.Texture, moderngl.Framebuffer]:
        """Cria par (textura RG16F NEAREST, FBO) para ping-pong do JFA."""
        tex = self._ctx.texture((w, h), 2, dtype="f2")
        tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        tex.repeat_x, tex.repeat_y = False, False
        return (tex, self._ctx.framebuffer(color_attachments=[tex]))

    def _make_r16f_target(self, w: int, h: int) -> tuple[moderngl.Texture, moderngl.Framebuffer]:
        """Cria par (textura R16F LINEAR, FBO) para armazenar o 2D SDF final."""
        tex = self._ctx.texture((w, h), 1, dtype="f2")
        tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        tex.repeat_x, tex.repeat_y = False, False
        return (tex, self._ctx.framebuffer(color_attachments=[tex]))

    def _release_temp(
        self,
        vbo: moderngl.Buffer,
        ping: tuple[moderngl.Texture, moderngl.Framebuffer],
        pong: tuple[moderngl.Texture, moderngl.Framebuffer],
        sdf_fbo: moderngl.Framebuffer,
    ) -> None:
        """Libera buffers temporarios usados somente no baking inicial do JFA."""
        for obj in (sdf_fbo, ping[1], ping[0], pong[1], pong[0], vbo):
            obj.release()
