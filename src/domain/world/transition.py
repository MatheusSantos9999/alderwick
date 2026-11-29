"""Maquina de estado de fade suave e helpers de proximidade/ambiente para interiores."""

from __future__ import annotations

import math
from dataclasses import dataclass

from config.interiors import DOOR_INTERACT_RADIUS_TILES, EXIT_INTERACT_RADIUS_TILES, INTERIOR_FADE_DURATION_S
from config.world import TILE_SIZE
from src.domain.time.ambient import AmbientState, ambient_at
from src.domain.time.clock import GameClock
from src.domain.world.interior_schema import InteriorMap
from src.domain.world.schema import BuildingSpec, CityMap


@dataclass(frozen=True)
class TransitionTarget:
    """Alvo atomico executado no ponto medio (tela 100% preta) de um fade."""

    mode: str
    building_id: str


class SceneFadeTransition:
    """Controla transicao IDLE -> FADING_OUT -> troca atomica -> FADING_IN -> IDLE."""

    def __init__(self, duration_s: float = INTERIOR_FADE_DURATION_S) -> None:
        """Inicializa maquina de fade usando tempo real (independente de FPS)."""
        self._duration = max(0.05, float(duration_s))
        self._phase: str = "IDLE"
        self._progress: float = 0.0
        self._pending: TransitionTarget | None = None

    @property
    def phase(self) -> str:
        """Retorna fase atual da transicao ('IDLE', 'FADING_OUT' ou 'FADING_IN')."""
        return self._phase

    @property
    def active(self) -> bool:
        """Retorna True enquanto a transicao bloqueia nova entrada/movimento."""
        return self._phase != "IDLE"

    @property
    def alpha(self) -> float:
        """Retorna opacidade preta atual em [0.0, 1.0] para composicao na GPU/CPU."""
        if self._phase == "FADING_OUT":
            return min(1.0, max(0.0, self._progress))
        if self._phase == "FADING_IN":
            return min(1.0, max(0.0, 1.0 - self._progress))
        return 0.0

    def start(self, target: TransitionTarget) -> bool:
        """Inicia fade de saida para o alvo se nenhuma transicao estiver em curso."""
        if self._phase != "IDLE":
            return False
        self._phase, self._progress, self._pending = "FADING_OUT", 0.0, target
        return True

    def update(self, raw_dt: float) -> TransitionTarget | None:
        """Avanca fade pelo tempo real e devolve alvo no instante exato de tela preta."""
        if self._phase == "IDLE" or raw_dt <= 0.0:
            return None
        self._progress += raw_dt / self._duration
        if self._phase == "FADING_OUT" and self._progress >= 1.0:
            return self._finish_fade_out()
        if self._phase == "FADING_IN" and self._progress >= 1.0:
            self._phase, self._progress = "IDLE", 0.0
        return None

    def _finish_fade_out(self) -> TransitionTarget | None:
        """Alterna para FADING_IN e devolve o alvo pendente para troca de cena."""
        target = self._pending
        self._phase, self._progress, self._pending = "FADING_IN", 0.0, None
        return target


def find_nearby_door(
    city: CityMap,
    player_x: float,
    player_y: float,
    tile_size: float = float(TILE_SIZE),
    radius_tiles: float = DOOR_INTERACT_RADIUS_TILES,
) -> BuildingSpec | None:
    """Retorna o BuildingSpec cuja porta esta mais proxima dentro do raio de interacao."""
    ptx, pty = player_x / tile_size, player_y / tile_size
    best: BuildingSpec | None = None
    best_dist = radius_tiles + 1e-6
    for bldg in city.buildings:
        d = _door_distance_tiles(bldg, ptx, pty)
        if d < best_dist:
            best, best_dist = bldg, d
    return best


def _door_distance_tiles(bldg: BuildingSpec, ptx: float, pty: float) -> float:
    """Calcula menor distancia em tiles do jogador ate a soleira ou porta do edificio."""
    d_out = math.hypot(ptx - (bldg.door_outside_tile[0] + 0.5), pty - (bldg.door_outside_tile[1] + 0.5))
    d_door = math.hypot(ptx - (bldg.door_tile[0] + 0.5), pty - (bldg.door_tile[1] + 0.5))
    return min(d_out, d_door)


def is_near_interior_exit(
    room: InteriorMap,
    player_x: float,
    player_y: float,
    tile_size: float = float(TILE_SIZE),
    radius_tiles: float = EXIT_INTERACT_RADIUS_TILES,
) -> bool:
    """Retorna True quando o jogador esta sobre ou adjacente ao tapete de saida."""
    ptx, pty = player_x / tile_size, player_y / tile_size
    dist = math.hypot(ptx - (room.exit_tile[0] + 0.5), pty - (room.exit_tile[1] + 0.5))
    return dist <= radius_tiles


def compute_interior_ambient(room: InteriorMap, clock: GameClock) -> AmbientState:
    """Calcula ambiente interno aconchegante modulando janelas conforme a luz do dia."""
    ext_i = ambient_at(clock).intensity
    day_t = min(1.0, max(0.0, (ext_i - 0.35) / 0.65))
    rgb = tuple(room.ambient_night_rgb[i] + (room.ambient_day_rgb[i] - room.ambient_night_rgb[i]) * day_t for i in range(3))
    return AmbientState((rgb[0], rgb[1], rgb[2]), 1.0, 1.0)


def compute_interior_camera(
    target_x: float,
    target_y: float,
    view_w: float,
    view_h: float,
    room_w: float,
    room_h: float,
) -> tuple[float, float]:
    """Centraliza salas pequenas abaixo da faixa HUD ou enquadra saloes grandes."""
    cam_x = (room_w - view_w) * 0.5 if room_w <= view_w else max(0.0, min(room_w - view_w, target_x - view_w * 0.5))
    if room_h <= view_h:
        cam_y = (room_h - view_h) * 0.5 - 12.0
    else:
        cam_y = max(-16.0, min(room_h - view_h, target_y - view_h * 0.5))
    return (cam_x, cam_y)
