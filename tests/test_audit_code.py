"""Testes unitarios do auditor AST (corpo <= 10 linhas, docstrings, tipos e ciclos)."""

from __future__ import annotations

from tests.unit_support import make_load_tests

import pathlib

from tools.audit_code import run_audit


def test_audit_detects_body_lines_docstring_type_hint_and_cycle(
    tmp_path: pathlib.Path,
) -> None:
    """Confirma que o auditor detecta todas as categorias obrigatorias de violacao."""
    src = tmp_path / "src"
    domain = src / "domain"
    domain.mkdir(parents=True)

    (src / "mod_a.py").write_text(
        '"""Modulo A."""\n'
        "from src import mod_b\n\n"
        "def too_long(x):\n"
        "    a = x + 1\n"
        "    b = a + 1\n"
        "    c = b + 1\n"
        "    d = c + 1\n"
        "    e = d + 1\n"
        "    f = e + 1\n"
        "    g = f + 1\n"
        "    h = g + 1\n"
        "    i = h + 1\n"
        "    j = i + 1\n"
        "    return j + mod_b.value()\n",
        encoding="utf-8",
    )
    (src / "mod_b.py").write_text(
        '"""Modulo B."""\n'
        "from src import mod_a\n\n"
        "def value() -> int:\n"
        '    """Retorna constante."""\n'
        "    _ = mod_a\n"
        "    return 1\n",
        encoding="utf-8",
    )
    (domain / "bad_domain.py").write_text(
        '"""Dominio com import proibido."""\n'
        "import pygame\n\n"
        "def ping() -> object:\n"
        '    """Usa pygame indevidamente."""\n'
        "    return pygame\n",
        encoding="utf-8",
    )

    violations, file_count, fn_count = run_audit(tmp_path)
    categories = {v.category for v in violations}
    assert file_count == 3
    assert fn_count == 3
    assert "body_lines" in categories
    assert "docstring" in categories
    assert "type_hint" in categories
    assert "layer_isolation" in categories
    assert "circular_import" in categories


def test_audit_detects_direct_circular_import(tmp_path: pathlib.Path) -> None:
    """Confirma deteccao de ciclo direto entre dois modulos internos."""
    src = tmp_path / "src"
    src.mkdir(parents=True)
    (src / "alpha.py").write_text(
        '"""Alpha."""\nimport src.beta\n',
        encoding="utf-8",
    )
    (src / "beta.py").write_text(
        '"""Beta."""\nimport src.alpha\n',
        encoding="utf-8",
    )

    violations, _, _ = run_audit(tmp_path)
    assert any(v.category == "circular_import" for v in violations)


load_tests = make_load_tests(globals())
