"""Registro canonico de folhas Hi-Bit 2D, coordenadas de celulas e mapeamentos semanticos."""

from __future__ import annotations

from dataclasses import dataclass

from config.city import BuildingKind
from config.world import DOOR_HEIGHT_PX, DOOR_WIDTH_PX, TILE_SIZE

# Celula padrao (row, col) em uma folha do atlas
CellCoord = tuple[int, int]
SheetCell = tuple[str, int, int]


@dataclass(frozen=True)
class SheetSpec:
    """Metadados de caminho e grade nativa de uma folha PNG do jogo."""

    key: str
    rel_path: str
    cell_w: int = TILE_SIZE
    cell_h: int = TILE_SIZE
    emissive_rel_path: str | None = None


# Todas as 15 folhas processadas e suas respectivas mascaras emissivas validadas
ASSET_SHEETS: tuple[SheetSpec, ...] = (
    SheetSpec("ground_water", "assets/tilesets/ground_water/tileset_ground_water.png"),
    SheetSpec("walls_borders", "assets/tilesets/walls_borders/tileset_walls_borders.png"),
    SheetSpec("facades_tudor", "assets/tilesets/facades_tudor/tileset_facades_tudor.png", TILE_SIZE, TILE_SIZE, "assets/tilesets/emissives/tileset_facades_tudor_emissive.png"),
    SheetSpec("roofs_belfry", "assets/tilesets/roofs_belfry/tileset_roofs_belfry.png", TILE_SIZE, TILE_SIZE, "assets/tilesets/emissives/tileset_roofs_belfry_emissive.png"),
    SheetSpec("doors", "assets/sprites/doors/sprites_doors.png", DOOR_WIDTH_PX, DOOR_HEIGHT_PX, "assets/sprites/emissives/sprites_doors_emissive.png"),
    SheetSpec("props_lights", "assets/sprites/props_lights/sprites_props_lights.png", TILE_SIZE, TILE_SIZE, "assets/sprites/emissives/sprites_props_lights_emissive.png"),
    SheetSpec("exterior_landmarks", "assets/sprites/exterior_landmarks/sprites_exterior_landmarks.png"),
    SheetSpec("dock_connectors", "assets/sprites/exterior_landmarks/sprites_dock_connectors.png"),
    SheetSpec("guild_signs", "assets/sprites/guild/sprites_guild_signs.png", TILE_SIZE, TILE_SIZE, "assets/sprites/emissives/sprites_guild_signs_emissive.png"),
    SheetSpec("interior_arch", "assets/tilesets/interior/tileset_interior_arch.png", TILE_SIZE, TILE_SIZE, "assets/tilesets/emissives/tileset_interior_arch_emissive.png"),
    SheetSpec("interior_borders", "assets/tilesets/interior/tileset_interior_borders.png"),
    SheetSpec("interior_furniture", "assets/sprites/interior_furniture/sprites_interior_furniture.png", TILE_SIZE, TILE_SIZE, "assets/sprites/emissives/sprites_interior_furniture_emissive.png"),
    SheetSpec("interior_special", "assets/sprites/interior_furniture/sprites_interior_special.png", TILE_SIZE, TILE_SIZE, "assets/sprites/emissives/sprites_interior_special_emissive.png"),
    SheetSpec("interior_connectors", "assets/sprites/interior_furniture/sprites_interior_connectors.png", TILE_SIZE, TILE_SIZE, "assets/sprites/emissives/sprites_interior_connectors_emissive.png"),
    SheetSpec("interior_houses", "assets/sprites/interior_furniture/sprites_interior_houses.png", TILE_SIZE, TILE_SIZE, "assets/sprites/emissives/sprites_interior_houses_emissive.png"),
)

# Coordenadas de tiles exteriores (tileset_ground_water)
CELL_GRASS_TUFT: SheetCell = ("ground_water", 0, 0)
CELL_GRASS_CLOVER: SheetCell = ("ground_water", 0, 1)
CELL_DIRT: SheetCell = ("ground_water", 0, 2)
CELL_COBBLE: SheetCell = ("ground_water", 0, 3)
CELL_PLAZA: SheetCell = ("ground_water", 1, 0)
CELL_SIDEWALK: SheetCell = ("ground_water", 1, 1)
CELL_EDGE_GRASS_DIRT: SheetCell = ("ground_water", 1, 2)
CELL_EDGE_DIRT_COBBLE: SheetCell = ("ground_water", 1, 3)
CELL_WATER_FRAMES: tuple[SheetCell, ...] = (
    ("ground_water", 2, 0), ("ground_water", 2, 1), ("ground_water", 2, 2), ("ground_water", 2, 3),
)
CELL_WATER_BANK_S: SheetCell = ("ground_water", 3, 0)
CELL_WATER_BANK_N: SheetCell = ("ground_water", 3, 1)
CELL_WATER_BANK_E: SheetCell = ("ground_water", 3, 2)
CELL_STEP_STONES: SheetCell = ("ground_water", 3, 3)

