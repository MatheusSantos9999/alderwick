# Alderwick

> [!IMPORTANT]
> **Status atual — Cenário Interativo de Teste (ainda NÃO é um jogo jogável completo):**
> Ao executar `python main.py`, você abrirá um **protótipo técnico / cenário de teste explorável** da cidade com **gráficos placeholders** (círculo = jogador, blocos geométricos = edifícios/ruas/árvores). Ainda não há história, diálogos, combate, áudio, interiores nem arte final plugada na cidade. O foco até aqui foi construir e validar toda a **fundação de micro-engine 2D** (geração determinística da cidade, iluminação e sombras reais em GPU, ciclo dia/noite, gestão de vídeo/menu de opções e framework de NPCs) para que a arte final e o gameplay sejam plugados depois sem reescrever a base.

---

## O que o projeto pretende ser

**Alderwick** será um RPG 2D *top-down* em perspectiva oblíqua 3/4 com estética **Hi-Bit 2D** (resolução lógica `960×540`, tiles `64×64`, sprites `64×96`), ambientado em uma vila medieval original construída ao redor da **Praça do Campanário (*Belfry Square*)** e de sua Torre do Relógio — inspirada na estrutura cíclica de cidade viva de *Majora's Mask* (Clock Town) e na leitura arquitetônica de *A Link to the Past*, com lore, mapa, código e assets 100% originais.

---

## O que já foi construído e validado até agora

- **Cidade procedural determinística off-line** (`128×128` tiles, 4 distritos cardeais + Praça Central + muralha fechada com 4 portões + 45 edifícios + 49 triggers + 27 POIs públicos), versionada em `assets/maps/city_v1.json` com *golden hash* `SHA-256` verificável.
- **Motor de iluminação e sombras 2D em tempo real na GPU (OpenGL 3.30 Core via ModernGL):**
  - Sombras suaves radiais da **tocha do jogador** e do **derramamento luminoso das janelas/emissivos** bloqueadas por casas, Torre e árvores via **JFA 2D SDF** + **Sphere-Tracing (Inigo Quilez)**.
  - Sombras direcionais dinâmicas de **Sol e Lua** reagindo continuamente à hora do dia para edifícios, Torre do Relógio, árvores, props, jogador e NPCs via **Heightfield Directional Raymarching** + **Skew Projection** em **máscara única** (zero *double darkening*).
  - Pipeline **zero-copy BGRA** rodando em `~2,95 ms/quadro` (`339 FPS` sem trava) em `1280×720` e `~5,63 ms/quadro` (`178 FPS` sem trava) em `1920×1080` com 13 luzes SDF ativas numa Radeon RX 580.
- **Ciclo dia/noite contínuo** (`GameClock`, 5 fases definidas em dados, interpolação circular 24 h de luz ambiente e ganho emissivo, arco solar e lunar contínuo).
- **Menu de Pausa e Opções de Vídeo/Qualidade (`ESC`)** em PT-BR com `DisplayManager`, troca de modo (Janela / Sem Bordas / Tela Cheia), resolução, VSync via SDL2, limite de FPS, presets de qualidade, confirmação de 10 s com rollback automático e persistência em `settings.json`.
- **Framework de NPCs vazio-seguro** orientado a dados (`data/npcs/` vazio por padrão no jogo; 5 fixtures de demonstração ativáveis via `--demo-npcs`), com agendas regulares/especiais por flags de mundo, resolução simbólica contra `poi.json` e interações sociais determinísticas.
- **Pipeline de assets Hi-Bit 2D** (chroma-key por flood-fill, correção de drift de grade `64×96`, validação de costuras `64×64`, geração de máscaras emissivas e 5 folhas base já aprovadas em `assets/tilesets/` e `assets/sprites/`).
- **Engenharia verificada:** auditoria estática AST automatizada (`76` arquivos / `688` funções dentro das regras do projeto) e **`71` testes automatizados** em `pytest` (incluindo testes reais em OpenGL 3.30).

### Capturas reais do cenário de teste

