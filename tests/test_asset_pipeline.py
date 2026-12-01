"""Testes unitarios do pipeline Hi-Bit 2D em unittest puro (sem NumPy/Pillow/pytest)."""

from __future__ import annotations

import pathlib

import pygame

from config.palettes import (
    COLOR_THEMES,
    DEFAULT_CHROMA_KEY_RGB,
    build_master_palette,
    format_gpl,
    get_color_theme,
)
from config.world import CHARACTER_HEIGHT_PX, CHARACTER_WIDTH_PX, TILE_SIZE
from tests.unit_support import make_load_tests
from tools.asset_ops import (
    ALPHA_OPAQUE,
    extract_bright_emissive_mask,
    extract_emissive_mask,
    opaque_bbox,
    remove_border_background,
    unique_opaque_colors,
)
from tools.preview_sheet import SheetPreviewBuilder
from tools.process_sheet import MODE_SPRITE, MODE_TILE, ProcessConfig, SheetProcessor
from tools.rgba_image import RgbaImage
from tools.validate_assets import AssetValidator, ValidationConfig


def _fill_rect(img: RgbaImage, x0: int, y0: int, x1: int, y1: int, px: tuple[int, int, int, int]) -> None:
    chunk = bytes(px) * max(0, x1 - x0)
    stride = img.width * 4
    for y in range(y0, y1):
        base = y * stride + x0 * 4
        img.data[base : base + len(chunk)] = chunk


def test_color_themes_are_consistent_and_avoid_chroma_key() -> None:
    """Garante integridade dos guias cromaticos 32-bit e exportacao .gpl."""
    assert len(COLOR_THEMES) == 6
    for name, theme in COLOR_THEMES.items():
        assert len(theme.colors) > 0, name
        assert DEFAULT_CHROMA_KEY_RGB not in theme.colors
    master = build_master_palette()
    gpl_text = format_gpl("Alderwick Hi-Bit Guide", master)
    assert gpl_text.startswith("GIMP Palette\nName: Alderwick Hi-Bit Guide\n")


def test_border_flood_fill_removes_chroma_and_preserves_enclosed_interior() -> None:
    """Confirma que flood-fill limpa fundo e halo externo sem corroer interior cercado."""
    img = RgbaImage(32, 32)
    _fill_rect(img, 0, 0, 32, 32, (*DEFAULT_CHROMA_KEY_RGB, ALPHA_OPAQUE))
    _fill_rect(img, 6, 6, 26, 26, (24, 16, 33, ALPHA_OPAQUE))
    _fill_rect(img, 10, 10, 22, 22, (*DEFAULT_CHROMA_KEY_RGB, ALPHA_OPAQUE))
    _fill_rect(img, 6, 5, 26, 6, (230, 35, 225, ALPHA_OPAQUE))

    cleaned = remove_border_background(img, DEFAULT_CHROMA_KEY_RGB, tolerance=48)
    assert cleaned.get(0, 0)[3] == 0
    assert cleaned.get(10, 5)[3] == 0
    assert cleaned.get(10, 6)[3] == ALPHA_OPAQUE
    assert cleaned.get(15, 15)[3] == ALPHA_OPAQUE


def test_process_sheet_tile_mode_preserves_rich_full_colors_at_64x64() -> None:
    """Valida preservacao de mais de 15 cores ricas 24-bit em tiles Hi-Bit 64x64."""
    raw = RgbaImage(256, 256)
    for idx in range(32):
        _fill_rect(raw, 0, idx * 8, 256, (idx + 1) * 8, (50 + idx, 98 + idx, 44 + idx, ALPHA_OPAQUE))

    cfg = ProcessConfig(mode=MODE_TILE, cols=2, rows=2, cell_w=TILE_SIZE, cell_h=TILE_SIZE, keep_bg=True)
    native, _ = SheetProcessor(cfg).process_array(raw)
    assert native.shape == (TILE_SIZE * 2, TILE_SIZE * 2, 4)

    report = AssetValidator(ValidationConfig(cell_w=TILE_SIZE, cell_h=TILE_SIZE, check_tiling=True)).validate_array(native)
    assert report.passed is True, report.errors
    assert report.opaque_colors > 15


