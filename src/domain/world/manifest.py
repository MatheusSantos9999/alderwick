"""Manifesto semantico de tiles para geracao procedural, placeholders e plug de arte."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any


class TileId(IntEnum):
    """IDs inteiros canonicos de tiles semanticos nas camadas do mapa."""

    EMPTY = 0
    GROUND_GRASS = 1
    GROUND_DIRT = 2
    GROUND_COBBLE = 3
    GROUND_PLAZA = 4
    GROUND_WATER = 5
    GROUND_BRIDGE = 6
    GROUND_SIDEWALK = 7
    GROUND_STEP_STONES = 8
    GROUND_STAIRS = 9
    WALL_PERIMETER = 10
    WALL_GATE_ARCH = 11
    WALL_STONE_FRONT = 12
    WALL_TUDOR_FRONT = 13
    ROOF_TERRACOTTA = 14
    ROOF_SLATE = 15
    CLOCK_TOWER_BODY = 16
    CLOCK_TOWER_FACE = 17
    DOOR_SINGLE = 18
    DOOR_DOUBLE = 19
    PROP_FOUNTAIN = 30
    PROP_BENCH = 31
    PROP_STALL = 32
    PROP_TREE = 33
    PROP_CRATE = 34
    PROP_SIGN = 35
    PROP_LAUNDRY_DOCK = 36
    PROP_WOOD_SHED = 37
    PROP_HANDCART = 38
    PROP_IRON_FENCE = 39


@dataclass(frozen=True)
class TileDefinition:
    """Metadados semanticos, fisicos e visuais de um tipo de tile do manifesto."""

    tile_id: int
    semantic_name: str
    layer: str
    solid: bool
    occludes_light: bool
    placeholder_rgb: tuple[int, int, int]
    visual_description: str
    autotile_variants: tuple[str, ...]
    asset_sheet_hint: str

    def to_dict(self) -> dict[str, Any]:
        """Serializa a definicao do tile em dicionario JSON canonico.

        Returns:
            Dicionario composto apenas por tipos canonicos (sem float).
        """
        return {
            "tile_id": int(self.tile_id), "semantic_name": self.semantic_name, "layer": self.layer,
            "solid": self.solid, "occludes_light": self.occludes_light,
            "placeholder_rgb": list(self.placeholder_rgb), "visual_description": self.visual_description,
            "autotile_variants": list(self.autotile_variants), "asset_sheet_hint": self.asset_sheet_hint,
        }


def _ground_defs() -> tuple[TileDefinition, ...]:
    """Retorna definicoes dos tiles da camada ground."""
    return (
        *_ground_base_defs(),
        TileDefinition(TileId.GROUND_STEP_STONES, "GROUND_STEP_STONES", "ground", False, False, (124, 146, 98), "Pedras de passo sobre grama de parques e jardins", ("stepping",), "tileset_ground_water"),
        TileDefinition(TileId.GROUND_STAIRS, "GROUND_STAIRS", "ground", False, False, (164, 156, 142), "Degraus de pedra em acessos de pracas e cais", ("steps",), "tileset_walls_borders"),
    )


def _ground_base_defs() -> tuple[TileDefinition, ...]:
    """Retorna definicoes base de grama, terra, rua, praca, agua e ponte."""
    return (
        TileDefinition(TileId.GROUND_GRASS, "GROUND_GRASS", "ground", False, False, (76, 128, 66), "Grama medieval de parque e jardins", ("plain", "tuft", "clover"), "tileset_ground_water"),
        TileDefinition(TileId.GROUND_DIRT, "GROUND_DIRT", "ground", False, False, (146, 114, 78), "Trilha de terra batida", ("plain", "edge"), "tileset_ground_water"),
        TileDefinition(TileId.GROUND_COBBLE, "GROUND_COBBLE", "ground", False, False, (124, 120, 116), "Paralelepipedo de ruas e avenidas", ("plain", "moss"), "tileset_ground_water"),
        TileDefinition(TileId.GROUND_PLAZA, "GROUND_PLAZA", "ground", False, False, (158, 150, 138), "Lajes de pedra da Praca Central e Hub Sul", ("flagstone", "border"), "tileset_ground_water"),
        TileDefinition(TileId.GROUND_WATER, "GROUND_WATER", "ground", True, False, (46, 112, 158), "Agua do lago e corrego (The Millwash)", ("frame0", "frame1", "shore"), "tileset_ground_water"),
        TileDefinition(TileId.GROUND_BRIDGE, "GROUND_BRIDGE", "ground", False, False, (132, 92, 58), "Tablado de ponte de madeira sobre agua", ("vertical", "horizontal"), "tileset_walls_borders"),
        TileDefinition(TileId.GROUND_SIDEWALK, "GROUND_SIDEWALK", "ground", False, False, (142, 136, 128), "Calcada de pedra junto as fachadas", ("straight", "corner"), "tileset_ground_water"),
    )


def _wall_and_roof_defs() -> tuple[TileDefinition, ...]:
    """Retorna definicoes de muralhas, fachadas e telhados."""
    return (
        TileDefinition(TileId.WALL_PERIMETER, "WALL_PERIMETER", "structure", True, True, (98, 94, 88), "Muralha externa de pedra da cidade", ("top", "body", "base"), "tileset_walls_borders"),
        TileDefinition(TileId.WALL_GATE_ARCH, "WALL_GATE_ARCH", "structure", False, False, (164, 144, 108), "Arco de portao cardeal transitavel", ("north", "south", "east", "west"), "tileset_walls_borders"),
        TileDefinition(TileId.WALL_STONE_FRONT, "WALL_STONE_FRONT", "structure", True, False, (148, 140, 128), "Fachada terrea de pedra calcarea (face sul)", ("plain", "forge_window"), "tileset_facades_tudor"),
        TileDefinition(TileId.WALL_TUDOR_FRONT, "WALL_TUDOR_FRONT", "structure", True, True, (206, 190, 158), "Fachada Tudor de reboco e vigas de carvalho", ("plain", "window_lit", "shutter"), "tileset_facades_tudor"),
        TileDefinition(TileId.ROOF_TERRACOTTA, "ROOF_TERRACOTTA", "structure", True, True, (166, 74, 52), "Telhado de telhas de barro terracota", ("slope", "ridge"), "tileset_roofs_belfry"),
        TileDefinition(TileId.ROOF_SLATE, "ROOF_SLATE", "structure", True, True, (74, 92, 118), "Telhado de ardosia azul-escura", ("slope", "ridge"), "tileset_roofs_belfry"),
    )


def _structure_defs() -> tuple[TileDefinition, ...]:
    """Retorna definicoes completas de estruturas, torre do relogio e portas."""
    return (
        *_wall_and_roof_defs(),
        TileDefinition(TileId.CLOCK_TOWER_BODY, "CLOCK_TOWER_BODY", "structure", True, True, (132, 128, 120), "Alvenaria gotica da Torre do Relogio", ("lancet", "belfry"), "tileset_roofs_belfry"),
        TileDefinition(TileId.CLOCK_TOWER_FACE, "CLOCK_TOWER_FACE", "structure", True, False, (222, 194, 96), "Mostrador Astronomico da Lua de Prata", ("clock_dial",), "tileset_roofs_belfry"),
        TileDefinition(TileId.DOOR_SINGLE, "DOOR_SINGLE", "structure", True, False, (112, 72, 42), "Porta simples de carvalho voltada para rua", ("closed", "open"), "sprites_doors"),
        TileDefinition(TileId.DOOR_DOUBLE, "DOOR_DOUBLE", "structure", True, False, (142, 92, 48), "Porta dupla em arco gotico (taverna/torre/templo)", ("closed", "open"), "sprites_doors"),
    )


def _prop_defs() -> tuple[TileDefinition, ...]:
    """Retorna definicoes completas dos props urbanos exteriores."""
    return (
        *_prop_core_defs(),
        TileDefinition(TileId.PROP_WOOD_SHED, "PROP_WOOD_SHED", "props", True, False, (128, 92, 60), "Abrigo coberto de lenha em quintais e oficinas", ("shed",), "sprites_exterior_landmarks"),
        TileDefinition(TileId.PROP_HANDCART, "PROP_HANDCART", "props", True, False, (144, 108, 68), "Carroca de carga estacionada no mercado", ("cart",), "sprites_exterior_landmarks"),
        TileDefinition(TileId.PROP_IRON_FENCE, "PROP_IRON_FENCE", "props", True, False, (112, 118, 126), "Grade de pedra e ferro delimitando santuarios", ("fence",), "tileset_walls_borders"),
    )


def _prop_core_defs() -> tuple[TileDefinition, ...]:
    """Retorna definicoes dos props urbanos basicos de praca, mercado e parque."""
    return (
        TileDefinition(TileId.PROP_FOUNTAIN, "PROP_FOUNTAIN", "props", True, False, (96, 178, 212), "Fonte de pedra ornamental da praca", ("basin",), "sprites_props_lights"),
        TileDefinition(TileId.PROP_BENCH, "PROP_BENCH", "props", False, False, (152, 108, 64), "Banco de madeira e ferro para descanso", ("horizontal",), "sprites_props_lights"),
        TileDefinition(TileId.PROP_STALL, "PROP_STALL", "props", True, False, (194, 66, 62), "Barraca listrada do mercado Cheapside", ("awning",), "sprites_props_lights"),
        TileDefinition(TileId.PROP_TREE, "PROP_TREE", "props", True, True, (48, 104, 52), "Arvore frondosa de parque/praca", ("canopy",), "tileset_ground_water"),
        TileDefinition(TileId.PROP_CRATE, "PROP_CRATE", "props", True, False, (158, 118, 70), "Conjunto de barris e caixotes de carga", ("cluster",), "sprites_props_lights"),
        TileDefinition(TileId.PROP_SIGN, "PROP_SIGN", "props", False, False, (218, 180, 74), "Placa indicativa e quadro de avisos", ("post",), "sprites_guild_signs"),
        TileDefinition(TileId.PROP_LAUNDRY_DOCK, "PROP_LAUNDRY_DOCK", "props", False, False, (166, 146, 118), "Deque de lavanderia junto a agua", ("dock",), "sprites_exterior_landmarks"),
    )


def build_tile_manifest() -> tuple[TileDefinition, ...]:
    """Retorna o manifesto completo e ordenado de tiles semanticos de Alderwick.

    Returns:
        Tupla imutavel de TileDefinition ordenada por tile_id.
    """
    all_defs = (*_ground_defs(), *_structure_defs(), *_prop_defs())
    return tuple(sorted(all_defs, key=lambda item: item.tile_id))


def tile_color_lookup() -> dict[int, tuple[int, int, int]]:
    """Constroi tabela tile_id -> RGB placeholder para visualizador e preview PNG.

    Returns:
        Dicionario inteiro para tripla RGB (0..255).
    """
    return {item.tile_id: item.placeholder_rgb for item in build_tile_manifest()}


def tile_manifest_payload() -> dict[str, Any]:
    """Monta payload JSON canonico pronto para salvar assets/maps/tile_manifest.json.

    Returns:
        Dicionario canonico com versao e lista ordenada de definicoes.
    """
    return {"manifest_version": 1, "tiles": [item.to_dict() for item in build_tile_manifest()]}
