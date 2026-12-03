"""Gerador procedural exclusivo de Taverna / Bar com balcao, barris de cerveja e mesas."""

from __future__ import annotations

from config.interiors import InteriorFloor, InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder
from src.domain.world.interiors.helpers import PropPlacement, WallPlacement, stamp_anchors, stamp_props, stamp_walls

TAVERN_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.TUDOR_WINDOW), (7, InteriorWall.FIREPLACE),
    (11, InteriorWall.TUDOR_WINDOW), (13, InteriorWall.STAIRS),
)

# Bar oeste (barris + prateleiras + balcao), salao central simetrico e cabines de mesas a leste
TAVERN_BASE_PROPS: tuple[PropPlacement, ...] = (
    (5, 1, InteriorProp.PAINTING), (9, 1, InteriorProp.PAINTING),
    (1, 2, InteriorProp.ALE_KEG), (2, 2, InteriorProp.BAR_SHELF),
    (3, 2, InteriorProp.BAR_SHELF), (4, 2, InteriorProp.BAR_SHELF), (5, 2, InteriorProp.ALE_KEG),
    (1, 4, InteriorProp.COUNTER_PLAIN), (2, 4, InteriorProp.COUNTER_MUG),
    (3, 4, InteriorProp.COUNTER_PLAIN), (4, 4, InteriorProp.COUNTER_MUG),
    (1, 5, InteriorProp.CANDLE_STAND), (9, 2, InteriorProp.CAULDRON_FIRE),
    (5, 5, InteriorProp.PILLAR), (9, 5, InteriorProp.PILLAR),
    (11, 3, InteriorProp.TAVERN_TABLE), (11, 4, InteriorProp.BENCH),
    (13, 3, InteriorProp.TAVERN_TABLE), (13, 4, InteriorProp.BENCH),
    (3, 6, InteriorProp.TAVERN_TABLE), (3, 7, InteriorProp.BENCH),
    (11, 6, InteriorProp.TAVERN_TABLE), (11, 7, InteriorProp.BENCH),
    (1, 6, InteriorProp.BARREL_CRATE), (1, 7, InteriorProp.ALE_KEG),
)

TAVERN_EXTRA_BOOTHS: tuple[PropPlacement, ...] = (
    (13, 6, InteriorProp.TAVERN_TABLE), (13, 7, InteriorProp.BENCH),
    (13, 5, InteriorProp.CANDLE_STAND),
)

TAVERN_EXTRA_CELLAR: tuple[PropPlacement, ...] = (
    (13, 7, InteriorProp.ALE_KEG), (13, 6, InteriorProp.BARREL_CRATE),
    (13, 5, InteriorProp.CANDLE_STAND),
)

TAVERN_ANCHORS: tuple[tuple[int, int], ...] = (
    (3, 3), (2, 3), (4, 3), (7, 3), (8, 4), (10, 3),
    (12, 3), (4, 6), (9, 6), (10, 6), (12, 6), (2, 6),
)


def build_tavern_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta salao de taverna com balcao iluminado, adega de barris, lareira e mesas."""
    stamp_walls(grid, TAVERN_WALLS)
    grid.set_floor_rect(6, 3, 8, 7, InteriorFloor.RUG)
    grid.set_floor_rect(9, 2, 9, 2, InteriorFloor.STONE)
    stamp_props(grid, TAVERN_BASE_PROPS)
    extra = TAVERN_EXTRA_BOOTHS if variant % 2 == 0 else TAVERN_EXTRA_CELLAR
    stamp_props(grid, extra)
    stamp_anchors(grid, (3, 5), TAVERN_ANCHORS)
