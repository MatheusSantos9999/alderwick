"""Geracao e selecao de fontes luminosas derivadas de objetos emissivos do mapa."""

from __future__ import annotations

from dataclasses import dataclass

from config.assets import PLAZA_LAMP_LIGHT_INTENSITY, PLAZA_LAMP_LIGHT_RADIUS_TILES, PLAZA_LAMP_PHASES
from config.city import PLAZA_BOUNDS, SPAWN_TILE, BuildingKind
from config.lighting import (
    CITY_MAX_GPU_LIGHTS,
    WINDOW_SPILL_COLOR,
    WINDOW_SPILL_FLICKER_AMP,
    WINDOW_SPILL_FLICKER_SPEED,
    WINDOW_SPILL_INTENSITY,
    WINDOW_SPILL_LANDMARK_INTENSITY,
    WINDOW_SPILL_LANDMARK_RADIUS_TILES,
    WINDOW_SPILL_OFFSET_Y_TILES,
    WINDOW_SPILL_PHASE_STEP,
    WINDOW_SPILL_RADIUS_TILES,
)
from config.world import TILE_SIZE
from src.domain.lighting_model import CameraRect, LightCuller, LightKind, LightRegistry, LightSource
from src.domain.world.manifest import TileId
from src.domain.world.schema import BuildingPoi, CityMap, PoiCatalog

LANDMARK_LIGHT_KINDS: frozenset[str] = frozenset({
    BuildingKind.CLOCK_TOWER,
    BuildingKind.TAVERN_INN,
    BuildingKind.TEMPLE,
})
BRAZIER_COLOR: tuple[float, float, float] = (1.0, 0.64, 0.24)
LAMP_COLOR: tuple[float, float, float] = (1.0, 0.84, 0.48)
BRAZIER_FLICKER_AMP: float = 0.08
BRAZIER_FLICKER_SPEED: float = 9.0


@dataclass(frozen=True)
class StreetLightAnchor:
    """Ponto canonico de lampiao ou braseiro compartilhado entre luzes e renderer."""

    anchor_id: str
    tile: tuple[int, int]
    kind: str  # "LAMP" ou "BRAZIER"


def build_building_window_lights(
    catalog: PoiCatalog,
    tile_size: int = TILE_SIZE,
) -> tuple[LightSource, ...]:
    """Cria fontes de derramamento luminoso (window spill) para cada edificio com janelas.

    Args:
        catalog: Catalogo de POIs carregado de poi.json com emits_light_at por edificio.
        tile_size: Tamanho de 1 tile em pixels de mundo.

    Returns:
        Tupla deterministica de LightSource posicionadas logo a frente de cada fachada.
    """
    return tuple(
        _window_light_for_building(bp, idx, float(tile_size))
        for idx, bp in enumerate(catalog.buildings)
        if bp.emits_light_at
    )


def compute_plaza_light_anchors(city: CityMap) -> tuple[StreetLightAnchor, ...]:
    """Calcula posicoes livres de lampioes na Praca, nos largos de distrito e braseiros."""
    raw = _village_v3_raw_anchors(city) if city.params.generator_version.startswith("3.") else _city_v2_raw_anchors(city)
    return tuple(StreetLightAnchor(aid, xy, kind) for aid, xy, kind in raw if _is_anchor_clear(city, xy))


