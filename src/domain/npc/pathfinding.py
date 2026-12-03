"""Pathfinding A* deterministico em grade 2D (4-conectado) para cidade e interiores."""

from __future__ import annotations

import heapq

TilePos = tuple[int, int]
CollisionGrid = tuple[tuple[int, ...], ...]
CARDINAL_DIRS: tuple[TilePos, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))


def is_walkable_tile(grid: CollisionGrid, x: int, y: int) -> bool:
    """Retorna True se (x, y) estiver dentro dos limites da grade e livre de colisao."""
    return 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] == 0


def _manhattan(a: TilePos, b: TilePos) -> int:
    """Calcula heuristica admissivel de distancia de Manhattan entre dois tiles."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _reconstruct_path(came_from: dict[TilePos, TilePos], goal: TilePos) -> tuple[TilePos, ...]:
    """Reconstroi sequencia ordenada de passos (excluindo origem) ate o destino."""
    steps: list[TilePos] = []
    cur = goal
    while cur in came_from:
        steps.append(cur)
        cur = came_from[cur]
    steps.reverse()
    return tuple(steps)


def _expand_astar_step(
    grid: CollisionGrid,
    cur: TilePos,
    goal: TilePos,
    g_score: dict[TilePos, int],
    came_from: dict[TilePos, TilePos],
    open_heap: list[tuple[int, int, TilePos]],
) -> None:
    """Expande os 4 vizinhos ortogonais caminhaveis atualizando scores e fila A*."""
    next_g = g_score[cur] + 1
    for dx, dy in CARDINAL_DIRS:
        nxt = (cur[0] + dx, cur[1] + dy)
        if is_walkable_tile(grid, nxt[0], nxt[1]) and next_g < g_score.get(nxt, 1_000_000):
            came_from[nxt] = cur
            g_score[nxt] = next_g
            heapq.heappush(open_heap, (next_g + _manhattan(nxt, goal), next_g, nxt))


def _nearest_walkable(grid: CollisionGrid, target: TilePos) -> TilePos | None:
    """Busca vizinho livre mais proximo caso o destino caia sobre uma borda solida."""
    if is_walkable_tile(grid, target[0], target[1]):
        return target
    for radius in range(1, 4):
        hit = _ring_walkable(grid, target, radius)
        if hit is not None:
            return hit
    return None


def _ring_walkable(grid: CollisionGrid, center: TilePos, radius: int) -> TilePos | None:
    """Verifica anel quadrado de raio fixo ao redor de center retornando primeiro tile livre."""
    cx, cy = center
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if max(abs(dx), abs(dy)) == radius and is_walkable_tile(grid, cx + dx, cy + dy):
                return (cx + dx, cy + dy)
    return None


def find_grid_path(
    grid: CollisionGrid,
    start: TilePos,
    goal: TilePos,
    max_nodes: int = 2400,
) -> tuple[TilePos, ...]:
    """Executa busca A* deterministica em grade de colisao respeitando limite de nos."""
    safe_goal = _nearest_walkable(grid, goal)
    if safe_goal is None or start == safe_goal or not is_walkable_tile(grid, start[0], start[1]):
        return ()
    return _run_astar_loop(grid, start, safe_goal, max_nodes)


def _run_astar_loop(
    grid: CollisionGrid,
    start: TilePos,
    goal: TilePos,
    max_nodes: int,
) -> tuple[TilePos, ...]:
    """Laco principal do algoritmo A* retornando o caminho encontrado ou tupla vazia."""
    open_heap: list[tuple[int, int, TilePos]] = [(_manhattan(start, goal), 0, start)]
    came_from: dict[TilePos, TilePos] = {}
    g_score, closed = {start: 0}, set()
    while open_heap and len(closed) < max_nodes:
        cur = heapq.heappop(open_heap)[2]
        if cur == goal:
            return _reconstruct_path(came_from, goal)
        _visit_astar_node(grid, cur, goal, g_score, came_from, closed, open_heap)
    return ()


def _visit_astar_node(
    grid: CollisionGrid,
    cur: TilePos,
    goal: TilePos,
    g_score: dict[TilePos, int],
    came_from: dict[TilePos, TilePos],
    closed: set[TilePos],
    open_heap: list[tuple[int, int, TilePos]],
) -> None:
    """Marca no como fechado e expande seus vizinhos caso ainda nao visitado."""
    if cur in closed:
        return
    closed.add(cur)
    _expand_astar_step(grid, cur, goal, g_score, came_from, open_heap)


class GridAStarPathfinder:
    """Implementacao A* do protocolo Pathfinder para navegacao real de NPCs."""

    def __init__(self, collision: CollisionGrid, max_nodes: int = 2400) -> None:
        """Armazena grade de colisao do mapa e teto de nos por consulta A*."""
        self._collision = collision
        self._max_nodes = max_nodes

    def compute_path(self, start: TilePos, goal: TilePos) -> tuple[TilePos, ...]:
        """Calcula caminho passo a passo entre start e goal (fallback para destino)."""
        path = find_grid_path(self._collision, start, goal, self._max_nodes)
        return path if path else (goal,)
