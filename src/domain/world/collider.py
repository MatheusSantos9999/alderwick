"""Colisao deslizante em grade de tiles e camera suavizada para exploracao da cidade."""

from __future__ import annotations

import math

from config.lighting import EXPLORER_TILES_PER_S
from config.world import PLACEHOLDER_RADIUS_PX, TILE_SIZE
from src.domain.world.schema import CityMap


class CityExplorer:
    """Placeholder circular que percorre um CityMap com colisao O(1) na grade de tiles."""

    def __init__(
        self,
        city: CityMap,
        tile_size: int = TILE_SIZE,
        radius_ratio: float = PLACEHOLDER_RADIUS_PX / float(TILE_SIZE),
    ) -> None:
        """Posiciona o explorador no centro do tile de spawn do mapa carregado.

        Args:
            city: Mapa deterministico carregado.
            tile_size: Tamanho logico do tile em pixels vindo de config/.
            radius_ratio: Raio proporcional ao tile (padrao 24/64 = 0.375).
        """
        self._city = city
        self._tile_size = float(tile_size)
        self.radius: float = self._tile_size * radius_ratio
        self.speed: float = self._tile_size * EXPLORER_TILES_PER_S
        self.x: float = (city.spawn[0] + 0.5) * self._tile_size
        self.y: float = (city.spawn[1] + 0.5) * self._tile_size

    @property
    def tile_coords(self) -> tuple[int, int]:
        """Retorna indice inteiro (tx, ty) do tile atualmente sob o jogador."""
        return (int(self.x // self._tile_size), int(self.y // self._tile_size))

    def move(self, ix: float, iy: float, dt: float) -> None:
        """Desloca o explorador com subpassos anti-tunelamento e colisao por eixo.

        Args:
            ix: Entrada horizontal em [-1, 1].
            iy: Entrada vertical em [-1, 1].
            dt: Passo de tempo em segundos.
        """
        mag = math.hypot(ix, iy)
        if mag <= 0.0 or dt <= 0.0:
            return
        dx, dy = (ix / mag) * self.speed * dt, (iy / mag) * self.speed * dt
        steps = max(1, int(math.ceil(max(abs(dx), abs(dy)) / max(1.0, self.radius * 0.5))))
        for _ in range(steps):
            self._step_once(dx / steps, dy / steps)

    def _step_once(self, step_x: float, step_y: float) -> None:
        """Executa um subpasso atomico resolvendo X e Y separadamente."""
        if not self._hits_solid(self.x + step_x, self.y):
            self.x += step_x
        if not self._hits_solid(self.x, self.y + step_y):
            self.y += step_y

    def _hits_solid(self, cx: float, cy: float) -> bool:
        """Rejeita fora-dos-limites do mundo e testa tiles solidos vizinhos."""
        t = self._tile_size
        w, h = self._city.params.width, self._city.params.height
        if cx < self.radius or cy < self.radius or cx > w * t - self.radius or cy > h * t - self.radius:
            return True
        x0, x1 = max(0, int((cx - self.radius) // t)), min(w - 1, int((cx + self.radius) // t))
        y0, y1 = max(0, int((cy - self.radius) // t)), min(h - 1, int((cy + self.radius) // t))
        return self._scan_tiles(cx, cy, x0, x1, y0, y1)

    def _scan_tiles(self, cx: float, cy: float, x0: int, x1: int, y0: int, y1: int) -> bool:
        """Itera faixa compacta de tiles ao redor testando intersecao exata."""
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                if self._city.collision[ty][tx] != 0 and self._circle_hits_tile(cx, cy, tx, ty):
                    return True
        return False

    def _circle_hits_tile(self, cx: float, cy: float, tx: int, ty: int) -> bool:
        """Testa colisao exata entre o circulo do jogador e o quadrado do tile (tx, ty)."""
        t = self._tile_size
        rx, ry = tx * t, ty * t
        nx = max(rx, min(cx, rx + t))
        ny = max(ry, min(cy, ry + t))
        return (cx - nx) ** 2 + (cy - ny) ** 2 < self.radius * self.radius


def compute_clamped_camera(
    target_x: float,
    target_y: float,
    view_w: float,
    view_h: float,
    world_w: float,
    world_h: float,
) -> tuple[float, float]:
    """Centraliza camera no jogador mantendo limites validos do mapa aberto.

    Args:
        target_x: Coordenada X alvo em pixels de mundo.
        target_y: Coordenada Y alvo em pixels de mundo.
        view_w: Largura visivel da camera em pixels de mundo.
        view_h: Altura visivel da camera em pixels de mundo.
        world_w: Largura total do mundo em pixels.
        world_h: Altura total do mundo em pixels.

    Returns:
        Origem (cam_x, cam_y) limitada ao retangulo do mundo.
    """
    cam_x = max(0.0, min(max(0.0, world_w - view_w), target_x - view_w * 0.5))
    cam_y = max(0.0, min(max(0.0, world_h - view_h), target_y - view_h * 0.5))
    return (cam_x, cam_y)
