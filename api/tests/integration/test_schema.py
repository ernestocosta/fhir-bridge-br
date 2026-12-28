"""Estrutura do banco: conteúdo certo no computador local, inexistente em qualquer outro lugar."""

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


@pytest.mark.parametrize("base", ["http://localhost:5173", "http://127.0.0.1", "http://[::1]:8090", "http://LOCALHOST"])
async def test_responde_nos_enderecos_locais(banco, base) -> None:
    async with _cliente(banco, base, schema_view=True) as c:
        assert (await c.get("/api/schema")).status_code == 200


@pytest.mark.parametrize(
    "base",
    [
        "https://fhir-bridge-br.vercel.app",
        "http://192.168.0.10:5173",
        "http://localhost.exemplo.com",
        "http://x.ngrok.app",
    ],
)
async def test_some_fora_do_computador_mesmo_ligada(banco, base) -> None:
    async with _cliente(banco, base, schema_view=True) as c:
        r = await c.get("/api/schema")
        assert r.status_code == 404 and "paciente" not in r.text


async def test_proxy_publico_apontando_para_localhost_tambem_e_barrado(banco) -> None:
    async with _cliente(banco, schema_view=True) as c:
        r = await c.get("/api/schema", headers={"X-Forwarded-Host": "exemplo.com"})
    assert r.status_code == 404


async def test_vem_desligada_e_nao_existe_na_vercel(banco, monkeypatch) -> None:
    async with _cliente(banco) as c:
        assert (await c.get("/api/schema")).status_code == 404
    monkeypatch.setenv("VERCEL", "1")
    async with _cliente(banco, schema_view=True) as c:
        assert (await c.get("/api/schema")).status_code == 404
        assert "/api/schema" not in (await c.get("/openapi.json")).json()["paths"]
