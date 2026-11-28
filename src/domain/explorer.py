"""Entidade placeholder circular, blocos 3/4 com colisao e cena de teste escalavel."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.lighting import EXPLORER_SPEED_PX_S
from config.world import PLACEHOLDER_RADIUS_PX, TILE_SIZE
from src.domain.lighting_model import AmbientProfile, LightKind, LightSource, OccluderBox

OCCLUDER_CORE_THICKNESS_PX: int = max(4, (TILE_SIZE * 3) // 8)


@dataclass(frozen=True)
class SolidBlock:
    """Bloco 3/4 da cena de teste separando colisao, face frontal e oclusor de luz."""

    x: int
    y: int
    width: int
    height: int
    front_height: int
    roof_height: int

    def as_collision_box(self) -> OccluderBox:
        """Retorna a caixa solida completa usada para colisao do personagem.

        Returns:
            OccluderBox com a pegada de colisao do bloco.
        """
        return OccluderBox(self.x, self.y, self.width, self.height)

    def as_occluder(self) -> OccluderBox:
        """Retorna nucleo estrutural 3/4 que bloqueia luz sem escurecer a face sul.

        Returns:
            OccluderBox restrito a crista estrutural da base (nunca telhado).
        """
        core_h = min(self.height, OCCLUDER_CORE_THICKNESS_PX)
        return OccluderBox(self.x, self.y, self.width, core_h)


class ExplorerPlaceholder:
    """Circulo explorador provisorio com colisao deslizante em AABBs."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float = float(PLACEHOLDER_RADIUS_PX),
        speed: float = EXPLORER_SPEED_PX_S,
    ) -> None:
        """Inicializa posicao, raio e velocidade do placeholder circular.

        Args:
            x: Posicao horizontal inicial em pixels logicos.
            y: Posicao vertical inicial em pixels logicos.
            radius: Raio do circulo de colisao (padrao PLACEHOLDER_RADIUS_PX).
            speed: Velocidade maxima em pixels por segundo.
        """
        self.x = x
        self.y = y
        self.radius = radius
        self.speed = speed

    def move(
        self,
        input_x: float,
        input_y: float,
        dt: float,
        solids: Sequence[OccluderBox],
        bounds: tuple[int, int] = (LOGICAL_WIDTH, LOGICAL_HEIGHT),
    ) -> None:
        """Move o explorador com normalizacao diagonal e colisao por eixos separados.

        Args:
            input_x: Direcao horizontal em [-1, 1].
            input_y: Direcao vertical em [-1, 1].
            dt: Passo de tempo fixo em segundos.
            solids: Caixas solidas que bloqueiam movimento.
            bounds: Limites (largura, altura) da arena logica.
        """
        vx, vy = self._normalized_velocity(input_x, input_y)
        self.x = self._resolve_axis_x(self.x + vx * dt, solids, bounds[0])
        self.y = self._resolve_axis_y(self.y + vy * dt, solids, bounds[1])

    def _normalized_velocity(self, ix: float, iy: float) -> tuple[float, float]:
        """Normaliza vetor de direcao para evitar velocidade extra na diagonal.

        Args:
            ix: Entrada horizontal.
            iy: Entrada vertical.

        Returns:
            Velocidade (vx, vy) em pixels por segundo.
        """
        mag = math.hypot(ix, iy)
        if mag <= 0.0:
            return (0.0, 0.0)
        return ((ix / mag) * self.speed, (iy / mag) * self.speed)

    def _resolve_axis_x(
        self,
        candidate_x: float,
        solids: Sequence[OccluderBox],
        world_w: int,
    ) -> float:
        """Resolve deslocamento horizontal sem invadir blocos nem sair da tela.

        Args:
            candidate_x: Nova posicao X proposta.
            solids: Obstaculos AABB.
            world_w: Largura do mundo.

        Returns:
            Posicao X valida apos colisao.
        """
        clamped = max(self.radius, min(float(world_w) - self.radius, candidate_x))
        for box in solids:
            if self._circle_hits_box(clamped, self.y, box):
                return self.x
        return clamped

    def _resolve_axis_y(
        self,
        candidate_y: float,
        solids: Sequence[OccluderBox],
        world_h: int,
    ) -> float:
        """Resolve deslocamento vertical sem invadir blocos nem sair da tela.

        Args:
            candidate_y: Nova posicao Y proposta.
            solids: Obstaculos AABB.
            world_h: Altura do mundo.

        Returns:
            Posicao Y valida apos colisao.
        """
        clamped = max(self.radius, min(float(world_h) - self.radius, candidate_y))
        for box in solids:
            if self._circle_hits_box(self.x, clamped, box):
                return self.y
        return clamped

    def _circle_hits_box(self, cx: float, cy: float, box: OccluderBox) -> bool:
        """Testa intersecao exata entre circulo e retangulo alinhado aos eixos.

        Args:
            cx: Centro X do circulo.
            cy: Centro Y do circulo.
            box: Caixa solida AABB.

        Returns:
            True se houver sobreposicao.
        """
        near_x = max(float(box.x), min(cx, float(box.x + box.width)))
        near_y = max(float(box.y), min(cy, float(box.y + box.height)))
        dx = cx - near_x
        dy = cy - near_y
        return (dx * dx + dy * dy) < (self.radius * self.radius)


