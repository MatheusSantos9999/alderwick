"""Catalogo semantico travado de tiles, mobilia, dimensoes e regras de interiores."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from config.assets import SheetCell
from config.city import BuildingKind

NS_INTERIOR: int = 6001
INTERIOR_FADE_DURATION_S: float = 0.24
DOOR_INTERACT_RADIUS_TILES: float = 1.65
EXIT_INTERACT_RADIUS_TILES: float = 1.35
INTERIOR_VOID_RGB: tuple[int, int, int] = (10, 10, 16)
INTERIOR_CAP_RGB: tuple[int, int, int] = (24, 20, 26)
INTERIOR_TRIM_RGB: tuple[int, int, int] = (48, 36, 32)


class InteriorFloor(IntEnum):
    """Tipos canonicos de piso interior (nunca inclui terra ou grama exterior)."""

    VOID = 0
    OAK = 1
    STONE = 2
    RUG = 3
    DOORMAT = 4


class InteriorWall(IntEnum):
    """Tipos de parede, moldura cutaway, janela, lareira, forja e escada interior."""

    NONE = 0
    CAP_TOP = 1
    BORDER_LEFT = 2
    BORDER_RIGHT = 3
    BORDER_BOTTOM = 4
    TUDOR_WALL = 5
    STONE_WALL = 6
    TUDOR_WINDOW = 7
    STONE_WINDOW = 8
    FIREPLACE = 9
    FORGE_GRATE = 10
    STAIRS = 11


class InteriorProp(IntEnum):
    """Mobilia e decoracao interior semanticamente segregada por categoria de edificio."""

    EMPTY = 0
    COUNTER_MUG = 1
    TAVERN_TABLE = 2
    POTION_SHELF = 3
    BED = 4
    WARDROBE = 5
    CANDLE_STAND = 6
    ALE_KEG = 7
    BENCH = 8
    ANVIL = 9
    WEAPON_RACK = 10
    WRITING_DESK = 11
    CAULDRON_FIRE = 12
    COUNTER_PLAIN = 13
    COUNTER_CORNER = 14
    BAR_SHELF = 15
    IRON_CHEST = 16
    WATER_TROUGH = 17
    DINING_TABLE = 18
    ARMCHAIR = 19
    KITCHEN_HUTCH = 20
    POTTED_FERN = 21
    WICKER_BASKET = 22
    PAINTING = 23
    PILLAR = 24
    QUEST_BOARD = 25
    GUILD_BANNER = 26
    MAP_TABLE = 27
    BARREL_CRATE = 28


@dataclass(frozen=True)
class InteriorRoomSpec:
    """Especificacao arquitetonica fixa de um tipo de interior de Alderwick."""

    width: int
    height: int
    base_floor: InteriorFloor
    wall_tile: InteriorWall
    window_tile: InteriorWall
    allow_rug: bool
    title_pt: str
    ambient_day_rgb: tuple[float, float, float]
    ambient_night_rgb: tuple[float, float, float]


# Mapeamento de pisos e paredes para celulas verificadas do atlas Hi-Bit 2D
INTERIOR_FLOOR_CELLS: dict[InteriorFloor, SheetCell] = {
    InteriorFloor.OAK: ("interior_arch", 0, 0),
    InteriorFloor.STONE: ("interior_arch", 0, 1),
    InteriorFloor.RUG: ("interior_arch", 0, 2),
    InteriorFloor.DOORMAT: ("interior_borders", 1, 0),
}

INTERIOR_WALL_CELLS: dict[InteriorWall, SheetCell] = {
    InteriorWall.BORDER_LEFT: ("interior_borders", 0, 0),
    InteriorWall.BORDER_RIGHT: ("interior_borders", 0, 1),
    InteriorWall.BORDER_BOTTOM: ("interior_borders", 0, 2),
    InteriorWall.TUDOR_WALL: ("interior_arch", 1, 0),
    InteriorWall.STONE_WALL: ("facades_tudor", 0, 0),
    InteriorWall.TUDOR_WINDOW: ("facades_tudor", 0, 2),
    InteriorWall.STONE_WINDOW: ("interior_arch", 1, 1),
    InteriorWall.FIREPLACE: ("interior_arch", 1, 2),
    InteriorWall.FORGE_GRATE: ("facades_tudor", 1, 0),
    InteriorWall.STAIRS: ("interior_borders", 1, 2),
}

INTERIOR_PROP_CELLS: dict[InteriorProp, SheetCell] = {
    InteriorProp.COUNTER_MUG: ("interior_furniture", 0, 0),
    InteriorProp.TAVERN_TABLE: ("interior_furniture", 0, 1),
    InteriorProp.POTION_SHELF: ("interior_furniture", 0, 2),
    InteriorProp.BED: ("interior_furniture", 1, 0),
    InteriorProp.WARDROBE: ("interior_furniture", 1, 1),
    InteriorProp.CANDLE_STAND: ("interior_furniture", 1, 2),
    InteriorProp.ALE_KEG: ("interior_special", 0, 0),
    InteriorProp.BENCH: ("interior_special", 0, 1),
    InteriorProp.ANVIL: ("interior_special", 0, 2),
    InteriorProp.WEAPON_RACK: ("interior_special", 1, 0),
    InteriorProp.WRITING_DESK: ("interior_special", 1, 1),
    InteriorProp.CAULDRON_FIRE: ("interior_special", 1, 2),
    InteriorProp.COUNTER_PLAIN: ("interior_connectors", 0, 0),
    InteriorProp.COUNTER_CORNER: ("interior_connectors", 0, 1),
    InteriorProp.BAR_SHELF: ("interior_connectors", 1, 0),
    InteriorProp.IRON_CHEST: ("interior_connectors", 1, 1),
    InteriorProp.WATER_TROUGH: ("interior_connectors", 1, 2),
    InteriorProp.DINING_TABLE: ("interior_houses", 0, 0),
    InteriorProp.ARMCHAIR: ("interior_houses", 0, 1),
    InteriorProp.KITCHEN_HUTCH: ("interior_houses", 0, 2),
    InteriorProp.POTTED_FERN: ("interior_houses", 1, 0),
    InteriorProp.WICKER_BASKET: ("interior_houses", 1, 1),
    InteriorProp.PAINTING: ("interior_houses", 1, 2),
    InteriorProp.PILLAR: ("interior_borders", 1, 1),
    InteriorProp.QUEST_BOARD: ("guild_signs", 1, 0),
    InteriorProp.GUILD_BANNER: ("guild_signs", 1, 1),
    InteriorProp.MAP_TABLE: ("guild_signs", 1, 2),
    InteriorProp.BARREL_CRATE: ("props_lights", 1, 1),
}

# Paredes e props com mascaras emissivas reais validadas em Subfase 5a
INTERIOR_EMISSIVE_WALLS: frozenset[InteriorWall] = frozenset({
    InteriorWall.TUDOR_WINDOW,
    InteriorWall.STONE_WINDOW,
    InteriorWall.FIREPLACE,
    InteriorWall.FORGE_GRATE,
})
INTERIOR_EMISSIVE_PROPS: frozenset[InteriorProp] = frozenset({
    InteriorProp.CANDLE_STAND,
    InteriorProp.CAULDRON_FIRE,
})
WALL_MOUNTED_PROPS: frozenset[InteriorProp] = frozenset({
    InteriorProp.PAINTING,
    InteriorProp.GUILD_BANNER,
})
OCCLUDING_INTERIOR_PROPS: frozenset[InteriorProp] = frozenset({
    InteriorProp.PILLAR,
})

# Matriz estrita de allowlist semantica: cada tipo de edificio so recebe mobilia coerente
ALLOWED_PROPS_BY_KIND: dict[str, frozenset[InteriorProp]] = {
    BuildingKind.HOUSE: frozenset({
        InteriorProp.DINING_TABLE, InteriorProp.ARMCHAIR, InteriorProp.KITCHEN_HUTCH,
        InteriorProp.BED, InteriorProp.WARDROBE, InteriorProp.CANDLE_STAND,
        InteriorProp.POTTED_FERN, InteriorProp.WICKER_BASKET, InteriorProp.PAINTING,
    }),
    BuildingKind.TAVERN_INN: frozenset({
        InteriorProp.COUNTER_MUG, InteriorProp.COUNTER_PLAIN, InteriorProp.BAR_SHELF,
        InteriorProp.ALE_KEG, InteriorProp.TAVERN_TABLE, InteriorProp.BENCH,
        InteriorProp.CAULDRON_FIRE, InteriorProp.CANDLE_STAND, InteriorProp.PILLAR,
        InteriorProp.BARREL_CRATE, InteriorProp.PAINTING,
    }),
    BuildingKind.BLACKSMITH: frozenset({
        InteriorProp.ANVIL, InteriorProp.WATER_TROUGH, InteriorProp.WEAPON_RACK,
        InteriorProp.COUNTER_PLAIN, InteriorProp.IRON_CHEST, InteriorProp.BARREL_CRATE,
        InteriorProp.CANDLE_STAND,
    }),
    BuildingKind.CIVIC_HALL: frozenset({
        InteriorProp.GUILD_BANNER, InteriorProp.QUEST_BOARD, InteriorProp.MAP_TABLE,
        InteriorProp.WRITING_DESK, InteriorProp.WARDROBE, InteriorProp.BENCH,
        InteriorProp.PILLAR, InteriorProp.CANDLE_STAND, InteriorProp.POTTED_FERN,
    }),
    BuildingKind.SHOP: frozenset({
        InteriorProp.COUNTER_MUG, InteriorProp.COUNTER_PLAIN, InteriorProp.POTION_SHELF,
        InteriorProp.IRON_CHEST, InteriorProp.BARREL_CRATE, InteriorProp.WRITING_DESK,
        InteriorProp.POTTED_FERN, InteriorProp.CANDLE_STAND, InteriorProp.WICKER_BASKET,
    }),
    BuildingKind.BAKERY: frozenset({
        InteriorProp.COUNTER_MUG, InteriorProp.COUNTER_PLAIN, InteriorProp.KITCHEN_HUTCH,
        InteriorProp.DINING_TABLE, InteriorProp.CAULDRON_FIRE, InteriorProp.WICKER_BASKET,
        InteriorProp.BARREL_CRATE, InteriorProp.CANDLE_STAND,
    }),
    BuildingKind.TEMPLE: frozenset({
        InteriorProp.BENCH, InteriorProp.PILLAR, InteriorProp.CANDLE_STAND,
        InteriorProp.WRITING_DESK, InteriorProp.POTTED_FERN,
    }),
    BuildingKind.GUARDHOUSE: frozenset({
        InteriorProp.WEAPON_RACK, InteriorProp.WRITING_DESK, InteriorProp.IRON_CHEST,
        InteriorProp.GUILD_BANNER, InteriorProp.BED, InteriorProp.BENCH,
        InteriorProp.CANDLE_STAND, InteriorProp.BARREL_CRATE,
    }),
    BuildingKind.CLOCK_TOWER: frozenset({
        InteriorProp.PILLAR, InteriorProp.MAP_TABLE, InteriorProp.WARDROBE,
        InteriorProp.IRON_CHEST, InteriorProp.WRITING_DESK, InteriorProp.CANDLE_STAND,
    }),
}

INTERIOR_SPECS_BY_KIND: dict[str, InteriorRoomSpec] = {
    BuildingKind.HOUSE: InteriorRoomSpec(
        11, 8, InteriorFloor.OAK, InteriorWall.TUDOR_WALL, InteriorWall.TUDOR_WINDOW,
        True, "Residencia", (0.50, 0.45, 0.40), (0.28, 0.24, 0.26),
    ),
    BuildingKind.TAVERN_INN: InteriorRoomSpec(
        15, 9, InteriorFloor.OAK, InteriorWall.TUDOR_WALL, InteriorWall.TUDOR_WINDOW,
        True, "Taverna do Sino Dourado", (0.42, 0.35, 0.30), (0.25, 0.20, 0.19),
    ),
    BuildingKind.BLACKSMITH: InteriorRoomSpec(
        13, 8, InteriorFloor.STONE, InteriorWall.STONE_WALL, InteriorWall.STONE_WINDOW,
        False, "Ferraria do Martelo", (0.36, 0.32, 0.31), (0.22, 0.18, 0.18),
    ),
    BuildingKind.CIVIC_HALL: InteriorRoomSpec(
        15, 9, InteriorFloor.STONE, InteriorWall.STONE_WALL, InteriorWall.STONE_WINDOW,
        True, "Salao da Guilda", (0.46, 0.43, 0.41), (0.26, 0.23, 0.28),
    ),
    BuildingKind.SHOP: InteriorRoomSpec(
        12, 8, InteriorFloor.OAK, InteriorWall.TUDOR_WALL, InteriorWall.TUDOR_WINDOW,
        True, "Emporio & Boticario", (0.50, 0.46, 0.41), (0.28, 0.24, 0.26),
    ),
    BuildingKind.BAKERY: InteriorRoomSpec(
        12, 8, InteriorFloor.OAK, InteriorWall.TUDOR_WALL, InteriorWall.TUDOR_WINDOW,
        False, "Padaria do Forno Quente", (0.42, 0.36, 0.31), (0.24, 0.19, 0.18),
    ),
    BuildingKind.TEMPLE: InteriorRoomSpec(
        13, 9, InteriorFloor.STONE, InteriorWall.STONE_WALL, InteriorWall.STONE_WINDOW,
        True, "Santuario da Lua", (0.44, 0.44, 0.49), (0.23, 0.24, 0.34),
    ),
    BuildingKind.GUARDHOUSE: InteriorRoomSpec(
        11, 8, InteriorFloor.STONE, InteriorWall.STONE_WALL, InteriorWall.STONE_WINDOW,
        False, "Posto da Guarda", (0.43, 0.41, 0.40), (0.24, 0.22, 0.25),
    ),
    BuildingKind.CLOCK_TOWER: InteriorRoomSpec(
        11, 9, InteriorFloor.STONE, InteriorWall.STONE_WALL, InteriorWall.STONE_WINDOW,
        True, "Torre do Campanario", (0.43, 0.42, 0.46), (0.23, 0.23, 0.30),
    ),
}
