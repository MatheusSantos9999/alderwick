"""Carregador somente-leitura de assets/maps/city_v1.json e poi.json com verificacao SHA-256."""

from __future__ import annotations

import json
import pathlib
from typing import Any

from src.core.canonical_json import sha256_canonical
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


def load_city(city_path: pathlib.Path, poi_path: pathlib.Path) -> CityMap:
    """Carrega mapa versionado e catalogo de POIs verificando integridade SHA-256.

    Args:
        city_path: Caminho para assets/maps/city_v1.json.
        poi_path: Caminho para assets/maps/poi.json.

    Returns:
        Instancia imutavel CityMap pronta para o jogo.
    """
    raw = json.loads(city_path.read_text(encoding="utf-8"))
    poi_raw = json.loads(poi_path.read_text(encoding="utf-8"))
    expected_sha = str(raw.get("content_sha256", ""))
    content = {k: v for k, v in raw.items() if k != "content_sha256"}
    actual_sha = sha256_canonical(content)
    if actual_sha != expected_sha:
        raise ValueError(f"SHA-256 divergente em {city_path}: arquivo={expected_sha}, real={actual_sha}")
    return _hydrate_city(raw, poi_raw, expected_sha)


def _hydrate_city(raw: dict[str, Any], poi_raw: dict[str, Any], digest: str) -> CityMap:
    """Reconstroi objetos de dominio imutaveis a partir dos JSONs carregados."""
    p, layers = raw["params"], raw["layers"]
    params = CityParams(p["seed"], p["width"], p["height"], p["avenue_width"], p["street_width"], p["include_pool"], p["generator_version"])
    spawn = (int(raw["spawn"][0]), int(raw["spawn"][1]))
    return CityMap(
        params, spawn, _parse_districts(raw["districts"]), _parse_buildings(raw["buildings"]),
        _to_grid(layers["ground"]), _to_grid(layers["structure"]), _to_grid(layers["props"]),
        _to_grid(layers["collision"]), _to_grid(layers["occluders"]),
        _parse_triggers(layers["triggers"]), _parse_poi_catalog(poi_raw), digest,
    )


def _to_grid(rows: list[list[int]]) -> tuple[tuple[int, ...], ...]:
    """Converte matriz JSON de inteiros em tupla 2D imutavel."""
    return tuple(tuple(int(v) for v in row) for row in rows)


def _parse_districts(items: list[dict[str, Any]]) -> tuple[DistrictSpec, ...]:
    """Reconstroi tupla de DistrictSpec a partir do JSON."""
    return tuple(DistrictSpec(d["district_id"], d["role"], Rect(*d["bounds"])) for d in items)


def _parse_buildings(items: list[dict[str, Any]]) -> tuple[BuildingSpec, ...]:
    """Reconstroi tupla de BuildingSpec a partir do JSON."""
    return tuple(
        BuildingSpec(
            b["building_id"], b["kind"], b["district"], Rect(*b["bounds"]),
            (int(b["door_tile"][0]), int(b["door_tile"][1])),
            (int(b["door_outside_tile"][0]), int(b["door_outside_tile"][1])),
            b["door_facing"], b["interior_id"],
        )
        for b in items
    )


def _parse_triggers(items: list[dict[str, Any]]) -> tuple[TriggerSpec, ...]:
    """Reconstroi tupla de TriggerSpec a partir do JSON."""
    return tuple(TriggerSpec(t["trigger_id"], t["kind"], (int(t["tile"][0]), int(t["tile"][1])), t["target_id"]) for t in items)


def _parse_building_poi(b: dict[str, Any]) -> BuildingPoi:
    """Converte uma entrada JSON de edificio do poi.json em BuildingPoi."""
    return BuildingPoi(
        b["building_id"], b["kind"], b["district"], (int(b["door_tile"][0]), int(b["door_tile"][1])),
        b["interior_id"], tuple((int(x), int(y)) for x, y in b["home_slots"]),
        tuple((int(x), int(y)) for x, y in b["work_slots"]),
        tuple(b["opening_hours"]), tuple(b["emits_light_at"]),
    )


def _parse_poi_catalog(raw: dict[str, Any]) -> PoiCatalog:
    """Reconstroi PoiCatalog (edificios e POIs publicos) a partir de poi.json."""
    b_pois = tuple(_parse_building_poi(b) for b in raw["buildings"])
    p_pois = tuple(
        PublicPoi(p["poi_id"], p["ref_type"], p["district"], (int(p["tile"][0]), int(p["tile"][1])), int(p["capacity"]), tuple(p["tags"]))
        for p in raw["public_pois"]
    )
    return PoiCatalog(buildings=b_pois, public_pois=p_pois)
