"""Rasterizacao e cache GPU da camada de oclusores 3/4 (R8) com suporte a mundos abertos."""

from __future__ import annotations

import math
from typing import Sequence

import moderngl

from src.core.byte_grid import ByteGrid
from src.domain.lighting_model import OccluderBox

OCCLUDER_SOLID_VALUE: int = 255


def _clamp_span(start: float, end: float, limit: int) -> tuple[int, int]:
    """Converte intervalo continuo em fatia inteira valida [0, limit].

    Args:
        start: Coordenada inicial projetada em texels.
        end: Coordenada final projetada em texels.
        limit: Dimensao maxima do eixo na textura.

    Returns:
        Par inteiro (i0, i1) limitado ao intervalo da textura.
    """
    i0 = max(0, min(limit, int(math.floor(start))))
    i1 = max(0, min(limit, int(math.ceil(end))))
    return (i0, i1)


def rasterize_occluders(
    width: int,
    height: int,
    occluders: Sequence[OccluderBox],
    origin: tuple[float, float] = (0.0, 0.0),
    world_size: tuple[float, float] | None = None,
) -> ByteGrid:
    """Rasteriza caixas 3/4 em ByteGrid uint8 cobrindo qualquer janela de mundo aberto."""
    grid = ByteGrid(width, height, fill=0)
    ww, wh = world_size if world_size is not None else (float(width), float(height))
    sx, sy = width / max(1.0, ww), height / max(1.0, wh)
    for box in occluders:
        x0, x1 = _clamp_span((box.x - origin[0]) * sx, (box.x + box.width - origin[0]) * sx, width)
        y0, y1 = _clamp_span((box.y - origin[1]) * sy, (box.y + box.height - origin[1]) * sy, height)
        grid.fill_rect(x0, y0, x1, y1, OCCLUDER_SOLID_VALUE)
    return grid


class OccluderMapTexture:
    """Mantem textura R8 de oclusores na GPU suportando mundos maiores que a tela."""

    def __init__(self, ctx: moderngl.Context, width: int, height: int) -> None:
        """Aloca textura R8 vazia nas dimensoes iniciais e mapeamento 1:1.

        Args:
            ctx: Contexto ModernGL ativo.
            width: Largura inicial em texels.
            height: Altura inicial em texels.
        """
        self._ctx = ctx
        self._width = width
        self._height = height
        self._world_origin: tuple[float, float] = (0.0, 0.0)
        self._world_size: tuple[float, float] = (float(width), float(height))
        self._cache_key: tuple[int, tuple[float, float], tuple[float, float]] | None = None
        self._ram_bytes: bytes = bytes(width * height)
        self._texture = self._create_texture(self._ram_bytes)

    @property
    def texture(self) -> moderngl.Texture:
        """Retorna a textura R8 OpenGL atual dos oclusores.

        Returns:
            Instancia moderngl.Texture de 1 canal.
        """
        return self._texture

    @property
    def size(self) -> tuple[int, int]:
        """Retorna dimensoes (largura, altura) da textura R8 em texels.

        Returns:
            Par de inteiros (width, height).
        """
        return (self._width, self._height)

    @property
    def world_origin(self) -> tuple[float, float]:
        """Retorna origem (ox, oy) em pixels de mundo coberta pela textura R8.

        Returns:
            Par float (origin_x, origin_y).
        """
        return self._world_origin

    @property
    def world_size(self) -> tuple[float, float]:
        """Retorna extensao (ww, wh) em pixels de mundo coberta pela textura R8.

        Returns:
            Par float (world_w, world_h).
        """
        return self._world_size

    def sync(
        self,
        occluders: Sequence[OccluderBox],
        version: int,
        origin: tuple[float, float] = (0.0, 0.0),
        world_size: tuple[float, float] | None = None,
    ) -> bool:
        """Reconstroi textura R8 apenas quando versao ou janela de mundo mudar.

        Args:
            occluders: Pegadas oclusoras atuais do mapa.
            version: Contador de versao do dominio.
            origin: Origem da janela coberta no mundo.
            world_size: Extensao do mundo coberta pela textura.

        Returns:
            True se houve upload novo para a GPU, False se usou cache.
        """
        target_size = world_size if world_size is not None else (float(self._width), float(self._height))
        key = (version, origin, target_size)
        if key == self._cache_key:
            return False
        grid = rasterize_occluders(self._width, self._height, occluders, origin, target_size)
        self._upload_grid(grid, origin, target_size, key)
        return True

    def sync_grid(
        self,
        grid: ByteGrid,
        origin: tuple[float, float],
        world_size: tuple[float, float],
        version: int,
    ) -> bool:
        """Sobe diretamente um ByteGrid uint8 de oclusores (ex.: cidade 128x128 ou 512x512)."""
        key = (version, origin, world_size)
        if key == self._cache_key:
            return False
        w, h = grid.width, grid.height
        if (w, h) != (self._width, self._height):
            self._resize_texture(w, h)
        self._upload_grid(grid.binarize(OCCLUDER_SOLID_VALUE), origin, world_size, key)
        return True

    def reload(self, ctx: moderngl.Context) -> None:
        """Reconstroi a textura R8 a partir da copia em RAM (Plano B).

        Args:
            ctx: Novo ou mesmo contexto ModernGL.
        """
        self._ctx = ctx
        self._texture = self._create_texture(self._ram_bytes)

    def release(self) -> None:
        """Libera a textura R8 da GPU."""
        self._texture.release()

    def _upload_grid(
        self,
        grid: ByteGrid,
        origin: tuple[float, float],
        world_size: tuple[float, float],
        key: tuple[int, tuple[float, float], tuple[float, float]],
    ) -> None:
        """Inverte eixo Y (topo=0 -> v_uv=1), persiste em RAM e envia a textura R8."""
        self._ram_bytes = grid.to_gl_bytes_flipped()
        self._texture.write(self._ram_bytes)
        self._world_origin = origin
        self._world_size = world_size
        self._cache_key = key

    def _resize_texture(self, width: int, height: int) -> None:
        """Recria a textura R8 quando o mapa muda de resolucao de oclusores."""
        self._texture.release()
        self._width = width
        self._height = height
        self._ram_bytes = bytes(width * height)
        self._texture = self._create_texture(self._ram_bytes)

    def _create_texture(self, data: bytes) -> moderngl.Texture:
        """Cria textura R8 NEAREST sem repeticao nas bordas.

        Args:
            data: Bytes iniciais da textura.

        Returns:
            Textura ModernGL configurada.
        """
        tex = self._ctx.texture((self._width, self._height), 1, data=data)
        tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        tex.repeat_x = False
        tex.repeat_y = False
        return tex
