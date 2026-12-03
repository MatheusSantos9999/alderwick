"""Pintor 2D da caixa de dialogo Hi-Bit e etiquetas discretas de cidadaos."""

from __future__ import annotations

import pygame

from config.world import PLAYER_VISUAL_HEIGHT_PX
from src.domain.npc.citizens import VisibleCitizen
from src.domain.npc.dialogue import DialogueView
from src.rendering.city.traveler_sprite import draw_traveler_placeholder

BOX_BG_RGBA: tuple[int, int, int, int] = (16, 15, 24, 238)
BOX_BORDER_RGBA: tuple[int, int, int, int] = (218, 178, 88, 245)
BOX_INNER_RGBA: tuple[int, int, int, int] = (86, 70, 44, 220)
TEXT_GOLD: tuple[int, int, int] = (244, 208, 104)
TEXT_MAIN: tuple[int, int, int] = (242, 238, 226)
TEXT_SUB: tuple[int, int, int] = (178, 186, 204)
TAG_BG_RGBA: tuple[int, int, int, int] = (14, 14, 22, 188)


def draw_dialogue_box(
    surf: pygame.Surface,
    dlg: DialogueView,
    font_title: pygame.font.Font,
    font_body: pygame.font.Font,
    font_sm: pygame.font.Font,
) -> None:
    """Desenha caixa de dialogo medieval com retrato, nome, atividade e paginacao."""
    box = _dialogue_rect(surf.get_size())
    _draw_box_frame(surf, box)
    _draw_portrait_badge(surf, box, dlg.cloak_rgb)
    _draw_dialogue_header(surf, box, dlg, font_title, font_sm)
    _draw_dialogue_body(surf, box, dlg.text, font_body)
    _draw_dialogue_footer(surf, box, dlg, font_sm)


def _dialogue_rect(win_size: tuple[int, int]) -> pygame.Rect:
    """Calcula retangulo centralizado na base da tela respeitando margens."""
    w = min(820, max(360, win_size[0] - 44))
    h = 148
    return pygame.Rect((win_size[0] - w) // 2, win_size[1] - h - 16, w, h)


def _draw_box_frame(surf: pygame.Surface, box: pygame.Rect) -> None:
    """Desenha painel translucido com borda dupla dourada estilo RPG 16/32-bit."""
    panel = pygame.Surface(box.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, BOX_BG_RGBA, panel.get_rect(), border_radius=10)
    pygame.draw.rect(panel, BOX_BORDER_RGBA, panel.get_rect(), 2, border_radius=10)
    pygame.draw.rect(panel, BOX_INNER_RGBA, panel.get_rect().inflate(-8, -8), 1, border_radius=7)
    surf.blit(panel, box.topleft)


def _draw_portrait_badge(surf: pygame.Surface, box: pygame.Rect, cloak_rgb: tuple[int, int, int]) -> None:
    """Desenha medalhao de retrato do falante com a cor da capa do cidadao."""
    badge = pygame.Rect(box.x + 16, box.y + 18, 76, 94)
    pygame.draw.rect(surf, (28, 26, 38), badge, border_radius=8)
    pygame.draw.rect(surf, (196, 160, 82), badge, 2, border_radius=8)
    draw_traveler_placeholder(surf, badge.centerx, badge.bottom - 12, 1.35, cloak_rgb)


def _draw_dialogue_header(
    surf: pygame.Surface,
    box: pygame.Rect,
    dlg: DialogueView,
    font_title: pygame.font.Font,
    font_sm: pygame.font.Font,
) -> None:
    """Desenha nome dourado, papel do cidadao e selo de atividade atual."""
    tx, ty = box.x + 108, box.y + 16
    head = font_title.render(f"{dlg.speaker_name} — {dlg.speaker_role}", True, TEXT_GOLD)
    surf.blit(head, (tx, ty))
    badge_txt = font_sm.render(f"[{dlg.activity_label}]", True, TEXT_SUB)
    surf.blit(badge_txt, (box.right - badge_txt.get_width() - 18, ty + 2))
    pygame.draw.line(surf, (92, 78, 52), (tx, ty + 24), (box.right - 18, ty + 24), 1)


def _draw_dialogue_body(surf: pygame.Surface, box: pygame.Rect, text: str, font_body: pygame.font.Font) -> None:
    """Quebra automaticamente o texto PT-BR em ate 3 linhas legiveis dentro da caixa."""
    max_w = box.width - 128
    lines = _wrap_text(text, font_body, max_w)[:3]
    for idx, line in enumerate(lines):
        surf.blit(font_body.render(line, True, TEXT_MAIN), (box.x + 108, box.y + 48 + idx * 22))


def _draw_dialogue_footer(surf: pygame.Surface, box: pygame.Rect, dlg: DialogueView, font_sm: pygame.font.Font) -> None:
    """Mostra traco de personalidade, contador de pagina e atalhos [E]/[B]/[ESC]."""
    surf.blit(font_sm.render(dlg.personality, True, TEXT_SUB), (box.x + 108, box.bottom - 26))
    verb = "Avancar" if dlg.page_index + 1 < dlg.page_count else "Fechar"
    trade_hint = "  |  [B] Negociar" if dlg.can_trade else ""
    hint = f"{dlg.page_index + 1}/{dlg.page_count}  [E] {verb}{trade_hint}  |  [ESC] Sair"
    hint_s = font_sm.render(hint, True, TEXT_GOLD)
    surf.blit(hint_s, (box.right - hint_s.get_width() - 18, box.bottom - 26))


def _wrap_text(text: str, font: pygame.font.Font, max_w: int) -> list[str]:
    """Quebra texto em palavras respeitando largura maxima em pixels."""
    lines: list[str] = []
    cur = ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and font.size(trial)[0] > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + ([cur] if cur else [])


def draw_citizen_nameplates(
    surf: pygame.Surface,
    citizens: tuple[VisibleCitizen, ...],
    tile_size: float,
    zoom: float,
    cam_px: int,
    cam_py: int,
    font_sm: pygame.font.Font,
) -> None:
    """Desenha etiquetas discretas seguindo a posicao continua dos cidadaos visiveis."""
    if zoom < 0.5 or not citizens:
        return
    sw, sh = surf.get_size()
    head_off = int(round(PLAYER_VISUAL_HEIGHT_PX * zoom)) + 16
    for cit in citizens:
        sx = int(round(cit.world_tile_x * tile_size * zoom)) - cam_px
        sy = int(round(cit.world_tile_y * tile_size * zoom)) - cam_py - head_off
        if -64 <= sx <= sw + 64 and -32 <= sy <= sh + 32:
            _blit_nameplate(surf, cit, sx, sy, font_sm)


def _blit_nameplate(surf: pygame.Surface, cit: VisibleCitizen, sx: int, sy: int, font_sm: pygame.font.Font) -> None:
    """Desenha etiqueta pequena com nome do cidadao e indicador Zzz quando dormindo."""
    label = f"{cit.name} (Zzz)" if cit.is_sleeping else cit.name
    txt = font_sm.render(label, True, TEXT_MAIN)
    bg = pygame.Surface((txt.get_width() + 8, txt.get_height() + 4), pygame.SRCALPHA)
    pygame.draw.rect(bg, TAG_BG_RGBA, bg.get_rect(), border_radius=4)
    rx = sx - bg.get_width() // 2
    surf.blit(bg, (rx, sy))
    surf.blit(txt, (rx + 4, sy + 2))
