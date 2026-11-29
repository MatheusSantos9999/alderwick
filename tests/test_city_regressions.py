"""Testes de regressao para os 6 bugs corrigidos (timing, Plano B, escala/luz, VSync/FPS)."""

from __future__ import annotations

import pathlib

import moderngl
import numpy as np
import pygame
import pytest

from config.display import (
    CONFIRM_TIMEOUT_SECONDS,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    DisplayMode,
    ScaleMode,
)
from config.lighting import EXPLORER_SPEED_PX_S
from config.world import TILE_SIZE
from src.core.events import EventBus
from src.core.settings import DisplaySettings, SettingsStore
from src.domain.lighting_model import LightKind, LightSource
from src.domain.time.ambient import ambient_at
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.collider import compute_clamped_camera
from src.domain.world.loader import load_city
from src.rendering.city.explorer_app import CityExplorerApp, compute_effective_fps_cap
from src.rendering.city.gl_renderer import ModernGLCityRenderer
from src.rendering.city.protocol import CityViewState, ViewerDebugFlags
from src.rendering.display import DisplayManager, PygameWindowBackend, SdlSwapControl, ViewportCalculator
from src.ui.options_menu import OptionsMenuController
from tests.test_display import FakeSwapControl, FakeWindowBackend

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent


class _NullRenderer:
    """Renderer minimo sem GPU para testar fisica, relogio e temporizadores."""

    def __init__(self) -> None:
        self.render_calls = 0

    def render(self, state: CityViewState) -> None:
        _ = state
        self.render_calls += 1

    def resize(self, width: int, height: int) -> None:
        _ = (width, height)

    def release(self) -> None:
        return None


def test_city_movement_and_clock_match_across_10_30_60_fps_and_freeze_clamped() -> None:
    """Bug 1: 1 segundo livre move 336 px e avanca relogio igualmente a 10, 30 e 60 FPS."""
    distances: list[float] = []
    clock_deltas: list[float] = []
    for fps in (10, 30, 60):
        app = CityExplorerApp()
        # Centraliza na avenida sul larga livre para andar 1 s para Leste sem obstaculo
        app._explorer.x = 52.0 * TILE_SIZE
        app._explorer.y = 86.5 * TILE_SIZE
        start_x = app._explorer.x
        start_min = app._clock.minutes_of_day
        dt = 1.0 / float(fps)
        for _ in range(fps):
            app._update(dt, move_axis=(1.0, 0.0))
        distances.append(app._explorer.x - start_x)
        clock_deltas.append(app._clock.minutes_of_day - start_min)

    for dist in distances:
        assert dist == pytest.approx(EXPLORER_SPEED_PX_S, abs=0.5)
    assert clock_deltas[0] == pytest.approx(clock_deltas[1], abs=1e-4)
    assert clock_deltas[1] == pytest.approx(clock_deltas[2], abs=1e-4)

    # Protecao contra travamento/arraste modal de 5 s nao teleporta o jogador
    freeze_app = CityExplorerApp()
    freeze_app._explorer.x, freeze_app._explorer.y = 52.0 * TILE_SIZE, 86.5 * TILE_SIZE
    x0 = freeze_app._explorer.x
    freeze_app._update(5.0, move_axis=(1.0, 0.0))
    assert freeze_app._explorer.x - x0 <= EXPLORER_SPEED_PX_S * 0.25 + 1.0


