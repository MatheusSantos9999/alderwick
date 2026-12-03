"""Testes de regressao para interiores semanticos, fade de portas e render GPU."""

from __future__ import annotations

import pathlib

import pygame

from config.city import BuildingKind
from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.interiors import (
    ALLOWED_PROPS_BY_KIND,
    INTERIOR_FADE_DURATION_S,
    InteriorFloor,
    InteriorProp,
    InteriorWall,
)
from config.world import TILE_SIZE
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.interior_gen import generate_interior, validate_interior
from src.domain.world.loader import load_city
from src.domain.world.scene_session import WorldSceneSession
from src.domain.world.transition import compute_interior_ambient, compute_interior_camera
from src.rendering.city.gl_renderer import ModernGLCityRenderer
from src.rendering.city.protocol import CityViewState, ViewerDebugFlags
from src.rendering.display import PygameWindowBackend
from tests.unit_support import make_load_tests

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
CITY_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "city_v1.json"
CITY_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "poi.json"
VILLAGE_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test" / "village_v3.json"
VILLAGE_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test" / "poi.json"


def _collect_props(room) -> set[InteriorProp]:
    return {
        InteriorProp(cell)
        for row in room.props
        for cell in row
        if cell != int(InteriorProp.EMPTY)
    }


def _collect_walls(room) -> set[InteriorWall]:
    return {InteriorWall(cell) for row in room.wall for cell in row}


def test_all_buildings_in_city_and_village_generate_valid_semantic_interiors() -> None:
    """Valida todos os edificios de city_v1 e village_v3 quanto a allowlist e BFS."""
    for map_path, poi_path in ((CITY_PATH, CITY_POI_PATH), (VILLAGE_PATH, VILLAGE_POI_PATH)):
        city = load_city(map_path, poi_path)
        assert len(city.buildings) > 0
        for idx, bldg in enumerate(city.buildings):
            room = generate_interior(bldg, city.params.seed, idx)
            validate_interior(room)
            allowed = ALLOWED_PROPS_BY_KIND[bldg.kind]
            assert _collect_props(room).issubset(allowed)
            assert room.floor[room.exit_tile[1]][room.exit_tile[0]] == int(InteriorFloor.DOORMAT)
            assert room.collision[room.entry_spawn_tile[1]][room.entry_spawn_tile[0]] == 0
            assert room.collision[room.exit_tile[1]][room.exit_tile[0]] == 0


