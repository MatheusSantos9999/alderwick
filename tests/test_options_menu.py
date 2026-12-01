"""Testes unitarios do menu de opcoes, navegacao, confirmacao 10 s e pacing."""

from __future__ import annotations

from tests.unit_support import approx, make_load_tests

import pathlib


from config.display import (
    CONFIRM_TIMEOUT_SECONDS,
    DEFAULT_WINDOW_SIZE,
    DisplayMode,
    QualityPreset,
    ScaleMode,
)
from src.core.loop import GameLoop
from src.core.settings import DisplaySettings, SettingsStore
from src.rendering.display.manager import DisplayManager
from src.ui.options_menu.model import MenuAction, MenuScreen, OptionsMenuState
from src.ui.options_menu.renderer import OptionsMenuRenderer
from tests.test_core_loop import ScriptedCallbacks
from tests.test_display import FakeSwapControl, FakeWindowBackend


def test_options_menu_navigation_and_draft_adjustments() -> None:
    """Valida navegacao por teclado, ajuste de opcoes e sincronismo preset -> escala luz."""
    initial = DisplaySettings()
    resolutions = (DEFAULT_WINDOW_SIZE, (1600, 900), (1920, 1080))
    state = OptionsMenuState(initial, resolutions, MenuScreen.TITLE)

    assert state.screen is MenuScreen.TITLE
    state.move(1)  # Opcoes
    assert state.activate() is MenuAction.OPEN_OPTIONS

    state.open_options(initial, MenuScreen.TITLE)
    assert state.screen is MenuScreen.OPTIONS

    # Linha 0: Modo (Janela -> Tela cheia)
    assert state.adjust(1) is True
    assert state.draft.mode is DisplayMode.FULLSCREEN
    assert state.needs_confirmation(initial) is True

    # Linha 2: Escala (Inteira -> Ajustar -> Esticar)
    state.set_selected(2)
    state.adjust(1)
    assert state.draft.scale_mode is ScaleMode.FIT
    state.adjust(1)
    assert state.draft.scale_mode is ScaleMode.STRETCH

    # Linha 5: Qualidade (Alto -> Baixo atualiza escala de luz para 50%)
    state.set_selected(5)
    state.adjust(1)
    assert state.draft.quality is QualityPreset.LOW
    assert state.draft.light_scale_pct == 50

    # Linha 6: Escala da luz independente (50% -> 100%)
    state.set_selected(6)
    state.adjust(1)
    assert state.draft.light_scale_pct == 100


def test_options_menu_cancel_and_confirmation_flow(tmp_path: pathlib.Path) -> None:
    """Valida fluxo Aplicar -> Confirmacao 10 s -> Auto-reversao e Restaurar padroes."""
    backend = FakeWindowBackend()
    swap = FakeSwapControl()
    store = SettingsStore(tmp_path / "settings.json", backend.list_supported_resolutions())
    mgr = DisplayManager(backend, swap, store)
    state = OptionsMenuState(mgr.settings, backend.list_supported_resolutions(), MenuScreen.PAUSE)

    state.open_options(mgr.settings, MenuScreen.PAUSE)
    state.set_selected(1)  # Resolucao
    state.adjust(1)
    assert state.needs_confirmation(mgr.settings) is True

    # Aplica com confirmacao de 10 s
    mgr.apply_mode(state.draft, require_confirmation=True)
    state.open_confirmation()
    assert state.screen is MenuScreen.CONFIRM_DISPLAY
    assert "reverte em 10 s" in state.items(CONFIRM_TIMEOUT_SECONDS)[0].label

    # Expira 10 s -> reverte automaticamente e volta sincronizado a OPTIONS
    assert mgr.update_confirmation(CONFIRM_TIMEOUT_SECONDS + 0.2) is True
    state.sync_draft(mgr.settings)
    assert state.screen is MenuScreen.OPTIONS
    assert state.draft == store.defaults()

    # ESC em OPTIONS volta para PAUSE, ESC em PAUSE retoma jogo
    assert state.cancel() is MenuAction.NONE
    assert state.screen is MenuScreen.PAUSE
    assert state.cancel() is MenuAction.RESUME_GAME
    assert state.screen is MenuScreen.HIDDEN


def test_game_loop_avoids_double_pacing_when_vsync_is_on() -> None:
    """Confirma que VSync ON com fps_limit=60 nao chama sleep competindo com hardware."""
    sleeps: list[float] = []
    now = [0.0]

    def clock_fn() -> float:
        now[0] += 0.002
        return now[0]

    callbacks = ScriptedCallbacks(steps_before_stop=3)
    loop = GameLoop(
        callbacks=callbacks,
        fps_limit=60,
        vsync_enabled=True,
        clock_fn=clock_fn,
        sleep_fn=sleeps.append,
    )
    assert loop.step() is True
    assert sleeps == []

    # Com limite 30 FPS mesmo sob VSync ON, o limitador manual entra em acao
    loop.set_pacing(fps_limit=30, vsync_enabled=True)
    assert loop.step() is True
    assert len(sleeps) == 1
    assert sleeps[0] == approx(1.0 / 30.0 - 0.004, abs=0.005)


