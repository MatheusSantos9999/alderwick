"""Modelos puros de carteira do jogador, mochila e estoques de mercadores."""

from __future__ import annotations

from config.citizens import CitizenBlueprint
from config.economy import (
    ITEM_CATALOG,
    MERCHANT_STOCK_BY_NPC,
    MERCHANT_STOCK_BY_SHOP_KIND,
    PLAYER_STARTING_GOLD,
    PLAYER_STARTING_ITEMS,
    ItemSpec,
)


class PlayerWallet:
    """Mantem moedas de ouro e mochila de itens do jogador sem dependencia grafica."""

    def __init__(
        self,
        starting_gold: int = PLAYER_STARTING_GOLD,
        starting_items: tuple[tuple[str, int], ...] = PLAYER_STARTING_ITEMS,
    ) -> None:
        """Inicializa ouro inicial e itens basicos da mochila do viajante."""
        self._gold: int = max(0, int(starting_gold))
        self._items: dict[str, int] = {iid: qty for iid, qty in starting_items if qty > 0 and iid in ITEM_CATALOG}

    @property
    def gold(self) -> int:
        """Retorna saldo atual de moedas de ouro do jogador."""
        return self._gold

    def add_gold(self, amount: int) -> None:
        """Soma moedas de ouro ao saldo do jogador."""
        self._gold = max(0, self._gold + int(amount))

    def spend_gold(self, amount: int) -> bool:
        """Desconta moedas se houver saldo suficiente, retornando True em caso de sucesso."""
        if amount < 0 or self._gold < amount:
            return False
        self._gold -= amount
        return True

    def quantity_of(self, item_id: str) -> int:
        """Retorna quantidade atual de um item na mochila do jogador."""
        return self._items.get(item_id, 0)

    def add_item(self, item_id: str, qty: int = 1) -> None:
        """Adiciona unidades de um item valido a mochila do jogador."""
        if qty > 0 and item_id in ITEM_CATALOG:
            self._items[item_id] = self._items.get(item_id, 0) + qty

    def remove_item(self, item_id: str, qty: int = 1) -> bool:
        """Remove unidades de um item se disponivel, limpando chave ao zerar."""
        cur = self._items.get(item_id, 0)
        if qty <= 0 or cur < qty:
            return False
        if cur == qty:
            del self._items[item_id]
        else:
            self._items[item_id] = cur - qty
        return True

    def sorted_entries(self) -> tuple[tuple[ItemSpec, int], ...]:
        """Lista pares (ItemSpec, quantidade) ordenados alfabeticamente pelo nome."""
        pairs = [(ITEM_CATALOG[iid], qty) for iid, qty in self._items.items() if qty > 0]
        return tuple(sorted(pairs, key=lambda pair: pair[0].name))


class MerchantRegistry:
    """Mantem estoques persistentes por mercador durante a sessao de jogo."""

    def __init__(self) -> None:
        """Inicializa cache de estoques por npc_id sob demanda."""
        self._stocks: dict[str, dict[str, int]] = {}

    def is_merchant(self, profile: CitizenBlueprint) -> bool:
        """Retorna True se o cidadao possuir estoque de troca ou papel comercial."""
        return "merchant" in profile.tags or profile.npc_id in MERCHANT_STOCK_BY_NPC or profile.shop_kind is not None

    def stock_for(self, profile: CitizenBlueprint) -> dict[str, int]:
        """Retorna dicionario mutavel item_id -> quantidade para o mercador informado."""
        hit = self._stocks.get(profile.npc_id)
        if hit is not None:
            return hit
        seed_rows = MERCHANT_STOCK_BY_NPC.get(profile.npc_id) or MERCHANT_STOCK_BY_SHOP_KIND.get(profile.shop_kind or "", ())
        built = {iid: qty for iid, qty in seed_rows if iid in ITEM_CATALOG and qty > 0}
        self._stocks[profile.npc_id] = built
        return built