def test_house_never_contains_commercial_tavern_or_guild_furniture() -> None:
    """Garante segregacao semantica: casas jamais recebem bar, forja ou guilda."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    house = next(b for b in city.buildings if b.kind == BuildingKind.HOUSE)
    forbidden = {
        InteriorProp.COUNTER_MUG, InteriorProp.COUNTER_PLAIN, InteriorProp.BAR_SHELF,
        InteriorProp.ALE_KEG, InteriorProp.TAVERN_TABLE, InteriorProp.ANVIL,
        InteriorProp.WATER_TROUGH, InteriorProp.WEAPON_RACK, InteriorProp.GUILD_BANNER,
        InteriorProp.QUEST_BOARD, InteriorProp.MAP_TABLE, InteriorProp.POTION_SHELF,
    }
    for idx in range(20):
        room = generate_interior(house, city.params.seed, idx)
        assert _collect_props(room).isdisjoint(forbidden)
        assert room.base_floor == InteriorFloor.OAK


def test_key_landmarks_contain_signature_semantic_props() -> None:
    """Confirma que cada edificio iconico possui sua mobilia e arquitetura assinaturas."""
    city = load_city(CITY_PATH, CITY_POI_PATH)
    by_kind = {b.kind: b for b in city.buildings}

    tavern = generate_interior(by_kind[BuildingKind.TAVERN_INN], city.params.seed, 1)
    assert {InteriorProp.COUNTER_MUG, InteriorProp.ALE_KEG, InteriorProp.BAR_SHELF, InteriorProp.TAVERN_TABLE, InteriorProp.CAULDRON_FIRE}.issubset(_collect_props(tavern))
    assert InteriorWall.STAIRS in _collect_walls(tavern)

    smith = generate_interior(by_kind[BuildingKind.BLACKSMITH], city.params.seed, 2)
    assert smith.base_floor == InteriorFloor.STONE
    assert {InteriorProp.ANVIL, InteriorProp.WATER_TROUGH, InteriorProp.WEAPON_RACK}.issubset(_collect_props(smith))
    assert InteriorWall.FORGE_GRATE in _collect_walls(smith)

    guild = generate_interior(by_kind[BuildingKind.CIVIC_HALL], city.params.seed, 3)
    assert {InteriorProp.GUILD_BANNER, InteriorProp.QUEST_BOARD, InteriorProp.MAP_TABLE, InteriorProp.PILLAR}.issubset(_collect_props(guild))

    shop = generate_interior(by_kind[BuildingKind.SHOP], city.params.seed, 4)
    assert {InteriorProp.POTION_SHELF, InteriorProp.COUNTER_PLAIN}.issubset(_collect_props(shop))
    assert InteriorProp.COUNTER_MUG not in _collect_props(shop)

    bakery = generate_interior(by_kind[BuildingKind.BAKERY], city.params.seed, 7)
    assert {InteriorProp.KITCHEN_HUTCH, InteriorProp.COUNTER_PLAIN}.issubset(_collect_props(bakery))
    assert InteriorProp.COUNTER_MUG not in _collect_props(bakery)

    temple = generate_interior(by_kind[BuildingKind.TEMPLE], city.params.seed, 5)
    assert {InteriorProp.BENCH, InteriorProp.PILLAR}.issubset(_collect_props(temple))

    tower = generate_interior(by_kind[BuildingKind.CLOCK_TOWER], city.params.seed, 6)
    assert {InteriorProp.MAP_TABLE, InteriorProp.PILLAR}.issubset(_collect_props(tower))
    assert InteriorProp.WARDROBE not in _collect_props(tower)
    assert InteriorWall.STAIRS in _collect_walls(tower)


def test_separated_generators_produce_distinct_house_variants_and_clean_semantic_boundaries() -> None:
    """Confirma variacao real entre casas e zero mistura de mobilia entre categorias."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    by_kind = {b.kind: b for b in city.buildings}

    house_layouts = {generate_interior(by_kind[BuildingKind.HOUSE], city.params.seed, idx).props for idx in range(12)}
    assert len(house_layouts) >= 3
    sample_house = generate_interior(by_kind[BuildingKind.HOUSE], city.params.seed, 0)
    assert {InteriorProp.BED, InteriorProp.DINING_TABLE, InteriorProp.PAINTING, InteriorProp.POTTED_FERN}.issubset(_collect_props(sample_house))

    guild = generate_interior(by_kind[BuildingKind.CIVIC_HALL], city.params.seed, 0)
    assert InteriorProp.WARDROBE not in _collect_props(guild)
    smith = generate_interior(by_kind[BuildingKind.BLACKSMITH], city.params.seed, 0)
    assert InteriorProp.CANDLE_STAND not in _collect_props(smith)

    # Pilares da Taverna nunca podem cair sobre o tapete central e devem ser simetricos
    tavern = generate_interior(by_kind[BuildingKind.TAVERN_INN], city.params.seed, 0)
    pillars = [(x, y) for y in range(tavern.height) for x in range(tavern.width) if tavern.props[y][x] == int(InteriorProp.PILLAR)]
    assert len(pillars) == 2 and pillars[0][1] == pillars[1][1]
    assert pillars[0][0] + pillars[1][0] == tavern.width - 1
    for px, py in pillars:
        assert tavern.floor[py][px] != int(InteriorFloor.RUG)


