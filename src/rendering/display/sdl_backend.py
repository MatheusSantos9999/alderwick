"""Backend real de janela OpenGL 3.30 Core via pygame.Window(opengl=True)."""

from __future__ import annotations

import ctypes
import ctypes.util
import pathlib

import moderngl
import pygame

from config.display import (
    DEFAULT_WINDOW_SIZE,
    DEFAULT_WINDOW_TITLE,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    RESOLUTION_PRESETS,
)
from config.performance import TARGET_FPS

GL_MAJOR_VERSION: int = 3
GL_MINOR_VERSION: int = 3
SENTINEL_BYTES: bytes = bytes([42, 137, 211, 255] * 4)
SENTINEL_SIZE: tuple[int, int] = (2, 2)
SDL_LIB_PATTERNS: tuple[str, ...] = ("*SDL2*.dll", "*SDL2*.so*", "*SDL2*.dylib")
SDL_SIBLING_DIRS: tuple[str, ...] = ("pygame_ce.libs", "pygame.libs")
EXCLUDED_SDL_SUBSTRINGS: tuple[str, ...] = ("image", "mixer", "ttf")


def find_sdl_library_candidates(pkg_dir: pathlib.Path) -> list[pathlib.Path]:
    """Lista bibliotecas SDL2 em pygame/, pygame_ce.libs/ e pygame.libs/ (Linux/Win/macOS).

    Args:
        pkg_dir: Diretorio do pacote pygame importado.

    Returns:
        Lista ordenada de caminhos candidatos existentes.
    """
    dirs = [pkg_dir, *(pkg_dir.parent / name for name in SDL_SIBLING_DIRS)]
    found: list[pathlib.Path] = []
    for base in dirs:
        if base.is_dir():
            for pat in SDL_LIB_PATTERNS:
                found.extend(sorted(base.glob(pat)))
    return found


class SdlSwapControl:
    """Controla VSync ao vivo usando SDL_GL_SetSwapInterval da SDL2 do pygame-ce."""

    def __init__(self) -> None:
        """Carrega dinamicamente a biblioteca SDL2 empacotada junto ao pygame-ce."""
        self._lib: ctypes.CDLL | None = self._load_sdl_library()

    def set_vsync(self, enabled: bool) -> bool:
        """Ativa ou desativa VSync sem recriar o contexto OpenGL.

        Args:
            enabled: True para intervalo 1, False para intervalo 0.

        Returns:
            True se o driver aplicou o intervalo com sucesso.
        """
        if self._lib is None:
            return False
        return bool(self._lib.SDL_GL_SetSwapInterval(1 if enabled else 0) == 0)

    def get_vsync(self) -> int | None:
        """Consulta o intervalo de swap configurado no contexto OpenGL ativo.

        Returns:
            Inteiro retornado pelo SDL2 ou None se a biblioteca nao carregou.
        """
        if self._lib is None:
            return None
        return int(self._lib.SDL_GL_GetSwapInterval())

    def _load_sdl_library(self) -> ctypes.CDLL | None:
        """Localiza SDL2 em pygame/, pygame_ce.libs/ ou biblioteca de sistema."""
        pkg_dir = pathlib.Path(pygame.__file__).resolve().parent
        for candidate in find_sdl_library_candidates(pkg_dir):
            lib = self._try_bind_candidate(candidate)
            if lib is not None:
                return lib
        sys_sdl = ctypes.util.find_library("SDL2")
        return self._try_bind_name(sys_sdl) if sys_sdl else None

    def _try_bind_name(self, lib_name: str) -> ctypes.CDLL | None:
        """Tenta vincular SDL2 resolvida por ctypes.util.find_library."""
        try:
            return self._configure_swap_signatures(ctypes.CDLL(lib_name))
        except (OSError, AttributeError):
            return None

    def _try_bind_candidate(self, path: pathlib.Path) -> ctypes.CDLL | None:
        """Tenta vincular as funcoes de swap em uma candidata de biblioteca SDL2.

        Args:
            path: Caminho para o arquivo dinamico candidato.

        Returns:
            Biblioteca vinculada ou None se nao for o core SDL2.
        """
        if any(token in path.name.lower() for token in EXCLUDED_SDL_SUBSTRINGS):
            return None
        try:
            lib = ctypes.CDLL(str(path))
            return self._configure_swap_signatures(lib)
        except (OSError, AttributeError):
            return None

    def _configure_swap_signatures(self, lib: ctypes.CDLL) -> ctypes.CDLL:
        """Configura tipos ctypes de SDL_GL_SetSwapInterval e GetSwapInterval.

        Args:
            lib: Handle da biblioteca SDL2 carregada.

        Returns:
            A mesma biblioteca pronta para chamadas tipadas.
        """
        lib.SDL_GL_SetSwapInterval.argtypes = [ctypes.c_int]
        lib.SDL_GL_SetSwapInterval.restype = ctypes.c_int
        lib.SDL_GL_GetSwapInterval.argtypes = []
        lib.SDL_GL_GetSwapInterval.restype = ctypes.c_int
        return lib


