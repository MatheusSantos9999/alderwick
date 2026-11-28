"""Modulo isolado de janela OpenGL, escala pixel-perfect e confirmacao de video."""

from src.rendering.display.manager import (
    DisplayChangedEvent,
    DisplayManager,
    PendingConfirmation,
)
from src.rendering.display.sdl_backend import PygameWindowBackend, SdlSwapControl
from src.rendering.display.viewport import ViewportCalculator, ViewportRect

__all__ = [
    "DisplayChangedEvent",
    "DisplayManager",
    "PendingConfirmation",
    "PygameWindowBackend",
    "SdlSwapControl",
    "ViewportCalculator",
    "ViewportRect",
]
