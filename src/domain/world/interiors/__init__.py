"""Pacote de geradores procedurais de interiores separados por categoria de edificio."""

from __future__ import annotations

from typing import Callable

from config.city import BuildingKind
from src.domain.world.interior_schema import RoomGridBuilder
from src.domain.world.interiors.blacksmith import build_blacksmith_interior
from src.domain.world.interiors.civic import (
    build_clock_tower_interior,
    build_guardhouse_interior,
    build_temple_interior,
)
from src.domain.world.interiors.commerce import build_bakery_interior, build_shop_interior
from src.domain.world.interiors.guild import build_guild_interior
from src.domain.world.interiors.house import build_house_interior
from src.domain.world.interiors.tavern import build_tavern_interior

LayoutBuilder = Callable[[RoomGridBuilder, int], None]

LAYOUT_BUILDERS: dict[str, LayoutBuilder] = {
    BuildingKind.HOUSE: build_house_interior,
    BuildingKind.TAVERN_INN: build_tavern_interior,
    BuildingKind.BLACKSMITH: build_blacksmith_interior,
    BuildingKind.CIVIC_HALL: build_guild_interior,
    BuildingKind.SHOP: build_shop_interior,
    BuildingKind.BAKERY: build_bakery_interior,
    BuildingKind.TEMPLE: build_temple_interior,
    BuildingKind.GUARDHOUSE: build_guardhouse_interior,
    BuildingKind.CLOCK_TOWER: build_clock_tower_interior,
}


def populate_room_layout(kind: str, grid: RoomGridBuilder, variant: int) -> None:
    """Despacha o gerador exclusivo correspondente ao BuildingKind informado."""
    builder = LAYOUT_BUILDERS.get(kind, build_house_interior)
    builder(grid, variant)