def test_process_sheet_sprite_mode_fixes_grid_drift_at_64x96_baseline() -> None:
    """Confirma que modo sprite 64x96 elimina grid drift, centraliza X e trava baseline."""
    raw = RgbaImage(768, 384)
    _fill_rect(raw, 0, 0, 768, 384, (*DEFAULT_CHROMA_KEY_RGB, ALPHA_OPAQUE))

    offsets = [(12, 24, 280), (36, 42, 292), (8, 30, 280), (40, 16, 286)]
    for col, (ox, oy, sprite_h) in enumerate(offsets):
        x0 = col * 192 + ox
        _fill_rect(raw, x0, oy, x0 + 112, oy + sprite_h, (57, 132, 74, ALPHA_OPAQUE))
        _fill_rect(raw, x0 + 18, oy, x0 + 94, oy + 36, (214, 156, 115, ALPHA_OPAQUE))

    cfg = ProcessConfig(mode=MODE_SPRITE, cols=4, rows=1, cell_w=CHARACTER_WIDTH_PX, cell_h=CHARACTER_HEIGHT_PX, baseline_margin=2)
    native, _ = SheetProcessor(cfg).process_array(raw)
    assert native.shape == (CHARACTER_HEIGHT_PX, CHARACTER_WIDTH_PX * 4, 4)

    val_cfg = ValidationConfig(cell_w=CHARACTER_WIDTH_PX, cell_h=CHARACTER_HEIGHT_PX, check_baseline=True, baseline_tol=0)
    report = AssetValidator(val_cfg).validate_array(native)
    assert report.passed is True, report.errors

    for col in range(4):
        cell = native.crop(col * CHARACTER_WIDTH_PX, 0, (col + 1) * CHARACTER_WIDTH_PX, CHARACTER_HEIGHT_PX)
        bbox = opaque_bbox(cell)
        assert bbox is not None
        assert bbox[3] - 1 == CHARACTER_HEIGHT_PX - 3


def test_validate_assets_catches_alpha_dimension_baseline_and_64x64_seams() -> None:
    """Garante deteccao de alfa borrado, dimensao invalida, drift de pes e emenda quebrada."""
    bad = RgbaImage(65, 65)
    bad.set(0, 0, (100, 120, 140, ALPHA_OPAQUE))
    bad.set(0, 1, (100, 100, 100, 128))
    rep_bad = AssetValidator(ValidationConfig(cell_w=TILE_SIZE, cell_h=TILE_SIZE)).validate_array(bad)
    assert rep_bad.passed is False
    assert any("multipla" in e for e in rep_bad.errors)
    assert any("Alfa nao binario" in e for e in rep_bad.errors)

    seam = RgbaImage(TILE_SIZE, TILE_SIZE)
    _fill_rect(seam, 0, 0, 32, TILE_SIZE, (189, 181, 165, ALPHA_OPAQUE))
    _fill_rect(seam, 32, 0, TILE_SIZE, TILE_SIZE, (24, 66, 115, ALPHA_OPAQUE))
    rep_seam = AssetValidator(ValidationConfig(cell_w=TILE_SIZE, cell_h=TILE_SIZE, check_tiling=True)).validate_array(seam)
    assert rep_seam.passed is False
    assert any("Emenda horizontal brusca" in e for e in rep_seam.errors)

    bevel = RgbaImage(TILE_SIZE, TILE_SIZE)
    _fill_rect(bevel, 0, 0, TILE_SIZE, TILE_SIZE, (138, 132, 126, ALPHA_OPAQUE))
    _fill_rect(bevel, 0, 0, TILE_SIZE, 1, (195, 188, 175, ALPHA_OPAQUE))
    _fill_rect(bevel, 0, TILE_SIZE - 1, TILE_SIZE, TILE_SIZE, (42, 40, 48, ALPHA_OPAQUE))
    rep_bevel = AssetValidator(ValidationConfig(cell_w=TILE_SIZE, cell_h=TILE_SIZE, check_tiling=True)).validate_array(bevel)
    assert rep_bevel.passed is True, rep_bevel.errors

    drift = RgbaImage(CHARACTER_WIDTH_PX * 2, CHARACTER_HEIGHT_PX)
    _fill_rect(drift, 16, 10, 48, 88, (110, 110, 118, ALPHA_OPAQUE))
    _fill_rect(drift, 80, 8, 112, 76, (110, 110, 118, ALPHA_OPAQUE))
    rep_drift = AssetValidator(ValidationConfig(cell_w=CHARACTER_WIDTH_PX, cell_h=CHARACTER_HEIGHT_PX, check_baseline=True)).validate_array(drift)
    assert rep_drift.passed is False
    assert any("Desvio de baseline" in e for e in rep_drift.errors)


