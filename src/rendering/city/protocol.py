"""Interface Renderer abstrata e estado de visualizacao da cidade placeholder."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from config.economy import PLAYER_STARTING_GOLD
from src.domain.economy.trade import TradeView
from src.domain.lighting_model import LightSource
from src.domain.npc.citizens import VisibleCitizen
from src.domain.npc.dialogue import DialogueView
from src.domain.npc.models import BehaviorState, SocialEvent
from src.domain.time.ambient import AmbientState
from src.domain.time.celestial import CelestialState
from src.domain.time.clock import GameClock
from src.domain.world.interior_schema import InteriorMap
from src.rendering.display.viewport import ViewportRect

VIEWER_ZOOM_LEVELS: tuple[float, ...] = (1.0, 0.5, 0.25)


def snap_camera_px(camera_x: float, camera_y: float, zoom: float) -> tuple[int, int]:
    """Trava origem da camera em pixels logicos inteiros para zerar tremor entre camadas.

    Args:
        camera_x: Origem horizontal da camera em pixels de mundo.
        camera_y: Origem vertical da camera em pixels de mundo.
        zoom: Fator de zoom atual do visualizador.

    Returns:
        Par inteiro (cam_px, cam_py) compartilhado por chunks, portas, placas e shader.
    """
    return (int(round(camera_x * zoom)), int(round(camera_y * zoom)))


@dataclass
class ViewerDebugFlags:
    """Alternadores de overlays de diagnostico controlados por F1..F5 e Z."""

    show_grid: bool = False
    show_districts: bool = False
    show_collision: bool = False
    show_pois: bool = False
    show_hud: bool = True
    zoom_index: int = 0  # Inicia em 1.0x (64 px/tile nativo); Z alterna 1x/0.5x/0.25x

    @property
    def zoom(self) -> float:
        """Retorna fator de zoom atual do visualizador."""
        return VIEWER_ZOOM_LEVELS[self.zoom_index]

    def cycle_zoom(self) -> float:
        """Alterna entre 1x (nativo), 0.5x (bairro) e 0.25x (distrito)."""
        self.zoom_index = (self.zoom_index + 1) % len(VIEWER_ZOOM_LEVELS)
        return self.zoom


@dataclass(frozen=True)
class CityViewState:
    """Instantaneo somente-leitura enviado do dominio ao CityRenderer a cada quadro."""

    player_x: float
    player_y: float
    player_radius: float
    camera_x: float
    camera_y: float
    clock: GameClock
    ambient: AmbientState
    celestial: CelestialState
    lights: tuple[LightSource, ...]
    npc_states: dict[str, BehaviorState]
    social_events: tuple[SocialEvent, ...]
    fps: float
    torch_enabled: bool
    elapsed_s: float
    debug: ViewerDebugFlags
    viewport: ViewportRect | None = None
    interior: InteriorMap | None = None
    fade_alpha: float = 0.0
    interaction_prompt: str = ""
    visible_citizens: tuple[VisibleCitizen, ...] = ()
    dialogue: DialogueView | None = None
    trade: TradeView | None = None
    player_gold: int = PLAYER_STARTING_GOLD


class CityRenderer(Protocol):
    """Interface de renderizacao desacoplada (pygame 2D agora; ModernGL depois)."""

    def render(self, state: CityViewState) -> None:
        """Renderiza o quadro atual completo da cidade, iluminacao, NPCs e HUD."""
        ...

    def resize(self, width: int, height: int) -> None:
        """Atualiza superficie alvo quando a janela muda de tamanho."""
        ...

    def release(self) -> None:
        """Libera superficies e recursos do renderer."""
        ...
