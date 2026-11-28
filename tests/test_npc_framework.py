"""Testes headless do framework de NPCs (0-NPC seguro, agendas, social e simulate_day)."""

from __future__ import annotations

import pathlib

from config.city import CITY_SEED
from config.npc import Availability
from config.time import TimePhase
from src.core.rng import DeterministicRNG
from src.domain.npc.manager import (
    NPCManager,
    load_interaction_rules,
    load_npc_directory,
)
from src.domain.npc.schedule import PoiIndex, ScheduleResolver
from src.domain.npc.social import SocialSystem
from src.domain.time.clock import GameClock
from src.domain.world.loader import load_city
from src.domain.world.validators import bfs_reachable
from tools.simulate_day import simulate_full_day

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
CITY_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "city_v1.json"
POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "poi.json"
RULES_PATH: pathlib.Path = ROOT_DIR / "data" / "interaction_rules.json"
GAME_NPCS_DIR: pathlib.Path = ROOT_DIR / "data" / "npcs"
FIXTURES_DIR: pathlib.Path = ROOT_DIR / "tests" / "fixtures" / "npcs"


def test_npc_manager_works_safely_with_zero_npcs_in_game_directory() -> None:
    """Confirma que data/npcs esta vazio no jogo e NPCManager opera com 0 NPCs sem erro."""
    city = load_city(CITY_PATH, POI_PATH)
    rules = load_interaction_rules(RULES_PATH)
    game_defs = load_npc_directory(GAME_NPCS_DIR)
    assert game_defs == ()

    mgr = NPCManager(city.poi_catalog, rules, DeterministicRNG(CITY_SEED), game_defs)
    clock = GameClock(start_minute=480.0)
    assert mgr.initialize(clock) == []
    rep = clock.jump_minutes(300.0)
    assert mgr.on_clock_event(clock, rep) == []
    assert mgr.states == {}


def test_all_fixtures_resolve_expected_phases_and_reachable_pois() -> None:
    """Valida resolucao esperada por fase e alcancabilidade BFS de todos os location_refs."""
    city = load_city(CITY_PATH, POI_PATH)
    reach = bfs_reachable(city.collision, city.spawn)
    poi_idx = PoiIndex(city.poi_catalog)
    defs = {d.npc_id: d for d in load_npc_directory(FIXTURES_DIR)}
    rng = DeterministicRNG(CITY_SEED)

    phase_minutes = {
        TimePhase.MADRUGADA: 60.0,
        TimePhase.MANHA: 480.0,
        TimePhase.TARDE: 840.0,
        TimePhase.ENTARDECER: 1110.0,
        TimePhase.NOITE: 1320.0,
    }
    for npc_def in defs.values():
        for phase, minute in phase_minutes.items():
            st = ScheduleResolver.resolve(npc_def, GameClock(minute), frozenset(), poi_idx, (), rng)
            assert st.tile in reach, f"{npc_def.npc_id} em {phase}: tile {st.tile} inalcancavel"

    # Checagens semanticas especificas das fixtures
    baker_dawn = ScheduleResolver.resolve(defs["fixture_baker"], GameClock(60.0), frozenset(), poi_idx, (), rng)
    assert baker_dawn.activity_id == "BAKE_BREAD" and baker_dawn.availability is Availability.BUSY
    child_night = ScheduleResolver.resolve(defs["fixture_child"], GameClock(1320.0), frozenset(), poi_idx, (), rng)
    assert child_night.activity_id == "SLEEP" and child_night.availability is Availability.SLEEPING


def test_special_schedule_overrides_regular_schedule_by_flags() -> None:
    """Garante que agendas especiais (FESTIVAL, ALERTA, CHUVA) vencem a agenda regular."""
    city = load_city(CITY_PATH, POI_PATH)
    poi_idx = PoiIndex(city.poi_catalog)
    defs = {d.npc_id: d for d in load_npc_directory(FIXTURES_DIR)}
    rng = DeterministicRNG(CITY_SEED)

    baker_normal = ScheduleResolver.resolve(defs["fixture_baker"], GameClock(1320.0), frozenset(), poi_idx, (), rng)
    baker_fest = ScheduleResolver.resolve(defs["fixture_baker"], GameClock(1320.0), frozenset({"FESTIVAL"}), poi_idx, (), rng)
    assert baker_normal.activity_id == "SLEEP"
    assert baker_fest.activity_id == "WATCH_MOON" and baker_fest.source_schedule == "SPECIAL:festival_plaza"

    guard_alert = ScheduleResolver.resolve(defs["fixture_guard"], GameClock(840.0), frozenset({"ALERTA"}), poi_idx, (), rng)
    assert guard_alert.activity_id == "ALERT_LOCKDOWN"

    child_rain = ScheduleResolver.resolve(defs["fixture_child"], GameClock(480.0), frozenset({"CHUVA"}), poi_idx, (), rng)
    assert child_rain.activity_id == "SHELTER_RAIN"


def test_social_interaction_triggers_only_when_eligible_and_respects_cooldown() -> None:
    """Confirma disparo de interacao somente quando tags/fase/distancia/disponibilidade batem."""
    city = load_city(CITY_PATH, POI_PATH)
    rules = load_interaction_rules(RULES_PATH)
    defs = {d.npc_id: d for d in load_npc_directory(FIXTURES_DIR)}
    poi_idx = PoiIndex(city.poi_catalog)
    rng = DeterministicRNG(CITY_SEED)

    # Noite: estalajadeiro e bebado juntos na taverna -> TOAST elegivel!
    clock = GameClock(1320.0)
    st_inn = ScheduleResolver.resolve(defs["fixture_innkeeper"], clock, frozenset(), poi_idx, (), rng)
    st_drunk = ScheduleResolver.resolve(defs["fixture_drunkard"], clock, frozenset(), poi_idx, (), rng)
    social = SocialSystem(rules)
    ev1 = social.evaluate(clock, defs, {"fixture_innkeeper": st_inn, "fixture_drunkard": st_drunk})
    assert len(ev1) == 1 and ev1[0].event_id == "TOAST"

    # 5 minutos depois ainda em cooldown -> 0 eventos
    clock.jump_minutes(5.0)
    ev_cd = social.evaluate(clock, defs, {"fixture_innkeeper": st_inn, "fixture_drunkard": st_drunk})
    assert ev_cd == ()

    # De madrugada com estalajadeiro dormindo -> 0 eventos
    night_clock = GameClock(60.0)
    st_sleep = ScheduleResolver.resolve(defs["fixture_innkeeper"], night_clock, frozenset(), poi_idx, (), rng)
    st_awake = ScheduleResolver.resolve(defs["fixture_drunkard"], night_clock, frozenset(), poi_idx, (), rng)
    assert social.evaluate(night_clock, defs, {"fixture_innkeeper": st_sleep, "fixture_drunkard": st_awake}) == ()


def test_simulate_day_is_deterministic_across_two_runs() -> None:
    """Garante que dois runs independentes de simulate_day produzem exatamente o mesmo hash."""
    log_a, hash_a = simulate_full_day(CITY_PATH, POI_PATH, RULES_PATH, FIXTURES_DIR, seed=CITY_SEED)
    log_b, hash_b = simulate_full_day(CITY_PATH, POI_PATH, RULES_PATH, FIXTURES_DIR, seed=CITY_SEED)

    assert len(hash_a) == 64
    assert hash_a == hash_b
    assert any(ev["kind"] == "STATE" for ev in log_a)
    assert any(ev["kind"] == "SOCIAL" for ev in log_a)
