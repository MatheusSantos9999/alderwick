# Alderwick — Alpha Build v1.0.0 (Build de Teste)

> [!WARNING]
> **Status atual — `Alpha Build v1.0.0` (Build de Teste — NÃO é a versão final do jogo):**
> Esta é uma **build de teste em desenvolvimento ativo (`alpha-build-v1.0.0`)** destinada a validar a micro-engine 2D, o urbanismo procedural, a iluminação HDR em GPU, os interiores semânticos e as rotinas/diálogos dos moradores.
> **O que ainda é temporário ou está em construção:** os personagens (jogador e os 30 cidadãos) ainda usam **silhuetas placeholder proporcionais** (sem spritesheets animados finais), os diálogos são **personalidades temporárias** para testar rotinas e interações, e ainda faltam o sistema de compras/inventário (próxima etapa), áudio/trilha sonora, combate, missões e save/load.

---

## O que o projeto pretende ser

**Alderwick** será um RPG 2D *top-down* em perspectiva oblíqua 3/4 com estética **Hi-Bit 2D** (resolução lógica `960×540`, tiles `64×64`, portas `96×144`), ambientado em uma vila medieval construída ao redor da **Praça do Campanário (*Belfry Square*)** e de sua Torre do Relógio — inspirada na estrutura cíclica de cidade viva de *Majora's Mask* (Clock Town) e na leitura arquitetônica de *A Link to the Past*, com lore, mapa, código e assets originais.

---

## O que já funciona nesta Alpha Build v1.0.0

- **Cidade exterior renderizada com arte Hi-Bit 2D real (15 folhas + 10 máscaras emissivas validadas):**
  - Chão, calçamento medieval, água animada com costuras verticais limpas, fachadas Tudor, telhados de terracota/ardósia, Torre do Campanário, portas animadas por proximidade, placas coerentes por estabelecimento, lampiões, braseiros, fontes, bancos, árvores, cais e lavadouro.
  - Travamento em pixel lógico inteiro (`snap_camera_px`) compartilhado entre chunks, portas, placas e shader — **zero tremor relativo** ao caminhar.
  - Escala visual do viajante (`30×56 px`, ancorado pelos pés) desacoplada do raio físico de colisão (`24 px`) e da grade `64×64`.
- **Dois mapas exploráveis preservados lado a lado:**
  - `assets/maps/city_v1.json` (mapa determinístico original com *golden hash* `SHA-256` preservado).
  - `assets/maps/village_test/village_v3.json` (`--village-test`): protótipo urbano orientado a percurso (*Portão Sul → Rua Comercial → Praça do Campanário → Mercado*, com rota alternativa pelo *Lavadouro*), contorno habitável irregular dentro de `128×128`, rede viária traçada antes da divisão de lotes e BSP residual nos quarteirões.
- **Interiores semânticos procedurais + entrada/saída com fade suave:**
  - Todos os **9 tipos de edifícios** (`HOUSE`, `TAVERN_INN`, `BLACKSMITH`, `CIVIC_HALL`, `SHOP`, `BAKERY`, `TEMPLE`, `GUARDHOUSE`, `CLOCK_TOWER`) geram interiores determinísticos com **allowlist semântica estrita** (residências nunca recebem balcão de taverna, bigorna, estandarte de guilda ou chão de terra; ferrarias usam apenas laje de pedra e forjas) e validação automática de alcançabilidade BFS.
  - Entrada por qualquer porta com **`E`** (banner dourado `[E] Entrar`), transição por fade preto em tempo real e saída pelo tapete vermelho ou tecla **`E`**, devolvendo o jogador exatamente à soleira exterior.
- **Motor de iluminação e sombras 2D HDR na GPU (OpenGL 3.30 Core via ModernGL):**
  - Buffer de iluminação **`RGBA16F` (HDR)** preservando intensidades acima de `1.0` até a composição sem reescalar o albedo.
  - **JFA 2D SDF + Sphere-Tracing** tanto na cidade exterior quanto **re-baked dinamicamente para cada interior** (paredes e pilares internos projetam sombras suaves reais de lareiras, forjas, caldeirões, velas e tocha).
  - Sombras direcionais contínuas de **Sol e Lua** via *Heightfield Directional Raymarching* + *Skew Projection* em máscara única (desligadas automaticamente dentro de interiores).
  - Escala de luz configurável (`100% / 75% / 50%`), modo de janela/escala (*Inteira* / *Ajustar*), VSync via SDL2, confirmação de 10 s com rollback automático e fallback `--cpu-renderer`.
- **30 cidadãos placeholder com personalidades, rotinas 24 h e diálogos interativos (`E`):**
  - 30 moradores nomeados (Bram, Durin, Marta, Sera, Aldo, Celina, Alaric, Vesper, Horácio, Irmã Lyra, Capitão Garrick, sentinelas dos 4 portões, crianças, lavadeiras, bardo, pescador, etc.) com rotinas sincronizadas **Cidade ↔ Interiores** nas 5 fases do dia (`MADRUGADA`, `MANHA`, `TARDE`, `ENTARDECER`, `NOITE`).
  - Espalhamento automático sem empilhamento na rua e dentro dos edifícios (ex.: Bram atrás do balcão da Taverna, Durin ao lado da bigorna e ~12 clientes reunidos na Taverna ao entardecer).
  - Caixa de diálogo contextual (reage ao horário, atividade atual e estado de sono), retrato colorido, paginação (`E`/`Espaço`) e fechamento limpo (`ESC`).
