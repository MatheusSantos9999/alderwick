"""Testes unitarios da iluminacao 1D (culling, cache dirty, oclusores 3/4 e colisao)."""

from __future__ import annotations

from tests.unit_support import approx, make_load_tests

import pathlib


from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH, QualityPreset
from config.lighting import LIGHT_MOVE_EPSILON_PX
from config.performance import QUALITY_PROFILES, SHADOW_RAY_STEPS
from src.assets.shader_loader import ShaderLoader
from src.domain.explorer import ExplorerPlaceholder, LightingSandboxScene
from src.domain.lighting_model import (
    AmbientProfile,
    CameraRect,
    LightCuller,
    LightKind,
    LightRegistry,
    LightSource,
    NullShadowProvider,
    OccluderBox,
)
from src.rendering.lighting.occluder_map import OCCLUDER_SOLID_VALUE, rasterize_occluders


def test_light_culler_discards_offscreen_and_enforces_max_lights() -> None:
    """Valida frustum culling e respeito ao limite de luzes (High=8, iGPU=4)."""
    camera = CameraRect(0.0, 0.0, float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT))
    culler = LightCuller()
    lights = [
        LightSource(f"on_{i}", 40.0 + i * 35.0, 100.0, 60.0, (1.0, 0.8, 0.4))
        for i in range(10)
    ]
    lights.append(LightSource("far_away", 2200.0, 1600.0, 80.0, (1.0, 1.0, 1.0)))

    assert SHADOW_RAY_STEPS >= 96
    slots_high = culler.select_active(lights, camera, QUALITY_PROFILES[QualityPreset.HIGH].max_lights, 1)
    assert len(slots_high) == 8
    assert all(slot.light.light_id != "far_away" for slot in slots_high)

    slots_igpu = culler.select_active(lights, camera, QUALITY_PROFILES[QualityPreset.IGPU_SIM].max_lights, 1)
    assert len(slots_igpu) == 4


def test_light_culler_caches_static_lights_and_invalidates_only_dirty() -> None:
    """Garante cache hit (dirty=False) para luzes estaticas e rebuild ao mover/mudar mapa."""
    camera = CameraRect(0.0, 0.0, float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT))
    culler = LightCuller()
    moving = LightSource("player", 100.0, 100.0, 90.0, (1.0, 0.9, 0.6))
    static = LightSource("lamp", 280.0, 100.0, 90.0, (1.0, 0.7, 0.3), flicker_amp=0.08, flicker_speed=7.0)

    first = {s.light.light_id: s for s in culler.select_active((moving, static), camera, 8, 1)}
    assert first["player"].needs_shadow_rebuild is True
    assert first["lamp"].needs_shadow_rebuild is True

    # Quadro 2 sem movimento: ambas cacheadas (mesmo com flicker ativo no lampiao)
    _ = static.effective_intensity(1.25)
    second = {s.light.light_id: s for s in culler.select_active((moving, static), camera, 8, 1)}
    assert second["player"].needs_shadow_rebuild is False
    assert second["lamp"].needs_shadow_rebuild is False

    # Move apenas o jogador acima de LIGHT_MOVE_EPSILON_PX -> lampiao segue em cache!
    moving.x += LIGHT_MOVE_EPSILON_PX + 1.0
    third = {s.light.light_id: s for s in culler.select_active((moving, static), camera, 8, 1)}
    assert third["player"].needs_shadow_rebuild is True
    assert third["lamp"].needs_shadow_rebuild is False
    assert third["lamp"].slot_index == second["lamp"].slot_index

    # Mudanca na geometria de oclusores (versao 1 -> 2) invalida todas as luzes
    fourth = {s.light.light_id: s for s in culler.select_active((moving, static), camera, 8, 2)}
    assert fourth["player"].needs_shadow_rebuild is True
    assert fourth["lamp"].needs_shadow_rebuild is True


def test_occluder_rasterization_matches_3_4_footprint_only() -> None:
    """Confirma que apenas o nucleo estrutural 3/4 bloqueia luz (nao o telhado)."""
    scene = LightingSandboxScene()
    block = scene.blocks[0]
    occ = block.as_occluder()
    grid = rasterize_occluders(LOGICAL_WIDTH, LOGICAL_HEIGHT, (occ,))

    # Dentro da pegada oclusora -> 255
    assert int(grid[occ.y + 1, occ.x + 1]) == OCCLUDER_SOLID_VALUE
    # Acima da pegada (area do telhado) -> 0 (nao bloqueia luz)
    assert int(grid[block.y - 4, block.x + 10]) == 0
    # Parte sul da face frontal -> 0 (recebe luz de lampioes ao sul!)
    assert int(grid[block.y + block.height - 2, block.x + 10]) == 0


