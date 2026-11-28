"""Aplicacao exploravel da cidade deterministica com menu de opcoes, video e GPU JFA-SDF."""

from __future__ import annotations

import pathlib

import pygame

from config.city import CITY_SEED
from config.display import DEFAULT_SETTINGS_FILENAME, DEFAULT_WINDOW_SIZE, LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.lighting import CITY_MAX_GPU_LIGHTS
from config.performance import QUALITY_PROFILES
from config.time import CLOCK_JUMP_STEP_MINUTES
from config.world import TILE_SIZE
from src.core.events import EventBus
from src.core.rng import DeterministicRNG
from src.core.settings import DisplaySettings, SettingsStore
from src.domain.lighting_model import CameraRect, LightCuller, LightKind, LightRegistry, LightSource, NullShadowProvider
from src.domain.npc.manager import NPCManager, load_interaction_rules, load_npc_directory
from src.domain.time.ambient import ambient_at
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.collider import CityExplorer, compute_clamped_camera
from src.domain.world.emissive_lights import build_building_window_lights, select_city_visible_lights
from src.domain.world.loader import load_city
from src.rendering.city.gl_renderer import ModernGLCityRenderer
from src.rendering.city.protocol import CityRenderer, CityViewState, ViewerDebugFlags
from src.rendering.city.pygame_renderer import PygameCityRenderer
from src.rendering.display import DisplayManager, PygameWindowBackend, SdlSwapControl
from src.ui.options_menu import MenuAction, OptionsMenuController

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent.parent.parent
CITY_JSON_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "city_v1.json"
POI_JSON_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "poi.json"
RULES_JSON_PATH: pathlib.Path = ROOT_DIR / "data" / "interaction_rules.json"
GAME_NPCS_DIR: pathlib.Path = ROOT_DIR / "data" / "npcs"
DEMO_NPCS_DIR: pathlib.Path = ROOT_DIR / "tests" / "fixtures" / "npcs"
DEFAULT_VIEWER_SIZE: tuple[int, int] = DEFAULT_WINDOW_SIZE


