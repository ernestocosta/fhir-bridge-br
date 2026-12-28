"""As ligações do explorador batem com o banco e com o recurso emitido."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.mappers.links import resolve

pytestmark = pytest.mark.integration

# Os mesmos registros de web/src/exemplos.ts (seed padrão)
EXEMPLOS = [
    ("Patient/100270", "NM_PACIENTE"),
    ("Encounter/4000667", "DT_ATENDIMENTO"),
    ("Condition/7000077", "CD_CID"),
    ("Observation/sv-8001420", "VL_SINAL"),
    ("MedicationRequest/6502459", "QT_DOSE"),
    ("Patient/100492", "NR_CPF"),
]


def _conferir(corpo) -> None:
    for link in corpo["links"]:
        assert link["source"] and link["why"]
        assert bool(link["target"]) != bool(link["refused"])
        for origem in link["source"]:
            assert corpo["source_rows"][origem["row"]]["row"][origem["column"]] is not None
        for destino in link["target"]:
            assert resolve(corpo["fhir_resource"], destino) is not None


@pytest.mark.parametrize(("registro", "foco"), EXEMPLOS)
async def test_exemplos_do_explorador_existem(client, registro, foco) -> None:
    corpo = (await client.get(f"/api/mapping/{registro}")).json()
    _conferir(corpo)
    assert any(o["column"] == foco for link in corpo["links"] for o in link["source"])


async def test_exemplo_com_erro_nao_envia_o_cpf(client) -> None:
    corpo = (await client.get("/api/mapping/Patient/100492")).json()
    recusados = [x for x in corpo["links"] if x["refused"]]
    assert [x["source"][0]["column"] for x in recusados] == ["NR_CPF"]


@pytest.mark.parametrize(
    "tipo", ["Patient", "Encounter", "Condition", "Observation", "MedicationRequest", "Practitioner", "Organization"]
)
async def test_ligacoes_valem_para_uma_amostra(client, tipo) -> None:
    bundle = (await client.get(f"/fhir/{tipo}", params={"_count": 40})).json()
    for entrada in bundle["entry"]:
        corpo = (await client.get(f"/api/mapping/{tipo}/{entrada['resource']['id']}")).json()
        _conferir(corpo)
        assert corpo["links"], entrada["resource"]["id"]


async def test_mascara_ligada_esconde_em_todas_as_respostas(banco, sql) -> None:
    from app.config import Settings
    from app.main import create_app

    cpf, fone = sql("SELECT nr_cpf, nr_celular FROM erp.paciente WHERE cd_paciente = 100270")[0]
    app = create_app(Settings(database_url=banco, rate_limit_per_minute=0, mask_documents=True))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c,
    ):
        for rota in ("/fhir/Patient/100270", "/fhir/Patient/100270/$everything", "/api/mapping/Patient/100270"):
            texto = (await c.get(rota)).text
            assert cpf not in texto and fone not in texto
            assert f"{cpf[:3]}******{cpf[-2:]}" in texto


async def test_sessao_do_banco_e_somente_leitura(app) -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    async with app.state.source.engine.connect() as conn:
        with pytest.raises(DBAPIError, match="read-only"):
            await conn.execute(text("CREATE TABLE erp.nao_pode (x int)"))
