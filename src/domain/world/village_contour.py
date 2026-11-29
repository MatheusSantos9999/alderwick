"""Contorno habitavel irregular (128x128), muralha escalonada, rio/lavadouro e portoes."""

from __future__ import annotations

from dataclasses import dataclass

from config.city import CITY_HEIGHT_TILES, CITY_WIDTH_TILES, DistrictId
from src.core.rng import DeterministicRNG
from src.domain.world.macro_gen import CityGrid
from src.domain.world.manifest import TileId
from src.domain.world.schema import PublicPoi, Rect, TriggerSpec

NS_VILLAGE_CONTOUR: int = 7001
WALL_BAND_RADIUS: int = 2
GATE_OPENING_WIDTH: int = 5


@dataclass(frozen=True)
class ContourGate:
    """Portao real posicionado sobre o segmento da muralha irregular."""

    gate_id: str
    label: str
    district: str
    wall_tiles: tuple[tuple[int, int], ...]
    trigger_tile: tuple[int, int]
    interior_entry: tuple[int, int]
    post_tile: tuple[int, int]


@dataclass(frozen=True)
class VillageContour:
    """Mascara irregular da vila, anel de muralha, interior livre e 4 portoes reais."""

    width: int
    height: int
    inside: tuple[tuple[bool, ...], ...]
    wall_ring: tuple[tuple[bool, ...], ...]
    habitable: tuple[tuple[bool, ...], ...]
    gates: tuple[ContourGate, ...]
    spawn_tile: tuple[int, int]

    def gate_tile_set(self) -> set[tuple[int, int]]:
        """Retorna conjunto de todos os tiles de abertura dos 4 portoes."""
        return {xy for g in self.gates for xy in g.wall_tiles}


def build_village_contour(seed: int) -> VillageContour:
    """Constroi contorno irregular guiado pelo Lavadouro/margem SW e bastioes da muralha.

    Args:
        seed: Semente deterministica 64-bit.

    Returns:
        VillageContour fechado com muralha de 2 tiles e 4 portoes reais.
    """
    rng = DeterministicRNG(seed).fork(NS_VILLAGE_CONTOUR, 0)
    w, h = CITY_WIDTH_TILES, CITY_HEIGHT_TILES
    inside = _build_irregular_inside_mask(w, h, rng)
    wall_ring = _compute_wall_ring(inside, w, h)
    habitable = tuple(tuple(inside[y][x] and not wall_ring[y][x] for x in range(w)) for y in range(h))
    gates = _place_contour_gates(wall_ring, w, h, rng)
    south = next(g for g in gates if g.label == "south")
    return VillageContour(w, h, inside, wall_ring, habitable, gates, south.interior_entry)


def apply_contour_to_grid(grid: CityGrid, contour: VillageContour, rng: DeterministicRNG) -> None:
    """Aplica paisagem externa, muralha irregular fechada, portoes e estradas de acesso."""
    gate_tiles = contour.gate_tile_set()
    for y in range(contour.height):
        for x in range(contour.width):
            if contour.wall_ring[y][x] and (x, y) not in gate_tiles:
                grid.structure[y][x] = int(TileId.WALL_PERIMETER)
                grid.collision[y][x], grid.occluders[y][x] = 1, 1
    _carve_gate_approaches(grid, contour)
    _plant_exterior_countryside(grid, contour, rng)