| Ciclo Dia/Noite + Sombras Sol/Lua & Jogador (`06:30`, `12:30`, `18:30`, `22:30`) |
| :---: |
| ![Ciclo dia/noite e sombras reais GPU](docs/images/city_4times_shadows.png) |

| Derramamento luminoso das janelas ao crepúsculo (`19:45`, tocha desligada) | Menu de Opções de Vídeo e Qualidade (`ESC`) sobre a cidade |
| :---: | :---: |
| ![Luzes emissivas de janelas bloqueadas por SDF](docs/images/city_dusk_windows.png) | ![Menu ESC de opcoes graficas](docs/images/city_esc_options_menu.png) |

---

## Fluxo do Código e Arquitetura

O projeto adota **separação estrita de camadas**: o domínio (`src/domain/`) e o núcleo (`src/core/`) são 100% Python puro (sem `pygame` nem `moderngl`), permitindo testar toda a simulação, geração de mapa, física de colisão, astronomia e agendas de NPC de forma determinística e desacoplada do renderer.

```mermaid
flowchart TD
    subgraph OFFLINE["Ferramentas Off-line (tools/)"]
        GEN["generate_city.py<br/>macro_gen + district_gen + poi_gen"]
        VAL["validators.py<br/>Flood-fill, muralha, ruas, POIs"]
        MAPS[("assets/maps/<br/>city_v1.json · poi.json · tile_manifest.json")]
        GEN --> VAL --> MAPS
    end

    subgraph RUNTIME["Runtime Interativo (main.py -> CityExplorerApp)"]
        LOAD["loader.py<br/>Carrega JSON versionado"]
        LOOP["Loop Principal<br/>Eventos · Menu ESC · Fisica · Relogio"]
        DOMAIN["Dominio Puro (src/domain/)<br/>CityExplorer · GameClock · ambient_at<br/>celestial_at · LightCuller · NPCManager"]
        VIEW["CityViewState<br/>(snapshot imutavel por quadro)"]
        PAINTER["CitySurfacePainter<br/>Chunks 16x16 · Emissivo 1/2 · HUD 4Hz"]
        GPU["ModernGLCityRenderer (OpenGL 3.30)<br/>Zero-copy BGRA -> city_lit.frag.glsl<br/>JFA 2D SDF + Heightfield + Skew + Menu"]
        DISP["DisplayManager + OptionsMenu<br/>Resolucao · Fullscreen · VSync · Rollback 10s"]

        MAPS --> LOAD --> LOOP
        LOOP --> DOMAIN --> VIEW --> PAINTER --> GPU
        DISP <--> LOOP
        DISP --> GPU
    end
```

### Mapa de diretórios

