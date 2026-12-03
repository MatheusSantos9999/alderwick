"""Helpers compartilhados de posicionamento por zonas funcionais (Merrell 2011; Tutenel 2009)."""

from __future__ import annotations

from config.interiors import InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder

PropPlacement = tuple[int, int, InteriorProp]
WallPlacement = tuple[int, InteriorWall]
AnchorCoord = tuple[int, int]


def stamp_walls(grid: RoomGridBuilder, items: tuple[WallPlacement, ...]) -> None:
    """Aplica elementos arquitetonicos alinhados na parede norte (linha 1)."""
    for tx, wall_id in items:
        grid.set_wall(tx, wall_id)


def stamp_props(grid: RoomGridBuilder, items: tuple[PropPlacement, ...]) -> None:
    """Posiciona conjunto coerente de mobilia respeitando espelhamento da sala."""
    for tx, ty, prop_id in items:
        grid.set_prop(tx, ty, prop_id)


def stamp_anchors(
    grid: RoomGridBuilder,
    primary: AnchorCoord,
    extras: tuple[AnchorCoord, ...],
) -> None:
    """Registra ponto principal de interacao e ancoras secundarias livres para NPCs."""
    grid.add_anchor(primary[0], primary[1], is_primary=True)
    for ax, ay in extras:
        grid.add_anchor(ax, ay)
