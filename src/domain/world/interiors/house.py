"""Gerador procedural exclusivo de residencias (Casas) por zonas funcionais domesticas."""

from __future__ import annotations

from config.interiors import InteriorFloor, InteriorProp, InteriorWall
from src.domain.world.interior_schema import RoomGridBuilder
from src.domain.world.interiors.helpers import PropPlacement, WallPlacement, stamp_anchors, stamp_props, stamp_walls

HOUSE_WALLS_CLASSIC: tuple[WallPlacement, ...] = (
    (2, InteriorWall.TUDOR_WINDOW), (5, InteriorWall.FIREPLACE), (8, InteriorWall.TUDOR_WINDOW),
)

# Variante 0: Quarto no canto noroeste, sala/jantar centrada na lareira, cozinha a leste
HOUSE_VARIANT_COZY: tuple[PropPlacement, ...] = (
    (3, 1, InteriorProp.PAINTING), (7, 1, InteriorProp.PAINTING),
    (1, 2, InteriorProp.BED), (2, 2, InteriorProp.CANDLE_STAND), (1, 4, InteriorProp.WARDROBE),
    (1, 5, InteriorProp.WICKER_BASKET),
    (5, 3, InteriorProp.DINING_TABLE), (6, 3, InteriorProp.ARMCHAIR),
    (8, 2, InteriorProp.KITCHEN_HUTCH), (9, 2, InteriorProp.POTTED_FERN),
    (3, 6, InteriorProp.POTTED_FERN), (9, 6, InteriorProp.POTTED_FERN),
)

# Variante 1: Casa de familia com poltronas pareadas na lareira e mesa acolhedora
HOUSE_VARIANT_FAMILY: tuple[PropPlacement, ...] = (
    (3, 1, InteriorProp.PAINTING),
    (1, 2, InteriorProp.BED), (2, 2, InteriorProp.CANDLE_STAND), (1, 4, InteriorProp.WARDROBE),
    (2, 6, InteriorProp.WICKER_BASKET),
    (5, 4, InteriorProp.DINING_TABLE), (4, 4, InteriorProp.ARMCHAIR), (6, 4, InteriorProp.ARMCHAIR),
    (8, 2, InteriorProp.KITCHEN_HUTCH), (9, 2, InteriorProp.WICKER_BASKET),
    (9, 4, InteriorProp.POTTED_FERN), (8, 6, InteriorProp.POTTED_FERN),
)

# Variante 2: Casa do artesao com quarto no canto sudoeste e cozinha dupla ao norte
HOUSE_VARIANT_ARTISAN: tuple[PropPlacement, ...] = (
    (7, 1, InteriorProp.PAINTING),
    (1, 5, InteriorProp.BED), (2, 5, InteriorProp.CANDLE_STAND), (1, 2, InteriorProp.WARDROBE),
    (2, 2, InteriorProp.WICKER_BASKET),
    (5, 3, InteriorProp.DINING_TABLE), (4, 3, InteriorProp.ARMCHAIR),
    (8, 2, InteriorProp.KITCHEN_HUTCH), (9, 2, InteriorProp.KITCHEN_HUTCH),
    (9, 4, InteriorProp.POTTED_FERN), (9, 6, InteriorProp.POTTED_FERN),
)

HOUSE_VARIANTS: tuple[tuple[PropPlacement, ...], ...] = (
    HOUSE_VARIANT_COZY,
    HOUSE_VARIANT_FAMILY,
    HOUSE_VARIANT_ARTISAN,
)


def build_house_interior(grid: RoomGridBuilder, variant: int) -> None:
    """Monta interior residencial separado (quarto, sala de jantar, quadro, vaso e cozinha)."""
    idx = variant % len(HOUSE_VARIANTS)
    stamp_walls(grid, HOUSE_WALLS_CLASSIC)
    rug_y1 = 5 if idx == 1 else 4
    grid.set_floor_rect(4, 3, 6, rug_y1, InteriorFloor.RUG)
    stamp_props(grid, HOUSE_VARIANTS[idx])
    _add_house_anchors(grid, idx)


def _add_house_anchors(grid: RoomGridBuilder, variant_idx: int) -> None:
    """Posiciona ancoras livres conforme a planta residencial sorteada."""
    if variant_idx == 1:
        stamp_anchors(grid, (5, 3), ((3, 3), (7, 3), (3, 5)))
        return
    stamp_anchors(grid, (5, 4), ((3, 3), (7, 4), (7, 3)))
