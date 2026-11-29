"""Aplicacao executavel da Fase 1d: iluminacao 1D GPU + menu completo de opcoes."""

from __future__ import annotations

import argparse
import pathlib
import platform
import time

import moderngl
import pygame

from config.display import (
    DEFAULT_SETTINGS_FILENAME,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    QualityPreset,
)
from config.performance import QUALITY_PROFILES
from src.core.events import EventBus
from src.core.loop import GameLoop
from src.core.settings import DisplaySettings, SettingsStore
from src.domain.explorer import LightingSandboxScene
from src.domain.lighting_model import CameraRect, LightCuller
from src.rendering.display import DisplayManager, PygameWindowBackend, SdlSwapControl
from src.rendering.lighting import GpuProfiler, LightingPipeline, LightingRenderStats
from src.ui.hud import DiagnosticsHud
from src.ui.options_menu import MenuAction, OptionsMenuController

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent


class AlderwickApp:
    """Raiz de composicao da Fase 1d conectando core, domain, rendering e ui."""

    def __init__(
        self,
        igpu_sim: bool = False,
        no_vsync: bool = False,
        stress_lights: bool = False,
        duration: float = 0.0,
    ) -> None:
        """Instancia janela OpenGL unica, DisplayManager, menu de opcoes e motor 1D.

        Args:
            igpu_sim: Ativa perfil simulado de iGPU (luz a 50%, max 4 luzes).
            no_vsync: Desliga VSync na inicializacao para benchmark bruto.
            stress_lights: Inicia com 8 luzes em vez das 3 padrao.
            duration: Encerra automaticamente apos N segundos (0 = menu interativo).
        """
        self._igpu_sim = igpu_sim
        self._no_vsync = no_vsync
        self._duration = duration
        self._start_time = time.perf_counter()
        self._show_occluders = False
        resolutions = self._init_display_stack()
        self._init_render_stack(resolutions)
        self._init_world_and_loop(stress_lights)

    def _init_display_stack(self) -> tuple[tuple[int, int], ...]:
        """Cria janela OpenGL unica, controle de VSync, SettingsStore e DisplayManager.

        Returns:
            Resolucoes suportadas detectadas do monitor + presets.
        """
        self._backend = PygameWindowBackend()
        self._swap = SdlSwapControl()
        self._bus = EventBus()
        resolutions = self._backend.list_supported_resolutions()
        self._store = SettingsStore(ROOT_DIR / DEFAULT_SETTINGS_FILENAME, resolutions)
        self._display = DisplayManager(self._backend, self._swap, self._store, self._bus, reloader=self)
        self._apply_launch_overrides()
        return resolutions

    def _init_render_stack(self, resolutions: tuple[tuple[int, int], ...]) -> None:
        """Inicializa profiler GPU, pipeline 1D, HUD e controlador do menu de opcoes.

        Args:
            resolutions: Lista de resolucoes exibiveis no menu de opcoes.
        """
        cfg = self._display.settings
        ctx = self._backend.context
        self._profiler = GpuProfiler(ctx, enabled=True)
        self._pipeline = LightingPipeline(ctx, self._profiler, quality=cfg.quality, light_scale_pct=cfg.light_scale_pct)
        self._hud = DiagnosticsHud(ctx)
        self._menu = OptionsMenuController(ctx, self._display, resolutions, self._on_settings_applied, self._duration <= 0.0)

    def _init_world_and_loop(self, stress_lights: bool) -> None:
        """Inicializa cena de iluminacao, camera, culler e game loop fixo.

        Args:
            stress_lights: Se True, inicia com 8 luzes em vez de 3.
        """
        cfg = self._display.settings
        self._scene = LightingSandboxScene(stress_lights=stress_lights)
        self._culler = LightCuller()
        self._camera = CameraRect(0.0, 0.0, float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT))
        self._last_stats = LightingRenderStats(0, 0, (LOGICAL_WIDTH, LOGICAL_HEIGHT), self._pipeline.profile.soft_shadow_taps)
        fps_cap = 0 if self._no_vsync else cfg.fps_limit
        self._loop = GameLoop(
            self, fps_limit=fps_cap, vsync_enabled=self._display.vsync_active,
            refresh_rate=self._backend.refresh_rate(),
        )

    def _apply_launch_overrides(self) -> None:
        """Aplica flags --igpu-sim e --no-vsync apenas na execucao atual sem salvar settings.json."""
        if not self._igpu_sim and not self._no_vsync:
            return
        cfg = self._display.settings
        quality = QualityPreset.IGPU_SIM if self._igpu_sim else cfg.quality
        light_pct = QUALITY_PROFILES[quality].light_scale_pct if self._igpu_sim else cfg.light_scale_pct
        vsync = False if self._no_vsync else cfg.vsync
        updated = DisplaySettings(cfg.mode, cfg.width, cfg.height, cfg.scale_mode, vsync, cfg.fps_limit, quality, light_pct)
        self._display.apply_mode(updated, require_confirmation=False, persist=False)

    def _on_settings_applied(self, cfg: DisplaySettings) -> None:
        """Sincroniza pipeline de luz, pacing do loop e metricas apos mudar opcoes."""
        profile = QUALITY_PROFILES[cfg.quality]
        self._igpu_sim = cfg.quality is QualityPreset.IGPU_SIM
        self._pipeline.configure_quality(profile, cfg.light_scale_pct)
        self._loop.set_pacing(0 if self._no_vsync else cfg.fps_limit, self._display.vsync_active, self._backend.refresh_rate())
        self._culler.invalidate_all()
        self._loop.metrics.reset()
        self._profiler.reset()

    def reload_gpu_resources(self) -> None:
        """Executa Plano B recarregando shaders, FBOs, HUD, menu e cache 1D."""
        self._pipeline.reload_gpu_resources()
        self._hud.reload(self._backend.context)
        self._menu.reload(self._backend.context)
        self._culler.invalidate_all()

    def poll_events(self) -> bool:
        """Processa entradas do menu, teclado em jogo e eventos de janela.

        Returns:
            True para continuar o loop, False para encerrar.
        """
        if self._duration > 0.0 and (time.perf_counter() - self._start_time) >= self._duration:
            return False
        for event in pygame.event.get():
            if not self._handle_event(event):
                return False
        return True

    def fixed_update(self, dt: float) -> None:
        """Atualiza temporizador de confirmacao 10 s, exploracao e HUD 4 Hz.

        Args:
            dt: Passo fixo em segundos.
        """
        self._menu.update(dt)
        if not self._menu.is_open:
            ix, iy = self._read_movement_axis()
            self._scene.update(ix, iy, dt)
        if self._profiler.enabled:
            self._hud.maybe_refresh(
                dt, self._loop.metrics, self._profiler, self._last_stats,
                self._display.settings, self._display.viewport, self._igpu_sim,
                vsync_active=self._display.vsync_active,
            )

    def render(self, alpha: float) -> None:
        """Renderiza cena iluminada, HUD de diagnostico e menu em camada propria.

        Args:
            alpha: Fracao de interpolacao recebida do loop fixo.
        """
        _ = alpha
        max_l = self._pipeline.profile.max_lights
        slots = self._culler.select_active(self._scene.active_world_lights(), self._camera, max_l, self._scene.occluder_version)
        self._last_stats = self._pipeline.render_test_scene(
            self._scene, slots, self._camera, self._display.viewport, self._backend.size, self._show_occluders
        )
        self._render_ui_layers()
        self._profiler.collect()
        self._backend.flip()

    def run(self) -> None:
        """Inicia o loop principal e imprime relatorio final ao encerrar."""
        print("Alderwick — Fase 1d iniciada. [ESC] abre menu/opcoes | [F3] HUD | [R] relatorio.")
        self._loop.run()
        self.print_report("RELATORIO FINAL FASE 1D")
        self.cleanup()

    def print_report(self, label: str) -> None:
        """Imprime relatorio de FPS e custo de GPU por estagio pronto para colar.

        Args:
            label: Titulo do bloco impresso no terminal.
        """
        avg_g = self._profiler.averages_ms()
        cfg = self._display.settings
        m = self._loop.metrics
        renderer = self._backend.context.info.get("GL_RENDERER", "?")
        print(f"\n{'=' * 72}\n{label}\n{'=' * 72}")
        print(f"Python {platform.python_version()} | pygame-ce {pygame.version.ver} | moderngl {moderngl.__version__}")
        print(f"GPU: {renderer} | Modo: {cfg.mode.value} {self._backend.size} | VSync: {self._display.vsync_active} (req={cfg.vsync}) | Cap: {cfg.fps_limit}")
        print(f"Qualidade: {cfg.quality.value} (igpu_sim={self._igpu_sim}) | Luzes: {self._last_stats.active_lights} @ {self._last_stats.light_tex_size} | PCF: {self._last_stats.soft_shadow_taps} taps")
        print(f"FPS medio: {m.fps():.1f} | Frame medio: {m.average_frame_ms():.2f} ms | p95: {m.p95_frame_ms():.2f} ms")
        print(f"GPU Total: {self._profiler.total_ms():.3f} ms | scene={avg_g['scene']:.3f} shadow_1d={avg_g['shadow_1d']:.3f} light={avg_g['light_accum']:.3f} comp={avg_g['composite']:.3f} present={avg_g['present']:.3f}\n{'=' * 72}\n")

    def cleanup(self) -> None:
        """Libera menu, HUD, pipeline OpenGL e janela pygame."""
        self._menu.release()
        self._hud.release()
        self._pipeline.release()
        self._backend.destroy()
        pygame.quit()

    def _render_ui_layers(self) -> None:
        """Desenha HUD de diagnostico e menu em resolucao nativa da janela."""
        if self._profiler.enabled and self._hud.texture is not None:
            self._pipeline.render_hud_overlay(self._hud.texture, self._hud.size, self._backend.size)
        menu_tex = self._menu.get_overlay_texture(self._backend.size)
        if menu_tex is not None:
            self._pipeline.render_fullscreen_overlay(menu_tex, self._backend.size)

    def _handle_event(self, event: pygame.event.Event) -> bool:
        """Roteia fechamento, redimensionamento, menu de opcoes e atalhos em jogo.

        Args:
            event: Evento retirado da fila do pygame.

        Returns:
            False quando o usuario solicita encerrar a aplicacao.
        """
        if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
            return False
        if event.type in (pygame.WINDOWRESIZED, pygame.WINDOWSIZECHANGED):
            self._display.resize(*self._backend.size)
            return True
        if self._menu.handle_event(event) is MenuAction.QUIT_GAME:
            return False
        if not self._menu.is_open and event.type == pygame.KEYDOWN:
            self._handle_gameplay_key(event.key)
        return True

    def _handle_gameplay_key(self, key: int) -> None:
        """Executa atalhos de diagnostico apenas quando o menu esta fechado.

        Args:
            key: Codigo da tecla pressionada.
        """
        if key == pygame.K_l:
            self._scene.toggle_stress_lights()
        elif key == pygame.K_o:
            self._show_occluders = not self._show_occluders
        elif key == pygame.K_F3:
            self._profiler.set_enabled(not self._profiler.enabled)
        elif key == pygame.K_r:
            self.print_report("SNAPSHOT MANUAL FASE 1D [R]")

    def _read_movement_axis(self) -> tuple[float, float]:
        """Le teclas WASD/Setas retornando vetor bruto (ix, iy) em [-1, 1].

        Returns:
            Par (input_x, input_y).
        """
        keys = pygame.key.get_pressed()
        ix = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT])
        iy = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP])
        return (ix, iy)


