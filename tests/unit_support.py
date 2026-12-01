"""Suporte puro de stdlib (unittest) para rodar toda a suite sem pytest, NumPy nem Pillow."""

from __future__ import annotations

import inspect
import math
import pathlib
import struct
import tempfile
import unittest
from contextlib import contextmanager
from typing import Any, Callable, Iterator, Sequence


class Approx:
    """Comparador aproximado em Python puro (math.isclose) para escalares e tuplas."""

    def __init__(self, expected: float | Sequence[float], rel: float = 1e-6, abs: float = 1e-12) -> None:
        self.expected = expected
        self.rel = rel
        self.abs = abs

    def __eq__(self, other: object) -> bool:
        if isinstance(self.expected, (tuple, list)) and isinstance(other, (tuple, list)):
            return len(self.expected) == len(other) and all(
                math.isclose(float(a), float(b), rel_tol=self.rel, abs_tol=self.abs)
                for a, b in zip(other, self.expected)
            )
        if isinstance(other, (int, float)) and isinstance(self.expected, (int, float)):
            return math.isclose(float(other), float(self.expected), rel_tol=self.rel, abs_tol=self.abs)
        return False

    def __repr__(self) -> str:
        return f"approx({self.expected!r})"


def approx(expected: float | Sequence[float], rel: float = 1e-6, abs: float = 1e-12) -> Approx:
    """Retorna comparador aproximado compativel com assercoes ==."""
    return Approx(expected, rel=rel, abs=abs)


@contextmanager
def assert_raises(exc_type: type[BaseException] | tuple[type[BaseException], ...]) -> Iterator[None]:
    """Context manager puro que valida lancamento de excecao esperada."""
    try:
        yield
    except exc_type:
        return
    raise AssertionError(f"Excecao esperada {exc_type} nao foi lancada")


def parametrize(argnames: Sequence[str] | str, argvalues: Sequence[Any]) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorador puro para expandir casos parametrizados no unittest."""
    names = tuple(a.strip() for a in argnames.split(",")) if isinstance(argnames, str) else tuple(argnames)

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        setattr(fn, "_unit_params", (names, list(argvalues)))
        return fn

    return decorator


def _wrap_case(fn: Callable[..., Any], kwargs: dict[str, Any], label: str) -> unittest.TestCase:
    """Cria TestCase de unittest injetando tmp_path temporario quando solicitado."""
    sig = inspect.signature(fn)
    needs_tmp = "tmp_path" in sig.parameters

    def run_fn() -> None:
        if needs_tmp:
            with tempfile.TemporaryDirectory() as td:
                fn(**{**kwargs, "tmp_path": pathlib.Path(td)})
        else:
            fn(**kwargs)

    return unittest.FunctionTestCase(run_fn, description=label)


def make_load_tests(module_globals: dict[str, Any]) -> Callable[..., unittest.TestSuite]:
    """Gera funcao load_tests padrao do unittest descobrindo todas as def test_*."""

    def load_tests(loader: unittest.TestLoader, tests: unittest.TestSuite, pattern: str | None) -> unittest.TestSuite:
        _ = (loader, pattern)
        suite = unittest.TestSuite(tests)
        mod_name = module_globals.get("__name__", "tests")
        for name, obj in list(module_globals.items()):
            if not (name.startswith("test_") and callable(obj)):
                continue
            params = getattr(obj, "_unit_params", None)
            if params is None:
                suite.addTest(_wrap_case(obj, {}, f"{mod_name}.{name}"))
                continue
            argnames, cases = params
            for idx, vals in enumerate(cases):
                tup = vals if len(argnames) > 1 else (vals,)
                suite.addTest(_wrap_case(obj, dict(zip(argnames, tup)), f"{mod_name}.{name}[{idx}]"))
        return suite

    return load_tests


def flip_rows(raw: bytes, width: int, height: int, comps: int) -> bytes:
    """Inverte linhas OpenGL (base->topo) para coordenadas de imagem (topo->base)."""
    stride = width * comps
    return b"".join(raw[y * stride : (y + 1) * stride] for y in range(height - 1, -1, -1))


def pixel_rgb(buf: bytes, width: int, x: int, y: int, comps: int = 4) -> tuple[int, int, int]:
    """Le tripla RGB uint8 na coordenada (x, y) de buffer topo-esquerda."""
    off = (y * width + x) * comps
    return (buf[off], buf[off + 1], buf[off + 2])


def pixel_luma(buf: bytes, width: int, x: int, y: int, comps: int = 4) -> float:
    """Calcula media RGB [0..255] em (x, y) de buffer topo-esquerda."""
    r, g, b = pixel_rgb(buf, width, x, y, comps)
    return (r + g + b) / 3.0


def unpack_f16_flat(raw: bytes) -> tuple[float, ...]:
    """Desempacota buffer binario IEEE-754 float16 (R16F/RGB16F) usando struct nativo."""
    return struct.unpack(f"<{len(raw) // 2}e", raw)
