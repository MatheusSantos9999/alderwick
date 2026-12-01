# Alderwick — Alpha Build v1.0.0 (Versão B — Apenas `pygame-ce` + `moderngl`)

> [!WARNING]
> **Status atual — `Alpha Build v1.0.0` (Build de Teste / Versão Apresentação — NÃO é a versão final do jogo):**
> Esta branch (`versao-b-apresentacao`) é a **Versão B enxuta** da build de teste de Alderwick, refatorada para depender **exclusivamente de 2 bibliotecas externas (`pygame-ce` e `moderngl`)** + biblioteca padrão do Python (`stdlib`), eliminando completamente `numpy`, `Pillow` e `pytest` do runtime, das ferramentas e dos testes.
> **O que ainda é temporário:** personagens usam silhuetas placeholder proporcionais, diálogos têm personalidades temporárias para validar rotinas e ainda faltam sistema de compras/inventário (próxima etapa), áudio, combate e save/load.

---

## As 2 Bibliotecas Externas do Projeto

| Biblioteca | Versão | Papel exato no Alderwick |
| :--- | :---: | :--- |
| **`pygame-ce`** | `2.5.8` | Janela OpenGL/SDL2, leitura de teclado/eventos, temporização, carregamento de spritesheets/tilesets PNG (`64×64` e `96×144`), pintura 2D das camadas de albedo/emissivo/UI (`Surface`) e ferramentas off-line de preview/validação de assets. |
| **`moderngl`** | `5.13.0` | Interface Python leve para **OpenGL 3.30 Core**: compilação de shaders GLSL, upload zero-copy BGRA, baking GPU **JFA 2D SDF** (cidade e interiores), buffer de iluminação **HDR (`RGBA16F`)**, sombras suaves de luzes locais + sombras direcionais Sol/Lua e composição com viewport/fade. |

Todo o restante do projeto (geração procedural determinística, PRNG SplitMix64, grade binária `ByteGrid`, física de colisão, ciclo dia/noite, agendas dos 30 cidadãos, diálogos e os 103 testes em `unittest`) usa **apenas a biblioteca padrão do Python (`stdlib`)**.

---

## O que o projeto pretende ser

**Alderwick** será um RPG 2D *top-down* em perspectiva oblíqua 3/4 com estética **Hi-Bit 2D** (resolução lógica `960×540`, tiles `64×64`, portas `96×144`), ambientado em uma vila medieval construída ao redor da **Praça do Campanário (*Belfry Square*)** e de sua Torre do Relógio — inspirada na estrutura cíclica de cidade viva de *Majora's Mask* (Clock Town) e na leitura arquitetônica de *A Link to the Past*.

---

## O que já funciona nesta Alpha Build v1.0.0

- **Cidade exterior Hi-Bit 2D real (15 folhas + 10 máscaras emissivas):** travamento de câmera em pixel inteiro (`snap_camera_px`, zero tremor relativo) e viajante ancorado pelos pés (`30×56 px`) desacoplado da colisão (`24 px`).
- **Dois mapas exploráveis preservados:** `city_v1.json` (original) e `village_test/village_v3.json` (`--village-test`, percurso *Portão Sul → Rua Comercial → Praça do Campanário → Mercado* com atalho pelo *Lavadouro*).
- **Interiores semânticos procedurais (9 tipos) + portas com fade:** allowlist estrita por tipo de edifício, validação BFS, entrada com `E` em qualquer porta e saída pelo tapete vermelho ou `E`.
- **Iluminação 2D HDR em GPU (`RGBA16F`) + sombras JFA-SDF dinâmicas:** tanto na cidade exterior quanto re-baked em tempo real ao entrar em qualquer interior, além de sombras direcionais contínuas de Sol e Lua.
- **30 cidadãos determinísticos com rotinas 24 h (Cidade ↔ Interiores) e diálogos (`E`):** 5 fases diárias, espalhamento sem sobreposição na rua e nos interiores e caixa de diálogo contextual paginada.
- **Engenharia verificada em ambiente limpo (só `pygame-ce` + `moderngl`):** auditoria AST (`102` arquivos / `1049` funções — `PASS`) e **`103` testes automatizados** passando via `unittest` nativo do Python.

---

### Capturas reais (OpenGL 3.30, 1× zoom)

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

## Como Executar a Versão B

### Instalação (apenas 2 bibliotecas)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Modos de execução
```powershell
# Recomendado: Vila v3 com percurso urbano, interiores semanticos e 30 cidadaos
.\.venv\Scripts\python.exe main.py --village-test

# Mapa original city_v1.json
.\.venv\Scripts\python.exe main.py

# Fallback 2D em CPU (sem OpenGL)
.\.venv\Scripts\python.exe main.py --village-test --cpu-renderer
```

### Controles
| Tecla | Ação |
| :--- | :--- |
| `W A S D` / Setas | Mover o personagem |
| `E` / `Enter` | Conversar com cidadão, entrar em porta ou sair de interior (e avançar diálogo) |
| `Espaço` | Avançar página de diálogo |
| `ESC` | Fechar diálogo ou abrir/fechar Menu de Opções de Vídeo e Qualidade |
| `[` / `]` | Recuar / avançar **30 minutos** no ciclo dia/noite |
| `T` / `P` | Alternar velocidade (`1x..30x`) / pausar o relógio |
| `L` / `Z` | Ligar/desligar tocha / alternar zoom (`1.0x`, `0.5x`, `0.25x`) |
| `F1` – `F5` | Overlays de debug (Grade, Distritos, Colisão/Oclusores, POIs e HUD) |

### Testes e Auditoria (sem `pytest`)
```powershell
# Suite completa (103 testes usando unittest nativo do Python, incluindo GPU OpenGL 3.30)
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Auditoria estatica AST (<= 10 linhas/funcao, type hints, docstrings, zero ciclos)
.\.venv\Scripts\python.exe tools\audit_code.py
```
