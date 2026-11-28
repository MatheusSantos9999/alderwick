"""Serializacao JSON canonica estrita (sem float) e calculo deterministico de SHA-256."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def assert_canonical_types(value: Any, path: str = "$") -> None:
    """Valida recursivamente que o payload contem apenas int, str, bool, None, list e dict.

    Args:
        value: Objeto a validar antes da serializacao canonica.
        path: Caminho simbolico para diagnostico claro de erro.
    """
    if isinstance(value, float):
        raise TypeError(f"Float proibido em serializacao canonica em {path}: {value!r}")
    if isinstance(value, (int, str, bool)) or value is None:
        return
    if isinstance(value, (list, tuple)):
        _validate_sequence(value, path)
    elif isinstance(value, dict):
        _validate_mapping(value, path)
    else:
        raise TypeError(f"Tipo nao canonico em {path}: {type(value).__name__}")


def _validate_sequence(seq: list[Any] | tuple[Any, ...], path: str) -> None:
    """Valida recursivamente todos os itens de uma lista ou tupla canonica."""
    for idx, item in enumerate(seq):
        assert_canonical_types(item, f"{path}[{idx}]")


def _validate_mapping(mapping: dict[Any, Any], path: str) -> None:
    """Valida que todas as chaves do dicionario sao strings e seus valores sao canonicos."""
    for key, val in mapping.items():
        if not isinstance(key, str):
            raise TypeError(f"Chave nao-string em {path}: {key!r}")
        assert_canonical_types(val, f"{path}.{key}")


def canonical_dumps(data: Any) -> str:
    """Serializa estrutura validada em JSON canonico deterministico (UTF-8 ASCII).

    Args:
        data: Estrutura composta apenas por int, str, bool, None, list e dict.

    Returns:
        String JSON com sort_keys=True e separadores compactos fixos.
    """
    assert_canonical_types(data)
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def canonical_bytes(data: Any) -> bytes:
    """Converte estrutura canonica diretamente em bytes UTF-8 estaveis.

    Args:
        data: Estrutura canonica.

    Returns:
        Bytes UTF-8 identicos em qualquer plataforma e PYTHONHASHSEED.
    """
    return canonical_dumps(data).encode("utf-8")


def sha256_canonical(data: Any) -> str:
    """Calcula hash SHA-256 hexadecimal sobre os bytes JSON canonicos.

    Args:
        data: Estrutura canonica a assinar.

    Returns:
        Hexdigest SHA-256 de 64 caracteres minusculos.
    """
    return hashlib.sha256(canonical_bytes(data)).hexdigest()
