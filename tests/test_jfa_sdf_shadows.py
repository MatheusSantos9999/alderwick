"""Testes reais GPU (OpenGL 3.30) de JFA 2D SDF, sombras da tocha e sombras Sol/Lua + jogador."""

from __future__ import annotations

import pathlib

import moderngl
import numpy as np
import pygame

from config.city import BuildingKind
from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH, ScaleMode
from config.lighting import HEIGHTMAP_SUBTILES
from config.world import TILE_SIZE
from src.domain.lighting_model import CameraRect, LightCuller, LightKind, LightRegistry, LightSource
from src.domain.time.ambient import ambient_at
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.collider import compute_clamped_camera
from src.domain.world.emissive_lights import build_building_window_lights, select_city_visible_lights
from src.domain.world.loader import load_city
from src.rendering.city.explorer_app import CityExplorerApp
from src.rendering.city.gl_renderer import ModernGLCityRenderer
from src.rendering.city.protocol import CityViewState, ViewerDebugFlags
from src.rendering.display import DisplayManager, PygameWindowBackend, SdlSwapControl, ViewportCalculator
from src.core.events import EventBus
from src.core.settings import SettingsStore
from src.ui.options_menu import MenuScreen, OptionsMenuController

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent


def _render_state_to_array(
    ctx: moderngl.Context,
    renderer: ModernGLCityRenderer,
    state: CityViewState,
    win_size: tuple[int, int],
) -> np.ndarray:
    """Renderiza o passe city_lit em FBO offscreen e retorna RGBA uint8 (H, W, 4) topo-esquerda."""
    out_tex = ctx.texture(win_size, 4)
    out_fbo = ctx.framebuffer(color_attachments=[out_tex])
    renderer._upload_world_surfaces(state)
    renderer._upload_lighting_uniforms(state)
    out_fbo.use()
    ctx.viewport = (0, 0, win_size[0], win_size[1])
    ctx.disable(moderngl.BLEND)
    renderer._albedo_tex.use(location=0)
    renderer._emissive_tex.use(location=1)
    renderer.baker.sdf_texture.use(location=2)
    renderer.baker.height_texture.use(location=3)
    renderer._vao_lit.render(moderngl.TRIANGLES)
    img = np.frombuffer(out_tex.read(), dtype=np.uint8).reshape((win_size[1], win_size[0], 4))[::-1].copy()
    ctx.screen.use()
    out_fbo.release()
    out_tex.release()
    return img


def _luma_at(img: np.ndarray, wx: float, wy: float, cam_x: float, cam_y: float, zoom: float) -> float:
    """Retorna luminancia media RGB no pixel correspondente a (wx, wy) do mundo."""
    sx = int(round((wx - cam_x) * zoom))
    sy = int(round((wy - cam_y) * zoom))
    return float(np.mean(img[sy, sx, :3]))