# Muralhas, portoes, cais e pontes (tileset_walls_borders / sprites_dock_connectors)
CELL_WALL_TOP: SheetCell = ("walls_borders", 0, 0)
CELL_WALL_BODY: SheetCell = ("walls_borders", 0, 1)
CELL_WALL_BASE: SheetCell = ("walls_borders", 0, 2)
CELL_GATE_PILLAR: SheetCell = ("walls_borders", 0, 3)
CELL_CURB_H: SheetCell = ("walls_borders", 1, 0)
CELL_CURB_V: SheetCell = ("walls_borders", 1, 1)
CELL_STAIRS: SheetCell = ("walls_borders", 1, 2)
CELL_IRON_FENCE: SheetCell = ("walls_borders", 1, 3)
CELL_QUAY_NORTH: SheetCell = ("walls_borders", 2, 0)
CELL_BRIDGE_PLANKS: SheetCell = ("walls_borders", 2, 2)
CELL_DOCK_VERT: SheetCell = ("dock_connectors", 1, 0)
CELL_DOCK_STEPS: SheetCell = ("dock_connectors", 1, 2)

# Fachadas Tudor, forja, telhados e Torre do Relogio
CELL_STONE_WALL: SheetCell = ("facades_tudor", 0, 0)
CELL_TUDOR_WALL: SheetCell = ("facades_tudor", 0, 1)
CELL_TUDOR_WIN_LIT: SheetCell = ("facades_tudor", 0, 2)
CELL_FORGE_GRATE: SheetCell = ("facades_tudor", 1, 0)
CELL_TUDOR_WIN_SHUT: SheetCell = ("facades_tudor", 1, 1)
CELL_ROOF_TERRA_SLOPE: SheetCell = ("roofs_belfry", 0, 0)
CELL_ROOF_TERRA_RIDGE: SheetCell = ("roofs_belfry", 0, 1)
CELL_ROOF_SLATE: SheetCell = ("roofs_belfry", 0, 2)
CELL_TOWER_LANCET: SheetCell = ("roofs_belfry", 1, 0)
CELL_TOWER_DIAL: SheetCell = ("roofs_belfry", 1, 1)
CELL_TOWER_BELL: SheetCell = ("roofs_belfry", 1, 2)

# Portas (96x144) e escalas proporcionais em tiles
CELL_DOOR_SINGLE_CLOSED: SheetCell = ("doors", 0, 0)
CELL_DOOR_SINGLE_OPEN: SheetCell = ("doors", 0, 1)
CELL_DOOR_DOUBLE_CLOSED: SheetCell = ("doors", 1, 0)
CELL_DOOR_DOUBLE_OPEN: SheetCell = ("doors", 1, 1)
DOOR_SINGLE_TILE_SIZE: tuple[float, float] = (1.15, 1.725)
DOOR_DOUBLE_TILE_SIZE: tuple[float, float] = (1.5, 2.25)
DOOR_PROXIMITY_TILES: float = 1.65

# Props exteriores e iluminacao urbana
CELL_LAMP_FRAMES: tuple[SheetCell, ...] = (("props_lights", 0, 0), ("props_lights", 0, 1))
CELL_BRAZIER: SheetCell = ("props_lights", 0, 2)
CELL_STALL: SheetCell = ("props_lights", 1, 0)
CELL_CRATE: SheetCell = ("props_lights", 1, 1)
CELL_SIGN_TAVERN: SheetCell = ("props_lights", 1, 2)
CELL_FOUNTAIN: SheetCell = ("exterior_landmarks", 0, 0)
CELL_BENCH: SheetCell = ("exterior_landmarks", 0, 1)
CELL_TREE: SheetCell = ("exterior_landmarks", 0, 2)
CELL_LAUNDRY_DOCK: SheetCell = ("exterior_landmarks", 1, 0)
CELL_WOOD_SHED: SheetCell = ("exterior_landmarks", 1, 1)
CELL_HANDCART: SheetCell = ("exterior_landmarks", 1, 2)
CELL_SIGN_GUILD: SheetCell = ("guild_signs", 0, 0)
CELL_SIGN_BLACKSMITH: SheetCell = ("guild_signs", 0, 1)
CELL_SIGN_SHOP: SheetCell = ("guild_signs", 0, 2)
CELL_NOTICE_BOARD: SheetCell = ("guild_signs", 1, 0)
CELL_GUILD_BANNER: SheetCell = ("guild_signs", 1, 1)

# Placa exterior estritamente coerente por BuildingKind (casas nao recebem placa comercial)
BUILDING_EXTERIOR_SIGN: dict[str, SheetCell] = {
    BuildingKind.TAVERN_INN: CELL_SIGN_TAVERN,
    BuildingKind.CIVIC_HALL: CELL_SIGN_GUILD,
    BuildingKind.BLACKSMITH: CELL_SIGN_BLACKSMITH,
    BuildingKind.SHOP: CELL_SIGN_SHOP,
    BuildingKind.GUARDHOUSE: CELL_GUILD_BANNER,
}

# Constantes de animacao urbana e proporcao visual de props altos
LAMP_ANIM_HZ: float = 4.0
WATER_ANIM_HZ: float = 2.0
TREE_VISUAL_SCALE: float = 1.28
SIGN_VISUAL_SCALE: float = 0.85
LAMP_VISUAL_SCALE: float = 1.15
PLAZA_LAMP_LIGHT_RADIUS_TILES: float = 4.4
PLAZA_LAMP_LIGHT_INTENSITY: float = 1.15
PLAZA_LAMP_PHASES: tuple[str, ...] = ("ENTARDECER", "NOITE", "MADRUGADA")
