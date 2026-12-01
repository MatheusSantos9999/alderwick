"""Testes unitarios da camada de resolucao, barras pretas, mouse, JSON e confirmacao."""

from __future__ import annotations

from tests.unit_support import approx, make_load_tests, parametrize

import pathlib


from config.display import (
    CONFIRM_TIMEOUT_SECONDS,
    DEFAULT_WINDOW_SIZE,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    DisplayMode,
    QualityPreset,
    ScaleMode,
)
from src.core.events import EventBus
from src.core.settings import DisplaySettings, SettingsStore
from src.rendering.display.manager import DisplayChangedEvent, DisplayManager
from src.rendering.display.viewport import ViewportCalculator


class FakeWindowBackend:
    """Duble de janela OpenGL que registra a ordem exata das chamadas do backend."""

    def __init__(self, initial_size: tuple[int, int] = DEFAULT_WINDOW_SIZE) -> None:
        """Inicializa estado simulado da janela e historico de operacoes.

        Args:
            initial_size: Tamanho inicial simulado.
        """
        self._size = initial_size
        self.calls: list[str] = []
        self.context_intact = True

    @property
    def size(self) -> tuple[int, int]:
        """Retorna tamanho atual da janela simulada.

        Returns:
            Tupla (largura, altura).
        """
        return self._size

    def set_windowed(self, width: int, height: int) -> None:
        """Registra retorno para janela com restore() antes do tamanho.

        Args:
            width: Largura alvo.
            height: Altura alvo.
        """
        self.calls.append("set_windowed")
        self.calls.append("restore")
        self.calls.append(f"size:{width}x{height}")
        self._size = (width, height)

    def set_fullscreen(self, width: int, height: int) -> None:
        """Registra definicao de tamanho antes da entrada em tela cheia exclusiva.

        Args:
            width: Largura alvo.
            height: Altura alvo.
        """
        self.calls.append(f"size:{width}x{height}")
        self.calls.append("set_fullscreen_exclusive")
        self._size = (width, height)

    def set_borderless(self) -> None:
        """Simula modo sem borda ocupando monitor 1920x1080."""
        self.calls.append("set_borderless")
        self._size = (1920, 1080)

    def flip(self) -> None:
        """Registra troca de buffer."""
        self.calls.append("flip")

    def list_supported_resolutions(self) -> tuple[tuple[int, int], ...]:
        """Retorna lista fixa de resolucoes suportadas para os testes.

        Returns:
            Tupla de resolucoes validas.
        """
        return (DEFAULT_WINDOW_SIZE, (1280, 720), (1920, 1080))

    def is_context_intact(self) -> bool:
        """Retorna estado simulado de integridade do contexto OpenGL.

        Returns:
            True quando o contexto esta integro.
        """
        return self.context_intact

    def destroy(self) -> None:
        """Registra destruicao da janela simulada."""
        self.calls.append("destroy")


class FakeSwapControl:
    """Duble de controlador VSync para testes unitarios sem SDL2."""

    def __init__(self) -> None:
        """Inicializa estado interno de VSync."""
        self.enabled: bool = True

    def set_vsync(self, enabled: bool) -> bool:
        """Armazena estado de VSync solicitado.

        Args:
            enabled: Novo estado.

        Returns:
            Sempre True no duble.
        """
        self.enabled = enabled
        return True

    def get_vsync(self) -> int | None:
        """Retorna 1 ou 0 conforme estado atual.

        Returns:
            1 se ligado, 0 se desligado.
        """
        return 1 if self.enabled else 0


class FakeReloader:
    """Duble do Plano B para verificar recarga quando contexto OpenGL cai."""

    def __init__(self) -> None:
        """Inicializa contador de recargas."""
        self.reloads = 0

    def reload_gpu_resources(self) -> None:
        """Incrementa contador de recargas acionadas."""
        self.reloads += 1


