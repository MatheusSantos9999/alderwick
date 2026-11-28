"""Orquestrador deterministico da geracao de cidade com assinatura SHA-256 e validacao."""

from __future__ import annotations

from config.city import SPAWN_TILE
from src.core.canonical_json import sha256_canonical
from src.core.rng import DeterministicRNG
from src.domain.world.district_gen import DistrictGenerator
from src.domain.world.macro_gen import CityGrid, MacroCityBuilder
from src.domain.world.poi_gen import build_poi_catalog
from src.domain.world.schema import CityMap, CityParams, DistrictSpec
from src.domain.world.validators import CityValidator


def generate_city(params: CityParams | None = None) -> CityMap:
    """Gera a cidade completa de forma deterministica, assina SHA-256 e executa validadores.

    Args:
        params: Parametros opcionais da cidade (padrao usa CITY_SEED e config/city.py).

    Returns:
        Instancia imutavel CityMap validada e assinada com SHA-256 canonico.
    """
    cfg = params or CityParams()
    root_rng = DeterministicRNG(cfg.seed)
    grid, districts = MacroCityBuilder(cfg).build()
    DistrictGenerator(cfg, root_rng).populate_all(grid)
    city = _freeze_and_sign(cfg, grid, districts)
    CityValidator().validate(city)
    return city


def _freeze_and_sign(
    params: CityParams,
    grid: CityGrid,
    districts: tuple[DistrictSpec, ...],
) -> CityMap:
    """Congela camadas em tuplas imutaveis, ordena listas e calcula SHA-256 canonico."""
    draft = _build_city_map(params, grid, districts, "")
    digest = sha256_canonical(draft.to_content_dict())
    return _build_city_map(params, grid, districts, digest)


def _build_city_map(
    params: CityParams,
    grid: CityGrid,
    districts: tuple[DistrictSpec, ...],
    digest: str,
) -> CityMap:
    """Empacota camadas imutaveis e metadados ordenados em uma instancia CityMap."""
    buildings = tuple(sorted(grid.buildings, key=lambda b: b.building_id))
    triggers = tuple(sorted(grid.triggers, key=lambda t: t.trigger_id))
    return CityMap(
        params, SPAWN_TILE, districts, buildings, _freeze_2d(grid.ground),
        _freeze_2d(grid.structure), _freeze_2d(grid.props), _freeze_2d(grid.collision),
        _freeze_2d(grid.occluders), triggers, build_poi_catalog(grid), digest,
    )


def _freeze_2d(matrix: list[list[int]]) -> tuple[tuple[int, ...], ...]:
    """Converte matriz mutavel de inteiros em tupla 2D imutavel."""
    return tuple(tuple(row) for row in matrix)
