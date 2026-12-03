"""Pintor 2D do painel interativo de trocas (Compra e Venda) estilo RPG medieval."""

from __future__ import annotations

import pygame

from src.domain.economy.trade import TradeRow, TradeView
from src.rendering.city.traveler_sprite import draw_traveler_placeholder

PANEL_BG: tuple[int, int, int, int] = (16, 15, 24, 242)
BORDER_GOLD: tuple[int, int, int, int] = (218, 178, 88, 248)
BORDER_INNER: tuple[int, int, int, int] = (86, 70, 44, 220)
TAB_ACTIVE: tuple[int, int, int] = (74, 58, 32)
TAB_IDLE: tuple[int, int, int] = (28, 26, 38)
ROW_SELECTED: tuple[int, int, int] = (54, 46, 72)
TEXT_GOLD: tuple[int, int, int] = (244, 208, 104)
TEXT_MAIN: tuple[int, int, int] = (242, 238, 226)
TEXT_MUTED: tuple[int, int, int] = (166, 174, 192)
TEXT_WARN: tuple[int, int, int] = (232, 114, 102)
TEXT_OK: tuple[int, int, int] = (132, 222, 146)


def draw_trade_panel(
    surf: pygame.Surface,
    trade: TradeView,
    font_title: pygame.font.Font,
    font_sm: pygame.font.Font,
) -> None:
    """Desenha janela centralizada de trocas com abas Comprar/Vender, itens e ouro."""
    box = _trade_rect(surf.get_size())
    _draw_panel_frame(surf, box)
    _draw_trade_header(surf, box, trade, font_title, font_sm)
    _draw_trade_tabs(surf, box, trade.mode, font_title)
    _draw_trade_rows(surf, box, trade, font_title, font_sm)
    _draw_trade_footer(surf, box, trade, font_sm)


def _trade_rect(win_size: tuple[int, int]) -> pygame.Rect:
    """Calcula retangulo centralizado confortavel para a tela de comercio."""
    w = min(760, max(420, win_size[0] - 60))
    h = min(430, max(320, win_size[1] - 90))
    return pygame.Rect((win_size[0] - w) // 2, (win_size[1] - h) // 2, w, h)


def _draw_panel_frame(surf: pygame.Surface, box: pygame.Rect) -> None:
    """Desenha fundo escuro translucido com moldura dupla dourada."""
    panel = pygame.Surface(box.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=12)
    pygame.draw.rect(panel, BORDER_GOLD, panel.get_rect(), 2, border_radius=12)
    pygame.draw.rect(panel, BORDER_INNER, panel.get_rect().inflate(-10, -10), 1, border_radius=8)
    surf.blit(panel, box.topleft)


def _draw_trade_header(
    surf: pygame.Surface,
    box: pygame.Rect,
    trade: TradeView,
    font_title: pygame.font.Font,
    font_sm: pygame.font.Font,
) -> None:
    """Exibe retrato do mercador, nome, profissao e ouro atual do jogador."""
    badge = pygame.Rect(box.x + 18, box.y + 16, 48, 54)
    pygame.draw.rect(surf, TAB_IDLE, badge, border_radius=6)
    pygame.draw.rect(surf, (196, 160, 82), badge, 1, border_radius=6)
    draw_traveler_placeholder(surf, badge.centerx, badge.bottom - 6, 0.85, trade.cloak_rgb)
    surf.blit(font_title.render(f"{trade.merchant_name} — {trade.merchant_role}", True, TEXT_GOLD), (box.x + 78, box.y + 20))
    surf.blit(font_sm.render("Balcao de Trocas de Alderwick", True, TEXT_MUTED), (box.x + 78, box.y + 44))
    gold_s = font_title.render(f"Ouro: {trade.player_gold}g", True, TEXT_GOLD)
    surf.blit(gold_s, (box.right - gold_s.get_width() - 22, box.y + 26))


def _draw_trade_tabs(surf: pygame.Surface, box: pygame.Rect, mode: str, font_title: pygame.font.Font) -> None:
    """Desenha botoes de aba Comprar e Vender destacando o modo ativo."""
    _draw_single_tab(surf, pygame.Rect(box.x + 18, box.y + 80, 170, 28), "COMPRAR", mode == "BUY", font_title)
    _draw_single_tab(surf, pygame.Rect(box.x + 198, box.y + 80, 170, 28), "VENDER (Mochila)", mode == "SELL", font_title)
    pygame.draw.line(surf, (92, 78, 52), (box.x + 18, box.y + 114), (box.right - 18, box.y + 114), 1)


def _draw_single_tab(surf: pygame.Surface, rect: pygame.Rect, label: str, active: bool, font: pygame.font.Font) -> None:
    """Renderiza uma aba individual com destaque dourado quando selecionada."""
    pygame.draw.rect(surf, TAB_ACTIVE if active else TAB_IDLE, rect, border_radius=6)
    pygame.draw.rect(surf, (218, 178, 88) if active else (72, 66, 84), rect, 1, border_radius=6)
    txt = font.render(label, True, TEXT_GOLD if active else TEXT_MUTED)
    surf.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))


