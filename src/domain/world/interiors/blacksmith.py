"""Gerador procedural exclusivo da Ferraria (forja, bigorna, cocho, armeiros e balcao)."""

from __future__ import annotations

from config.interiors import InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder
from src.domain.world.interiors.helpers import PropPlacement, WallPlacement, stamp_anchors, stamp_props, stamp_walls

BLACKSMITH_WALLS: tuple[WallPlacement, ...] = (
    (2, InteriorWall.STONE_WINDOW), (4, InteriorWall.FORGE_GRATE),
    (6, InteriorWall.FIREPLACE), (8, InteriorWall.FORGE_GRATE), (10, InteriorWall.STONE_WINDOW),
)

# Triangulo ergonomico de trabalho (Forja -> Bigorna -> Cocho), armeiros na parede e balcao encostado
BLACKSMITH_VARIANT_A: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.WEAPON_RACK), (1, 3, InteriorProp.WEAPON_RACK), (1, 4, InteriorProp.WEAPON_RACK),
    (4, 3, InteriorProp.WATER_TROUGH), (6, 3, InteriorProp.ANVIL), (8, 3, InteriorProp.IRON_CHEST),
    (11, 2, InteriorProp.WEAPON_RACK), (11, 3, InteriorProp.IRON_CHEST),
    (9, 5, InteriorProp.COUNTER_PLAIN), (10, 5, InteriorProp.COUNTER_PLAIN), (11, 5, InteriorProp.COUNTER_PLAIN),
    (1, 6, InteriorProp.BARREL_CRATE), (2, 6, InteriorProp.BARREL_CRATE),
)

BLACKSMITH_VARIANT_B: tuple[PropPlacement, ...] = (
    (1, 2, InteriorProp.WEAPON_RACK), (1, 3, InteriorProp.IRON_CHEST), (1, 4, InteriorProp.WEAPON_RACK),
    (4, 3, InteriorProp.WATER_TROUGH), (6, 3, InteriorProp.ANVIL), (8, 3, InteriorProp.WATER_TROUGH),
    (11, 2, InteriorProp.WEAPON_RACK), (11, 3, InteriorProp.WEAPON_RACK),
    (9, 5, InteriorProp.COUNTER_PLAIN), (10, 5, InteriorProp.COUNTER_PLAIN), (11, 5, InteriorProp.COUNTER_PLAIN),
    (1, 6, InteriorProp.BARREL_CRATE), (11, 6, InteriorProp.BARREL_CRATE),
)


def build_blacksmith_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta oficina de ferraria sobre pedra sem objetos domesticos deslocados."""
    stamp_walls(grid, BLACKSMITH_WALLS)
    props = BLACKSMITH_VARIANT_A if variant % 2 == 0 else BLACKSMITH_VARIANT_B
    stamp_props(grid, props)
    stamp_anchors(grid, (6, 4), ((5, 3), (10, 4), (7, 3)))
