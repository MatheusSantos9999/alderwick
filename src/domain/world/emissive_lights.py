"""Geracao e selecao de fontes luminosas derivadas de objetos emissivos do mapa."""

from __future__ import annotations

from config.city import BuildingKind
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
from src.domain.world.schema import BuildingPoi, PoiCatalog

LANDMARK_LIGHT_KINDS: frozenset[str] = frozenset({
    BuildingKind.CLOCK_TOWER,
    BuildingKind.TAVERN_INN,
    BuildingKind.TEMPLE,
})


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
