"""Controlador puro de dialogo interativo com paginas contextuais por fase e rotina."""

from __future__ import annotations

from dataclasses import dataclass

from config.citizens import ACTIVITY_LABELS_PT, PHASE_GREETINGS_PT, CitizenBlueprint
from src.domain.npc.models import BehaviorState
from src.domain.time.clock import GameClock


@dataclass(frozen=True)
class DialogueView:
    """Instantaneo somente-leitura da caixa de dialogo enviado aos renderizadores."""

    npc_id: str
    speaker_name: str
    speaker_role: str
    personality: str
    activity_label: str
    cloak_rgb: tuple[int, int, int]
    text: str
    page_index: int
    page_count: int
    can_trade: bool = False


class DialogueController:
    """Gerencia abertura, paginacao e fechamento de dialogos sem dependencias graficas."""

    def __init__(self) -> None:
        """Inicializa dialogo fechado sem falante ativo."""
        self._speaker: CitizenBlueprint | None = None
        self._activity_label: str = ""
        self._pages: tuple[str, ...] = ()
        self._index: int = 0
        self._can_trade: bool = False

    @property
    def is_open(self) -> bool:
        """Retorna True enquanto uma caixa de dialogo estiver ativa na tela."""
        return self._speaker is not None

    @property
    def speaker(self) -> CitizenBlueprint | None:
        """Retorna ficha do cidadao atualmente em conversa ou None se fechado."""
        return self._speaker

    def open(self, profile: CitizenBlueprint, state: BehaviorState, clock: GameClock, can_trade: bool = False) -> None:
        """Abre dialogo contextual montando saudacao do horario, atividade atual e falas."""
        self._speaker = profile
        self._activity_label = ACTIVITY_LABELS_PT.get(state.activity_id, state.activity_id)
        self._pages = build_dialogue_pages(profile, state, clock)
        self._index = 0
        self._can_trade = can_trade and state.activity_id != "SLEEP"

    def advance(self) -> bool:
        """Avanca para a proxima pagina ou fecha ao terminar (retorna True se ainda aberto)."""
        if self._speaker is None:
            return False
        if self._index + 1 < len(self._pages):
            self._index += 1
            return True
        self.close()
        return False

    def close(self) -> None:
        """Fecha imediatamente a caixa de dialogo ativa."""
        self._speaker, self._activity_label, self._pages, self._index, self._can_trade = None, "", (), 0, False

    def view(self) -> DialogueView | None:
        """Empacota o estado atual em DialogueView imutavel para HUD/GPU/CPU."""
        if self._speaker is None or not self._pages:
            return None
        s = self._speaker
        return DialogueView(
            s.npc_id, s.name, s.role, s.personality, self._activity_label,
            s.cloak_rgb, self._pages[self._index], self._index, len(self._pages), self._can_trade,
        )


def build_dialogue_pages(profile: CitizenBlueprint, state: BehaviorState, clock: GameClock) -> tuple[str, ...]:
    """Combina saudacao da fase do dia, comentario de rotina e falas unicas do cidadao."""
    greeting = PHASE_GREETINGS_PT.get(clock.phase.value, "Ola, viajante!")
    act_txt = ACTIVITY_LABELS_PT.get(state.activity_id, state.activity_id).lower()
    if state.activity_id == "SLEEP":
        return (
            f"Zzz... ({profile.name} esta dormindo profundamente.)",
            f"Melhor voltar depois — {profile.name} costuma estar desperto pela manha.",
        )
    intro = f"{greeting} Agora estou {act_txt}. {profile.lines[0]}"
    return (intro, *profile.lines[1:])
