"""Estado puro e navegacao do menu inicial, pausa e opcoes (sem pygame/moderngl)."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Sequence

from config.display import (
    FPS_LIMIT_OPTIONS,
    LIGHT_SCALE_OPTIONS,
    DisplayMode,
    QualityPreset,
    ScaleMode,
)
from config.performance import QUALITY_PROFILES
from src.core.settings import DisplaySettings

MODE_ORDER: tuple[DisplayMode, ...] = (
    DisplayMode.WINDOWED,
    DisplayMode.FULLSCREEN,
    DisplayMode.BORDERLESS,
)
SCALE_ORDER: tuple[ScaleMode, ...] = (
    ScaleMode.INTEGER,
    ScaleMode.FIT,
    ScaleMode.STRETCH,
)
QUALITY_ORDER: tuple[QualityPreset, ...] = (
    QualityPreset.LOW,
    QualityPreset.MEDIUM,
    QualityPreset.HIGH,
)
MODE_LABELS: dict[DisplayMode, str] = {
    DisplayMode.WINDOWED: "Janela",
    DisplayMode.FULLSCREEN: "Tela cheia",
    DisplayMode.BORDERLESS: "Janela sem borda",
}
SCALE_LABELS: dict[ScaleMode, str] = {
    ScaleMode.INTEGER: "Inteira (barras pretas)",
    ScaleMode.FIT: "Ajustar (NEAREST)",
    ScaleMode.STRETCH: "Esticar (não recomendado)",
}
QUALITY_LABELS: dict[QualityPreset, str] = {
    QualityPreset.LOW: "Baixo (50% / 4 luzes)",
    QualityPreset.MEDIUM: "Médio (75% / 6 luzes)",
    QualityPreset.HIGH: "Alto (100% / 8 luzes)",
    QualityPreset.IGPU_SIM: "Simulação iGPU (50% / 4)",
}


class MenuScreen(StrEnum):
    """Telas gerenciadas pelo fluxo de menu inicial, pausa e opcoes."""

    HIDDEN = "hidden"
    TITLE = "title"
    PAUSE = "pause"
    OPTIONS = "options"
    CONFIRM_DISPLAY = "confirm_display"


class MenuAction(StrEnum):
    """Acoes de alto nivel emitidas pela interacao do usuario com o menu."""

    NONE = "none"
    START_GAME = "start_game"
    RESUME_GAME = "resume_game"
    OPEN_OPTIONS = "open_options"
    RETURN_TITLE = "return_title"
    QUIT_GAME = "quit_game"
    APPLY_DRAFT = "apply_draft"
    RESTORE_DEFAULTS = "restore_defaults"
    CONFIRM_DISPLAY = "confirm_display"
    REVERT_DISPLAY = "revert_display"


@dataclass(frozen=True)
class MenuItem:
    """Linha renderizavel de uma tela de menu com valor e acao associada."""

    label: str
    value: str
    adjustable: bool
    action: MenuAction


class OptionsMenuState:
    """Gerencia telas, selecao atual e rascunho editavel de DisplaySettings."""

    def __init__(
        self,
        initial_settings: DisplaySettings,
        resolutions: Sequence[tuple[int, int]],
        start_screen: MenuScreen = MenuScreen.TITLE,
    ) -> None:
        """Inicializa o estado do menu com as resolucoes disponiveis do monitor.

        Args:
            initial_settings: Configuracoes ativas ao iniciar.
            resolutions: Lista de resolucoes selecionaveis pelo jogador.
            start_screen: Tela inicial (TITLE ou HIDDEN em benchmarks).
        """
        self._resolutions = self._normalize_resolutions(resolutions, initial_settings)
        self._screen = start_screen
        self._return_screen = MenuScreen.TITLE
        self._selected = 0
        self._draft = initial_settings
        self._vsync_active: bool | None = None

    @property
    def screen(self) -> MenuScreen:
        """Retorna a tela atualmente aberta no menu.

        Returns:
            Membro de MenuScreen.
        """
        return self._screen

    @property
    def is_open(self) -> bool:
        """Indica se alguma tela de menu esta interceptando o jogo.

        Returns:
            True quando screen != MenuScreen.HIDDEN.
        """
        return self._screen is not MenuScreen.HIDDEN

    @property
    def selected_index(self) -> int:
        """Retorna o indice da linha atualmente selecionada.

        Returns:
            Inteiro >= 0.
        """
        return self._selected

    @property
    def draft(self) -> DisplaySettings:
        """Retorna o rascunho atual de configuracoes em edicao nas opcoes.

        Returns:
            Instancia imutavel DisplaySettings.
        """
        return self._draft

    def set_selected(self, index: int, remaining_s: float = 0.0) -> None:
        """Seleciona linha especifica (ex.: via hover de mouse) dentro dos limites.

        Args:
            index: Indice desejado.
            remaining_s: Segundos restantes se na tela de confirmacao.
        """
        total = len(self.items(remaining_s))
        if total > 0:
            self._selected = max(0, min(total - 1, index))

    def move(self, delta: int, remaining_s: float = 0.0) -> None:
        """Move selecao para cima ou para baixo com wrap circular.

        Args:
            delta: Deslocamento (-1 acima, +1 abaixo).
            remaining_s: Segundos restantes se na tela de confirmacao.
        """
        total = len(self.items(remaining_s))
        if total > 0:
            self._selected = (self._selected + delta) % total

    def open_title(self) -> None:
        """Abre o menu inicial na primeira opcao."""
        self._screen = MenuScreen.TITLE
        self._selected = 0

    def open_pause(self) -> None:
        """Abre o menu de pausa em jogo (ESC)."""
        self._screen = MenuScreen.PAUSE
        self._selected = 0

    def close(self) -> None:
        """Fecha o menu retomando o controle livre da exploracao."""
        self._screen = MenuScreen.HIDDEN
        self._selected = 0

    def open_options(
        self,
        current: DisplaySettings,
        return_to: MenuScreen,
        vsync_active: bool | None = None,
    ) -> None:
        """Abre a tela de opcoes sincronizando rascunho e estado real de VSync."""
        self._draft = current
        self._vsync_active = vsync_active
        self._return_screen = return_to
        self._screen = MenuScreen.OPTIONS
        self._selected = 0

    def open_confirmation(self) -> None:
        """Exibe o dialogo de confirmacao de 10 segundos apos mudar video."""
        self._screen = MenuScreen.CONFIRM_DISPLAY
        self._selected = 0

    def sync_draft(self, current: DisplaySettings, vsync_active: bool | None = None) -> None:
        """Atualiza o rascunho e o estado efetivo de VSync apos aplicar ou reverter."""
        self._draft = current
        if vsync_active is not None:
            self._vsync_active = vsync_active
        if self._screen is MenuScreen.CONFIRM_DISPLAY:
            self._screen = MenuScreen.OPTIONS
            self._selected = 0

    def needs_confirmation(self, active: DisplaySettings) -> bool:
        """Determina se o rascunho altera modo ou resolucao e exige contagem de 10 s.

        Args:
            active: Configuracao atualmente em vigor antes de aplicar.

        Returns:
            True quando modo ou resolucao foram modificados.
        """
        mode_changed = self._draft.mode is not active.mode
        res_changed = (self._draft.width, self._draft.height) != (active.width, active.height)
        return mode_changed or res_changed

    def adjust(self, delta: int) -> bool:
        """Ajusta o valor da opcao selecionada na tela OPTIONS via setas esquerda/direita.

        Args:
            delta: Direcao do ajuste (-1 ou +1).

        Returns:
            True se o rascunho foi modificado.
        """
        if self._screen is not MenuScreen.OPTIONS or delta == 0:
            return False
        handlers = (
            self._adjust_mode, self._adjust_resolution, self._adjust_scale,
            self._adjust_vsync, self._adjust_fps, self._adjust_quality, self._adjust_light_scale,
        )
        if 0 <= self._selected < len(handlers):
            handlers[self._selected](delta)
            return True
        return False

    def activate(self, remaining_s: float = 0.0) -> MenuAction:
        """Executa a acao da linha selecionada (Enter ou clique esquerdo).

        Args:
            remaining_s: Segundos restantes na tela de confirmacao.

        Returns:
            MenuAction indicando a operacao a executar pelo controlador.
        """
        rows = self.items(remaining_s)
        if not rows or self._selected >= len(rows):
            return MenuAction.NONE
        item = rows[self._selected]
        if item.adjustable:
            self.adjust(1)
            return MenuAction.NONE
        return item.action

    def cancel(self) -> MenuAction:
        """Trata tecla ESC conforme a tela ativa no momento.

        Returns:
            MenuAction resultante do cancelamento.
        """
        if self._screen is MenuScreen.CONFIRM_DISPLAY:
            return MenuAction.REVERT_DISPLAY
        if self._screen is MenuScreen.OPTIONS:
            self._screen = self._return_screen
            self._selected = 0
            return MenuAction.NONE
        if self._screen is MenuScreen.PAUSE:
            self.close()
            return MenuAction.RESUME_GAME
        return MenuAction.NONE

    def items(self, remaining_s: float = 0.0) -> tuple[MenuItem, ...]:
        """Retorna todas as linhas visiveis da tela ativa.

        Args:
            remaining_s: Contagem regressiva em segundos para CONFIRM_DISPLAY.

        Returns:
            Tupla ordenada de MenuItem.
        """
        if self._screen is MenuScreen.TITLE:
            return self._title_items()
        if self._screen is MenuScreen.PAUSE:
            return self._pause_items()
        if self._screen is MenuScreen.OPTIONS:
            return self._option_items()
        if self._screen is MenuScreen.CONFIRM_DISPLAY:
            return self._confirm_items(remaining_s)
        return ()

    def title_text(self) -> str:
        """Retorna titulo exibido no cabecalho da tela ativa.

        Returns:
            Texto de titulo em portugues acentuado.
        """
        titles = {
            MenuScreen.TITLE: "ALDERWICK",
            MenuScreen.PAUSE: "PAUSA",
            MenuScreen.OPTIONS: "OPÇÕES DE VÍDEO E QUALIDADE",
            MenuScreen.CONFIRM_DISPLAY: "CONFIRMAR ALTERAÇÃO DE VÍDEO",
        }
        return titles.get(self._screen, "")

    def hint_text(self) -> str:
        """Retorna rodape de atalhos adequado a tela ativa.

        Returns:
            Texto curto de ajuda em portugues.
        """
        hints = {
            MenuScreen.TITLE: "Setas/WASD: Navegar  |  Enter/Clique: Selecionar",
            MenuScreen.PAUSE: "Setas/WASD: Navegar  |  Enter/Clique: Selecionar  |  ESC: Continuar",
            MenuScreen.OPTIONS: "Setas/WASD: Navegar  |  Esq/Dir: Alterar  |  Enter: Selecionar  |  ESC: Voltar",
            MenuScreen.CONFIRM_DISPLAY: "Setas/WASD: Navegar  |  Enter/Clique: Confirmar  |  ESC: Reverter",
        }
        return hints.get(self._screen, "")

    def _title_items(self) -> tuple[MenuItem, ...]:
        """Monta opcoes do menu inicial.

        Returns:
            Tupla com Jogar, Opcoes e Sair.
        """
        return (
            MenuItem("Jogar (Explorar)", "", False, MenuAction.START_GAME),
            MenuItem("Opções", "", False, MenuAction.OPEN_OPTIONS),
            MenuItem("Sair", "", False, MenuAction.QUIT_GAME),
        )

    def _pause_items(self) -> tuple[MenuItem, ...]:
        """Monta opcoes do menu de pausa em jogo (ESC).

        Returns:
            Tupla com Continuar, Opcoes, Menu Inicial e Sair.
        """
        return (
            MenuItem("Continuar", "", False, MenuAction.RESUME_GAME),
            MenuItem("Opções", "", False, MenuAction.OPEN_OPTIONS),
            MenuItem("Menu Inicial", "", False, MenuAction.RETURN_TITLE),
            MenuItem("Sair", "", False, MenuAction.QUIT_GAME),
        )

    def _option_items(self) -> tuple[MenuItem, ...]:
        """Monta todas as linhas de configuracao e acoes da tela de opcoes.

        Returns:
            Tupla de 10 linhas cobrindo video, qualidade e botoes de acao.
        """
        return (*self._video_option_items(), *self._action_option_items())

    def _video_option_items(self) -> tuple[MenuItem, ...]:
        """Monta as sete linhas ajustaveis de video e qualidade grafica."""
        d = self._draft
        fps_txt = "Ilimitado" if d.fps_limit == 0 else f"{d.fps_limit} FPS"
        vsync_txt = "Ligado (indisp.)" if (d.vsync and self._vsync_active is False) else ("Ligado" if d.vsync else "Desligado")
        rows = (
            ("Modo", MODE_LABELS[d.mode]), ("Resolução", f"{d.width}x{d.height}"),
            ("Escala", SCALE_LABELS[d.scale_mode]), ("VSync", vsync_txt),
            ("Limite de FPS", fps_txt), ("Qualidade", QUALITY_LABELS[d.quality]),
            ("Escala da luz", f"{d.light_scale_pct}%"),
        )
        return tuple(MenuItem(lbl, val, True, MenuAction.NONE) for lbl, val in rows)

    def _action_option_items(self) -> tuple[MenuItem, ...]:
        """Monta os tres botoes de acao ao rodape da tela de opcoes.

        Returns:
            Tupla com Aplicar, Restaurar padroes e Voltar.
        """
        return (
            MenuItem("Aplicar alterações", "", False, MenuAction.APPLY_DRAFT),
            MenuItem("Restaurar padrões", "", False, MenuAction.RESTORE_DEFAULTS),
            MenuItem("Voltar", "", False, MenuAction.NONE),
        )

    def _confirm_items(self, remaining_s: float) -> tuple[MenuItem, ...]:
        """Monta botoes do dialogo de confirmacao com contagem de 10 segundos.

        Args:
            remaining_s: Segundos restantes antes da reversao automatica.

        Returns:
            Tupla com Manter e Reverter.
        """
        secs = max(0, int(math.ceil(remaining_s)))
        return (
            MenuItem(f"Manter alterações (reverte em {secs} s)", "", False, MenuAction.CONFIRM_DISPLAY),
            MenuItem("Reverter agora", "", False, MenuAction.REVERT_DISPLAY),
        )

    def _normalize_resolutions(
        self,
        resolutions: Sequence[tuple[int, int]],
        initial: DisplaySettings,
    ) -> tuple[tuple[int, int], ...]:
        """Garante lista ordenada nao vazia contendo sempre a resolucao inicial.

        Args:
            resolutions: Resolucoes detectadas + presets.
            initial: Configuracao inicial carregada.

        Returns:
            Tupla ordenada sem duplicatas.
        """
        items = set(resolutions)
        items.add((initial.width, initial.height))
        return tuple(sorted(items))

    def _adjust_mode(self, delta: int) -> None:
        """Cicla entre Janela, Tela cheia e Janela sem borda."""
        idx = (MODE_ORDER.index(self._draft.mode) + delta) % len(MODE_ORDER)
        self._draft = replace(self._draft, mode=MODE_ORDER[idx])

    def _adjust_resolution(self, delta: int) -> None:
        """Cicla entre as resolucoes suportadas do monitor e presets."""
        cur = (self._draft.width, self._draft.height)
        idx = self._resolutions.index(cur) if cur in self._resolutions else 0
        nxt = self._resolutions[(idx + delta) % len(self._resolutions)]
        self._draft = replace(self._draft, width=nxt[0], height=nxt[1])

    def _adjust_scale(self, delta: int) -> None:
        """Cicla entre Inteira, Ajustar e Esticar."""
        idx = (SCALE_ORDER.index(self._draft.scale_mode) + delta) % len(SCALE_ORDER)
        self._draft = replace(self._draft, scale_mode=SCALE_ORDER[idx])

    def _adjust_vsync(self, delta: int) -> None:
        """Alterna VSync ligado/desligado."""
        _ = delta
        self._draft = replace(self._draft, vsync=not self._draft.vsync)

    def _adjust_fps(self, delta: int) -> None:
        """Cicla limitador de FPS entre 30, 60, 144 e ilimitado (0)."""
        cur = self._draft.fps_limit
        idx = FPS_LIMIT_OPTIONS.index(cur) if cur in FPS_LIMIT_OPTIONS else 1
        nxt = FPS_LIMIT_OPTIONS[(idx + delta) % len(FPS_LIMIT_OPTIONS)]
        self._draft = replace(self._draft, fps_limit=nxt)

    def _adjust_quality(self, delta: int) -> None:
        """Cicla preset Baixo/Medio/Alto sincronizando a escala da luz."""
        cur = self._draft.quality
        idx = QUALITY_ORDER.index(cur) if cur in QUALITY_ORDER else 2
        nxt = QUALITY_ORDER[(idx + delta) % len(QUALITY_ORDER)]
        light_pct = QUALITY_PROFILES[nxt].light_scale_pct
        self._draft = replace(self._draft, quality=nxt, light_scale_pct=light_pct)

    def _adjust_light_scale(self, delta: int) -> None:
        """Ajusta escala percentual da iluminacao entre 100%, 75% e 50%."""
        cur = self._draft.light_scale_pct
        idx = LIGHT_SCALE_OPTIONS.index(cur) if cur in LIGHT_SCALE_OPTIONS else 0
        nxt = LIGHT_SCALE_OPTIONS[(idx + delta) % len(LIGHT_SCALE_OPTIONS)]
        self._draft = replace(self._draft, light_scale_pct=nxt)