def test_jfa_2d_sdf_and_quilez_torch_cast_real_shadows_behind_buildings() -> None:
    """Valida JFA 2D SDF (512x512 R16F) e sombra real da tocha atras da Torre do Relogio."""
    pygame.init()
    win_size = (640, 360)
    win = pygame.Window("jfa_test", size=win_size, opengl=True, hidden=True)
    win.flip()
    ctx = moderngl.create_context(require=330)
    try:
        city = load_city(ROOT_DIR / "assets/maps/city_v1.json", ROOT_DIR / "assets/maps/poi.json")
        renderer = ModernGLCityRenderer(ctx, city, win_size, TILE_SIZE, logical_size=win_size)

        sdf_fbo = ctx.framebuffer(color_attachments=[renderer.baker.sdf_texture])
        sdf = np.frombuffer(sdf_fbo.read(components=1, dtype="f2"), dtype=np.float16).reshape((512, 512))[::-1]
        ctx.screen.use()
        sdf_fbo.release()

        sub = HEIGHTMAP_SUBTILES
        tower = next(b for b in city.buildings if b.kind == BuildingKind.CLOCK_TOWER)
        inside_val = float(sdf[(tower.bounds.y + 2) * sub, (tower.bounds.x + 2) * sub])
        near_val = float(sdf[(tower.bounds.y2 + 1) * sub, (tower.bounds.x + 2) * sub])
        far_val = float(sdf[(tower.bounds.y2 + 6) * sub, (tower.bounds.x + 2) * sub])
        assert inside_val < 0.0
        assert 0.0 < near_val < far_val

        px = (tower.bounds.x - 1.5) * TILE_SIZE
        py = (tower.bounds.y + 4.0) * TILE_SIZE
        torch = LightSource("player_torch", px, py, float(TILE_SIZE) * 14.0, (1.0, 0.80, 0.45), 1.6, LightKind.LANTERN, 0.0, 0.0, 0.0, True)
        debug = ViewerDebugFlags(show_hud=False, zoom_index=1)
        ww, wh = float(city.params.width * TILE_SIZE), float(city.params.height * TILE_SIZE)
        cam_x, cam_y = compute_clamped_camera(px + 200.0, py, win_size[0] / debug.zoom, win_size[1] / debug.zoom, ww, wh)
        clock = GameClock(start_minute=1320.0)
        state = CityViewState(
            px, py, 24.0, cam_x, cam_y, clock, ambient_at(clock), celestial_at(clock),
            (torch,), {}, (), 60.0, True, 0.0, debug,
        )
        img = _render_state_to_array(ctx, renderer, state, win_size)
        open_luma = _luma_at(img, px, py + 5.5 * TILE_SIZE, cam_x, cam_y, debug.zoom)
        shad_luma = _luma_at(img, px + 10.5 * TILE_SIZE, py, cam_x, cam_y, debug.zoom)

        assert ctx.error == "GL_NO_ERROR"
        assert open_luma > shad_luma + 18.0, f"Esperado iluminado ({open_luma:.1f}) > sombra ({shad_luma:.1f})"
        renderer.release()
    finally:
        ctx.release()
        win.destroy()
        pygame.quit()


