"""Validador adaptado ao contorno irregular, portoes reais, caminhos planejados e atalho."""

from __future__ import annotations

from collections import deque

from config.city import BUILDING_FOOTPRINTS
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingSpec, CityMap, Rect
from src.domain.world.validators import CityValidationError, bfs_reachable
from src.domain.world.village_contour import VillageContour
from src.domain.world.village_network import VillageNetwork

MAX_DOOR_TO_ROAD_STEPS: int = 3
MAIN_SPINE_BLOCK_RECT: Rect = Rect(58, 74, 10, 10)


class VillageValidator:
    """Valida contorno irregular, portoes, acessos curtos, alcancabilidade e rota alternativa."""

    def validate(self, city: CityMap, contour: VillageContour, network: VillageNetwork) -> None:
        """Executa todas as checagens estruturais e de navegabilidade da vila v3."""
        errors: list[str] = []
        self._check_dimensions(city, errors)
        self._check_contour_walls_and_gates(city, contour, errors)
        self._check_buildings(city, contour, network, errors)
        self._check_planned_reachability(city, network, errors)
        self._check_lavadouro_alternate_route(city, network, errors)
        if errors:
            raise CityValidationError("Falha na validacao da vila v3:\n- " + "\n- ".join(errors))

    def _check_dimensions(self, city: CityMap, errors: list[str]) -> None:
        """Confirma grade exata 128x128 em todas as camadas do mapa."""
        w, h = city.params.width, city.params.height
        for name, layer in (("ground", city.ground), ("structure", city.structure), ("collision", city.collision)):
            if len(layer) != h or any(len(row) != w for row in layer):
                errors.append(f"Camada '{name}' fora de {w}x{h}")

    def _check_contour_walls_and_gates(self, city: CityMap, contour: VillageContour, errors: list[str]) -> None:
        """Verifica fechamento da muralha irregular e abertura transitavel dos 4 portoes."""
        gate_tiles = contour.gate_tile_set()
        for y in range(contour.height):
            for x in range(contour.width):
                if not contour.wall_ring[y][x]:
                    continue
                is_gate = (x, y) in gate_tiles
                if is_gate and (city.structure[y][x] != int(TileId.WALL_GATE_ARCH) or city.collision[y][x] != 0):
                    errors.append(f"Portao obstruido em ({x},{y})")
                elif not is_gate and (city.structure[y][x] != int(TileId.WALL_PERIMETER) or city.collision[y][x] != 1):
                    errors.append(f"Brecha na muralha irregular em ({x},{y})")

    def _check_buildings(
        self,
        city: CityMap,
        contour: VillageContour,
        network: VillageNetwork,
        errors: list[str],
    ) -> None:
        """Garante edificios dentro do contorno, sem sobreposicao e acesso curto a rua."""
        for i, b in enumerate(city.buildings):
            self._check_single_building(city, b, contour, network, errors)
            for other in city.buildings[i + 1 :]:
                if _rects_overlap(b.bounds, other.bounds):
                    errors.append(f"Sobreposicao entre {b.building_id} e {other.building_id}")

    def _check_single_building(
        self,
        city: CityMap,
        b: BuildingSpec,
        contour: VillageContour,
        network: VillageNetwork,
        errors: list[str],
    ) -> None:
        """Valida pegada minima, permanencia dentro do contorno e passagem curta ate via."""
        min_w, min_h, _, _ = BUILDING_FOOTPRINTS[b.kind]
        if b.bounds.w < min_w or b.bounds.h < min_h:
            errors.append(f"Edificio {b.building_id} menor que {min_w}x{min_h}")
        if not _rect_in_habitable(b.bounds, contour):
            errors.append(f"Edificio {b.building_id} fora do contorno habitavel")
        ox, oy = b.door_outside_tile
        if city.collision[oy][ox] != 0 or city.props[oy][ox] != int(TileId.EMPTY):
            errors.append(f"Entrada bloqueada em {b.building_id} ({ox},{oy})")
        elif _dist_to_planned(city.collision, network.planned_walkable, (ox, oy)) > MAX_DOOR_TO_ROAD_STEPS:
            errors.append(f"Entrada {b.building_id} sem passagem curta ate rua/patio")

    def _check_planned_reachability(self, city: CityMap, network: VillageNetwork, errors: list[str]) -> None:
        """Confirma via BFS em caminhos planejados que portas, portoes e POIs sao alcancaveis."""
        planned_col = _planned_only_collision(city, network)
        reach = bfs_reachable(planned_col, city.spawn)
        for trig in city.triggers:
            if trig.tile not in reach:
                errors.append(f"Gatilho inalcancavel por caminho planejado: {trig.trigger_id} {trig.tile}")
        for pp in city.poi_catalog.public_pois:
            if pp.tile not in reach:
                errors.append(f"POI inalcancavel por caminho planejado: {pp.poi_id} {pp.tile}")

    def _check_lavadouro_alternate_route(self, city: CityMap, network: VillageNetwork, errors: list[str]) -> None:
        """Bloqueia a Rua Comercial principal e a Praca e prova chegada ao Mercado pelo Lavadouro."""
        blocked = [list(row) for row in _planned_only_collision(city, network)]
        for rect in (MAIN_SPINE_BLOCK_RECT, network.bell_plaza):
            for y in range(rect.y, rect.y2):
                for x in range(rect.x, rect.x2):
                    blocked[y][x] = 1
        alt_reach = bfs_reachable(tuple(tuple(r) for r in blocked), city.spawn)
        market_center = (network.market_rect.x + network.market_rect.w // 2, network.market_rect.y + network.market_rect.h // 2)
        if market_center not in alt_reach:
            errors.append(f"Atalho pelo Lavadouro nao conecta Portao Sul ao Mercado {market_center}")


def _planned_only_collision(city: CityMap, network: VillageNetwork) -> tuple[tuple[int, ...], ...]:
    """Restringe caminhabilidade aos caminhos planejados + passagens curtas de portas/POIs."""
    h, w = city.params.height, city.params.width
    allowed = [list(row) for row in network.planned_walkable]
    for b in city.buildings:
        _mark_short_corridor(allowed, city.collision, network.planned_walkable, b.door_outside_tile)
    for pp in city.poi_catalog.public_pois:
        _mark_short_corridor(allowed, city.collision, network.planned_walkable, pp.tile)
    return tuple(tuple(0 if (allowed[y][x] and city.collision[y][x] == 0) else 1 for x in range(w)) for y in range(h))


def _mark_short_corridor(
    allowed: list[list[bool]],
    collision: tuple[tuple[int, ...], ...],
    planned: tuple[tuple[bool, ...], ...],
    start: tuple[int, int],
) -> None:
    """Autoriza o menor caminho (<= 3 passos) entre uma entrada/POI e a via planejada."""
    parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    q: deque[tuple[int, int, int]] = deque([(start[0], start[1], 0)])
    while q:
        cx, cy, d = q.popleft()
        if planned[cy][cx]:
            _backtrack_mark(allowed, parent, (cx, cy))
            return
        if d < MAX_DOOR_TO_ROAD_STEPS:
            _expand_short_neighbors(collision, cx, cy, d, parent, q)


def _expand_short_neighbors(
    collision: tuple[tuple[int, ...], ...],
    cx: int,
    cy: int,
    dist: int,
    parent: dict[tuple[int, int], tuple[int, int] | None],
    q: deque[tuple[int, int, int]],
) -> None:
    """Expande vizinhos livres ortogonais na busca de passagem curta."""
    h, w = len(collision), len(collision[0])
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = cx + dx, cy + dy
        if 0 <= nx < w and 0 <= ny < h and collision[ny][nx] == 0 and (nx, ny) not in parent:
            parent[(nx, ny)] = (cx, cy)
            q.append((nx, ny, dist + 1))


def _backtrack_mark(allowed: list[list[bool]], parent: dict[tuple[int, int], tuple[int, int] | None], cur: tuple[int, int] | None) -> None:
    """Marca como permitidos todos os tiles do corredor curto encontrado."""
    while cur is not None:
        allowed[cur[1]][cur[0]] = True
        cur = parent[cur]


def _dist_to_planned(
    collision: tuple[tuple[int, ...], ...],
    planned: tuple[tuple[bool, ...], ...],
    start: tuple[int, int],
) -> int:
    """Calcula distancia BFS minima em tiles caminhaveis ate um caminho planejado."""
    parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    q: deque[tuple[int, int, int]] = deque([(start[0], start[1], 0)])
    while q:
        cx, cy, d = q.popleft()
        if planned[cy][cx]:
            return d
        if d <= MAX_DOOR_TO_ROAD_STEPS:
            _expand_short_neighbors(collision, cx, cy, d, parent, q)
    return MAX_DOOR_TO_ROAD_STEPS + 1


def _rect_in_habitable(rect: Rect, contour: VillageContour) -> bool:
    """Confirma que toda a pegada do edificio esta dentro do contorno habitavel."""
    return all(contour.habitable[y][x] for y in range(rect.y, rect.y2) for x in range(rect.x, rect.x2))


def _rects_overlap(a: Rect, b: Rect) -> bool:
    """Retorna True se dois retangulos se intersectam."""
    return not (a.x2 <= b.x or b.x2 <= a.x or a.y2 <= b.y or b.y2 <= a.y)
