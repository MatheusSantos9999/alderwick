"""Gramaticas espaciais semanticas para cada BuildingKind de Alderwick."""

from __future__ import annotations

from typing import Callable

from config.city import BuildingKind
from config.interiors import InteriorFloor, InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder

PropPlacement = tuple[int, int, InteriorProp]
WallPlacement = tuple[int, InteriorWall]
LayoutBuilder = Callable[[RoomGridBuilder, int], None]

HOUSE_PROPS: tuple[PropPlacement, ...] = (
    (7, 1, InteriorProp.PAINTING), (1, 2, InteriorProp.BED), (2, 2, InteriorProp.CANDLE_STAND),
    (1, 4, InteriorProp.WARDROBE), (1, 6, InteriorProp.WICKER_BASKET), (5, 3, InteriorProp.DINING_TABLE),
    (4, 4, InteriorProp.ARMCHAIR), (8, 2, InteriorProp.KITCHEN_HUTCH), (9, 2, InteriorProp.POTTED_FERN),
    (9, 6, InteriorProp.POTTED_FERN),
)
TAVERN_PROPS: tuple[PropPlacement, ...] = (
    (9, 1, InteriorProp.PAINTING), (1, 2, InteriorProp.ALE_KEG), (2, 2, InteriorProp.BAR_SHELF),
    (3, 2, InteriorProp.BAR_SHELF), (4, 2, InteriorProp.BAR_SHELF), (1, 4, InteriorProp.COUNTER_PLAIN),
    (2, 4, InteriorProp.COUNTER_MUG), (3, 4, InteriorProp.COUNTER_PLAIN), (4, 4, InteriorProp.COUNTER_MUG),
    (6, 2, InteriorProp.CANDLE_STAND), (7, 2, InteriorProp.CAULDRON_FIRE), (10, 3, InteriorProp.TAVERN_TABLE),
    (10, 4, InteriorProp.BENCH), (12, 3, InteriorProp.TAVERN_TABLE), (12, 4, InteriorProp.BENCH),
    (3, 6, InteriorProp.TAVERN_TABLE), (3, 7, InteriorProp.BENCH), (10, 6, InteriorProp.TAVERN_TABLE),
    (10, 7, InteriorProp.BENCH), (6, 5, InteriorProp.PILLAR), (12, 5, InteriorProp.PILLAR),
    (1, 7, InteriorProp.BARREL_CRATE), (13, 7, InteriorProp.BARREL_CRATE), (13, 5, InteriorProp.CANDLE_STAND),
)
BLACKSMITH_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.WEAPON_RACK), (1, 4, InteriorProp.WEAPON_RACK), (11, 2, InteriorProp.WEAPON_RACK),
    (4, 3, InteriorProp.WATER_TROUGH), (6, 3, InteriorProp.ANVIL), (8, 3, InteriorProp.CANDLE_STAND),
    (9, 5, InteriorProp.COUNTER_PLAIN), (10, 5, InteriorProp.COUNTER_PLAIN), (11, 4, InteriorProp.IRON_CHEST),
    (1, 6, InteriorProp.BARREL_CRATE), (11, 6, InteriorProp.BARREL_CRATE),
)
CIVIC_HALL_PROPS: tuple[PropPlacement, ...] = (
    (4, 1, InteriorProp.GUILD_BANNER), (10, 1, InteriorProp.GUILD_BANNER), (1, 2, InteriorProp.WARDROBE),
    (2, 2, InteriorProp.QUEST_BOARD), (12, 2, InteriorProp.QUEST_BOARD), (13, 2, InteriorProp.WARDROBE),
    (7, 4, InteriorProp.MAP_TABLE), (5, 4, InteriorProp.CANDLE_STAND), (9, 4, InteriorProp.CANDLE_STAND),
    (2, 5, InteriorProp.WRITING_DESK), (12, 5, InteriorProp.WRITING_DESK), (4, 3, InteriorProp.PILLAR),
    (10, 3, InteriorProp.PILLAR), (4, 6, InteriorProp.PILLAR), (10, 6, InteriorProp.PILLAR),
    (2, 7, InteriorProp.BENCH), (12, 7, InteriorProp.BENCH), (5, 7, InteriorProp.POTTED_FERN),
    (9, 7, InteriorProp.POTTED_FERN),
)
SHOP_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.POTION_SHELF), (3, 2, InteriorProp.POTION_SHELF), (8, 2, InteriorProp.POTION_SHELF),
    (10, 2, InteriorProp.POTION_SHELF), (4, 4, InteriorProp.COUNTER_PLAIN), (5, 4, InteriorProp.COUNTER_MUG),
    (6, 4, InteriorProp.COUNTER_PLAIN), (7, 4, InteriorProp.CANDLE_STAND), (9, 4, InteriorProp.WRITING_DESK),
    (10, 4, InteriorProp.IRON_CHEST), (1, 5, InteriorProp.BARREL_CRATE), (1, 6, InteriorProp.BARREL_CRATE),
    (10, 6, InteriorProp.WICKER_BASKET), (3, 6, InteriorProp.POTTED_FERN), (9, 6, InteriorProp.POTTED_FERN),
)
BAKERY_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.KITCHEN_HUTCH), (5, 2, InteriorProp.CAULDRON_FIRE), (9, 2, InteriorProp.WICKER_BASKET),
    (10, 2, InteriorProp.KITCHEN_HUTCH), (3, 4, InteriorProp.COUNTER_PLAIN), (4, 4, InteriorProp.COUNTER_MUG),
    (5, 4, InteriorProp.COUNTER_PLAIN), (7, 4, InteriorProp.CANDLE_STAND), (9, 4, InteriorProp.DINING_TABLE),
    (1, 5, InteriorProp.WICKER_BASKET), (1, 6, InteriorProp.BARREL_CRATE), (10, 6, InteriorProp.BARREL_CRATE),
)
TEMPLE_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.POTTED_FERN), (4, 2, InteriorProp.CANDLE_STAND), (6, 2, InteriorProp.WRITING_DESK),
    (8, 2, InteriorProp.CANDLE_STAND), (11, 2, InteriorProp.POTTED_FERN), (3, 3, InteriorProp.PILLAR),
    (9, 3, InteriorProp.PILLAR), (2, 5, InteriorProp.BENCH), (4, 5, InteriorProp.BENCH),
    (8, 5, InteriorProp.BENCH), (10, 5, InteriorProp.BENCH), (3, 6, InteriorProp.PILLAR),
    (9, 6, InteriorProp.PILLAR), (2, 7, InteriorProp.BENCH), (10, 7, InteriorProp.BENCH),
)
GUARDHOUSE_PROPS: tuple[PropPlacement, ...] = (
    (4, 1, InteriorProp.GUILD_BANNER), (6, 1, InteriorProp.GUILD_BANNER), (1, 2, InteriorProp.WEAPON_RACK),
    (2, 2, InteriorProp.WEAPON_RACK), (9, 2, InteriorProp.IRON_CHEST), (5, 4, InteriorProp.WRITING_DESK),
    (2, 5, InteriorProp.BENCH), (7, 5, InteriorProp.CANDLE_STAND), (8, 5, InteriorProp.BED),
    (1, 6, InteriorProp.BARREL_CRATE), (9, 6, InteriorProp.BARREL_CRATE),
)
CLOCK_TOWER_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.WARDROBE), (9, 2, InteriorProp.WARDROBE), (3, 3, InteriorProp.PILLAR),
    (7, 3, InteriorProp.PILLAR), (4, 4, InteriorProp.CANDLE_STAND), (6, 4, InteriorProp.CANDLE_STAND),
    (1, 5, InteriorProp.WRITING_DESK), (5, 5, InteriorProp.MAP_TABLE), (9, 5, InteriorProp.IRON_CHEST),
    (3, 6, InteriorProp.PILLAR), (7, 6, InteriorProp.PILLAR),
)


