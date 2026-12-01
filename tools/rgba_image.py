"""Buffer RGBA 32-bit puro sobre bytearray com leitura/gravacao PNG via pygame-ce."""

from __future__ import annotations

import pathlib

import pygame

RgbaPixel = tuple[int, int, int, int]


class RgbaImage:
    """Imagem RGBA uint8 (altura x largura x 4) em Python puro sem NumPy nem Pillow."""

    def __init__(self, width: int, height: int, data: bytearray | None = None) -> None:
        """Inicializa buffer RGBA transparente ou envolve bytearray existente."""
        self.width, self.height = int(width), int(height)
        self.data = data if data is not None else bytearray(self.width * self.height * 4)

    @property
    def shape(self) -> tuple[int, int, int]:
        """Retorna tupla (altura, largura, 4) compativel com assinaturas de inspecao."""
        return (self.height, self.width, 4)

    def copy(self) -> RgbaImage:
        """Retorna copia profunda independente do buffer RGBA."""
        return RgbaImage(self.width, self.height, bytearray(self.data))

    def get(self, x: int, y: int) -> RgbaPixel:
        """Le pixel (R, G, B, A) em (x, y)."""
        i = (y * self.width + x) * 4
        d = self.data
        return (d[i], d[i + 1], d[i + 2], d[i + 3])

    def set(self, x: int, y: int, px: RgbaPixel) -> None:
        """Escreve pixel (R, G, B, A) em (x, y)."""
        i = (y * self.width + x) * 4
        self.data[i : i + 4] = bytes(px)

    def crop(self, x0: int, y0: int, x1: int, y1: int) -> RgbaImage:
        """Recorta sub-regiao [x0:x1, y0:y1) para novo RgbaImage."""
        w, h = max(0, x1 - x0), max(0, y1 - y0)
        out = bytearray()
        stride, d = self.width * 4, self.data
        for y in range(y0, y1):
            base = y * stride + x0 * 4
            out.extend(d[base : base + w * 4])
        return RgbaImage(w, h, out)

    def blit(self, src: RgbaImage, dst_x: int, dst_y: int) -> None:
        """Copia pixels de src diretamente para a posicao (dst_x, dst_y)."""
        s_stride, d_stride = src.width * 4, self.width * 4
        for y in range(src.height):
            sb, db = y * s_stride, (dst_y + y) * d_stride + dst_x * 4
            self.data[db : db + s_stride] = src.data[sb : sb + s_stride]

    def to_surface(self) -> pygame.Surface:
        """Converte buffer RGBA para pygame.Surface 32-bit com canal alfa."""
        return pygame.image.frombytes(bytes(self.data), (self.width, self.height), "RGBA")

    @classmethod
    def from_surface(cls, surf: pygame.Surface) -> RgbaImage:
        """Converte qualquer pygame.Surface em RgbaImage RGBA 32-bit."""
        raw = pygame.image.tobytes(surf, "RGBA")
        return cls(surf.get_width(), surf.get_height(), bytearray(raw))

    @classmethod
    def load(cls, path: pathlib.Path) -> RgbaImage:
        """Carrega PNG/JPG/WEBP via pygame-ce sem exigir janela aberta."""
        return cls.from_surface(pygame.image.load(str(path)))

    def save(self, path: pathlib.Path) -> None:
        """Salva imagem como PNG sem perdas via pygame-ce criando diretorios pais."""
        path.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(self.to_surface(), str(path))
