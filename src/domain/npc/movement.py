"""Controlador de movimentacao continua, patrulhas e passeios A* para cidadaos."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from src.core.rng import DeterministicRNG
from src.domain.npc.pathfinding import CollisionGrid, TilePos, find_grid_path, is_walkable_tile

ACTIVITY_ROAM_RADIUS: dict[str, int] = {
    "PATROL_GATE": 6,
    "PLAY_PLAZA": 7,
    "STROLL_TOWN": 8,
    "SHOP_ERRANDS": 6,
    "WASH_LINEN": 3,
    "MARKET_SELL": 2,
    "PLAY_LUTE": 4,
    "FISH_CANAL": 2,
    "TELL_TALES": 3,
    "REST_BENCH": 3,
    "IDLE": 4,
}
ARCHETYPE_SPEED_TILES_S: dict[str, float] = {
    "child": 2.15,
    "hunter": 1.85,
    "guard_south": 1.65,
    "guard_north": 1.65,
    "guard_east": 1.65,
    "guard_west": 1.65,
    "guard_captain": 1.65,
    "elder": 1.15,
    "scholar": 1.25,
}
DEFAULT_WALK_SPEED: float = 1.50
INDOOR_WALK_SPEED: float = 1.15


@dataclass
class CitizenMotion:
    """Estado de movimento continuo de um cidadao (posicao em tiles e fila de passos A*)."""

    anchor_tile: TilePos
    x: float
    y: float
    speed: float
    wait_s: float = 0.0
    path: list[TilePos] = field(default_factory=list)

    @property
    def current_tile(self) -> TilePos:
        """Retorna tile inteiro atual onde os pes do cidadao se encontram."""
        return (int(self.x), int(self.y))

    def snap_to(self, tile: TilePos, wait_s: float = 0.0) -> None:
        """Teleporta imediatamente para o centro do tile informado limpando o trajeto."""
        self.anchor_tile = tile
        self.x, self.y = tile[0] + 0.5, tile[1] + 0.5
        self.path.clear()
        self.wait_s = wait_s


def speed_for_archetype(archetype: str) -> float:
    """Retorna velocidade natural de caminhada (tiles/s) conforme perfil do cidadao."""
    return ARCHETYPE_SPEED_TILES_S.get(archetype, DEFAULT_WALK_SPEED)


def advance_walker(motion: CitizenMotion, dt: float) -> bool:
    """Move o cidadao suavemente ao longo do caminho A* retornando True se moveu."""
    if dt <= 0.0 or not motion.path:
        return False
    tx, ty = motion.path[0]
    gx, gy = tx + 0.5, ty + 0.5
    dx, dy = gx - motion.x, gy - motion.y
    dist = math.hypot(dx, dy)
    step = motion.speed * dt
    return _apply_walk_step(motion, gx, gy, dx, dy, dist, step)


def _apply_walk_step(
    motion: CitizenMotion,
    gx: float,
    gy: float,
    dx: float,
    dy: float,
    dist: float,
    step: float,
) -> bool:
    """Aplica deslocamento linear ate o proximo waypoint sem ultrapassar o destino."""
    if dist <= step or dist < 1e-6:
        motion.x, motion.y = gx, gy
        motion.path.pop(0)
        return True
    motion.x += (dx / dist) * step
    motion.y += (dy / dist) * step
    return True


def pick_roam_target(
    grid: CollisionGrid,
    anchor: TilePos,
    radius: int,
    blocked: set[TilePos],
    rng: DeterministicRNG,
) -> TilePos | None:
    """Escolhe destino caminhavel deterministico proximo a ancora evitando bloqueios."""
    if radius <= 0:
        return None
    for _ in range(14):
        cand = (anchor[0] + rng.randint(-radius, radius), anchor[1] + rng.randint(-radius, radius))
        if cand != anchor and cand not in blocked and is_walkable_tile(grid, cand[0], cand[1]):
            return cand
    return None


def plan_next_stroll(
    grid: CollisionGrid,
    motion: CitizenMotion,
    radius: int,
    blocked: set[TilePos],
    rng: DeterministicRNG,
    pause_range: tuple[float, float],
) -> None:
    """Agenda nova caminhada A* quando o tempo de pausa termina (ou volta a ancora)."""
    start = motion.current_tile
    goal = pick_roam_target(grid, motion.anchor_tile, radius, blocked, rng)
    target = goal if goal is not None else motion.anchor_tile
    path = find_grid_path(grid, start, target, max_nodes=800)
    if path:
        motion.path = list(path)
    lo, hi = int(round(pause_range[0] * 10)), int(round(pause_range[1] * 10))
    motion.wait_s = rng.randint(lo, max(lo, hi)) / 10.0


def update_single_motion(
    grid: CollisionGrid,
    motion: CitizenMotion,
    dt: float,
    radius: int,
    blocked: set[TilePos],
    rng: DeterministicRNG,
    pause_range: tuple[float, float] = (1.2, 3.8),
) -> None:
    """Atualiza passo continuo ou dispara nova patrulha/passeio apos breve pausa."""
    if motion.path:
        advance_walker(motion, dt)
        return
    motion.wait_s -= dt
    if motion.wait_s <= 0.0 and radius > 0:
        plan_next_stroll(grid, motion, radius, blocked, rng, pause_range)
