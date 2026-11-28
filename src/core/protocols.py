"""Interfaces (Protocol) para comunicacao desacoplada entre camadas."""

from __future__ import annotations

from typing import Callable, Protocol, TypeVar

EventT = TypeVar("EventT")
EventHandler = Callable[[EventT], None]


class SwapControlProtocol(Protocol):
    """Contrato para ativar e consultar VSync no contexto OpenGL ativo."""

    def set_vsync(self, enabled: bool) -> bool:
        """Define o intervalo de swap OpenGL.

        Args:
            enabled: True para VSync ligado, False para desligado.

        Returns:
            True se o driver aceitou a mudanca.
        """
        ...

    def get_vsync(self) -> int | None:
        """Retorna o intervalo de swap atual ou None se indisponivel.

        Returns:
            Inteiro retornado pelo driver ou None.
        """
        ...


class WindowBackend(Protocol):
    """Contrato de janela OpenGL unica isolando o pygame-ce do restante do jogo."""

    @property
    def size(self) -> tuple[int, int]:
        """Retorna largura e altura atuais da janela em pixels.

        Returns:
            Tupla (largura, altura).
        """
        ...

    def set_windowed(self, width: int, height: int) -> None:
        """Restaura janela com borda e redimensionavel no tamanho informado.

        Args:
            width: Largura desejada em pixels.
            height: Altura desejada em pixels.
        """
        ...

    def set_fullscreen(self, width: int, height: int) -> None:
        """Aplica tamanho alvo e ativa tela cheia exclusiva.

        Args:
            width: Largura do modo exclusivo.
            height: Altura do modo exclusivo.
        """
        ...

    def set_borderless(self) -> None:
        """Ativa modo janela sem borda ocupando o desktop inteiro."""
        ...

    def flip(self) -> None:
        """Apresenta o backbuffer OpenGL na janela."""
        ...

    def list_supported_resolutions(self) -> tuple[tuple[int, int], ...]:
        """Lista resolucoes suportadas pelo monitor combinadas com presets seguros.

        Returns:
            Tupla ordenada de pares (largura, altura).
        """
        ...

    def is_context_intact(self) -> bool:
        """Verifica se o contexto OpenGL continua valido apos mudanca de janela.

        Returns:
            True se o contexto permanece integro.
        """
        ...

    def destroy(self) -> None:
        """Libera a janela e o backend grafico."""
        ...


class ResourceReloader(Protocol):
    """Contrato de Plano B para recarregar assets da RAM se o contexto OpenGL cair."""

    def reload_gpu_resources(self) -> None:
        """Reconstroi shaders, FBOs e texturas a partir das copias em RAM."""
        ...


class SettingsRepository(Protocol):
    """Contrato de persistencia e validacao das configuracoes de video."""

    def load(self) -> object:
        """Carrega e valida configuracoes persistidas.

        Returns:
            Objeto de configuracao validado.
        """
        ...

    def save(self, settings: object) -> None:
        """Persiste as configuracoes informadas em disco.

        Args:
            settings: Configuracao a gravar.
        """
        ...


class DisplayController(Protocol):
    """Contrato publico de controle de exibicao exposto para UI e core."""

    def resize(self, width: int, height: int) -> None:
        """Atualiza viewport apos redimensionamento livre da janela.

        Args:
            width: Nova largura da janela.
            height: Nova altura da janela.
        """
        ...

    def to_logical_coords(
        self,
        mouse_x: float,
        mouse_y: float,
    ) -> tuple[float, float] | None:
        """Converte posicao do mouse na janela para coordenadas logicas 384x216.

        Args:
            mouse_x: Coordenada X na janela.
            mouse_y: Coordenada Y na janela.

        Returns:
            Tupla (x_logico, y_logico) ou None se o cursor estiver nas barras.
        """
        ...


class FrameCallbacks(Protocol):
    """Contrato de callbacks invocados pelo game loop a cada quadro."""

    def poll_events(self) -> bool:
        """Processa entradas e retorna False para encerrar o loop.

        Returns:
            True para continuar executando, False para sair.
        """
        ...

    def fixed_update(self, dt: float) -> None:
        """Atualiza simulacao em passo de tempo fixo.

        Args:
            dt: Passo fixo em segundos.
        """
        ...

    def render(self, alpha: float) -> None:
        """Renderiza o quadro atual com fator de interpolacao.

        Args:
            alpha: Fracao [0, 1) restante no acumulador.
        """
        ...
