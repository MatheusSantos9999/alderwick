"""Gerador urbano v2.0 por distrito: densidade comercial, largos de Sitte e parque organico."""

from __future__ import annotations

from config.city import (
    BUILDING_FOOTPRINTS,
    BUILDING_SETBACK_TILES,
    DISTRICT_NAMESPACES,
    BuildingKind,
    DistrictId,
)
from src.core.rng import DeterministicRNG
from src.domain.world.macro_gen import CityGrid
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingSpec, CityParams, PublicPoi, Rect, TriggerSpec

MIN_BSP_LEAF_W: int = 11
MIN_BSP_LEAF_H: int = 9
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
    """Popula cada distrito com identidade arquitetonica propria via RNG isolado por fork()."""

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
        """Gera distrito Norte (Alder Green): chales com jardins e parque organico."""
        leaves = self._bsp_zone(grid, Rect(44, 5, 17, 42), rng) + self._bsp_zone(grid, Rect(66, 5, 18, 20), rng)
        anchors = (BuildingKind.HOUSE, BuildingKind.HOUSE, BuildingKind.HOUSE)
        placed = self._fill_leaves(grid, DistrictId.NORTH, leaves, anchors, (BuildingKind.HOUSE,), rng)
        self._decorate_north_yards(grid, placed)
        self._build_alder_green_park(grid, Rect(66, 26, 18, 20), rng)

    def _populate_east(self, grid: CityGrid, rng: DeterministicRNG) -> None:
        """Gera distrito Leste: Largo da Taverna, Patio da Guilda, Templo e sobrados."""
        leaves = self._bsp_zone(grid, Rect(87, 5, 36, 56), rng) + self._bsp_zone(grid, Rect(87, 66, 36, 57), rng)
        anchors = (BuildingKind.TAVERN_INN, BuildingKind.TEMPLE, BuildingKind.CIVIC_HALL, BuildingKind.HOUSE)
        pool = (BuildingKind.HOUSE, BuildingKind.SHOP, BuildingKind.HOUSE)
        placed = self._fill_leaves(grid, DistrictId.EAST, leaves, anchors, pool, rng)
        self._decorate_east_precincts(grid, placed)

    def _populate_south(self, grid: CityGrid, rng: DeterministicRNG) -> None:
        """Gera flancos do Hub Sul: postos de guarda emoldurando o acesso e comercio."""
        leaves = [Rect(44, 96, 17, 12), Rect(44, 113, 17, 10)] + self._bsp_zone(grid, Rect(66, 96, 18, 27), rng)
        anchors = (BuildingKind.GUARDHOUSE, BuildingKind.SHOP, BuildingKind.GUARDHOUSE)
        placed = self._fill_leaves(grid, DistrictId.SOUTH, leaves, anchors, (BuildingKind.SHOP, BuildingKind.HOUSE), rng)
        self._decorate_south_edges(grid, placed)

    def _populate_west(self, grid: CityGrid, rng: DeterministicRNG) -> None:
        """Gera distrito Oeste (Cheapside): Praca do Mercado cercada por lojas e Ferraria."""
        south_h = 33 if self._params.include_pool else 57
        market = Rect(14, 46, 16, 14)
        grid.fill_ground(Rect(5, 43, 36, 18), TileId.GROUND_COBBLE, solid=False)
        flanks = [Rect(5, 45, 9, 14), Rect(30, 45, 11, 14)]
        leaves = self._bsp_zone(grid, Rect(5, 5, 36, 38), rng) + flanks + self._bsp_zone(grid, Rect(5, 66, 36, south_h), rng)
        anchors = (BuildingKind.BLACKSMITH, BuildingKind.BAKERY, BuildingKind.SHOP, BuildingKind.SHOP)
        placed = self._fill_leaves(grid, DistrictId.WEST, leaves, anchors, (BuildingKind.SHOP, BuildingKind.HOUSE, BuildingKind.SHOP), rng)
        self._build_west_market_square(grid, market)
        self._decorate_west_trades(grid, placed, rng)

    def _bsp_zone(self, grid: CityGrid, zone: Rect, rng: DeterministicRNG) -> list[Rect]:
        """Subdivide um retangulo em quarteiroes BSP separando ruas de largura minima."""
        st = self._params.street_width
        can_h, can_w = zone.h >= MIN_BSP_LEAF_H * 2 + st, zone.w >= MIN_BSP_LEAF_W * 2 + st
        if not can_h and not can_w:
            return [zone]
        split_v = self._choose_vertical_split(zone, can_w, can_h, rng)
        a, street, b = self._split_rect(zone, split_v, st, rng)
        grid.fill_ground(street, TileId.GROUND_COBBLE, solid=False)
        return self._bsp_zone(grid, a, rng) + self._bsp_zone(grid, b, rng)

    def _choose_vertical_split(self, zone: Rect, can_w: bool, can_h: bool, rng: DeterministicRNG) -> bool:
        """Decide deterministicamente o eixo de corte para evitar lotes estreitos."""
        if can_w and not can_h:
            return True
        if can_h and not can_w:
            return False
        if zone.w > zone.h + 4:
            return True
        return False if zone.h > zone.w + 4 else rng.rand_below(2) == 0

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
        """Aloca edificios ancora nos maiores lotes e preenche o restante pelo pool."""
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
        """Encaixa edificio 2-pavimentos com pavimento coerente ao distrito e porta na rua."""
        rect = self._pick_building_rect(leaf, kind, district, rng)
        if rect is None:
            return None
        self._paint_lot_ground(grid, leaf, rect, district, kind)
        self._paint_building(grid, rect, kind)
        return self._register_building(grid, district, kind, rect, idx)

    def _paint_lot_ground(self, grid: CityGrid, leaf: Rect, rect: Rect, district: str, kind: str) -> None:
        """Aplica identidade de piso por distrito (pedra no Oeste, jardim no Norte/Templo)."""
        use_grass = district == DistrictId.NORTH or kind == BuildingKind.TEMPLE
        base_tile = TileId.GROUND_GRASS if use_grass else TileId.GROUND_SIDEWALK
        grid.fill_ground(leaf, base_tile, solid=False)
        pad = Rect(max(leaf.x, rect.x - 1), max(leaf.y, rect.y - 1), min(leaf.x2, rect.x2 + 1) - max(leaf.x, rect.x - 1), min(leaf.y2, rect.y2 + 1) - max(leaf.y, rect.y - 1))
        grid.fill_ground(pad, TileId.GROUND_PLAZA if kind in (BuildingKind.TAVERN_INN, BuildingKind.CIVIC_HALL) else TileId.GROUND_SIDEWALK, solid=False)
        if use_grass and rect.y - leaf.y >= 2:
            self._safe_place_prop(grid, leaf.x + 1, leaf.y + 1, TileId.PROP_TREE, True, True)

    def _pick_building_rect(self, leaf: Rect, kind: str, district: str, rng: DeterministicRNG) -> Rect | None:
        """Calcula pegada 2-pavimentos; no Oeste encosta rente a rua (street frontage)."""
        sb = BUILDING_SETBACK_TILES
        aw, ah = leaf.w - sb * 2, leaf.h - sb * 2
        fp = BUILDING_FOOTPRINTS[kind] if (aw >= BUILDING_FOOTPRINTS[kind][0] and ah >= BUILDING_FOOTPRINTS[kind][1]) else BUILDING_FOOTPRINTS[BuildingKind.HOUSE]
        if aw < fp[0] or ah < fp[1]:
            return None
        bw, bh = rng.randint(fp[0], min(fp[2], aw)), rng.randint(fp[1], min(fp[3], ah))
        bx = leaf.x + sb + (0 if district == DistrictId.WEST else rng.rand_below(aw - bw + 1))
        by = leaf.y + sb + (ah - bh) - (1 if kind in (BuildingKind.TAVERN_INN, BuildingKind.CIVIC_HALL, BuildingKind.TEMPLE) and ah > bh else 0)
        return Rect(bx, by, bw, bh)

    def _paint_building(self, grid: CityGrid, rect: Rect, kind: str) -> None:
        """Desenha telhado, fachada Tudor de 2 pavimentos, base de pedra e oclusores 3/4."""
        roof = TileId.ROOF_SLATE if kind in SLATE_ROOF_KINDS else TileId.ROOF_TERRACOTTA
        roof_h = 3 if rect.h >= 7 else 2
        grid.fill_structure(Rect(rect.x, rect.y, rect.w, roof_h), roof, solid=True, occlude=True)
        mid_h = max(2, rect.h - roof_h - 1)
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
        b_id, int_id = f"bldg_{district.lower()}_{idx:02d}", f"int_{district.lower()}_{kind.lower()}_{idx:02d}"
        spec = BuildingSpec(b_id, kind, district, rect, door_xy, out_xy, "SOUTH", int_id)
        grid.buildings.append(spec)
        grid.triggers.append(TriggerSpec(f"door_{b_id}", "DOOR", out_xy, int_id))
        return spec

    def _decorate_north_yards(self, grid: CityGrid, placed: list[BuildingSpec]) -> None:
        """Adiciona pedras de passo na entrada, lenha e bancos aos chales do Norte."""
        for bldg in placed:
            ox, oy = bldg.door_outside_tile
            if 0 <= oy + 1 < grid.height and grid.ground[oy + 1][ox] == int(TileId.GROUND_GRASS):
                grid.ground[oy + 1][ox] = int(TileId.GROUND_STEP_STONES)
            self._safe_place_prop(grid, bldg.bounds.x - 1, bldg.bounds.y + 2, TileId.PROP_WOOD_SHED, True, False)
            self._safe_place_prop(grid, bldg.bounds.x2, bldg.bounds.y2 - 1, TileId.PROP_BENCH, False, False)

    def _build_alder_green_park(self, grid: CityGrid, park: Rect, rng: DeterministicRNG) -> None:
        """Cria parque organico no Norte com trilhas em cotovelo, fonte central e bosques."""
        grid.fill_ground(park, TileId.GROUND_GRASS, solid=False)
        mx, my = park.x + park.w // 2, park.y + park.h // 2
        self._carve_winding_park_paths(grid, park, mx, my)
        self._safe_place_prop(grid, mx, my, TileId.PROP_FOUNTAIN, True, False)
        for bx, by in ((mx - 2, my), (mx + 2, my), (mx, my + 2)):
            self._safe_place_prop(grid, bx, by, TileId.PROP_BENCH, False, False)
        self._plant_park_groves(grid, park)
        grid.public_pois.append(PublicPoi("north_park_meet", "MEETING_SPOT", DistrictId.NORTH, (mx, my + 1), 4, ("public", "child", "park")))
        grid.public_pois.append(PublicPoi("north_park_bench", "BENCH", DistrictId.NORTH, (mx - 2, my), 2, ("public", "rest")))
        _ = rng.next_u64()

    def _carve_winding_park_paths(self, grid: CityGrid, park: Rect, mx: int, my: int) -> None:
        """Rasga trilhas de terra em cotovelo convergindo numa clareira de pedra com fonte."""
        grid.fill_ground(Rect(mx - 2, park.y, 3, park.h // 2), TileId.GROUND_DIRT, solid=False)
        grid.fill_ground(Rect(mx, my, 3, park.y2 - my), TileId.GROUND_DIRT, solid=False)
        grid.fill_ground(Rect(park.x, my - 1, park.w, 3), TileId.GROUND_DIRT, solid=False)
        grid.fill_ground(Rect(mx - 2, my - 2, 5, 5), TileId.GROUND_PLAZA, solid=False)
        for sx, sy in ((mx - 3, my - 2), (mx + 3, my + 2), (mx - 2, my + 3), (mx + 2, my - 3)):
            if park.contains(sx, sy):
                grid.ground[sy][sx] = int(TileId.GROUND_STEP_STONES)

    def _plant_park_groves(self, grid: CityGrid, park: Rect) -> None:
        """Agrupa arvores em bosques densos de 2-3 copas nos 4 cantos do parque."""
        groves = (
            (2, 2), (4, 2), (2, 4), (park.w - 3, 2), (park.w - 5, 2), (park.w - 3, 4),
            (2, park.h - 3), (4, park.h - 3), (park.w - 3, park.h - 3), (park.w - 5, park.h - 3),
        )
        for ox, oy in groves:
            self._safe_place_prop(grid, park.x + ox, park.y + oy, TileId.PROP_TREE, True, True)

    def _decorate_east_precincts(self, grid: CityGrid, placed: list[BuildingSpec]) -> None:
        """Cria Largo da Taverna, Patio da Guilda e Recinto do Templo no Leste."""
        for idx, bldg in enumerate(placed):
            if bldg.kind == BuildingKind.TAVERN_INN:
                self._decorate_tavern_square(grid, bldg, idx)
            elif bldg.kind == BuildingKind.CIVIC_HALL:
                self._decorate_guild_forecourt(grid, bldg)
            elif bldg.kind == BuildingKind.TEMPLE:
                self._decorate_temple_sanctuary(grid, bldg)

    def _decorate_tavern_square(self, grid: CityGrid, bldg: BuildingSpec, idx: int) -> None:
        """Emoldura a Taverna com bancos de convivio, barris laterais e piso de praca."""
        tx, ty = bldg.door_outside_tile
        grid.fill_ground(Rect(bldg.bounds.x, ty, bldg.bounds.w, min(2, grid.height - ty - 2)), TileId.GROUND_PLAZA, solid=False)
        for side, dx in enumerate((-2, 2)):
            if grid.is_free_for_prop(tx + dx, ty):
                grid.set_prop(tx + dx, ty, TileId.PROP_BENCH, solid=False)
                grid.public_pois.append(PublicPoi(f"tavern_seat_{idx}_{side}", "TAVERN_SEAT", DistrictId.EAST, (tx + dx, ty), 2, ("tavern", "social")))
        self._safe_place_prop(grid, bldg.bounds.x - 1, bldg.bounds.y2 - 1, TileId.PROP_CRATE, True, False)

    def _decorate_guild_forecourt(self, grid: CityGrid, bldg: BuildingSpec) -> None:
        """Adiciona quadro de missoes e banco civico diante do Salao da Guilda."""
        tx, ty = bldg.door_outside_tile
        grid.fill_ground(Rect(bldg.bounds.x, ty, bldg.bounds.w, min(2, grid.height - ty - 2)), TileId.GROUND_PLAZA, solid=False)
        self._safe_place_prop(grid, tx - 3, ty, TileId.PROP_SIGN, False, False)
        self._safe_place_prop(grid, tx + 3, ty, TileId.PROP_BENCH, False, False)

    def _decorate_temple_sanctuary(self, grid: CityGrid, bldg: BuildingSpec) -> None:
        """Cerca o jardim do Templo com pedras de passo, grades de ferro e arvores simetricas."""
        tx, ty = bldg.door_outside_tile
        grid.ground[ty][tx] = int(TileId.GROUND_STEP_STONES)
        for dx in (-3, 3):
            self._safe_place_prop(grid, tx + dx, ty, TileId.PROP_BENCH, False, False)
            self._safe_place_prop(grid, tx + dx, bldg.bounds.y - 1, TileId.PROP_TREE, True, True)
        self._safe_place_prop(grid, bldg.bounds.x - 1, bldg.bounds.y2 - 2, TileId.PROP_IRON_FENCE, True, False)
        self._safe_place_prop(grid, bldg.bounds.x2, bldg.bounds.y2 - 2, TileId.PROP_IRON_FENCE, True, False)

    def _build_west_market_square(self, grid: CityGrid, market: Rect) -> None:
        """Cria a Praca do Mercado de Cheapside cercada por lojas e barracas nas bordas."""
        grid.fill_ground(market, TileId.GROUND_COBBLE, solid=False)
        grid.fill_ground(Rect(market.x + 1, market.y + 1, market.w - 2, market.h - 2), TileId.GROUND_PLAZA, solid=False)
        grid.fill_ground(Rect(market.x + 6, market.y2 - 1, 4, 2), TileId.GROUND_STAIRS, solid=False)
        stalls = ((market.x + 3, market.y + 2), (market.x + 7, market.y + 2), (market.x + 11, market.y + 2), (market.x + 3, market.y + 9))
        for idx, (sx, sy) in enumerate(stalls):
            if grid.is_free_for_prop(sx, sy):
                grid.set_prop(sx, sy, TileId.PROP_STALL, solid=True)
                grid.public_pois.append(PublicPoi(f"west_stall_{idx}", "STALL", DistrictId.WEST, (sx, sy + 1), 2, ("merchant", "market")))
        for px, py, prop in ((market.x + 5, market.y + 2, TileId.PROP_CRATE), (market.x + 9, market.y + 2, TileId.PROP_HANDCART), (market.x + 12, market.y + 9, TileId.PROP_BENCH)):
            self._safe_place_prop(grid, px, py, prop, prop != TileId.PROP_BENCH, False)

    def _decorate_west_trades(self, grid: CityGrid, placed: list[BuildingSpec], rng: DeterministicRNG) -> None:
        """Adiciona patio de trabalho na Ferraria e caixotes/carrocas nas lojas do Oeste."""
        for bldg in placed:
            sx, sy = bldg.bounds.x2, bldg.bounds.y2 - 1
            if bldg.kind == BuildingKind.BLACKSMITH:
                self._safe_place_prop(grid, sx, sy, TileId.PROP_WOOD_SHED, True, False)
                self._safe_place_prop(grid, sx, sy - 2, TileId.PROP_HANDCART, True, False)
                self._safe_place_prop(grid, bldg.bounds.x - 1, sy, TileId.PROP_CRATE, True, False)
            elif rng.chance(1, 2):
                self._safe_place_prop(grid, sx, sy, TileId.PROP_CRATE if rng.chance(2, 3) else TileId.PROP_HANDCART, True, False)

    def _decorate_south_edges(self, grid: CityGrid, placed: list[BuildingSpec]) -> None:
        """Adiciona barris e carrocas discretas nas bordas das lojas de entrada do Sul."""
        for bldg in placed:
            if bldg.kind == BuildingKind.SHOP:
                self._safe_place_prop(grid, bldg.bounds.x2, bldg.bounds.y2 - 1, TileId.PROP_CRATE, True, False)

    def _safe_place_prop(self, grid: CityGrid, tx: int, ty: int, tile: TileId, solid: bool, occlude: bool) -> None:
        """Posiciona prop somente quando a celula esta completamente livre."""
        if grid.is_free_for_prop(tx, ty):
            grid.set_prop(tx, ty, tile, solid=solid, occlude=occlude)