def _stamp_walls(grid: RoomGridBuilder, items: tuple[WallPlacement, ...]) -> None:
    """Aplica elementos arquitetonicos na parede norte (linha 1)."""
    for tx, wall_id in items:
        grid.set_wall(tx, wall_id)


def _stamp_props(grid: RoomGridBuilder, items: tuple[PropPlacement, ...]) -> None:
    """Carimba tupla declarativa de mobilias e adornos no salao."""
    for tx, ty, prop_id in items:
        grid.set_prop(tx, ty, prop_id)


def _build_house(grid: RoomGridBuilder, variant: int) -> None:
    """Monta residencia aconchegante com quarto, mesa familiar, lareira e cozinha."""
    _stamp_walls(grid, ((2, InteriorWall.TUDOR_WINDOW), (5, InteriorWall.FIREPLACE), (8, InteriorWall.TUDOR_WINDOW)))
    grid.set_floor_rect(4, 3, 6, 4, InteriorFloor.RUG)
    _stamp_props(grid, HOUSE_PROPS)
    if variant % 3 == 1:
        grid.set_prop(6, 4, InteriorProp.ARMCHAIR)
    grid.add_anchor(6, 3, is_primary=True)
    grid.add_anchor(3, 3)
    grid.add_anchor(8, 3)


