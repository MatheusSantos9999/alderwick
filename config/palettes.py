"""Guias cromaticos 32-bit de direcao de arte de Alderwick (sem trava de 15 cores)."""

from __future__ import annotations

from dataclasses import dataclass

RgbColor = tuple[int, int, int]
DEFAULT_CHROMA_KEY_RGB: RgbColor = (255, 0, 255)
GPL_COLUMNS: int = 16


def hex_to_rgb(code: str) -> RgbColor:
    """Converte string hexadecimal RRGGBB (com ou sem '#') para tupla RGB 24-bit.

    Args:
        code: Codigo hexadecimal de 6 digitos.

    Returns:
        Tupla (R, G, B) no intervalo 0..255.
    """
    clean = code.strip().lstrip("#")
    if len(clean) != 6:
        raise ValueError(f"Codigo hexadecimal invalido: {code!r}")
    return (int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def rgb_to_hex(rgb: RgbColor) -> str:
    """Formata uma tupla RGB como string hexadecimal '#RRGGBB'.

    Args:
        rgb: Tupla (R, G, B).

    Returns:
        String hexadecimal em maiusculas.
    """
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


@dataclass(frozen=True)
class ColorTheme:
    """Guia de cores de referencia para prompts Nano Banana e quantizacao opcional."""

    name: str
    description: str
    colors: tuple[RgbColor, ...]
    emissive_indices: tuple[int, ...] = ()

    def emissive_colors(self) -> frozenset[RgbColor]:
        """Retorna o conjunto de cores de referencia para emissao (fogo, lampiao, lua).

        Returns:
            Conjunto imutavel de tuplas RGB emissivas.
        """
        return frozenset(self.colors[i] for i in self.emissive_indices)

    def hex_list(self) -> tuple[str, ...]:
        """Retorna as cores de referencia em formato '#RRGGBB'.

        Returns:
            Tupla ordenada de codigos hexadecimais.
        """
        return tuple(rgb_to_hex(c) for c in self.colors)


COLOR_THEMES: dict[str, ColorTheme] = {
    "exterior_ground": ColorTheme(
        name="exterior_ground",
        description="Calcamento neutro, terra batida, grama inglesa e riacho Millwash",
        colors=(
            (24, 24, 41), (66, 66, 82), (107, 107, 115), (148, 140, 132), (189, 181, 165),
            (82, 57, 41), (132, 90, 57), (173, 132, 82), (41, 90, 57), (74, 132, 66),
            (123, 173, 74), (24, 66, 115), (49, 115, 165), (99, 165, 198), (198, 222, 239),
        ),
    ),
    "exterior_architecture": ColorTheme(
        name="exterior_architecture",
        description="Enxaimel Tudor, calcario, reboco neutro (luz 1D), telha e ardosia",
        colors=(
            (24, 16, 33), (57, 33, 24), (99, 66, 41), (140, 99, 57), (82, 82, 99),
            (132, 132, 140), (181, 173, 165), (156, 148, 132), (198, 189, 165), (231, 222, 198),
            (107, 41, 41), (156, 66, 49), (198, 107, 74), (49, 66, 107), (90, 115, 156),
        ),
    ),
    "props_and_lights": ColorTheme(
        name="props_and_lights",
        description="Ferro forjado, barracas de mercado, toldos, lampioes e cristal lunar",
        colors=(
            (24, 16, 33), (49, 57, 74), (99, 107, 132), (74, 41, 24), (123, 82, 49),
            (173, 123, 74), (123, 33, 41), (189, 57, 57), (33, 90, 66), (66, 140, 90),
            (206, 107, 33), (247, 181, 66), (255, 247, 181), (140, 198, 247), (231, 247, 255),
        ),
        emissive_indices=(10, 11, 12, 13, 14),
    ),
    "interiors": ColorTheme(
        name="interiors",
        description="Assoalho de carvalho, lareira de pedra, reboco interno, tapeceiros e fogo",
        colors=(
            (24, 16, 33), (57, 33, 24), (99, 66, 41), (148, 99, 57), (74, 74, 90),
            (123, 115, 123), (173, 165, 156), (189, 181, 156), (222, 214, 189), (107, 33, 49),
            (165, 57, 74), (82, 123, 82), (214, 99, 24), (247, 173, 57), (255, 247, 173),
        ),
        emissive_indices=(12, 13, 14),
    ),
    "characters_hero": ColorTheme(
        name="characters_hero",
        description="Protagonista com capa verde floresta, linho, couro e broche de prata",
        colors=(
            (24, 16, 41), (165, 99, 74), (214, 156, 115), (247, 198, 156), (82, 49, 33),
            (132, 82, 49), (33, 82, 57), (57, 132, 74), (107, 181, 90), (165, 156, 140),
            (222, 214, 189), (66, 41, 24), (115, 74, 41), (123, 148, 181), (214, 231, 247),
        ),
    ),
    "characters_npcs": ColorTheme(
        name="characters_npcs",
        description="Moradores de Alderwick, Aveline (seda lunar) e Emissario Mascarado",
        colors=(
            (24, 16, 41), (165, 99, 74), (214, 156, 115), (247, 198, 156), (57, 49, 66),
            (107, 66, 41), (181, 132, 57), (115, 33, 49), (181, 57, 66), (41, 57, 115),
            (82, 115, 173), (140, 165, 206), (198, 214, 239), (247, 247, 255), (239, 189, 82),
        ),
    ),
}


def get_color_theme(name: str) -> ColorTheme:
    """Recupera um guia cromatico oficial pelo nome canonico.

    Args:
        name: Nome do guia (ex.: 'exterior_ground').

    Returns:
        Instancia ColorTheme com cores de referencia.
    """
    if name not in COLOR_THEMES:
        valid = ", ".join(sorted(COLOR_THEMES))
        raise KeyError(f"Tema cromatico desconhecido: {name!r}. Opcoes: {valid}")
    return COLOR_THEMES[name]


def build_master_palette() -> tuple[RgbColor, ...]:
    """Consolida todas as cores unicas de referencia preservando ordem de definicao.

    Returns:
        Tupla sem duplicatas com a paleta de referencia de Alderwick.
    """
    seen: dict[RgbColor, None] = {}
    for theme in COLOR_THEMES.values():
        for color in theme.colors:
            seen[color] = None
    return tuple(seen.keys())


def format_gpl(palette_name: str, colors: tuple[RgbColor, ...]) -> str:
    """Gera texto no padrao GIMP/Aseprite Palette (.gpl) para importacao em editores.

    Args:
        palette_name: Nome exibido no cabecalho do arquivo .gpl.
        colors: Sequencia de cores RGB 24-bit.

    Returns:
        Conteudo textual completo do arquivo .gpl.
    """
    header = ["GIMP Palette", f"Name: {palette_name}", f"Columns: {GPL_COLUMNS}", "#"]
    rows = [f"{r:3d} {g:3d} {b:3d}\t{rgb_to_hex((r, g, b))}" for r, g, b in colors]
    return "\n".join(header + rows) + "\n"