@parametrize(
    ("win_w", "win_h", "expected_scale", "exp_w", "exp_h", "bar_x", "bar_y"),
    [
        (1920, 1080, 2.0, 1920, 1080, 0, 0),
        (3840, 2160, 4.0, 3840, 2160, 0, 0),
        (1280, 720, 1.0, 960, 540, 160, 90),
        (2560, 1440, 2.0, 1920, 1080, 320, 180),
        (1600, 900, 1.0, 960, 540, 320, 180),
    ],
)
def test_integer_scale_and_black_bars(
    win_w: int,
    win_h: int,
    expected_scale: float,
    exp_w: int,
    exp_h: int,
    bar_x: int,
    bar_y: int,
) -> None:
    """Valida fator inteiro exato e barras pretas centralizadas nas resolucoes alvo."""
    calc = ViewportCalculator()
    vp = calc.compute(win_w, win_h, ScaleMode.INTEGER)
    assert vp.scale_x == expected_scale
    assert vp.scale_y == expected_scale
    assert (vp.width, vp.height) == (exp_w, exp_h)
    assert (vp.bar_left, vp.bar_right) == (bar_x, bar_x)
    assert (vp.bar_top, vp.bar_bottom) == (bar_y, bar_y)


def test_fit_and_stretch_modes() -> None:
    """Verifica diferenca entre Ajustar proporcional com barras e Esticar total."""
    calc = ViewportCalculator()
    fit_vp = calc.compute(1280, 800, ScaleMode.FIT)
    assert fit_vp.width == 1280
    assert fit_vp.height == 720
    assert fit_vp.bar_top == 40
    assert fit_vp.bar_bottom == 40

    stretch_vp = calc.compute(1280, 800, ScaleMode.STRETCH)
    assert stretch_vp.as_gl_tuple() == (0, 0, 1280, 800)
    assert stretch_vp.bar_left == 0 and stretch_vp.bar_top == 0


def test_mouse_conversion_respects_black_bars_and_scale() -> None:
    """Confirma None nas barras pretas e coordenadas exatas 0..960 x 0..540 dentro."""
    calc = ViewportCalculator()
    vp = calc.compute(2560, 1440, ScaleMode.INTEGER)
    # Barras em 1440p com 960x540: esquerda/direita = 320 px, topo/base = 180 px, escala = 2x
    assert calc.to_logical_coords(40.0, 720.0, vp) is None
    assert calc.to_logical_coords(320.0, 40.0, vp) is None
    assert calc.to_logical_coords(2500.0, 720.0, vp) is None
    assert calc.to_logical_coords(320.0, 180.0, vp) == approx((0.0, 0.0))
    assert calc.to_logical_coords(1280.0, 720.0, vp) == approx(
        (LOGICAL_WIDTH / 2.0, LOGICAL_HEIGHT / 2.0)
    )
    assert calc.to_logical_coords(320.0 + 1919.0, 180.0 + 1079.0, vp) == approx(
        (LOGICAL_WIDTH - 0.5, LOGICAL_HEIGHT - 0.5)
    )


def test_settings_store_handles_corrupt_and_invalid_json(tmp_path: pathlib.Path) -> None:
    """Garante fallback seguro para JSON corrompido ou resolucao inexistente."""
    settings_file = tmp_path / "settings.json"
    supported = (DEFAULT_WINDOW_SIZE, (1280, 720), (1920, 1080))
    store = SettingsStore(settings_file, supported_resolutions=supported)

    # Arquivo ausente -> padroes
    assert store.load() == store.defaults()

    # JSON corrompido -> padroes
    settings_file.write_text("{corrupto", encoding="utf-8")
    assert store.load() == store.defaults()

    # Resolucao inexistente (9999x9999) + tipos invalidos -> campos invalidos caem no padrao
    settings_file.write_text(
        '{"mode": "invalido", "width": 9999, "height": 9999, "vsync": "nao", "fps_limit": true, "quality": "low"}',
        encoding="utf-8",
    )
    loaded = store.load()
    assert loaded.mode is DisplayMode.WINDOWED
    assert (loaded.width, loaded.height) == DEFAULT_WINDOW_SIZE
    assert loaded.vsync is True
    assert loaded.fps_limit == 60
    assert loaded.quality is QualityPreset.LOW
    assert loaded.light_scale_pct == 50