class CityExplorerApp:
    """Loop interativo da cidade com sombras GPU, menu de opcoes (ESC), video e NPCs."""

    def __init__(
        self,
        demo_npcs: bool = False,
        duration: float = 0.0,
        use_cpu_renderer: bool = False,
    ) -> None:
        """Carrega city_v1.json (sem gerar em runtime), inicializa relogio, luzes e NPCs."""
        self._city = load_city(CITY_JSON_PATH, POI_JSON_PATH)
        self._explorer = CityExplorer(self._city, TILE_SIZE)
        self._clock, self._culler, self._debug = GameClock(), LightCuller(), ViewerDebugFlags()
        self._lights, self._torch = self._build_lighting()
        self._npcs = self._build_npc_manager(demo_npcs)
        self._duration, self._use_cpu = duration, use_cpu_renderer
        self._win_size, self._elapsed_s, self._max_lights, self._fps_cap = DEFAULT_VIEWER_SIZE, 0.0, CITY_MAX_GPU_LIGHTS, 60
        self._init_runtime_handles()

    def _init_runtime_handles(self) -> None:
        """Inicializa referencias opcionais de janela OpenGL, DisplayManager e menu."""
        self._backend: PygameWindowBackend | None = None
        self._display: DisplayManager | None = None
        self._menu: OptionsMenuController | None = None
        self._gl_renderer: ModernGLCityRenderer | None = None

    def _build_lighting(self) -> tuple[LightRegistry, LightSource]:
        """Registra tocha do jogador e fontes de derramamento emissivo das janelas."""
        reg = LightRegistry()
        torch = LightSource("player_torch", self._explorer.x, self._explorer.y, float(TILE_SIZE) * 5.2, (1.0, 0.80, 0.45), 1.45, LightKind.LANTERN, 0.04, 8.0, 0.0, True)
        reg.register(torch)
        for win_light in build_building_window_lights(self._city.poi_catalog, TILE_SIZE):
            reg.register(win_light)
        return (reg, torch)

    def _build_npc_manager(self, demo_npcs: bool) -> NPCManager:
        """Cria NPCManager (0 NPCs em data/npcs por padrao; 5 fixtures se --demo-npcs)."""
        rules = load_interaction_rules(RULES_JSON_PATH)
        defs = load_npc_directory(DEMO_NPCS_DIR if demo_npcs else GAME_NPCS_DIR)
        mgr = NPCManager(self._city.poi_catalog, rules, DeterministicRNG(CITY_SEED), defs)
        mgr.initialize(self._clock)
        return mgr

    def run(self) -> None:
        """Abre janela OpenGL 3.30 com DisplayManager/Menu (ESC) ou fallback CPU 2D."""
        mode = "CPU 2D" if self._use_cpu else "GPU OpenGL 3.30 (JFA-SDF)"
        print(f"Alderwick Cidade ({CITY_JSON_PATH.name}) | {mode} | Seed={self._city.params.seed} | SHA={self._city.content_sha256[:12]} | NPCs={len(self._npcs.states)}")
        pygame.init()
        if self._use_cpu:
            self._run_cpu_window()
        else:
            self._run_gl_window()
        pygame.quit()

    def reload_gpu_resources(self) -> None:
        """Plano B: recria ModernGLCityRenderer e textura do menu se o contexto GL resetar."""
        if self._backend is None:
            return
        if self._gl_renderer is not None:
            self._gl_renderer.release()
        self._win_size = self._backend.size
        self._gl_renderer = ModernGLCityRenderer(self._backend.context, self._city, self._win_size, TILE_SIZE)
        if self._menu is not None:
            self._menu.reload(self._backend.context)

    def _run_gl_window(self) -> None:
        """Inicializa DisplayManager, OptionsMenu (ESC) e ModernGLCityRenderer e roda o loop."""
        self._init_gl_display_and_menu()
        assert self._backend is not None and self._gl_renderer is not None
        self._run_loop(self._gl_renderer, pygame.time.Clock(), self._backend.flip)
        self._cleanup_gl_window()

    def _init_gl_display_and_menu(self) -> None:
        """Cria backend OpenGL, carrega settings.json, aplica video e instancia menu ESC."""
        self._backend = PygameWindowBackend("Alderwick — Cidade (GPU JFA-SDF)", DEFAULT_VIEWER_SIZE)
        resolutions = self._backend.list_supported_resolutions()
        store = SettingsStore(ROOT_DIR / DEFAULT_SETTINGS_FILENAME, resolutions)
        self._display = DisplayManager(self._backend, SdlSwapControl(), store, EventBus(), reloader=self)
        self._win_size = self._backend.size
        self._gl_renderer = ModernGLCityRenderer(self._backend.context, self._city, self._win_size, TILE_SIZE)
        self._menu = OptionsMenuController(self._backend.context, self._display, resolutions, self._on_settings_applied, start_open=False)
        self._on_settings_applied(self._display.settings)

    def _cleanup_gl_window(self) -> None:
        """Libera menu, renderer GPU e janela OpenGL ao encerrar."""
        if self._menu is not None:
            self._menu.release()
        if self._gl_renderer is not None:
            self._gl_renderer.release()
        if self._backend is not None:
            self._backend.destroy()

    def _on_settings_applied(self, cfg: DisplaySettings) -> None:
        """Sincroniza tamanho da janela, qualidade grafica (luzes) e limite de FPS/VSync."""
        if self._backend is not None:
            self._win_size = self._backend.size
        if self._gl_renderer is not None:
            self._gl_renderer.resize(*self._win_size)
        profile = QUALITY_PROFILES[cfg.quality]
        self._max_lights = min(CITY_MAX_GPU_LIGHTS, profile.max_lights * 2)
        self._fps_cap = 0 if cfg.vsync else cfg.fps_limit

    def _run_cpu_window(self) -> None:
        """Executa fallback pygame 2D sem OpenGL (--cpu-renderer)."""
        screen = pygame.display.set_mode(DEFAULT_VIEWER_SIZE, pygame.RESIZABLE)
        pygame.display.set_caption("Alderwick — Cidade (Fallback CPU 2D)")
        renderer = PygameCityRenderer(screen, self._city, TILE_SIZE, NullShadowProvider())
        self._run_loop(renderer, pygame.time.Clock(), pygame.display.flip)
        renderer.release()

    def _run_loop(self, renderer: CityRenderer, pg_clock: pygame.time.Clock, flip_fn: object) -> None:
        """Executa ciclo de eventos, menu ESC, fisica, relogio e renderizacao."""
        running = True
        while running:
            dt = min(0.05, pg_clock.tick(self._fps_cap) / 1000.0)
            self._elapsed_s += dt
            active_r: CityRenderer = self._gl_renderer if self._gl_renderer is not None else renderer
            running = self._poll_events(active_r) and (self._duration <= 0.0 or self._elapsed_s < self._duration)
            self._update(dt)
            self._render_frame(active_r, pg_clock.get_fps(), flip_fn)

    def _render_frame(self, renderer: CityRenderer, fps: float, flip_fn: object) -> None:
        """Renderiza cidade iluminada, sobrepoe menu de opcoes quando aberto e faz flip."""
        renderer.render(self._build_view_state(fps))
        if self._menu is not None and self._gl_renderer is not None:
            menu_tex = self._menu.get_overlay_texture(self._win_size)
            if menu_tex is not None:
                self._gl_renderer.render_overlay_texture(menu_tex)
        flip_fn()  # type: ignore[operator]

    def _poll_events(self, renderer: CityRenderer) -> bool:
        """Processa fechamento, redimensionamento, menu ESC e atalhos da cidade."""
        for ev in pygame.event.get():
            if not self._handle_event(renderer, ev):
                return False
        return True

    def _handle_event(self, renderer: CityRenderer, ev: pygame.event.Event) -> bool:
        """Roteia um unico evento pygame priorizando janela e menu de opcoes."""
        if ev.type in (pygame.QUIT, pygame.WINDOWCLOSE):
            return False
        if ev.type in (pygame.VIDEORESIZE, pygame.WINDOWRESIZED, pygame.WINDOWSIZECHANGED):
            self._apply_resize(renderer, ev)
            return True
        if self._menu is not None:
            return self._route_menu_event(ev)
        return True if ev.type != pygame.KEYDOWN else self._handle_key(ev.key)

    def _route_menu_event(self, ev: pygame.event.Event) -> bool:
        """Entrega evento ao menu ESC impedindo vazamento para gameplay ao abrir/fechar."""
        assert self._menu is not None
        was_open = self._menu.is_open
        if self._menu.handle_event(ev) is MenuAction.QUIT_GAME:
            return False
        if was_open or self._menu.is_open:
            return True
        return True if ev.type != pygame.KEYDOWN else self._handle_key(ev.key)

    def _apply_resize(self, renderer: CityRenderer, ev: pygame.event.Event) -> None:
        """Sincroniza tamanho interno da janela, DisplayManager e buffers do renderer."""
        if self._backend is not None and self._display is not None:
            self._win_size = self._backend.size
            self._display.resize(*self._win_size)
        else:
            w = getattr(ev, "w", getattr(ev, "x", self._win_size[0]))
            h = getattr(ev, "h", getattr(ev, "y", self._win_size[1]))
            self._win_size = (max(64, int(w)), max(64, int(h)))
        renderer.resize(*self._win_size)

    def _handle_key(self, key: int) -> bool:
        """Executa atalhos de controle do tempo, tocha e diagnostico."""
        if key == pygame.K_ESCAPE:
            return self._menu is not None
        if not self._handle_clock_key(key):
            self._handle_view_key(key)
        return True

    def _handle_clock_key(self, key: int) -> bool:
        """Processa atalhos de relogio (P, T, [ e ]) retornando True se tratados."""
        if key == pygame.K_p:
            self._clock.toggle_pause()
            return True
        if key == pygame.K_t:
            self._clock.cycle_speed()
            return True
        if key in (pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET):
            self._step_clock(-CLOCK_JUMP_STEP_MINUTES if key == pygame.K_LEFTBRACKET else CLOCK_JUMP_STEP_MINUTES)
            return True
        return False

    def _handle_view_key(self, key: int) -> None:
        """Alterna tocha, zoom e overlays F1..F5."""
        if key == pygame.K_l:
            self._torch.enabled = not self._torch.enabled
        elif key == pygame.K_z:
            self._debug.cycle_zoom()
        else:
            self._toggle_debug_flag(key)

    def _toggle_debug_flag(self, key: int) -> None:
        """Alterna overlays F1 (grade), F2 (distritos), F3 (colisao), F4 (POIs) e F5 (HUD)."""
        attr = {
            pygame.K_F1: "show_grid", pygame.K_F2: "show_districts",
            pygame.K_F3: "show_collision", pygame.K_F4: "show_pois", pygame.K_F5: "show_hud",
        }.get(key)
        if attr is not None:
            setattr(self._debug, attr, not getattr(self._debug, attr))

    def _step_clock(self, delta_min: float) -> None:
        """Avanca ou rebobina o relogio disparando eventos de NPCs."""
        report = self._clock.jump_minutes(delta_min)
        self._npcs.on_clock_event(self._clock, report)

    def _update(self, dt: float) -> None:
        """Atualiza temporizador do menu e move jogador/relogio quando o menu esta fechado."""
        if self._menu is not None:
            self._menu.update(dt)
            if self._menu.is_open:
                return
        keys = pygame.key.get_pressed()
        ix = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT])
        iy = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP])
        self._explorer.move(ix, iy, dt)
        self._torch.x, self._torch.y = self._explorer.x, self._explorer.y
        self._npcs.on_clock_event(self._clock, self._clock.advance(dt))

    def _compute_camera(self) -> tuple[float, float]:
        """Calcula origem (cam_x, cam_y) centralizada no explorador no espaco logico."""
        vw, vh = self._view_canvas_size()
        z = self._debug.zoom
        ww, wh = float(self._city.params.width * TILE_SIZE), float(self._city.params.height * TILE_SIZE)
        return compute_clamped_camera(self._explorer.x, self._explorer.y, vw / z, vh / z, ww, wh)

    def _view_canvas_size(self) -> tuple[int, int]:
        """Retorna resolucao logica 960x540 no modo GPU ou tamanho de janela no modo CPU."""
        return (LOGICAL_WIDTH, LOGICAL_HEIGHT) if not self._use_cpu else self._win_size

    def _build_view_state(self, fps: float) -> CityViewState:
        """Empacota CityViewState somente-leitura com frustum culling e viewport ativo."""
        cam_x, cam_y = self._compute_camera()
        vw, vh = self._view_canvas_size()
        cam = CameraRect(cam_x, cam_y, vw / self._debug.zoom, vh / self._debug.zoom)
        lights = select_city_visible_lights(self._lights, self._culler, cam, self._clock.phase.value, self._max_lights)
        vp = self._display.viewport if self._display is not None else None
        return CityViewState(
            self._explorer.x, self._explorer.y, self._explorer.radius, cam_x, cam_y, self._clock,
            ambient_at(self._clock), celestial_at(self._clock), lights, self._npcs.states,
            self._npcs.last_social_events, fps, self._torch.enabled, self._elapsed_s, self._debug, vp,
        )