def test_emissive_masks_and_2x_preview_generation(tmp_path: pathlib.Path) -> None:
    """Valida mascara emissiva em modo livre/tema e geracao de preview 2x via pygame-ce."""
    theme = get_color_theme("props_and_lights")
    sheet = RgbaImage(TILE_SIZE * 2, TILE_SIZE)
    _fill_rect(sheet, 8, 8, 56, 56, (*theme.colors[1], ALPHA_OPAQUE))
    _fill_rect(sheet, 20, 20, 36, 36, (255, 244, 180, ALPHA_OPAQUE))

    bright_mask = extract_bright_emissive_mask(sheet, min_luma=225)
    assert bright_mask.get(8, 8)[3] == 0
    assert bright_mask.get(24, 24)[3] == ALPHA_OPAQUE

    themed_sheet = sheet.copy()
    _fill_rect(themed_sheet, 20, 20, 36, 36, (*theme.colors[12], ALPHA_OPAQUE))
    themed_mask = extract_emissive_mask(themed_sheet, theme.emissive_colors())
    assert unique_opaque_colors(themed_mask) == (theme.colors[12],)

    preview = SheetPreviewBuilder(TILE_SIZE, TILE_SIZE, scale=2, show_baseline=True).build_preview(sheet)
    out_file = tmp_path / "preview.png"
    pygame.image.save(preview, str(out_file))
    assert out_file.exists()
    assert preview.get_width() >= TILE_SIZE * 2 * 2
    assert preview.get_height() == TILE_SIZE * 2 + 44


def test_tile_mode_removes_chroma_inside_interior_cell_and_strips_grid_lines() -> None:
    """Garante limpeza de #FF00FF em celula interna e remocao de linhas pretas via cell_inset."""
    raw = RgbaImage(128, 128)
    _fill_rect(raw, 0, 0, 128, 128, (*DEFAULT_CHROMA_KEY_RGB, ALPHA_OPAQUE))
    _fill_rect(raw, 0, 0, 128, 3, (0, 0, 0, ALPHA_OPAQUE))
    _fill_rect(raw, 0, 125, 128, 128, (0, 0, 0, ALPHA_OPAQUE))
    _fill_rect(raw, 0, 0, 3, 128, (0, 0, 0, ALPHA_OPAQUE))
    _fill_rect(raw, 125, 0, 128, 128, (0, 0, 0, ALPHA_OPAQUE))
    _fill_rect(raw, 48, 0, 80, 128, (182, 174, 162, ALPHA_OPAQUE))
    _fill_rect(raw, 47, 0, 48, 128, (150, 70, 145, ALPHA_OPAQUE))

    cfg = ProcessConfig(mode=MODE_TILE, cols=1, rows=1, cell_w=TILE_SIZE, cell_h=TILE_SIZE, cell_inset=0.04)
    native, _ = SheetProcessor(cfg).process_array(raw)
    assert native.get(0, 32)[3] == 0
    assert native.get(63, 32)[3] == 0
    assert native.get(32, 32)[3] == ALPHA_OPAQUE


load_tests = make_load_tests(globals())
