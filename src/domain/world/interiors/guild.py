"""Gerador procedural exclusivo do Salao da Guilda (estandartes, missoes e mapa tatico)."""

from __future__ import annotations

from config.interiors import InteriorFloor, InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder
from src.domain.world.interiors.helpers import PropPlacement, WallPlacement, stamp_anchors, stamp_props, stamp_walls

GUILD_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.STONE_WINDOW), (7, InteriorWall.FIREPLACE), (12, InteriorWall.STONE_WINDOW),
)

# Zero guarda-roupas: apenas mobiliario civico/estrategico da Guilda com simetria rigorosa
GUILD_BASE_PROPS: tuple[PropPlacement, ...] = (
    (4, 1, InteriorProp.GUILD_BANNER), (10, 1, InteriorProp.GUILD_BANNER),
    (1, 2, InteriorProp.IRON_CHEST), (2, 2, InteriorProp.QUEST_BOARD),
    (12, 2, InteriorProp.QUEST_BOARD), (13, 2, InteriorProp.IRON_CHEST),
    (4, 3, InteriorProp.PILLAR), (10, 3, InteriorProp.PILLAR),
    (4, 6, InteriorProp.PILLAR), (10, 6, InteriorProp.PILLAR),
    (7, 4, InteriorProp.MAP_TABLE),
    (1, 4, InteriorProp.CANDLE_STAND), (1, 5, InteriorProp.WRITING_DESK),
    (13, 4, InteriorProp.CANDLE_STAND), (13, 5, InteriorProp.WRITING_DESK),
    (2, 7, InteriorProp.BENCH), (12, 7, InteriorProp.BENCH),
    (5, 7, InteriorProp.POTTED_FERN), (9, 7, InteriorProp.POTTED_FERN),
)

GUILD_VARIANT_BANNERS: tuple[PropPlacement, ...] = (
    (5, 1, InteriorProp.GUILD_BANNER), (9, 1, InteriorProp.GUILD_BANNER),
)


def build_guild_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta Salao da Guilda com quadros de contratos, mesa de mapas, escrivaninhas e bau."""
    stamp_walls(grid, GUILD_WALLS)
    grid.set_floor_rect(6, 3, 8, 7, InteriorFloor.RUG)
    stamp_props(grid, GUILD_BASE_PROPS)
    if variant % 2 == 1:
        stamp_props(grid, GUILD_VARIANT_BANNERS)
    stamp_anchors(grid, (7, 5), ((7, 3), (2, 5), (12, 5), (3, 3), (11, 3)))
