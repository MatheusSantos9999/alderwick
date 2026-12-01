"""Gera PNG de visao geral da cidade via pygame-ce (sem Pillow nem NumPy)."""

from __future__ import annotations

import argparse
import pathlib
import sys
from collections import Counter

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pygame

from config.city import DISTRICT_DEBUG_RGB
from src.domain.world.loader import load_city
from src.domain.world.manifest import tile_color_lookup
from src.domain.world.schema import CityMap

DEFAULT_CITY_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "city_v1.json"
DEFAULT_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "poi.json"
DEFAULT_OUT_PATH: pathlib.Path = ROOT_DIR / "assets" / "previews" / "city_overview.png"
PREVIEW_SCALE: int = 6
FOOTER_HEIGHT_PX: int = 40


def render_city_overview(city: CityMap, scale: int = PREVIEW_SCALE) -> pygame.Surface:
    """Renderiza mapa completo da cidade em Surface colorida com distritos, portas e POIs."""
    pygame.font.init()
    font = pygame.font.SysFont("consolas", 12)
    base = _rasterize_tiles(city)
    surf = pygame.transform.scale(base, (city.params.width * scale, city.params.height * scale))
    _draw_district_boxes(surf, city, scale, font)
    _draw_markers(surf, city, scale)
    return _attach_footer(surf, city, font)


def _rasterize_tiles(city: CityMap) -> pygame.Surface:
    """Compoe camadas ground, structure e props em Surface RGB (W x H)."""
    colors = tile_color_lookup()
    w, h = city.params.width, city.params.height
    surf = pygame.Surface((w, h))
    for y in range(h):
        for x in range(w):
            tid = city.props[y][x] or city.structure[y][x] or city.ground[y][x]
            surf.set_at((x, y), colors.get(tid, (255, 0, 255)))
    return surf


def _draw_district_boxes(surf: pygame.Surface, city: CityMap, scale: int, font: pygame.font.Font) -> None:
    """Contorna e rotula cada distrito da cidade no preview."""
    for dist in city.districts:
        r = dist.bounds
        rgb = DISTRICT_DEBUG_RGB.get(dist.district_id, (255, 255, 255))
        pygame.draw.rect(surf, rgb, (r.x * scale, r.y * scale, r.w * scale, r.h * scale), 2)
        surf.blit(font.render(dist.district_id, True, (255, 255, 255)), (r.x * scale + 6, r.y * scale + 6))


def _draw_markers(surf: pygame.Surface, city: CityMap, scale: int) -> None:
    """Destaca spawn (ciano), portas (amarelo) e POIs publicos (magenta claro)."""
    for b in city.buildings:
        x, y = b.door_outside_tile
        pygame.draw.rect(surf, (255, 232, 92), (x * scale + 1, y * scale + 1, max(1, scale - 2), max(1, scale - 2)))
    for pp in city.poi_catalog.public_pois:
        x, y = pp.tile
        pygame.draw.ellipse(surf, (244, 118, 224), (x * scale + 1, y * scale + 1, max(1, scale - 2), max(1, scale - 2)))
    sx, sy = city.spawn
    pygame.draw.ellipse(surf, (64, 240, 255), (sx * scale - 2, sy * scale - 2, scale + 4, scale + 4))


def _attach_footer(top: pygame.Surface, city: CityMap, font: pygame.font.Font) -> pygame.Surface:
    """Anexa barra de resumo com seed, SHA-256 curto e contagem de edificios/POIs."""
    out = pygame.Surface((top.get_width(), top.get_height() + FOOTER_HEIGHT_PX))
    out.fill((18, 18, 26))
    out.blit(top, (0, 0))
    l1 = f"Alderwick {city.params.width}x{city.params.height} | Seed: {city.params.seed} | Pool: {city.params.include_pool} | SHA: {city.content_sha256[:16]}"
    l2 = f"Edificios: {len(city.buildings)} | POIs publicos: {len(city.poi_catalog.public_pois)} | Ciano=Spawn | Amarelo=Portas | Rosa=POIs"
    out.blit(font.render(l1, True, (242, 238, 224)), (8, top.get_height() + 5))
    out.blit(font.render(l2, True, (192, 200, 214)), (8, top.get_height() + 21))
    return out


def print_city_stats(city: CityMap) -> None:
    """Imprime estatisticas detalhadas de edificios por tipo e por distrito."""
    by_kind, by_dist = Counter(b.kind for b in city.buildings), Counter(b.district for b in city.buildings)
    solid_tiles = sum(sum(row) for row in city.collision)
    total_tiles = city.params.width * city.params.height
    print(f"Cidade {city.params.width}x{city.params.height} | Seed={city.params.seed} | SHA={city.content_sha256}")
    print(f"Solidos: {solid_tiles}/{total_tiles} ({100.0 * solid_tiles / total_tiles:.1f}%) | Triggers: {len(city.triggers)} | POIs: {len(city.poi_catalog.public_pois)}")
    print("Por distrito:", dict(sorted(by_dist.items())))
    print("Por tipo:", dict(sorted(by_kind.items())))


def build_parser() -> argparse.ArgumentParser:
    """Constroi parser CLI do gerador de preview PNG da cidade."""
    parser = argparse.ArgumentParser(description="Renderiza visao geral PNG de assets/maps/city_v1.json.")
    parser.add_argument("--city", type=pathlib.Path, default=DEFAULT_CITY_PATH)
    parser.add_argument("--poi", type=pathlib.Path, default=DEFAULT_POI_PATH)
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--scale", type=int, default=PREVIEW_SCALE)
    return parser


def main() -> int:
    """Carrega city_v1.json, gera PNG de visao geral e exibe estatisticas."""
    args = build_parser().parse_args()
    city = load_city(args.city, args.poi)
    surf = render_city_overview(city, args.scale)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surf, str(args.out))
    print_city_stats(city)
    print(f"[OK] Preview salvo em {args.out} ({surf.get_width()}x{surf.get_height()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
