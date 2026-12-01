"""Testes de integracao e coerencia visual Hi-Bit 2D da cidade (Subfase 5b)."""

from __future__ import annotations

from tests.unit_support import make_load_tests

import pathlib

import pygame

from config.assets import (
    CELL_GUILD_BANNER,
    CELL_SIGN_BLACKSMITH,
    CELL_SIGN_GUILD,
    CELL_SIGN_SHOP,
    CELL_SIGN_TAVERN,
    DOOR_SINGLE_TILE_SIZE,
)
from config.city import CHUNK_SIZE_TILES, BuildingKind
from config.world import PLACEHOLDER_RADIUS_PX, PLAYER_VISUAL_WIDTH_PX, TILE_SIZE
from src.domain.world.emissive_lights import build_plaza_landmark_lights, compute_plaza_light_anchors
from src.domain.world.loader import load_city
from src.rendering.city.atlas import CityAssetAtlas
from src.rendering.city.building_context import CityBuildingContext
from src.rendering.city.chunk_cache import CityChunkCache
from src.rendering.city.detail_painter import compute_door_screen_pos, compute_sign_screen_pos
from src.rendering.city.protocol import snap_camera_px

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent


def _load_alderwick():
    """Carrega mapa canonico city_v1.json + poi.json do repositorio."""
    return load_city(ROOT_DIR / "assets" / "maps" / "city_v1.json", ROOT_DIR / "assets" / "maps" / "poi.json")


def test_city_asset_atlas_loads_sheets_and_supports_fallback(tmp_path: pathlib.Path) -> None:
    """Atlas carrega as 15 folhas reais em disco e degrada de forma segura sem PNGs."""
    pygame.init()
    try:
        real_atlas = CityAssetAtlas(ROOT_DIR)
        assert real_atlas.available is True
        assert real_atlas.has_sheet("ground_water")
        assert real_atlas.has_sheet("interior_houses")
        assert real_atlas.get_cell("facades_tudor", 0, 2, 32, 32, emissive=True) is not None
        assert real_atlas.get_cell("doors", 0, 0, 32, 48, emissive=False) is not None

        empty_atlas = CityAssetAtlas(tmp_path)
        assert empty_atlas.available is False
        assert empty_atlas.get_cell("ground_water", 0, 0, 32, 32) is None
    finally:
        pygame.quit()


def test_building_context_enforces_exterior_semantic_coherence() -> None:
    """Garante placas, forja e janelas coerentes por BuildingKind (casas sem placa comercial)."""
    city = _load_alderwick()
    ctx = CityBuildingContext(city)
    assert ctx.clock_tower is not None
    expected_signs = {
        BuildingKind.TAVERN_INN: CELL_SIGN_TAVERN,
        BuildingKind.CIVIC_HALL: CELL_SIGN_GUILD,
        BuildingKind.BLACKSMITH: CELL_SIGN_BLACKSMITH,
        BuildingKind.SHOP: CELL_SIGN_SHOP,
        BuildingKind.GUARDHOUSE: CELL_GUILD_BANNER,
    }
    for meta in ctx.buildings:
        if meta.spec.kind == BuildingKind.HOUSE:
            assert meta.sign_cell is None, "Casas residenciais nunca devem receber placa comercial"
            assert meta.forge_tile is None
        if meta.spec.kind == BuildingKind.BLACKSMITH:
            assert meta.forge_tile is not None, "Ferraria deve exibir grelha de forja"
        else:
            assert meta.forge_tile is None, f"{meta.spec.kind} nao deve receber forja de ferreiro"
        if meta.spec.kind in expected_signs:
            assert meta.sign_cell == expected_signs[meta.spec.kind]
        for wx, wy in meta.window_tiles:
            assert (wx, wy) != meta.spec.door_tile


