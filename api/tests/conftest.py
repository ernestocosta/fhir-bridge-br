"""Fixtures compartilhadas: snapshots JSON e fábricas de objetos de domínio."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

SNAPSHOTS = Path(__file__).parent / "snapshots"


@pytest.fixture
def snapshot() -> Callable[[str, Any], None]:
    """Compara com tests/snapshots/<nome>.json. UPDATE_SNAPSHOTS=1 regrava; arquivo ausente é criado."""

    def comparar(nome: str, dados: Any) -> None:
        arquivo = SNAPSHOTS / f"{nome}.json"
        atual = json.dumps(dados, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if os.environ.get("UPDATE_SNAPSHOTS") == "1" or not arquivo.exists():
            SNAPSHOTS.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(atual, encoding="utf-8")
            return
        esperado = arquivo.read_text(encoding="utf-8")
        assert atual == esperado, f"snapshot {nome} mudou (rode com UPDATE_SNAPSHOTS=1 se for intencional)"

    return comparar


def notas(resultado: Any) -> list[str]:
    """Mensagens das notas, para asserts por substring."""
    return [f"{n.severity.value}|{n.element}|{n.message}" for n in resultado.notes]
