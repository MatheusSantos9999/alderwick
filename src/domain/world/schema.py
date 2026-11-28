"""Esquemas puros do mapa procedural da cidade, edificios, gatilhos e catalogo de POIs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config.city import (
    AVENUE_WIDTH_TILES,
    CITY_GENERATOR_VERSION,
    CITY_HEIGHT_TILES,
    CITY_SCHEMA_VERSION,
    CITY_SEED,
    CITY_WIDTH_TILES,
    INCLUDE_POOL_DEFAULT,
    MIN_STREET_WIDTH_TILES,
)


@dataclass(frozen=True)
class Rect:
    """Retangulo inteiro alinhado a grade de tiles (x, y, w, h)."""

    x: int
    y: int
    w: int
    h: int

    @property
    def x2(self) -> int:
        """Retorna limite direito exclusivo (x + w)."""
        return self.x + self.w

    @property
    def y2(self) -> int:
        """Retorna limite inferior exclusivo (y + h)."""
        return self.y + self.h

    def contains(self, tx: int, ty: int) -> bool:
        """Verifica se o tile (tx, ty) pertence ao retangulo."""
        return self.x <= tx < self.x2 and self.y <= ty < self.y2

    def to_list(self) -> list[int]:
        """Converte o retangulo para lista canonica [x, y, w, h]."""
        return [self.x, self.y, self.w, self.h]


@dataclass(frozen=True)
class CityParams:
    """Parametros deterministas que governam a geracao da cidade."""

    seed: int = CITY_SEED
    width: int = CITY_WIDTH_TILES
    height: int = CITY_HEIGHT_TILES
    avenue_width: int = AVENUE_WIDTH_TILES
    street_width: int = MIN_STREET_WIDTH_TILES
    include_pool: bool = INCLUDE_POOL_DEFAULT
    generator_version: str = CITY_GENERATOR_VERSION

    def to_dict(self) -> dict[str, Any]:
        """Serializa parametros da geracao em dicionario canonico."""
        return {
            "seed": self.seed,
            "width": self.width,
            "height": self.height,
            "avenue_width": self.avenue_width,
            "street_width": self.street_width,
            "include_pool": self.include_pool,
            "generator_version": self.generator_version,
        }


@dataclass(frozen=True)
class DistrictSpec:
    """Definicao de um distrito da cidade com sua area retangular."""

    district_id: str
    role: str
    bounds: Rect

    def to_dict(self) -> dict[str, Any]:
        """Serializa o distrito em dicionario canonico."""
        return {"district_id": self.district_id, "role": self.role, "bounds": self.bounds.to_list()}


@dataclass(frozen=True)
class BuildingSpec:
    """Edificio gerado com pegada minima, porta voltada para rua e interior reservado."""

    building_id: str
    kind: str
    district: str
    bounds: Rect
    door_tile: tuple[int, int]
    door_outside_tile: tuple[int, int]
    door_facing: str
    interior_id: str

    def to_dict(self) -> dict[str, Any]:
        """Serializa o edificio em dicionario JSON canonico."""
        return {
            "building_id": self.building_id,
            "kind": self.kind,
            "district": self.district,
            "bounds": self.bounds.to_list(),
            "door_tile": [self.door_tile[0], self.door_tile[1]],
            "door_outside_tile": [self.door_outside_tile[0], self.door_outside_tile[1]],
            "door_facing": self.door_facing,
            "interior_id": self.interior_id,
        }


@dataclass(frozen=True)
class TriggerSpec:
    """Gatilho interativo posicionado no mapa (porta, portao ou distrito)."""

    trigger_id: str
    kind: str
    tile: tuple[int, int]
    target_id: str

    def to_dict(self) -> dict[str, Any]:
        """Serializa o gatilho em dicionario canonico."""
        return {
            "trigger_id": self.trigger_id,
            "kind": self.kind,
            "tile": [self.tile[0], self.tile[1]],
            "target_id": self.target_id,
        }


@dataclass(frozen=True)
class BuildingPoi:
    """Entrada de edificio no catalogo poi.json para agendas de NPCs e janelas emissivas."""

    building_id: str
    kind: str
    district: str
    door_tile: tuple[int, int]
    interior_id: str
    home_slots: tuple[tuple[int, int], ...]
    work_slots: tuple[tuple[int, int], ...]
    opening_hours: tuple[str, ...]
    emits_light_at: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serializa entrada de edificio do catalogo poi.json."""
        return {
            "building_id": self.building_id, "kind": self.kind, "district": self.district,
            "door_tile": [self.door_tile[0], self.door_tile[1]], "interior_id": self.interior_id,
            "home_slots": [[x, y] for x, y in self.home_slots],
            "work_slots": [[x, y] for x, y in self.work_slots],
            "opening_hours": list(self.opening_hours), "emits_light_at": list(self.emits_light_at),
        }


