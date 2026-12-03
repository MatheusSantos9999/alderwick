"""Aplicacao exploravel da cidade deterministica com menu de opcoes, video e GPU JFA-SDF."""

from __future__ import annotations

import pathlib
import time

import pygame

from config.city import CITY_SEED
from config.display import DEFAULT_SETTINGS_FILENAME, DEFAULT_WINDOW_SIZE, LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.lighting import CITY_MAX_GPU_LIGHTS
from config.performance import MODAL_SPIKE_THRESHOLD_S, QUALITY_PROFILES, TARGET_FPS
from config.time import CLOCK_JUMP_STEP_MINUTES
from config.world import TILE_SIZE
from src.core.events import EventBus
from src.core.rng import DeterministicRNG
from src.core.settings import DisplaySettings, SettingsStore
from src.domain.economy import MerchantRegistry, PlayerWallet, TradeController
from src.domain.lighting_model import CameraRect, LightCuller, LightKind, LightRegistry, LightSource, NullShadowProvider
from src.domain.npc.citizens import CitizenPopulation, VisibleCitizen
from src.domain.npc.dialogue import DialogueController
from src.domain.npc.manager import NPCManager, load_interaction_rules, load_npc_directory
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.emissive_lights import (
    build_building_window_lights,
    build_plaza_landmark_lights,
)
from src.domain.world.loader import load_city
from src.domain.world.scene_session import WorldSceneSession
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
MAX_SIM_SUBSTEP_S: float = 0.05


def compute_effective_fps_cap(fps_limit: int, vsync_active: bool, refresh_hz: int = TARGET_FPS) -> int:
    """Calcula limite de FPS efetivo respeitando limites menores que a taxa do monitor."""
    if fps_limit <= 0:
        return 0
    if vsync_active and fps_limit >= max(1, refresh_hz):
        return 0
    return fps_limit


