"""Regressões dos erros apontados pelo HL7 FHIR Validator na primeira execução (validator/REPORT.md).

Cada teste corresponde a uma mensagem de severidade "error" do relatório e
garante que o mapper não volte a produzi-la.
"""

from datetime import date, time
from typing import Any

import pytest

from app.mappers import (
    map_condition,
    map_encounter,
    map_medication_request,
    map_observation,
    map_organization,
    map_patient,
    map_practitioner,
)
from app.mappers.common import LOCAL_NS
from app.mappers.patient import BR_CORE_PATIENT, SYSTEM_CNS, SYSTEM_CPF
from tests.conftest import notas
from tests.unit.factories import (
    ATENDIMENTO,
    DIAGNOSTICO,
    FREQUENCIA,
    HEMOGLOBINA,
    HOSPITAL,
    ITEM,
    PACIENTE,
    PRESSAO,
    PRESTADOR,
    SETOR,
    com,
)

V2_0203 = "http://terminology.hl7.org/CodeSystem/v2-0203"


def _uris(no: Any) -> list[str]:
    """Todos os valores de `system` (identifiers e codings) dentro do recurso."""
    if isinstance(no, dict):
        proprio = [no["system"]] if isinstance(no.get("system"), str) and "://" in no["system"] else []
        return proprio + [u for v in no.values() for u in _uris(v)]
    if isinstance(no, list):
        return [u for v in no for u in _uris(v)]
    return []


# "Example URLs are not allowed in this context" (Patient, Practitioner, Observation, MedicationRequest)
@pytest.mark.parametrize(
    "recurso",
    [
        map_patient(PACIENTE).resource,
        map_practitioner(PRESTADOR).resource,
        map_practitioner(com(PRESTADOR, council="COREN")).resource,
        map_organization(HOSPITAL).resource,
        map_organization(SETOR).resource,
        map_encounter(ATENDIMENTO).resource,
        map_condition(DIAGNOSTICO).resource,
        map_observation(PRESSAO).resource,
        map_observation(FREQUENCIA).resource,
        map_observation(HEMOGLOBINA).resource,
        map_medication_request(ITEM).resource,
    ],
    ids=lambda r: f"{r['resourceType']}-{r['id']}",
)
def test_nenhum_system_usa_dominio_de_exemplo(recurso: dict[str, Any]) -> None:
    uris = _uris(recurso)
    assert uris
    assert not [u for u in uris if "example.org" in u or "example.com" in u or "example.net" in u]


def test_namespace_local_nao_e_de_exemplo() -> None:
    assert "example" not in LOCAL_NS
    assert LOCAL_NS.startswith("https://")


# Patient: canonical do BR Core e fatias identifier:cpf / identifier:cns
def test_patient_declara_canonical_do_br_core() -> None:
    p = map_patient(PACIENTE).resource
    assert p["meta"]["profile"] == ["https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient"]
    assert p["meta"]["profile"][0] == BR_CORE_PATIENT


def test_patient_identifiers_seguem_as_fatias_do_br_core() -> None:
    ids = {i["system"]: i for i in map_patient(PACIENTE).resource["identifier"]}
    cpf, cns = ids[SYSTEM_CPF], ids[SYSTEM_CNS]
    assert SYSTEM_CPF == "https://saude.gov.br/fhir/sid/cpf"
    assert SYSTEM_CNS == "https://saude.gov.br/fhir/sid/cns"
    assert cpf["use"] == "official" and cpf["type"]["coding"][0] == {
        "system": V2_0203,
        "code": "TAX",
        "display": "Tax ID number",
    }
    assert cns["use"] == "official" and cns["type"]["coding"][0] == {
        "system": V2_0203,
        "code": "HC",
        "display": "Health Card Number",
    }


# "Constraint failed: br-core-pat-2: Sem CPF, o CNS é obrigatório"
def test_sem_cpf_nem_cns_nao_declara_br_core() -> None:
    r = map_patient(com(PACIENTE, cpf="11111111111", cns=None))
    assert "meta" not in r.resource
    assert {i["system"] for i in r.resource["identifier"]} & {SYSTEM_CPF, SYSTEM_CNS} == set()
    assert any(n.startswith("warning|Patient.meta.profile|") and "br-core-pat-2" in n for n in notas(r))


