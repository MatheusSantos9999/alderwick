"""Gera a nova vila v3, poi.json e planta de cima em assets/maps/village_test/ (preserva v1)."""

from __future__ import annotations

import argparse
import pathlib
import sys
import time

from PIL import Image, ImageDraw

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.city import CITY_SEED
from src.core.canonical_json import canonical_dumps
from src.domain.world.manifest import TileId, tile_color_lookup, tile_manifest_payload
from src.domain.world.village_gen import VillageBundle, generate_village

DEFAULT_TEST_DIR: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test"
PREVIEW_SCALE: int = 6
TEST_SEEDS: tuple[int, ...] = (CITY_SEED, 20260501, 20260999)


def write_village_test_artifacts(bundle: VillageBundle, out_dir: pathlib.Path) -> pathlib.Path:
    """Salva village_v3.json, poi.json, tile_manifest.json e village_topdown.png na pasta de teste."""
    out_dir.mkdir(parents=True, exist_ok=True)
    v_path = out_dir / "village_v3.json"
    v_path.write_text(canonical_dumps(bundle.city.to_signed_dict()), encoding="utf-8")
    (out_dir / "poi.json").write_text(canonical_dumps(bundle.city.poi_catalog.to_dict()), encoding="utf-8")
    (out_dir / "tile_manifest.json").write_text(canonical_dumps(tile_manifest_payload()), encoding="utf-8")
    render_topdown_plan(bundle, out_dir / "village_topdown.png")
    return v_path


def render_topdown_plan(bundle: VillageBundle, dst_path: pathlib.Path) -> None:
    """Desenha planta de cima legivel com contorno irregular, vias, edificacoes e percurso."""
    w, h, colors = bundle.city.params.width, bundle.city.params.height, tile_color_lookup()
    img = Image.new("RGB", (w * PREVIEW_SCALE, h * PREVIEW_SCALE), (32, 46, 30))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        for x in range(w):
            x0, y0 = x * PREVIEW_SCALE, y * PREVIEW_SCALE
            draw.rectangle((x0, y0, x0 + PREVIEW_SCALE - 1, y0 + PREVIEW_SCALE - 1), fill=_cell_plan_rgb(bundle, colors, x, y))
    _draw_plan_route_overlay(draw, bundle)
    img.save(dst_path)


def _cell_plan_rgb(bundle: VillageBundle, colors: dict[int, tuple[int, int, int]], x: int, y: int) -> tuple[int, int, int]:
    """Resolve cor da celula na planta de cima destacando exterior vs interior."""
    city = bundle.city
    s_id, p_id, g_id = city.structure[y][x], city.props[y][x], city.ground[y][x]
    if s_id != int(TileId.EMPTY):
        return colors.get(s_id, (140, 140, 140))
    if p_id != int(TileId.EMPTY):
        return colors.get(p_id, (200, 170, 90))
    base = colors.get(g_id, (80, 120, 70))
    return base if bundle.contour.inside[y][x] else (int(base[0] * 0.72), int(base[1] * 0.78), int(base[2] * 0.72))


def _draw_plan_route_overlay(draw: ImageDraw.ImageDraw, bundle: VillageBundle) -> None:
    """Desenha marcadores limpos de spawn, portoes e rotulos de zonas na planta."""
    s = PREVIEW_SCALE
    sx, sy = bundle.city.spawn
    draw.ellipse((sx * s - 5, sy * s - 5, sx * s + 9, sy * s + 9), fill=(52, 232, 118), outline=(12, 20, 16))
    labels = (
        (56, 113, "PORTAO SUL"), (56, 89, "RUA COMERCIAL"), (54, 49, "PRACA DO CAMPANARIO"),
        (28, 46, "MERCADO"), (25, 95, "LAVADOURO (ATALHO)"), (80, 48, "TAVERNA / GUILDA"),
        (98, 43, "TEMPLO"), (48, 22, "BAIRRO RESIDENCIAL + PATIOS"),
    )
    for tx, ty, txt in labels:
        draw.text((tx * s, ty * s), txt, fill=(252, 246, 214))


def verify_three_seeds(seeds: tuple[int, ...] = TEST_SEEDS) -> dict[int, str]:
    """Executa 3 seeds distintas + repeticao da primeira provando determinismo e variedade."""
    hashes: dict[int, str] = {}
    for seed in seeds:
        t0 = time.perf_counter()
        b = generate_village(seed)
        hashes[seed] = b.city.content_sha256
        print(f"[SEED {seed}] OK | {(time.perf_counter() - t0) * 1000.0:.1f} ms | edificios={len(b.city.buildings)} | pois={len(b.city.poi_catalog.public_pois)} | SHA={b.city.content_sha256[:16]}")
    assert generate_village(seeds[0]).city.content_sha256 == hashes[seeds[0]], "Repetir a seed gerou hash diferente!"
    assert len(set(hashes.values())) == len(seeds), "Seeds diferentes geraram mapas identicos!"
    return hashes


def main() -> int:
    """CLI que gera village_test/ sem alterar city_v1.json e verifica 3 seeds."""
    parser = argparse.ArgumentParser(description="Gera vila v3 em pasta de teste preservando city_v1.json.")
    parser.add_argument("--seed", type=int, default=CITY_SEED, help="Seed principal gravada em village_test/.")
    parser.add_argument("--out-dir", type=pathlib.Path, default=DEFAULT_TEST_DIR, help="Pasta de teste.")
    args = parser.parse_args()
    bundle = generate_village(args.seed)
    v_path = write_village_test_artifacts(bundle, args.out_dir)
    print(f"[OK] {v_path} | SHA={bundle.city.content_sha256}")
    verify_three_seeds((args.seed, 20260501, 20260999))
    return 0


if __name__ == "__main__":
    sys.exit(main())
