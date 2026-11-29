"""Orquestrador da vila procedural v3 (contorno irregular + rede viaria + BSP + validador)."""

from __future__ import annotations

from dataclasses import dataclass

from config.city import CITY_SEED
from src.core.canonical_json import sha256_canonical
from src.core.rng import DeterministicRNG
from src.domain.world.macro_gen import CityGrid
from src.domain.world.poi_gen import build_poi_catalog
from src.domain.world.schema import CityMap, CityParams
from src.domain.world.village_contour import VillageContour, apply_contour_to_grid, build_village_contour
from src.domain.world.village_districts import VillageDistrictBuilder
from src.domain.world.village_network import VillageNetwork, build_and_rasterize_network
from src.domain.world.village_validator import VillageValidator

VILLAGE_GENERATOR_VERSION: str = "3.0.0"
NS_VILLAGE_EXTERIOR: int = 7004


@dataclass(frozen=True)
class VillageBundle:
    """Pacote completo da vila v3 com mapa assinado, contorno irregular e rede viaria."""

    city: CityMap
    contour: VillageContour
    network: VillageNetwork


def generate_village(seed: int = CITY_SEED) -> VillageBundle:
    """Gera a vila v3 de forma 100% deterministica, valida contorno/atalho e assina SHA-256.

    Args:
        seed: Semente inteira 64-bit.

    Returns:
        VillageBundle contendo CityMap validado, contorno irregular e rede viaria.
    """
    params = CityParams(seed=seed, generator_version=VILLAGE_GENERATOR_VERSION)
    contour = build_village_contour(seed)
    grid = CityGrid(params.width, params.height)
    apply_contour_to_grid(grid, contour, DeterministicRNG(seed).fork(NS_VILLAGE_EXTERIOR, 0))
    network = build_and_rasterize_network(grid, contour)
    VillageDistrictBuilder(contour, network, seed).populate(grid)
    city = _freeze_and_sign_village(params, grid, contour, network)
    VillageValidator().validate(city, contour, network)
    return VillageBundle(city, contour, network)


def _freeze_and_sign_village(
    params: CityParams,
    grid: CityGrid,
    contour: VillageContour,
    network: VillageNetwork,
) -> CityMap:
    """Congela camadas da vila em CityMap imutavel e calcula SHA-256 canonico."""
    draft = _pack_city_map(params, grid, contour, network, "")
    digest = sha256_canonical(draft.to_content_dict())
    return _pack_city_map(params, grid, contour, network, digest)


def _pack_city_map(
    params: CityParams,
    grid: CityGrid,
    contour: VillageContour,
    network: VillageNetwork,
    digest: str,
) -> CityMap:
    """Empacota camadas ordenadas da vila em instancia CityMap compativel com o motor."""
    buildings = tuple(sorted(grid.buildings, key=lambda b: b.building_id))
    triggers = tuple(sorted(grid.triggers, key=lambda t: t.trigger_id))
    return CityMap(
        params, contour.spawn_tile, network.districts, buildings,
        tuple(tuple(r) for r in grid.ground), tuple(tuple(r) for r in grid.structure),
        tuple(tuple(r) for r in grid.props), tuple(tuple(r) for r in grid.collision),
        tuple(tuple(r) for r in grid.occluders), triggers, build_poi_catalog(grid), digest,
    )