class PygameWindowBackend:
    """Encapsula uma unica pygame.Window OpenGL 3.30 Core e o contexto moderngl."""

    def __init__(
        self,
        title: str = DEFAULT_WINDOW_TITLE,
        initial_size: tuple[int, int] = DEFAULT_WINDOW_SIZE,
        hidden: bool = False,
    ) -> None:
        """Cria a janela OpenGL unica e inicializa o contexto moderngl 3.30 Core.

        Args:
            title: Titulo inicial da janela.
            initial_size: Tamanho inicial (largura, altura).
            hidden: Se True, cria janela oculta (util em testes headless).
        """
        self._configure_gl_attributes()
        self._window = pygame.Window(
            title=title, size=initial_size, position=pygame.WINDOWPOS_CENTERED,
            opengl=True, resizable=True, hidden=hidden,
        )
        self._window.minimum_size = (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self._ctx = moderngl.create_context(require=330)
        self._sentinel = self._create_sentinel()

    @property
    def context(self) -> moderngl.Context:
        """Retorna o contexto ModernGL ativo associado a janela.

        Returns:
            Instancia moderngl.Context.
        """
        return self._ctx

    @property
    def size(self) -> tuple[int, int]:
        """Retorna dimensoes atuais (largura, altura) da janela.

        Returns:
            Tupla de inteiros (largura, altura).
        """
        width, height = self._window.size
        return (int(width), int(height))

    def refresh_rate(self) -> int:
        """Retorna taxa de atualizacao do monitor em Hz (ou TARGET_FPS se indisponivel)."""
        try:
            hz = int(pygame.display.get_current_refresh_rate())
            return hz if hz > 0 else TARGET_FPS
        except (AttributeError, pygame.error):
            return TARGET_FPS

    def set_windowed(self, width: int, height: int) -> None:
        """Volta ao modo janela chamando restore() antes de redimensionar (Spike 1a).

        Args:
            width: Largura desejada em pixels.
            height: Altura desejada em pixels.
        """
        self._window.set_windowed()
        self._window.restore()
        self._window.borderless = False
        self._window.resizable = True
        self._window.size = (width, height)

    def set_fullscreen(self, width: int, height: int) -> None:
        """Define o tamanho alvo ANTES da tela cheia exclusiva, com fallback borderless.

        Args:
            width: Largura desejada para o modo exclusivo.
            height: Altura desejada para o modo exclusivo.
        """
        self._window.set_windowed()
        self._window.size = (width, height)
        try:
            self._window.set_fullscreen(desktop=False)
        except pygame.error:
            self._window.set_fullscreen(desktop=True)

    def set_borderless(self) -> None:
        """Ativa janela sem borda ocupando a resolucao nativa do desktop."""
        self._window.set_fullscreen(desktop=True)

    def flip(self) -> None:
        """Troca os buffers OpenGL da janela ativa."""
        self._window.flip()

    def list_supported_resolutions(self) -> tuple[tuple[int, int], ...]:
        """Combina modos do monitor com presets seguros limitados a tela atual.

        Returns:
            Tupla ordenada sem duplicatas de (largura, altura).
        """
        max_w, max_h = self._desktop_bounds()
        modes = set(self._query_display_modes())
        modes.update(RESOLUTION_PRESETS)
        modes.add(DEFAULT_WINDOW_SIZE)
        valid = [m for m in modes if MIN_WINDOW_WIDTH <= m[0] <= max_w and MIN_WINDOW_HEIGHT <= m[1] <= max_h]
        return tuple(sorted(valid)) if valid else (DEFAULT_WINDOW_SIZE,)

    def is_context_intact(self) -> bool:
        """Checa erro OpenGL e textura sentinela para detectar perda de contexto.

        Returns:
            True se o contexto e os recursos em VRAM seguem intactos.
        """
        try:
            no_err = self._ctx.error == "GL_NO_ERROR"
            return no_err and self._sentinel.read() == SENTINEL_BYTES
        except moderngl.Error:
            return False

    def destroy(self) -> None:
        """Libera textura sentinela, contexto OpenGL e janela pygame."""
        self._sentinel.release()
        self._ctx.release()
        self._window.destroy()

    def _configure_gl_attributes(self) -> None:
        """Configura atributos OpenGL 3.30 Core antes de criar pygame.Window."""
        if not pygame.get_init():
            pygame.init()
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, GL_MAJOR_VERSION)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, GL_MINOR_VERSION)
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE
        )
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)

    def _create_sentinel(self) -> moderngl.Texture:
        """Cria textura 2x2 de integridade para validar sobrevivencia do contexto.

        Returns:
            Textura RGBA8 carregada com SENTINEL_BYTES.
        """
        tex = self._ctx.texture(SENTINEL_SIZE, 4, data=SENTINEL_BYTES)
        tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        return tex

    def _desktop_bounds(self) -> tuple[int, int]:
        """Obtem resolucao maxima do monitor principal com fallback seguro.

        Returns:
            Tupla (largura_maxima, altura_maxima).
        """
        sizes = pygame.display.get_desktop_sizes()
        if not sizes:
            return RESOLUTION_PRESETS[-1]
        return (int(sizes[0][0]), int(sizes[0][1]))

    def _query_display_modes(self) -> list[tuple[int, int]]:
        """Consulta lista de modos suportados pelo monitor via SDL2.

        Returns:
            Lista de pares (largura, altura).
        """
        modes = pygame.display.list_modes()
        if not isinstance(modes, list):
            return []
        return [(int(w), int(h)) for w, h in modes]
