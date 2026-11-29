"""Gerador macro urbano v2.0 (Lynch/Sitte/Alexander): praca emoldurada, hub sul e Millwash."""

from __future__ import annotations

from config.city import (
    AVENUE_WIDTH_TILES,
    AVENUE_X_START,
    AVENUE_Y_START,
    CLOCK_TOWER_SIZE,
    DISTRICT_EAST_BOUNDS,
    DISTRICT_NORTH_BOUNDS,
    DISTRICT_POOL_BOUNDS,
    DISTRICT_SOUTH_BOUNDS,
    DISTRICT_WEST_FULL_BOUNDS,
    DISTRICT_WEST_TOP_BOUNDS,
    PLAZA_BOUNDS,
    SPAWN_TILE,
    WALL_THICKNESS_TILES,
    BuildingKind,
    DistrictId,
)
from src.domain.world.manifest import TileId
from src.domain.world.schema import (
    BuildingSpec,
    CityParams,
    DistrictSpec,
    PublicPoi,
    Rect,
    TriggerSpec,
)


class CityGrid:
    """Buffer mutavel das 6 camadas da cidade durante a fase de construcao."""

    def __init__(self, width: int, height: int) -> None:
        """Inicializa grades inteiras limpas preenchidas com grama padrao."""
        self.width = width
        self.height = height
        self.ground: list[list[int]] = [[int(TileId.GROUND_GRASS)] * width for _ in range(height)]
        self.structure: list[list[int]] = [[int(TileId.EMPTY)] * width for _ in range(height)]
        self.props: list[list[int]] = [[int(TileId.EMPTY)] * width for _ in range(height)]
        self.collision: list[list[int]] = [[0] * width for _ in range(height)]
        self.occluders: list[list[int]] = [[0] * width for _ in range(height)]
        self.buildings: list[BuildingSpec] = []
        self.triggers: list[TriggerSpec] = []
        self.public_pois: list[PublicPoi] = []

    def fill_ground(self, rect: Rect, tile: TileId, solid: bool = False) -> None:
        """Preenche um retangulo na camada ground ajustando colisao se necessario."""
        for y in range(rect.y, rect.y2):
            for x in range(rect.x, rect.x2):
                self.ground[y][x] = int(tile)
                self.collision[y][x] = 1 if solid else 0

    def fill_structure(self, rect: Rect, tile: TileId, solid: bool = True, occlude: bool = True) -> None:
        """Preenche um retangulo na camada structure atualizando colisao e oclusao."""
        for y in range(rect.y, rect.y2):
            for x in range(rect.x, rect.x2):
                self.structure[y][x] = int(tile)
                self.collision[y][x] = 1 if solid else 0
                self.occluders[y][x] = 1 if occlude else 0

    def set_prop(self, tx: int, ty: int, tile: TileId, solid: bool, occlude: bool = False) -> None:
        """Posiciona um prop unico na grade verificando colisao e oclusao."""
        self.props[ty][tx] = int(tile)
        if solid:
            self.collision[ty][tx] = 1
        if occlude:
            self.occluders[ty][tx] = 1

    def is_free_for_prop(self, tx: int, ty: int) -> bool:
        """Confirma que o tile esta livre de estrutura, colisao e props existentes."""
        if not (0 <= tx < self.width and 0 <= ty < self.height):
            return False
        return (
            self.structure[ty][tx] == int(TileId.EMPTY)
            and self.props[ty][tx] == int(TileId.EMPTY)
            and self.collision[ty][tx] == 0
        )


def build_district_specs(include_pool: bool) -> tuple[DistrictSpec, ...]:
    """Define retangulos disjuntos para todos os distritos da cidade."""
    west_rect = Rect(*DISTRICT_WEST_TOP_BOUNDS) if include_pool else Rect(*DISTRICT_WEST_FULL_BOUNDS)
    base = (
        DistrictSpec(DistrictId.CENTER, "central_plaza", Rect(*PLAZA_BOUNDS)),
        DistrictSpec(DistrictId.NORTH, "leisure_residential", Rect(*DISTRICT_NORTH_BOUNDS)),
        DistrictSpec(DistrictId.EAST, "entertainment_lodging", Rect(*DISTRICT_EAST_BOUNDS)),
        DistrictSpec(DistrictId.SOUTH, "arrival_hub", Rect(*DISTRICT_SOUTH_BOUNDS)),
        DistrictSpec(DistrictId.WEST, "commercial", west_rect),
    )
    return (*base, DistrictSpec(DistrictId.POOL, "laundry_pool", Rect(*DISTRICT_POOL_BOUNDS))) if include_pool else base