def test_explorer_placeholder_collision_and_sliding() -> None:
    """Valida colisao solida contra blocos e deslizamento suave no eixo livre."""
    wall = OccluderBox(100, 100, 40, 20)
    explorer = ExplorerPlaceholder(x=92.0, y=110.0, radius=6.0, speed=100.0)

    # Tenta mover diagonalmente para dentro da parede (direita + baixo): X trava, Y desliza
    explorer.move(1.0, 1.0, 0.1, (wall,))
    assert explorer.x == approx(92.0)
    assert explorer.y > 110.0


def test_light_flicker_modulates_intensity_without_going_negative() -> None:
    """Confirma oscilacao suave de lampiao/lareira sempre >= 0."""
    hearth = LightSource("h", 50.0, 50.0, 80.0, (1.0, 0.5, 0.2), 1.0, LightKind.HEARTH, 0.1, 6.0, 0.0)
    vals = [hearth.effective_intensity(t * 0.2) for t in range(20)]
    assert min(vals) >= 0.89
    assert max(vals) <= 1.11
    assert max(vals) > min(vals)


def test_shader_loader_injects_constant_defines_after_version(tmp_path: pathlib.Path) -> None:
    """Garante que #define constante e injetado logo apos #version 330 core."""
    shader_file = tmp_path / "dummy.frag.glsl"
    shader_file.write_text("#version 330 core\nvoid main() {}\n", encoding="utf-8")
    loader = ShaderLoader(tmp_path)
    out = loader.read_source("dummy.frag.glsl", defines={"PCF_HALF_TAPS": 2})
    lines = out.splitlines()
    assert lines[0] == "#version 330 core"
    assert lines[1] == "#define PCF_HALF_TAPS 2"


def test_day_night_phase_filtering_registry_ambient_and_cache_pruning() -> None:
    """Valida filtragem por fase do dia, LightRegistry, AmbientProfile e limpeza do cache."""
    reg = LightRegistry()
    lamp = LightSource("street_lamp", 120.0, 120.0, 180.0, (1.0, 0.7, 0.3), active_phases=("ENTARDECER", "NOITE"))
    forge = LightSource("forge", 220.0, 120.0, 160.0, (1.0, 0.5, 0.2))
    torch = LightSource("torch", 180.0, 140.0, 200.0, (1.0, 0.85, 0.5), enabled=False)
    for lt in (lamp, forge, torch):
        reg.register(lt)

    assert [lt.light_id for lt in reg.active_lights("TARDE")] == ["forge"]
    assert [lt.light_id for lt in reg.active_lights("NOITE")] == ["street_lamp", "forge"]

    camera = CameraRect(0.0, 0.0, float(LOGICAL_WIDTH), float(LOGICAL_HEIGHT))
    culler = LightCuller()
    night_slots = culler.select_active((lamp, forge, torch), camera, 8, 1, current_phase="NOITE")
    assert {s.light.light_id for s in night_slots} == {"street_lamp", "forge"}

    # De dia o lampiao e descartado e nao permanece como slot fantasma no cache
    day_slots = culler.select_active((lamp, forge, torch), camera, 8, 1, current_phase="TARDE")
    assert [s.light.light_id for s in day_slots] == ["forge"]
    assert len(culler._cache) == 1

    amb = AmbientProfile(rgb=(1.0, 0.9, 0.8), emissive_gain=0.2, intensity=0.5)
    assert amb.effective_rgb == approx((0.5, 0.45, 0.4))
    provider = NullShadowProvider()
    assert provider.shadows_enabled() is False
    provider.sync_occluders((), 1)


def test_open_world_occluder_rasterization_supports_8192_and_sliding_origin() -> None:
    """Confirma rasterizacao de oclusores alem de 960x540 (cidade 8192x8192 e janela movel)."""
    # Cidade 128x128 tiles (8192x8192 px) mapeada em textura R8 512x512 (16 px/texel)
    far_wall = OccluderBox(x=4096, y=4096, width=128, height=64)
    world_grid = rasterize_occluders(512, 512, (far_wall,), origin=(0.0, 0.0), world_size=(8192.0, 8192.0))
    assert int(world_grid[256, 256]) == OCCLUDER_SOLID_VALUE
    assert int(world_grid[255, 256]) == 0
    assert int(world_grid[260, 256]) == 0

    # Janela deslizante centrada no distrito distante (origem 4000, 4000)
    win_grid = rasterize_occluders(256, 256, (far_wall,), origin=(4000.0, 4000.0), world_size=(256.0, 256.0))
    assert int(win_grid[96, 96]) == OCCLUDER_SOLID_VALUE
    assert int(win_grid[10, 10]) == 0


load_tests = make_load_tests(globals())
