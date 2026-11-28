"""Construcao deterministica do catalogo de Pontos de Interesse (assets/maps/poi.json)."""

from __future__ import annotations

from config.city import BUILDING_EMITS_LIGHT_AT, BUILDING_OPENING_HOURS, BuildingKind
from src.domain.world.macro_gen import CityGrid
from src.domain.world.schema import BuildingPoi, BuildingSpec, PoiCatalog

HOME_KINDS: frozenset[str] = frozenset({
    BuildingKind.HOUSE,
    BuildingKind.TAVERN_INN,
    BuildingKind.TEMPLE,
    BuildingKind.GUARDHOUSE,
})
WORK_KINDS: frozenset[str] = frozenset({
    BuildingKind.CLOCK_TOWER,
    BuildingKind.SHOP,
    BuildingKind.BAKERY,
    BuildingKind.BLACKSMITH,
    BuildingKind.TAVERN_INN,
    BuildingKind.TEMPLE,
    BuildingKind.CIVIC_HALL,
    BuildingKind.GUARDHOUSE,
})


def _collect_walkable_slots(grid: CityGrid, door_out: tuple[int, int]) -> tuple[tuple[int, int], ...]:
    """Retorna slots transitaveis adjacentes a porta do edificio para NPCs."""
    dx, dy = door_out
    candidates = ((dx, dy), (dx - 1, dy), (dx + 1, dy))
    slots = [
        (x, y) for x, y in candidates
        if 0 <= x < grid.width and 0 <= y < grid.height and grid.collision[y][x] == 0
    ]
    return tuple(slots[:2])


def _building_to_poi(grid: CityGrid, bldg: BuildingSpec) -> BuildingPoi:
    """Converte um BuildingSpec em BuildingPoi com slots, horarios e luz de janela."""
    slots = _collect_walkable_slots(grid, bldg.door_outside_tile)
    home = slots if bldg.kind in HOME_KINDS else ()
    work = slots if bldg.kind in WORK_KINDS else ()
    return BuildingPoi(
        bldg.building_id, bldg.kind, bldg.district, bldg.door_outside_tile, bldg.interior_id,
        home, work, BUILDING_OPENING_HOURS[bldg.kind], BUILDING_EMITS_LIGHT_AT[bldg.kind],
    )


def build_poi_catalog(grid: CityGrid) -> PoiCatalog:
    """Consolida POIs de edificios e espacos publicos em ordem canonica deterministica.

    Args:
        grid: Grade da cidade ja preenchida por macro e distritos.

    Returns:
        PoiCatalog pronto para validacao e serializacao em poi.json.
    """
    b_pois = tuple(_building_to_poi(grid, b) for b in sorted(grid.buildings, key=lambda item: item.building_id))
    p_pois = tuple(sorted(grid.public_pois, key=lambda item: item.poi_id))
    return PoiCatalog(buildings=b_pois, public_pois=p_pois)
