"""Gerador macro deterministico: muralha, 4 portoes, praca central, torre, avenidas e pool."""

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
    """Define retangulos disjuntos para todos os distritos da cidade.

    Args:
        include_pool: Se True, separa o canto Sudoeste como subarea POOL (The Millwash).

    Returns:
        Tupla ordenada de DistrictSpec cobrindo todo o interior da muralha.
    """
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
    """Aplica o template macro autoral de Alderwick (inspirado em Clock Town)."""

    def __init__(self, params: CityParams) -> None:
        """Armazena parametros da cidade para a geracao macro."""
        self._params = params

    def build(self) -> tuple[CityGrid, tuple[DistrictSpec, ...]]:
        """Constroi muralha fechada, 4 portoes, avenidas, praca, torre e pool opcional.

        Returns:
            Par (grid_macro, specs_dos_distritos).
        """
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
        """Pavimenta a Praca Central e posiciona a Torre do Relogio no miolo."""
        plaza = Rect(*PLAZA_BOUNDS)
        grid.fill_ground(plaza, TileId.GROUND_PLAZA, solid=False)
        tw, th = CLOCK_TOWER_SIZE
        tx = plaza.x + (plaza.w - tw) // 2
        ty = plaza.y + (plaza.h - th) // 2 - 1
        self._place_clock_tower(grid, Rect(tx, ty, tw, th))
        self._place_plaza_landmarks(grid, plaza)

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
        door_xy = (cx, rect.y2 - 1)
        out_xy = (cx, rect.y2)
        grid.structure[door_xy[1]][door_xy[0]] = int(TileId.DOOR_DOUBLE)
        spec = BuildingSpec(
            "bldg_clock_tower", BuildingKind.CLOCK_TOWER, DistrictId.CENTER,
            rect, door_xy, out_xy, "SOUTH", "int_clock_tower",
        )
        grid.buildings.append(spec)
        grid.triggers.append(TriggerSpec("door_clock_tower", "DOOR", out_xy, "int_clock_tower"))

    def _place_plaza_landmarks(self, grid: CityGrid, plaza: Rect) -> None:
        """Adiciona fontes, bancos e pontos de encontro na Praca Central sem bloquear vias."""
        fountains = ((plaza.x + 6, plaza.y + 13), (plaza.x2 - 7, plaza.y + 13))
        for idx, (fx, fy) in enumerate(fountains):
            grid.set_prop(fx, fy, TileId.PROP_FOUNTAIN, solid=True, occlude=False)
            grid.public_pois.append(PublicPoi(f"plaza_fountain_{idx}", "FOUNTAIN", DistrictId.CENTER, (fx, fy + 1), 2, ("public", "water")))
        spots = ((plaza.x + 12, plaza.y + 22), (plaza.x2 - 13, plaza.y + 22), (plaza.x + 12, plaza.y + 5), (plaza.x2 - 13, plaza.y + 5))
        for idx, xy in enumerate(spots):
            grid.public_pois.append(PublicPoi(f"plaza_spot_{idx}", "PLAZA", DistrictId.CENTER, xy, 4, ("public", "social")))
        self._place_plaza_benches(grid, plaza)

    def _place_plaza_benches(self, grid: CityGrid, plaza: Rect) -> None:
        """Coloca bancos e arvores ornamentais simetricos na Praca Central."""
        benches = ((plaza.x + 6, plaza.y + 6), (plaza.x2 - 7, plaza.y + 6), (plaza.x + 6, plaza.y2 - 6), (plaza.x2 - 7, plaza.y2 - 6))
        for idx, (bx, by) in enumerate(benches):
            grid.set_prop(bx, by, TileId.PROP_BENCH, solid=False, occlude=False)
            grid.public_pois.append(PublicPoi(f"plaza_bench_{idx}", "BENCH", DistrictId.CENTER, (bx, by), 2, ("public", "rest")))
        for tx, ty in ((plaza.x + 3, plaza.y + 3), (plaza.x2 - 4, plaza.y + 3), (plaza.x + 3, plaza.y2 - 4), (plaza.x2 - 4, plaza.y2 - 4)):
            grid.set_prop(tx, ty, TileId.PROP_TREE, solid=True, occlude=True)

    def _build_south_hub_and_collectors(self, grid: CityGrid) -> None:
        """Constroi o Hub Sul aberto e as ruas coletoras de 3 tiles entre distritos."""
        grid.fill_ground(Rect(44, 78, 40, 18), TileId.GROUND_PLAZA, solid=False)
        collectors = (
            Rect(41, 2, 3, grid.height - 4), Rect(84, 2, 3, grid.height - 4),
            Rect(44, 47, 40, 3), Rect(2, 99, 42, 3), Rect(41, 108, 20, 5),
        )
        for rect in collectors:
            grid.fill_ground(rect, TileId.GROUND_COBBLE, solid=False)
        self._add_south_hub_pois(grid)

    def _add_south_hub_pois(self, grid: CityGrid) -> None:
        """Adiciona ponto de encontro central e placa informativa no Hub Sul."""
        sx, sy = SPAWN_TILE
        grid.set_prop(sx - 6, sy - 2, TileId.PROP_SIGN, solid=False)
        grid.set_prop(sx + 6, sy - 2, TileId.PROP_BENCH, solid=False)
        grid.public_pois.append(PublicPoi("south_hub_meet", "MEETING_SPOT", DistrictId.SOUTH, (sx - 4, sy), 4, ("public", "hub")))
        grid.public_pois.append(PublicPoi("south_hub_bench", "BENCH", DistrictId.SOUTH, (sx + 6, sy - 2), 2, ("public", "rest")))

    def _build_millwash_pool(self, grid: CityGrid) -> None:
        """Cria a subarea tranquila The Millwash (lago, cais, ponte de madeira e lavanderia)."""
        grid.fill_ground(Rect(5, 102, 36, 21), TileId.GROUND_SIDEWALK, solid=False)
        grid.fill_ground(Rect(11, 107, 24, 11), TileId.GROUND_WATER, solid=True)
        grid.fill_ground(Rect(21, 107, 4, 11), TileId.GROUND_BRIDGE, solid=False)
        grid.set_prop(14, 106, TileId.PROP_LAUNDRY_DOCK, solid=False)
        grid.set_prop(30, 106, TileId.PROP_BENCH, solid=False)
        grid.set_prop(7, 104, TileId.PROP_TREE, solid=True, occlude=True)
        grid.set_prop(37, 119, TileId.PROP_TREE, solid=True, occlude=True)
        grid.public_pois.append(PublicPoi("pool_laundry", "POOL_SPOT", DistrictId.POOL, (14, 106), 2, ("public", "laundry")))
        grid.public_pois.append(PublicPoi("pool_bridge", "POOL_SPOT", DistrictId.POOL, (22, 112), 2, ("public", "water")))
        grid.public_pois.append(PublicPoi("pool_bench", "BENCH", DistrictId.POOL, (30, 106), 2, ("public", "rest")))