class LightingSandboxScene:
    """Cena de teste 3/4 escalavel via config/: blocos 3/4, placeholder e 3 (ou 8) luzes."""

    def __init__(self, stress_lights: bool = False) -> None:
        """Constroi patio de teste proporcional a LOGICAL_WIDTH x LOGICAL_HEIGHT.

        Args:
            stress_lights: Se True, inicia com 8 luzes para estressar o limite maximo.
        """
        self.ambient = AmbientProfile()
        self.blocks = self._build_blocks()
        self.collision_boxes = tuple(b.as_collision_box() for b in self.blocks)
        self.occluders = tuple(b.as_occluder() for b in self.blocks)
        self.occluder_version: int = 1
        self.explorer = ExplorerPlaceholder(x=LOGICAL_WIDTH * 0.5, y=LOGICAL_HEIGHT * 0.72)
        self.player_light = self._build_player_light()
        self.static_lights = self._build_static_lights()
        self.stress_lights = stress_lights
        self.elapsed_s: float = 0.0

    def _build_player_light(self) -> LightSource:
        """Cria lanterna principal proporcional a resolucao logica acompanhando o explorador.

        Returns:
            LightSource da lanterna do jogador.
        """
        return LightSource(
            "player_lantern", self.explorer.x, self.explorer.y, float(LOGICAL_WIDTH) * 0.31,
            (1.0, 0.86, 0.56), 1.25, LightKind.LANTERN, 0.04, 8.5, 0.0,
        )

    def active_world_lights(self) -> tuple[LightSource, ...]:
        """Retorna 3 luzes no modo padrao ou 8 luzes no modo de estresse.

        Returns:
            Tupla contendo a lanterna do jogador e lampioes estaticos.
        """
        count = 7 if self.stress_lights else 2
        return (self.player_light, *self.static_lights[:count])

    def update(self, input_x: float, input_y: float, dt: float) -> None:
        """Avanca fisica do placeholder e sincroniza a lanterna com sua posicao.

        Args:
            input_x: Direcao horizontal em [-1, 1].
            input_y: Direcao vertical em [-1, 1].
            dt: Passo fixo em segundos.
        """
        self.elapsed_s += dt
        self.explorer.move(input_x, input_y, dt, self.collision_boxes)
        self.player_light.x = self.explorer.x
        self.player_light.y = self.explorer.y

    def toggle_stress_lights(self) -> bool:
        """Alterna entre 3 luzes (padrao) e 8 luzes (estresse GPU).

        Returns:
            Novo estado de stress_lights.
        """
        self.stress_lights = not self.stress_lights
        return self.stress_lights

    def _build_blocks(self) -> tuple[SolidBlock, ...]:
        """Define cinco blocos 3/4 proporcionais a LOGICAL_WIDTH, LOGICAL_HEIGHT e TILE_SIZE.

        Returns:
            Tupla de SolidBlock no patio logico atual.
        """
        w, h, t = LOGICAL_WIDTH, LOGICAL_HEIGHT, TILE_SIZE
        big_w, big_h, big_r = int(t * 2.5), int(t * 1.1), int(t * 0.9)
        sm_w, sm_h, sm_r = int(t * 1.6), int(t * 0.9), int(t * 0.7)
        return (
            SolidBlock(int(w * 0.16), int(h * 0.38), big_w, big_h, big_h, big_r),
            SolidBlock(int(w * 0.84) - big_w, int(h * 0.38), big_w, big_h, big_h, big_r),
            SolidBlock((w - big_w) // 2, int(h * 0.27), big_w, int(t * 1.2), int(t * 1.2), t),
            SolidBlock(int(w * 0.29), int(h * 0.68), sm_w, sm_h, sm_h, sm_r),
            SolidBlock(int(w * 0.71) - sm_w, int(h * 0.68), sm_w, sm_h, sm_h, sm_r),
        )

    def _build_static_lights(self) -> tuple[LightSource, ...]:
        """Cria 2 lampioes principais + 5 fontes extras escaladas pela resolucao logica.

        Returns:
            Tupla com 7 fontes estaticas com leve oscilacao de chama.
        """
        w, h = float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT)
        return (
            LightSource("lamp_west", w * 0.11, h * 0.55, w * 0.32, (1.0, 0.68, 0.32), 1.15, LightKind.LANTERN, 0.05, 6.2, 0.4),
            LightSource("lamp_east", w * 0.89, h * 0.55, w * 0.32, (1.0, 0.68, 0.32), 1.15, LightKind.LANTERN, 0.05, 6.8, 2.1),
            LightSource("moon_shrine", w * 0.50, h * 0.14, w * 0.28, (0.58, 0.78, 1.0), 0.95, LightKind.POINT, 0.0, 0.0, 0.0),
            LightSource("candle_nw", w * 0.12, h * 0.19, w * 0.23, (1.0, 0.58, 0.24), 0.90, LightKind.CANDLE, 0.07, 9.1, 1.0),
            LightSource("candle_ne", w * 0.88, h * 0.19, w * 0.23, (1.0, 0.58, 0.24), 0.90, LightKind.CANDLE, 0.07, 8.7, 3.0),
            LightSource("hearth_sw", w * 0.14, h * 0.87, w * 0.25, (1.0, 0.48, 0.18), 0.95, LightKind.HEARTH, 0.08, 7.4, 4.2),
            LightSource("hearth_se", w * 0.86, h * 0.87, w * 0.25, (1.0, 0.48, 0.18), 0.95, LightKind.HEARTH, 0.08, 7.9, 5.1),
        )