def parse_args() -> argparse.Namespace:
    """Interpreta flags de execucao (padrao: cidade GPU JFA-SDF; --lighting-sandbox: 1D).

    Returns:
        Namespace com argumentos validados.
    """
    parser = argparse.ArgumentParser(description="Alderwick — Cidade Deterministica e Motor 1D")
    parser.add_argument("--city-viewer", action="store_true", help="Alias explicito do explorador da cidade (padrao).")
    parser.add_argument("--village-test", action="store_true", help="Carrega a nova vila v3 na pasta assets/maps/village_test/.")
    parser.add_argument("--cpu-renderer", action="store_true", help="Usa fallback pygame 2D sem OpenGL no explorador.")
    parser.add_argument("--lighting-sandbox", action="store_true", help="Abre a cena de teste OpenGL 1D + menu da Fase 1d.")
    parser.add_argument("--demo-npcs", action="store_true", help="Carrega 5 NPCs sinteticos no explorador da cidade.")
    parser.add_argument("--igpu-sim", action="store_true", help="Ativa modo simulado iGPU no --lighting-sandbox.")
    parser.add_argument("--no-vsync", action="store_true", help="Inicia sem VSync no --lighting-sandbox.")
    parser.add_argument("--stress-lights", action="store_true", help="Inicia --lighting-sandbox com 8 luzes.")
    parser.add_argument("--duration", type=float, default=0.0, help="Encerra apos N segundos.")
    return parser.parse_args()


def main() -> None:
    """Ponto de entrada principal: abre a cidade deterministica com GPU JFA-SDF por padrao."""
    args = parse_args()
    if args.lighting_sandbox and not args.city_viewer:
        app = AlderwickApp(args.igpu_sim, args.no_vsync, args.stress_lights, args.duration)
        app.run()
        return
    from src.rendering.city.explorer_app import CityExplorerApp
    v_path = (ROOT_DIR / "assets" / "maps" / "village_test" / "village_v3.json") if args.village_test else None
    CityExplorerApp(demo_npcs=args.demo_npcs, duration=args.duration, use_cpu_renderer=args.cpu_renderer, city_path=v_path).run()


if __name__ == "__main__":
    main()
