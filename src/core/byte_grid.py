"""Grade 2D uint8 e empacotamento float32 em Python puro (stdlib, sem NumPy)."""

from __future__ import annotations

from array import array
from typing import Sequence

_BIN_TABLE_255: bytes = bytes([0] + [255] * 255)


def float32_bytes(values: Sequence[float]) -> bytes:
    """Empacota sequencia de floats em buffer binario IEEE-754 float32 para OpenGL."""
    return array("f", values).tobytes()


class ByteGrid:
    """Matriz 2D uint8 (H x W) sobre bytearray com operacoes rapidas em fatias."""

    def __init__(self, width: int, height: int, fill: int = 0, data: bytearray | None = None) -> None:
        """Inicializa grade de bytes (height x width) preenchida com valor [0, 255]."""
        self.width, self.height = int(width), int(height)
        self._data = data if data is not None else bytearray([fill & 0xFF]) * (self.width * self.height)

    @property
    def shape(self) -> tuple[int, int]:
        """Retorna tupla canonica (altura, largura) da grade."""
        return (self.height, self.width)

    @property
    def raw(self) -> bytearray:
        """Expoe buffer linear row-major (topo para base)."""
        return self._data

    def get(self, x: int, y: int) -> int:
        """Le byte uint8 na coordenada (x, y)."""
        return self._data[y * self.width + x]

    def __getitem__(self, pos: tuple[int, int]) -> int:
        """Permite leitura direta grid[y, x] compativel com indexacao (linha, coluna)."""
        return self._data[pos[0] * self.width + pos[1]]

    def set(self, x: int, y: int, value: int) -> None:
        """Escreve byte uint8 na coordenada (x, y)."""
        self._data[y * self.width + x] = value & 0xFF

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, value: int) -> None:
        """Preenche retangulo [x0:x1, y0:y1) usando atribuicao de fatia em C."""
        span = max(0, x1 - x0)
        if span <= 0 or y1 <= y0:
            return
        chunk = bytes([value & 0xFF]) * span
        w = self.width
        for y in range(y0, y1):
            base = y * w + x0
            self._data[base : base + span] = chunk

    def binarize(self, solid_value: int = 255) -> ByteGrid:
        """Converte qualquer byte > 0 para solid_value mantendo 0 inalterado."""
        table = _BIN_TABLE_255 if solid_value == 255 else bytes([0] + [solid_value & 0xFF] * 255)
        return ByteGrid(self.width, self.height, data=bytearray(self._data.translate(table)))

    def to_gl_bytes_flipped(self) -> bytes:
        """Retorna bytes invertidos verticalmente (linha 0 do mundo = v_uv 1.0 OpenGL)."""
        w, raw = self.width, self._data
        return b"".join(bytes(raw[y * w : (y + 1) * w]) for y in range(self.height - 1, -1, -1))

    def unique_values(self) -> set[int]:
        """Retorna conjunto de valores distintos presentes na grade."""
        return set(self._data)

    def max_value(self) -> int:
        """Retorna o maior byte uint8 presente na grade (0 se vazia)."""
        return max(self._data) if self._data else 0

    @classmethod
    def from_binary_rows(cls, rows: Sequence[Sequence[int]], scale: int = 1, solid: int = 255) -> ByteGrid:
        """Converte matriz 2D de inteiros em ByteGrid binario ampliado por fator inteiro."""
        h, w = len(rows), len(rows[0]) if rows else 0
        out = bytearray()
        for row in rows:
            expanded = b"".join((bytes([solid]) if cell > 0 else b"\x00") * scale for cell in row)
            out.extend(expanded * scale)
        return cls(w * scale, h * scale, data=out)
