"""Gerador deterministico de quarteiroes BSP, lotes, edificios e props por distrito."""

from __future__ import annotations

from config.city import (
    BUILDING_FOOTPRINTS,
    BUILDING_SETBACK_TILES,
    DISTRICT_NAMESPACES,
    MIN_STREET_WIDTH_TILES,
    BuildingKind,
    DistrictId,
)
from src.core.rng import DeterministicRNG
from src.domain.world.macro_gen import CityGrid
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingSpec, CityParams, PublicPoi, Rect, TriggerSpec

MIN_BSP_LEAF_W: int = 10
MIN_BSP_LEAF_H: int = 8
DOUBLE_DOOR_KINDS: frozenset[str] = frozenset({
    BuildingKind.TAVERN_INN,
    BuildingKind.TEMPLE,
    BuildingKind.CIVIC_HALL,
    BuildingKind.CLOCK_TOWER,
})
SLATE_ROOF_KINDS: frozenset[str] = frozenset({
    BuildingKind.TEMPLE,
    BuildingKind.CIVIC_HALL,
    BuildingKind.GUARDHOUSE,
    BuildingKind.BLACKSMITH,
})


class DistrictGenerator:
    """Subdivide cada distrito por BSP com fluxo RNG isolado via fork()."""

    def __init__(self, params: CityParams, root_rng: DeterministicRNG) -> None:
        """Inicializa gerador de distritos com semente raiz deterministica."""
        self._params = params
        self._root_rng = root_rng

    def populate_all(self, grid: CityGrid) -> None:
        """Popula todos os distritos independentemente sem vazar RNG entre secoes."""
        self._populate_north(grid, self._root_rng.fork(DISTRICT_NAMESPACES[DistrictId.NORTH], 0))
        self._populate_east(grid, self._root_rng.fork(DISTRICT_NAMESPACES[DistrictId.EAST], 0))
        self._populate_south(grid, self._root_rng.fork(DISTRICT_NAMESPACES[DistrictId.SOUTH], 0))
        self._populate_west(grid, self._root_rng.fork(DISTRICT_NAMESPACES[DistrictId.WEST], 0))

    def _populate_north(self, grid: CityGrid, rng: DeterministicRNG) -> None:
        """Gera distrito Norte (Alder Green): residencias espacadas e parque de lazer."""
        leaves = self._bsp_zone(grid, Rect(44, 5, 17, 42), rng) + self._bsp_zone(grid, Rect(66, 5, 18, 22), rng)
        anchors = (BuildingKind.HOUSE, BuildingKind.HOUSE, BuildingKind.HOUSE)
        pool = (BuildingKind.HOUSE,)
        self._fill_leaves(grid, DistrictId.NORTH, leaves, anchors, pool, rng)
        self._build_alder_green_park(grid, Rect(66, 28, 18, 19), rng)

    def _populate_east(self, grid: CityGrid, rng: DeterministicRNG) -> None:
        """Gera distrito Leste: Taverna/Pousada, Templo, Salao Civico e assentos sociais."""
        leaves = self._bsp_zone(grid, Rect(87, 5, 36, 56), rng) + self._bsp_zone(grid, Rect(87, 66, 36, 57), rng)
        anchors = (BuildingKind.TAVERN_INN, BuildingKind.TEMPLE, BuildingKind.CIVIC_HALL, BuildingKind.HOUSE)
        pool = (BuildingKind.HOUSE, BuildingKind.SHOP, BuildingKind.HOUSE)
        placed = self._fill_leaves(grid, DistrictId.EAST, leaves, anchors, pool, rng)
        self._add_east_social_pois(grid, placed)

    def _populate_south(self, grid: CityGrid, rng: DeterministicRNG) -> None:
        """Gera flancos do Hub Sul: postos de guarda e comercio de entrada."""
        leaves = [Rect(44, 96, 17, 12), Rect(44, 113, 17, 10)] + self._bsp_zone(grid, Rect(66, 96, 18, 27), rng)
        anchors = (BuildingKind.GUARDHOUSE, BuildingKind.SHOP, BuildingKind.GUARDHOUSE)
        pool = (BuildingKind.SHOP, BuildingKind.HOUSE)
        self._fill_leaves(grid, DistrictId.SOUTH, leaves, anchors, pool, rng)

    def _populate_west(self, grid: CityGrid, rng: DeterministicRNG) -> None:
        """Gera distrito Oeste (Cheapside): ferreiro, padaria, lojas e barracas."""
        south_h = 33 if self._params.include_pool else 57
        leaves = self._bsp_zone(grid, Rect(5, 5, 36, 56), rng) + self._bsp_zone(grid, Rect(5, 66, 36, south_h), rng)
        anchors = (BuildingKind.BLACKSMITH, BuildingKind.BAKERY, BuildingKind.SHOP, BuildingKind.SHOP)
        pool = (BuildingKind.SHOP, BuildingKind.HOUSE, BuildingKind.SHOP)
        placed = self._fill_leaves(grid, DistrictId.WEST, leaves, anchors, pool, rng)
        self._add_west_market_stalls(grid, placed, rng)

    def _bsp_zone(self, grid: CityGrid, zone: Rect, rng: DeterministicRNG) -> list[Rect]:
        """Subdivide um retangulo em quarteiroes BSP separando ruas de largura minima."""
        st = self._params.street_width
        can_h = zone.h >= MIN_BSP_LEAF_H * 2 + st
        can_w = zone.w >= MIN_BSP_LEAF_W * 2 + st
        if not can_h and not can_w:
            return [zone]
        split_v = self._choose_vertical_split(zone, can_w, can_h, rng)
        a, street, b = self._split_rect(zone, split_v, st, rng)
        grid.fill_ground(street, TileId.GROUND_COBBLE, solid=False)
        return self._bsp_zone(grid, a, rng) + self._bsp_zone(grid, b, rng)

    def _choose_vertical_split(self, zone: Rect, can_w: bool, can_h: bool, rng: DeterministicRNG) -> bool:
        """Decide deterministicamente se o corte BSP sera vertical ou horizontal."""
        if can_w and not can_h:
            return True
        if can_h and not can_w:
            return False
        if zone.w > zone.h + 4:
            return True
        if zone.h > zone.w + 4:
            return False
        return rng.rand_below(2) == 0

    def _split_rect(self, zone: Rect, vertical: bool, st: int, rng: DeterministicRNG) -> tuple[Rect, Rect, Rect]:
        """Divide um retangulo em (filho_a, rua_divisor, filho_b) com aritmetica inteira."""
        if vertical:
            cut = rng.randint(MIN_BSP_LEAF_W, zone.w - MIN_BSP_LEAF_W - st)
            return (Rect(zone.x, zone.y, cut, zone.h), Rect(zone.x + cut, zone.y, st, zone.h), Rect(zone.x + cut + st, zone.y, zone.w - cut - st, zone.h))
        cut = rng.randint(MIN_BSP_LEAF_H, zone.h - MIN_BSP_LEAF_H - st)
        return (Rect(zone.x, zone.y, zone.w, cut), Rect(zone.x, zone.y + cut, zone.w, st), Rect(zone.x, zone.y + cut + st, zone.w, zone.h - cut - st))

    def _fill_leaves(
        self,
        grid: CityGrid,
        district: str,
        leaves: list[Rect],
        anchors: tuple[str, ...],
        pool: tuple[str, ...],
        rng: DeterministicRNG,
    ) -> list[BuildingSpec]:
        """Aloca tipos ancora nos maiores lotes e preenche o restante pelo pool do distrito."""
        ordered = sorted(leaves, key=lambda r: (-r.w * r.h, r.y, r.x))
        placed: list[BuildingSpec] = []
        for idx, leaf in enumerate(ordered):
            kind = anchors[idx] if idx < len(anchors) else rng.choice(pool)
            spec = self._try_place_building(grid, district, leaf, kind, idx, rng)
            if spec is not None:
                placed.append(spec)
        return placed

    def _try_place_building(
        self,
        grid: CityGrid,
        district: str,
        leaf: Rect,
        kind: str,
        idx: int,
        rng: DeterministicRNG,
    ) -> BuildingSpec | None:
        """Encaixa um edificio respeitando pegada minima, jardim/calcada e porta na rua."""
        rect = self._pick_building_rect(leaf, kind, rng)
        if rect is None:
            return None
        self._paint_lot_ground(grid, leaf, rect, district)
        self._paint_building(grid, rect, kind)
        return self._register_building(grid, district, kind, rect, idx)

    def _paint_lot_ground(self, grid: CityGrid, leaf: Rect, rect: Rect, district: str) -> None:
        """Pinta quintal gramado em lotes grandes/Norte e calcada limpa em torno do edificio."""
        yard_tile = TileId.GROUND_GRASS if (district == DistrictId.NORTH or leaf.h - rect.h >= 4) else TileId.GROUND_SIDEWALK
        grid.fill_ground(leaf, yard_tile, solid=False)
        pad = Rect(max(leaf.x, rect.x - 1), max(leaf.y, rect.y - 1), min(leaf.x2, rect.x2 + 1) - max(leaf.x, rect.x - 1), min(leaf.y2, rect.y2 + 1) - max(leaf.y, rect.y - 1))
        grid.fill_ground(pad, TileId.GROUND_SIDEWALK, solid=False)
        if yard_tile == TileId.GROUND_GRASS and rect.y - leaf.y >= 3:
            self._safe_place_prop(grid, leaf.x + 1, leaf.y + 1, TileId.PROP_TREE, True, True)

    def _pick_building_rect(self, leaf: Rect, kind: str, rng: DeterministicRNG) -> Rect | None:
        """Calcula retangulo valido do edificio dentro do lote com recuo minimo de 1 tile."""
        sb = BUILDING_SETBACK_TILES
        aw, ah = leaf.w - sb * 2, leaf.h - sb * 2
        fp = BUILDING_FOOTPRINTS[kind]
        if aw < fp[0] or ah < fp[1]:
            fp = BUILDING_FOOTPRINTS[BuildingKind.HOUSE]
        if aw < fp[0] or ah < fp[1]:
            return None
        bw, bh = rng.randint(fp[0], min(fp[2], aw)), rng.randint(fp[1], min(fp[3], ah))
        bx = leaf.x + sb + rng.rand_below(aw - bw + 1)
        return Rect(bx, leaf.y + sb + (ah - bh), bw, bh)

    def _paint_building(self, grid: CityGrid, rect: Rect, kind: str) -> None:
        """Desenha telhado, fachada Tudor, base de pedra e oclusores 3/4 (sem bloquear face sul)."""
        roof = TileId.ROOF_SLATE if kind in SLATE_ROOF_KINDS else TileId.ROOF_TERRACOTTA
        roof_h = max(2, rect.h // 2)
        grid.fill_structure(Rect(rect.x, rect.y, rect.w, roof_h), roof, solid=True, occlude=True)
        mid_h = max(1, rect.h - roof_h - 1)
        grid.fill_structure(Rect(rect.x, rect.y + roof_h, rect.w, mid_h), TileId.WALL_TUDOR_FRONT, solid=True, occlude=True)
        grid.fill_structure(Rect(rect.x, rect.y2 - 1, rect.w, 1), TileId.WALL_STONE_FRONT, solid=True, occlude=False)

    def _register_building(
        self,
        grid: CityGrid,
        district: str,
        kind: str,
        rect: Rect,
        idx: int,
    ) -> BuildingSpec:
        """Instala porta na face sul voltada a calcada livre e registra edificio + gatilho."""
        door_x = rect.x + rect.w // 2
        door_xy, out_xy = (door_x, rect.y2 - 1), (door_x, rect.y2)
        grid.structure[door_xy[1]][door_xy[0]] = int(TileId.DOOR_DOUBLE if kind in DOUBLE_DOOR_KINDS else TileId.DOOR_SINGLE)
        b_id = f"bldg_{district.lower()}_{idx:02d}"
        int_id = f"int_{district.lower()}_{kind.lower()}_{idx:02d}"
        spec = BuildingSpec(b_id, kind, district, rect, door_xy, out_xy, "SOUTH", int_id)
        grid.buildings.append(spec)
        grid.triggers.append(TriggerSpec(f"door_{b_id}", "DOOR", out_xy, int_id))
        return spec

    def _build_alder_green_park(self, grid: CityGrid, park: Rect, rng: DeterministicRNG) -> None:
        """Cria parque verde no distrito Norte com trilhas, arvores, bancos e ponto de encontro."""
        grid.fill_ground(park, TileId.GROUND_GRASS, solid=False)
        mx, my = park.x + park.w // 2, park.y + park.h // 2
        grid.fill_ground(Rect(mx - 1, park.y, MIN_STREET_WIDTH_TILES, park.h), TileId.GROUND_DIRT, solid=False)
        grid.fill_ground(Rect(park.x, my - 1, park.w, MIN_STREET_WIDTH_TILES), TileId.GROUND_DIRT, solid=False)
        for ox, oy in ((3, 3), (park.w - 4, 3), (3, park.h - 4), (park.w - 4, park.h - 4)):
            self._safe_place_prop(grid, park.x + ox, park.y + oy, TileId.PROP_TREE, True, True)
        self._safe_place_prop(grid, mx - 3, my - 2, TileId.PROP_BENCH, False, False)
        grid.public_pois.append(PublicPoi("north_park_meet", "MEETING_SPOT", DistrictId.NORTH, (mx, my), 4, ("public", "child", "park")))
        grid.public_pois.append(PublicPoi("north_park_bench", "BENCH", DistrictId.NORTH, (mx - 3, my - 2), 2, ("public", "rest")))
        _ = rng.next_u64()

    def _add_east_social_pois(self, grid: CityGrid, placed: list[BuildingSpec]) -> None:
        """Cria assentos externos da taverna e ponto de encontro civico no distrito Leste."""
        for idx, bldg in enumerate(placed):
            if bldg.kind != BuildingKind.TAVERN_INN:
                continue
            tx, ty = bldg.door_outside_tile
            for side, dx in enumerate((-2, 2)):
                px = tx + dx
                if grid.is_free_for_prop(px, ty):
                    grid.set_prop(px, ty, TileId.PROP_BENCH, solid=False)
                    grid.public_pois.append(PublicPoi(f"tavern_seat_{idx}_{side}", "TAVERN_SEAT", DistrictId.EAST, (px, ty), 2, ("tavern", "social")))

    def _add_west_market_stalls(self, grid: CityGrid, placed: list[BuildingSpec], rng: DeterministicRNG) -> None:
        """Posiciona barracas de mercado e caixotes junto as calcadas do distrito Oeste."""
        count = 0
        for bldg in placed:
            sx, sy = bldg.bounds.x - 1, bldg.bounds.y + 1
            if count < 4 and grid.is_free_for_prop(sx, sy) and grid.is_free_for_prop(sx - 1, sy):
                grid.set_prop(sx, sy, TileId.PROP_STALL, solid=True)
                grid.public_pois.append(PublicPoi(f"west_stall_{count}", "STALL", DistrictId.WEST, (sx - 1, sy), 2, ("merchant", "market")))
                count += 1
            elif rng.chance(1, 2) and grid.is_free_for_prop(sx, sy):
                grid.set_prop(sx, sy, TileId.PROP_CRATE, solid=True)

    def _safe_place_prop(self, grid: CityGrid, tx: int, ty: int, tile: TileId, solid: bool, occlude: bool) -> None:
        """Posiciona prop somente quando a celula esta completamente livre."""
        if grid.is_free_for_prop(tx, ty):
            grid.set_prop(tx, ty, tile, solid=solid, occlude=occlude)
