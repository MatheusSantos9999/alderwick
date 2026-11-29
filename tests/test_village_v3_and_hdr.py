"""Testes da vila v3 (contorno irregular, rede viaria, atalho, 3 seeds), 1x e buffer HDR."""

from __future__ import annotations

import pathlib

import moderngl
import numpy as np
import pygame

from config.city import CITY_SEED, GOLDEN_SHA256, BuildingKind
from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.world import PLACEHOLDER_RADIUS_PX, TILE_SIZE
from src.domain.lighting_model import CameraRect, LightCuller, LightKind, LightRegistry, LightSource
from src.domain.time.ambient import ambient_at
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.collider import compute_clamped_camera
from src.domain.world.emissive_lights import (
    build_building_window_lights,
    build_plaza_landmark_lights,
    select_city_visible_lights,
)
from src.domain.world.loader import load_city
from src.domain.world.validators import bfs_reachable
from src.domain.world.village_gen import generate_village
from src.domain.world.village_validator import MAIN_SPINE_BLOCK_RECT, VillageValidator, _planned_only_collision
from src.rendering.city.gl_renderer import ModernGLCityRenderer
from src.rendering.city.protocol import CityViewState, ViewerDebugFlags

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
TEST_VILLAGE_DIR: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test"


def test_village_v3_three_seeds_determinism_irregular_contour_and_shortcut() -> None:
    """Roda 3 seeds distintas, confirma repeticao identica, contorno irregular e atalho Lavadouro."""
    seeds = (CITY_SEED, 20260501, 20260999)
    bundles = [generate_village(s) for s in seeds]
    hashes = [b.city.content_sha256 for b in bundles]
    assert len(set(hashes)) == 3, "Seeds diferentes devem produzir mapas distintos"
    assert generate_village(seeds[0]).city.content_sha256 == hashes[0]

    b0 = bundles[0]
    VillageValidator().validate(b0.city, b0.contour, b0.network)
    # Contorno irregular: existem celulas externas fora da muralha dentro de [2..125]
    exterior_inside_frame = sum(
        1 for y in range(4, 124) for x in range(4, 124) if not b0.contour.inside[y][x]
    )
    assert exterior_inside_frame > 1500
    assert len(b0.contour.gates) == 4

    # Prova explicita do atalho: bloqueando Rua Comercial e Praca, Portao Sul ainda alcanca Mercado
    blocked = [list(r) for r in _planned_only_collision(b0.city, b0.network)]
    for rect in (MAIN_SPINE_BLOCK_RECT, b0.network.bell_plaza):
        for y in range(rect.y, rect.y2):
            for x in range(rect.x, rect.x2):
                blocked[y][x] = 1
    alt_reach = bfs_reachable(tuple(tuple(r) for r in blocked), b0.city.spawn)
    mr = b0.network.market_rect
    assert (mr.x + mr.w // 2, mr.y + mr.h // 2) in alt_reach


def test_village_test_folder_preserves_original_city_v1() -> None:
    """Pasta assets/maps/village_test/ carrega limpa e preserva city_v1.json original intacto."""
    orig = load_city(ROOT_DIR / "assets/maps/city_v1.json", ROOT_DIR / "assets/maps/poi.json")
    assert orig.content_sha256 == GOLDEN_SHA256
    assert (TEST_VILLAGE_DIR / "village_v3.json").exists()
    assert (TEST_VILLAGE_DIR / "poi.json").exists()
    assert (TEST_VILLAGE_DIR / "village_topdown.png").exists()
    loaded = load_city(TEST_VILLAGE_DIR / "village_v3.json", TEST_VILLAGE_DIR / "poi.json")
    assert loaded.params.generator_version == "3.0.0"
    assert any(b.kind == BuildingKind.CLOCK_TOWER for b in loaded.buildings)


def test_default_zoom_is_1x_and_z_cycles_zoom_out() -> None:
    """Exploracao inicia em 1x nativo e Z continua ciclando para 0.5x e 0.25x."""
    dbg = ViewerDebugFlags()
    assert dbg.zoom == 1.0
    assert dbg.cycle_zoom() == 0.5
    assert dbg.cycle_zoom() == 0.25
    assert dbg.cycle_zoom() == 1.0


def test_hdr_light_buffer_preserves_intensity_above_one_without_rescaling_albedo() -> None:
    """Buffer de luz RGBA16F preserva intensidades > 1.0 ate a composicao sem alterar albedo."""
    pygame.init()
    win = pygame.Window("hdr_light_test", size=(LOGICAL_WIDTH, LOGICAL_HEIGHT), opengl=True, hidden=True)
    win.flip()
    ctx = moderngl.create_context(require=330)
    try:
        city = load_city(TEST_VILLAGE_DIR / "village_v3.json", TEST_VILLAGE_DIR / "poi.json")
        renderer = ModernGLCityRenderer(ctx, city, (LOGICAL_WIDTH, LOGICAL_HEIGHT), TILE_SIZE)
        assert renderer._light_tex.dtype == "f2"
        reg = LightRegistry()
        px, py = 63.5 * TILE_SIZE, 66.0 * TILE_SIZE
        torch = LightSource("player_torch", px, py, TILE_SIZE * 5.2, (1.0, 0.80, 0.45), 1.45, LightKind.LANTERN, 0.0, 0.0, 0.0, True)
        reg.register(torch)
        for lt in (*build_building_window_lights(city.poi_catalog, TILE_SIZE), *build_plaza_landmark_lights(city, TILE_SIZE)):
            reg.register(lt)
        clk = GameClock(21.5 * 60.0)
        dbg = ViewerDebugFlags(show_hud=False, zoom_index=0)
        ww, wh = float(city.params.width * TILE_SIZE), float(city.params.height * TILE_SIZE)
        cam_x, cam_y = compute_clamped_camera(px, py, LOGICAL_WIDTH / dbg.zoom, LOGICAL_HEIGHT / dbg.zoom, ww, wh)
        lights = select_city_visible_lights(reg, LightCuller(), CameraRect(cam_x, cam_y, float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT)), clk.phase.value)
        state = CityViewState(px, py, float(PLACEHOLDER_RADIUS_PX), cam_x, cam_y, clk, ambient_at(clk), celestial_at(clk), lights, {}, (), 60.0, True, 0.0, dbg, None)
        renderer._upload_world_surfaces(state)
        renderer._render_lit_to_composite(state)
        light_arr = np.frombuffer(renderer._light_fbo.read(components=3, dtype="f2"), dtype=np.float16).reshape((LOGICAL_HEIGHT, LOGICAL_WIDTH, 3))
        comp_arr = np.frombuffer(renderer._composite_fbo.read(components=3), dtype=np.uint8).reshape((LOGICAL_HEIGHT, LOGICAL_WIDTH, 3))
        alb_arr = pygame.surfarray.array3d(renderer._albedo_surf).transpose(1, 0, 2)[::-1]

        assert ctx.error == "GL_NO_ERROR"
        assert float(light_arr.max()) > 1.25, f"Buffer de luz nao preservou HDR > 1.0: max={float(light_arr.max()):.3f}"
        # Onde light > 1.15 e albedo e medio-escuro (30..140), composicao HDR supera o albedo puro (albedo * 1.0)
        hot_mask = (light_arr[..., 0] > 1.15) & (alb_arr[..., 0] >= 30) & (alb_arr[..., 0] <= 140)
        assert int(hot_mask.sum()) > 500
        assert float(comp_arr[..., 0][hot_mask].mean()) > float(alb_arr[..., 0][hot_mask].mean()) + 8.0
        renderer.release()
    finally:
        ctx.release()
        win.destroy()
        pygame.quit()
