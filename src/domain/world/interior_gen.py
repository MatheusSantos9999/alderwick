"""Gerador deterministico de interiores semanticos, validacao BFS e luzes internas."""

from __future__ import annotations

from collections import deque

import numpy as np

from config.city import BuildingKind
from config.interiors import (
    ALLOWED_PROPS_BY_KIND,
    NS_INTERIOR,
    OCCLUDING_INTERIOR_PROPS,
    WALL_MOUNTED_PROPS,
    InteriorFloor,
    InteriorProp,
    InteriorWall,
)
from config.lighting import HEIGHTMAP_SUBTILES
from config.world import TILE_SIZE
from src.core.rng import DeterministicRNG
from src.domain.lighting_model import LightKind, LightSource
from src.domain.world.interior_layouts import populate_room_layout
from src.domain.world.interior_schema import InteriorMap, RoomGridBuilder, room_spec_for_kind
from src.domain.world.schema import BuildingSpec

MIRRORABLE_KINDS: frozenset[str] = frozenset({BuildingKind.HOUSE, BuildingKind.SHOP, BuildingKind.BAKERY})
HEARTH_WALLS: frozenset[int] = frozenset({int(InteriorWall.FIREPLACE), int(InteriorWall.FORGE_GRATE)})
WINDOW_WALLS: frozenset[int] = frozenset({int(InteriorWall.TUDOR_WINDOW), int(InteriorWall.STONE_WINDOW)})


def generate_interior(building: BuildingSpec, city_seed: int, building_index: int = 0) -> InteriorMap:
    """Gera e valida o InteriorMap deterministico de um edificio sem contaminacao semantica."""
    rng = DeterministicRNG(city_seed).fork(NS_INTERIOR, building_index)
    spec = room_spec_for_kind(building.kind)
    mirror_x = building.kind in MIRRORABLE_KINDS and bool(rng.randint(0, 1))
    grid = RoomGridBuilder(spec, mirror_x=mirror_x)
    populate_room_layout(building.kind, grid, rng.randint(0, 1023))
    col, occ = _build_collision_and_occluders(grid)
    room = _freeze_interior(building, grid, col, occ, _build_interior_lights(building.interior_id, grid))
    validate_interior(room)
    return room


def _freeze_interior(
    building: BuildingSpec,
    grid: RoomGridBuilder,
    collision: tuple[tuple[int, ...], ...],
    occluders: tuple[tuple[int, ...], ...],
    lights: tuple[LightSource, ...],
) -> InteriorMap:
    """Empacota RoomGridBuilder validado no registro imutavel InteriorMap."""
    cx = grid.w // 2
    title = _format_room_title(building, grid.spec.title_pt)
    return InteriorMap(
        building.interior_id, building.building_id, building.kind, title, grid.w, grid.h,
        grid.spec.base_floor, tuple(tuple(r) for r in grid.floor), tuple(tuple(r) for r in grid.wall),
        tuple(tuple(r) for r in grid.props), collision, occluders, (cx, grid.h - 2), (cx, grid.h - 1),
        grid.interact_tile, tuple(grid.npc_anchors), lights, building.door_outside_tile,
        grid.spec.ambient_day_rgb, grid.spec.ambient_night_rgb,
    )


def _format_room_title(building: BuildingSpec, base_title: str) -> str:
    """Formata titulo amigavel do interior com sufixo numerico para casas e lojas."""
    if building.kind in (BuildingKind.HOUSE, BuildingKind.SHOP):
        suffix = building.building_id.rsplit("_", 1)[-1]
        return f"{base_title} #{suffix}"
    return base_title


def _build_collision_and_occluders(grid: RoomGridBuilder) -> tuple[tuple[tuple[int, ...], ...], tuple[tuple[int, ...], ...]]:
    """Deriva grades de colisao fisica e oclusores JFA-SDF (paredes e pilares)."""
    col = [[0 for _ in range(grid.w)] for _ in range(grid.h)]
    occ = [[0 for _ in range(grid.w)] for _ in range(grid.h)]
    for ty in range(grid.h):
        for tx in range(grid.w):
            _mark_cell_physics(grid, col, occ, tx, ty)
    return (tuple(tuple(r) for r in col), tuple(tuple(r) for r in occ))


def _mark_cell_physics(grid: RoomGridBuilder, col: list[list[int]], occ: list[list[int]], tx: int, ty: int) -> None:
    """Classifica uma celula quanto a solidez (colisao) e bloqueio de luz (oclusor)."""
    wall_id, prop_id = grid.wall[ty][tx], grid.props[ty][tx]
    if wall_id != int(InteriorWall.NONE):
        col[ty][tx] = 1
        occ[ty][tx] = 1 if wall_id not in (int(InteriorWall.BORDER_BOTTOM), int(InteriorWall.CAP_TOP)) else 0
    if prop_id != int(InteriorProp.EMPTY) and prop_id not in WALL_MOUNTED_PROPS:
        col[ty][tx] = 1
    if prop_id in OCCLUDING_INTERIOR_PROPS:
        occ[ty][tx] = 1


def _build_interior_lights(interior_id: str, grid: RoomGridBuilder) -> tuple[LightSource, ...]:
    """Cria fontes HDR quentes para lareiras, forjas, caldeiroes, velas e janelas."""
    lights: list[LightSource] = []
    for ty in range(grid.h):
        for tx in range(grid.w):
            _append_cell_lights(lights, interior_id, grid.wall[ty][tx], grid.props[ty][tx], tx, ty)
    return tuple(lights)


