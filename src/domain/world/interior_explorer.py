"""Colisao deslizante em grade de tiles para navegacao suave dentro de interiores."""

from __future__ import annotations

import math

from config.lighting import EXPLORER_TILES_PER_S
from config.world import PLACEHOLDER_RADIUS_PX, TILE_SIZE
from src.domain.world.interior_schema import InteriorMap


class InteriorExplorer:
    """Controla deslocamento do jogador dentro de um InteriorMap com colisao por eixo."""

    def __init__(
        self,
        room: InteriorMap,
        tile_size: int = TILE_SIZE,
        radius_ratio: float = PLACEHOLDER_RADIUS_PX / float(TILE_SIZE),
    ) -> None:
        """Posiciona o jogador na entrada interna da sala (norte do tapete de saida)."""
        self._room = room
        self._tile_size = float(tile_size)
        self.radius: float = self._tile_size * radius_ratio
        self.speed: float = self._tile_size * EXPLORER_TILES_PER_S
        self.x: float = (room.entry_spawn_tile[0] + 0.5) * self._tile_size
        self.y: float = (room.entry_spawn_tile[1] + 0.5) * self._tile_size

    @property
    def tile_coords(self) -> tuple[int, int]:
        """Retorna indice inteiro (tx, ty) do tile atualmente sob o jogador."""
        return (int(self.x // self._tile_size), int(self.y // self._tile_size))

    def move(self, ix: float, iy: float, dt: float) -> None:
        """Desloca o jogador na sala com subpassos anti-tunelamento e colisao deslizante."""
        mag = math.hypot(ix, iy)
        if mag <= 0.0 or dt <= 0.0:
            return
        dx, dy = (ix / mag) * self.speed * dt, (iy / mag) * self.speed * dt
        steps = max(1, int(math.ceil(max(abs(dx), abs(dy)) / max(1.0, self.radius * 0.5))))
        for _ in range(steps):
            self._step_once(dx / steps, dy / steps)

    def _step_once(self, step_x: float, step_y: float) -> None:
        """Resolve separadamente deslocamento em X e em Y para deslizar em mobilia."""
        if not self._hits_solid(self.x + step_x, self.y):
            self.x += step_x
        if not self._hits_solid(self.x, self.y + step_y):
            self.y += step_y

    def _hits_solid(self, cx: float, cy: float) -> bool:
        """Rejeita fora-dos-limites da sala e testa tiles de parede/mobilia solidos."""
        t = self._tile_size
        w, h = self._room.width, self._room.height
        if cx < self.radius or cy < self.radius or cx > w * t - self.radius or cy > h * t - self.radius:
            return True
        x0, x1 = max(0, int((cx - self.radius) // t)), min(w - 1, int((cx + self.radius) // t))
        y0, y1 = max(0, int((cy - self.radius) // t)), min(h - 1, int((cy + self.radius) // t))
        return self._scan_tiles(cx, cy, x0, x1, y0, y1)

    def _scan_tiles(self, cx: float, cy: float, x0: int, x1: int, y0: int, y1: int) -> bool:
        """Verifica intersecao exata circulo-quadrado apenas nos tiles vizinhos."""
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                if self._room.collision[ty][tx] != 0 and self._circle_hits_tile(cx, cy, tx, ty):
                    return True
        return False

    def _circle_hits_tile(self, cx: float, cy: float, tx: int, ty: int) -> bool:
        """Testa colisao exata entre o circulo de colisao do jogador e o tile (tx, ty)."""
        t = self._tile_size
        rx, ry = tx * t, ty * t
        nx = max(rx, min(cx, rx + t))
        ny = max(ry, min(cy, ry + t))
        return (cx - nx) ** 2 + (cy - ny) ** 2 < self.radius * self.radius
