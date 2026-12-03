"""Geradores procedurais separados para Templo, Posto da Guarda e Torre do Campanario."""

from __future__ import annotations

from config.interiors import InteriorFloor, InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder
from src.domain.world.interiors.helpers import PropPlacement, WallPlacement, stamp_anchors, stamp_props, stamp_walls

TEMPLE_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.STONE_WINDOW), (5, InteriorWall.STONE_WINDOW),
    (7, InteriorWall.STONE_WINDOW), (10, InteriorWall.STONE_WINDOW),
)
TEMPLE_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.POTTED_FERN), (4, 2, InteriorProp.CANDLE_STAND),
    (6, 2, InteriorProp.WRITING_DESK), (8, 2, InteriorProp.CANDLE_STAND),
    (11, 2, InteriorProp.POTTED_FERN), (3, 3, InteriorProp.PILLAR), (9, 3, InteriorProp.PILLAR),
    (2, 5, InteriorProp.BENCH), (4, 5, InteriorProp.BENCH),
    (8, 5, InteriorProp.BENCH), (10, 5, InteriorProp.BENCH),
    (3, 6, InteriorProp.PILLAR), (9, 6, InteriorProp.PILLAR),
    (2, 7, InteriorProp.BENCH), (10, 7, InteriorProp.BENCH),
)

GUARDHOUSE_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.STONE_WINDOW), (5, InteriorWall.FIREPLACE), (8, InteriorWall.STONE_WINDOW),
)
# Cama encostada no canto de plantao (nunca flutuando no meio da sala)
GUARDHOUSE_PROPS: tuple[PropPlacement, ...] = (
    (3, 1, InteriorProp.GUILD_BANNER), (7, 1, InteriorProp.GUILD_BANNER),
    (1, 2, InteriorProp.WEAPON_RACK), (1, 3, InteriorProp.WEAPON_RACK),
    (8, 2, InteriorProp.CANDLE_STAND), (9, 2, InteriorProp.BED),
    (5, 4, InteriorProp.WRITING_DESK), (9, 4, InteriorProp.IRON_CHEST),
    (2, 5, InteriorProp.BENCH), (1, 6, InteriorProp.BARREL_CRATE), (9, 6, InteriorProp.BARREL_CRATE),
)

CLOCK_TOWER_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.STONE_WINDOW), (5, InteriorWall.STAIRS), (8, InteriorWall.STONE_WINDOW),
)
# Zero guarda-roupas: apenas relojoaria, mapas celestes, baus de engrenagens e pilares
CLOCK_TOWER_PROPS: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.IRON_CHEST), (9, 2, InteriorProp.IRON_CHEST),
    (3, 3, InteriorProp.PILLAR), (7, 3, InteriorProp.PILLAR),
    (1, 4, InteriorProp.CANDLE_STAND), (9, 4, InteriorProp.CANDLE_STAND),
    (1, 5, InteriorProp.WRITING_DESK), (5, 5, InteriorProp.MAP_TABLE), (9, 5, InteriorProp.WRITING_DESK),
    (3, 6, InteriorProp.PILLAR), (7, 6, InteriorProp.PILLAR),
)


def build_temple_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta Santuario da Lua simetrico com nave, altar, velas e bancos alinhados."""
    _ = variant
    stamp_walls(grid, TEMPLE_WALLS)
    grid.set_floor_rect(5, 2, 7, 7, InteriorFloor.RUG)
    stamp_props(grid, TEMPLE_PROPS)
    stamp_anchors(grid, (6, 3), ((5, 4), (7, 4), (6, 5)))


def build_guardhouse_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta Posto da Guarda com armeiro na parede, mesa de ronda e cama no canto."""
    _ = variant
    stamp_walls(grid, GUARDHOUSE_WALLS)
    stamp_props(grid, GUARDHOUSE_PROPS)
    stamp_anchors(grid, (5, 5), ((5, 3), (3, 4), (7, 4)))


def build_clock_tower_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta camara da Torre do Campanario com escada, mesa de mapas e pilares simetricos."""
    _ = variant
    stamp_walls(grid, CLOCK_TOWER_WALLS)
    grid.set_floor_rect(4, 4, 6, 6, InteriorFloor.RUG)
    stamp_props(grid, CLOCK_TOWER_PROPS)
    stamp_anchors(grid, (5, 6), ((5, 4), (5, 2), (2, 5)))
