"""Catalogo declarativo dos 30 cidadaos placeholder de Alderwick com personalidades e rotinas."""

from __future__ import annotations

from dataclasses import dataclass

CITIZEN_INTERACT_RADIUS_TILES: float = 1.65
EXPECTED_CITIZEN_COUNT: int = 30

ACTIVITY_LABELS_PT: dict[str, str] = {
    "SLEEP": "Descansando",
    "WAKE_CHORES": "Arrumando a casa",
    "TEND_BAR": "Servindo no balcao",
    "FORGE_WORK": "Martelando na forja",
    "BAKE_BREAD": "Assando paes",
    "TEND_SHOP": "Atendendo clientes",
    "MARKET_SELL": "Vendendo na barraca",
    "GUILD_DUTY": "Coordenando a Guilda",
    "CLOCK_TEND": "Ajustando o campanario",
    "PRAY_ALTAR": "Em oracao no santuario",
    "PATROL_GATE": "De guarda no portao",
    "GUARD_DUTY": "Em turno no posto",
    "WASH_LINEN": "Lavando roupas no canal",
    "PLAY_PLAZA": "Brincando na praca",
    "STROLL_TOWN": "Passeando pela vila",
    "TAVERN_EVENING": "Confraternizando na taverna",
    "TELL_TALES": "Contando historias",
    "PLAY_LUTE": "Tocando alaude",
    "FISH_CANAL": "Pescando no canal",
    "READ_STUDY": "Lendo pergaminhos",
    "SHOP_ERRANDS": "Fazendo compras",
    "REST_BENCH": "Descansando no banco",
    "IDLE": "Observando o movimento",
}

PHASE_GREETINGS_PT: dict[str, str] = {
    "MADRUGADA": "Ainda e madrugada em Alderwick...",
    "MANHA": "Bom dia, viajante! O sino ja tocou a alvorada.",
    "TARDE": "Boa tarde! O sol ilumina bem a Praca do Campanario hoje.",
    "ENTARDECER": "O entardecer pinta os telhados de ambar — logo acendem os lampioes.",
    "NOITE": "Boa noite! Sob a lua crescente a vila fica cheia de sussurros.",
}

# Atividades onde o cidadao permanece dentro do edificio atribuido (home/work/tavern)
INDOOR_ACTIVITIES: frozenset[str] = frozenset({
    "SLEEP", "WAKE_CHORES", "TEND_BAR", "FORGE_WORK", "BAKE_BREAD",
    "TEND_SHOP", "GUILD_DUTY", "CLOCK_TEND", "PRAY_ALTAR", "GUARD_DUTY",
    "TAVERN_EVENING", "READ_STUDY",
})


@dataclass(frozen=True)
class CitizenBlueprint:
    """Ficha declarativa de um cidadao placeholder com rotina, personalidade e falas."""

    npc_id: str
    numeric_id: int
    name: str
    role: str
    personality: str
    archetype: str
    tags: tuple[str, ...]
    work_kind: str | None
    cloak_rgb: tuple[int, int, int]
    shop_kind: str | None
    lines: tuple[str, ...]