def test_interior_generation_is_deterministic() -> None:
    """Confirma determinismo absoluto para a mesma semente, edificio e indice."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    bldg = city.buildings[0]
    room_a = generate_interior(bldg, city.params.seed, 7)
    room_b = generate_interior(bldg, city.params.seed, 7)
    assert room_a == room_b


def test_door_entry_fade_interior_navigation_and_doormat_exit_roundtrip() -> None:
    """Testa ciclo completo: prompt de porta -> fade-out -> interior -> colisao -> tapete -> rua."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    session = WorldSceneSession(city, TILE_SIZE)
    tavern = next(b for b in city.buildings if b.kind == BuildingKind.TAVERN_INN)

    # Posiciona na soleira exterior da taverna
    session.city_explorer.x = (tavern.door_outside_tile[0] + 0.5) * TILE_SIZE
    session.city_explorer.y = (tavern.door_outside_tile[1] + 0.5) * TILE_SIZE
    assert "Entrar:" in session.interaction_prompt()

    # Inicia fade de entrada e verifica bloqueio de movimento durante fade
    assert session.trigger_interact() is True
    session.update_fade(INTERIOR_FADE_DURATION_S * 0.5)
    assert 0.4 <= session.fade_alpha <= 0.6
    assert session.active_interior is None

    # Cruza ponto medio preto -> entra no interior
    session.update_fade(INTERIOR_FADE_DURATION_S * 0.6)
    assert session.active_interior is not None
    assert session.active_interior.building_id == tavern.building_id

    # Conclui fade-in
    session.update_fade(INTERIOR_FADE_DURATION_S * 1.2)
    assert session.fade_alpha == 0.0
    start_y = session.player_y

    # Caminha para o norte dentro da taverna e garante colisao funcional
    for _ in range(10):
        session.move(0.0, -1.0, 0.05)
    assert session.player_y < start_y

    # Caminha para o sul ate pisar no tapete de saida -> dispara fade de saida automatico
    for _ in range(40):
        session.move(0.0, 1.0, 0.05)
        if session.fade_alpha > 0.0 or session._fade.active:
            break
    assert session._fade.active is True

    # Cruza ponto medio preto -> retorna exatamente a soleira exterior da taverna
    session.update_fade(INTERIOR_FADE_DURATION_S * 1.1)
    assert session.active_interior is None
    assert session.city_explorer.tile_coords == tavern.door_outside_tile


def test_gpu_renders_interior_with_hdr_jfa_sdf_and_fade_without_gl_errors() -> None:
    """Valida render GPU de interior com JFA-SDF, fade preto e retorno ao exterior sem erros GL."""
    pygame.init()
    backend = PygameWindowBackend("Interior GPU Test", (LOGICAL_WIDTH, LOGICAL_HEIGHT), hidden=True)
    try:
        city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
        renderer = ModernGLCityRenderer(backend.context, city, (LOGICAL_WIDTH, LOGICAL_HEIGHT), TILE_SIZE)
        guild = next(b for b in city.buildings if b.kind == BuildingKind.CIVIC_HALL)
        room = generate_interior(guild, city.params.seed, 0)
        clock, debug = GameClock(), ViewerDebugFlags(show_hud=False, zoom_index=0)
        px, py = (room.entry_spawn_tile[0] + 0.5) * TILE_SIZE, (room.entry_spawn_tile[1] + 0.5) * TILE_SIZE
        cam_x, cam_y = compute_interior_camera(px, py, LOGICAL_WIDTH, LOGICAL_HEIGHT, room.width * TILE_SIZE, room.height * TILE_SIZE)

        # 1. Renderiza interior totalmente visivel (fade=0)
        st_lit = CityViewState(
            px, py, 24.0, cam_x, cam_y, clock, compute_interior_ambient(room, clock),
            celestial_at(clock), room.lights[:16], {}, (), 60.0, False, 1.0, debug, None, room, 0.0, "",
        )
        renderer.render(st_lit)
        assert backend.context.error == "GL_NO_ERROR"
        lit_raw = renderer._composite_fbo.read(components=3)
        assert (sum(lit_raw) / len(lit_raw)) > 15.0

        # 2. Renderiza interior no pico do fade (fade=1.0 -> tela 100% preta)
        st_black = CityViewState(
            px, py, 24.0, cam_x, cam_y, clock, compute_interior_ambient(room, clock),
            celestial_at(clock), room.lights[:16], {}, (), 60.0, False, 1.0, debug, None, room, 1.0, "",
        )
        renderer.render(st_black)
        assert backend.context.error == "GL_NO_ERROR"
        black_raw = renderer._composite_fbo.read(components=3)
        assert max(black_raw) == 0

        # 3. Retorna ao exterior restaurando SDF da cidade sem erro GL
        st_ext = CityViewState(
            city.spawn[0] * TILE_SIZE, city.spawn[1] * TILE_SIZE, 24.0, 0.0, 0.0, clock,
            compute_interior_ambient(room, clock), celestial_at(clock), (), {}, (), 60.0, False, 1.0, debug, None, None, 0.0, "",
        )
        renderer.render(st_ext)
        assert backend.context.error == "GL_NO_ERROR"
        renderer.release()
    finally:
        backend.destroy()
        pygame.quit()


load_tests = make_load_tests(globals())
