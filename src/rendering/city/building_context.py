"""Indice visual contextual de edificios, janelas, forjas, placas e lampioes urbanos."""

from __future__ import annotations

from dataclasses import dataclass

from config.assets import BUILDING_EXTERIOR_SIGN, SheetCell
from config.city import BuildingKind
from src.domain.world.emissive_lights import StreetLightAnchor, compute_plaza_light_anchors
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingSpec, CityMap


@dataclass(frozen=True)
class BuildingVisualMeta:
    """Metadados visuais derivados de um BuildingSpec sem alterar city_v1.json."""

    spec: BuildingSpec
    emits_light_at: tuple[str, ...]
    window_tiles: tuple[tuple[int, int], ...]
    forge_tile: tuple[int, int] | None
    sign_tile: tuple[int, int] | None
    sign_cell: SheetCell | None
    is_double_door: bool


def _compute_window_tiles(city: CityMap, spec: BuildingSpec, is_double: bool) -> tuple[tuple[int, int], ...]:
    """Seleciona colunas simetricas em 1 ou 2 pavimentos Tudor sem colidir com a porta."""
    rect, door_x, y1 = spec.bounds, spec.door_tile[0], spec.bounds.y2 - 2
    if spec.kind == BuildingKind.CLOCK_TOWER or y1 < rect.y or city.structure[y1][door_x] != int(TileId.WALL_TUDOR_FRONT):
        return ()
    cols = _symmetric_window_cols(rect, door_x, 2 if is_double else 1)
    wins = [(tx, y1) for tx in cols]
    if y1 - 1 >= rect.y and city.structure[y1 - 1][door_x] == int(TileId.WALL_TUDOR_FRONT):
        wins.extend((tx, y1 - 1) for tx in (cols if is_double else sorted(set(cols) | {door_x})))
    return tuple(wins)


def _symmetric_window_cols(rect: object, door_x: int, clearance: int) -> list[int]:
    """Retorna pares de colunas estritamente espelhados em torno da porta."""
    max_d = min(door_x - (rect.x + 1), (rect.x2 - 2) - door_x)
    cols: list[int] = []
    for dist in range(clearance, max_d + 1, 2):
        cols.extend((door_x - dist, door_x + dist))
    if not cols and rect.w >= 4:
        return [rect.x + 1, rect.x2 - 2]
    return sorted(cols)


def _compute_forge_tile(spec: BuildingSpec) -> tuple[int, int] | None:
    """Posiciona a grelha de forja acesa na base de pedra exclusiva da ferraria."""
    if spec.kind != BuildingKind.BLACKSMITH:
        return None
    fx = spec.door_tile[0] - 2 if spec.door_tile[0] - 2 >= spec.bounds.x + 1 else spec.door_tile[0] - 1
    return (fx, spec.bounds.y2 - 1) if fx >= spec.bounds.x else None


def _compute_sign_tile(spec: BuildingSpec, is_double: bool) -> tuple[tuple[int, int] | None, SheetCell | None]:
    """Escolhe posicao e sprite da placa pendurada coerente com o BuildingKind."""
    cell = BUILDING_EXTERIOR_SIGN.get(spec.kind)
    if cell is None:
        return (None, None)
    offset = 2 if is_double else 1
    sx = spec.door_tile[0] + offset
    if sx >= spec.bounds.x2:
        sx = spec.door_tile[0] - offset
    return ((sx, spec.bounds.y2 - 1), cell) if sx >= spec.bounds.x else (None, None)


class CityBuildingContext:
    """Lookup rapido O(1) de predios, janelas, forjas, placas e lampioes por tile."""

    def __init__(self, city: CityMap) -> None:
        """Indexa todos os edificios do mapa e metadados de emissao do PoiCatalog.

        Args:
            city: Mapa completo carregado de city_v1.json e poi.json.
        """
        self._tile_owner: dict[tuple[int, int], BuildingVisualMeta] = {}
        self._window_tiles: set[tuple[int, int]] = set()
        self._forge_tiles: set[tuple[int, int]] = set()
        self._metas: list[BuildingVisualMeta] = []
        self._clock_tower: BuildingVisualMeta | None = None
        self._street_lights = compute_plaza_light_anchors(city)
        self._index_buildings(city)

    @property
    def buildings(self) -> tuple[BuildingVisualMeta, ...]:
        """Retorna metadados visuais de todos os edificios da cidade."""
        return tuple(self._metas)

    @property
    def clock_tower(self) -> BuildingVisualMeta | None:
        """Retorna metadados visuais da Torre do Relogio central, se existir."""
        return self._clock_tower

    @property
    def street_lights(self) -> tuple[StreetLightAnchor, ...]:
        """Retorna lampioes e braseiros decorativos posicionados na praca e hub."""
        return self._street_lights

    def owner_at(self, tx: int, ty: int) -> BuildingVisualMeta | None:
        """Retorna o edificio que ocupa o tile (tx, ty), ou None."""
        return self._tile_owner.get((tx, ty))

    def is_window_tile(self, tx: int, ty: int) -> bool:
        """Indica se a celula Tudor (tx, ty) possui janela arquitetonica."""
        return (tx, ty) in self._window_tiles

    def is_forge_tile(self, tx: int, ty: int) -> bool:
        """Indica se a celula de pedra (tx, ty) e a grelha da forja do ferreiro."""
        return (tx, ty) in self._forge_tiles

    def _index_buildings(self, city: CityMap) -> None:
        """Constroi indices espaciais combinando BuildingSpec com emits_light_at."""
        emits_map = {bp.building_id: bp.emits_light_at for bp in city.poi_catalog.buildings}
        for spec in city.buildings:
            meta = self._build_meta(city, spec, emits_map.get(spec.building_id, ()))
            self._register_meta(meta)

    def _build_meta(self, city: CityMap, spec: BuildingSpec, emits: tuple[str, ...]) -> BuildingVisualMeta:
        """Calcula janelas, forja e placa coerentes para um unico edificio."""
        dx, dy = spec.door_tile
        is_double = city.structure[dy][dx] == int(TileId.DOOR_DOUBLE)
        wins = _compute_window_tiles(city, spec, is_double)
        forge = _compute_forge_tile(spec)
        sign_xy, sign_cell = _compute_sign_tile(spec, is_double)
        return BuildingVisualMeta(spec, emits, wins, forge, sign_xy, sign_cell, is_double)

    def _register_meta(self, meta: BuildingVisualMeta) -> None:
        """Preenche os mapas O(1) de propriedade, janelas, forjas e torre."""
        self._metas.append(meta)
        if meta.spec.kind == BuildingKind.CLOCK_TOWER:
            self._clock_tower = meta
        self._window_tiles.update(meta.window_tiles)
        if meta.forge_tile is not None:
            self._forge_tiles.add(meta.forge_tile)
        r = meta.spec.bounds
        for ty in range(r.y, r.y2):
            for tx in range(r.x, r.x2):
                self._tile_owner[(tx, ty)] = meta
