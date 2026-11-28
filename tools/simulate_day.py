"""Simulador headless de 24h com NPCs sinteticos, linha do tempo e hash SHA-256."""

from __future__ import annotations

import argparse
import pathlib
import sys
from typing import Any

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.city import CITY_SEED
from config.npc import DEFAULT_INTERACTION_CHECK_STEP_MIN
from config.time import MINUTES_PER_DAY
from src.core.canonical_json import sha256_canonical
from src.core.rng import DeterministicRNG
from src.domain.npc.manager import NPCManager, load_interaction_rules, load_npc_directory
from src.domain.time.clock import GameClock
from src.domain.world.loader import load_city

DEFAULT_CITY_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "city_v1.json"
DEFAULT_POI_PATH: pathlib.Path = ROOT_DIR / "assets" / "maps" / "poi.json"
DEFAULT_RULES_PATH: pathlib.Path = ROOT_DIR / "data" / "interaction_rules.json"
DEFAULT_FIXTURES_DIR: pathlib.Path = ROOT_DIR / "tests" / "fixtures" / "npcs"


def simulate_full_day(
    city_path: pathlib.Path = DEFAULT_CITY_PATH,
    poi_path: pathlib.Path = DEFAULT_POI_PATH,
    rules_path: pathlib.Path = DEFAULT_RULES_PATH,
    npcs_dir: pathlib.Path = DEFAULT_FIXTURES_DIR,
    seed: int = CITY_SEED,
    world_flags: frozenset[str] = frozenset(),
    step_min: int = DEFAULT_INTERACTION_CHECK_STEP_MIN,
) -> tuple[list[dict[str, Any]], str]:
    """Executa simulacao deterministica de 24h retornando (eventos, sha256_canonico).

    Args:
        city_path: Caminho para city_v1.json.
        poi_path: Caminho para poi.json.
        rules_path: Caminho para data/interaction_rules.json.
        npcs_dir: Diretorio de definicoes JSON de NPCs sinteticos.
        seed: Semente raiz para DeterministicRNG.
        world_flags: Flags opcionais ativas (CHUVA, FESTIVAL, ALERTA).
        step_min: Passo em minutos simulados (divisor de 1440).

    Returns:
        Par (lista_de_eventos_canonicos, hexdigest_sha256).
    """
    city = load_city(city_path, poi_path)
    rules = load_interaction_rules(rules_path)
    defs = load_npc_directory(npcs_dir)
    clock = GameClock(start_minute=0.0, day_index=0)
    mgr = NPCManager(city.poi_catalog, rules, DeterministicRNG(seed), defs)
    log = _run_day_steps(mgr, clock, world_flags, step_min)
    return (log, sha256_canonical(log))


def _run_day_steps(
    mgr: NPCManager,
    clock: GameClock,
    world_flags: frozenset[str],
    step_min: int,
) -> list[dict[str, Any]]:
    """Percorre 1440 minutos em passos regulares coletando eventos de estado e sociais."""
    log = mgr.initialize(clock, world_flags)
    steps = MINUTES_PER_DAY // max(1, step_min)
    for _ in range(steps):
        report = clock.jump_minutes(float(step_min))
        log.extend(mgr.on_clock_event(clock, report, world_flags))
    return log


def format_event_line(ev: dict[str, Any]) -> str:
    """Formata um evento do log em linha legivel de timeline 'HH:MM [FASE] ...'."""
    hh, mm = ev["minute"] // 60, ev["minute"] % 60
    if ev["kind"] == "SOCIAL":
        return f"D{ev['day']} {hh:02d}:{mm:02d} [{ev['phase']:10s}] SOCIAL {ev['event_id']} ({ev['npc_a']} <-> {ev['npc_b']}) @ {ev['tile']}"
    return f"D{ev['day']} {hh:02d}:{mm:02d} [{ev['phase']:10s}] {ev['npc_id']:18s} -> {ev['activity_id']:16s} @ {ev['poi_id']} {ev['tile']} ({ev['source']})"


def build_parser() -> argparse.ArgumentParser:
    """Constroi parser CLI do simulador headless de um dia de NPCs."""
    parser = argparse.ArgumentParser(description="Simula 24h headless com NPCs sinteticos e gera hash.")
    parser.add_argument("--flags", default="", help="Flags separadas por virgula (ex.: FESTIVAL,CHUVA).")
    parser.add_argument("--seed", type=int, default=CITY_SEED, help="Semente deterministica.")
    return parser


def main() -> int:
    """Executa simulacao de 24h, imprime timeline completa e hash SHA-256."""
    args = build_parser().parse_args()
    flags = frozenset(f.strip().upper() for f in args.flags.split(",") if f.strip())
    log, digest = simulate_full_day(seed=args.seed, world_flags=flags)
    for ev in log:
        print(format_event_line(ev))
    print(f"\nEventos totais: {len(log)} | Flags: {sorted(flags)} | LOG SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
