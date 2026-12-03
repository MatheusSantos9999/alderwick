"""Controlador puro de negociacao (compra e venda) entre jogador e mercadores."""

from __future__ import annotations

from dataclasses import dataclass

from config.citizens import CitizenBlueprint
from config.economy import ITEM_CATALOG, compute_sell_price
from src.domain.economy.models import MerchantRegistry, PlayerWallet


@dataclass(frozen=True)
class TradeRow:
    """Linha somente-leitura exibida na lista de compra ou venda do painel de troca."""

    item_id: str
    name: str
    category: str
    price: int
    quantity: int
    description: str
    can_execute: bool


@dataclass(frozen=True)
class TradeView:
    """Instantaneo imutavel do painel de trocas enviado aos renderizadores."""

    merchant_id: str
    merchant_name: str
    merchant_role: str
    cloak_rgb: tuple[int, int, int]
    mode: str
    player_gold: int
    selected_index: int
    rows: tuple[TradeRow, ...]
    status_message: str


class TradeController:
    """Gerencia abertura, abas Comprar/Vender, selecao e transacoes sem depender de pygame."""

    def __init__(self, wallet: PlayerWallet, merchants: MerchantRegistry) -> None:
        """Inicializa controlador vinculado a carteira do jogador e registro de lojas."""
        self._wallet = wallet
        self._merchants = merchants
        self._merchant: CitizenBlueprint | None = None
        self._mode: str = "BUY"
        self._selected: int = 0
        self._status: str = ""

    @property
    def is_open(self) -> bool:
        """Retorna True enquanto a janela de trocas estiver aberta."""
        return self._merchant is not None

    @property
    def active_merchant_id(self) -> str | None:
        """Retorna npc_id do mercador em negociacao ou None se fechado."""
        return self._merchant.npc_id if self._merchant is not None else None

    def open(self, merchant: CitizenBlueprint) -> bool:
        """Abre negociacao com mercador valido na aba Comprar."""
        if not self._merchants.is_merchant(merchant):
            return False
        self._merchant, self._mode, self._selected = merchant, "BUY", 0
        self._status = f"Negociando com {merchant.name}. Escolha um item."
        return True

    def close(self) -> None:
        """Fecha o painel de trocas limpando selecao e mensagem de status."""
        self._merchant, self._selected, self._status = None, 0, ""

    def toggle_mode(self) -> None:
        """Alterna entre aba de compra ('BUY') e venda ('SELL') resetando cursor."""
        if self._merchant is None:
            return
        self._mode = "SELL" if self._mode == "BUY" else "BUY"
        self._selected = 0
        self._status = "Escolha um item da sua mochila para vender." if self._mode == "SELL" else "Escolha um item do mercador para comprar."

    def move_selection(self, delta: int) -> None:
        """Move o cursor da lista de forma ciclica conforme as linhas visiveis."""
        rows = self._current_rows()
        if not rows:
            self._selected = 0
            return
        self._selected = (self._selected + delta) % len(rows)

    def execute_selected(self) -> bool:
        """Executa compra ou venda do item atualmente selecionado na lista."""
        rows = self._current_rows()
        if self._merchant is None or not rows:
            self._status = "Nenhum item disponivel nesta aba."
            return False
        row = rows[min(self._selected, len(rows) - 1)]
        ok = self._buy_item(row.item_id) if self._mode == "BUY" else self._sell_item(row.item_id)
        self._clamp_selection()
        return ok

    def view(self) -> TradeView | None:
        """Empacota estado atual do comercio em TradeView imutavel para o pintor UI."""
        if self._merchant is None:
            return None
        rows = self._current_rows()
        sel = min(self._selected, len(rows) - 1) if rows else 0
        m = self._merchant
        return TradeView(m.npc_id, m.name, m.role, m.cloak_rgb, self._mode, self._wallet.gold, sel, rows, self._status)

    def _buy_item(self, item_id: str) -> bool:
        """Valida estoque e saldo do jogador e efetiva a compra de 1 unidade."""
        assert self._merchant is not None
        stock = self._merchants.stock_for(self._merchant)
        spec = ITEM_CATALOG[item_id]
        if stock.get(item_id, 0) <= 0:
            self._status = f"{spec.name} esta esgotado neste mercador."
            return False
        if not self._wallet.spend_gold(spec.buy_price):
            self._status = f"Ouro insuficiente! Precisa de {spec.buy_price} ouro."
            return False
        return self._finish_buy(stock, item_id, spec.name, spec.buy_price)

    def _finish_buy(self, stock: dict[str, int], item_id: str, name: str, price: int) -> bool:
        """Atualiza estoque do mercador, adiciona item na mochila e registra mensagem."""
        stock[item_id] -= 1
        self._wallet.add_item(item_id, 1)
        self._status = f"Comprou 1x {name} por {price} ouro!"
        return True

    def _sell_item(self, item_id: str) -> bool:
        """Remove 1 unidade da mochila, credita ouro e adiciona item ao estoque da loja."""
        assert self._merchant is not None
        if not self._wallet.remove_item(item_id, 1):
            self._status = "Voce nao possui mais este item."
            return False
        price = compute_sell_price(item_id)
        self._wallet.add_gold(price)
        stock = self._merchants.stock_for(self._merchant)
        stock[item_id] = stock.get(item_id, 0) + 1
        self._status = f"Vendeu 1x {ITEM_CATALOG[item_id].name} por {price} ouro!"
        return True

    def _current_rows(self) -> tuple[TradeRow, ...]:
        """Monta lista ordenada de TradeRow para a aba ativa (BUY ou SELL)."""
        if self._merchant is None:
            return ()
        if self._mode == "BUY":
            return self._build_buy_rows(self._merchants.stock_for(self._merchant))
        return self._build_sell_rows()

    def _build_buy_rows(self, stock: dict[str, int]) -> tuple[TradeRow, ...]:
        """Gera linhas da aba Comprar com estoque e indicador de saldo suficiente."""
        specs = sorted((ITEM_CATALOG[iid] for iid in stock), key=lambda s: (s.buy_price, s.name))
        return tuple(
            TradeRow(s.item_id, s.name, s.category, s.buy_price, stock[s.item_id], s.description, stock[s.item_id] > 0 and self._wallet.gold >= s.buy_price)
            for s in specs
        )

    def _build_sell_rows(self) -> tuple[TradeRow, ...]:
        """Gera linhas da aba Vender listando todos os itens da mochila do jogador."""
        return tuple(
            TradeRow(s.item_id, s.name, s.category, compute_sell_price(s.item_id), qty, s.description, qty > 0)
            for s, qty in self._wallet.sorted_entries()
        )

    def _clamp_selection(self) -> None:
        """Mantem indice selecionado dentro dos limites apos esgotar ou vender tudo."""
        rows = self._current_rows()
        self._selected = min(self._selected, len(rows) - 1) if rows else 0