def _append_cell_lights(
    lights: list[LightSource],
    interior_id: str,
    wall_id: int,
    prop_id: int,
    tx: int,
    ty: int,
) -> None:
    """Adiciona fontes de luz com cintilacao suave para paredes e props emissivos."""
    cx, cy = (tx + 0.5) * TILE_SIZE, (ty + 0.5) * TILE_SIZE
    if wall_id in HEARTH_WALLS:
        is_forge = wall_id == int(InteriorWall.FORGE_GRATE)
        col = (1.0, 0.46, 0.14) if is_forge else (1.0, 0.66, 0.28)
        inten = 0.95 if is_forge else 1.20
        lights.append(LightSource(f"{interior_id}_h_{tx}_{ty}", cx, cy + TILE_SIZE * 0.65, TILE_SIZE * 4.8, col, inten, LightKind.HEARTH, 0.08, 7.5, float(tx), True))
    elif wall_id in WINDOW_WALLS:
        lights.append(LightSource(f"{interior_id}_w_{tx}_{ty}", cx, cy + TILE_SIZE * 0.55, TILE_SIZE * 3.5, (0.98, 0.88, 0.64), 0.65, LightKind.POINT, 0.0, 1.0, 0.0, False))
    _append_prop_light(lights, interior_id, prop_id, tx, ty, cx, cy)


def _append_prop_light(
    lights: list[LightSource],
    interior_id: str,
    prop_id: int,
    tx: int,
    ty: int,
    cx: float,
    cy: float,
) -> None:
    """Adiciona luz quente para caldeirao sobre fogo ou castical de mesa."""
    if prop_id == int(InteriorProp.CAULDRON_FIRE):
        lights.append(LightSource(f"{interior_id}_c_{tx}_{ty}", cx, cy, TILE_SIZE * 4.4, (1.0, 0.62, 0.24), 1.25, LightKind.HEARTH, 0.07, 8.2, float(tx + ty), True))
    elif prop_id == int(InteriorProp.CANDLE_STAND):
        lights.append(LightSource(f"{interior_id}_k_{tx}_{ty}", cx, cy, TILE_SIZE * 3.4, (1.0, 0.82, 0.48), 0.92, LightKind.CANDLE, 0.05, 6.4, float(tx * 3 + ty), True))


def validate_interior(room: InteriorMap) -> None:
    """Verifica allowlist semantica estrita, piso valido e alcancabilidade BFS."""
    allowed = ALLOWED_PROPS_BY_KIND.get(room.kind, ALLOWED_PROPS_BY_KIND[BuildingKind.HOUSE])
    _assert_semantic_allowlist(room, allowed)
    reachable = _bfs_reachable(room, room.entry_spawn_tile)
    targets = (room.exit_tile, room.interact_tile, *room.npc_anchors)
    missing = [pt for pt in targets if pt not in reachable]
    if missing:
        raise ValueError(f"Interior {room.interior_id} ({room.kind}) com alvos inalcancaveis: {missing}")


def _assert_semantic_allowlist(room: InteriorMap, allowed: frozenset[InteriorProp]) -> None:
    """Garante que nenhum prop fora da allowlist ou tapete proibido foi colocado."""
    spec = room_spec_for_kind(room.kind)
    for ty in range(room.height):
        for tx in range(room.width):
            prop_id = InteriorProp(room.props[ty][tx])
            if prop_id != InteriorProp.EMPTY and prop_id not in allowed:
                raise ValueError(f"Prop proibido {prop_id.name} em {room.kind} ({tx},{ty})")
            if not spec.allow_rug and room.floor[ty][tx] == int(InteriorFloor.RUG):
                raise ValueError(f"Tapete proibido em {room.kind} ({tx},{ty})")


def _bfs_reachable(room: InteriorMap, start: tuple[int, int]) -> set[tuple[int, int]]:
    """Percorre tiles caminhaveis a partir da entrada para provar conectividade."""
    if room.collision[start[1]][start[0]] != 0:
        return set()
    seen: set[tuple[int, int]] = {start}
    queue: deque[tuple[int, int]] = deque([start])
    while queue:
        cx, cy = queue.popleft()
        _expand_bfs_neighbors(room, cx, cy, seen, queue)
    return seen


def _expand_bfs_neighbors(
    room: InteriorMap,
    cx: int,
    cy: int,
    seen: set[tuple[int, int]],
    queue: deque[tuple[int, int]],
) -> None:
    """Enfileira vizinhos 4-conectados nao solidos dentro da grade do interior."""
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = cx + dx, cy + dy
        if 0 <= nx < room.width and 0 <= ny < room.height and (nx, ny) not in seen and room.collision[ny][nx] == 0:
            seen.add((nx, ny))
            queue.append((nx, ny))


def build_interior_occluder_grid(room: InteriorMap, sub_tiles: int = HEIGHTMAP_SUBTILES) -> np.ndarray:
    """Gera mascara binaria uint8 (0 ou 255) de paredes e pilares para JFA 2D SDF."""
    base = np.asarray(room.occluders, dtype=np.uint8)
    binary = np.where(base > 0, 255, 0).astype(np.uint8)
    return np.repeat(np.repeat(binary, sub_tiles, axis=0), sub_tiles, axis=1)


def build_interior_heightmap(room: InteriorMap, sub_tiles: int = HEIGHTMAP_SUBTILES) -> np.ndarray:
    """Gera heightmap plano (altura zero) para desabilitar sombra solar em interiores."""
    return np.zeros((room.height * sub_tiles, room.width * sub_tiles), dtype=np.uint8)
