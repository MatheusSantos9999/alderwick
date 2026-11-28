"""Ferramenta CLI geradora de assets/maps/{city_v1,tile_manifest,poi}.json (exige --force)."""

from __future__ import annotations

import argparse
import pathlib
import sys
import time

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.city import CITY_SEED, INCLUDE_POOL_DEFAULT
from src.core.canonical_json import canonical_dumps
from src.domain.world.generator import generate_city
from src.domain.world.manifest import tile_manifest_payload
from src.domain.world.schema import CityMap, CityParams

DEFAULT_MAPS_DIR: pathlib.Path = ROOT_DIR / "assets" / "maps"


def write_city_artifacts(city: CityMap, out_dir: pathlib.Path, force: bool) -> pathlib.Path:
    """Grava city_v1.json, tile_manifest.json e poi.json exigindo --force se ja existirem.

    Args:
        city: Mapa deterministico validado e assinado.
        out_dir: Diretorio de destino (padrao assets/maps).
        force: Permite sobrescrever arquivos versionados existentes.

    Returns:
        Caminho do arquivo city_v1.json salvo.
    """
    city_path = out_dir / "city_v1.json"
    if city_path.exists() and not force:
        raise FileExistsError(f"{city_path} ja existe. Passe --force para sobrescrever.")
    out_dir.mkdir(parents=True, exist_ok=True)
    city_path.write_text(canonical_dumps(city.to_signed_dict()), encoding="utf-8")
    (out_dir / "tile_manifest.json").write_text(canonical_dumps(tile_manifest_payload()), encoding="utf-8")
    (out_dir / "poi.json").write_text(canonical_dumps(city.poi_catalog.to_dict()), encoding="utf-8")
    return city_path


def build_parser() -> argparse.ArgumentParser:
    """Constroi parser CLI do gerador deterministico da cidade."""
    parser = argparse.ArgumentParser(description="Gera assets/maps/city_v1.json deterministicamente.")
    parser.add_argument("--seed", type=int, default=CITY_SEED, help="Semente inteira 64-bit da cidade.")
    parser.add_argument("--no-pool", action="store_true", help="Desativa subarea opcional The Millwash.")
    parser.add_argument("--out-dir", type=pathlib.Path, default=DEFAULT_MAPS_DIR, help="Diretorio de saida.")
    parser.add_argument("--force", action="store_true", help="Permite sobrescrever city_v1.json existente.")
    return parser


def main() -> int:
    """Executa geracao deterministica, grava artefatos e imprime hash e tempo."""
    args = build_parser().parse_args()
    params = CityParams(seed=args.seed, include_pool=False if args.no_pool else INCLUDE_POOL_DEFAULT)
    t0 = time.perf_counter()
    city = generate_city(params)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    city_path = write_city_artifacts(city, args.out_dir, args.force)
    print(f"[OK] {city_path} | tempo={elapsed_ms:.1f} ms | edificios={len(city.buildings)} | pois={len(city.poi_catalog.public_pois)}")
    print(f"SHA-256: {city.content_sha256}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
