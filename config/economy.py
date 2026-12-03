"""Catalogo de itens, precos e estoques dos mercadores de Alderwick."""

from __future__ import annotations

from dataclasses import dataclass

PLAYER_STARTING_GOLD: int = 85
SELL_PRICE_RATIO_NUM: int = 6
SELL_PRICE_RATIO_DEN: int = 10


@dataclass(frozen=True)
class ItemSpec:
    """Definicao imutavel de um item comercializavel na vila."""

    item_id: str
    name: str
    category: str
    buy_price: int
    description: str


ITEM_CATALOG: dict[str, ItemSpec] = {
    "hidromel": ItemSpec("hidromel", "Hidromel do Sino", "Bebida", 8, "Bebida dourada de mel servida gelada na taverna."),
    "ensopado": ItemSpec("ensopado", "Ensopado Quente", "Comida", 10, "Caldo fumegante de legumes e carne do caldeirao do Bram."),
    "cerveja": ItemSpec("cerveja", "Cerveja de Carvalho", "Bebida", 6, "Cerveja artesanal tirada direto do barril."),
    "queijo": ItemSpec("queijo", "Queijo Curado", "Comida", 9, "Peca de queijo maturacao lenta das fazendas vizinhas."),
    "espada_curta": ItemSpec("espada_curta", "Espada Curta de Aco", "Arma", 45, "Lamina equilibrada temperada na Ferraria do Martelo."),
    "martelo_forja": ItemSpec("martelo_forja", "Martelo de Forja", "Ferramenta", 28, "Ferramenta resistente forjada por Mestre Durin."),
    "adaga_polida": ItemSpec("adaga_polida", "Adaga Polida", "Arma", 22, "Lamina leve e afiada ideal para trilhas."),
    "escudo_ferro": ItemSpec("escudo_ferro", "Escudo Reforcado", "Armadura", 38, "Madeira de carvalho com aros de ferro batido."),
    "kit_reparo": ItemSpec("kit_reparo", "Kit de Reparo", "Ferramenta", 14, "Pedra de amolar, oleo e rebites para equipamentos."),
    "pao_forno": ItemSpec("pao_forno", "Pao Quente do Forno", "Comida", 5, "Casca crocante e miolo macio saindo da padaria."),
    "broa_mel": ItemSpec("broa_mel", "Broa de Mel", "Comida", 7, "Receita tradicional da Marta, favorita das criancas."),
    "torta_maca": ItemSpec("torta_maca", "Torta de Maca", "Comida", 12, "Torta doce polvilhada com canela aromatica."),
    "pocao_ervas": ItemSpec("pocao_ervas", "Pocao de Ervas", "Pocao", 18, "Tonico restaurador preparado com folhas do lavadouro."),
    "elixir_lunar": ItemSpec("elixir_lunar", "Elixir Lunar", "Pocao", 32, "Frasco raro destilado sob a luz da lua crescente."),
    "oleo_lanterna": ItemSpec("oleo_lanterna", "Oleo de Lanterna", "Recurso", 10, "Combustivel limpo para manter tochas e lampioes acesos."),
    "erva_canal": ItemSpec("erva_canal", "Erva do Lavadouro", "Recurso", 6, "Planta aromatica muito procurada por boticarios."),
    "capa_linho": ItemSpec("capa_linho", "Capa de Linho Fino", "Tecido", 30, "Tecido leve que protege contra o sereno da noite."),
    "canela_oriente": ItemSpec("canela_oriente", "Canela do Oriente", "Especiaria", 15, "Tempero raro trazido pelas caravanas do sul."),
    "sal_especiarias": ItemSpec("sal_especiarias", "Sal Grosso e Cravo", "Especiaria", 9, "Mistura aromatica usada em carnes e conservas."),
    "reliquia_antiga": ItemSpec("reliquia_antiga", "Medalhao Antigo", "Tesouro", 25, "Peca de bronze gravada; mercadores pagam bem por ela."),
}

PLAYER_STARTING_ITEMS: tuple[tuple[str, int], ...] = (
    ("erva_canal", 2),
    ("pao_forno", 1),
    ("reliquia_antiga", 1),
)

MERCHANT_STOCK_BY_NPC: dict[str, tuple[tuple[str, int], ...]] = {
    "cit_01_bram": (("hidromel", 8), ("ensopado", 5), ("cerveja", 10), ("queijo", 6)),
    "cit_02_durin": (("espada_curta", 2), ("adaga_polida", 3), ("escudo_ferro", 2), ("martelo_forja", 3), ("kit_reparo", 6)),
    "cit_03_marta": (("pao_forno", 10), ("broa_mel", 8), ("torta_maca", 4)),
    "cit_04_sera": (("pocao_ervas", 6), ("elixir_lunar", 3), ("oleo_lanterna", 8), ("erva_canal", 5)),
    "cit_05_aldo": (("capa_linho", 3), ("kit_reparo", 4), ("oleo_lanterna", 5)),
    "cit_06_celina": (("canela_oriente", 5), ("sal_especiarias", 8), ("erva_canal", 4)),
    "cit_27_ines": (("capa_linho", 4), ("kit_reparo", 5)),
    "cit_30_nora": (("pocao_ervas", 4), ("erva_canal", 6), ("oleo_lanterna", 5)),
}

MERCHANT_STOCK_BY_SHOP_KIND: dict[str, tuple[tuple[str, int], ...]] = {
    "TAVERN_INN": MERCHANT_STOCK_BY_NPC["cit_01_bram"],
    "BLACKSMITH": MERCHANT_STOCK_BY_NPC["cit_02_durin"],
    "BAKERY": MERCHANT_STOCK_BY_NPC["cit_03_marta"],
    "SHOP": MERCHANT_STOCK_BY_NPC["cit_04_sera"],
}


def compute_sell_price(item_id: str) -> int:
    """Calcula valor inteiro de venda ao mercador (60% do preco base, minimo 1)."""
    spec = ITEM_CATALOG[item_id]
    return max(1, (spec.buy_price * SELL_PRICE_RATIO_NUM) // SELL_PRICE_RATIO_DEN)