def test_directional_sun_and_player_shadows_react_to_time_of_day_without_double_darkening() -> None:
    """Valida sombras direcionais Sol/Lua da Torre + jogador ao longo do dia sem double darkening."""
    pygame.init()
    win_size = (640, 480)
    win = pygame.Window("sun_shadow_test", size=win_size, opengl=True, hidden=True)
    win.flip()
    ctx = moderngl.create_context(require=330)
    try:
        city = load_city(ROOT_DIR / "assets/maps/city_v1.json", ROOT_DIR / "assets/maps/poi.json")
        renderer = ModernGLCityRenderer(ctx, city, win_size, TILE_SIZE, logical_size=win_size)
        tower = next(b for b in city.buildings if b.kind == BuildingKind.CLOCK_TOWER)
        debug = ViewerDebugFlags(show_hud=False, zoom_index=1)
        ww, wh = float(city.params.width * TILE_SIZE), float(city.params.height * TILE_SIZE)
        tcx = (tower.bounds.x + tower.bounds.w * 0.5) * TILE_SIZE
        tcy = (tower.bounds.y + tower.bounds.h * 0.5) * TILE_SIZE
        cam_x, cam_y = compute_clamped_camera(tcx, tcy + TILE_SIZE, win_size[0] / debug.zoom, win_size[1] / debug.zoom, ww, wh)

        # Pontos de piso limpo na praca a Oeste e Leste da Torre do Relogio
        west_pt = ((tower.bounds.x - 2.5) * TILE_SIZE, tcy)
        east_pt = ((tower.bounds.x2 + 2.5) * TILE_SIZE, tcy)
        # Jogador em piso limpo ao sul da Torre, dentro da janela de renderizacao
        open_player = (tcx, (tower.bounds.y2 + 2.0) * TILE_SIZE)

        def render_at(minute: float, player_xy: tuple[float, float]) -> np.ndarray:
            clk = GameClock(start_minute=minute)
            st = CityViewState(
                player_xy[0], player_xy[1], 24.0, cam_x, cam_y, clk, ambient_at(clk),
                celestial_at(clk), (), {}, (), 60.0, False, 0.0, debug,
            )
            return _render_state_to_array(ctx, renderer, st, win_size)

        # 1. Amanhecer (06:30): Sol no Leste -> sombra da Torre cai para Oeste
        img_dawn = render_at(390.0, open_player)
        dawn_west = _luma_at(img_dawn, *west_pt, cam_x, cam_y, debug.zoom)
        dawn_east = _luma_at(img_dawn, *east_pt, cam_x, cam_y, debug.zoom)
        assert dawn_east > dawn_west + 15.0, f"06:30 esperado Leste({dawn_east:.1f}) > Oeste({dawn_west:.1f})"

        # 2. Entardecer (18:30): Sol no Oeste -> sombra da Torre cai para Leste
        img_dusk = render_at(1110.0, open_player)
        dusk_west = _luma_at(img_dusk, *west_pt, cam_x, cam_y, debug.zoom)
        dusk_east = _luma_at(img_dusk, *east_pt, cam_x, cam_y, debug.zoom)
        assert dusk_west > dusk_east + 15.0, f"18:30 esperado Oeste({dusk_west:.1f}) > Leste({dusk_east:.1f})"

        # 3. Meio-Dia (12:30): Sol alto -> ambos Oeste e Leste a 2.5 tiles estao fora da sombra curta
        img_noon = render_at(750.0, open_player)
        noon_west = _luma_at(img_noon, *west_pt, cam_x, cam_y, debug.zoom)
        noon_east = _luma_at(img_noon, *east_pt, cam_x, cam_y, debug.zoom)
        assert abs(noon_west - noon_east) < 8.0, f"12:30 esperado simetria ({noon_west:.1f} vs {noon_east:.1f})"

        # 4. Sombra propria do jogador (Skew Projection) em 18:30 cai para Leste, sem escurecer Oeste
        cel_dusk = celestial_at(GameClock(start_minute=1110.0))
        dx, dy = cel_dusk.shadow_dir_2d
        p_shad_pt = (open_player[0] + dx * 44.0, open_player[1] + dy * 44.0)
        p_lit_pt = (open_player[0] - dx * 44.0, open_player[1] - dy * 44.0)
        player_shad_luma = _luma_at(img_dusk, *p_shad_pt, cam_x, cam_y, debug.zoom)
        player_lit_luma = _luma_at(img_dusk, *p_lit_pt, cam_x, cam_y, debug.zoom)
        assert player_lit_luma > player_shad_luma + 15.0, (
            f"Sombra do jogador 18:30 esperada mais escura: lit={player_lit_luma:.1f}, shad={player_shad_luma:.1f}"
        )

        # 5. Mascara unica anti-double-darkening: jogador dentro da sombra da Torre nao escurece 2x
        # Coloca jogador a 1.5 tiles a Leste da Torre (dentro da sombra) e mede no ponto onde sua sombra cai (east_pt)
        player_in_shadow = (east_pt[0] - dx * 44.0, east_pt[1] - dy * 44.0)
        img_overlap = render_at(1110.0, player_in_shadow)
        overlap_luma = _luma_at(img_overlap, *east_pt, cam_x, cam_y, debug.zoom)
        assert abs(overlap_luma - dusk_east) <= 2.0, (
            f"Double darkening detectado! Torre sozinha={dusk_east:.1f}, Torre+Jogador={overlap_luma:.1f}"
        )

        assert ctx.error == "GL_NO_ERROR"
        renderer.release()
    finally:
        ctx.release()
        win.destroy()
        pygame.quit()