def _build_tavern(grid: RoomGridBuilder, variant: int) -> None:
    """Monta taverna com balcao continuo, barril de cerveja, caldeirao, mesas e escada."""
    _ = variant
    walls = ((2, InteriorWall.TUDOR_WINDOW), (7, InteriorWall.FIREPLACE), (11, InteriorWall.TUDOR_WINDOW), (13, InteriorWall.STAIRS))
    _stamp_walls(grid, walls)
    grid.set_floor_rect(6, 4, 8, 7, InteriorFloor.RUG)
    _stamp_props(grid, TAVERN_PROPS)
    grid.add_anchor(3, 5, is_primary=True)
    for ax, ay in ((3, 3), (8, 4), (9, 3), (11, 3), (4, 6), (9, 6), (11, 6), (5, 3), (2, 6), (8, 6), (13, 3), (13, 6)):
        grid.add_anchor(ax, ay)


def _build_blacksmith(grid: RoomGridBuilder, variant: int) -> None:
    """Monta ferraria sobre pedra com forjas, bigorna, cocho de agua e estantes de armas."""
    _ = variant
    walls = ((2, InteriorWall.STONE_WINDOW), (4, InteriorWall.FORGE_GRATE), (6, InteriorWall.FIREPLACE), (8, InteriorWall.FORGE_GRATE), (10, InteriorWall.STONE_WINDOW))
    _stamp_walls(grid, walls)
    _stamp_props(grid, BLACKSMITH_PROPS)
    grid.add_anchor(6, 4, is_primary=True)
    grid.add_anchor(5, 3)
    grid.add_anchor(9, 6)


def _build_civic_hall(grid: RoomGridBuilder, variant: int) -> None:
    """Monta Salao da Guilda com estandartes, quadros de missoes, mesa de mapas e pilares."""
    _ = variant
    _stamp_walls(grid, ((2, InteriorWall.STONE_WINDOW), (7, InteriorWall.FIREPLACE), (12, InteriorWall.STONE_WINDOW)))
    grid.set_floor_rect(6, 3, 8, 7, InteriorFloor.RUG)
    _stamp_props(grid, CIVIC_HALL_PROPS)
    grid.add_anchor(7, 5, is_primary=True)
    grid.add_anchor(7, 3)
    grid.add_anchor(3, 5)
    grid.add_anchor(11, 5)