@pytest.mark.parametrize(("cpf", "cns"), [("52998224725", None), (None, "127398590140003")])
def test_cpf_ou_cns_basta_para_declarar_br_core(cpf: str | None, cns: str | None) -> None:
    r = map_patient(com(PACIENTE, cpf=cpf, cns=cns))
    assert r.resource["meta"]["profile"] == [BR_CORE_PATIENT]
    assert not any("Patient.meta.profile" in n for n in notas(r))


def test_sem_sexo_nao_declara_br_core() -> None:
    # gender é 1..1 no br-core-patient; sexo nulo continua omitido (ADR 0004)
    r = map_patient(com(PACIENTE, sex_code=None))
    assert "gender" not in r.resource and "meta" not in r.resource
    assert any("gender 1..1" in n for n in notas(r))


# "Wrong Display Name '<descrição em português>' for http://hl7.org/fhir/sid/icd-10#..."
def test_cid10_internacional_sem_display_em_portugues() -> None:
    codings = {c["system"]: c for c in map_condition(DIAGNOSTICO).resource["code"]["coding"]}
    assert "display" not in codings["http://hl7.org/fhir/sid/icd-10"]
    br = codings["http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10"]
    assert br["display"] == DIAGNOSTICO.cid_description


# "Constraint failed: per-1: 'If present, start SHALL have a lower value than end'"
def test_periodo_no_mesmo_dia_com_uma_hora_so_fica_com_precisao_de_dia() -> None:
    dia = date(2026, 8, 17)
    r = map_encounter(com(ATENDIMENTO, start_date=dia, start_time=None, end_date=dia, end_time=time(18, 28)))
    assert r.resource["period"] == {"start": "2026-08-17", "end": "2026-08-17"}
    assert any(n.startswith("info|Encounter.period|") for n in notas(r))

    invertido = map_encounter(com(ATENDIMENTO, start_date=dia, start_time=time(8, 0), end_date=dia, end_time=None))
    assert invertido.resource["period"] == {"start": "2026-08-17", "end": "2026-08-17"}


def test_periodo_comparavel_nao_e_alterado() -> None:
    dia = date(2026, 8, 17)
    com_horas = map_encounter(
        com(ATENDIMENTO, start_date=dia, start_time=time(8, 0), end_date=dia, end_time=time(18, 28))
    ).resource["period"]
    assert com_horas == {"start": "2026-08-17T08:00:00-03:00", "end": "2026-08-17T18:28:00-03:00"}
    # dias diferentes: a comparação é determinada mesmo com precisões diferentes
    outro_dia = map_encounter(
        com(ATENDIMENTO, start_date=dia, start_time=None, end_date=date(2026, 8, 20), end_time=time(9, 0))
    ).resource["period"]
    assert outro_dia == {"start": "2026-08-17", "end": "2026-08-20T09:00:00-03:00"}


# "Unknown code 'A90' in the CodeSystem 'http://hl7.org/fhir/sid/icd-10' version '2019-covid-expanded'"
@pytest.mark.parametrize("cid", ["A90", "A91"])
def test_cid_so_da_edicao_brasileira_nao_vai_para_icd10(cid: str) -> None:
    r = map_condition(com(DIAGNOSTICO, cid_code=cid, cid_description="Dengue [dengue clássico]"))
    codings = r.resource["code"]["coding"]
    brcid10 = "http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10"
    assert codings == [{"system": brcid10, "code": cid, "display": "Dengue [dengue clássico]"}]
    assert any(n.startswith("warning|Condition.code|") and "A97" in n for n in notas(r))


def test_cid_comum_continua_nos_dois_sistemas() -> None:
    sistemas = [c["system"] for c in map_condition(DIAGNOSTICO).resource["code"]["coding"]]
    assert sistemas == ["http://hl7.org/fhir/sid/icd-10", "http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10"]


def test_observation_sem_performer_fica_registrada_nas_notas() -> None:
    # aviso aceito (ADR 0012): sem profissional na origem, performer fica de fora e a nota explica
    r = map_observation(com(HEMOGLOBINA, performer_id=None))
    assert "performer" not in r.resource
    assert "info|Observation.performer|sem profissional na origem: performer omitido (ADR 0012)" in notas(r)
    assert not any("Observation.performer" in n for n in notas(map_observation(HEMOGLOBINA)))