def test_display_manager_confirmation_auto_reverts_after_10_seconds(
    tmp_path: pathlib.Path,
) -> None:
    """Valida contagem de 10 s revertendo automaticamente e tambem confirmacao explicita."""
    backend = FakeWindowBackend()
    swap = FakeSwapControl()
    store = SettingsStore(tmp_path / "settings.json", backend.list_supported_resolutions())
    bus = EventBus()
    events: list[DisplayChangedEvent] = []
    bus.subscribe(DisplayChangedEvent, events.append)
    mgr = DisplayManager(backend, swap, store, event_bus=bus)

    original = mgr.settings
    candidate = DisplaySettings(
        mode=DisplayMode.FULLSCREEN,
        width=1920,
        height=1080,
        scale_mode=ScaleMode.INTEGER,
        vsync=False,
    )
    mgr.apply_mode(candidate, require_confirmation=True)
    assert mgr.confirmation.active is True
    assert mgr.settings == candidate
    assert mgr.update_confirmation(CONFIRM_TIMEOUT_SECONDS - 1.0) is False
    assert mgr.confirmation.remaining_seconds == approx(1.0)

    # Expirar 10 s -> reverte automaticamente para original
    assert mgr.update_confirmation(1.5) is True
    assert mgr.confirmation.active is False
    assert mgr.settings == original
    assert swap.enabled is original.vsync
    assert len(events) >= 2


def test_display_manager_confirm_restore_defaults_and_plan_b(
    tmp_path: pathlib.Path,
) -> None:
    """Valida confirmacao persistida, restauracao de padroes e Plano B ao cair contexto."""
    backend = FakeWindowBackend()
    swap = FakeSwapControl()
    reloader = FakeReloader()
    store = SettingsStore(tmp_path / "settings.json", backend.list_supported_resolutions())
    mgr = DisplayManager(backend, swap, store, reloader=reloader)

    borderless_cfg = DisplaySettings(mode=DisplayMode.BORDERLESS, vsync=False)
    mgr.apply_mode(borderless_cfg, require_confirmation=True)
    mgr.confirm_pending()
    assert mgr.confirmation.active is False
    assert store.load().mode is DisplayMode.BORDERLESS

    # Simula perda de contexto durante redimensionamento -> aciona Plano B
    backend.context_intact = False
    mgr.resize(1280, 720)
    assert reloader.reloads == 1

    # Restaurar padroes volta para windowed 960x540
    backend.context_intact = True
    mgr.restore_defaults()
    assert mgr.settings == store.defaults()
    assert "restore" in backend.calls


def test_pygame_backend_applies_spike_window_order() -> None:
    """Confirma restore() antes de size no windowed e size antes de fullscreen exclusivo."""
    from src.rendering.display.sdl_backend import PygameWindowBackend

    events: list[str] = []

    class SpyWindow:
        """Espiao minimo simulando a API pygame.Window."""

        def __init__(self) -> None:
            """Inicializa propriedades observadas pelo backend."""
            self._size = DEFAULT_WINDOW_SIZE
            self.borderless = False
            self.resizable = True

        @property
        def size(self) -> tuple[int, int]:
            """Retorna tamanho simulado."""
            return self._size

        @size.setter
        def size(self, value: tuple[int, int]) -> None:
            """Registra alteracao de tamanho."""
            events.append(f"size:{value[0]}x{value[1]}")
            self._size = value

        def set_windowed(self) -> None:
            """Registra chamada set_windowed."""
            events.append("set_windowed")

        def restore(self) -> None:
            """Registra chamada restore."""
            events.append("restore")

        def set_fullscreen(self, desktop: bool = False) -> None:
            """Registra chamada set_fullscreen."""
            events.append(f"set_fullscreen:desktop={desktop}")

    backend = object.__new__(PygameWindowBackend)
    backend._window = SpyWindow()  # type: ignore[assignment]

    backend.set_windowed(960, 540)
    assert events.index("restore") < events.index("size:960x540")

    events.clear()
    backend.set_fullscreen(1920, 1080)
    assert events.index("size:1920x1080") < events.index("set_fullscreen:desktop=False")


