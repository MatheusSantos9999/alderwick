"""Geradores procedurais separados para Emporio/Loja (SHOP) e Padaria (BAKERY)."""

from __future__ import annotations

from config.interiors import InteriorFloor, InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder
from src.domain.world.interiors.helpers import PropPlacement, WallPlacement, stamp_anchors, stamp_props, stamp_walls

SHOP_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.TUDOR_WINDOW), (6, InteriorWall.FIREPLACE), (9, InteriorWall.TUDOR_WINDOW),
)

SHOP_BASE_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.POTION_SHELF), (2, 2, InteriorProp.POTION_SHELF), (3, 2, InteriorProp.POTION_SHELF),
    (8, 2, InteriorProp.POTION_SHELF), (9, 2, InteriorProp.POTION_SHELF), (10, 2, InteriorProp.POTION_SHELF),
    (4, 4, InteriorProp.COUNTER_PLAIN), (5, 4, InteriorProp.COUNTER_PLAIN),
    (6, 4, InteriorProp.COUNTER_PLAIN), (7, 4, InteriorProp.COUNTER_PLAIN),
    (10, 3, InteriorProp.CANDLE_STAND), (10, 4, InteriorProp.WRITING_DESK), (10, 5, InteriorProp.IRON_CHEST),
    (1, 5, InteriorProp.BARREL_CRATE), (1, 6, InteriorProp.WICKER_BASKET),
    (4, 6, InteriorProp.POTTED_FERN), (8, 6, InteriorProp.POTTED_FERN),
)

BAKERY_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.TUDOR_WINDOW), (6, InteriorWall.FIREPLACE), (9, InteriorWall.TUDOR_WINDOW),
)

BAKERY_BASE_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.KITCHEN_HUTCH), (2, 2, InteriorProp.WICKER_BASKET),
    (9, 2, InteriorProp.KITCHEN_HUTCH), (10, 2, InteriorProp.KITCHEN_HUTCH),
    (1, 4, InteriorProp.CAULDRON_FIRE),
    (5, 4, InteriorProp.COUNTER_PLAIN), (6, 4, InteriorProp.COUNTER_PLAIN), (7, 4, InteriorProp.COUNTER_PLAIN),
    (9, 5, InteriorProp.DINING_TABLE), (10, 5, InteriorProp.WICKER_BASKET),
    (1, 6, InteriorProp.BARREL_CRATE), (2, 6, InteriorProp.BARREL_CRATE),
)


def build_shop_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta Emporio e Boticario com prateleiras de frascos, balcao limpo e estoque."""
    stamp_walls(grid, SHOP_WALLS)
    grid.set_floor_rect(5, 5, 7, 6, InteriorFloor.RUG)
    stamp_props(grid, SHOP_BASE_PROPS)
    if variant % 2 == 1:
        grid.set_prop(1, 4, InteriorProp.WICKER_BASKET)
    stamp_anchors(grid, (6, 5), ((6, 3), (8, 5), (4, 3)))


def build_bakery_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta Padaria com forno de pedra unico, balcao limpo de paes e mesa de degustacao."""
    stamp_walls(grid, BAKERY_WALLS)
    grid.set_floor_rect(5, 2, 7, 3, InteriorFloor.STONE)
    grid.set_floor_rect(1, 4, 1, 4, InteriorFloor.STONE)
    stamp_props(grid, BAKERY_BASE_PROPS)
    if variant % 2 == 1:
        grid.set_prop(10, 6, InteriorProp.WICKER_BASKET)
    stamp_anchors(grid, (6, 5), ((6, 3), (8, 5), (4, 3)))
