"""Constantes travadas de escala de mundo Hi-Bit 2D (64x64), personagem e portas."""

from __future__ import annotations

# Escala Hi-Bit 2D (preserva rosto, dedos, expressoes e arquitetura detalhada em 960x540)
TILE_SIZE: int = 64
CHARACTER_WIDTH_PX: int = 64
CHARACTER_HEIGHT_PX: int = 96
CHARACTER_FOOTBOX_SIZE: tuple[int, int] = (48, 40)
PLACEHOLDER_RADIUS_PX: int = 24
PLAYER_VISUAL_WIDTH_PX: int = 30
PLAYER_VISUAL_HEIGHT_PX: int = 56

# Portas e fachada (nenhuma casa minuscula; porta 1,5x a 1,67x o personagem)
DOOR_WIDTH_PX: int = 96
DOOR_HEIGHT_PX: int = 144
DOUBLE_DOOR_SIZE: tuple[int, int] = (128, 160)
GROUND_FLOOR_HEIGHT_PX: int = 192

# Direcao de luz e contorno base
LIGHT_DIRECTION_DEG: float = -45.0
OUTLINE_WIDTH_PX: int = 1