@dataclass(frozen=True)
class PublicPoi:
    """Ponto de interesse publico acessivel para rotina e interacao de NPCs."""

    poi_id: str
    ref_type: str
    district: str
    tile: tuple[int, int]
    capacity: int
    tags: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serializa POI publico em dicionario canonico."""
        return {
            "poi_id": self.poi_id,
            "ref_type": self.ref_type,
            "district": self.district,
            "tile": [self.tile[0], self.tile[1]],
            "capacity": self.capacity,
            "tags": list(self.tags),
        }


@dataclass(frozen=True)
class PoiCatalog:
    """Catalogo completo salvo em assets/maps/poi.json."""

    buildings: tuple[BuildingPoi, ...]
    public_pois: tuple[PublicPoi, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serializa catalogo de POIs em estrutura canonica."""
        return {
            "poi_schema_version": 1,
            "buildings": [b.to_dict() for b in self.buildings],
            "public_pois": [p.to_dict() for p in self.public_pois],
        }


@dataclass(frozen=True)
class CityMap:
    """Representacao imutavel completa da cidade deterministica (city_v1.json)."""

    params: CityParams
    spawn: tuple[int, int]
    districts: tuple[DistrictSpec, ...]
    buildings: tuple[BuildingSpec, ...]
    ground: tuple[tuple[int, ...], ...]
    structure: tuple[tuple[int, ...], ...]
    props: tuple[tuple[int, ...], ...]
    collision: tuple[tuple[int, ...], ...]
    occluders: tuple[tuple[int, ...], ...]
    triggers: tuple[TriggerSpec, ...]
    poi_catalog: PoiCatalog
    content_sha256: str

    def to_content_dict(self) -> dict[str, Any]:
        """Retorna payload canonico sem content_sha256 para assinatura deterministica.

        Returns:
            Dicionario JSON canonico contendo todas as camadas e metadados.
        """
        return {
            "schema_version": CITY_SCHEMA_VERSION,
            "generator_version": self.params.generator_version,
            "seed": self.params.seed,
            "params": self.params.to_dict(),
            "spawn": [self.spawn[0], self.spawn[1]],
            "districts": [d.to_dict() for d in self.districts],
            "buildings": [b.to_dict() for b in self.buildings],
            "layers": self._layers_dict(),
        }

    def to_signed_dict(self) -> dict[str, Any]:
        """Retorna payload final de city_v1.json incluindo content_sha256.

        Returns:
            Dicionario pronto para gravacao em disco.
        """
        payload = self.to_content_dict()
        payload["content_sha256"] = self.content_sha256
        return payload

    def district_at(self, tx: int, ty: int) -> str:
        """Retorna o district_id que contem o tile (tx, ty) ou 'WALL'."""
        for dist in self.districts:
            if dist.bounds.contains(tx, ty):
                return dist.district_id
        return "WALL"

    def _layers_dict(self) -> dict[str, Any]:
        """Serializa as 6 camadas do mapa em listas puras de inteiros e gatilhos."""
        return {
            "ground": [list(row) for row in self.ground],
            "structure": [list(row) for row in self.structure],
            "props": [list(row) for row in self.props],
            "collision": [list(row) for row in self.collision],
            "occluders": [list(row) for row in self.occluders],
            "triggers": [t.to_dict() for t in self.triggers],
        }
