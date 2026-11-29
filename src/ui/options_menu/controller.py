"""Controlador integrando menu de opcoes, DisplayManager e eventos pygame."""

from __future__ import annotations

from typing import Callable

import moderngl
import pygame

from src.core.settings import DisplaySettings
from src.rendering.display.manager import DisplayManager
from src.ui.options_menu.model import MenuAction, MenuScreen, OptionsMenuState
from src.ui.options_menu.renderer import OptionsMenuRenderer

MOUSE_LEFT_BUTTON: int = 1
MOUSE_RIGHT_BUTTON: int = 3


class OptionsMenuController:
    """Orquestra entrada teclado/mouse, aplicacao de video e confirmacao de 10 s."""

    def __init__(
        self,
        ctx: moderngl.Context,
        display_manager: DisplayManager,
        resolutions: tuple[tuple[int, int], ...],
        on_settings_applied: Callable[[DisplaySettings], None],
        start_open: bool = True,
    ) -> None:
        """Cria estado e renderizador do menu conectados ao DisplayManager.

        Args:
            ctx: Contexto ModernGL ativo.
            display_manager: Gerenciador de exibicao e confirmacao 10 s.
            resolutions: Resolucoes suportadas detectadas do monitor + presets.
            on_settings_applied: Callback chamado ao efetivar/reverter configuracoes.
            start_open: Se True, inicia no menu inicial; False entra direto no jogo.
        """
        self._display = display_manager
        self._on_applied = on_settings_applied
        initial_screen = MenuScreen.TITLE if start_open else MenuScreen.HIDDEN
        self._state = OptionsMenuState(display_manager.settings, resolutions, initial_screen)
        self._renderer = OptionsMenuRenderer(ctx)

    @property
    def is_open(self) -> bool:
        """Indica se o menu esta aberto bloqueando movimentacao do jogo.

        Returns:
            True quando alguma tela do menu esta visivel.
        """
        return self._state.is_open

    @property
    def screen(self) -> MenuScreen:
        """Retorna a tela de menu atualmente ativa.

        Returns:
            Membro de MenuScreen.
        """
        return self._state.screen

    def handle_event(self, event: pygame.event.Event) -> MenuAction:
        """Processa teclado e mouse do menu retornando acao de alto nivel.

        Args:
            event: Evento retirado do pygame.event.get().

        Returns:
            MenuAction (ex.: QUIT_GAME, START_GAME, NONE).
        """
        if not self._state.is_open:
            return self._handle_closed_event(event)
        if event.type == pygame.KEYDOWN:
            return self._handle_open_key(event.key)
        if event.type == pygame.MOUSEMOTION:
            self._handle_mouse_hover(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            return self._handle_mouse_click(event.pos, event.button)
        return MenuAction.NONE

    def update(self, dt: float) -> None:
        """Avanca o temporizador de 10 s e sincroniza menu se houver auto-reversao.

        Args:
            dt: Passo de tempo em segundos.
        """
        if self._display.update_confirmation(dt):
            self._state.sync_draft(self._display.settings, self._display.vsync_active)
            self._on_applied(self._display.settings)

    def get_overlay_texture(self, win_size: tuple[int, int]) -> moderngl.Texture | None:
        """Retorna textura RGBA pronta para renderizacao na resolucao da janela.

        Args:
            win_size: Tamanho atual (largura, altura) da janela.

        Returns:
            Textura ModernGL ou None se o menu estiver fechado.
        """
        remaining = self._display.confirmation.remaining_seconds
        return self._renderer.ensure_texture(self._state, win_size, remaining)

    def reload(self, ctx: moderngl.Context) -> None:
        """Invalida textura de menu para recarga apos Plano B.

        Args:
            ctx: Contexto ModernGL ativo.
        """
        self._renderer.reload(ctx)

    def release(self) -> None:
        """Libera recursos OpenGL do renderizador do menu."""
        self._renderer.release()

    def _handle_closed_event(self, event: pygame.event.Event) -> MenuAction:
        """Abre menu de pausa ao pressionar ESC durante a exploracao.

        Args:
            event: Evento recebido enquanto o jogo roda.

        Returns:
            MenuAction.NONE.
        """
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._state.open_pause()
        return MenuAction.NONE

    def _handle_open_key(self, key: int) -> MenuAction:
        """Traduz teclas de navegacao, ajuste e confirmacao dentro do menu.

        Args:
            key: Codigo pygame da tecla pressionada.

        Returns:
            MenuAction resultante da tecla.
        """
        rem = self._display.confirmation.remaining_seconds
        if key in (pygame.K_RETURN, pygame.K_SPACE):
            return self._execute_action(self._state.activate(rem))
        if key == pygame.K_ESCAPE:
            return self._execute_action(self._state.cancel())
        self._handle_directional_key(key, rem)
        return MenuAction.NONE

    def _handle_directional_key(self, key: int, rem: float) -> None:
        """Trata setas e WASD para navegar linhas ou ajustar valores.

        Args:
            key: Codigo da tecla direcional.
            rem: Segundos restantes da confirmacao.
        """
        if key in (pygame.K_UP, pygame.K_w):
            self._state.move(-1, rem)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self._state.move(1, rem)
        elif key in (pygame.K_LEFT, pygame.K_a):
            self._state.adjust(-1)
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self._state.adjust(1)

    def _handle_mouse_hover(self, pos: tuple[int, int]) -> None:
        """Atualiza selecao visual ao passar o mouse sobre uma linha do menu.

        Args:
            pos: Posicao (x, y) do mouse em pixels da janela.
        """
        hit = self._renderer.hit_test(float(pos[0]), float(pos[1]))
        if hit is not None:
            self._state.set_selected(hit, self._display.confirmation.remaining_seconds)

    def _handle_mouse_click(self, pos: tuple[int, int], button: int) -> MenuAction:
        """Executa ativacao (clique esquerdo) ou decremento (direito) na linha clicada.

        Args:
            pos: Coordenada (x, y) do clique na janela.
            button: Codigo do botao do mouse.

        Returns:
            MenuAction resultante.
        """
        hit = self._renderer.hit_test(float(pos[0]), float(pos[1]))
        if hit is None:
            return MenuAction.NONE
        rem = self._display.confirmation.remaining_seconds
        self._state.set_selected(hit, rem)
        if button == MOUSE_RIGHT_BUTTON:
            self._state.adjust(-1)
        elif button == MOUSE_LEFT_BUTTON:
            return self._execute_action(self._state.activate(rem))
        return MenuAction.NONE

    def _execute_action(self, action: MenuAction) -> MenuAction:
        """Aplica transicoes de tela e chamadas ao DisplayManager para cada acao.

        Args:
            action: Acao disparada pelo usuario.

        Returns:
            Acao final propagada para main.py (ex.: QUIT_GAME).
        """
        if self._try_navigation(action):
            return action
        if action is MenuAction.NONE and self._is_back_row_selected():
            self._state.cancel()
            return action
        self._execute_display_action(action)
        return action

    def _try_navigation(self, action: MenuAction) -> bool:
        """Executa transicoes puras de tela (Jogar, Continuar, Voltar ao Titulo, Opcoes).

        Args:
            action: Acao disparada.

        Returns:
            True se a acao foi tratada como navegacao.
        """
        if action in (MenuAction.START_GAME, MenuAction.RESUME_GAME):
            self._state.close()
        elif action is MenuAction.RETURN_TITLE:
            self._state.open_title()
        elif action is MenuAction.OPEN_OPTIONS:
            self._state.open_options(self._display.settings, self._state.screen, self._display.vsync_active)
        else:
            return False
        return True

    def _execute_display_action(self, action: MenuAction) -> None:
        """Executa aplicacao, confirmacao, reversao ou restauracao no DisplayManager.

        Args:
            action: Uma das acoes de alteracao de video.
        """
        handlers = {
            MenuAction.APPLY_DRAFT: self._apply_draft_settings,
            MenuAction.RESTORE_DEFAULTS: self._restore_default_settings,
            MenuAction.CONFIRM_DISPLAY: self._confirm_pending_settings,
            MenuAction.REVERT_DISPLAY: self._revert_pending_settings,
        }
        handler = handlers.get(action)
        if handler is not None:
            handler()
            self._on_applied(self._display.settings)

    def _restore_default_settings(self) -> None:
        """Restaura configuracoes padrao no DisplayManager e sincroniza rascunho."""
        self._display.restore_defaults()
        self._state.sync_draft(self._display.settings, self._display.vsync_active)

    def _confirm_pending_settings(self) -> None:
        """Confirma alteracao pendente gravando settings.json."""
        self._display.confirm_pending()
        self._state.sync_draft(self._display.settings, self._display.vsync_active)

    def _revert_pending_settings(self) -> None:
        """Reverte imediatamente para a configuracao anterior antes do teste."""
        self._display.revert_pending()
        self._state.sync_draft(self._display.settings, self._display.vsync_active)

    def _apply_draft_settings(self) -> None:
        """Aplica rascunho atual iniciando contagem de 10 s quando modo/resolucao mudam."""
        needs_confirm = self._state.needs_confirmation(self._display.settings)
        self._display.apply_mode(self._state.draft, require_confirmation=needs_confirm)
        if needs_confirm:
            self._state.open_confirmation()
        else:
            self._state.sync_draft(self._display.settings, self._display.vsync_active)

    def _is_back_row_selected(self) -> bool:
        """Verifica se a linha 'Voltar' da tela OPTIONS foi acionada.

        Returns:
            True se estamos em OPTIONS com a ultima linha ('Voltar') selecionada.
        """
        rows = self._state.items()
        if self._state.screen is not MenuScreen.OPTIONS or not rows:
            return False
        return rows[self._state.selected_index].label == "Voltar"
