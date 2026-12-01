"""Integração com Postgres real.

Usa TEST_DATABASE_URL (um banco descartável). O banco é criado se não
existir, recebe as migrations do Alembic e o seed padrão (seed 20261130).
Sem TEST_DATABASE_URL os testes de integração são pulados.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
RAIZ = Path(__file__).resolve().parents[3]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if TEST_DATABASE_URL:
        return
    pular = pytest.mark.skip(reason="TEST_DATABASE_URL não definida")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(pular)


def _sync_url(url: str) -> str:
    for prefixo in ("postgresql+asyncpg://", "postgresql+psycopg://", "postgres://"):
        if url.startswith(prefixo):
            return "postgresql://" + url[len(prefixo) :]
    return url


@pytest.fixture(scope="session")
def banco() -> str:
    assert TEST_DATABASE_URL
    import psycopg
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    url = _sync_url(TEST_DATABASE_URL)
    info = conninfo_to_dict(url)
    nome = info["dbname"]
    with psycopg.connect(make_conninfo(url, dbname="postgres"), autocommit=True) as admin:
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (nome,)).fetchone():
            admin.execute(f'CREATE DATABASE "{nome}"')

    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(RAIZ / "db" / "alembic.ini"), "upgrade", "head"],
        check=True,
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
    )
    from synthgen.carga import carregar
    from synthgen.gerador import Parametros, gerar

    carregar(gerar(Parametros()), url)
    return url


@pytest.fixture(scope="session")
def sql(banco: str) -> Callable[..., list[tuple[Any, ...]]]:
    """Consulta direta no banco para calcular o resultado esperado."""
    import psycopg

    conexao = psycopg.connect(banco, autocommit=True)

    def executar(consulta: str, *params: Any) -> list[tuple[Any, ...]]:
        return conexao.execute(consulta, params).fetchall()

    return executar


@pytest.fixture(scope="session")
async def app(banco: str) -> AsyncIterator[Any]:
    from app.config import Settings
    from app.main import create_app

    settings = Settings(database_url=banco, rate_limit_per_minute=0, cors_origins="http://localhost:5173")
    aplicacao = create_app(settings)
    async with aplicacao.router.lifespan_context(aplicacao):
        yield aplicacao


@pytest.fixture(scope="session")
async def client(app: Any) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
