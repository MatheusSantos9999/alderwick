"""Testes de regressao para os 30 cidadaos, rotinas cidade-interior e dialogos."""

from __future__ import annotations

from tests.unit_support import make_load_tests

import pathlib

import pygame

from config.citizens import EXPECTED_CITIZEN_COUNT
from config.city import BuildingKind
from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH
from config.world import TILE_SIZE
from src.domain.npc.citizens import CitizenPopulation
from src.domain.npc.dialogue import DialogueController
from src.domain.npc.manager import load_interaction_rules
from src.domain.time.ambient import ambient_at
from src.domain.time.celestial import celestial_at
from src.domain.time.clock import GameClock
from src.domain.world.interior_gen import generate_interior
from src.domain.world.loader import load_city
from src.domain.world.transition import compute_interior_ambient, compute_interior_camera
from src.rendering.city.gl_renderer import ModernGLCityRenderer
from src.rendering.city.protocol import CityViewState, ViewerDebugFlags
from src.rendering.display import PygameWindowBackend

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
CITY_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "city_v1.json"
CITY_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "poi.json"
VILLAGE_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test" / "village_v3.json"
VILLAGE_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "village_test" / "poi.json"
RULES_PATH: pathlib.Path = ROOT_DIR / "data" / "interaction_rules.json"


def test_thirty_citizens_load_deterministically_on_both_maps_without_overlaps() -> None:
    """Valida 30 cidadaos distintos, sem sobreposicao externa ou interna nas 5 fases."""
    rules = load_interaction_rules(RULES_PATH)
    phase_mins = (60.0, 480.0, 840.0, 1110.0, 1320.0)
    for map_path, poi_path in ((CITY_PATH, CITY_POI_PATH), (VILLAGE_PATH, VILLAGE_POI_PATH)):
        city = load_city(map_path, poi_path)
        rooms = {b.building_id: generate_interior(b, city.params.seed, i) for i, b in enumerate(city.buildings)}
        for minute in phase_mins:
            clock = GameClock(start_minute=minute)
            pop = CitizenPopulation(city, rules, city.params.seed, clock)
            assert len(pop.states) == EXPECTED_CITIZEN_COUNT
            out_cits = pop.visible_in_exterior()
            out_tiles = [c.tile for c in out_cits]
            assert len(out_tiles) == len(set(out_tiles))
            for tx, ty in out_tiles:
                assert city.collision[ty][tx] == 0
            indoor_total = 0
            for bid, room in rooms.items():
                in_cits = pop.visible_in_interior(room)
                indoor_total += len(in_cits)
                in_tiles = [c.tile for c in in_cits]
                assert len(in_tiles) == len(set(in_tiles))
                for pt in in_tiles:
                    assert room.collision[pt[1]][pt[0]] == 0
                    assert pt not in (room.entry_spawn_tile, room.exit_tile, room.interact_tile)
            assert len(out_cits) + indoor_total == EXPECTED_CITIZEN_COUNT