| Pasta / Arquivo | Responsabilidade |
| :--- | :--- |
| `main.py` | Ponto de entrada: abre o cenário jogável da cidade por padrão (`--demo-npcs`, `--cpu-renderer`, `--lighting-sandbox`). |
| `config/` | Constantes travadas (resolução, iluminação, astronomia, seed da cidade, fases horárias, perfis de qualidade, paletas). Zero números mágicos no código. |
| `src/core/` | Núcleo reutilizável: `GameLoop` de passo fixo, `EventBus`, `SettingsStore`, PRNG próprio `DeterministicRNG` (SplitMix64 + Lemire) e serialização JSON canônica. |
| `src/domain/world/` | Geração procedural macro/distrital, validadores, loader, colisor com *sub-stepping*, heightmap `512×512` e gerador/seletor de luzes emissivas (`emissive_lights.py`). |
| `src/domain/time/` | `GameClock`, interpolação circular `ambient_at()` e modelo astronômico contínuo `celestial_at()` (Sol e Lua). |
| `src/domain/npc/` | Modelos, `ScheduleResolver` (agendas regulares + especiais por flags), `SocialController` e `NPCManager` vazio-seguro. |
| `src/rendering/city/` | Abstração `CityRenderer`, `CityChunkCache`, `CitySurfacePainter`, `CitySdfBaker` (JFA), `ModernGLCityRenderer` (GPU zero-copy), `PygameCityRenderer` (fallback CPU) e `CityExplorerApp`. |
| `src/rendering/display/` | `PygameWindowBackend` (OpenGL 3.30 Core), `SdlSwapControl` (VSync ao vivo via `ctypes` SDL2), cálculo de viewport/letterboxing e `DisplayManager` (rollback de 10 s). |
| `src/rendering/lighting/` | Pipeline 1D GPU da Fase 1d (`--lighting-sandbox`), rasterizador de oclusores 3/4 e profiler GPU por query de tempo. |
| `src/ui/` | Menu de Pausa/Título/Opções (`OptionsMenuController` + renderização responsiva em PT-BR) e HUD de diagnóstico. |
| `assets/shaders/` | Shaders GLSL 3.30 Core: `jfa_seed`, `jfa_step`, `jfa_to_sdf`, `city_lit`, `shadow_1d`, `light_accum`, `composite`, `upscale`, `quad`. |
| `assets/maps/` | Mapa determinístico versionado (`city_v1.json`, `poi.json`, `tile_manifest.json`). Nunca gerado em runtime. |
| `tools/` | CLIs off-line: gerador e preview da cidade, simulador determinístico de 24 h de NPCs, pipeline de tratamento/validação de spritesheets e auditor AST (`audit_code.py`). |
| `tests/` | 71 testes automatizados (`pytest`) cobrindo determinismo multi-processo, validadores de cidade, ciclo dia/noite, NPCs, vídeo/menu e passes reais OpenGL 3.30. |

---

## Decisões Técnicas e de Engenharia Gráfica

### 1. Determinismo real entre plataformas e versões do Python
- **Problema:** `numpy.random.Generator` não garante fluxo idêntico entre versões, `hash()` em Python é randomizado por `PYTHONHASHSEED`, e decisões em ponto flutuante podem divergir entre arquiteturas.
- **Solução adotada:**
  - PRNG próprio em Python puro (`src/core/rng.py`) usando **SplitMix64** (Steele et al., OOPSLA 2014) mascarado em 64 bits + conversão de intervalo inteiro sem viés via método de multiplicação inteira de **Daniel Lemire** (*Fast Random Integer Generation in an Interval*, ACM TOMS 2019).
  - Isolamento de sub-fluxos via `rng.fork(namespace, index)` para que alterar o distrito Norte nunca desloque o sorteio do distrito Sul.
  - Serialização JSON canônica (`sort_keys=True`, rejeitando `float`) com validação de *golden hash* `SHA-256` verificada em sub-processos com diferentes `PYTHONHASHSEED`.

### 2. Geração Híbrida da Cidade (Macro Autoral + BSP por Distrito)
- Em vez de ruído puramente orgânico (Voronoi/WFC), que dificulta garantir legibilidade de RPG urbano, o gerador combina um **template macro autoral** (Praça Central, Torre do Relógio, avenidas cardeais de 5 tiles, muralha fechada com 4 portões e postos de guarda) com **subdivisão BSP determinística** dentro de cada um dos 4 distritos temáticos (Norte residencial/lazer, Sul hub, Leste entretenimento/hospedagem, Oeste comercial).
- Toda geração passa por **validadores bloqueantes** (zero sobreposição, flood-fill garantindo alcançabilidade de todas as portas e POIs a partir do spawn, muralha estanque e larguras mínimas de rua).

### 3. Pipeline de Iluminação e Sombras 2D na GPU (OpenGL 3.30 Core)
Para atingir sombras realistas sem sacrificar o orçamento de 60 FPS (alvo de produção: Ryzen 7 5700G / Vega 8 iGPU), combinamos três técnicas estabelecidas da literatura em um único passe final (`city_lit.frag.glsl`):

