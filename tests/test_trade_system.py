"""Testes unitarios e GPU para o sistema de trocas (compra, venda, ouro e estoque)."""

from __future__ import annotations

import pathlib

import pygame

from config.citizens import CITIZEN_BLUEPRINTS
from config.city import BuildingKind
from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.economy import ITEM_CATALOG, PLAYER_STARTING_GOLD, compute_sell_price
from config.world import TILE_SIZE
from src.domain.economy import MerchantRegistry, PlayerWallet, TradeController
from src.domain.npc.citizens import CitizenPopulation
from src.domain.npc.manager import load_interaction_rules
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.interior_gen import generate_interior
from src.domain.world.loader import load_city
from src.domain.world.transition import compute_interior_ambient, compute_interior_camera
from src.rendering.city.gl_renderer import ModernGLCityRenderer
from src.rendering.city.protocol import CityViewState, ViewerDebugFlags
from src.rendering.display import PygameWindowBackend
from tests.unit_support import make_load_tests

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
VILLAGE_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test" / "village_v3.json"
VILLAGE_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test" / "poi.json"
RULES_PATH: pathlib.Path = ROOT_DIR / "data" / "interaction_rules.json"


def _bp(npc_id: str):
    return next(bp for bp in CITIZEN_BLUEPRINTS if bp.npc_id == npc_id)


def test_buy_and_sell_roundtrip_updates_gold_inventory_and_merchant_stock() -> None:
    """Confirma compra, venda (60%), atualizacao de estoque e bloqueio de nao-mercadores."""
    wallet = PlayerWallet(starting_gold=50, starting_items=(("erva_canal", 2),))
    merchants = MerchantRegistry()
    ctrl = TradeController(wallet, merchants)

    # Guarda Rian nao e mercador
    assert ctrl.open(_bp("cit_13_rian")) is False
    assert ctrl.is_open is False

    # Abre negociacao com Bram na taverna e compra o primeiro item (Cerveja = 6g)
    bram = _bp("cit_01_bram")
    assert ctrl.open(bram) is True
    v0 = ctrl.view()
    assert v0 is not None and v0.mode == "BUY" and len(v0.rows) == 4
    first_item = v0.rows[0]
    before_stock = first_item.quantity
    assert ctrl.execute_selected() is True
    assert wallet.gold == 50 - first_item.price
    assert wallet.quantity_of(first_item.item_id) == 1
    assert merchants.stock_for(bram)[first_item.item_id] == before_stock - 1

    # Alterna para VENDER e vende Erva do Lavadouro
    ctrl.toggle_mode()
    v_sell = ctrl.view()
    assert v_sell is not None and v_sell.mode == "SELL"
    erva_idx = next(i for i, r in enumerate(v_sell.rows) if r.item_id == "erva_canal")
    for _ in range(erva_idx):
        ctrl.move_selection(1)
    gold_before_sell = wallet.gold
    assert ctrl.execute_selected() is True
    assert wallet.gold == gold_before_sell + compute_sell_price("erva_canal")
    assert wallet.quantity_of("erva_canal") == 1
    assert merchants.stock_for(bram)["erva_canal"] == 1
    ctrl.close()
    assert ctrl.is_open is False


def test_insufficient_gold_and_out_of_stock_are_safely_rejected() -> None:
    """Garante recusa limpa sem ouro negativo quando saldo acaba ou estoque zera."""
    wallet = PlayerWallet(starting_gold=10, starting_items=())
    merchants = MerchantRegistry()
    ctrl = TradeController(wallet, merchants)
    durin = _bp("cit_02_durin")

    assert ctrl.open(durin) is True
    # Espada/ferramentas de Durin custam >= 14g -> saldo 10g deve ser recusado
    assert ctrl.execute_selected() is False
    assert wallet.gold == 10
    v = ctrl.view()
    assert v is not None and "insuficiente" in v.status_message.lower()

    # Com saldo alto, compra todo estoque do item mais barato e valida esgotamento
    wallet.add_gold(500)
    cheap_id = v.rows[0].item_id
    qty = merchants.stock_for(durin)[cheap_id]
    for _ in range(qty):
        assert ctrl.execute_selected() is True
    assert merchants.stock_for(durin)[cheap_id] == 0
    assert ctrl.execute_selected() is False
    assert "esgotado" in ctrl.view().status_message.lower()  # type: ignore[union-attr]
    assert wallet.quantity_of(cheap_id) == qty
    assert ITEM_CATALOG[cheap_id].buy_price > 0
    assert PLAYER_STARTING_GOLD > 0


def test_gpu_renders_trade_panel_overlay_without_gl_errors() -> None:
    """Renderiza painel de trocas real sobre o interior da Taverna sem erros OpenGL."""
    pygame.init()
    backend = PygameWindowBackend("Trade GPU Test", (LOGICAL_WIDTH, LOGICAL_HEIGHT), hidden=True)
    try:
        city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
        rules = load_interaction_rules(RULES_PATH)
        renderer = ModernGLCityRenderer(backend.context, city, (LOGICAL_WIDTH, LOGICAL_HEIGHT), TILE_SIZE)
        clock = GameClock(start_minute=480.0)
        pop = CitizenPopulation(city, rules, city.params.seed, clock)
        tavern = next(b for b in city.buildings if b.kind == BuildingKind.TAVERN_INN)
        room = generate_interior(tavern, city.params.seed, 0)
        wallet, merchants = PlayerWallet(), MerchantRegistry()
        ctrl = TradeController(wallet, merchants)
        ctrl.open(_bp("cit_01_bram"))
        px, py = (room.interact_tile[0] + 0.5) * TILE_SIZE, (room.interact_tile[1] + 0.5) * TILE_SIZE
        cam_x, cam_y = compute_interior_camera(px, py, LOGICAL_WIDTH, LOGICAL_HEIGHT, room.width * TILE_SIZE, room.height * TILE_SIZE)
        st = CityViewState(
            px, py, 24.0, cam_x, cam_y, clock, compute_interior_ambient(room, clock), celestial_at(clock),
            room.lights[:16], pop.states, (), 60.0, False, 1.0, ViewerDebugFlags(show_hud=True, zoom_index=0),
            None, room, 0.0, "", pop.visible_in_interior(room), None, ctrl.view(), wallet.gold,
        )
        renderer.render(st)
        assert backend.context.error == "GL_NO_ERROR"
        renderer.release()
    finally:
        backend.destroy()
        pygame.quit()


load_tests = make_load_tests(globals())