def test_citizens_follow_daily_routines_between_home_work_streets_and_tavern() -> None:
    """Confirma mudancas reais de rotina (trabalho, rua, taverna a noite e sono)."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    rules = load_interaction_rules(RULES_PATH)
    tavern = next(b for b in city.buildings if b.kind == BuildingKind.TAVERN_INN)
    smith = next(b for b in city.buildings if b.kind == BuildingKind.BLACKSMITH)
    bakery = next(b for b in city.buildings if b.kind == BuildingKind.BAKERY)

    # Madrugada (01:00): Marta assando pao na padaria; Bram dormindo em casa
    c_dawn = GameClock(start_minute=60.0)
    pop_dawn = CitizenPopulation(city, rules, city.params.seed, c_dawn)
    assert pop_dawn.building_of("cit_03_marta") == bakery.building_id
    assert pop_dawn.states["cit_01_bram"].activity_id == "SLEEP"

    # Manha (08:00): Bram na taverna, Durin na ferraria, Guarda Rian ao ar livre no portao sul
    c_morn = GameClock(start_minute=480.0)
    pop_morn = CitizenPopulation(city, rules, city.params.seed, c_morn)
    assert pop_morn.building_of("cit_01_bram") == tavern.building_id
    assert pop_morn.building_of("cit_02_durin") == smith.building_id
    assert pop_morn.building_of("cit_13_rian") is None

    # Entardecer (19:00): Durin e trabalhadores confraternizam dentro da taverna (>= 8 pessoas)
    rep = c_morn.jump_minutes(660.0)
    pop_morn.on_clock_event(c_morn, rep)
    tav_room = generate_interior(tavern, city.params.seed, 0)
    assert pop_morn.building_of("cit_02_durin") == tavern.building_id
    assert len(pop_morn.visible_in_interior(tav_room)) >= 8


def test_dialogue_controller_contextual_pages_advance_and_sleep_lines() -> None:
    """Testa abertura contextual por fase, avanco de paginas, fechamento e sono."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    rules = load_interaction_rules(RULES_PATH)
    dlg = DialogueController()

    # Manha com Bram acordado
    clock_day = GameClock(start_minute=480.0)
    pop_day = CitizenPopulation(city, rules, city.params.seed, clock_day)
    dlg.open(pop_day.blueprints["cit_01_bram"], pop_day.states["cit_01_bram"], clock_day)
    assert dlg.is_open
    v0 = dlg.view()
    assert v0 is not None and v0.speaker_name == "Bram" and v0.page_count == 3 and v0.page_index == 0
    assert "servindo no balcao" in v0.text.lower()
    assert dlg.advance() is True and dlg.view().page_index == 1  # type: ignore[union-attr]
    assert dlg.advance() is True and dlg.view().page_index == 2  # type: ignore[union-attr]
    assert dlg.advance() is False and not dlg.is_open

    # Madrugada com Bram dormindo
    clock_night = GameClock(start_minute=60.0)
    pop_night = CitizenPopulation(city, rules, city.params.seed, clock_night)
    dlg.open(pop_night.blueprints["cit_01_bram"], pop_night.states["cit_01_bram"], clock_night)
    v_sleep = dlg.view()
    assert v_sleep is not None and "Zzz" in v_sleep.text
    dlg.close()
    assert not dlg.is_open


