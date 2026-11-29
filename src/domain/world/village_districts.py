"""Edificios compostos, frente comercial fechada, patios residenciais e BSP residual (v3)."""

from __future__ import annotations

from config.city import BUILDING_FOOTPRINTS, BuildingKind, DistrictId
from src.core.rng import DeterministicRNG
from src.domain.world.district_gen import DOUBLE_DOOR_KINDS, SLATE_ROOF_KINDS
from src.domain.world.macro_gen import CityGrid
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingSpec, PublicPoi, Rect, TriggerSpec
from src.domain.world.village_contour import VillageContour
from src.domain.world.village_network import VillageNetwork
from src.domain.world.village_validator import MAX_DOOR_TO_ROAD_STEPS, _dist_to_planned

NS_VILLAGE_BSP: int = 7002
NS_VILLAGE_DECOR: int = 7003


COMMERCIAL_SPINE_SPECS: tuple[tuple[str, str, Rect], ...] = (
    (DistrictId.SOUTH, BuildingKind.GUARDHOUSE, Rect(53, 99, 6, 5)),
    (DistrictId.SOUTH, BuildingKind.SHOP, Rect(67, 98, 6, 6)),
    (DistrictId.SOUTH, BuildingKind.SHOP, Rect(53, 91, 7, 6)),
    (DistrictId.SOUTH, BuildingKind.BAKERY, Rect(67, 91, 7, 6)),
    (DistrictId.SOUTH, BuildingKind.SHOP, Rect(53, 79, 7, 6)),
    (DistrictId.SOUTH, BuildingKind.SHOP, Rect(67, 79, 7, 6)),
)


BSP_RESIDUAL_BLOCKS: tuple[tuple[str, Rect, str], ...] = (
    (DistrictId.NORTH, Rect(36, 17, 25, 6), BuildingKind.HOUSE),
    (DistrictId.NORTH, Rect(71, 17, 20, 6), BuildingKind.HOUSE),
    (DistrictId.EAST, Rect(76, 80, 18, 7), BuildingKind.HOUSE),
    (DistrictId.EAST, Rect(76, 90, 18, 6), BuildingKind.HOUSE),
    (DistrictId.WEST, Rect(24, 27, 10, 8), BuildingKind.HOUSE),
)


