"""Testes headless do gerador procedural da cidade, validadores, golden hash e colisao."""

from __future__ import annotations

from tests.unit_support import approx, assert_raises, make_load_tests

import os
import pathlib
import subprocess
import sys
import time


from config.city import CITY_SEED, GOLDEN_SHA256, DistrictId
from src.core.rng import DeterministicRNG
from src.domain.world.collider import CityExplorer, compute_clamped_camera
from src.domain.world.district_gen import DistrictGenerator
from src.domain.world.generator import generate_city
from src.domain.world.loader import load_city
from src.domain.world.macro_gen import MacroCityBuilder
from src.domain.world.schema import CityParams
from src.domain.world.validators import CityValidator
from tools.generate_city import write_city_artifacts

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent


def test_city_generation_determinism_golden_hash_and_speed() -> None:
    """Confirma mesmo SHA-256 em 2 execucoes, divergencia de seed, golden hash e tempo <= 2 s."""
    assert GOLDEN_SHA256 is not None, (
        "GOLDEN_SHA256 esta None: rode 'python tools/generate_city.py --force' "
        "e grave o hash gerado em config/city.py antes de comitar."
    )
    t0 = time.perf_counter()
    city_a = generate_city(CityParams(seed=CITY_SEED))
    elapsed_s = time.perf_counter() - t0
    city_b = generate_city(CityParams(seed=CITY_SEED))
    city_diff = generate_city(CityParams(seed=CITY_SEED + 77))

    assert elapsed_s <= 2.0, f"Geracao excedeu 2 s: {elapsed_s:.3f} s"
    assert city_a.content_sha256 == city_b.content_sha256
    assert city_a.content_sha256 == GOLDEN_SHA256
    assert city_a.content_sha256 != city_diff.content_sha256


def test_city_hash_identical_across_pythonhashseed_processes() -> None:
    """Garante hash identico da cidade inteira em dois processos com PYTHONHASHSEED diferentes."""
    code = "from src.domain.world.generator import generate_city; print(generate_city().content_sha256)"
    out_hashes: list[str] = []
    for hseed in ("7", "987654"):
        env = dict(os.environ, PYTHONHASHSEED=hseed)
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, env=env)
        out_hashes.append(proc.stdout.strip())
    assert out_hashes[0] == out_hashes[1] == GOLDEN_SHA256


def test_altering_north_district_does_not_change_south_district() -> None:
    """Confirma que mudar a geracao do distrito Norte nao altera os dados do distrito Sul."""
    params = CityParams(seed=CITY_SEED)
    grid_a, _ = MacroCityBuilder(params).build()
    DistrictGenerator(params, DeterministicRNG(params.seed)).populate_all(grid_a)
    south_a = [b.to_dict() for b in grid_a.buildings if b.district == DistrictId.SOUTH]

    grid_b, _ = MacroCityBuilder(params).build()
    gen_b = DistrictGenerator(params, DeterministicRNG(params.seed))
    gen_b._populate_south(grid_b, DeterministicRNG(params.seed).fork(2003, 0))
    south_b = [b.to_dict() for b in grid_b.buildings if b.district == DistrictId.SOUTH]

    assert len(south_a) >= 2
    assert south_a == south_b


def test_city_validators_pass_with_and_without_pool_and_force_guard(tmp_path: pathlib.Path) -> None:
    """Valida geracao com e sem POOL, carregador com SHA-256 e trava --force."""
    city_pool = generate_city(CityParams(seed=CITY_SEED, include_pool=True))
    city_no_pool = generate_city(CityParams(seed=CITY_SEED, include_pool=False))
    CityValidator().validate(city_pool)
    CityValidator().validate(city_no_pool)

    assert any(d.district_id == DistrictId.POOL for d in city_pool.districts)
    assert all(d.district_id != DistrictId.POOL for d in city_no_pool.districts)

    city_file = write_city_artifacts(city_pool, tmp_path, force=False)
    with assert_raises(FileExistsError):
        write_city_artifacts(city_pool, tmp_path, force=False)
    loaded = load_city(city_file, tmp_path / "poi.json")
    assert loaded.content_sha256 == city_pool.content_sha256


def test_versioned_city_json_and_explorer_collision_and_camera() -> None:
    """Carrega assets/maps/city_v1.json versionado, testa colisao deslizante e camera."""
    city = load_city(ROOT_DIR / "assets" / "maps" / "city_v1.json", ROOT_DIR / "assets" / "maps" / "poi.json")
    assert city.content_sha256 == GOLDEN_SHA256
    explorer = CityExplorer(city)
    start_x, start_y = explorer.x, explorer.y
    explorer.move(1.0, 0.0, 0.1)
    assert explorer.x > start_x and explorer.y == approx(start_y)

    # Tenta atravessar a muralha norte (y=0..1 solido): deve parar antes do solido
    explorer.x, explorer.y = 10.0 * 64.0, 2.6 * 64.0
    explorer.move(0.0, -1.0, 1.0)
    assert explorer.tile_coords[1] >= 2

    cx, cy = compute_clamped_camera(10.0, 10.0, 960.0, 540.0, 8192.0, 8192.0)
    assert (cx, cy) == (0.0, 0.0)


load_tests = make_load_tests(globals())