def test_city_timers_duration_and_10s_video_revert_accurate_at_5_fps(tmp_path: pathlib.Path) -> None:
    """Bug 1: a 5 FPS, --duration 1 dura 1 s real e confirmacao de video reverte em 10 s reais."""
    pygame.init()
    try:
        # 1. --duration 1.0 a 5 FPS (raw_dt=0.20 s) termina exatamente apos 1.0 s real (5 quadros)
        app_dur = CityExplorerApp(duration=1.0)
        dummy = _NullRenderer()
        frames = 0
        while app_dur.step_frame(dummy, 0.20, 5.0, lambda: None, move_axis=(0.0, 0.0)):
            frames += 1
        assert frames == 4  # Quadros em 0.2, 0.4, 0.6, 0.8 s; no 5o quadro (1.0 s) encerra
        assert app_dur._elapsed_s == pytest.approx(1.0, abs=1e-6)

        # 2. Confirmacao de video de 10 s a 5 FPS (50 quadros de 0.20 s) reverte no 10o segundo real
        backend = FakeWindowBackend()
        swap = FakeSwapControl()
        store = SettingsStore(tmp_path / "settings.json", backend.list_supported_resolutions())
        display = DisplayManager(backend, swap, store)
        orig = display.settings
        cand = DisplaySettings(mode=DisplayMode.FULLSCREEN, width=1920, height=1080)
        display.apply_mode(cand, require_confirmation=True)
        menu = OptionsMenuController(None, display, backend.list_supported_resolutions(), lambda _: None, start_open=False)  # type: ignore[arg-type]
        app_rev = CityExplorerApp()
        app_rev._display, app_rev._menu = display, menu
        for _ in range(50):
            app_rev._update(0.20, move_axis=(0.0, 0.0))
        assert display.confirmation.active is False
        assert display.settings == orig
    finally:
        pygame.quit()


def test_city_context_recovery_uses_new_renderer_after_resize_and_video_revert(tmp_path: pathlib.Path) -> None:
    """Bug 2: Plano B em resize e em auto-reversao nunca renderiza com o renderer ja liberado."""
    pygame.init()
    backend = PygameWindowBackend("recovery_test", (960, 540), hidden=True)
    try:
        resolutions = backend.list_supported_resolutions()
        store = SettingsStore(tmp_path / "settings.json", resolutions)
        app = CityExplorerApp()
        display = DisplayManager(backend, SdlSwapControl(), store, EventBus(), reloader=app)
        renderer_initial = ModernGLCityRenderer(backend.context, app._city, backend.size, TILE_SIZE)
        menu = OptionsMenuController(backend.context, display, resolutions, app._on_settings_applied, start_open=False)
        app._backend, app._display, app._menu, app._gl_renderer = backend, display, menu, renderer_initial
        app._win_size = backend.size

        # Caso A: falha de contexto durante WINDOWRESIZED -> recria renderer e desenha no MESMO quadro
        original_check = backend.is_context_intact
        fail_once = [True]

        def fail_first_check() -> bool:
            if fail_once[0]:
                fail_once[0] = False
                return False
            return original_check()

        backend.is_context_intact = fail_first_check  # type: ignore[method-assign]
        pygame.event.post(pygame.event.Event(pygame.WINDOWRESIZED, {"x": 1024, "y": 768}))
        assert app.step_frame(renderer_initial, 0.016, 60.0, backend.flip, move_axis=(0.0, 0.0)) is True
        renderer_after_resize = app._gl_renderer
        assert renderer_after_resize is not None and renderer_after_resize is not renderer_initial
        assert backend.context.error == "GL_NO_ERROR"

        # Caso B: falha de contexto durante auto-reversao de 10 s -> recria e desenha sem InvalidObject
        cand = DisplaySettings(mode=DisplayMode.WINDOWED, width=1280, height=720)
        display.apply_mode(cand, require_confirmation=True)
        fail_once[0] = True
        assert app.step_frame(renderer_after_resize, CONFIRM_TIMEOUT_SECONDS + 0.1, 60.0, backend.flip, move_axis=(0.0, 0.0)) is True
        assert app._gl_renderer is not None and app._gl_renderer is not renderer_after_resize
        assert backend.context.error == "GL_NO_ERROR"

        menu.release()
        if app._gl_renderer is not None:
            app._gl_renderer.release()
    finally:
        backend.destroy()
        pygame.quit()