def _build_shop(grid: RoomGridBuilder, variant: int) -> None:
    """Monta emporio/boticario com prateleiras de pocoes, balcao e escrivaninha."""
    _ = variant
    _stamp_walls(grid, ((2, InteriorWall.TUDOR_WINDOW), (6, InteriorWall.FIREPLACE), (9, InteriorWall.TUDOR_WINDOW)))
    grid.set_floor_rect(5, 5, 7, 6, InteriorFloor.RUG)
    _stamp_props(grid, SHOP_PROPS)
    grid.add_anchor(5, 5, is_primary=True)
    grid.add_anchor(5, 3)
    grid.add_anchor(8, 5)


def _build_bakery(grid: RoomGridBuilder, variant: int) -> None:
    """Monta padaria com forno duplo, avental de pedra, caldeirao e balcao de paes."""
    _ = variant
    walls = ((2, InteriorWall.TUDOR_WINDOW), (5, InteriorWall.FIREPLACE), (6, InteriorWall.FIREPLACE), (9, InteriorWall.TUDOR_WINDOW))
    _stamp_walls(grid, walls)
    grid.set_floor_rect(4, 2, 7, 3, InteriorFloor.STONE)
    _stamp_props(grid, BAKERY_PROPS)
    grid.add_anchor(4, 5, is_primary=True)
    grid.add_anchor(4, 3)
    grid.add_anchor(8, 5)


def _build_temple(grid: RoomGridBuilder, variant: int) -> None:
    """Monta Santuario da Lua simetrico com nave vermelha, pilares, bancos e janelas."""
    _ = variant
    walls = ((2, InteriorWall.STONE_WINDOW), (5, InteriorWall.STONE_WINDOW), (7, InteriorWall.STONE_WINDOW), (10, InteriorWall.STONE_WINDOW))
    _stamp_walls(grid, walls)
    grid.set_floor_rect(5, 2, 7, 7, InteriorFloor.RUG)
    _stamp_props(grid, TEMPLE_PROPS)
    grid.add_anchor(6, 3, is_primary=True)
    grid.add_anchor(5, 4)
    grid.add_anchor(7, 4)


def _build_guardhouse(grid: RoomGridBuilder, variant: int) -> None:
    """Monta posto da guarda com armeiro, mesa de ronda, bau e cama de plantao."""
    _ = variant
    _stamp_walls(grid, ((2, InteriorWall.STONE_WINDOW), (5, InteriorWall.FIREPLACE), (8, InteriorWall.STONE_WINDOW)))
    _stamp_props(grid, GUARDHOUSE_PROPS)
    grid.add_anchor(5, 5, is_primary=True)
    grid.add_anchor(5, 3)
    grid.add_anchor(3, 5)


def _build_clock_tower(grid: RoomGridBuilder, variant: int) -> None:
    """Monta camara de relojoaria da Torre do Campanario com escada e quatro pilares."""
    _ = variant
    _stamp_walls(grid, ((2, InteriorWall.STONE_WINDOW), (5, InteriorWall.STAIRS), (8, InteriorWall.STONE_WINDOW)))
    grid.set_floor_rect(4, 4, 6, 6, InteriorFloor.RUG)
    _stamp_props(grid, CLOCK_TOWER_PROPS)
    grid.add_anchor(5, 6, is_primary=True)
    grid.add_anchor(5, 4)
    grid.add_anchor(5, 2)


LAYOUT_BUILDERS: dict[str, LayoutBuilder] = {
    BuildingKind.HOUSE: _build_house,
    BuildingKind.TAVERN_INN: _build_tavern,
    BuildingKind.BLACKSMITH: _build_blacksmith,
    BuildingKind.CIVIC_HALL: _build_civic_hall,
    BuildingKind.SHOP: _build_shop,
    BuildingKind.BAKERY: _build_bakery,
    BuildingKind.TEMPLE: _build_temple,
    BuildingKind.GUARDHOUSE: _build_guardhouse,
    BuildingKind.CLOCK_TOWER: _build_clock_tower,
}


def populate_room_layout(kind: str, grid: RoomGridBuilder, variant: int) -> None:
    """Despacha o construtor semantico correspondente ao BuildingKind informado."""
    builder = LAYOUT_BUILDERS.get(kind, _build_house)
    builder(grid, variant)