def _city_v2_raw_anchors(city: CityMap) -> tuple[tuple[str, tuple[int, int], str], ...]:
    """Retorna candidatos de lampioes e braseiros para o mapa original city_v1.json."""
    px, py, pw, ph = PLAZA_BOUNDS
    sx, sy = SPAWN_TILE
    return (
        ("plaza_lamp_nw", (px + 10, py + 7), "LAMP"), ("plaza_lamp_ne", (px + pw - 11, py + 7), "LAMP"),
        ("plaza_lamp_sw", (px + 10, py + ph - 7), "LAMP"), ("plaza_lamp_se", (px + pw - 11, py + ph - 7), "LAMP"),
        ("hub_lamp_w", (sx - 4, sy - 4), "LAMP"), ("hub_lamp_e", (sx + 4, sy - 4), "LAMP"),
        ("west_market_lamp_w", (16, 52), "LAMP"), ("west_market_lamp_e", (27, 52), "LAMP"),
        ("north_park_lamp", (75, 34), "LAMP"), ("millwash_lamp", (20, 105), "LAMP"),
        *_clock_tower_brazier_anchors(city), *_landmark_forecourt_lamp_anchors(city),
    )


def _village_v3_raw_anchors(city: CityMap) -> tuple[tuple[str, tuple[int, int], str], ...]:
    """Retorna lampioes do percurso jogavel (Portao Sul -> Praca -> Mercado -> Lavadouro)."""
    return (
        ("v3_arrival_w", (60, 102), "LAMP"), ("v3_arrival_e", (66, 102), "LAMP"),
        ("v3_comm_junc", (60, 89), "LAMP"), ("v3_comm_top_w", (60, 74), "LAMP"), ("v3_comm_top_e", (66, 74), "LAMP"),
        ("v3_plaza_w", (51, 57), "LAMP"), ("v3_plaza_e", (75, 60), "LAMP"),
        ("v3_market_w", (29, 56), "LAMP"), ("v3_market_e", (41, 56), "LAMP"),
        ("v3_lav_bank", (33, 78), "LAMP"), ("v3_park_lamp", (64, 33), "LAMP"),
        *_clock_tower_brazier_anchors(city), *_landmark_forecourt_lamp_anchors(city),
    )


def _landmark_forecourt_lamp_anchors(city: CityMap) -> tuple[tuple[str, tuple[int, int], str], ...]:
    """Adiciona lampioes nos largos da Taverna, Guilda e Ferraria para iluminacao noturna."""
    out: list[tuple[str, tuple[int, int], str]] = []
    for b in city.buildings:
        if b.kind in (BuildingKind.TAVERN_INN, BuildingKind.CIVIC_HALL, BuildingKind.BLACKSMITH):
            dx, dy = b.door_outside_tile
            out.append((f"node_lamp_{b.kind.lower()}", (dx - 3, dy + 1), "LAMP"))
    return tuple(out)


def _clock_tower_brazier_anchors(city: CityMap) -> tuple[tuple[str, tuple[int, int], str], ...]:
    """Retorna o par de braseiros flanqueando a entrada da Torre do Relogio."""
    tower = next((b for b in city.buildings if b.kind == BuildingKind.CLOCK_TOWER), None)
    if tower is None:
        return ()
    dx, dy = tower.door_outside_tile
    return (("tower_brazier_w", (dx - 2, dy), "BRAZIER"), ("tower_brazier_e", (dx + 2, dy), "BRAZIER"))


def build_plaza_landmark_lights(city: CityMap, tile_size: int = TILE_SIZE) -> tuple[LightSource, ...]:
    """Converte cada lampiao/braseiro da praca em fonte luminosa GPU com sombras SDF.

    Args:
        city: Mapa da cidade carregado.
        tile_size: Tamanho de 1 tile em pixels de mundo.

    Returns:
        Tupla deterministica de LightSource ativas em entardecer/noite/madrugada.
    """
    return tuple(_street_light_source(a, idx, float(tile_size)) for idx, a in enumerate(compute_plaza_light_anchors(city)))


def _is_anchor_clear(city: CityMap, xy: tuple[int, int]) -> bool:
    """Confirma que o tile de lampiao/braseiro esta dentro da grade e sem bloqueios."""
    tx, ty = xy
    if not (0 <= tx < city.params.width and 0 <= ty < city.params.height):
        return False
    return city.structure[ty][tx] == int(TileId.EMPTY) and city.props[ty][tx] == int(TileId.EMPTY) and not city.collision[ty][tx]


