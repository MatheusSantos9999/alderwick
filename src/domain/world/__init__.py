"""Subdominio puro de mundo procedural deterministico, POIs, validadores e loader."""

from src.domain.world.generator import generate_city
from src.domain.world.heightmap import build_city_heightmap, build_city_occluder_grid
from src.domain.world.loader import load_city
from src.domain.world.manifest import TileDefinition, TileId, build_tile_manifest, tile_color_lookup, tile_manifest_payload
from src.domain.world.schema import (
    BuildingPoi,
    BuildingSpec,
    CityMap,
    CityParams,
    DistrictSpec,
    PoiCatalog,
    PublicPoi,
    Rect,
    TriggerSpec,
)
from src.domain.world.validators import CityValidationError, CityValidator, bfs_reachable

__all__ = [
    "BuildingPoi",
    "BuildingSpec",
    "CityMap",
    "CityParams",
    "CityValidationError",
    "CityValidator",
    "DistrictSpec",
    "PoiCatalog",
    "PublicPoi",
    "Rect",
    "TileDefinition",
    "TileId",
    "TriggerSpec",
    "bfs_reachable",
    "build_city_heightmap",
    "build_city_occluder_grid",
    "build_tile_manifest",
    "generate_city",
    "load_city",
    "tile_color_lookup",
    "tile_manifest_payload",
]