def _build_irregular_inside_mask(w: int, h: int, rng: DeterministicRNG) -> tuple[tuple[bool, ...], ...]:
    """Combina lobos arquitetonicos e recuo da margem sudoeste do Lavadouro."""
    j = [rng.randint(-2, 2) for _ in range(6)]
    lobes = (
        Rect(18 + j[0], 24 + j[1], 90 + j[2], 76), Rect(48, 96, 30, 16 + (j[3] // 2)),
        Rect(32 + j[4], 14, 62, 16), Rect(98, 42 + j[5], 17, 44), Rect(22, 74, 30, 26),
    )
    rows = [[any(r.contains(x, y) for r in lobes) for x in range(w)] for y in range(h)]
    _carve_southwest_river_bend(rows, w, h)
    return tuple(tuple(row) for row in rows)


def _carve_southwest_river_bend(rows: list[list[bool]], w: int, h: int) -> None:
    """Recua a borda sudoeste para acomodar a curva do corrego e a margem externa."""
    for y in range(72, h):
        for x in range(0, min(w, 22)):
            rows[y][x] = False
    for y in range(98, h):
        for x in range(0, min(w, 46)):
            rows[y][x] = False


def _compute_wall_ring(inside: tuple[tuple[bool, ...], ...], w: int, h: int) -> tuple[tuple[bool, ...], ...]:
    """Marca anel fechado de 2 tiles de espessura ao longo de toda a fronteira irregular."""
    ring = [[False] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if inside[y][x] and _touches_exterior(inside, x, y, w, h):
                ring[y][x] = True
    return tuple(tuple(row) for row in ring)


def _touches_exterior(inside: tuple[tuple[bool, ...], ...], x: int, y: int, w: int, h: int) -> bool:
    """Retorna True se o tile esta a distancia de Chebyshev <= 2 de algum tile externo."""
    for dy in range(-WALL_BAND_RADIUS, WALL_BAND_RADIUS + 1):
        for dx in range(-WALL_BAND_RADIUS, WALL_BAND_RADIUS + 1):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h) or not inside[ny][nx]:
                return True
    return False


def _place_contour_gates(wall_ring: tuple[tuple[bool, ...], ...], w: int, h: int, rng: DeterministicRNG) -> tuple[ContourGate, ...]:
    """Encontra intersecoes reais da muralha irregular para os 4 portoes cardeais."""
    north_x = 65 + rng.randint(-1, 1)
    return (
        _make_v_gate("south", DistrictId.SOUTH, 63, 1, wall_ring, h),
        _make_v_gate("north", DistrictId.NORTH, north_x, -1, wall_ring, h),
        _make_h_gate("west", DistrictId.WEST, 56, -1, wall_ring, w),
        _make_h_gate("east", DistrictId.EAST, 60, 1, wall_ring, w),
    )


def _make_v_gate(label: str, dist: str, cx: int, step_y: int, wall: tuple[tuple[bool, ...], ...], h: int) -> ContourGate:
    """Localiza o segmento horizontal da muralha cruzado por eixo N/S."""
    y_hits = [y for y in range(2, h - 2) if wall[y][cx] and ((y > 64) if step_y > 0 else (y < 64))]
    ys = sorted(y_hits)[-WALL_BAND_RADIUS:] if step_y > 0 else sorted(y_hits)[:WALL_BAND_RADIUS]
    tiles = tuple((x, y) for y in ys for x in range(cx - 2, cx + 3))
    entry_y = (min(ys) - 3) if step_y > 0 else (max(ys) + 3)
    post = (cx - 3, entry_y)
    return ContourGate(f"gate_{label}", label, dist, tiles, (cx, ys[0]), (cx, entry_y), post)


def _make_h_gate(label: str, dist: str, cy: int, step_x: int, wall: tuple[tuple[bool, ...], ...], w: int) -> ContourGate:
    """Localiza o segmento vertical da muralha cruzado por eixo L/O."""
    x_hits = [x for x in range(2, w - 2) if wall[cy][x] and ((x > 64) if step_x > 0 else (x < 64))]
    xs = sorted(x_hits)[-WALL_BAND_RADIUS:] if step_x > 0 else sorted(x_hits)[:WALL_BAND_RADIUS]
    tiles = tuple((x, y) for y in range(cy - 2, cy + 3) for x in xs)
    entry_x = (min(xs) - 3) if step_x > 0 else (max(xs) + 3)
    post = (entry_x, cy - 3)
    return ContourGate(f"gate_{label}", label, dist, tiles, (xs[0], cy), (entry_x, cy), post)


def _carve_gate_approaches(grid: CityGrid, contour: VillageContour) -> None:
    """Abre os arcos dos 4 portoes, registra gatilhos/POIs e liga estradas externas."""
    for idx, gate in enumerate(contour.gates):
        for gx, gy in gate.wall_tiles:
            grid.ground[gy][gx] = int(TileId.GROUND_COBBLE)
            grid.structure[gy][gx] = int(TileId.WALL_GATE_ARCH)
            grid.collision[gy][gx], grid.occluders[gy][gx] = 0, 0
        grid.triggers.append(TriggerSpec(gate.gate_id, "GATE", gate.trigger_tile, f"EXIT_{gate.label.upper()}"))
        grid.public_pois.append(PublicPoi(f"gate_post_{idx}", f"GATE_POST:{idx}", gate.district, gate.post_tile, 1, ("guard",)))
        _paint_exterior_approach(grid, gate)


def _paint_exterior_approach(grid: CityGrid, gate: ContourGate) -> None:
    """Desenha estrada de terra/paralelepipedo do lado de fora de cada portao ate a borda."""
    tx, ty = gate.trigger_tile
    if gate.label == "south":
        grid.fill_ground(Rect(tx - 2, ty + 1, GATE_OPENING_WIDTH, grid.height - ty - 1), TileId.GROUND_DIRT, False)
    elif gate.label == "north":
        grid.fill_ground(Rect(tx - 2, 0, GATE_OPENING_WIDTH, ty), TileId.GROUND_DIRT, False)
    elif gate.label == "west":
        grid.fill_ground(Rect(0, ty - 2, tx, GATE_OPENING_WIDTH), TileId.GROUND_DIRT, False)
    else:
        grid.fill_ground(Rect(tx + 1, ty - 2, grid.width - tx - 1, GATE_OPENING_WIDTH), TileId.GROUND_DIRT, False)


def _plant_exterior_countryside(grid: CityGrid, contour: VillageContour, rng: DeterministicRNG) -> None:
    """Planta bosques esparsos e corrego externo fora da muralha irregular."""
    grid.fill_ground(Rect(0, 82, 22, 6), TileId.GROUND_WATER, solid=True)
    for _ in range(110):
        tx, ty = rng.randint(2, contour.width - 3), rng.randint(2, contour.height - 3)
        if not contour.inside[ty][tx] and grid.ground[ty][tx] == int(TileId.GROUND_GRASS) and grid.is_free_for_prop(tx, ty):
            grid.set_prop(tx, ty, TileId.PROP_TREE, solid=True, occlude=True)
