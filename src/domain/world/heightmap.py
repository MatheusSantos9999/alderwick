"""Construcao pura dos mapas 512x512 de alturas (Sol/Lua) e oclusores (JFA 2D SDF)."""

from __future__ import annotations

import numpy as np

from config.city import BuildingKind
from config.lighting import (
    HEIGHT_BUILDING_MED,
    HEIGHT_BUILDING_TALL,
    HEIGHT_CLOCK_TOWER,
    HEIGHT_GROUND,
    HEIGHT_HOUSE_SMALL,
    HEIGHT_PROP_LOW,
    HEIGHT_WALL_PERIMETER,
    HEIGHTMAP_SUBTILES,
)
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingSpec, CityMap

BUILDING_HEIGHT_BY_KIND: dict[str, int] = {
    BuildingKind.CLOCK_TOWER: HEIGHT_CLOCK_TOWER,
    BuildingKind.TAVERN_INN: HEIGHT_BUILDING_TALL,
    BuildingKind.TEMPLE: HEIGHT_BUILDING_TALL,
    BuildingKind.CIVIC_HALL: HEIGHT_BUILDING_MED,
    BuildingKind.BLACKSMITH: HEIGHT_BUILDING_MED,
    BuildingKind.HOUSE: HEIGHT_HOUSE_SMALL,
    BuildingKind.SHOP: HEIGHT_HOUSE_SMALL,
    BuildingKind.BAKERY: HEIGHT_HOUSE_SMALL,
    BuildingKind.GUARDHOUSE: HEIGHT_HOUSE_SMALL,
}
LOW_PROP_IDS: frozenset[int] = frozenset({
    int(TileId.PROP_FOUNTAIN),
    int(TileId.PROP_BENCH),
    int(TileId.PROP_STALL),
    int(TileId.PROP_CRATE),
    int(TileId.PROP_SIGN),
    int(TileId.PROP_LAUNDRY_DOCK),
})


def build_city_heightmap(city: CityMap, sub_tiles: int = HEIGHTMAP_SUBTILES) -> np.ndarray:
    """Gera matriz uint8 (H*s, W*s) com alturas fisicas para sombras direcionais Sol/Lua.

    Args:
        city: Mapa deterministico carregado de city_v1.json.
        sub_tiles: Subdivisoes por tile (padrao 4 -> 512x512 para cidade 128x128).

    Returns:
        Matriz NumPy uint8 (height, width) com alturas codificadas em 0..255.
    """
    h, w = city.params.height * sub_tiles, city.params.width * sub_tiles
    grid = np.full((h, w), HEIGHT_GROUND, dtype=np.uint8)
    _paint_walls_and_props(grid, city, sub_tiles)
    for bldg in city.buildings:
        _paint_building_height(grid, bldg, sub_tiles)
    return grid


def build_city_occluder_grid(city: CityMap, sub_tiles: int = HEIGHTMAP_SUBTILES) -> np.ndarray:
    """Gera mascara binaria uint8 (0 ou 255) da camada 3/4 de oclusores para o JFA 2D SDF.

    Args:
        city: Mapa deterministico carregado de city_v1.json.
        sub_tiles: Subdivisoes por tile (padrao 4 -> 512x512 texels).

    Returns:
        Matriz NumPy uint8 estritamente binaria (0 ou 255).
    """
    base = np.asarray(city.occluders, dtype=np.uint8)
    binary = np.where(base > 0, 255, 0).astype(np.uint8)
    return np.repeat(np.repeat(binary, sub_tiles, axis=0), sub_tiles, axis=1)


def _paint_walls_and_props(grid: np.ndarray, city: CityMap, sub: int) -> None:
    """Escreve alturas de muralha externa, arvores (copa circular) e props baixos."""
    for ty in range(city.params.height):
        for tx in range(city.params.width):
            if city.structure[ty][tx] == int(TileId.WALL_PERIMETER):
                grid[ty * sub : (ty + 1) * sub, tx * sub : (tx + 1) * sub] = HEIGHT_WALL_PERIMETER
            prop = city.props[ty][tx]
            if prop == int(TileId.PROP_TREE):
                _stamp_tree_height(grid, tx, ty, sub)
            elif prop in LOW_PROP_IDS:
                grid[ty * sub : (ty + 1) * sub, tx * sub : (tx + 1) * sub] = HEIGHT_PROP_LOW


def _stamp_tree_height(grid: np.ndarray, tx: int, ty: int, sub: int) -> None:
    """Carimba copa de arvore arredondada no heightmap para sombra organica."""
    y0, x0 = ty * sub, tx * sub
    grid[y0 : y0 + sub, x0 : x0 + sub] = HEIGHT_BUILDING_MED
    if sub >= 4:
        for dy, dx in ((0, 0), (0, sub - 1), (sub - 1, 0), (sub - 1, sub - 1)):
            grid[y0 + dy, x0 + dx] = HEIGHT_GROUND


def _paint_building_height(grid: np.ndarray, bldg: BuildingSpec, sub: int) -> None:
    """Pinta volume de altura do edificio (Torre do Relogio=255, casas=118..172)."""
    h_val = BUILDING_HEIGHT_BY_KIND.get(bldg.kind, HEIGHT_HOUSE_SMALL)
    r = bldg.bounds
    y0, y1 = r.y * sub, r.y2 * sub
    x0, x1 = r.x * sub, r.x2 * sub
    grid[y0:y1, x0:x1] = h_val
    # Degrau leve na fileira sul preserva leitura da fachada frontal 3/4 sob o sol
    if y1 - y0 >= sub:
        grid[y1 - max(1, sub // 2) : y1, x0:x1] = max(HEIGHT_PROP_LOW, (h_val * 3) // 4)