class CityExplorerApp:
    """Loop interativo da cidade com sombras GPU, menu de opcoes (ESC), video e NPCs."""

    def __init__(
        self,
        demo_npcs: bool = False,
        duration: float = 0.0,
        use_cpu_renderer: bool = False,
        city_path: pathlib.Path | None = None,
        poi_path: pathlib.Path | None = None,
    ) -> None:
        """Carrega mapa versionado (ou pasta de teste), inicializa relogio, luzes e NPCs."""
        self._city_path = city_path or CITY_JSON_PATH
        self._poi_path, self._city = poi_path or (self._city_path.parent / "poi.json"), load_city(self._city_path, poi_path or (self._city_path.parent / "poi.json"))
        self._session = WorldSceneSession(self._city, TILE_SIZE)
        self._explorer, self._clock, self._culler, self._debug = self._session.city_explorer, GameClock(), LightCuller(), ViewerDebugFlags()
        self._lights, self._torch = self._build_lighting()
        self._citizens, self._npcs = self._build_population(demo_npcs)
        self._wallet, self._merchants = PlayerWallet(), MerchantRegistry()
        self._dialogue, self._trade, self._duration, self._use_cpu = DialogueController(), TradeController(self._wallet, self._merchants), duration, use_cpu_renderer
        self._win_size, self._elapsed_s, self._max_lights, self._fps_cap = DEFAULT_VIEWER_SIZE, 0.0, CITY_MAX_GPU_LIGHTS, 60
        self._init_runtime_handles()

    def _init_runtime_handles(self) -> None:
        """Inicializa referencias opcionais de janela OpenGL, DisplayManager e menu."""
        self._backend: PygameWindowBackend | None = None
        self._display: DisplayManager | None = None
        self._menu: OptionsMenuController | None = None
        self._gl_renderer: ModernGLCityRenderer | None = None

    def _build_lighting(self) -> tuple[LightRegistry, LightSource]:
        """Registra tocha do jogador (apagada de dia), janelas emissivas e lampioes."""
        reg = LightRegistry()
        torch = LightSource("player_torch", self._explorer.x, self._explorer.y, float(TILE_SIZE) * 5.2, (1.0, 0.80, 0.45), 1.35, LightKind.LANTERN, 0.04, 8.0, 0.0, True, enabled=False)
        reg.register(torch)
        for light in (*build_building_window_lights(self._city.poi_catalog, TILE_SIZE), *build_plaza_landmark_lights(self._city, TILE_SIZE)):
            reg.register(light)
        return (reg, torch)

    def _build_population(self, demo_npcs: bool) -> tuple[CitizenPopulation | None, NPCManager | CitizenPopulation]:
        """Cria 30 cidadaos de Alderwick por padrao ou 5 fixtures JSON se --demo-npcs."""
        rules = load_interaction_rules(RULES_JSON_PATH)
        if demo_npcs:
            defs = load_npc_directory(DEMO_NPCS_DIR)
            mgr = NPCManager(self._city.poi_catalog, rules, DeterministicRNG(CITY_SEED), defs)
            mgr.initialize(self._clock)
            return (None, mgr)
        pop = CitizenPopulation(self._city, rules, self._city.params.seed, self._clock)
        return (pop, pop)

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
        pct = self._display.settings.light_scale_pct if self._display is not None else 100
        self._gl_renderer = ModernGLCityRenderer(self._backend.context, self._city, self._win_size, TILE_SIZE, light_scale_pct=pct)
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
        pct = self._display.settings.light_scale_pct
        self._gl_renderer = ModernGLCityRenderer(self._backend.context, self._city, self._win_size, TILE_SIZE, light_scale_pct=pct)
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
        """Sincroniza janela, luzes/Escala da luz, VSync efetivo e limite de FPS."""
        if self._backend is not None:
            self._win_size = self._backend.size
        if self._gl_renderer is not None:
            self._gl_renderer.resize(*self._win_size)
            self._gl_renderer.set_light_scale_pct(cfg.light_scale_pct)
        self._max_lights = min(CITY_MAX_GPU_LIGHTS, QUALITY_PROFILES[cfg.quality].max_lights * 2)
        vsync_on = self._display.vsync_active if self._display is not None else cfg.vsync
        hz = self._backend.refresh_rate() if self._backend is not None else TARGET_FPS
        self._fps_cap = compute_effective_fps_cap(cfg.fps_limit, vsync_on, hz)

    def _run_cpu_window(self) -> None:
        """Executa fallback pygame 2D sem OpenGL (--cpu-renderer)."""
        screen = pygame.display.set_mode(DEFAULT_VIEWER_SIZE, pygame.RESIZABLE)
        pygame.display.set_caption("Alderwick — Cidade (Fallback CPU 2D)")
        renderer = PygameCityRenderer(screen, self._city, TILE_SIZE, NullShadowProvider())
        self._run_loop(renderer, pygame.time.Clock(), pygame.display.flip)
        renderer.release()

    def _current_renderer(self, fallback: CityRenderer) -> CityRenderer:
        """Retorna o renderer vigente (atualizado apos Plano B/recarga) em vez de instancia antiga."""
        return self._gl_renderer if self._gl_renderer is not None else fallback

    def _run_loop(self, renderer: CityRenderer, pg_clock: pygame.time.Clock, flip_fn: object) -> None:
        """Executa ciclo separando tempo real (temporizadores) do passo de simulacao."""
        last_t, running = time.perf_counter(), True
        while running:
            pg_clock.tick(self._fps_cap)
            now = time.perf_counter()
            raw_dt, last_t = max(0.0, now - last_t), now
            running = self.step_frame(renderer, raw_dt, pg_clock.get_fps(), flip_fn)

    def step_frame(
        self,
        fallback_renderer: CityRenderer,
        raw_dt: float,
        fps: float,
        flip_fn: object,
        move_axis: tuple[float, float] | None = None,
    ) -> bool:
        """Processa um quadro usando sempre o renderer vigente apos eventos e confirmacao."""
        self._elapsed_s += max(0.0, raw_dt)
        if not self._poll_events(fallback_renderer):
            return False
        if self._duration > 0.0 and self._elapsed_s >= self._duration:
            return False
        self._update(max(0.0, raw_dt), move_axis)
        self._render_frame(self._current_renderer(fallback_renderer), fps, flip_fn)
        return True

    def _render_frame(self, renderer: CityRenderer, fps: float, flip_fn: object) -> None:
        """Renderiza cidade iluminada, sobrepoe menu de opcoes quando aberto e faz flip."""
        renderer.render(self._build_view_state(fps))
        if self._menu is not None and self._gl_renderer is not None:
            menu_tex = self._menu.get_overlay_texture(self._win_size)
            if menu_tex is not None:
                self._gl_renderer.render_overlay_texture(menu_tex)
        flip_fn()  # type: ignore[operator]

    def _poll_events(self, fallback_renderer: CityRenderer) -> bool:
        """Processa fechamento, redimensionamento, menu ESC e atalhos da cidade."""
        for ev in pygame.event.get():
            if not self._handle_event(fallback_renderer, ev):
                return False
        return True

    def _handle_event(self, fallback_renderer: CityRenderer, ev: pygame.event.Event) -> bool:
        """Roteia um unico evento pygame priorizando janela, modais e menu ESC."""
        if ev.type in (pygame.QUIT, pygame.WINDOWCLOSE):
            return False
        if ev.type in (pygame.VIDEORESIZE, pygame.WINDOWRESIZED, pygame.WINDOWSIZECHANGED):
            self._apply_resize(fallback_renderer, ev)
            return True
        if (self._trade.is_open or self._dialogue.is_open) and ev.type == pygame.KEYDOWN:
            return self._handle_trade_key(ev.key) if self._trade.is_open else self._handle_dialogue_key(ev.key)
        if self._menu is not None:
            return self._route_menu_event(ev)
        return True if ev.type != pygame.KEYDOWN else self._handle_key(ev.key)

    def _handle_trade_key(self, key: int) -> bool:
        """Controla navegacao, troca de aba Comprar/Vender, confirmacao e fechamento."""
        if key == pygame.K_ESCAPE:
            self._trade.close()
        elif key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
            self._trade.move_selection(-1 if key in (pygame.K_UP, pygame.K_w) else 1)
        elif key in (pygame.K_TAB, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
            self._trade.toggle_mode()
        elif key in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE):
            self._trade.execute_selected()
        return True

    def _handle_dialogue_key(self, key: int) -> bool:
        """Avanca/encerra dialogo ou abre troca direta com [B] se for mercador acordado."""
        if key == pygame.K_ESCAPE:
            self._dialogue.close()
        elif key == pygame.K_b and self._dialogue.speaker is not None and self._dialogue.view() is not None and self._dialogue.view().can_trade:  # type: ignore[union-attr]
            sp = self._dialogue.speaker
            self._dialogue.close()
            self._trade.open(sp)
        elif key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
            self._dialogue.advance()
        return True

    def _route_menu_event(self, ev: pygame.event.Event) -> bool:
        """Entrega evento ao menu ESC impedindo vazamento para gameplay ao abrir/fechar."""
        assert self._menu is not None
        was_open = self._menu.is_open
        if self._menu.handle_event(ev) is MenuAction.QUIT_GAME:
            return False
        if was_open or self._menu.is_open:
            return True
        return True if ev.type != pygame.KEYDOWN else self._handle_key(ev.key)

    def _apply_resize(self, fallback_renderer: CityRenderer, ev: pygame.event.Event) -> None:
        """Sincroniza tamanho da janela, DisplayManager e redimensiona o renderer vigente."""
        if self._backend is not None and self._display is not None:
            self._win_size = self._backend.size
            self._display.resize(*self._win_size)
        else:
            w = getattr(ev, "w", getattr(ev, "x", self._win_size[0]))
            h = getattr(ev, "h", getattr(ev, "y", self._win_size[1]))
            self._win_size = (max(64, int(w)), max(64, int(h)))
        self._current_renderer(fallback_renderer).resize(*self._win_size)

    def _handle_key(self, key: int) -> bool:
        """Executa atalhos de interacao (E), trocas (B), relogio, tocha e diagnostico."""
        if key == pygame.K_ESCAPE:
            return self._menu is not None
        if key in (pygame.K_e, pygame.K_RETURN, pygame.K_b):
            self._trigger_merchant_trade() if key == pygame.K_b else self._trigger_context_interact()
            return True
        if not self._handle_clock_key(key):
            self._handle_view_key(key)
        return True

    def _trigger_context_interact(self) -> None:
        """Prioriza conversa com cidadao proximo ou aciona entrada/saida de porta."""
        if self._session.fade_alpha > 0.0:
            return
        if self._citizens is not None:
            near = self._citizens.find_nearby_citizen(self._session.player_x, self._session.player_y, self._session.active_interior, float(TILE_SIZE))
            if near is not None:
                self._dialogue.open(near[0], near[1], self._clock, self._merchants.is_merchant(near[0]))
                return
        self._session.trigger_interact()

    def _trigger_merchant_trade(self) -> None:
        """Abre painel de trocas quando ha um mercador acordado dentro do raio de alcance."""
        if self._session.fade_alpha > 0.0 or self._citizens is None:
            return
        near = self._citizens.find_nearby_citizen(self._session.player_x, self._session.player_y, self._session.active_interior, float(TILE_SIZE))
        if near is not None and not near[2].is_sleeping and self._merchants.is_merchant(near[0]):
            self._trade.open(near[0])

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

    def _update(self, raw_dt: float, move_axis: tuple[float, float] | None = None) -> None:
        """Avanca menu, fade real de portas e simulacao (pausando passos durante dialogo)."""
        if self._menu is not None:
            self._menu.update(raw_dt)
            if self._menu.is_open:
                return
        self._session.update_fade(raw_dt)
        sim_dt = min(raw_dt, MODAL_SPIKE_THRESHOLD_S)
        modal_open = self._dialogue.is_open or self._trade.is_open
        ix, iy = (0.0, 0.0) if modal_open else (move_axis if move_axis is not None else self._read_move_axis())
        self._advance_simulation(sim_dt, ix, iy)

    def _read_move_axis(self) -> tuple[float, float]:
        """Le teclas WASD/Setas retornando vetor bruto (ix, iy) em [-1, 1]."""
        keys = pygame.key.get_pressed()
        ix = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT])
        iy = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP])
        return (ix, iy)

    def _advance_simulation(self, sim_dt: float, ix: float, iy: float) -> None:
        """Integra fisica da cena ativa, relogio e caminhada A* dos cidadaos em subpassos."""
        remaining = sim_dt
        paused_id = self._paused_citizen_id()
        while remaining > 1e-9:
            step = min(remaining, MAX_SIM_SUBSTEP_S)
            self._session.move(ix, iy, step)
            self._torch.x, self._torch.y = self._session.player_x, self._session.player_y
            self._step_clock_and_citizens(step, paused_id)
            remaining -= step

    def _paused_citizen_id(self) -> str | None:
        """Retorna npc_id que deve permanecer parado por estar em conversa ou troca."""
        if self._trade.is_open:
            return self._trade.active_merchant_id
        view = self._dialogue.view()
        return view.npc_id if view is not None else None

    def _step_clock_and_citizens(self, step: float, paused_npc_id: str | None) -> None:
        """Avanca relogio de dominio, dispara eventos e caminha cidadaos continuamente."""
        report = self._clock.advance(step)
        if self._citizens is not None:
            self._citizens.on_clock_event(self._clock, report, instant=False)
            if not self._clock.paused:
                self._citizens.step(step, self._session.active_interior, paused_npc_id)
        else:
            self._npcs.on_clock_event(self._clock, report)

    def _compute_camera(self) -> tuple[float, float]:
        """Calcula origem (cam_x, cam_y) centralizada na sala interna ou na cidade."""
        vw, vh = self._view_canvas_size()
        return self._session.compute_camera(vw / self._debug.zoom, vh / self._debug.zoom)

    def _view_canvas_size(self) -> tuple[int, int]:
        """Retorna resolucao logica 960x540 no modo GPU ou tamanho de janela no modo CPU."""
        return (LOGICAL_WIDTH, LOGICAL_HEIGHT) if not self._use_cpu else self._win_size

    def _visible_citizens(self) -> tuple[VisibleCitizen, ...]:
        """Lista cidadaos atualmente na cena ativa (exterior ou interior corrente)."""
        if self._citizens is None:
            return ()
        room = self._session.active_interior
        return self._citizens.visible_in_interior(room) if room is not None else self._citizens.visible_in_exterior()

    def _current_prompt(self) -> str:
        """Retorna banner contextual de conversa/troca com NPC ou entrada/saida de porta."""
        if self._dialogue.is_open or self._trade.is_open or self._session.fade_alpha > 0.0:
            return ""
        if self._citizens is not None:
            near = self._citizens.find_nearby_citizen(self._session.player_x, self._session.player_y, self._session.active_interior, float(TILE_SIZE))
            if near is not None:
                return self._format_citizen_prompt(near[0].name, near[0].role, not near[2].is_sleeping and self._merchants.is_merchant(near[0]))
        return self._session.interaction_prompt()

    def _format_citizen_prompt(self, name: str, role: str, can_trade: bool) -> str:
        """Formata placa de interacao destacando atalho [B] Negociar para mercadores."""
        if can_trade:
            return f"[E] Conversar  |  [B] Negociar: {name} ({role})"
        return f"[E] Conversar: {name} ({role})"

    def _build_view_state(self, fps: float) -> CityViewState:
        """Empacota CityViewState somente-leitura com interior, cidadaos, dialogo e trocas."""
        cam_x, cam_y = self._compute_camera()
        vw, vh = self._view_canvas_size()
        cam = CameraRect(cam_x, cam_y, vw / self._debug.zoom, vh / self._debug.zoom)
        lights = self._session.select_lights(self._lights, self._culler, cam, self._clock.phase.value, self._max_lights, self._torch)
        vp = self._display.viewport if self._display is not None else None
        return CityViewState(
            self._session.player_x, self._session.player_y, self._session.player_radius, cam_x, cam_y, self._clock, self._session.current_ambient(self._clock),
            celestial_at(self._clock), lights, self._npcs.states, self._npcs.last_social_events, fps, self._torch.enabled, self._elapsed_s, self._debug, vp,
            self._session.active_interior, self._session.fade_alpha, self._current_prompt(), self._visible_citizens(), self._dialogue.view(), self._trade.view(), self._wallet.gold,
        )
