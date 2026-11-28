"""Gera PNG de visao geral da cidade por distrito/tipo/POI + estatisticas no terminal."""

from __future__ import annotations

import argparse
import pathlib
import sys
from collections import Counter

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np
from PIL import Image, ImageDraw

from config.city import DISTRICT_DEBUG_RGB
from src.domain.world.loader import load_city
from src.domain.world.manifest import TileId, tile_color_lookup
from src.domain.world.schema import CityMap

DEFAULT_CITY_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "city_v1.json"
DEFAULT_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "poi.json"
DEFAULT_OUT_PATH: pathlib.Path = ROOT_DIR / "assets" / "previews" / "city_overview.png"
PREVIEW_SCALE: int = 6
FOOTER_HEIGHT_PX: int = 40


def render_city_overview(city: CityMap, scale: int = PREVIEW_SCALE) -> Image.Image:
    """Renderiza mapa completo da cidade em PNG colorido com distritos, portas e POIs.

    Args:
        city: Mapa carregado de city_v1.json.
        scale: Pixels por tile no preview (padrao 6 -> 768x768).

    Returns:
        Imagem PIL RGBA pronta para salvar e inspecionar.
    """
    base = _rasterize_tiles(city)
    img = Image.fromarray(base, mode="RGB").resize((city.params.width * scale, city.params.height * scale), Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(img)
    _draw_district_boxes(draw, city, scale)
    _draw_markers(draw, city, scale)
    return _attach_footer(img, city)


def _rasterize_tiles(city: CityMap) -> np.ndarray:
    """Compoe camadas ground, structure e props na matriz RGB (H, W, 3)."""
    colors = tile_color_lookup()
    h, w = city.params.height, city.params.width
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            tid = city.props[y][x] or city.structure[y][x] or city.ground[y][x]
            arr[y, x] = colors.get(tid, (255, 0, 255))
    return arr


def _draw_district_boxes(draw: ImageDraw.ImageDraw, city: CityMap, scale: int) -> None:
    """Contorna e rotula cada distrito da cidade no preview."""
    for dist in city.districts:
        r = dist.bounds
        rgb = DISTRICT_DEBUG_RGB.get(dist.district_id, (255, 255, 255))
        draw.rectangle((r.x * scale, r.y * scale, r.x2 * scale - 1, r.y2 * scale - 1), outline=rgb, width=2)
        draw.text((r.x * scale + 6, r.y * scale + 6), dist.district_id, fill=(255, 255, 255))


def _draw_markers(draw: ImageDraw.ImageDraw, city: CityMap, scale: int) -> None:
    """Destaca spawn (ciano), portas (amarelo) e POIs publicos (magenta claro)."""
    for b in city.buildings:
        x, y = b.door_outside_tile
        draw.rectangle((x * scale + 1, y * scale + 1, (x + 1) * scale - 2, (y + 1) * scale - 2), fill=(255, 232, 92))
    for pp in city.poi_catalog.public_pois:
        x, y = pp.tile
        draw.ellipse((x * scale + 1, y * scale + 1, (x + 1) * scale - 2, (y + 1) * scale - 2), fill=(244, 118, 224))
    sx, sy = city.spawn
    draw.ellipse((sx * scale - 2, sy * scale - 2, (sx + 1) * scale + 2, (sy + 1) * scale + 2), fill=(64, 240, 255), outline=(0, 0, 0))


def _attach_footer(top: Image.Image, city: CityMap) -> Image.Image:
    """Anexa barra de resumo com seed, SHA-256 curto e contagem de edificios/POIs."""
    out = Image.new("RGB", (top.width, top.height + FOOTER_HEIGHT_PX), (18, 18, 26))
    out.paste(top, (0, 0))
    draw = ImageDraw.Draw(out)
    line1 = f"Alderwick {city.params.width}x{city.params.height} | Seed: {city.params.seed} | Pool: {city.params.include_pool} | SHA: {city.content_sha256[:16]}"
    line2 = f"Edificios: {len(city.buildings)} | POIs publicos: {len(city.poi_catalog.public_pois)} | Ciano=Spawn | Amarelo=Portas | Rosa=POIs"
    draw.text((8, top.height + 5), line1, fill=(242, 238, 224))
    draw.text((8, top.height + 21), line2, fill=(192, 200, 214))
    return out


def print_city_stats(city: CityMap) -> None:
    """Imprime estatisticas detalhadas de edificios por tipo e por distrito."""
    by_kind = Counter(b.kind for b in city.buildings)
    by_dist = Counter(b.district for b in city.buildings)
    solid_tiles = sum(sum(row) for row in city.collision)
    total_tiles = city.params.width * city.params.height
    print(f"Cidade {city.params.width}x{city.params.height} | Seed={city.params.seed} | SHA={city.content_sha256}")
    print(f"Solidos: {solid_tiles}/{total_tiles} ({100.0 * solid_tiles / total_tiles:.1f}%) | Triggers: {len(city.triggers)} | POIs: {len(city.poi_catalog.public_pois)}")
    print("Por distrito:", dict(sorted(by_dist.items())))
    print("Por tipo:", dict(sorted(by_kind.items())))


def build_parser() -> argparse.ArgumentParser:
    """Constroi parser CLI do gerador de preview PNG da cidade."""
    parser = argparse.ArgumentParser(description="Renderiza visao geral PNG de assets/maps/city_v1.json.")
    parser.add_argument("--city", type=pathlib.Path, default=DEFAULT_CITY_PATH, help="Caminho para city_v1.json.")
    parser.add_argument("--poi", type=pathlib.Path, default=DEFAULT_POI_PATH, help="Caminho para poi.json.")
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT_PATH, help="PNG de saida.")
    parser.add_argument("--scale", type=int, default=PREVIEW_SCALE, help="Pixels por tile no PNG.")
    return parser


def main() -> int:
    """Carrega city_v1.json, gera PNG de visao geral e exibe estatisticas."""
    args = build_parser().parse_args()
    city = load_city(args.city, args.poi)
    img = render_city_overview(city, args.scale)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.out, format="PNG")
    print_city_stats(city)
    print(f"[OK] Preview salvo em {args.out} ({img.width}x{img.height})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