def test_city_scale_mode_1024x768_and_light_scale_pct_affect_rendered_output() -> None:
    """Bug 3: Inteira vs Ajustar em 1024x768 e Escala da luz 100/75/50% alteram saida real GPU."""
    pygame.init()
    win_size = (1024, 768)
    win = pygame.Window("scale_light_test", size=win_size, opengl=True, hidden=True)
    win.flip()
    ctx = moderngl.create_context(require=330)
    try:
        city = load_city(ROOT_DIR / "assets/maps/city_v1.json", ROOT_DIR / "assets/maps/poi.json")
        renderer = ModernGLCityRenderer(ctx, city, win_size, TILE_SIZE, light_scale_pct=100)
        calc = ViewportCalculator(LOGICAL_WIDTH, LOGICAL_HEIGHT)
        vp_int = calc.compute(1024, 768, ScaleMode.INTEGER)
        vp_fit = calc.compute(1024, 768, ScaleMode.FIT)
        assert (vp_int.width, vp_int.height) == (960, 540)
        assert (vp_fit.width, vp_fit.height) == (1024, 576)

        clk = GameClock(start_minute=1320.0)
        dbg = ViewerDebugFlags(show_hud=False, zoom_index=1)
        ww, wh = float(city.params.width * TILE_SIZE), float(city.params.height * TILE_SIZE)
        px, py = 4096.0, 4400.0
        cx, cy = compute_clamped_camera(px, py, LOGICAL_WIDTH / dbg.zoom, LOGICAL_HEIGHT / dbg.zoom, ww, wh)
        torch = LightSource("player_torch", px, py, float(TILE_SIZE) * 6.0, (1.0, 0.80, 0.45), 1.6, LightKind.LANTERN)

        def capture_screen(vp) -> np.ndarray:
            st = CityViewState(px, py, 24.0, cx, cy, clk, ambient_at(clk), celestial_at(clk), (torch,), {}, (), 60.0, True, 0.0, dbg, vp)
            renderer._upload_world_surfaces(st)
            renderer._render_lit_to_composite(st)
            out_tex = ctx.texture(win_size, 4)
            out_fbo = ctx.framebuffer(color_attachments=[out_tex])
            out_fbo.use()
            ctx.viewport = (0, 0, win_size[0], win_size[1])
            ctx.clear(0.0, 0.0, 0.0, 1.0)
            ctx.viewport = vp.as_gl_tuple()
            renderer._composite_tex.use(location=0)
            renderer._vao_overlay.render(moderngl.TRIANGLES)
            img = np.frombuffer(out_tex.read(), dtype=np.uint8).reshape((win_size[1], win_size[0], 4))[::-1].copy()
            ctx.screen.use()
            out_fbo.release()
            out_tex.release()
            return img

        img_int = capture_screen(vp_int)
        img_fit = capture_screen(vp_fit)
        # Na coluna x=10, Inteira tem barra preta (bar_left=32), Ajustar tem cidade iluminada!
        assert int(np.max(img_int[384, 10, :3])) == 0
        assert float(np.mean(img_fit[384, 10, :3])) > 10.0

        # Escala da luz 100% -> 75% -> 50% redimensiona light_tex e emissive_tex e altera saida
        assert renderer.light_tex_size == (960, 540) and renderer.emissive_tex_size == (960, 540)
        renderer.set_light_scale_pct(75)
        assert renderer.light_tex_size == (720, 405) and renderer.emissive_tex_size == (720, 405)
        renderer.set_light_scale_pct(50)
        assert renderer.light_tex_size == (480, 270) and renderer.emissive_tex_size == (480, 270)
        img_fit_50 = capture_screen(vp_fit)
        assert np.any(img_fit != img_fit_50)
        assert ctx.error == "GL_NO_ERROR"
        renderer.release()
    finally:
        ctx.release()
        win.destroy()
        pygame.quit()


def test_effective_fps_cap_respects_limit_below_refresh_and_failed_vsync() -> None:
    """Bug 4: limite de FPS abaixo da taxa do monitor ou com VSync inativo nunca zera."""
    assert compute_effective_fps_cap(30, vsync_active=True, refresh_hz=60) == 30
    assert compute_effective_fps_cap(60, vsync_active=True, refresh_hz=75) == 60
    assert compute_effective_fps_cap(60, vsync_active=True, refresh_hz=60) == 0
    assert compute_effective_fps_cap(60, vsync_active=False, refresh_hz=60) == 60
    assert compute_effective_fps_cap(0, vsync_active=False, refresh_hz=60) == 0