def test_nearby_citizen_detection_works_across_bar_counter_and_on_streets() -> None:
    """Confirma que o jogador consegue conversar com Bram atraves do balcao e com Rian na rua."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    rules = load_interaction_rules(RULES_PATH)
    clock = GameClock(start_minute=480.0)
    pop = CitizenPopulation(city, rules, city.params.seed, clock)

    # Interior: jogador diante do balcao da Taverna alcanca Bram atras do balcao
    tavern = next(b for b in city.buildings if b.kind == BuildingKind.TAVERN_INN)
    tav_room = generate_interior(tavern, city.params.seed, 0)
    px = (tav_room.interact_tile[0] + 0.5) * TILE_SIZE
    py = (tav_room.interact_tile[1] + 0.5) * TILE_SIZE
    hit_in = pop.find_nearby_citizen(px, py, tav_room, float(TILE_SIZE))
    assert hit_in is not None and hit_in[0].npc_id == "cit_01_bram"

    # Exterior: jogador ao lado do Guarda Rian encontra Rian
    rian = next(c for c in pop.visible_in_exterior() if c.npc_id == "cit_13_rian")
    hit_out = pop.find_nearby_citizen((rian.tile[0] + 0.5) * TILE_SIZE, (rian.tile[1] + 1.0) * TILE_SIZE, None, float(TILE_SIZE))
    assert hit_out is not None and hit_out[0].npc_id == "cit_13_rian"


def test_gpu_renders_citizens_nameplates_and_dialogue_without_gl_errors() -> None:
    """Valida renderizacao GPU de cidadaos externos/internos e caixa de dialogo com GL_NO_ERROR."""
    pygame.init()
    backend = PygameWindowBackend("Citizens GPU Test", (LOGICAL_WIDTH, LOGICAL_HEIGHT), hidden=True)
    try:
        city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
        rules = load_interaction_rules(RULES_PATH)
        renderer = ModernGLCityRenderer(backend.context, city, (LOGICAL_WIDTH, LOGICAL_HEIGHT), TILE_SIZE)
        clock = GameClock(start_minute=480.0)
        pop = CitizenPopulation(city, rules, city.params.seed, clock)
        dlg = DialogueController()
        dlg.open(pop.blueprints["cit_01_bram"], pop.states["cit_01_bram"], clock)
        debug = ViewerDebugFlags(show_hud=True, zoom_index=0)

        # Renderiza interior com Bram + caixa de dialogo
        tavern = next(b for b in city.buildings if b.kind == BuildingKind.TAVERN_INN)
        room = generate_interior(tavern, city.params.seed, 0)
        px, py = (room.interact_tile[0] + 0.5) * TILE_SIZE, (room.interact_tile[1] + 0.5) * TILE_SIZE
        cam_x, cam_y = compute_interior_camera(px, py, LOGICAL_WIDTH, LOGICAL_HEIGHT, room.width * TILE_SIZE, room.height * TILE_SIZE)
        st = CityViewState(
            px, py, 24.0, cam_x, cam_y, clock, compute_interior_ambient(room, clock), celestial_at(clock),
            room.lights[:16], pop.states, (), 60.0, False, 1.0, debug, None, room, 0.0, "",
            pop.visible_in_interior(room), dlg.view(),
        )
        renderer.render(st)
        assert backend.context.error == "GL_NO_ERROR"

        # Renderiza exterior com cidadaos visiveis
        st_ext = CityViewState(
            city.spawn[0] * TILE_SIZE, city.spawn[1] * TILE_SIZE, 24.0, 0.0, 0.0, clock,
            ambient_at(clock), celestial_at(clock), (), pop.states, pop.last_social_events,
            60.0, False, 1.0, debug, None, None, 0.0, "", pop.visible_in_exterior(), None,
        )
        renderer.render(st_ext)
        assert backend.context.error == "GL_NO_ERROR"
        renderer.release()
    finally:
        backend.destroy()
        pygame.quit()


def test_citizens_walk_continuously_with_astar_avoiding_walls_and_pausing_in_dialogue() -> None:
    """Confirma que NPCs realmente andam via A*, nunca atravessam paredes e pausam no dialogo."""
    city = load_city(VILLAGE_PATH, VILLAGE_POI_PATH)
    rules = load_interaction_rules(RULES_PATH)
    clock = GameClock(start_minute=480.0)
    pop = CitizenPopulation(city, rules, city.params.seed, clock)

    start_pos = {c.npc_id: (c.world_tile_x, c.world_tile_y) for c in pop.visible_in_exterior()}
    paused_id = "cit_13_rian"
    for _ in range(180):
        pop.step(0.05, active_room=None, paused_npc_id=paused_id)
    end_cits = pop.visible_in_exterior()
    moved = [
        c.npc_id for c in end_cits
        if abs(c.world_tile_x - start_pos[c.npc_id][0]) + abs(c.world_tile_y - start_pos[c.npc_id][1]) > 0.4
    ]
    assert len(moved) >= 5, f"Esperava varios NPCs caminhando, mas so moveram: {moved}"
    rian = next(c for c in end_cits if c.npc_id == paused_id)
    assert (rian.world_tile_x, rian.world_tile_y) == start_pos[paused_id]
    for c in end_cits:
        tx, ty = c.tile
        assert city.collision[ty][tx] == 0

    # Em interiores, dorminhocos nao andam e atendente permanece alcancavel no balcao
    tavern = next(b for b in city.buildings if b.kind == BuildingKind.TAVERN_INN)
    room = generate_interior(tavern, city.params.seed, 0)
    clock_eve = GameClock(start_minute=1110.0)
    pop_eve = CitizenPopulation(city, rules, city.params.seed, clock_eve)
    eve_start = {c.npc_id: (c.world_tile_x, c.world_tile_y) for c in pop_eve.visible_in_interior(room)}
    for _ in range(200):
        pop_eve.step(0.05, active_room=room)
    eve_end = pop_eve.visible_in_interior(room)
    for c in eve_end:
        assert room.collision[c.tile[1]][c.tile[0]] == 0
    assert any(
        abs(c.world_tile_x - eve_start[c.npc_id][0]) + abs(c.world_tile_y - eve_start[c.npc_id][1]) > 0.25
        for c in eve_end
    )


load_tests = make_load_tests(globals())
