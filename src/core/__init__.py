"""Nucleo desacoplado do jogo: protocolos, eventos, configuracoes e game loop."""

from src.core.events import EventBus
from src.core.loop import FrameMetrics, GameLoop
from src.core.protocols import (
    DisplayController,
    FrameCallbacks,
    ResourceReloader,
    SettingsRepository,
    SwapControlProtocol,
    WindowBackend,
)
from src.core.settings import DisplaySettings, SettingsStore

__all__ = [
    "DisplayController",
    "DisplaySettings",
    "EventBus",
    "FrameCallbacks",
    "FrameMetrics",
    "GameLoop",
    "ResourceReloader",
    "SettingsRepository",
    "SettingsStore",
    "SwapControlProtocol",
    "WindowBackend",
]
