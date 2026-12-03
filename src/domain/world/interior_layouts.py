"""Fachada de compatibilidade para geradores procedurais de interiores por categoria."""

from __future__ import annotations

from src.domain.world.interiors import LAYOUT_BUILDERS, LayoutBuilder, populate_room_layout

__all__ = ["LAYOUT_BUILDERS", "LayoutBuilder", "populate_room_layout"]
