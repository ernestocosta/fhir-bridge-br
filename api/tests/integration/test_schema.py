"""Estrutura do banco: conteúdo certo, aberta na demonstração e com opção de desligar."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app

pytestmark = pytest.mark.integration


@asynccontextmanager
async def _cliente(banco: str, base: str = "http://localhost:8090", **ajustes) -> AsyncIterator[AsyncClient]:
    app = create_app(Settings(database_url=banco, rate_limit_per_minute=0, **ajustes))
    async with app.router.lifespan_context(app), AsyncClient(transport=ASGITransport(app=app), base_url=base) as c:
        yield c


async def test_mostra_tabelas_chaves_e_destino_fhir(banco) -> None:
    async with _cliente(banco, schema_view=True) as c:
        corpo = (await c.get("/api/schema")).json()
    tabelas = {t["name"]: t for t in corpo["tables"]}
    assert len(tabelas) == 14 and all(t["description"] and t["rows"] for t in tabelas.values())
    assert tabelas["paciente"]["rows"] == 500

    colunas = {c["name"]: c for c in tabelas["atendimento"]["columns"]}
    assert colunas["cd_atendimento"]["primary_key"] and colunas["cd_atendimento"]["required"]
    assert colunas["cd_paciente"]["references"] == {"table": "paciente", "column": "cd_paciente"}
    assert colunas["cd_paciente"]["fhir"] == ["Encounter.subject.reference"]

    paciente = {c["name"]: c for c in tabelas["paciente"]["columns"]}
    assert paciente["nm_paciente"]["fhir"] == ["Patient.name.given", "Patient.name.family"]
    assert paciente["nr_cpf"]["fhir"] == ["Patient.identifier.value"]
    todos = [f for t in tabelas.values() for c in t["columns"] for f in c["fhir"]]
    assert not [f for f in todos if "[" in f or "=" in f]


async def test_abre_no_endereco_publico_sem_linhas_do_banco(banco, monkeypatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    async with _cliente(banco, "https://fhir-bridge-br.vercel.app") as c:
        r = await c.get("/api/schema")
        assert "/api/schema" in (await c.get("/openapi.json")).json()["paths"]
    assert r.status_code == 200
    for t in r.json()["tables"]:
        assert set(t) == {"name", "description", "rows", "columns"} and isinstance(t["rows"], int)
        for c in t["columns"]:
            assert set(c) == {"name", "type", "required", "primary_key", "references", "fhir"}


async def test_desligada_a_rota_nao_existe(banco) -> None:
    async with _cliente(banco, schema_view=False) as c:
        assert (await c.get("/api/schema")).status_code == 404
        assert "/api/schema" not in (await c.get("/openapi.json")).json()["paths"]