def test_pygame_backend_fullscreen_falls_back_to_borderless_on_sdl_error() -> None:
    """Confirma fallback seguro para desktop=True quando ChangeDisplaySettingsEx falha."""
    import pygame
    from src.rendering.display.sdl_backend import PygameWindowBackend

    calls: list[str] = []

    class FailingExclusiveWindow:
        """Duble que simula DISP_CHANGE_FAILED no fullscreen exclusivo do Windows."""

        def __init__(self) -> None:
            """Inicializa tamanho simulado."""
            self._size = DEFAULT_WINDOW_SIZE

        @property
        def size(self) -> tuple[int, int]:
            """Retorna tamanho atual."""
            return self._size

        @size.setter
        def size(self, value: tuple[int, int]) -> None:
            """Armazena tamanho."""
            self._size = value

        def set_windowed(self) -> None:
            """Registra retorno a janela."""
            calls.append("set_windowed")

        def set_fullscreen(self, desktop: bool = False) -> None:
            """Falha no modo exclusivo e aceita borderless (desktop=True)."""
            calls.append(f"fullscreen:{desktop}")
            if not desktop:
                raise pygame.error("ChangeDisplaySettingsEx() failed: DISP_CHANGE_FAILED")

    backend = object.__new__(PygameWindowBackend)
    backend._window = FailingExclusiveWindow()  # type: ignore[assignment]
    backend.set_fullscreen(1920, 1080)
    assert calls == ["set_windowed", "fullscreen:False", "fullscreen:True"]


def test_sdl_library_discovery_finds_linux_pygame_ce_libs(tmp_path: pathlib.Path) -> None:
    """Bug 4: encontra libSDL2 dentro da pasta irma pygame_ce.libs usada no Linux."""
    from src.rendering.display.sdl_backend import find_sdl_library_candidates

    pkg_dir = tmp_path / "site-packages" / "pygame"
    libs_dir = tmp_path / "site-packages" / "pygame_ce.libs"
    pkg_dir.mkdir(parents=True)
    libs_dir.mkdir(parents=True)
    sdl_core = libs_dir / "libSDL2-2.0-abc123.so.0"
    sdl_img = libs_dir / "libSDL2_image-2.0.so.0"
    sdl_core.write_bytes(b"")
    sdl_img.write_bytes(b"")

    candidates = find_sdl_library_candidates(pkg_dir)
    assert sdl_core in candidates


def test_display_manager_tracks_failed_vsync_and_non_persistent_apply(tmp_path: pathlib.Path) -> None:
    """Bugs 4 e 6: diferencia VSync solicitado do ativo e suporta persist=False."""
    class FailingSwapControl:
        def set_vsync(self, enabled: bool) -> bool:
            _ = enabled
            return False

        def get_vsync(self) -> int | None:
            return None

    backend = FakeWindowBackend()
    store = SettingsStore(tmp_path / "settings.json", backend.list_supported_resolutions())
    saved_orig = DisplaySettings(vsync=True, quality=QualityPreset.HIGH, light_scale_pct=100)
    store.save(saved_orig)
    mgr = DisplayManager(backend, FailingSwapControl(), store)

    assert mgr.settings.vsync is True
    assert mgr.vsync_active is False

    # persist=False (usado por --no-vsync / --igpu-sim) nao sobrescreve settings.json
    override = DisplaySettings(vsync=False, quality=QualityPreset.IGPU_SIM, light_scale_pct=50)
    mgr.apply_mode(override, require_confirmation=False, persist=False)
    assert mgr.settings.quality is QualityPreset.IGPU_SIM
    assert store.load().quality is QualityPreset.HIGH
    assert store.load().vsync is True


load_tests = make_load_tests(globals())