1. **Sombras de luzes locais (tocha + janelas/emissivos) — JFA 2D SDF + Sphere-Tracing:**
   - No carregamento da cidade, `CitySdfBaker` rasteriza os oclusores 3/4 (`512×512`) e executa o **Jump Flooding Algorithm (JFA)** em 9 passes (`256 → 1`) para produzir um campo de distância assinada 2D (`R16F`) uma única vez na inicialização (*Rong & Tan, "Jump Flooding in GPU with Applications to Voronoi Diagram and Distance Transform", ACM I3D 2006* — `https://doi.org/10.1145/1111411.1111431`).
   - A cada quadro, cada luz visível selecionada pelo `LightCuller` (até **16 luzes simultâneas**: tocha prioritária no slot 0 + até 15 janelas/emissivos mais próximos) executa **Soft Shadow Sphere-Tracing** (*Inigo Quilez, `rmshadows`* — `https://iquilezles.org/articles/rmshadows`, `PENUMBRA_K = 6.0`, 40 passos) com atenuação normalizada estilo Frostbite (`FALLOFF_NORM_K = 6.0`).
   - As janelas ativas de `poi.json` geram fontes posicionadas logo à frente da porta (`+0,25` tile ao Sul); o próprio SDF bloqueia o vazamento de luz para trás no telhado enquanto ilumina calçada, fachada e objetos vizinhos.
2. **Sombras direcionais de Sol e Lua — Heightfield Directional Raymarching:**
   - `heightmap.py` gera uma textura `512×512 R8` com alturas físicas relativas (Torre `255`, taverna/templo `172`, árvores/edifícios médios `148`, casas `118`, muralha `115`, props baixos `48`).
   - O shader marcha `56` passos centrados (`<= 7,5 px`, abaixo do critério de Nyquist para o texel de `16 px`, eliminando serrilhado nas pontas das sombras) na direção do astro calculada por `celestial_at(clock)` (baseado em *Horizon Mapping*, Nelson L. Max, *The Visual Computer* 1988 — `https://doi.org/10.1007/BF01905562`).
   - O arco solar nasce a Leste (`05:30`), sobe até `68°` ao Sul e se põe a Oeste (`19:30`); a Lua cruza a meia-noite (`20:00–05:00`) com sombra fria mais sutil e atenuação suave de `45 min` no horizonte (zero salto visual).
3. **Sombras do jogador e NPCs + Máscara Única anti-*double darkening*:**
   - Jogador e até 7 NPCs projetam cápsulas cisalhadas (*Skew Projection*) no plano do chão, ignorando o próprio círculo do corpo e superfícies elevadas (telhados).
   - O shader combina `unified_shadow = max(bldg_shadow, ent_shadow)` antes de aplicar o escurecimento direcional uma única vez — quando o personagem entra na sombra de uma casa ou da Torre, sua sombra se funde perfeitamente sem escurecer duas vezes.

### 4. Otimização Real de Upload CPU → GPU (Zero-Copy BGRA)
Durante o profiling na RX 580, detectamos que converter 3 superfícies em tela cheia via `pygame.image.tobytes(..., True)` consumia **`14,6 ms` em 720p** e **`31,3 ms` em 1080p** (derrubando o framerate para ~33 FPS sob VSync, mesmo com o shader levando `< 0,7 ms`). A correção:
- Upload **zero-copy** direto do buffer 32-bit da `pygame.Surface` via `surf.get_view("0")` com `tex.swizzle` em hardware (`BGR1`/`BGRA`) e inversão vertical gratuita no VBO/shader.
- Camada emissiva rasterizada em meia resolução (4× menos pixels) e pulada completamente durante o dia.
- Camada UI/HUD com assinatura suja (repinta em 4 Hz ou imediatamente ao mudar relógio, zoom ou overlays).

**Desempenho real medido (AMD Radeon RX 580, OpenGL 3.30 Core, `GL_NO_ERROR`):**

| Resolução / Cenário | Antes (`tobytes` CPU) | Depois (Zero-Copy BGRA) | FPS sem trava |
| :--- | :---: | :---: | :---: |
| `1280×720` — Dia `12:30` | `19,54 ms` | **`2,51 ms`** | **398 FPS** |
| `1280×720` — Noite + 6 luzes SDF | `19,54 ms` | **`2,95 ms`** | **339 FPS** |
| `1920×1080` — Noite + 13 luzes SDF | `39,78 ms` | **`5,63 ms`** | **178 FPS** |

