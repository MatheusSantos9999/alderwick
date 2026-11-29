"""Constantes travadas da cidade procedural deterministica (Clock Town / Alderwick)."""

from __future__ import annotations

from enum import StrEnum

# Identidade deterministica do mapa versionado (R6-R8)
CITY_SEED: int = 20260417
CITY_SCHEMA_VERSION: int = 1
CITY_GENERATOR_VERSION: str = "2.0.0"
GOLDEN_SHA256: str | None = "327cc681bf8833c648bc68f5ff4cf7783652713ce9b7f4abc1c7b81d0d2f1980"

# Dimensoes da grade e geometria viaria (100% independentes de TILE_SIZE e resolucao)
CITY_WIDTH_TILES: int = 128
CITY_HEIGHT_TILES: int = 128
WALL_THICKNESS_TILES: int = 2
AVENUE_WIDTH_TILES: int = 5
MIN_STREET_WIDTH_TILES: int = 3
GATE_WIDTH_TILES: int = 5
BUILDING_SETBACK_TILES: int = 1
INCLUDE_POOL_DEFAULT: bool = True
CHUNK_SIZE_TILES: int = 16

# Retangulos disjuntos dos distritos no interior [2, 126) x [2, 126)
PLAZA_BOUNDS: tuple[int, int, int, int] = (44, 50, 40, 28)
CLOCK_TOWER_SIZE: tuple[int, int] = (8, 10)
DISTRICT_NORTH_BOUNDS: tuple[int, int, int, int] = (44, 2, 40, 48)
DISTRICT_SOUTH_BOUNDS: tuple[int, int, int, int] = (44, 78, 40, 48)
DISTRICT_WEST_TOP_BOUNDS: tuple[int, int, int, int] = (2, 2, 42, 100)
DISTRICT_WEST_FULL_BOUNDS: tuple[int, int, int, int] = (2, 2, 42, 124)
DISTRICT_POOL_BOUNDS: tuple[int, int, int, int] = (2, 102, 42, 24)
DISTRICT_EAST_BOUNDS: tuple[int, int, int, int] = (84, 2, 42, 124)

# Faixas das 4 avenidas cardeais (largura exata 5 tiles centrada em 63)
AVENUE_X_START: int = 61
AVENUE_Y_START: int = 61
SPAWN_TILE: tuple[int, int] = (63, 86)

# Namespaces inteiros imutaveis para rng.fork(namespace, index) — R3
NS_MACRO: int = 1001
NS_DISTRICT_NORTH: int = 2001
NS_DISTRICT_EAST: int = 2002
NS_DISTRICT_SOUTH: int = 2003
NS_DISTRICT_WEST: int = 2004
NS_DISTRICT_POOL: int = 2005
NS_DISTRICT_CENTER: int = 2006
NS_PROPS: int = 3001
NS_POI: int = 4001
NS_NPC: int = 5001

DISTRICT_NAMESPACES: dict[str, int] = {
    "CENTER": NS_DISTRICT_CENTER,
    "NORTH": NS_DISTRICT_NORTH,
    "EAST": NS_DISTRICT_EAST,
    "SOUTH": NS_DISTRICT_SOUTH,
    "WEST": NS_DISTRICT_WEST,
    "POOL": NS_DISTRICT_POOL,
}


class DistrictId(StrEnum):
    """Identificadores canonicos das secoes da cidade."""

    CENTER = "CENTER"
    NORTH = "NORTH"
    EAST = "EAST"
    SOUTH = "SOUTH"
    WEST = "WEST"
    POOL = "POOL"


class BuildingKind(StrEnum):
    """Tipos arquitetonicos de edificios com escala minima travada."""

    CLOCK_TOWER = "CLOCK_TOWER"
    HOUSE = "HOUSE"
    SHOP = "SHOP"
    BAKERY = "BAKERY"
    BLACKSMITH = "BLACKSMITH"
    TAVERN_INN = "TAVERN_INN"
    TEMPLE = "TEMPLE"
    CIVIC_HALL = "CIVIC_HALL"
    GUARDHOUSE = "GUARDHOUSE"


# Pegadas (min_w, min_h, max_w, max_h) em tiles — proporcao 2 pavimentos Hi-Bit 2D
BUILDING_FOOTPRINTS: dict[str, tuple[int, int, int, int]] = {
    BuildingKind.CLOCK_TOWER: (8, 10, 8, 10),
    BuildingKind.HOUSE: (6, 6, 8, 7),
    BuildingKind.SHOP: (6, 6, 9, 7),
    BuildingKind.BAKERY: (7, 6, 9, 7),
    BuildingKind.BLACKSMITH: (8, 6, 10, 7),
    BuildingKind.TAVERN_INN: (10, 7, 13, 8),
    BuildingKind.TEMPLE: (9, 7, 11, 8),
    BuildingKind.CIVIC_HALL: (9, 7, 11, 8),
    BuildingKind.GUARDHOUSE: (6, 5, 7, 6),
}

# Horarios de funcionamento (TimePhase) e janelas emissivas por tipo de edificio
BUILDING_OPENING_HOURS: dict[str, tuple[str, ...]] = {
    BuildingKind.CLOCK_TOWER: ("MANHA", "TARDE", "ENTARDECER", "NOITE", "MADRUGADA"),
    BuildingKind.HOUSE: ("MANHA", "TARDE", "ENTARDECER"),
    BuildingKind.SHOP: ("MANHA", "TARDE"),
    BuildingKind.BAKERY: ("MADRUGADA", "MANHA", "TARDE"),
    BuildingKind.BLACKSMITH: ("MANHA", "TARDE", "ENTARDECER"),
    BuildingKind.TAVERN_INN: ("MANHA", "TARDE", "ENTARDECER", "NOITE"),
    BuildingKind.TEMPLE: ("MANHA", "TARDE", "ENTARDECER"),
    BuildingKind.CIVIC_HALL: ("MANHA", "TARDE"),
    BuildingKind.GUARDHOUSE: ("MADRUGADA", "MANHA", "TARDE", "ENTARDECER", "NOITE"),
}

BUILDING_EMITS_LIGHT_AT: dict[str, tuple[str, ...]] = {
    BuildingKind.CLOCK_TOWER: ("ENTARDECER", "NOITE", "MADRUGADA"),
    BuildingKind.HOUSE: ("ENTARDECER", "NOITE"),
    BuildingKind.SHOP: ("ENTARDECER",),
    BuildingKind.BAKERY: ("MADRUGADA", "ENTARDECER"),
    BuildingKind.BLACKSMITH: ("MANHA", "TARDE", "ENTARDECER", "NOITE"),
    BuildingKind.TAVERN_INN: ("ENTARDECER", "NOITE", "MADRUGADA"),
    BuildingKind.TEMPLE: ("ENTARDECER", "NOITE"),
    BuildingKind.CIVIC_HALL: ("ENTARDECER",),
    BuildingKind.GUARDHOUSE: ("ENTARDECER", "NOITE", "MADRUGADA"),
}

# Paleta de cores de debug por distrito (preview PNG e overlay F2)
DISTRICT_DEBUG_RGB: dict[str, tuple[int, int, int]] = {
    DistrictId.CENTER: (212, 184, 92),
    DistrictId.NORTH: (96, 168, 102),
    DistrictId.EAST: (178, 108, 148),
    DistrictId.SOUTH: (116, 152, 204),
    DistrictId.WEST: (208, 146, 84),
    DistrictId.POOL: (78, 170, 198),
}
