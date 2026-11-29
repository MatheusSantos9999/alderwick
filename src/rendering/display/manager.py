"""Gerenciador isolado de exibicao, escala, confirmacao de 10 s e Plano B."""

from __future__ import annotations

from dataclasses import dataclass

from config.display import CONFIRM_TIMEOUT_SECONDS, DisplayMode, ScaleMode
from src.core.events import EventBus
from src.core.protocols import ResourceReloader, SwapControlProtocol, WindowBackend
from src.core.settings import DisplaySettings, SettingsStore
from src.rendering.display.viewport import ViewportCalculator, ViewportRect


@dataclass(frozen=True)
class DisplayChangedEvent:
    """Evento publicado sempre que modo, resolucao ou viewport mudam."""

    settings: DisplaySettings
    viewport: ViewportRect
    pending_confirmation: bool
    vsync_active: bool = False


@dataclass
class PendingConfirmation:
    """Controla a contagem regressiva de 10 s para confirmar mudanca de video."""

    previous: DisplaySettings | None = None
    remaining_seconds: float = 0.0
    active: bool = False

    def start(self, previous: DisplaySettings, timeout_s: float) -> None:
        """Inicia contagem regressiva guardando a configuracao anterior segura.

        Args:
            previous: Configuracao ativa antes da alteracao.
            timeout_s: Tempo limite em segundos antes da reversao automatica.
        """
        self.previous = previous
        self.remaining_seconds = timeout_s
        self.active = True

    def clear(self) -> None:
        """Encerra confirmacao pendente limpando o estado anterior."""
        self.previous = None
        self.remaining_seconds = 0.0
        self.active = False

    def tick(self, dt: float) -> bool:
        """Avanca o temporizador e informa se o prazo expirou.

        Args:
            dt: Tempo decorrido em segundos.

        Returns:
            True quando a contagem ativa chegar a zero.
        """
        if not self.active or dt <= 0.0:
            return False
        self.remaining_seconds = max(0.0, self.remaining_seconds - dt)
        if self.remaining_seconds <= 1e-9:
            self.remaining_seconds = 0.0
            return True
        return False


