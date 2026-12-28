from datetime import date
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event

pytestmark = pytest.mark.integration

CPF = "https://saude.gov.br/fhir/sid/cpf"


def _recursos(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    return [e["resource"] for e in bundle.get("entry", [])]


def _outcome(resposta: Any, status: int, codigo: str) -> None:
    assert resposta.status_code == status
    assert resposta.headers["content-type"].startswith("application/fhir+json")
    corpo = resposta.json()
    assert corpo["resourceType"] == "OperationOutcome"
    assert corpo["issue"][0]["code"] == codigo


@pytest.fixture(scope="module")
def paciente_internado(sql) -> str:
    """Paciente com internação desde 2025, com sinais vitais, diagnóstico e prescrição."""
    linha = sql(
        """SELECT a.cd_paciente FROM erp.atendimento a
            WHERE a.tp_atendimento = 'I' AND a.dt_atendimento >= '2025-01-01'
              AND EXISTS (SELECT 1 FROM erp.diagnostico_atendimento d WHERE d.cd_atendimento = a.cd_atendimento)
            ORDER BY a.cd_atendimento LIMIT 1"""
    )
    return str(linha[0][0])


async def test_health_e_metadata(client) -> None:
    saude = await client.get("/health")
    assert saude.status_code == 200 and saude.json()["database"] == "ok"

    r = await client.get("/fhir/metadata")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/fhir+json")
    cap = r.json()
    assert cap["fhirVersion"] == "4.0.1"
    tipos = {x["type"] for x in cap["rest"][0]["resource"]}
    assert tipos == {
        "Patient",
        "Encounter",
        "Observation",
        "Condition",
        "MedicationRequest",
        "Practitioner",
        "Organization",
    }


async def test_paginacao_de_pacientes(client) -> None:
    r = (await client.get("/fhir/Patient", params={"_count": 5})).json()
    assert r["type"] == "searchset" and r["total"] == 500 and len(r["entry"]) == 5
    relacoes = {link["relation"]: link["url"] for link in r["link"]}
    assert "next" in relacoes and "previous" not in relacoes
    segunda = (await client.get("/fhir/Patient", params={"_count": 5, "_offset": 5})).json()
    assert {x["relation"] for x in segunda["link"]} == {"self", "next", "previous"}
    assert _recursos(segunda)[0]["id"] != _recursos(r)[0]["id"]

    limitado = (await client.get("/fhir/Patient", params={"_count": 500})).json()
    assert len(limitado["entry"]) == 100  # máximo


async def test_busca_por_cpf(client, sql) -> None:
    cpf, cd = sql(
        "SELECT nr_cpf, cd_paciente FROM erp.paciente WHERE nr_cpf IS NOT NULL AND nr_cpf <> '00000000000' "
        "ORDER BY cd_paciente LIMIT 1"
    )[0]
    r = (await client.get("/fhir/Patient", params={"identifier": f"{CPF}|{cpf}"})).json()
    assert r["total"] == 1 and _recursos(r)[0]["id"] == str(cd)
    sem_sistema = (await client.get("/fhir/Patient", params={"identifier": cpf})).json()
    assert sem_sistema["total"] >= 1
    desconhecido = (await client.get("/fhir/Patient", params={"identifier": f"urn:outro|{cpf}"})).json()
    assert desconhecido["total"] == 0


async def test_busca_por_nome_genero_e_nascimento(client, sql) -> None:
    esperado = sql("SELECT count(*) FROM erp.paciente WHERE tp_sexo = 'I'")[0][0]
    r = (await client.get("/fhir/Patient", params={"gender": "unknown", "_count": 100})).json()
    assert r["total"] == esperado
    assert {p["gender"] for p in _recursos(r)} == {"unknown"}

    nomes = (await client.get("/fhir/Patient", params={"name": "conceicao"})).json()
    assert nomes["total"] > 0
    assert all("concei" in p["name"][0]["text"].lower() for p in _recursos(nomes))

    datas = (
        await client.get("/fhir/Patient", params=[("birthdate", "ge2000-01-01"), ("birthdate", "le2000-12-31")])
    ).json()
    assert datas["total"] > 0
    assert all(p["birthDate"].startswith("2000") for p in _recursos(datas))
    _outcome(await client.get("/fhir/Patient", params={"gender": "x"}), 400, "invalid")


async def test_placeholder_de_cpf_nao_vira_identifier(client, sql) -> None:
    cd = sql("SELECT cd_paciente FROM erp.paciente WHERE nr_cpf = '00000000000' ORDER BY 1 LIMIT 1")[0][0]
    r = (await client.get(f"/api/mapping/Patient/{cd}")).json()
    assert CPF not in {i["system"] for i in r["fhir_resource"]["identifier"]}
    assert any("todos os dígitos iguais" in n["message"] for n in r["mapping_notes"])
    assert r["source_rows"][0]["table"] == "ERP.PACIENTE"
    assert r["source_rows"][0]["row"]["NR_CPF"] == "00000000000"


async def test_erros_viram_operation_outcome(client) -> None:
    _outcome(await client.get("/fhir/Patient/999999"), 404, "not-found")
    _outcome(await client.get("/fhir/Patient/abc"), 404, "not-found")
    _outcome(await client.get("/fhir/Observation", params={"date": "xx"}), 400, "invalid")
    _outcome(await client.get("/fhir/Patient", params={"_count": "abc"}), 400, "invalid")
    _outcome(await client.get("/fhir/Patient", params={"_count": "-1"}), 400, "invalid")
    _outcome(await client.get("/fhir/Encounter", params={"status": "bogus"}), 400, "invalid")
    _outcome(await client.get("/fhir/Encounter", params={"patient": "Practitioner/1"}), 400, "invalid")
    _outcome(await client.get("/fhir/Basic"), 404, "not-supported")
    _outcome(await client.get("/fhir/Basic/1"), 404, "not-supported")
    _outcome(await client.get("/api/mapping/Basic/1"), 404, "not-supported")
    _outcome(await client.get("/api/mapping/Patient/999999"), 404, "not-found")
    _outcome(await client.get("/rota/inexistente"), 404, "not-found")


async def test_encounters(client, sql, paciente_internado) -> None:
    r = (await client.get("/fhir/Encounter", params={"patient": paciente_internado, "date": "ge2025-01-01"})).json()
    assert r["total"] > 0
    for e in _recursos(r):
        assert e["subject"]["reference"] == f"Patient/{paciente_internado}"
        assert e["period"]["start"][:10] >= "2025-01-01"

    abertos = sql("SELECT count(*) FROM erp.atendimento WHERE tp_status = 'A'")[0][0]
    em_curso = (await client.get("/fhir/Encounter", params={"status": "in-progress", "_count": 100})).json()
    assert em_curso["total"] == abertos
    internacoes = (await client.get("/fhir/Encounter", params={"class": "IMP", "_count": 3})).json()
    assert {e["class"]["code"] for e in _recursos(internacoes)} == {"IMP"}


async def test_observations(client, paciente_internado) -> None:
    vitais = (
        await client.get(
            "/fhir/Observation",
            params={"patient": f"Patient/{paciente_internado}", "category": "vital-signs", "_count": 100},
        )
    ).json()
    assert vitais["total"] > 0
    for o in _recursos(vitais):
        assert o["category"][0]["coding"][0]["code"] == "vital-signs"
    paineis = [o for o in _recursos(vitais) if o["code"]["coding"][0]["code"] == "85354-9"]
    assert paineis and all(len(o["component"]) == 2 for o in paineis)

    lab = (await client.get("/fhir/Observation", params={"code": "http://loinc.org|718-7", "_count": 5})).json()
    assert lab["total"] > 0
    assert all(o["code"]["coding"][0]["code"] == "718-7" for o in _recursos(lab))

    nada = (
        await client.get("/fhir/Observation", params={"category": "laboratory", "code": "http://loinc.org|8867-4"})
    ).json()
    assert nada["total"] == 0  # frequência cardíaca não é laboratório

    um = _recursos(lab)[0]
    lido = await client.get(f"/fhir/Observation/{um['id']}")
    assert lido.status_code == 200 and lido.json() == um
    mapa = (await client.get(f"/api/mapping/Observation/{um['id']}")).json()
    assert [r["table"] for r in mapa["source_rows"]] == ["ERP.RESULTADO_EXAME", "ERP.EXAME"]


async def test_conditions_e_medication_requests(client, paciente_internado) -> None:
    condicoes = (await client.get("/fhir/Condition", params={"patient": paciente_internado})).json()
    assert condicoes["total"] > 0
    codigo = _recursos(condicoes)[0]["code"]["coding"][0]["code"]
    por_codigo = (await client.get("/fhir/Condition", params={"code": codigo.replace(".", ""), "_count": 3})).json()
    assert all(c["code"]["coding"][0]["code"] == codigo for c in _recursos(por_codigo))

    meds = (await client.get("/fhir/MedicationRequest", params={"patient": paciente_internado, "_count": 100})).json()
    assert meds["total"] > 0
    assert all(m["subject"]["reference"] == f"Patient/{paciente_internado}" for m in _recursos(meds))
    ativos = (await client.get("/fhir/MedicationRequest", params={"status": "active", "_count": 5})).json()
    assert {m["status"] for m in _recursos(ativos)} <= {"active"}
    datados = (await client.get("/fhir/MedicationRequest", params={"authoredon": "ge2026-11-01", "_count": 5})).json()
    assert all(m["authoredOn"][:10] >= "2026-11-01" for m in _recursos(datados))
    _outcome(await client.get("/fhir/MedicationRequest", params={"status": "x"}), 400, "invalid")


async def test_everything_sem_n_mais_1(app, client, paciente_internado, sql) -> None:
    contador = {"n": 0}

    def contar(*_: Any) -> None:
        contador["n"] += 1

    motor = app.state.source.engine.sync_engine
    event.listen(motor, "before_cursor_execute", contar)
    try:
        r = await client.get(f"/fhir/Patient/{paciente_internado}/$everything")
    finally:
        event.remove(motor, "before_cursor_execute", contar)

    assert r.status_code == 200
    # número fixo de consultas, independente de quantos atendimentos/observações o paciente tem
    assert contador["n"] <= 13, contador["n"]

    bundle = r.json()
    recursos = _recursos(bundle)
    assert recursos[0]["resourceType"] == "Patient"
    assert bundle["total"] == len(recursos)
    atendimentos = sql("SELECT count(*) FROM erp.atendimento WHERE cd_paciente = %s", int(paciente_internado))[0][0]
    assert sum(1 for x in recursos if x["resourceType"] == "Encounter") == atendimentos

    # toda referência a Practitioner, Organization, Encounter e Condition resolve dentro do Bundle
    presentes = {f"{x['resourceType']}/{x['id']}" for x in recursos}

    def referencias(no: Any) -> list[str]:
        if isinstance(no, dict):
            proprias = [no["reference"]] if isinstance(no.get("reference"), str) else []
            return proprias + [r for v in no.values() for r in referencias(v)]
        if isinstance(no, list):
            return [r for v in no for r in referencias(v)]
        return []

    for ref in referencias(recursos):
        assert ref in presentes, ref


async def test_leituras_por_id(client, sql) -> None:
    for caminho in ("Practitioner/3001", "Organization/un-1", "Organization/st-11"):
        r = await client.get(f"/fhir/{caminho}")
        assert r.status_code == 200, caminho
    _outcome(await client.get("/fhir/Organization/xx-1"), 404, "not-found")
    enc = sql("SELECT min(cd_atendimento) FROM erp.atendimento")[0][0]
    assert (await client.get(f"/fhir/Encounter/{enc}")).json()["id"] == str(enc)
    cond = sql("SELECT min(cd_diagnostico_atend) FROM erp.diagnostico_atendimento")[0][0]
    assert (await client.get(f"/fhir/Condition/{cond}")).status_code == 200
    item = sql(
        "SELECT min(i.cd_item_prescricao) FROM erp.item_prescricao i JOIN erp.produto p USING (cd_produto) "
        "WHERE p.sn_medicamento = 'S'"
    )[0][0]
    mapa = (await client.get(f"/api/mapping/MedicationRequest/{item}")).json()
    assert [r["table"] for r in mapa["source_rows"]] == ["ERP.ITEM_PRESCRICAO", "ERP.PRESCRICAO", "ERP.PRODUTO"]
    material = sql(
        "SELECT min(i.cd_item_prescricao) FROM erp.item_prescricao i JOIN erp.produto p USING (cd_produto) "
        "WHERE p.sn_medicamento = 'N'"
    )[0][0]
    _outcome(await client.get(f"/fhir/MedicationRequest/{material}"), 404, "not-found")


async def test_cors_e_request_id(client) -> None:
    r = await client.get("/fhir/metadata", headers={"Origin": "http://localhost:5173", "X-Request-ID": "abc123"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert r.headers["x-request-id"] == "abc123"
    bloqueado = await client.get("/fhir/metadata", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in bloqueado.headers


async def test_rate_limit(banco) -> None:
    from app.config import Settings
    from app.main import create_app

    aplicacao = create_app(Settings(database_url=banco, rate_limit_per_minute=3))
    async with (
        aplicacao.router.lifespan_context(aplicacao),
        AsyncClient(transport=ASGITransport(app=aplicacao), base_url="http://test") as c,
    ):
        status = [(await c.get("/fhir/metadata")).status_code for _ in range(4)]
        assert status == [200, 200, 200, 429]
        assert (await c.get("/health")).status_code == 429  # health também conta no limite


def test_data_de_referencia_do_seed() -> None:
    # o seed é fixo em 2026-11-30; se mudar, os testes acima precisam ser revistos
    from synthgen.gerador import Parametros

    assert Parametros().referencia == date(2026, 11, 30)