def _draw_trade_rows(
    surf: pygame.Surface,
    box: pygame.Rect,
    trade: TradeView,
    font_title: pygame.font.Font,
    font_sm: pygame.font.Font,
) -> None:
    """Lista ate 6 itens visiveis com preco, categoria, quantidade e descricao do selecionado."""
    if not trade.rows:
        msg = "Sua mochila esta vazia." if trade.mode == "SELL" else "Sem itens disponiveis."
        surf.blit(font_title.render(msg, True, TEXT_MUTED), (box.x + 28, box.y + 140))
        return
    start = max(0, trade.selected_index - 5)
    for vis_idx, row in enumerate(trade.rows[start : start + 6]):
        _draw_trade_row(surf, box, vis_idx, row, start + vis_idx == trade.selected_index, font_sm)
    _draw_selected_desc(surf, box, trade.rows[trade.selected_index], font_sm)


def _draw_trade_row(
    surf: pygame.Surface,
    box: pygame.Rect,
    vis_idx: int,
    row: TradeRow,
    selected: bool,
    font_sm: pygame.font.Font,
) -> None:
    """Desenha uma linha de item destacando selecao e sinalizando saldo/estoque."""
    ry = box.y + 124 + vis_idx * 30
    rect = pygame.Rect(box.x + 20, ry, box.width - 40, 26)
    if selected:
        pygame.draw.rect(surf, ROW_SELECTED, rect, border_radius=5)
        pygame.draw.rect(surf, (218, 178, 88), rect, 1, border_radius=5)
    name_col = TEXT_MAIN if row.can_execute else TEXT_MUTED
    price_col = TEXT_GOLD if row.can_execute else TEXT_WARN
    surf.blit(font_sm.render(f"{'> ' if selected else '  '}{row.name}  [{row.category}]", True, name_col), (rect.x + 8, ry + 5))
    right_txt = font_sm.render(f"Qtd: {row.quantity}   |   {row.price} ouro", True, price_col)
    surf.blit(right_txt, (rect.right - right_txt.get_width() - 10, ry + 5))


def _draw_selected_desc(surf: pygame.Surface, box: pygame.Rect, row: TradeRow, font_sm: pygame.font.Font) -> None:
    """Mostra caixa de descricao curta do item atualmente destacado."""
    desc_rect = pygame.Rect(box.x + 20, box.bottom - 94, box.width - 40, 34)
    pygame.draw.rect(surf, (24, 22, 34), desc_rect, border_radius=6)
    surf.blit(font_sm.render(row.description, True, TEXT_MAIN), (desc_rect.x + 10, desc_rect.y + 9))


def _draw_trade_footer(surf: pygame.Surface, box: pygame.Rect, trade: TradeView, font_sm: pygame.font.Font) -> None:
    """Exibe mensagem de resultado da ultima transacao e atalhos de teclado."""
    col = TEXT_WARN if ("insuficiente" in trade.status_message.lower() or "esgotado" in trade.status_message.lower()) else TEXT_OK
    surf.blit(font_sm.render(trade.status_message, True, col), (box.x + 22, box.bottom - 50))
    hint = "[W/S ou Setas] Escolher  |  [Tab / A/D] Comprar/Vender  |  [E / Enter] Confirmar  |  [ESC] Fechar"
    surf.blit(font_sm.render(hint, True, TEXT_GOLD), (box.x + 22, box.bottom - 26))