def test_menu_portuguese_accents_and_zero_overflow_across_resolutions() -> None:
    """Garante acentuacao PT-BR correta e nenhum texto vazando das bordas de 540p a 4K."""
    initial = DisplaySettings(quality=QualityPreset.IGPU_SIM, scale_mode=ScaleMode.STRETCH)
    resolutions = (DEFAULT_WINDOW_SIZE, (1280, 720), (1920, 1080))
    state = OptionsMenuState(initial, resolutions, MenuScreen.TITLE)
    assert state.items()[1].label == "Opções"

    state.open_options(initial, MenuScreen.TITLE)
    assert state.title_text() == "OPÇÕES DE VÍDEO E QUALIDADE"
    option_labels = [item.label for item in state.items()]
    assert "Resolução" in option_labels
    assert "Aplicar alterações" in option_labels
    assert "Restaurar padrões" in option_labels

    renderer = OptionsMenuRenderer(ctx=None)
    screens = (MenuScreen.TITLE, MenuScreen.PAUSE, MenuScreen.OPTIONS, MenuScreen.CONFIRM_DISPLAY)
    for win_size in ((960, 540), (1280, 720), (1600, 900), (1920, 1080), (3840, 2160)):
        for scr in screens:
            if scr is MenuScreen.TITLE:
                state.open_title()
            elif scr is MenuScreen.PAUSE:
                state.open_pause()
            elif scr is MenuScreen.OPTIONS:
                state.open_options(initial, MenuScreen.TITLE)
            else:
                state.open_confirmation()
            rows = state.items(CONFIRM_TIMEOUT_SECONDS)
            _, layout = renderer.render_surface(state, rows, win_size)
            inner_w = layout.panel.width - layout.pad_x * 2
            assert 0 <= layout.panel.left and layout.panel.right <= win_size[0]
            assert 0 <= layout.panel.top and layout.panel.bottom <= win_size[1]
            assert renderer._font_title.size(state.title_text())[0] <= inner_w
            assert renderer._font_hint.size(state.hint_text())[0] <= inner_w
            assert layout.hint_y + renderer._font_hint.get_linesize() <= layout.panel.bottom


def test_vsync_unavailable_label_and_loop_respects_fps_below_high_refresh() -> None:
    """Bug 4: menu mostra VSync indisponivel e GameLoop limita 60 FPS em monitor 144 Hz."""
    initial = DisplaySettings(vsync=True, fps_limit=60)
    state = OptionsMenuState(initial, (DEFAULT_WINDOW_SIZE,), MenuScreen.PAUSE)
    state.open_options(initial, MenuScreen.PAUSE, vsync_active=False)
    vsync_item = next(item for item in state.items() if item.label == "VSync")
    assert vsync_item.value == "Ligado (indisp.)"

    sleeps: list[float] = []
    now = [0.0]

    def clock_fn() -> float:
        now[0] += 0.002
        return now[0]

    loop = GameLoop(ScriptedCallbacks(2), fps_limit=60, vsync_enabled=True, clock_fn=clock_fn, sleep_fn=sleeps.append, refresh_rate=144)
    assert loop.step() is True
    assert len(sleeps) == 1


def test_sandbox_key_d_does_not_toggle_profiler_and_flags_do_not_overwrite_settings(tmp_path: pathlib.Path) -> None:
    """Bug 6: tecla D nao alterna profiler (so F3) e flags CLI nao sobrescrevem settings.json."""
    import pygame
    from main import AlderwickApp

    class SpyProfiler:
        def __init__(self) -> None:
            self.enabled = True

        def set_enabled(self, flag: bool) -> None:
            self.enabled = flag

    app = object.__new__(AlderwickApp)
    app._profiler = SpyProfiler()  # type: ignore[assignment]
    app._show_occluders = False
    app._handle_gameplay_key(pygame.K_d)
    assert app._profiler.enabled is True
    app._handle_gameplay_key(pygame.K_F3)
    assert app._profiler.enabled is False

    # Verifica _apply_launch_overrides com --no-vsync e --igpu-sim sem alterar settings.json
    backend = FakeWindowBackend()
    swap = FakeSwapControl()
    store = SettingsStore(tmp_path / "settings.json", backend.list_supported_resolutions())
    orig = DisplaySettings(vsync=True, quality=QualityPreset.HIGH, light_scale_pct=100)
    store.save(orig)
    app._display = DisplayManager(backend, swap, store)
    app._igpu_sim, app._no_vsync = True, True
    app._apply_launch_overrides()
    assert app._display.settings.quality is QualityPreset.IGPU_SIM
    assert app._display.settings.vsync is False
    assert store.load() == orig


load_tests = make_load_tests(globals())