### 5. Gestão de Vídeo e Menu de Opções
- Uma única `pygame.Window(opengl=True)` gerenciada pelo `DisplayManager`, evitando recriação destrutiva de contexto ao trocar resolução ou modo de tela (com fallback automático para borderless quando o driver rejeita tela cheia exclusiva e **Plano B** de recarga GPU se o contexto resetar).
- Alterações de modo/resolução iniciam um temporizador de **10 segundos com reversão automática** caso o usuário não confirme.
- VSync ao vivo via `SDL_GL_SetSwapInterval`, desabilitando o `tick(fps)` redundante quando VSync está ativo para evitar *double-pacing*.

---

## Como Executar o Cenário de Teste

### Requisitos
- Python 3.12+ (desenvolvido e testado em Python `3.15.1` no Windows com OpenGL 3.30 Core)
- Dependências fixadas em `requirements.txt` (`pygame-ce==2.5.8`, `moderngl==5.13.0`, `numpy==2.5.5`, `Pillow==13.0.0`, `pytest==8.3.5`)

### Instalação
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Modos de execução
```powershell
# Cenário principal: cidade determinística com iluminação/sombras GPU e menu ESC (0 NPCs)
.\.venv\Scripts\python.exe main.py

# Mesmo cenário carregando os 5 NPCs de demonstração (agendas + interações sociais + sombras)
.\.venv\Scripts\python.exe main.py --demo-npcs

# Fallback 2D em CPU (sem OpenGL)
.\.venv\Scripts\python.exe main.py --cpu-renderer

# Sandbox técnico 1D original (Fase 1d — 5 obstáculos + perfil iGPU simulado)
.\.venv\Scripts\python.exe main.py --lighting-sandbox
```

### Controles no cenário da cidade
| Tecla | Ação |
| :--- | :--- |
| `W A S D` / Setas | Mover o placeholder do jogador |
| `ESC` | Abrir/fechar Menu de Pausa e **Opções de Vídeo e Qualidade** |
| `[` / `]` | Recuar / avançar **30 minutos** no ciclo dia/noite |
| `T` | Alternar velocidade do relógio (`1x`, `4x`, `12x`, `30x`) |
| `P` | Pausar / retomar o relógio |
| `L` | Ligar / desligar a tocha do jogador |
| `Z` | Alternar zoom (`1.0x`, `0.5x`, `0.25x`) |
| `F1` – `F5` | Overlays de debug: Grade, Distritos, Colisão/Oclusores, POIs e HUD |

### Testes, Auditoria e Ferramentas CLI
```powershell
# Suíte completa (71 testes, incluindo testes reais de GPU OpenGL 3.30)
.\.venv\Scripts\python.exe -m pytest

# Auditoria estática AST (<= 10 linhas/função, type hints, docstrings, zero ciclos)
.\.venv\Scripts\python.exe tools\audit_code.py

# Simulação determinística de 24 h dos NPCs de teste
.\.venv\Scripts\python.exe tools\simulate_day.py

# Regenerar preview PNG da planta da cidade
.\.venv\Scripts\python.exe tools\preview_city.py
```

---

## Próximos Passos (Roadmap)
- [ ] Substituir os placeholders da cidade pelos tilesets Hi-Bit 2D já aprovados (`ground_water`, `walls_borders`, `facades_tudor`, `roofs_belfry`, `sprites_doors`) + concluir folha de props/lampiões.
- [ ] Implementar **Y-sorting 2.5D** e sprites animados do personagem/NPCs.
- [ ] Pathfinding (A\*) para deslocamento real de NPCs pelas ruas entre POIs.
- [ ] Transições de cena e interiores usando os `interior_id` já reservados em `city_v1.json` / `poi.json`.
- [ ] Áudio (música adaptativa por fase do dia/distrito e SFX), diálogos e sistema de save do progresso.
