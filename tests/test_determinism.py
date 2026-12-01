"""Testes de determinismo absoluto (SplitMix64, Lemire, fork, PYTHONHASHSEED, JSON)."""

from __future__ import annotations

from tests.unit_support import assert_raises, make_load_tests

import os
import subprocess
import sys


from config.city import CITY_SEED, NS_DISTRICT_NORTH, NS_DISTRICT_SOUTH
from src.core.canonical_json import canonical_bytes, canonical_dumps, sha256_canonical
from src.core.rng import DeterministicRNG, mix64


def test_splitmix64_and_lemire_are_deterministic_and_within_bounds() -> None:
    """Confirma reproducao exata com mesma semente e divergencia com semente distinta."""
    a = DeterministicRNG(CITY_SEED)
    b = DeterministicRNG(CITY_SEED)
    c = DeterministicRNG(CITY_SEED + 1)

    seq_a = [a.rand_below(97) for _ in range(200)]
    seq_b = [b.rand_below(97) for _ in range(200)]
    seq_c = [c.rand_below(97) for _ in range(200)]

    assert seq_a == seq_b
    assert seq_a != seq_c
    assert all(0 <= v < 97 for v in seq_a)
    assert mix64(0) != mix64(1)


def test_fork_isolates_districts_completely() -> None:
    """Garante que consumir sorteios no distrito Norte nunca desloca o distrito Sul."""
    root_1 = DeterministicRNG(CITY_SEED)
    north_1 = root_1.fork(NS_DISTRICT_NORTH, 0)
    _ = [north_1.next_u64() for _ in range(50)]
    south_1 = [root_1.fork(NS_DISTRICT_SOUTH, i).randint(1, 1000) for i in range(20)]

    root_2 = DeterministicRNG(CITY_SEED)
    north_2 = root_2.fork(NS_DISTRICT_NORTH, 0)
    _ = [north_2.next_u64() for _ in range(5000)]
    south_2 = [root_2.fork(NS_DISTRICT_SOUTH, i).randint(1, 1000) for i in range(20)]

    assert south_1 == south_2


def test_canonical_json_rejects_floats_and_normalizes_key_order() -> None:
    """Valida rejeicao de float e igualdade de bytes/hash independente da ordem das chaves."""
    d1 = {"b": 2, "a": [1, {"y": "ok", "x": 3}], "c": True}
    d2 = {"c": True, "a": [1, {"x": 3, "y": "ok"}], "b": 2}
    assert canonical_dumps(d1) == canonical_dumps(d2)
    assert canonical_bytes(d1) == canonical_bytes(d2)
    assert sha256_canonical(d1) == sha256_canonical(d2)

    with assert_raises(TypeError):
        canonical_dumps({"bad_float": 1.5})


def test_hash_is_identical_across_subprocesses_with_different_pythonhashseed() -> None:
    """Confirma estabilidade do SHA-256 em processos isolados com PYTHONHASHSEED distintos."""
    script = (
        "from src.core.rng import DeterministicRNG; "
        "from src.core.canonical_json import sha256_canonical; "
        "r = DeterministicRNG(20260417); "
        "data = {'n': [r.fork(2001, i).rand_below(500) for i in range(25)], "
        "'s': r.fork(2003, 0).shuffled(['a', 'b', 'c', 'd', 'e'])}; "
        "print(sha256_canonical(data))"
    )
    hashes: list[str] = []
    for hash_seed in ("1", "424242"):
        env = dict(os.environ, PYTHONHASHSEED=hash_seed)
        proc = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            check=True,
            env=env,
        )
        hashes.append(proc.stdout.strip())
    assert len(hashes[0]) == 64
    assert hashes[0] == hashes[1]


load_tests = make_load_tests(globals())
