"""Rede hierarquica de vias, pracas e atalho do Lavadouro desenhada antes dos lotes."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from config.city import DistrictId
from src.domain.world.macro_gen import CityGrid
from src.domain.world.manifest import TileId
from src.domain.world.schema import DistrictSpec, PublicPoi, Rect
from src.domain.world.village_contour import VillageContour

BELL_PLAZA_RECT: Rect = Rect(52, 53, 23, 20)
MARKET_RECT: Rect = Rect(27, 50, 17, 14)
LAVADOURO_WATER_RECTS: tuple[Rect, ...] = (Rect(26, 82, 19, 8), Rect(29, 80, 14, 2), Rect(30, 90, 12, 2))
LAVADOURO_BRIDGE_RECT: Rect = Rect(34, 80, 4, 12)
COMMERCIAL_SPINE_X: int = 61


class RoadTier(StrEnum):
    """Hierarquia viaria inspirada em Parish & Muller (2001) e Chen et al. (2008)."""

    PRIMARY = "PRIMARY"
    LOCAL = "LOCAL"
    SHORTCUT = "SHORTCUT"


@dataclass(frozen=True)
class RoadNode:
    """No semantico do grafo viario (portao, praca, mercado, lavadouro ou patio)."""

    node_id: str
    tile: tuple[int, int]
    kind: str


@dataclass(frozen=True)
class RoadEdge:
    """Segmento viario ortogonal com hierarquia, largura e pavimento definidos."""

    edge_id: str
    start_id: str
    end_id: str
    tier: RoadTier
    width: int
    waypoints: tuple[tuple[int, int], ...]
    ground_tile: TileId = TileId.GROUND_COBBLE


@dataclass(frozen=True)
class VillageNetwork:
    """Rede completa de ruas, pracas e mascara de caminhos planejados da vila v3."""

    nodes: tuple[RoadNode, ...]
    edges: tuple[RoadEdge, ...]
    planned_walkable: tuple[tuple[bool, ...], ...]
    districts: tuple[DistrictSpec, ...]
    bell_plaza: Rect
    market_rect: Rect


def build_and_rasterize_network(grid: CityGrid, contour: VillageContour) -> VillageNetwork:
    """Constroi a rede viaria em grafo, rasteriza vias/pracas/lavadouro e retorna mascara."""
    nodes = _build_network_nodes(contour)
    edges = _build_network_edges(nodes)
    planned = [[False] * contour.width for _ in range(contour.height)]
    _mark_gates_planned(planned, contour)
    _rasterize_edges(grid, contour, edges, planned)
    _rasterize_plazas_and_courtyards(grid, planned)
    _rasterize_lavadouro(grid, planned)
    districts = _build_village_districts()
    return VillageNetwork(nodes, edges, tuple(tuple(r) for r in planned), districts, BELL_PLAZA_RECT, MARKET_RECT)


STATIC_VILLAGE_NODES: tuple[RoadNode, ...] = (
    RoadNode("south_court", (63, 102), "HUB"), RoadNode("commercial_junction", (63, 88), "JUNCTION"),
    RoadNode("bell_plaza", (63, 66), "PLAZA"), RoadNode("market", (36, 59), "MARKET"),
    RoadNode("lavadouro_east", (47, 88), "SHORTCUT"), RoadNode("lavadouro_south", (36, 94), "SHORTCUT"),
    RoadNode("lavadouro_north", (36, 76), "SHORTCUT"), RoadNode("tavern_square", (86, 61), "NODE"),
    RoadNode("temple_entry", (102, 57), "NODE"), RoadNode("north_park", (65, 36), "PARK"),
    RoadNode("north_court_w", (44, 36), "COURTYARD"), RoadNode("north_court_e", (84, 36), "COURTYARD"),
    RoadNode("se_court", (86, 88), "COURTYARD"),
)


def _build_network_nodes(contour: VillageContour) -> tuple[RoadNode, ...]:
    """Combina os 4 portoes reais do contorno com os nos internos do percurso jogavel."""
    gates = tuple(RoadNode(f"{g.label}_gate", g.interior_entry, "GATE") for g in contour.gates)
    return (*gates, *STATIC_VILLAGE_NODES)


def _build_network_edges(nodes: tuple[RoadNode, ...]) -> tuple[RoadEdge, ...]:
    """Conecta nos em vias principais, ruas locais e atalho real pelo Lavadouro."""
    p = {n.node_id: n.tile for n in nodes}
    return (*_primary_and_shortcut_edges(p), *_local_loop_edges(p))


def _primary_and_shortcut_edges(p: dict[str, tuple[int, int]]) -> tuple[RoadEdge, ...]:
    """Retorna arestas primarias (Portao Sul -> Praca -> Mercado) e atalho do Lavadouro."""
    return (
        RoadEdge("e_south_spine", "south_gate", "bell_plaza", RoadTier.PRIMARY, 5, (p["south_gate"], p["south_court"], p["commercial_junction"], (63, 72))),
        RoadEdge("e_plaza_market", "bell_plaza", "market", RoadTier.PRIMARY, 4, ((52, 59), (44, 59), p["market"])),
        RoadEdge("e_market_west", "market", "west_gate", RoadTier.PRIMARY, 4, ((27, 56), p["west_gate"])),
        RoadEdge("e_plaza_east", "bell_plaza", "east_gate", RoadTier.PRIMARY, 4, ((74, 61), p["tavern_square"], (96, 61), p["east_gate"])),
        RoadEdge("e_plaza_north", "bell_plaza", "north_gate", RoadTier.PRIMARY, 4, ((65, 53), p["north_park"], p["north_gate"])),
        RoadEdge("e_lav_from_comm", "commercial_junction", "lavadouro_south", RoadTier.SHORTCUT, 3, ((61, 88), (48, 88), (48, 94), p["lavadouro_south"])),
        RoadEdge("e_lav_to_market", "lavadouro_north", "market", RoadTier.SHORTCUT, 3, (p["lavadouro_north"], (36, 63))),
    )


def _local_loop_edges(p: dict[str, tuple[int, int]]) -> tuple[RoadEdge, ...]:
    """Retorna ruas locais de bairro formando malha sem becos cegos."""
    return (
        RoadEdge("e_north_west_loop", "north_park", "market", RoadTier.LOCAL, 3, (p["north_park"], p["north_court_w"], (27, 36), (27, 41), (44, 41), (44, 49))),
        RoadEdge("e_north_east_loop", "north_park", "tavern_square", RoadTier.LOCAL, 3, (p["north_park"], p["north_court_e"], (94, 36), (94, 61))),
        RoadEdge("e_north_back_lane", "north_court_w", "north_court_e", RoadTier.LOCAL, 2, ((34, 36), (34, 24), (92, 24), (92, 36))),
        RoadEdge("e_se_loop", "commercial_junction", "tavern_square", RoadTier.LOCAL, 3, ((65, 88), p["se_court"], (95, 88), (95, 63))),
        RoadEdge("e_se_south_lane", "commercial_junction", "se_court", RoadTier.LOCAL, 2, ((65, 97), (95, 97), (95, 88))),
        RoadEdge("e_temple_lane", "tavern_square", "temple_entry", RoadTier.LOCAL, 3, ((95, 61), (102, 61), p["temple_entry"])),
    )


def _mark_gates_planned(planned: list[list[bool]], contour: VillageContour) -> None:
    """Marca aberturas dos 4 portoes e seus acessos imediatos como caminhos planejados."""
    for g in contour.gates:
        for gx, gy in g.wall_tiles:
            planned[gy][gx] = True
        ex, ey = g.interior_entry
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if contour.habitable[ey + dy][ex + dx]:
                    planned[ey + dy][ex + dx] = True


def _rasterize_edges(
    grid: CityGrid,
    contour: VillageContour,
    edges: tuple[RoadEdge, ...],
    planned: list[list[bool]],
) -> None:
    """Desenha todas as vias do grafo sobre a grade antes da divisao em lotes."""
    for edge in edges:
        for a, b in zip(edge.waypoints, edge.waypoints[1:]):
            _paint_segment(grid, contour, a, b, edge.width, edge.ground_tile, planned)


def _paint_segment(
    grid: CityGrid,
    contour: VillageContour,
    a: tuple[int, int],
    b: tuple[int, int],
    width: int,
    tile: TileId,
    planned: list[list[bool]],
) -> None:
    """Rasteriza segmento ortogonal de a ate b respeitando o contorno habitavel."""
    half = width // 2
    x0, x1 = min(a[0], b[0]) - half, max(a[0], b[0]) + (width - half - 1)
    y0, y1 = min(a[1], b[1]) - half, max(a[1], b[1]) + (width - half - 1)
    for y in range(max(0, y0), min(grid.height, y1 + 1)):
        for x in range(max(0, x0), min(grid.width, x1 + 1)):
            if contour.habitable[y][x]:
                grid.ground[y][x], grid.collision[y][x] = int(tile), 0
                planned[y][x] = True


PLAZA_RECTS: tuple[tuple[Rect, TileId], ...] = (
    (Rect(58, 99, 11, 8), TileId.GROUND_PLAZA), (Rect(53, 97, 21, 2), TileId.GROUND_SIDEWALK),
    (Rect(53, 104, 21, 2), TileId.GROUND_SIDEWALK), (Rect(53, 85, 21, 2), TileId.GROUND_SIDEWALK),
    (BELL_PLAZA_RECT, TileId.GROUND_COBBLE), (Rect(54, 55, 19, 16), TileId.GROUND_PLAZA),
    (MARKET_RECT, TileId.GROUND_COBBLE), (Rect(26, 49, 18, 1), TileId.GROUND_SIDEWALK),
    (Rect(28, 51, 15, 12), TileId.GROUND_PLAZA), (Rect(80, 59, 16, 6), TileId.GROUND_PLAZA),
    (Rect(80, 75, 16, 4), TileId.GROUND_PLAZA), (Rect(36, 33, 16, 6), TileId.GROUND_SIDEWALK),
    (Rect(74, 33, 16, 6), TileId.GROUND_SIDEWALK),
)


def _rasterize_plazas_and_courtyards(grid: CityGrid, planned: list[list[bool]]) -> None:
    """Desenha Praca do Campanario, Mercado, Hub Sul, Largo da Taverna e patios residenciais."""
    for rect, tile in PLAZA_RECTS:
        _fill_planned(grid, rect, tile, planned)
    _paint_plaza_mouth_stairs(grid, planned)


def _paint_plaza_mouth_stairs(grid: CityGrid, planned: list[list[bool]]) -> None:
    """Adiciona degraus horizontais nos limiares N/S e soleiras de pedra nos acessos L/O."""
    for rect in (Rect(61, 73, 5, 1), Rect(34, 64, 4, 1)):
        _fill_planned(grid, rect, TileId.GROUND_STAIRS, planned)
    for rect in (Rect(59, 87, 1, 3), Rect(51, 58, 1, 4)):
        _fill_planned(grid, rect, TileId.GROUND_SIDEWALK, planned)


def _rasterize_lavadouro(grid: CityGrid, planned: list[list[bool]]) -> None:
    """Desenha a bacia do Lavadouro, calcada de contorno, ponte de madeira e doca."""
    _fill_planned(grid, Rect(24, 76, 25, 20), TileId.GROUND_SIDEWALK, planned)
    for w_rect in LAVADOURO_WATER_RECTS:
        grid.fill_ground(w_rect, TileId.GROUND_WATER, solid=True)
        for y in range(w_rect.y, w_rect.y2):
            for x in range(w_rect.x, w_rect.x2):
                planned[y][x] = False
    _fill_planned(grid, LAVADOURO_BRIDGE_RECT, TileId.GROUND_BRIDGE, planned)
    _decorate_lavadouro_edges(grid)


def _decorate_lavadouro_edges(grid: CityGrid) -> None:
    """Adiciona escada, doca de lavanderia na margem seca, abrigo de lenha, bancos e arvores."""
    grid.ground[78][31] = int(TileId.GROUND_STAIRS)
    grid.set_prop(31, 79, TileId.PROP_LAUNDRY_DOCK, solid=False)
    for px, py, prop in ((27, 78, TileId.PROP_WOOD_SHED), (28, 78, TileId.PROP_CRATE), (43, 78, TileId.PROP_BENCH), (31, 93, TileId.PROP_BENCH)):
        grid.set_prop(px, py, prop, solid=prop != TileId.PROP_BENCH)
    for tx, ty in ((25, 77), (25, 92), (46, 80), (46, 92)):
        grid.set_prop(tx, ty, TileId.PROP_TREE, solid=True, occlude=True)
    grid.public_pois.append(PublicPoi("pool_laundry", "POOL_SPOT", DistrictId.POOL, (31, 79), 2, ("public", "laundry")))
    grid.public_pois.append(PublicPoi("pool_bridge", "POOL_SPOT", DistrictId.POOL, (35, 85), 2, ("public", "water")))
    grid.public_pois.append(PublicPoi("pool_bench", "BENCH", DistrictId.POOL, (43, 78), 2, ("public", "rest")))


def _fill_planned(grid: CityGrid, rect: Rect, tile: TileId, planned: list[list[bool]]) -> None:
    """Preenche retangulo caminhavel e marca todas as suas celulas como planejadas."""
    grid.fill_ground(rect, tile, solid=False)
    for y in range(rect.y, rect.y2):
        for x in range(rect.x, rect.x2):
            planned[y][x] = True


def _build_village_districts() -> tuple[DistrictSpec, ...]:
    """Define regioes semanticas coerentes com o contorno irregular da vila v3."""
    return (
        DistrictSpec(DistrictId.CENTER, "bell_plaza", BELL_PLAZA_RECT),
        DistrictSpec(DistrictId.SOUTH, "commercial_spine", Rect(46, 73, 34, 40)),
        DistrictSpec(DistrictId.WEST, "market_quarter", Rect(18, 42, 34, 32)),
        DistrictSpec(DistrictId.POOL, "lavadouro", Rect(22, 74, 28, 26)),
        DistrictSpec(DistrictId.EAST, "tavern_guild_temple", Rect(75, 42, 40, 58)),
        DistrictSpec(DistrictId.NORTH, "residential_courtyards", Rect(24, 14, 78, 36)),
    )
