"""Testes headless do arco solar/lunar (CelestialState) e do heightmap 512x512 da cidade."""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

from config.city import BuildingKind
from config.lighting import (
    HEIGHT_CLOCK_TOWER,
    HEIGHT_GROUND,
    HEIGHT_HOUSE_SMALL,
    HEIGHT_WALL_PERIMETER,
    HEIGHTMAP_SUBTILES,
)
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.heightmap import build_city_heightmap, build_city_occluder_grid
from src.domain.world.loader import load_city

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent


def test_sun_shadow_rotates_west_to_north_to_east_and_shortens_at_noon() -> None:
    """Confirma sombras longas p/ Oeste de manha, curtas ao meio-dia e longas p/ Leste a tarde."""
    dawn = celestial_at(GameClock(start_minute=390.0))   # 06:30
    noon = celestial_at(GameClock(start_minute=750.0))   # 12:30
    dusk = celestial_at(GameClock(start_minute=1110.0))  # 18:30

    assert dawn.body == "SUN" and noon.body == "SUN" and dusk.body == "SUN"
    # Manha: sol a Leste (+X) -> sombra cai para Oeste (-X)
    assert dawn.light_dir_3d[0] > 0.5 and dawn.shadow_dir_2d[0] < -0.5
    # Meio-dia: sol alto ao Sul (+Y) -> sombra curta apontando ao Norte (-Y)
    assert abs(noon.shadow_dir_2d[0]) < 0.1 and noon.shadow_dir_2d[1] < -0.9
    assert noon.shadow_length_scale < 0.55
    # Por do sol: sol a Oeste (-X) -> sombra cai para Leste (+X)
    assert dusk.light_dir_3d[0] < -0.5 and dusk.shadow_dir_2d[0] > 0.5
    # Sombras nas extremidades do dia sao claramente mais longas que ao meio-dia
    assert dawn.shadow_length_scale > noon.shadow_length_scale * 2.0
    assert dusk.shadow_length_scale > noon.shadow_length_scale * 2.0


def test_moon_arc_wraps_smoothly_across_midnight_and_fades_at_horizon() -> None:
    """Valida continuidade lunar em 23:59 -> 00:01 e transicao suave sem salto no horizonte."""
    before_mid = celestial_at(GameClock(start_minute=1439.0))
    at_mid = celestial_at(GameClock(start_minute=0.0))
    after_mid = celestial_at(GameClock(start_minute=1.0))
    noon = celestial_at(GameClock(start_minute=750.0))

    assert before_mid.body == "MOON" and at_mid.body == "MOON" and after_mid.body == "MOON"
    assert at_mid.shadow_strength < noon.shadow_strength
    assert abs(before_mid.shadow_dir_2d[0] - at_mid.shadow_dir_2d[0]) < 0.02
    assert abs(after_mid.shadow_dir_2d[0] - at_mid.shadow_dir_2d[0]) < 0.02
    assert abs(before_mid.shadow_strength - at_mid.shadow_strength) < 0.02

    # Exatamente na passagem de horizonte (19:30 e 19:45), forca e zero (sem pop!)
    assert celestial_at(GameClock(start_minute=1170.0)).shadow_strength == pytest.approx(0.0)
    assert celestial_at(GameClock(start_minute=1185.0)).shadow_strength == pytest.approx(0.0)


def test_city_heightmap_and_occluder_grid_match_512_city_anatomy() -> None:
    """Valida alturas fisicas (Torre > Taverna > Casa > Chao) e oclusores binarios 512x512."""
    city = load_city(ROOT_DIR / "assets" / "maps" / "city_v1.json", ROOT_DIR / "assets" / "maps" / "poi.json")
    hmap = build_city_heightmap(city)
    occ = build_city_occluder_grid(city)
    sub = HEIGHTMAP_SUBTILES

    assert hmap.shape == (512, 512) and hmap.dtype == np.uint8
    assert occ.shape == (512, 512) and set(np.unique(occ).tolist()).issubset({0, 255})

    # Spawn livre tem altura 0 e zero oclusao
    sx, sy = city.spawn
    assert int(hmap[sy * sub, sx * sub]) == HEIGHT_GROUND
    assert int(occ[sy * sub, sx * sub]) == 0

    # Muralha norte (tile 10, 0) tem altura de muralha e oclusao 255
    assert int(hmap[0, 10 * sub]) == HEIGHT_WALL_PERIMETER
    assert int(occ[0, 10 * sub]) == 255

    # Torre do Relogio e a estrutura mais alta; Taverna mais alta que casa comum
    tower = next(b for b in city.buildings if b.kind == BuildingKind.CLOCK_TOWER)
    tavern = next(b for b in city.buildings if b.kind == BuildingKind.TAVERN_INN)
    house = next(b for b in city.buildings if b.kind == BuildingKind.HOUSE)
    h_tower = int(hmap[(tower.bounds.y + 1) * sub, (tower.bounds.x + 2) * sub])
    h_tavern = int(hmap[(tavern.bounds.y + 1) * sub, (tavern.bounds.x + 2) * sub])
    h_house = int(hmap[(house.bounds.y + 1) * sub, (house.bounds.x + 2) * sub])
    assert h_tower == HEIGHT_CLOCK_TOWER
    assert h_tower > h_tavern > h_house == HEIGHT_HOUSE_SMALL
