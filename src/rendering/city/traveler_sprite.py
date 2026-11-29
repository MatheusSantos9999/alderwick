"""Desenho compartilhado do viajante placeholder ancorado pelos pes."""

from __future__ import annotations

import pygame

from config.world import PLAYER_VISUAL_HEIGHT_PX, PLAYER_VISUAL_WIDTH_PX


def draw_traveler_placeholder(
    surf: pygame.Surface,
    foot_x: int,
    foot_y: int,
    zoom: float,
    cloak_rgb: tuple[int, int, int],
) -> None:
    """Desenha silhueta humana ancorada pelos pes (desacoplada do raio de colisao)."""
    w = max(8, int(round(PLAYER_VISUAL_WIDTH_PX * zoom)))
    h = max(14, int(round(PLAYER_VISUAL_HEIGHT_PX * zoom)))
    pygame.draw.ellipse(surf, (24, 26, 34), (foot_x - w // 2, foot_y - max(1, w // 8), w, max(4, int(w * 0.36))))
    body_h = max(6, int(round(h * 0.60)))
    torso = pygame.Rect(foot_x - int(w * 0.42), foot_y - body_h + 1, max(6, int(w * 0.84)), body_h)
    pygame.draw.rect(surf, (20, 18, 28), torso.inflate(2, 2), border_radius=max(2, w // 4))
    pygame.draw.rect(surf, cloak_rgb, torso, border_radius=max(2, w // 4))
    head_r, head_y = max(3, int(round(w * 0.30))), foot_y - int(round(h * 0.78))
    pygame.draw.circle(surf, (20, 18, 28), (foot_x, head_y), head_r + 1)
    pygame.draw.circle(surf, (236, 206, 168), (foot_x, head_y), head_r)
