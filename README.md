# Alderwick — Protótipo Jogável (`pygame-ce` + `moderngl`)

> [!NOTE]
> **Estado atual:** protótipo jogável em desenvolvimento (versão de apresentação).
> O jogo usa **apenas duas bibliotecas externas**: `pygame-ce` e `moderngl`. Todo o restante funciona só com o Python padrão.
> Ainda existem elementos temporários (como o visual simples dos personagens e a falta de áudio, combate e salvamento).

---

## O que é o Alderwick

**Alderwick** é um jogo 2D de exploração em uma vila medieval construída ao redor de uma grande Praça com Torre do Relógio.
Você pode caminhar pelas ruas, ver o dia virar noite, entrar em casas e comércios, conversar com os moradores e negociar itens com os mercadores da vila.

---

## Como o jogo usa `pygame-ce` e `moderngl`

| Biblioteca | Versão | O que ela faz no jogo |
| :--- | :---: | :--- |
| **`pygame-ce`** | `2.5.8` | Abre a janela do jogo, lê o teclado, controla o tempo de cada quadro, carrega as imagens do cenário, desenha o mapa, os móveis, os personagens e as telas de diálogo e trocas. |
| **`moderngl`** | `5.13.0` | Usa a placa de vídeo para calcular a iluminação em tempo real: luz do sol e da lua, sombras dos prédios e personagens, brilho das lareiras, forjas, lampiões, janelas e da tocha do jogador. |

---

## O que já funciona no jogo

- **Vila medieval explorável:** ruas de pedra, praça central, Torre do Relógio, mercado, canal com lavadouro e dois mapas jogáveis (`village_v3.json` e `city_v1.json`).
- **30 moradores vivos que caminham pela vila:** cada morador tem nome, profissão, personalidade, rotina ao longo das 24 horas do dia e agora caminha de verdade pelas ruas e salões desviando de paredes e obstáculos.
- **Interiores separados por tipo de construção:** cada lugar tem seu próprio gerador e usa apenas móveis que fazem sentido para aquele ambiente:
  - **Casas:** cama, mesa de jantar, poltrona, quadros na parede, vasos de planta, armário e lareira (com variações entre casas).
  - **Taverna / Bar:** balcão de bebidas, prateleiras, barris de cerveja, mesas com bancos, caldeirão e escada.
  - **Salão da Guilda:** estandartes, quadros de missões, mesa de mapas, escrivaninhas e baús.
  - **Ferraria:** forjas acesas, bigorna, cocho de água, suportes de armas e balcão.
  - **Empório, Padaria, Templo, Posto da Guarda e Torre do Relógio:** cada um com decoração e organização próprias.
- **Sistema de trocas (Compra e Venda):** você começa com moedas de ouro e itens na mochila, pode apertar **`B`** perto de qualquer mercador (taberneiro, ferreiro, padeira, boticária e vendedores do mercado) para comprar itens ou vender o que carrega.
- **Iluminação e sombras em tempo real:** ciclo completo de 24 horas (madrugada, manhã, tarde, entardecer e noite), sombras que mudam com a posição do sol e da lua, tocha ligável com `L` e luz equilibrada dentro e fora dos prédios.

---

### Telas do jogo

| Taverna do Sino Dourado (balcão, barris e mesas) | Sistema de Trocas com o Taberneiro Bram |
| :---: | :---: |
| ![Taverna do Sino Dourado](assets/maps/village_test/interior_captures/02_tavern_inn.png) | ![Sistema de Trocas](assets/maps/village_test/interior_captures/10_trade_panel.png) |

| Residência (quarto, mesa, quadro e vaso) | Ferraria do Martelo (forja, bigorna e armas) |
| :---: | :---: |
| ![Interior de Casa](assets/maps/village_test/interior_captures/01_house.png) | ![Ferraria](assets/maps/village_test/interior_captures/03_blacksmith.png) |

| Salão da Guilda (estandartes, missões e mapa) | Chegada à Praça do Campanário |
| :---: | :---: |
| ![Salao da Guilda](assets/maps/village_test/interior_captures/04_civic_hall.png) | ![Praca do Campanario](assets/maps/village_test/captures/03_chegada_torre_1x.png) |

---

## Como instalar e rodar

### 1. Instalar as duas bibliotecas
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Abrir o jogo
```powershell
# Modo principal (vila completa com interiores, moradores caminhando e trocas)
.\.venv\Scripts\python.exe main.py --village-test

# Mapa alternativo
.\.venv\Scripts\python.exe main.py

# Modo simples sem placa de vídeo (só pygame-ce)
.\.venv\Scripts\python.exe main.py --village-test --cpu-renderer
```

---

## Controles

| Tecla | O que faz |
| :--- | :--- |
| `W A S D` ou Setas | Anda com o personagem (e navega nas listas de troca) |
| `E` ou `Enter` | Conversa com moradores, entra ou sai pelas portas e confirma compras/vendas |
| `B` | Abre a tela de **Trocas (Comprar / Vender)** perto de um mercador |
| `Tab` ou `A / D` | Alterna entre as abas **Comprar** e **Vender** dentro da loja |
| `ESC` | Fecha conversa/troca ou abre o menu de opções |
| `[` / `]` | Volta ou avança **30 minutos** no relógio do jogo |
| `T` / `P` | Muda a velocidade do relógio / pausa o tempo |
| `L` / `Z` | Liga ou desliga a tocha / muda o zoom da câmera |
| `F1` – `F5` | Mostra ou esconde informações de tela e ferramentas de teste |

---

## Testes automáticos

```powershell
# Roda todos os testes automáticos do projeto (sem instalar extras)
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Verifica a organização e qualidade do código
.\.venv\Scripts\python.exe tools\audit_code.py
```