CITIZEN_BLUEPRINTS: tuple[CitizenBlueprint, ...] = (
    CitizenBlueprint(
        "cit_01_bram", 1, "Bram", "Taberneiro", "Acolhedor e falastrao", "innkeeper",
        ("innkeeper", "merchant"), "TAVERN_INN", (186, 62, 58), "TAVERN_INN",
        (
            "Bem-vindo a Taverna do Sino Dourado! O caldeirao esta quente e o barril acabou de ser aberto.",
            "Se quiser ouvir os boatos de Alderwick, volte ao entardecer quando os trabalhadores chegam.",
            "Aperte B perto do balcao se quiser comprar hidromel, cerveja ou vender itens da sua mochila!",
        ),
    ),
    CitizenBlueprint(
        "cit_02_durin", 2, "Durin", "Ferreiro", "Ranzinza mas leal", "blacksmith",
        ("merchant",), "BLACKSMITH", (92, 86, 98), "BLACKSMITH",
        (
            "Cuidado com as faiscas! Aco bom precisa de brasa viva e paciencia — nada de pressa.",
            "Reparei tres dobradicas do portao sul esta semana; os guardas batem tudo com forca demais.",
            "Quando precisar reforcar equipamentos ou comprar ferramentas, passe aqui na Ferraria do Martelo.",
        ),
    ),
    CitizenBlueprint(
        "cit_03_marta", 3, "Marta", "Padeira", "Maternal e madrugadora", "baker",
        ("merchant",), "BAKERY", (224, 178, 102), "BAKERY",
        (
            "Acordo antes do galo para acender o forno duplo! O cheiro de pao quente acorda a rua inteira.",
            "O pequeno Teo sempre passa correndo na porta esperando um pedaco de broa de mel.",
            "Se bater a fome durante a exploracao, aperte B para levar paes frescos, broa de mel e tortas!",
        ),
    ),
    CitizenBlueprint(
        "cit_04_sera", 4, "Sera", "Boticaria", "Curiosa e mistica", "shopkeeper",
        ("merchant",), "SHOP", (58, 146, 132), "SHOP",
        (
            "Ervas colhidas na margem do lavadouro rendem elixires bem mais estaveis sob luz lunar.",
            "Catalogo cada frasco com cuidado — uma gota trocada transforma cha calmante em fumaca roxa.",
            "Aperte B para negociar pocoes, oleo de lanterna ou vender ervas que encontrar pelo caminho!",
        ),
    ),
    CitizenBlueprint(
        "cit_05_aldo", 5, "Aldo", "Mercador de Tecidos", "Astuto e persuasivo", "market_vendor",
        ("merchant",), "SHOP", (196, 142, 54), "SHOP",
        (
            "La tingida de carmesim, linho fino, capas contra sereno! Tudo com preco justo na rua comercial.",
            "O movimento na entrada sul cresceu desde que reformaram o calcamento ate a praca.",
            "Um bom mercador sabe a hora exata de abrir a barraca e a hora de brindar na taverna.",
        ),
    ),
    CitizenBlueprint(
        "cit_06_celina", 6, "Celina", "Vendedora de Especiarias", "Animada e dramatica", "market_vendor",
        ("merchant",), "SHOP", (212, 112, 74), "SHOP",
        (
            "Canela do oriente, cravo, sal grosso e pimenta rubra! Sinta o aroma que sobe pelo mercado!",
            "Marta compra metade do meu estoque de anis para os paes de festa da Torre do Campanario.",
            "Nao deixe de explorar os becos do mercado — cada barraca tem uma historia diferente.",
        ),
    ),
    CitizenBlueprint(
        "cit_07_alaric", 7, "Alaric", "Mestre da Guilda", "Solene e estrategista", "guild_officer",
        ("patron", "guard"), "CIVIC_HALL", (134, 44, 68), None,
        (
            "O Salao da Guilda registra contratos, mapas das estradas e qualquer anomalia alem da muralha.",
            "Nossos estandartes trazem a lua crescente em memoria aos fundadores que ergueram o campanario.",
            "Consulte o quadro de avisos quando quiser saber onde a vila precisa de bracos firmes.",
        ),
    ),
    CitizenBlueprint(
        "cit_08_vesper", 8, "Vesper", "Escriva da Guilda", "Metodica e ironica", "guild_officer",
        ("patron",), "CIVIC_HALL", (112, 96, 152), None,
        (
            "Se nao esta assinado em pergaminho e selado com cera, oficialmente nunca aconteceu.",
            "Alaric gosta de discursos solenes, mas sou eu quem mantem o mapa de patrulhas sem atrasos.",
            "As noites aqui no salao ficam bem tranquilas quando a lareira esta acesa.",
        ),
    ),
    CitizenBlueprint(
        "cit_09_horacio", 9, "Horacio", "Relojoeiro-Mor", "Excentrico e preciso", "clockmaker",
        ("patron",), "CLOCK_TOWER", (166, 136, 72), None,
        (
            "Tic-tac, viajante! Cada engrenagem da Torre do Campanario pulsa em compasso com a cidade inteira.",
            "Experimente observar como Alderwick muda das oito da manha ate a meia-noite — tudo e ritmo!",
            "Se a torre atrasar um minuto sequer, o sino descompassa o turno dos guardas e o forno da Marta.",
        ),
    ),
    CitizenBlueprint(
        "cit_10_lyra", 10, "Irma Lyra", "Sacerdotisa da Lua", "Serena e poetica", "cleric",
        ("patron",), "TEMPLE", (204, 198, 224), None,
        (
            "Que a luz serena da lua proteja seus passos por entre as vielas de Alderwick.",
            "A lua nao arde como o fogo das forjas — ela apenas reflete a claridade no silencio da noite.",
            "O Santuario permanece aberto para quem busca calma longe do burburinho do mercado.",
        ),
    ),
    CitizenBlueprint(
        "cit_11_tomas", 11, "Frei Tomas", "Acolito do Santuario", "Devoto e timido", "cleric",
        ("patron",), "TEMPLE", (152, 162, 196), None,
        (
            "A-ah, ola! Acabei de trocar as velas do altar e varrer os degraus de pedra.",
            "Irma Lyra diz que ate o som do lavadouro faz parte da musica da vila.",
            "A tarde costumo caminhar perto da fonte para agradecer pelo dia tranquilo.",
        ),
    ),
    CitizenBlueprint(
        "cit_12_garrick", 12, "Capitao Garrick", "Capitao da Guarda", "Rigido e protetor", "guard_captain",
        ("guard",), "GUARDHOUSE", (56, 98, 168), None,
        (
            "Ordem nas muralhas, paz nas ruas. Esse e o juramento do Posto da Guarda de Alderwick.",
            "Mantemos sentinelas nos quatro portoes em turnos coordenados pelo sino da torre.",
            "Se vir movimentacao suspeita a noite, reporte imediatamente no posto ao lado da praca.",
        ),
    ),
    CitizenBlueprint(
        "cit_13_rian", 13, "Guarda Rian", "Sentinela do Portao Sul", "Vigilante e falante", "guard_south",
        ("guard",), "GATE_POST:0", (66, 122, 194), None,
        (
            "Portao Sul liberado! Siga reto pela rua comercial e a Torre do Campanario se abre a sua frente.",
            "Se preferir um caminho mais sossegado, desvie pela margem do lavadouro logo a esquerda.",
            "Quando meu turno termina, nao dispenso uma caneca quente la no Bram.",
        ),
    ),
    CitizenBlueprint(
        "cit_14_helena", 14, "Guarda Helena", "Sentinela do Portao Norte", "Pragmatica e firme", "guard_north",
        ("guard",), "GATE_POST:1", (62, 114, 184), None,
        (
            "O vento do norte e gelado de madrugada, mas daqui enxergo toda a colina alem dos muros.",
            "Mantenho meu escudo sempre polido — Durin faz um trabalho excelente nas fivelas.",
            "Viajantes sao bem-vindos, desde que respeitem o toque dos lampioes.",
        ),
    ),
    CitizenBlueprint(
        "cit_15_dax", 15, "Guarda Dax", "Patrulheiro Leste", "Bem-humorado", "guard_east",
        ("guard",), "GATE_POST:2", (74, 134, 204), None,
        (
            "Turno no portao leste e o melhor: o cheiro da padaria chega ate aqui com a brisa!",
            "Garrick acha que eu converso demais na ronda, mas conhecer os vizinhos evita problemas.",
            "Mais tarde me encontra perto da taverna — ate guarda precisa esticar as pernas.",
        ),
    ),
    CitizenBlueprint(
        "cit_16_mira", 16, "Guarda Mira", "Patrulheira Oeste", "Observadora e calma", "guard_west",
        ("guard",), "GATE_POST:3", (58, 108, 176), None,
        (
            "A margem oeste perto do lavadouro e tranquila, mas escorregadia quando cai sereno.",
            "Costumo conferir as pontes e os cais antes de encerrar minha ronda da tarde.",
            "Cada lanterna acesa na muralha ajuda a afastar sombras indesejadas.",
        ),
    ),
    CitizenBlueprint(
        "cit_17_teo", 17, "Teo", "Garoto Mensageiro", "Hiperativo e curioso", "child",
        ("child",), None, (104, 198, 112), None,
        (
            "Ei! Voce viu a torre la no meio?! Eu corro do portao sul ate a fonte em menos de um minuto!",
            "Entrego bilhetes da Dona Beatriz pro mercado e ganho broa quentinha da Marta!",
            "Quando eu crescer quero ser explorador da Guilda — ou talvez relojoeiro igual ao Seu Horacio!",
        ),
    ),
    CitizenBlueprint(
        "cit_18_lina", 18, "Lina", "Menina das Flores", "Sonhadora e gentil", "child",
        ("child",), None, (226, 134, 176), None,
        (
            "Olha como a agua da fonte brilha! Quando escurece, parece que caem estrelinhas na praca.",
            "Gosto de ficar perto do lavadouro ouvindo a Clara cantar enquanto dobra os lencois.",
            "Minha mae diz que preciso estar em casa antes da noite cair.",
        ),
    ),
    CitizenBlueprint(
        "cit_19_beto", 19, "Beto", "Aprendiz de Ferreiro", "Esforcado e desastrado", "apprentice",
        ("patron",), "BLACKSMITH", (138, 106, 84), None,
        (
            "Mestre Durin me deixou cuidar do fole hoje! So derrubei o balde de agua uma vez... ou duas.",
            "Meus bracos doem no fim da tarde, mas ja consigo forjar pregos retinhos!",
            "Um dia vou forjar uma lamina digna dos cacadores da Guilda.",
        ),
    ),
    CitizenBlueprint(
        "cit_20_beatriz", 20, "Dona Beatriz", "Lavadeira-Chefe", "Simpatica e bem informada", "laundress",
        ("patron",), None, (102, 168, 196), None,
        (
            "Agua corrente, sabao de cinzas e braco forte! Nenhuma mancha resiste ao lavadouro de Alderwick.",
            "Quem passa pelo atalho do canal sempre conta novidades antes mesmo da praca ficar sabendo.",
            "Se suas botas pegaram lama da estrada, aproveite as pedras do canal para limpar.",
        ),
    ),
    CitizenBlueprint(
        "cit_21_clara", 21, "Clara", "Lavadeira", "Alegre e cantadeira", "laundress",
        ("patron",), None, (124, 186, 206), None,
        (
            "Lavar lencois ouvindo o som da agua da paz no coracao, nao acha?",
            "Quando o sol baixa, recolhemos os cestos de vime e seguimos pelas escadinhas de pedra.",
            "Adoro quando o Gideon toca alaude na praca no fim da tarde!",
        ),
    ),
    CitizenBlueprint(
        "cit_22_corvo", 22, "Velho Corvo", "Contador de Historias", "Misterioso e nostalgico", "elder",
        ("patron",), None, (98, 92, 114), None,
        (
            "Hmph... ja vi cinquenta invernos passarem sob os arcos deste campanario, jovem viajante.",
            "Dizem que cada casa de Alderwick guarda um segredo nas vigas de carvalho.",
            "Se quiser ouvir lendas antigas, puxe uma cadeira perto da lareira da taverna a noite.",
        ),
    ),
    CitizenBlueprint(
        "cit_23_gideon", 23, "Gideon", "Bardo Errante", "Teatral e romantico", "bard",
        ("patron",), "TAVERN_INN", (174, 88, 164), None,
        (
            "Ah, uma alma nova em Alderwick! Permita-me afinar meu alaude para celebrar sua chegada!",
            "De dia recolho inspiracao nos bancos da praca; de noite minha voz enche a Taverna do Sino Dourado.",
            "Toda boa balada comeca num portao de pedra e termina ao calor de uma lareira.",
        ),
    ),
    CitizenBlueprint(
        "cit_24_otto", 24, "Otto", "Lenhador", "Calado e robusto", "laborer",
        ("patron",), None, (118, 92, 62), None,
        (
            "Carvalho seco pro inverno. E isso que mantem as lareiras acesas.",
            "Deixo pilhas de lenha pros fundos das casas e carrego carvao pro Durin na ferraria.",
            "Fim de tarde e hora de caneca cheia e pouca conversa.",
        ),
    ),
    CitizenBlueprint(
        "cit_25_freya", 25, "Freya", "Cacadora da Guilda", "Confiante e direta", "hunter",
        ("patron", "guard"), "CIVIC_HALL", (72, 126, 86), None,
        (
            "As trilhas alem do portao leste andam agitadas esta semana — bom manter a lamina afiada.",
            "Alaric me passou um contrato de escolta, mas primeiro vou revisar o mapa no Salao da Guilda.",
            "Se voce aguenta andar a noite toda sem piscar, talvez sirva para uma expedicao.",
        ),
    ),
    CitizenBlueprint(
        "cit_26_nilo", 26, "Nilo", "Pescador do Canal", "Paciente e filosofico", "angler",
        ("patron",), None, (78, 138, 152), None,
        (
            "O segredo da pesca e igual ao da vida: nao puxar a linha antes da agua responder.",
            "Pego trutas frescas perto do cais de madeira e levo metade direto pro caldeirao do Bram.",
            "O reflexo dos lampioes no canal ao entardecer e a vista mais bonita de Alderwick.",
        ),
    ),
    CitizenBlueprint(
        "cit_27_ines", 27, "Ines", "Costureira", "Perfeccionista e gentil", "artisan",
        ("merchant", "patron"), "SHOP", (192, 108, 138), None,
        (
            "Ponto firme, bainha reta! Fiz os novos estandartes carmesim do Salao da Guilda a mao.",
            "Aldo sempre tenta apressar minhas entregas, mas costura boa leva tempo.",
            "Reparei que sua capa verde esta bem gasta de estrada — precisa de um remendo caprichado!",
        ),
    ),
    CitizenBlueprint(
        "cit_28_rolf", 28, "Rolf", "Tanoeiro", "Barulhento e risonho", "laborer",
        ("patron",), None, (158, 114, 68), None,
        (
            "Ha-ha! Sem meus barris de carvalho, a taverna do Bram secava antes do anoitecer!",
            "Durin faz os aros de ferro, eu ajusto as aduelas de madeira — parceria antiga.",
            "Se ouvir marteladas perto do mercado, nao e briga, sou so eu fechando tonel novo!",
        ),
    ),
    CitizenBlueprint(
        "cit_29_elias", 29, "Mestre Elias", "Erudito Aposentado", "Sabio e distraido", "scholar",
        ("patron",), "CLOCK_TOWER", (108, 128, 168), None,
        (
            "Onde deixei meus oculos?... Ah, estao no bolso! Muito prazer, jovem curioso.",
            "Estudo a arquitetura de Alderwick: repare como a rua comercial enquadra a torre desde o portao.",
            "Horacio me deixa consultar os almanaques antigos la dentro da Torre do Campanario.",
        ),
    ),
    CitizenBlueprint(
        "cit_30_nora", 30, "Nora", "Estudante de Alquimia", "Empolgada e distraida", "shop_helper",
        ("patron", "merchant"), "SHOP", (142, 112, 188), None,
        (
            "Mestra Sera disse que hoje posso destilar essencia de lavanda sem supervisao — que emocao!",
            "Anotar cada reagente na escrivaninha evita que o emporio ganhe cheiro de enxofre de novo.",
            "Voce sabia que as janelas da vila acendem em sequencia quando o sol se poe? Incrivel!",
        ),
    ),
)
