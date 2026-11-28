"""Validadores rigidos da cidade procedural (qualquer violacao lanca erro fatal)."""

from __future__ import annotations

from collections import deque

from config.city import (
    AVENUE_WIDTH_TILES,
    AVENUE_X_START,
    AVENUE_Y_START,
    BUILDING_FOOTPRINTS,
    WALL_THICKNESS_TILES,
)
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingSpec, CityMap, Rect


class CityValidationError(ValueError):
    """Excecao fatal lancada quando qualquer invariante da cidade falha."""


def bfs_reachable(collision: tuple[tuple[int, ...], ...], start: tuple[int, int]) -> set[tuple[int, int]]:
    """Executa flood-fill BFS deterministico sobre celulas livres a partir de start.

    Args:
        collision: Grade 2D de colisao (0=livre, 1=solido).
        start: Tile inicial (x, y) do spawn.

    Returns:
        Conjunto de todos os tiles (x, y) alcancaveis.
    """
    h, w = len(collision), len(collision[0])
    sx, sy = start
    if not (0 <= sx < w and 0 <= sy < h) or collision[sy][sx] != 0:
        return set()
    visited: set[tuple[int, int]] = {start}
    queue: deque[tuple[int, int]] = deque([start])
    while queue:
        cx, cy = queue.popleft()
        _enqueue_neighbors(collision, w, h, cx, cy, visited, queue)
    return visited


def _enqueue_neighbors(
    collision: tuple[tuple[int, ...], ...],
    w: int,
    h: int,
    cx: int,
    cy: int,
    visited: set[tuple[int, int]],
    queue: deque[tuple[int, int]],
) -> None:
    """Adiciona vizinhos cardeais transitaveis ainda nao visitados a fila BFS."""
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = cx + dx, cy + dy
        if 0 <= nx < w and 0 <= ny < h and collision[ny][nx] == 0 and (nx, ny) not in visited:
            visited.add((nx, ny))
            queue.append((nx, ny))