- **Engenharia verificada:** auditoria estática AST automatizada (`100` arquivos / `1023` funções, `<= 10` linhas por função, zero ciclos, domínio puro) e **`103` testes automatizados** passando em `pytest` (incluindo testes reais OpenGL 3.30).

---

### Capturas reais da Alpha Build v1.0.0 (OpenGL 3.30, 1× zoom)

| Chegada à Praça do Campanário (Vila v3, `1×`) | Diálogo com Guarda Rian no Portão Sul (`08:00`) |
| :---: | :---: |
| ![Chegada a Praca do Campanario](assets/maps/village_test/captures/03_chegada_torre_1x.png) | ![Dialogo com Guarda Rian](assets/maps/village_test/npc_captures/01_exterior_guard_rian_dialogue.png) |

| Ferraria do Martelo — Durin ao lado da bigorna (HDR) | Taverna do Sino Dourado (`19:00`, 12 cidadãos + JFA-SDF) |
| :---: | :---: |
| ![Ferraria com Durin](assets/maps/village_test/npc_captures/03_blacksmith_durin_dialogue.png) | ![Taverna a noite com Bram e clientes](assets/maps/village_test/npc_captures/04_tavern_evening_crowd_bram.png) |

| Residência (allowlist doméstica) | Salão da Guilda (sombras reais nos pilares) |
| :---: | :---: |
| ![Interior de Residencia](assets/maps/village_test/interior_captures/01_house.png) | ![Salao da Guilda](assets/maps/village_test/interior_captures/04_civic_hall.png) |

---

## Fluxo do Código e Arquitetura

O projeto mantém **separação estrita de camadas**: `src/domain/` e `src/core/` são 100% Python puro (zero `pygame` e zero `moderngl`), garantindo que geração de mapa, interiores, física de colisão, ciclo dia/noite, rotinas de NPCs e diálogos sejam testáveis de forma determinística e desacoplada do renderer.

```mermaid
flowchart TD
    subgraph OFFLINE["Ferramentas Off-line (tools/)"]
        GEN["generate_city.py / generate_village_test.py<br/>Contorno · Rede Viaria · BSP · POIs"]
        VAL["validators.py / village_validator.py<br/>Alcancabilidade BFS · Muralha · Percurso"]
        MAPS[("assets/maps/<br/>city_v1.json · village_test/village_v3.json")]
        GEN --> VAL --> MAPS
    end

    subgraph RUNTIME["Runtime Interativo (main.py -> CityExplorerApp)"]
        LOAD["loader.py<br/>Carrega cidade versionada"]
        SESSION["WorldSceneSession<br/>Cidade <-> Interiores · Fade · Colisao"]
        DOMAIN["Dominio Puro (src/domain/)<br/>GameClock · ambient_at · celestial_at<br/>CitizenPopulation (30 NPCs) · DialogueController"]
        VIEW["CityViewState<br/>(snapshot imutavel por quadro)"]
        PAINTER["CitySurfacePainter + InteriorSurfacePainter<br/>Atlas Hi-Bit 2D · Y-Sorting · Caixa de Dialogo"]
        GPU["ModernGLCityRenderer (OpenGL 3.30)<br/>HDR RGBA16F · JFA 2D SDF (cidade & sala)<br/>Heightfield Sol/Lua · Fade · Viewport"]
        DISP["DisplayManager + OptionsMenu (ESC)<br/>Resolucao · Escala · VSync · Rollback 10s"]

        MAPS --> LOAD --> SESSION
        SESSION --> DOMAIN --> VIEW --> PAINTER --> GPU
        DISP <--> SESSION
        DISP --> GPU
    end
```

### Mapa de diretórios