def test_emissive_window_spill_lights_cull_and_illuminate_street_without_roof_leak() -> None:
    """Valida frustum culling prioritario e derramamento luminoso das janelas na rua via GPU."""
    city = load_city(ROOT_DIR / "assets/maps/city_v1.json", ROOT_DIR / "assets/maps/poi.json")
    win_lights = build_building_window_lights(city.poi_catalog, TILE_SIZE)
    assert len(win_lights) == sum(1 for bp in city.poi_catalog.buildings if bp.emits_light_at)

    reg = LightRegistry()
    torch = LightSource("player_torch", 2200.0, 4100.0, 320.0, (1.0, 0.8, 0.45), 1.45, LightKind.LANTERN)
    reg.register(torch)
    for wl in win_lights:
        reg.register(wl)
    culler = LightCuller()
    full_cam = CameraRect(0.0, 0.0, 8192.0, 8192.0)

    # Durante TARDE: apenas tocha + edificios que emitem luz a tarde (ex.: forja do ferreiro)
    expected_day = {"player_torch"} | {f"window_{bp.building_id}" for bp in city.poi_catalog.buildings if "TARDE" in bp.emits_light_at}
    day_sel = select_city_visible_lights(reg, culler, full_cam, "TARDE", max_lights=16)
    assert {lt.light_id for lt in day_sel} == expected_day
    assert day_sel[0].light_id == "player_torch"

    # Durante NOITE: tocha preservada no slot 0 + ate 15 janelas visiveis
    night_sel = select_city_visible_lights(reg, culler, full_cam, "NOITE", max_lights=16)
    assert len(night_sel) == 16
    assert night_sel[0].light_id == "player_torch"

    # Teste real GPU: a noite (22:30) SEM tocha, a janela da Torre ilumina a praca a frente da porta,
    # mas o SDF impede vazamento de luz para tras da Torre!
    pygame.init()
    win_size = (640, 480)
    win = pygame.Window("window_spill_test", size=win_size, opengl=True, hidden=True)
    win.flip()
    ctx = moderngl.create_context(require=330)
    try:
        renderer = ModernGLCityRenderer(ctx, city, win_size, TILE_SIZE, logical_size=win_size)
        tower = next(b for b in city.buildings if b.kind == BuildingKind.CLOCK_TOWER)
        tower_poi = next(bp for bp in city.poi_catalog.buildings if bp.building_id == tower.building_id)
        tower_win = next(wl for wl in win_lights if wl.light_id == f"window_{tower.building_id}")
        debug = ViewerDebugFlags(show_hud=False, zoom_index=1)
        ww, wh = float(city.params.width * TILE_SIZE), float(city.params.height * TILE_SIZE)
        door_x = (tower_poi.door_tile[0] + 0.5) * TILE_SIZE
        door_y = (tower_poi.door_tile[1] + 0.5) * TILE_SIZE
        cam_x, cam_y = compute_clamped_camera(door_x, door_y - TILE_SIZE, win_size[0] / debug.zoom, win_size[1] / debug.zoom, ww, wh)
        clk = GameClock(start_minute=1350.0)
        st = CityViewState(
            door_x + 5.0 * TILE_SIZE, door_y + 2.0 * TILE_SIZE, 24.0, cam_x, cam_y, clk,
            ambient_at(clk), celestial_at(clk), (tower_win,), {}, (), 60.0, False, 0.0, debug,
        )
        img = _render_state_to_array(ctx, renderer, st, win_size)
        front_luma = _luma_at(img, door_x, door_y + 0.5 * TILE_SIZE, cam_x, cam_y, debug.zoom)
        far_dark_luma = _luma_at(img, door_x - 5.5 * TILE_SIZE, door_y + 0.5 * TILE_SIZE, cam_x, cam_y, debug.zoom)
        behind_roof_luma = _luma_at(img, door_x, (tower.bounds.y + 1.0) * TILE_SIZE, cam_x, cam_y, debug.zoom)

        assert ctx.error == "GL_NO_ERROR"
        assert front_luma > far_dark_luma + 20.0, f"Janela deveria iluminar a frente ({front_luma:.1f} vs {far_dark_luma:.1f})"
        assert front_luma > behind_roof_luma + 20.0, f"Luz nao deve vazar para o topo/tras da Torre ({behind_roof_luma:.1f})"
        renderer.release()
    finally:
        ctx.release()
        win.destroy()
        pygame.quit()