class CityValidator:
    """Executa bateria completa de validacoes obrigatorias sobre um CityMap."""

    def validate(self, city: CityMap) -> None:
        """Valida grade, edificios, muralha, ruas, POIs e conectividade BFS completa.

        Args:
            city: Mapa gerado a verificar.
        """
        errors: list[str] = []
        self._check_dimensions(city, errors)
        self._check_buildings(city, errors)
        self._check_perimeter_wall(city, errors)
        self._check_avenues_and_corridors(city, errors)
        self._check_reachability_and_pois(city, errors)
        if errors:
            raise CityValidationError("Falha na validacao da cidade:\n- " + "\n- ".join(errors))

    def _check_dimensions(self, city: CityMap, errors: list[str]) -> None:
        """Garante que todas as 5 grades 2D tem exatamente width x height."""
        w, h = city.params.width, city.params.height
        for name, layer in (
            ("ground", city.ground), ("structure", city.structure), ("props", city.props),
            ("collision", city.collision), ("occluders", city.occluders),
        ):
            if len(layer) != h or any(len(row) != w for row in layer):
                errors.append(f"Camada '{name}' fora da dimensao {w}x{h}")

    def _check_buildings(self, city: CityMap, errors: list[str]) -> None:
        """Valida limites internos, pegada minima por tipo e zero sobreposicao entre edificios."""
        w, h, t = city.params.width, city.params.height, WALL_THICKNESS_TILES
        for i, b in enumerate(city.buildings):
            self._check_single_building(b, w, h, t, errors)
            for other in city.buildings[i + 1 :]:
                if _rects_overlap(b.bounds, other.bounds):
                    errors.append(f"Sobreposicao entre {b.building_id} e {other.building_id}")

    def _check_single_building(self, b: BuildingSpec, w: int, h: int, wall_t: int, errors: list[str]) -> None:
        """Verifica que um edificio esta dentro da muralha e respeita a pegada minima."""
        r = b.bounds
        if r.x < wall_t or r.y < wall_t or r.x2 > w - wall_t or r.y2 > h - wall_t:
            errors.append(f"Edificio {b.building_id} invade muralha/borda")
        min_w, min_h, _, _ = BUILDING_FOOTPRINTS[b.kind]
        if r.w < min_w or r.h < min_h:
            errors.append(f"Edificio {b.building_id} ({b.kind}) menor que minimo {min_w}x{min_h}")

    def _check_perimeter_wall(self, city: CityMap, errors: list[str]) -> None:
        """Garante muralha externa 100% fechada exceto nos 4 portoes cardeais."""
        w, h, t = city.params.width, city.params.height, WALL_THICKNESS_TILES
        for y in range(h):
            for x in range(w):
                if not (x < t or x >= w - t or y < t or y >= h - t):
                    continue
                self._check_wall_cell(city, x, y, errors)

    def _check_wall_cell(self, city: CityMap, x: int, y: int, errors: list[str]) -> None:
        """Verifica se celula de perimetro e muralha solida ou portao aberto valido."""
        is_gate = _is_gate_tile(x, y, city.params.width, city.params.height)
        tile = city.structure[y][x]
        col = city.collision[y][x]
        if is_gate and (tile != int(TileId.WALL_GATE_ARCH) or col != 0):
            errors.append(f"Portao obstruido em ({x},{y})")
        elif not is_gate and (tile != int(TileId.WALL_PERIMETER) or col != 1):
            errors.append(f"Brecha na muralha em ({x},{y})")

    def _check_avenues_and_corridors(self, city: CityMap, errors: list[str]) -> None:
        """Confirma que avenidas cardeais mantem 5 tiles livres e props nao bloqueiam portas."""
        for x in range(AVENUE_X_START, AVENUE_X_START + AVENUE_WIDTH_TILES):
            if city.collision[3][x] != 0 or city.collision[city.params.height - 4][x] != 0:
                errors.append(f"Avenida Norte/Sul estreitada na coluna {x}")
        for y in range(AVENUE_Y_START, AVENUE_Y_START + AVENUE_WIDTH_TILES):
            if city.collision[y][3] != 0 or city.collision[y][city.params.width - 4] != 0:
                errors.append(f"Avenida Leste/Oeste estreitada na linha {y}")
        for b in city.buildings:
            ox, oy = b.door_outside_tile
            if city.collision[oy][ox] != 0 or city.props[oy][ox] != int(TileId.EMPTY):
                errors.append(f"Porta bloqueada em {b.building_id} ({ox},{oy})")

    def _check_reachability_and_pois(self, city: CityMap, errors: list[str]) -> None:
        """Confirma via BFS que spawn alcanca portas, distritos, portoes e todos os POIs."""
        reach = bfs_reachable(city.collision, city.spawn)
        if not reach:
            errors.append(f"Spawn invalido ou bloqueado em {city.spawn}")
            return
        self._check_districts_and_triggers_reachable(city, reach, errors)
        self._check_poi_catalog_reachable(city, reach, errors)

    def _check_districts_and_triggers_reachable(
        self,
        city: CityMap,
        reach: set[tuple[int, int]],
        errors: list[str],
    ) -> None:
        """Verifica conectividade de todos os distritos, portas e portoes a partir do spawn."""
        for dist in city.districts:
            if not any(dist.bounds.contains(x, y) for x, y in reach):
                errors.append(f"Distrito desconectado: {dist.district_id}")
        for trig in city.triggers:
            if trig.tile not in reach:
                errors.append(f"Gatilho inalcancavel: {trig.trigger_id} em {trig.tile}")

    def _check_poi_catalog_reachable(
        self,
        city: CityMap,
        reach: set[tuple[int, int]],
        errors: list[str],
    ) -> None:
        """Verifica integridade referencial e alcancabilidade de todos os POIs do catalogo."""
        valid_ids = {b.building_id for b in city.buildings}
        for bp in city.poi_catalog.buildings:
            if bp.building_id not in valid_ids:
                errors.append(f"BuildingPoi orfao: {bp.building_id}")
            for slot in (bp.door_tile, *bp.home_slots, *bp.work_slots):
                if slot not in reach:
                    errors.append(f"Slot POI inalcancavel em {bp.building_id}: {slot}")
        for pp in city.poi_catalog.public_pois:
            if pp.tile not in reach:
                errors.append(f"POI publico inalcancavel: {pp.poi_id} em {pp.tile}")


def _rects_overlap(a: Rect, b: Rect) -> bool:
    """Retorna True se dois retangulos inteiros compartilham ao menos 1 tile."""
    return a.x < b.x2 and b.x < a.x2 and a.y < b.y2 and b.y < a.y2


def _is_gate_tile(x: int, y: int, w: int, h: int) -> bool:
    """Retorna True se (x, y) pertence a abertura oficial de um dos 4 portoes cardeais."""
    in_x = AVENUE_X_START <= x < AVENUE_X_START + AVENUE_WIDTH_TILES
    in_y = AVENUE_Y_START <= y < AVENUE_Y_START + AVENUE_WIDTH_TILES
    t = WALL_THICKNESS_TILES
    return (in_x and (y < t or y >= h - t)) or (in_y and (x < t or x >= w - t))
