"""Camada de dominio puro (zero dependencias de pygame ou moderngl)."""

from src.domain.explorer import ExplorerPlaceholder, LightingSandboxScene, SolidBlock
from src.domain.lighting_model import (
    ActiveLightSlot,
    AmbientProfile,
    CameraRect,
    LightCuller,
    LightKind,
    LightRegistry,
    LightSource,
    NullShadowProvider,
    OccluderBox,
    ShadowProvider,
)

__all__ = [
    "ActiveLightSlot",
    "AmbientProfile",
    "CameraRect",
    "ExplorerPlaceholder",
    "LightCuller",
    "LightKind",
    "LightRegistry",
    "LightSource",
    "LightingSandboxScene",
    "NullShadowProvider",
    "OccluderBox",
    "ShadowProvider",
    "SolidBlock",
]