def _street_light_source(anchor: StreetLightAnchor, index: int, tile_px: float) -> LightSource:
    """Instancia uma LightSource quente para um lampiao ou braseiro urbano."""
    is_brazier = anchor.kind == "BRAZIER"
    color = BRAZIER_COLOR if is_brazier else LAMP_COLOR
    amp = BRAZIER_FLICKER_AMP if is_brazier else WINDOW_SPILL_FLICKER_AMP
    spd = BRAZIER_FLICKER_SPEED if is_brazier else WINDOW_SPILL_FLICKER_SPEED
    kind = LightKind.HEARTH if is_brazier else LightKind.LANTERN
    wx, wy = (anchor.tile[0] + 0.5) * tile_px, (anchor.tile[1] + 0.5) * tile_px
    return LightSource(anchor.anchor_id, wx, wy, tile_px * PLAZA_LAMP_LIGHT_RADIUS_TILES, color, PLAZA_LAMP_LIGHT_INTENSITY, kind, amp, spd, index * 1.1, True, PLAZA_LAMP_PHASES)


def _window_light_for_building(bp: BuildingPoi, index: int, tile_px: float) -> LightSource:
    """Instancia uma LightSource quente fora da parede sul para bloquear vazamento via SDF.

    Args:
        bp: POI do edificio com porta e fases em que emite luz.
        index: Indice deterministico para defasar suavemente a oscilacao de vela.
        tile_px: Tamanho de 1 tile em pixels de mundo.

    Returns:
        LightSource pronta para registro no LightRegistry.
    """
    is_landmark = bp.kind in LANDMARK_LIGHT_KINDS
    radius = tile_px * (WINDOW_SPILL_LANDMARK_RADIUS_TILES if is_landmark else WINDOW_SPILL_RADIUS_TILES)
    intensity = WINDOW_SPILL_LANDMARK_INTENSITY if is_landmark else WINDOW_SPILL_INTENSITY
    wx, wy = (bp.door_tile[0] + 0.5) * tile_px, (bp.door_tile[1] + WINDOW_SPILL_OFFSET_Y_TILES) * tile_px
    return LightSource(
        f"window_{bp.building_id}", wx, wy, radius, WINDOW_SPILL_COLOR, intensity, LightKind.CANDLE,
        WINDOW_SPILL_FLICKER_AMP, WINDOW_SPILL_FLICKER_SPEED, index * WINDOW_SPILL_PHASE_STEP,
        True, bp.emits_light_at,
    )


def select_city_visible_lights(
    registry: LightRegistry,
    culler: LightCuller,
    camera: CameraRect,
    current_phase: str,
    max_lights: int = CITY_MAX_GPU_LIGHTS,
    priority_ids: tuple[str, ...] = ("player_torch",),
) -> tuple[LightSource, ...]:
    """Seleciona luzes prioritarias (tocha) e emissivos mais proximos visiveis na camera.

    Args:
        registry: Cadastro central de todas as luzes da cidade.
        culler: LightCuller responsavel pelo frustum culling e ordenacao por distancia.
        camera: Retangulo visivel atual da camera em pixels de mundo.
        current_phase: Fase horaria atual (ex.: 'ENTARDECER', 'NOITE').
        max_lights: Teto de luzes enviadas ao shader da cidade.
        priority_ids: IDs que nunca podem ser despejados por janelas/lampioes.

    Returns:
        Tupla ordenada de ate max_lights fontes ativas no quadro.
    """
    active = registry.active_lights(current_phase)
    prio = [lt for lt in active if lt.light_id in priority_ids and lt.intersects_camera(camera)]
    others = [lt for lt in active if lt.light_id not in priority_ids]
    rem = max(0, max_lights - len(prio))
    culled = [slot.light for slot in culler.select_active(others, camera, rem, 0, current_phase)]
    return tuple((prio + culled)[:max_lights])