def test_plaza_landmark_lights_are_clear_and_deterministic() -> None:
    """Lampioes da Praca/Hub e braseiros da Torre ocupam celulas livres e geram luzes GPU."""
    city = _load_alderwick()
    anchors_a = compute_plaza_light_anchors(city)
    anchors_b = compute_plaza_light_anchors(city)
    assert anchors_a == anchors_b
    assert len(anchors_a) >= 6
    assert any(a.kind == "BRAZIER" for a in anchors_a)
    assert any(a.kind == "LAMP" for a in anchors_a)
    for anchor in anchors_a:
        tx, ty = anchor.tile
        assert city.collision[ty][tx] == 0
    lights = build_plaza_landmark_lights(city, TILE_SIZE)
    assert len(lights) == len(anchors_a)


def test_chunk_cache_renders_real_tiles_and_fallback_without_error(tmp_path: pathlib.Path) -> None:
    """CityChunkCache renderiza chunks com arte real e com fallback placeholder sem falhas."""
    pygame.init()
    try:
        city = _load_alderwick()
        ctx = CityBuildingContext(city)
        real_cache = CityChunkCache(city, 32, CityAssetAtlas(ROOT_DIR), ctx)
        surf_real = real_cache.get_chunk(4, 4)  # Chunk contendo a Praca Central e Torre
        assert surf_real.get_size() == (512, 512)

        fallback_cache = CityChunkCache(city, 32, CityAssetAtlas(tmp_path), ctx)
        surf_fb = fallback_cache.get_chunk(4, 4)
        assert surf_fb.get_size() == (512, 512)
    finally:
        pygame.quit()


def test_doors_and_signs_have_zero_relative_jitter_against_chunks() -> None:
    """Movimentar a camera em fracoes de pixel nunca gera tremor entre paredes, portas e placas."""
    zoom = 0.5
    tile_px = int(round(TILE_SIZE * zoom))
    chunk_px = CHUNK_SIZE_TILES * tile_px
    door_tile, sign_tile = (22, 18), (23, 18)
    door_size = (int(round(tile_px * DOOR_SINGLE_TILE_SIZE[0])), int(round(tile_px * DOOR_SINGLE_TILE_SIZE[1])))
    sign_px = int(round(tile_px * 0.85))
    door_deltas: set[tuple[int, int]] = set()
    sign_deltas: set[tuple[int, int]] = set()
    for step in range(40):
        cam_x, cam_y = 600.0 + step * 0.37, 420.0 + step * 0.29
        cam_px, cam_py = snap_camera_px(cam_x, cam_y, zoom)
        chunk_sx, chunk_sy = 1 * chunk_px - cam_px, 1 * chunk_px - cam_py
        door_sx, door_sy = compute_door_screen_pos(door_tile, tile_px, door_size, cam_px, cam_py)
        sign_sx, sign_sy = compute_sign_screen_pos(sign_tile, tile_px, sign_px, cam_px, cam_py)
        door_deltas.add((door_sx - chunk_sx, door_sy - chunk_sy))
        sign_deltas.add((sign_sx - chunk_sx, sign_sy - chunk_sy))
    assert len(door_deltas) == 1, f"Tremor detectado na porta: {door_deltas}"
    assert len(sign_deltas) == 1, f"Tremor detectado na placa: {sign_deltas}"


def test_player_to_door_and_building_scale_proportions() -> None:
    """Preserva colisao/tiles e garante silhueta visual menor que portas e casas 2-pavimentos."""
    city = _load_alderwick()
    assert TILE_SIZE == 64 and PLACEHOLDER_RADIUS_PX == 24
    door_single_w = TILE_SIZE * DOOR_SINGLE_TILE_SIZE[0]
    assert PLAYER_VISUAL_WIDTH_PX < door_single_w * 0.5, "Silhueta visual do jogador grande demais para a porta"
    for b in city.buildings:
        min_h = 5 if b.kind == BuildingKind.GUARDHOUSE else 6
        assert b.bounds.h >= min_h, f"Edificio {b.building_id} ({b.kind}) baixo demais: {b.bounds.h} tiles"


load_tests = make_load_tests(globals())