| Pasta / Arquivo | Responsabilidade |
| :--- | :--- |
| `main.py` | Ponto de entrada: abre a cidade (`--village-test` para o protótipo urbano v3, `--demo-npcs`, `--cpu-renderer`, `--lighting-sandbox`). |
| `config/` | Constantes travadas: resolução, mundo `64×64`, catálogo de assets (`assets.py`), allowlist de interiores (`interiors.py`), ficha dos 30 cidadãos (`citizens.py`), iluminação, astronomia e perfis de qualidade. |
| `src/core/` | Núcleo reutilizável: `GameLoop` desacoplado de FPS, `EventBus`, `SettingsStore`, `DeterministicRNG` (SplitMix64 + Lemire) e JSON canônico. |
| `src/domain/world/` | Gerador clássico (`macro_gen`, `district_gen`) e gerador Vila v3 (`village_contour`, `village_network`, `village_districts`, `village_gen`, `village_validator`), interiores semânticos (`interior_gen`, `interior_layouts`, `interior_explorer`), `SceneFadeTransition`, `WorldSceneSession` e heightmap. |
| `src/domain/time/` | `GameClock`, interpolação circular `ambient_at()` e modelo solar/lunar `celestial_at()`. |
| `src/domain/npc/` | Framework vazio-seguro (`NPCManager`, `ScheduleResolver`, `SocialSystem`), população dos 30 cidadãos sincronizados cidade↔interior (`citizens.py`, `citizen_schedules.py`) e controlador de diálogo (`dialogue.py`). |
| `src/rendering/city/` | `CityAssetAtlas`, `CityChunkCache`, `CityDetailPainter`, `InteriorSurfacePainter`, `DialoguePainter`, `CitySdfBaker` (JFA dinâmico), `ModernGLCityRenderer` (HDR `RGBA16F`), `PygameCityRenderer` e `CityExplorerApp`. |
| `src/rendering/display/` | `PygameWindowBackend` (OpenGL 3.30 Core), `SdlSwapControl`, cálculo de viewport/letterbox e `DisplayManager` (rollback 10 s + recarga GPU segura). |
| `assets/shaders/` | Shaders GLSL 3.30 Core: `jfa_seed`, `jfa_step`, `jfa_to_sdf`, `city_lit`, `city_composite` (HDR + emissivo + fade), `shadow_1d`, `light_accum`, `composite`, `upscale`, `quad`. |
| `assets/maps/` | `city_v1.json` (preservado) e `village_test/village_v3.json` + capturas de inspeção. |
| `tools/` | Geradores off-line, simulador determinístico 24 h, pipeline de validação de spritesheets e auditor AST (`audit_code.py`). |
| `tests/` | **103 testes automatizados** (`pytest`) cobrindo determinismo, regressões de tempo/vídeo, coerência visual, Vila v3 + HDR, interiores semânticos, 30 cidadãos/diálogos e passes reais OpenGL 3.30. |

---

## Como Executar a Build de Teste

### Requisitos
- Python 3.12+ (testado em Python `3.15.1` no Windows com OpenGL 3.30 Core)
- Dependências em `requirements.txt` (`pygame-ce==2.5.8`, `moderngl==5.13.0`, `numpy==2.5.5`, `Pillow==13.0.0`, `pytest==8.3.5`)

### Instalação
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Modos de execução
```powershell
# Recomendado nesta build: Vila v3 (percurso urbano, interiores semanticos e 30 cidadaos)
.\.venv\Scripts\python.exe main.py --village-test

# Mapa original city_v1.json (com interiores semanticos e 30 cidadaos)
.\.venv\Scripts\python.exe main.py

# Fallback 2D em CPU (sem OpenGL)
.\.venv\Scripts\python.exe main.py --village-test --cpu-renderer

# Modo de demonstracao com as 5 fixtures antigas de NPC
.\.venv\Scripts\python.exe main.py --demo-npcs
```

### Controles
| Tecla | Ação |
| :--- | :--- |
| `W A S D` / Setas | Mover o personagem |
| `E` / `Enter` | Conversar com cidadão próximo, entrar em porta ou sair de interior (também avança diálogo) |
| `Espaço` | Avançar página de diálogo ativo |
| `ESC` | Fechar diálogo ativo ou abrir/fechar Menu de Opções de Vídeo e Qualidade |
| `[` / `]` | Recuar / avançar **30 minutos** no relógio (observe os NPCs mudando de rotina!) |
| `T` | Alternar velocidade do relógio (`1x`, `4x`, `12x`, `30x`) |
| `P` | Pausar / retomar o relógio |
| `L` | Ligar / desligar a tocha do jogador |
| `Z` | Alternar zoom (`1.0x`, `0.5x`, `0.25x`) |
| `F1` – `F5` | Overlays de debug: Grade, Distritos, Colisão/Oclusores, POIs e HUD |

### Testes e Auditoria
```powershell
# Suite completa (103 testes, incluindo OpenGL 3.30 real)
.\.venv\Scripts\python.exe -m pytest

# Auditoria estatica AST (<= 10 linhas/funcao, type hints, docstrings, zero ciclos)
.\.venv\Scripts\python.exe tools\audit_code.py
```

---

## Roadmap (Próximas Etapas após Alpha Build v1.0.0)
- [x] **Subfase 5a:** Auditoria e limpeza das 15 folhas Hi-Bit 2D + 10 máscaras emissivas.
- [x] **Subfase 5b + Vila v3:** Renderização Hi-Bit 2D sem tremor, escala calibrada, HDR `RGBA16F` e desenho urbano orientado a percurso.
- [x] **Subfase 5c:** Interiores semânticos procedurais (9 tipos) + portas com fade + sombras JFA-SDF internas.
- [x] **Subfase 5d:** 30 cidadãos placeholder determinísticos com personalidades temporárias, rotinas 24 h (cidade↔interiores) e diálogos interativos (`E`).
- [ ] **Subfase 5e (Próxima):** Sistema de compra de itens na Taverna, Ferraria, Padaria e Empório + bolsa de ouro + inventário/HUD.
- [ ] **Próximas fases:** Spritesheets animados de jogador e NPCs (4 direções), pathfinding A\* nas ruas, áudio/SFX, missões e save/load.