class MacroCityBuilder:
    """Aplica o template macro autoral de Alderwick (Clock Town + Sitte + Alexander)."""

    def __init__(self, params: CityParams) -> None:
        """Armazena parametros da cidade para a geracao macro."""
        self._params = params

    def build(self) -> tuple[CityGrid, tuple[DistrictSpec, ...]]:
        """Constroi muralha, 4 portoes, avenidas, praca emoldurada, torre e Millwash."""
        grid = CityGrid(self._params.width, self._params.height)
        districts = build_district_specs(self._params.include_pool)
        self._build_perimeter_walls_and_ring(grid)
        self._build_cardinal_avenues_and_gates(grid)
        self._build_central_plaza_and_tower(grid)
        self._build_south_hub_and_collectors(grid)
        if self._params.include_pool:
            self._build_millwash_pool(grid)
        return (grid, districts)

    def _build_perimeter_walls_and_ring(self, grid: CityGrid) -> None:
        """Ergue muralha continua de 2 tiles no perimetro e anel interno de 3 tiles."""
        w, h, t = grid.width, grid.height, WALL_THICKNESS_TILES
        for rect in (Rect(0, 0, w, t), Rect(0, h - t, w, t), Rect(0, 0, t, h), Rect(w - t, 0, t, h)):
            grid.fill_structure(rect, TileId.WALL_PERIMETER, solid=True, occlude=True)
        for ring in (Rect(2, 2, w - 4, 3), Rect(2, h - 5, w - 4, 3), Rect(2, 2, 3, h - 4), Rect(w - 5, 2, 3, h - 4)):
            grid.fill_ground(ring, TileId.GROUND_COBBLE, solid=False)

    def _build_cardinal_avenues_and_gates(self, grid: CityGrid) -> None:
        """Rasga as 4 avenidas de 5 tiles e os 4 portoes cardeais com postos de guarda."""
        aw, ax, ay = AVENUE_WIDTH_TILES, AVENUE_X_START, AVENUE_Y_START
        grid.fill_ground(Rect(ax, 0, aw, grid.height), TileId.GROUND_COBBLE, solid=False)
        grid.fill_ground(Rect(0, ay, grid.width, aw), TileId.GROUND_COBBLE, solid=False)
        self._open_four_gates(grid, ax, ay, aw)

    def _open_four_gates(self, grid: CityGrid, ax: int, ay: int, aw: int) -> None:
        """Abre os 4 portoes na muralha, registra gatilhos e cria POIs GATE_POST:0..3."""
        w, h, t = grid.width, grid.height, WALL_THICKNESS_TILES
        gates = (
            ("north", Rect(ax, 0, aw, t), (ax + 2, 1), (ax - 1, 3), DistrictId.NORTH),
            ("east", Rect(w - t, ay, t, aw), (w - 2, ay + 2), (w - 4, ay - 1), DistrictId.EAST),
            ("south", Rect(ax, h - t, aw, t), (ax + 2, h - 2), (ax - 1, h - 4), DistrictId.SOUTH),
            ("west", Rect(0, ay, t, aw), (1, ay + 2), (3, ay - 1), DistrictId.WEST),
        )
        for idx, (lbl, rect, trig_xy, post_xy, dist) in enumerate(gates):
            self._register_gate(grid, idx, lbl, rect, trig_xy, post_xy, dist)

    def _register_gate(
        self,
        grid: CityGrid,
        idx: int,
        label: str,
        rect: Rect,
        trig_xy: tuple[int, int],
        post_xy: tuple[int, int],
        dist: str,
    ) -> None:
        """Aplica arco aberto de portao, gatilho de saida e POI de posto de guarda."""
        grid.fill_structure(rect, TileId.WALL_GATE_ARCH, solid=False, occlude=False)
        grid.triggers.append(TriggerSpec(f"gate_{label}", "GATE", trig_xy, f"EXIT_{label.upper()}"))
        grid.public_pois.append(PublicPoi(f"gate_post_{idx}", f"GATE_POST:{idx}", dist, post_xy, 1, ("guard",)))

    def _build_central_plaza_and_tower(self, grid: CityGrid) -> None:
        """Constroi Praca Central como sala ao ar livre (Sitte) em torno da Torre."""
        plaza = Rect(*PLAZA_BOUNDS)
        grid.fill_ground(plaza, TileId.GROUND_COBBLE, solid=False)
        grid.fill_ground(Rect(plaza.x + 2, plaza.y + 2, plaza.w - 4, plaza.h - 4), TileId.GROUND_PLAZA, solid=False)
        self._place_plaza_stairs(grid, plaza)
        tw, th = CLOCK_TOWER_SIZE
        tx, ty = plaza.x + (plaza.w - tw) // 2, plaza.y + (plaza.h - th) // 2 - 1
        self._place_clock_tower(grid, Rect(tx, ty, tw, th))
        self._place_plaza_gardens(grid, plaza)
        self._place_plaza_landmarks(grid, plaza)

    def _place_plaza_stairs(self, grid: CityGrid, plaza: Rect) -> None:
        """Marca degraus de pedra nos 4 acessos cardeais do patio nobre da praca."""
        ax, ay, aw = AVENUE_X_START, AVENUE_Y_START, AVENUE_WIDTH_TILES
        for rect in (Rect(ax, plaza.y + 1, aw, 1), Rect(ax, plaza.y2 - 2, aw, 1)):
            grid.fill_ground(rect, TileId.GROUND_STAIRS, solid=False)
        for rect in (Rect(plaza.x + 1, ay, 1, aw), Rect(plaza.x2 - 2, ay, 1, aw)):
            grid.fill_ground(rect, TileId.GROUND_SIDEWALK, solid=False)

    def _place_clock_tower(self, grid: CityGrid, rect: Rect) -> None:
        """Constroi o monumento da Torre do Relogio com relogio frontal e porta sul."""
        grid.fill_structure(rect, TileId.CLOCK_TOWER_BODY, solid=True, occlude=True)
        for x in range(rect.x, rect.x2):
            grid.occluders[rect.y2 - 1][x] = 0
            grid.occluders[rect.y2 - 2][x] = 0
        cx = rect.x + rect.w // 2
        grid.structure[rect.y + 4][cx - 1] = int(TileId.CLOCK_TOWER_FACE)
        grid.structure[rect.y + 4][cx] = int(TileId.CLOCK_TOWER_FACE)
        self._register_clock_tower_door(grid, rect, cx)

    def _register_clock_tower_door(self, grid: CityGrid, rect: Rect, cx: int) -> None:
        """Insere porta dupla da Torre do Relogio virada para a praca sul."""
        door_xy, out_xy = (cx, rect.y2 - 1), (cx, rect.y2)
        grid.structure[door_xy[1]][door_xy[0]] = int(TileId.DOOR_DOUBLE)
        spec = BuildingSpec(
            "bldg_clock_tower", BuildingKind.CLOCK_TOWER, DistrictId.CENTER,
            rect, door_xy, out_xy, "SOUTH", "int_clock_tower",
        )
        grid.buildings.append(spec)
        grid.triggers.append(TriggerSpec("door_clock_tower", "DOOR", out_xy, "int_clock_tower"))

    def _place_plaza_gardens(self, grid: CityGrid, plaza: Rect) -> None:
        """Cria 4 canteiros arborizados nos cantos da praca (enclosure de Alexander #106)."""
        beds = (
            (Rect(plaza.x + 2, plaza.y + 2, 7, 5), (0, 0), (3, 1), (5, 3)),
            (Rect(plaza.x2 - 9, plaza.y + 2, 7, 5), (5, 0), (3, 1), (1, 3)),
            (Rect(plaza.x + 2, plaza.y2 - 7, 7, 5), (0, 3), (3, 3), (5, 1)),
            (Rect(plaza.x2 - 9, plaza.y2 - 7, 7, 5), (5, 3), (3, 3), (1, 1)),
        )
        for idx, (bed, t1, t2, b_off) in enumerate(beds):
            self._build_corner_planter(grid, bed, t1, t2, b_off, idx)

    def _build_corner_planter(
        self,
        grid: CityGrid,
        bed: Rect,
        t1: tuple[int, int],
        t2: tuple[int, int],
        bench_off: tuple[int, int],
        idx: int,
    ) -> None:
        """Preenche um canteiro de esquina com grama, par de arvores, banco e pedras de passo."""
        grid.fill_ground(bed, TileId.GROUND_GRASS, solid=False)
        for ox, oy in (t1, t2):
            grid.set_prop(bed.x + ox, bed.y + oy, TileId.PROP_TREE, solid=True, occlude=True)
        bx, by = bed.x + bench_off[0], bed.y + bench_off[1]
        grid.ground[by][bx] = int(TileId.GROUND_STEP_STONES)
        grid.set_prop(bx, by, TileId.PROP_BENCH, solid=False, occlude=False)
        grid.public_pois.append(PublicPoi(f"plaza_bench_{idx}", "BENCH", DistrictId.CENTER, (bx, by), 2, ("public", "rest")))

    def _place_plaza_landmarks(self, grid: CityGrid, plaza: Rect) -> None:
        """Adiciona alcoves das fontes, bolsao festivo sul e pontos de encontro da praca."""
        fountains = ((plaza.x + 6, plaza.y + 13), (plaza.x2 - 7, plaza.y + 13))
        for idx, (fx, fy) in enumerate(fountains):
            grid.set_prop(fx, fy, TileId.PROP_FOUNTAIN, solid=True, occlude=False)
            grid.set_prop(fx, fy - 2, TileId.PROP_BENCH, solid=False, occlude=False)
            grid.set_prop(fx, fy + 2, TileId.PROP_BENCH, solid=False, occlude=False)
            grid.public_pois.append(PublicPoi(f"plaza_fountain_{idx}", "FOUNTAIN", DistrictId.CENTER, (fx, fy + 1), 2, ("public", "water")))
        spots = ((plaza.x + 12, plaza.y + 21), (plaza.x2 - 13, plaza.y + 21), (plaza.x + 12, plaza.y + 6), (plaza.x2 - 13, plaza.y + 6))
        for idx, xy in enumerate(spots):
            grid.public_pois.append(PublicPoi(f"plaza_spot_{idx}", "PLAZA", DistrictId.CENTER, xy, 4, ("public", "social")))
        self._place_plaza_edge_stalls(grid, plaza)

    def _place_plaza_edge_stalls(self, grid: CityGrid, plaza: Rect) -> None:
        """Posiciona barracas festivas nas bordas sul e alamedas norte da praca (Alexander #124)."""
        edge_props = (
            (plaza.x + 11, plaza.y2 - 4, TileId.PROP_STALL, True, False), (plaza.x + 12, plaza.y2 - 4, TileId.PROP_CRATE, True, False),
            (plaza.x2 - 12, plaza.y2 - 4, TileId.PROP_STALL, True, False), (plaza.x2 - 13, plaza.y2 - 4, TileId.PROP_HANDCART, True, False),
            (plaza.x2 - 15, plaza.y2 - 5, TileId.PROP_SIGN, False, False), (plaza.x + 11, plaza.y + 4, TileId.PROP_TREE, True, True),
            (plaza.x2 - 12, plaza.y + 4, TileId.PROP_TREE, True, True), (plaza.x + 12, plaza.y + 5, TileId.PROP_BENCH, False, False),
            (plaza.x2 - 13, plaza.y + 5, TileId.PROP_BENCH, False, False),
        )
        for px, py, tile, solid, occ in edge_props:
            if grid.is_free_for_prop(px, py):
                grid.set_prop(px, py, tile, solid=solid, occlude=occ)

    def _build_south_hub_and_collectors(self, grid: CityGrid) -> None:
        """Constroi o Hub Sul emoldurado (Welcome Arch de Totten) e ruas coletoras."""
        grid.fill_ground(Rect(50, 78, 28, 18), TileId.GROUND_PLAZA, solid=False)
        for bed in (Rect(44, 78, 6, 17), Rect(78, 78, 6, 17)):
            grid.fill_ground(bed, TileId.GROUND_GRASS, solid=False)
        collectors = (
            Rect(41, 2, 3, grid.height - 4), Rect(84, 2, 3, grid.height - 4),
            Rect(44, 47, 40, 3), Rect(2, 99, 42, 3), Rect(41, 108, 20, 5),
        )
        for rect in collectors:
            grid.fill_ground(rect, TileId.GROUND_COBBLE, solid=False)
        self._add_south_hub_pois(grid)

    def _add_south_hub_pois(self, grid: CityGrid) -> None:
        """Emoldura o Hub Sul com bosques laterais, placa de boas-vindas e bancos."""
        sx, sy = SPAWN_TILE
        for tx, ty in ((45, 80), (47, 81), (45, 91), (81, 80), (79, 81), (81, 91)):
            grid.set_prop(tx, ty, TileId.PROP_TREE, solid=True, occlude=True)
        grid.set_prop(sx - 6, sy - 3, TileId.PROP_SIGN, solid=False)
        grid.set_prop(sx + 6, sy - 3, TileId.PROP_BENCH, solid=False)
        grid.set_prop(sx - 6, sy + 3, TileId.PROP_BENCH, solid=False)
        grid.public_pois.append(PublicPoi("south_hub_meet", "MEETING_SPOT", DistrictId.SOUTH, (sx - 4, sy), 4, ("public", "hub")))
        grid.public_pois.append(PublicPoi("south_hub_bench", "BENCH", DistrictId.SOUTH, (sx + 6, sy - 3), 2, ("public", "rest")))

    def _build_millwash_pool(self, grid: CityGrid) -> None:
        """Cria bacia organica escalonada The Millwash com cais, ponte, degraus e bosques."""
        grid.fill_ground(Rect(5, 102, 36, 21), TileId.GROUND_SIDEWALK, solid=False)
        for bank in (Rect(5, 103, 5, 19), Rect(36, 103, 5, 19)):
            grid.fill_ground(bank, TileId.GROUND_GRASS, solid=False)
        for water_rect in (Rect(11, 108, 24, 9), Rect(14, 106, 18, 2), Rect(15, 117, 16, 2)):
            grid.fill_ground(water_rect, TileId.GROUND_WATER, solid=True)
        grid.fill_ground(Rect(21, 106, 4, 13), TileId.GROUND_BRIDGE, solid=False)
        self._decorate_millwash_banks(grid)

    def _decorate_millwash_banks(self, grid: CityGrid) -> None:
        """Adiciona doca de lavanderia, abrigo de lenha, degraus, bancos e arvores na orla."""
        grid.ground[105][13] = int(TileId.GROUND_STAIRS)
        grid.set_prop(13, 106, TileId.PROP_LAUNDRY_DOCK, solid=False)
        for px, py, tile in ((11, 105, TileId.PROP_WOOD_SHED), (12, 105, TileId.PROP_CRATE)):
            grid.set_prop(px, py, tile, solid=True)
        for bx, by in ((32, 105), (16, 120), (29, 120)):
            grid.set_prop(bx, by, TileId.PROP_BENCH, solid=False)
        for tx, ty in ((6, 104), (8, 106), (6, 118), (38, 104), (37, 116), (39, 119)):
            grid.set_prop(tx, ty, TileId.PROP_TREE, solid=True, occlude=True)
        self._register_millwash_pois(grid)

    def _register_millwash_pois(self, grid: CityGrid) -> None:
        """Registra pontos de interesse publicos da bacia The Millwash."""
        grid.public_pois.append(PublicPoi("pool_laundry", "POOL_SPOT", DistrictId.POOL, (13, 106), 2, ("public", "laundry")))
        grid.public_pois.append(PublicPoi("pool_bridge", "POOL_SPOT", DistrictId.POOL, (22, 112), 2, ("public", "water")))
        grid.public_pois.append(PublicPoi("pool_bench", "BENCH", DistrictId.POOL, (32, 105), 2, ("public", "rest")))