def test_city_esc_opens_options_menu_overlay_instead_of_quitting(tmp_path: pathlib.Path) -> None:
    """Valida que ESC na cidade abre o menu de pausa/opcoes graficas e renderiza overlay limpo."""
    pygame.init()
    backend = PygameWindowBackend("esc_menu_test", (960, 540), hidden=True)
    try:
        resolutions = backend.list_supported_resolutions()
        store = SettingsStore(tmp_path / "settings.json", resolutions)
        display = DisplayManager(backend, SdlSwapControl(), store, EventBus())
        city = load_city(ROOT_DIR / "assets/maps/city_v1.json", ROOT_DIR / "assets/maps/poi.json")
        renderer = ModernGLCityRenderer(backend.context, city, backend.size, TILE_SIZE)
        menu = OptionsMenuController(backend.context, display, resolutions, lambda _: None, start_open=False)

        app = CityExplorerApp(duration=0.1)
        app._backend, app._display, app._menu, app._gl_renderer = backend, display, menu, renderer
        app._win_size = backend.size

        # 1. ESC com menu fechado abre PAUSE sem encerrar o jogo
        esc = pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE})
        assert app._handle_event(renderer, esc) is True
        assert menu.is_open is True
        assert menu.screen is MenuScreen.PAUSE

        # 2. Renderiza cidade + overlay do menu em GPU sem erro OpenGL
        menu_tex = menu.get_overlay_texture(backend.size)
        assert menu_tex is not None
        renderer.render(app._build_view_state(60.0))
        renderer.render_overlay_texture(menu_tex)
        assert backend.context.error == "GL_NO_ERROR"

        # 3. ESC novamente fecha o menu e volta para a exploracao sem encerrar
        assert app._handle_event(renderer, esc) is True
        assert menu.is_open is False

        menu.release()
        renderer.release()
    finally:
        backend.destroy()
        pygame.quit()


def test_city_renderer_enforces_960x540_logical_viewport_and_dynamic_tile_size() -> None:
    """Valida resolucao logica 960x540, barras pretas em 720p (INTEGER) e u_tile_size dinamico."""
    pygame.init()
    win_size = (1280, 720)
    win = pygame.Window("vp_city_test", size=win_size, opengl=True, hidden=True)
    win.flip()
    ctx = moderngl.create_context(require=330)
    try:
        city = load_city(ROOT_DIR / "assets/maps/city_v1.json", ROOT_DIR / "assets/maps/poi.json")
        renderer = ModernGLCityRenderer(ctx, city, win_size, TILE_SIZE)
        assert renderer.logical_size == (LOGICAL_WIDTH, LOGICAL_HEIGHT)
        assert abs(float(renderer._prog_lit["u_tile_size"].value) - float(TILE_SIZE)) < 1e-4

        vp = ViewportCalculator(LOGICAL_WIDTH, LOGICAL_HEIGHT).compute(1280, 720, ScaleMode.INTEGER)
        assert (vp.x, vp.y, vp.width, vp.height) == (160, 90, 960, 540)

        clk = GameClock(start_minute=750.0)
        dbg = ViewerDebugFlags(show_hud=False, zoom_index=1)
        ww, wh = float(city.params.width * TILE_SIZE), float(city.params.height * TILE_SIZE)
        px, py = 4096.0, 4400.0
        cx, cy = compute_clamped_camera(px, py, LOGICAL_WIDTH / dbg.zoom, LOGICAL_HEIGHT / dbg.zoom, ww, wh)
        st = CityViewState(
            px, py, 24.0, cx, cy, clk, ambient_at(clk), celestial_at(clk),
            (), {}, (), 60.0, False, 0.0, dbg, vp,
        )
        out_tex = ctx.texture(win_size, 4)
        out_fbo = ctx.framebuffer(color_attachments=[out_tex])
        renderer._upload_world_surfaces(st)
        renderer._render_lit_to_composite(st)
        out_fbo.use()
        ctx.viewport = (0, 0, win_size[0], win_size[1])
        ctx.clear(0.0, 0.0, 0.0, 1.0)
        ctx.viewport = vp.as_gl_tuple()
        renderer._composite_tex.use(location=0)
        renderer._vao_overlay.render(moderngl.TRIANGLES)
        img = np.frombuffer(out_tex.read(), dtype=np.uint8).reshape((win_size[1], win_size[0], 4))[::-1]

        # Barras pretas fora de [160..1120) x [90..630) e cidade iluminada no centro
        assert int(np.max(img[20, 20, :3])) == 0
        assert int(np.max(img[360, 50, :3])) == 0
        assert float(np.mean(img[360, 640, :3])) > 40.0
        assert ctx.error == "GL_NO_ERROR"
        ctx.screen.use()
        out_fbo.release()
        out_tex.release()
        renderer.release()
    finally:
        ctx.release()
        win.destroy()
        pygame.quit()