class VillageDistrictBuilder:
    """Preenche frente comercial, marcos compostos, patios residenciais e BSP restante."""

    def __init__(self, contour: VillageContour, network: VillageNetwork, seed: int) -> None:
        """Armazena contorno, rede viaria ja rasterizada e semente deterministica."""
        self._contour = contour
        self._net = network
        self._rng_bsp = DeterministicRNG(seed).fork(NS_VILLAGE_BSP, 0)
        self._rng_dec = DeterministicRNG(seed).fork(NS_VILLAGE_DECOR, 0)
        self._seq: int = 0

    def populate(self, grid: CityGrid) -> None:
        """Constroi marcos, ruas comerciais, mercado, patios agrupados e blocos BSP."""
        self._build_bell_plaza_setpiece(grid)
        self._build_commercial_spine(grid)
        self._build_market_quarter(grid)
        self._build_east_compositions(grid)
        self._build_north_courtyards_and_park(grid)
        self._populate_remaining_bsp_blocks(grid)

    def _build_bell_plaza_setpiece(self, grid: CityGrid) -> None:
        """Ergue Torre do Relogio central, fontes, canteiros e pistas visuais de saida."""
        tower_rect = Rect(59, 55, 8, 10)
        grid.fill_structure(tower_rect, TileId.CLOCK_TOWER_BODY, solid=True, occlude=True)
        for x in range(tower_rect.x, tower_rect.x2):
            grid.occluders[tower_rect.y2 - 1][x], grid.occluders[tower_rect.y2 - 2][x] = 0, 0
        cx = tower_rect.x + tower_rect.w // 2
        grid.structure[tower_rect.y + 4][cx - 1] = int(TileId.CLOCK_TOWER_FACE)
        grid.structure[tower_rect.y + 4][cx] = int(TileId.CLOCK_TOWER_FACE)
        self._register_building(grid, "bldg_clock_tower", DistrictId.CENTER, BuildingKind.CLOCK_TOWER, tower_rect, "int_clock_tower")
        self._decorate_bell_plaza(grid)

    def _decorate_bell_plaza(self, grid: CityGrid) -> None:
        """Coloca fontes com bancos, cantos arborizados e barraca guia na saida do Mercado."""
        for idx, (fx, fy) in enumerate(((55, 65), (71, 65))):
            grid.set_prop(fx, fy, TileId.PROP_FOUNTAIN, solid=True, occlude=False)
            grid.set_prop(fx, fy - 2, TileId.PROP_BENCH, solid=False)
            grid.set_prop(fx, fy + 2, TileId.PROP_BENCH, solid=False)
            grid.public_pois.append(PublicPoi(f"plaza_fountain_{idx}", "FOUNTAIN", DistrictId.CENTER, (fx, fy + 1), 2, ("public", "water")))
        for tx, ty in ((53, 54), (73, 54), (53, 71), (73, 71)):
            grid.ground[ty][tx] = int(TileId.GROUND_GRASS)
            grid.set_prop(tx, ty, TileId.PROP_TREE, solid=True, occlude=True)
        self._safe_prop(grid, 48, 57, TileId.PROP_STALL, True)
        grid.public_pois.append(PublicPoi("plaza_south_meet", "PLAZA", DistrictId.CENTER, (63, 69), 4, ("public", "social")))

    def _build_commercial_spine(self, grid: CityGrid) -> None:
        """Posiciona lojas proximas em ambos os lados da Rua Comercial enquadrando a Torre."""
        self._paint_sidewalk_terrace(grid, Rect(53, 97, 21, 2))
        self._paint_sidewalk_terrace(grid, Rect(53, 104, 21, 2))
        for dist, kind, rect in COMMERCIAL_SPINE_SPECS:
            self._place_standard_building(grid, dist, kind, rect)
        self._decorate_commercial_spine(grid)

    def _decorate_commercial_spine(self, grid: CityGrid) -> None:
        """Adiciona quadro na chegada, placa de atalho do Lavadouro e barracas laterais."""
        props = (
            (66, 103, TileId.PROP_SIGN, False), (60, 86, TileId.PROP_SIGN, False),
            (66, 95, TileId.PROP_STALL, True), (60, 81, TileId.PROP_CRATE, True),
            (66, 81, TileId.PROP_HANDCART, True), (58, 105, TileId.PROP_BENCH, False),
        )
        for px, py, tile, solid in props:
            self._safe_prop(grid, px, py, tile, solid)
        grid.public_pois.append(PublicPoi("south_arrival_meet", "MEETING_SPOT", DistrictId.SOUTH, (63, 102), 4, ("public", "hub")))

    def _build_market_quarter(self, grid: CityGrid) -> None:
        """Forma o Mercado com Ferraria, lojas coladas, barracas nas bordas e acesso ao Lavadouro."""
        self._place_standard_building(grid, DistrictId.WEST, BuildingKind.BLACKSMITH, Rect(27, 42, 8, 7))
        self._place_standard_building(grid, DistrictId.WEST, BuildingKind.SHOP, Rect(36, 42, 7, 7))
        self._place_standard_building(grid, DistrictId.WEST, BuildingKind.SHOP, Rect(45, 50, 6, 6))
        self._place_standard_building(grid, DistrictId.WEST, BuildingKind.SHOP, Rect(26, 68, 7, 6))
        self._decorate_market_square(grid)

    def _decorate_market_square(self, grid: CityGrid) -> None:
        """Preenche bordas do Mercado com barracas listradas, carroca, lenha da ferraria e bancos."""
        for idx, (sx, sy) in enumerate(((29, 52), (35, 52), (41, 52), (29, 60))):
            if grid.is_free_for_prop(sx, sy):
                grid.set_prop(sx, sy, TileId.PROP_STALL, solid=True)
                grid.public_pois.append(PublicPoi(f"market_stall_{idx}", "STALL", DistrictId.WEST, (sx, sy + 1), 2, ("merchant", "market")))
        for px, py, tile, solid in ((32, 52, TileId.PROP_CRATE, True), (38, 52, TileId.PROP_HANDCART, True), (41, 60, TileId.PROP_BENCH, False), (25, 47, TileId.PROP_WOOD_SHED, True), (25, 45, TileId.PROP_CRATE, True)):
            self._safe_prop(grid, px, py, tile, solid)

    def _build_east_compositions(self, grid: CityGrid) -> None:
        """Constroi Taverna em L, Salao da Guilda e Templo com nave + alas laterais."""
        self._place_standard_building(grid, DistrictId.EAST, BuildingKind.TAVERN_INN, Rect(80, 51, 11, 8))
        self._paint_compound_wing(grid, Rect(91, 53, 4, 6), TileId.ROOF_TERRACOTTA)
        self._place_standard_building(grid, DistrictId.EAST, BuildingKind.CIVIC_HALL, Rect(80, 67, 10, 8))
        self._build_temple_composition(grid)
        self._decorate_east_precincts(grid)

    def _build_temple_composition(self, grid: CityGrid) -> None:
        """Ergue Templo composto (nave central + 2 alas simetricas) com jardim santuario."""
        grid.fill_ground(Rect(96, 54, 15, 6), TileId.GROUND_GRASS, solid=False)
        for y in range(54, 60):
            grid.ground[y][103] = int(TileId.GROUND_STEP_STONES)
        self._place_standard_building(grid, DistrictId.EAST, BuildingKind.TEMPLE, Rect(99, 46, 9, 8))
        self._paint_compound_wing(grid, Rect(96, 48, 3, 6), TileId.ROOF_SLATE)
        self._paint_compound_wing(grid, Rect(108, 48, 3, 6), TileId.ROOF_SLATE)
        for px, py, tile, solid in ((100, 56, TileId.PROP_BENCH, False), (106, 56, TileId.PROP_BENCH, False), (97, 55, TileId.PROP_IRON_FENCE, True), (109, 55, TileId.PROP_IRON_FENCE, True), (97, 58, TileId.PROP_TREE, True), (109, 58, TileId.PROP_TREE, True)):
            self._safe_prop(grid, px, py, tile, solid, tile == TileId.PROP_TREE)

    def _decorate_east_precincts(self, grid: CityGrid) -> None:
        """Mobiliario do Largo da Taverna (assentos sociais) e quadro civico da Guilda."""
        for idx, (bx, by) in enumerate(((83, 60), (87, 60))):
            self._safe_prop(grid, bx, by, TileId.PROP_BENCH, False)
            grid.public_pois.append(PublicPoi(f"tavern_seat_{idx}", "TAVERN_SEAT", DistrictId.EAST, (bx, by), 2, ("tavern", "social")))
        self._safe_prop(grid, 79, 58, TileId.PROP_CRATE, True)
        self._safe_prop(grid, 82, 76, TileId.PROP_SIGN, False)
        self._safe_prop(grid, 88, 76, TileId.PROP_BENCH, False)

    def _build_north_courtyards_and_park(self, grid: CityGrid) -> None:
        """Agrupa casas em patios compartilhados no Norte em torno da clareira do parque."""
        cottages = (Rect(36, 26, 7, 6), Rect(44, 26, 7, 6), Rect(74, 26, 7, 6), Rect(82, 26, 7, 6))
        for rect in cottages:
            self._place_standard_building(grid, DistrictId.NORTH, BuildingKind.HOUSE, rect)
        self._decorate_north_park_and_courtyards(grid)

    def _decorate_north_park_and_courtyards(self, grid: CityGrid) -> None:
        """Emoldura o parque central com fonte e bosques e mobilia os dois patios vizinhos."""
        grid.fill_ground(Rect(62, 33, 5, 5), TileId.GROUND_PLAZA, solid=False)
        self._safe_prop(grid, 64, 35, TileId.PROP_FOUNTAIN, True)
        for bx, by in ((62, 35), (66, 35), (43, 35), (81, 35)):
            self._safe_prop(grid, bx, by, TileId.PROP_BENCH, False)
        for tx, ty in ((59, 31), (69, 31), (59, 40), (69, 40), (37, 36), (88, 36)):
            self._safe_prop(grid, tx, ty, TileId.PROP_TREE, True, True)
        self._safe_prop(grid, 51, 34, TileId.PROP_WOOD_SHED, True)
        self._safe_prop(grid, 74, 34, TileId.PROP_WOOD_SHED, True)
        grid.public_pois.append(PublicPoi("north_park_meet", "MEETING_SPOT", DistrictId.NORTH, (64, 37), 4, ("public", "park")))

    def _populate_remaining_bsp_blocks(self, grid: CityGrid) -> None:
        """Reaproveita BSP deterministico nos quarteiroes livres e planta pomares nos bolsao verdes."""
        for dist, zone, kind in BSP_RESIDUAL_BLOCKS:
            for leaf in self._bsp_split(zone):
                self._try_place_bsp_house(grid, dist, leaf, kind)
        self._plant_inner_green_groves(grid)

    def _plant_inner_green_groves(self, grid: CityGrid) -> None:
        """Planta bosques organicos em areas verdes internas vazias (nunca bloqueando vias)."""
        for _ in range(42):
            tx, ty = self._rng_dec.randint(24, 108), self._rng_dec.randint(20, 96)
            if self._contour.habitable[ty][tx] and not self._net.planned_walkable[ty][tx] and grid.ground[ty][tx] == int(TileId.GROUND_GRASS):
                if not _near_any_door(grid, tx, ty):
                    self._safe_prop(grid, tx, ty, TileId.PROP_TREE, True, True)

    def _bsp_split(self, zone: Rect) -> list[Rect]:
        """Subdivide um quarteirao residual horizontalmente respeitando largura minima."""
        if zone.w < 15:
            return [zone]
        cut = self._rng_bsp.randint(7, zone.w - 8)
        return self._bsp_split(Rect(zone.x, zone.y, cut, zone.h)) + self._bsp_split(Rect(zone.x + cut + 1, zone.y, zone.w - cut - 1, zone.h))

    def _try_place_bsp_house(self, grid: CityGrid, dist: str, leaf: Rect, kind: str) -> None:
        """Encaixa casa BSP se couber no contorno livre e tiver acesso curto a uma via."""
        min_w, min_h, max_w, max_h = BUILDING_FOOTPRINTS[kind]
        if leaf.w < min_w or leaf.h < min_h:
            return
        bw, bh = self._rng_bsp.randint(min_w, min(max_w, leaf.w)), self._rng_bsp.randint(min_h, min(max_h, leaf.h))
        bx = leaf.x + self._rng_bsp.rand_below(leaf.w - bw + 1)
        rect = Rect(bx, leaf.y + leaf.h - bh, bw, bh)
        if self._can_place_here(grid, rect):
            self._place_standard_building(grid, dist, kind, rect)

    def _can_place_here(self, grid: CityGrid, rect: Rect) -> bool:
        """Verifica contorno habitavel, ausencia de vias/estruturas e acesso curto pela porta."""
        for y in range(rect.y, rect.y2):
            for x in range(rect.x, rect.x2):
                if not self._contour.habitable[y][x] or self._net.planned_walkable[y][x] or grid.structure[y][x] != int(TileId.EMPTY) or grid.collision[y][x] != 0:
                    return False
        ox, oy = rect.x + rect.w // 2, rect.y2
        if oy >= grid.height or not self._contour.habitable[oy][ox] or grid.collision[oy][ox] != 0 or grid.props[oy][ox] != int(TileId.EMPTY):
            return False
        col = tuple(tuple(row) for row in grid.collision)
        return _dist_to_planned(col, self._net.planned_walkable, (ox, oy)) <= MAX_DOOR_TO_ROAD_STEPS

    def _place_standard_building(self, grid: CityGrid, dist: str, kind: str, rect: Rect) -> BuildingSpec:
        """Pinta telhado, 2 pavimentos Tudor, base de pedra, soleira e registra o edificio."""
        roof = TileId.ROOF_SLATE if kind in SLATE_ROOF_KINDS else TileId.ROOF_TERRACOTTA
        roof_h = 3 if rect.h >= 7 else 2
        grid.fill_structure(Rect(rect.x, rect.y, rect.w, roof_h), roof, solid=True, occlude=True)
        grid.fill_structure(Rect(rect.x, rect.y + roof_h, rect.w, max(2, rect.h - roof_h - 1)), TileId.WALL_TUDOR_FRONT, solid=True, occlude=True)
        grid.fill_structure(Rect(rect.x, rect.y2 - 1, rect.w, 1), TileId.WALL_STONE_FRONT, solid=True, occlude=False)
        self._seq += 1
        b_id = f"bldg_{dist.lower()}_{self._seq:02d}"
        return self._register_building(grid, b_id, dist, kind, rect, f"int_{dist.lower()}_{kind.lower()}_{self._seq:02d}")

    def _paint_compound_wing(self, grid: CityGrid, rect: Rect, roof: TileId) -> None:
        """Anexa ala arquitetonica colada ao edificio principal formando composicao L ou T."""
        grid.fill_structure(Rect(rect.x, rect.y, rect.w, 2), roof, solid=True, occlude=True)
        grid.fill_structure(Rect(rect.x, rect.y + 2, rect.w, max(2, rect.h - 3)), TileId.WALL_TUDOR_FRONT, solid=True, occlude=True)
        grid.fill_structure(Rect(rect.x, rect.y2 - 1, rect.w, 1), TileId.WALL_STONE_FRONT, solid=True, occlude=False)

    def _register_building(
        self,
        grid: CityGrid,
        b_id: str,
        dist: str,
        kind: str,
        rect: Rect,
        int_id: str,
    ) -> BuildingSpec:
        """Instala porta na face sul, garante piso de acesso e registra gatilho."""
        door_x = rect.x + rect.w // 2
        door_xy, out_xy = (door_x, rect.y2 - 1), (door_x, rect.y2)
        grid.structure[door_xy[1]][door_xy[0]] = int(TileId.DOOR_DOUBLE if kind in DOUBLE_DOOR_KINDS else TileId.DOOR_SINGLE)
        if grid.ground[out_xy[1]][out_xy[0]] == int(TileId.GROUND_GRASS):
            grid.ground[out_xy[1]][out_xy[0]] = int(TileId.GROUND_STEP_STONES)
        spec = BuildingSpec(b_id, kind, dist, rect, door_xy, out_xy, "SOUTH", int_id)
        grid.buildings.append(spec)
        grid.triggers.append(TriggerSpec(f"door_{b_id}", "DOOR", out_xy, int_id))
        return spec

    def _paint_sidewalk_terrace(self, grid: CityGrid, rect: Rect) -> None:
        """Pinta calcada de pedra diante das lojas sem sobrescrever paralelepipedo principal."""
        for y in range(rect.y, rect.y2):
            for x in range(rect.x, rect.x2):
                if grid.ground[y][x] == int(TileId.GROUND_GRASS):
                    grid.ground[y][x] = int(TileId.GROUND_SIDEWALK)

    def _safe_prop(self, grid: CityGrid, tx: int, ty: int, tile: TileId, solid: bool, occlude: bool = False) -> None:
        """Posiciona prop apenas em celula completamente livre dentro do mapa."""
        if grid.is_free_for_prop(tx, ty):
            grid.set_prop(tx, ty, tile, solid=solid, occlude=occlude)


def _near_any_door(grid: CityGrid, tx: int, ty: int) -> bool:
    """Evita plantar arvores a menos de 3 tiles de qualquer porta ou fachada sul."""
    for b in grid.buildings:
        ox, oy = b.door_outside_tile
        if abs(tx - ox) <= 3 and abs(ty - oy) <= 3:
            return True
    return False