class DisplayManager:
    """Coordena janela OpenGL, escala pixel-perfect, settings e confirmacao 10 s."""

    def __init__(
        self,
        backend: WindowBackend,
        swap_control: SwapControlProtocol,
        settings_store: SettingsStore,
        event_bus: EventBus | None = None,
        reloader: ResourceReloader | None = None,
        calculator: ViewportCalculator | None = None,
    ) -> None:
        """Inicializa o gerenciador desacoplado do dominio.

        Args:
            backend: Implementacao da janela OpenGL unica.
            swap_control: Controlador de VSync.
            settings_store: Repositorio validado de settings.json.
            event_bus: Barramento opcional para notificar mudancas de exibicao.
            reloader: Callback de Plano B para recarregar VRAM se contexto cair.
            calculator: Calculador de viewport e conversao de mouse.
        """
        self._backend = backend
        self._swap = swap_control
        self._store = settings_store
        self._bus = event_bus
        self._reloader = reloader
        self._calc = calculator or ViewportCalculator()
        self._confirmation = PendingConfirmation()
        self._vsync_active: bool = False
        self._settings = self._store.load()
        self._viewport = self._apply_now(self._settings)

    @property
    def vsync_active(self) -> bool:
        """Informa se o VSync foi efetivamente aplicado pelo driver/SDL2."""
        return self._vsync_active

    @property
    def settings(self) -> DisplaySettings:
        """Retorna configuracao de video atualmente ativa.

        Returns:
            Instancia imutavel DisplaySettings.
        """
        return self._settings

    @property
    def viewport(self) -> ViewportRect:
        """Retorna o viewport pixel-perfect atualmente calculado.

        Returns:
            Instancia imutavel ViewportRect.
        """
        return self._viewport

    @property
    def confirmation(self) -> PendingConfirmation:
        """Retorna estado atual da confirmacao de 10 segundos.

        Returns:
            Instancia PendingConfirmation para exibicao na UI.
        """
        return self._confirmation

    def apply_mode(
        self,
        new_settings: DisplaySettings,
        require_confirmation: bool = False,
        persist: bool = True,
    ) -> ViewportRect:
        """Aplica novas configuracoes de video com confirmacao e persistencia opcionais."""
        previous, self._settings = self._settings, new_settings
        self._viewport = self._apply_now(new_settings)
        if require_confirmation:
            self._confirmation.start(previous, CONFIRM_TIMEOUT_SECONDS)
        else:
            self._confirmation.clear()
            if persist:
                self._store.save(new_settings)
        self._publish_change()
        return self._viewport

    def confirm_pending(self) -> None:
        """Confirma definitivamente a alteracao pendente e salva settings.json."""
        if not self._confirmation.active:
            return
        self._confirmation.clear()
        self._store.save(self._settings)
        self._publish_change()

    def revert_pending(self) -> ViewportRect:
        """Reverte imediatamente para a configuracao anterior salva antes do teste.

        Returns:
            ViewportRect restaurado.
        """
        previous = self._confirmation.previous
        self._confirmation.clear()
        if previous is None:
            return self._viewport
        self._settings = previous
        self._viewport = self._apply_now(previous)
        self._publish_change()
        return self._viewport

    def update_confirmation(self, dt: float) -> bool:
        """Atualiza contagem de 10 s e reverte sozinho ao expirar.

        Args:
            dt: Tempo decorrido em segundos.

        Returns:
            True se a configuracao foi revertida automaticamente neste passo.
        """
        if not self._confirmation.tick(dt):
            return False
        self.revert_pending()
        return True

    def restore_defaults(self) -> ViewportRect:
        """Restaura configuracoes padrao seguras, persiste e aplica imediatamente.

        Returns:
            ViewportRect apos restaurar padroes.
        """
        default_cfg = self._store.reset_defaults()
        return self.apply_mode(default_cfg, require_confirmation=False)

    def resize(self, width: int, height: int) -> ViewportRect:
        """Recalcula viewport apos redimensionamento livre sem recriar contexto.

        Args:
            width: Nova largura da janela em pixels.
            height: Nova altura da janela em pixels.

        Returns:
            Novo ViewportRect ajustado ao tamanho da janela.
        """
        self._viewport = self._calc.compute(width, height, self._settings.scale_mode)
        self._verify_or_reload()
        self._publish_change()
        return self._viewport

    def to_logical_coords(
        self,
        mouse_x: float,
        mouse_y: float,
    ) -> tuple[float, float] | None:
        """Converte posicao do mouse na janela para coordenadas logicas do jogo.

        Args:
            mouse_x: Coordenada X do cursor na janela.
            mouse_y: Coordenada Y do cursor na janela.

        Returns:
            Tupla (x_logico, y_logico) ou None quando o cursor esta nas barras.
        """
        return self._calc.to_logical_coords(mouse_x, mouse_y, self._viewport)

    def _apply_now(self, cfg: DisplaySettings) -> ViewportRect:
        """Aplica modo na janela, VSync, verifica contexto e retorna viewport.

        Args:
            cfg: Configuracao de exibicao a efetivar no backend.

        Returns:
            ViewportRect correspondente ao tamanho efetivo da janela.
        """
        if cfg.mode is DisplayMode.WINDOWED:
            self._backend.set_windowed(cfg.width, cfg.height)
        elif cfg.mode is DisplayMode.FULLSCREEN:
            self._backend.set_fullscreen(cfg.width, cfg.height)
        else:
            self._backend.set_borderless()
        self._apply_vsync(cfg.vsync)
        self._verify_or_reload()
        win_w, win_h = self._backend.size
        return self._calc.compute(win_w, win_h, cfg.scale_mode)

    def _apply_vsync(self, requested: bool) -> None:
        """Aplica VSync via SDL2 diferenciando valor solicitado do efetivamente ativo."""
        applied = self._swap.set_vsync(requested)
        actual = self._swap.get_vsync()
        if actual is not None:
            self._vsync_active = actual != 0
        else:
            self._vsync_active = bool(applied and requested)

    def _verify_or_reload(self) -> None:
        """Executa Plano B de recarga de VRAM caso o contexto OpenGL falhe."""
        if self._backend.is_context_intact():
            return
        if self._reloader is not None:
            self._reloader.reload_gpu_resources()

    def _publish_change(self) -> None:
        """Notifica o barramento de eventos sobre alteracoes de exibicao."""
        if self._bus is None:
            return
        event = DisplayChangedEvent(
            settings=self._settings,
            viewport=self._viewport,
            pending_confirmation=self._confirmation.active,
            vsync_active=self._vsync_active,
        )
        self._bus.publish(event)
