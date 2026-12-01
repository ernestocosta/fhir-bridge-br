from datetime import time

import pytest

from app.mappers import map_condition, map_encounter
from app.mappers.terminology import BR_CID10, ICD10
from tests.conftest import notas
from tests.unit.factories import ATENDIMENTO, DIAGNOSTICO, com


def test_encounter_internacao_finalizada(snapshot) -> None:
    r = map_encounter(ATENDIMENTO)
    e = r.resource
    assert e["status"] == "finished"
    assert e["class"]["code"] == "IMP"
    assert e["period"] == {"start": "2025-11-25T03:49:00-03:00", "end": "2025-11-30T10:15:00-03:00"}
    assert e["subject"] == {"reference": "Patient/100002"}
    assert e["serviceProvider"] == {"reference": "Organization/st-11"}
    assert e["hospitalization"]["dischargeDisposition"]["coding"][0]["code"] == "home"
    # principal vem primeiro (rank 1), secundário vira comorbidade
    assert e["diagnosis"][0] == {"condition": {"reference": "Condition/7000001"}, "rank": 1}
    assert e["diagnosis"][1]["use"]["coding"][0]["code"] == "CM"
    snapshot("encounter_internacao", {"resource": e, "notes": r.notes_as_dicts()})


@pytest.mark.parametrize(
    ("status", "classe", "status_fhir", "classe_fhir"),
    [("A", "A", "in-progress", "AMB"), ("F", "U", "finished", "EMER"), ("C", "I", "cancelled", "IMP")],
)
def test_status_e_classe(status: str, classe: str, status_fhir: str, classe_fhir: str) -> None:
    e = map_encounter(com(ATENDIMENTO, status_code=status, class_code=classe)).resource
    assert e["status"] == status_fhir
    assert e["class"]["code"] == classe_fhir


def test_codigos_desconhecidos_usam_fallback() -> None:
    r = map_encounter(com(ATENDIMENTO, status_code="X", class_code="Z", discharge_code="9"))
    assert r.resource["status"] == "unknown"
    assert r.resource["class"]["code"] == "UNK"
    assert r.resource["hospitalization"]["dischargeDisposition"]["coding"][0]["code"] == "oth"
    texto = "\n".join(notas(r))
    assert "código 'X'" in texto and "código 'Z'" in texto and "código '9'" in texto


def test_status_e_classe_nulos() -> None:
    r = map_encounter(com(ATENDIMENTO, status_code="", class_code=""))
    assert r.resource["status"] == "unknown"
    assert r.resource["class"]["code"] == "UNK"


def test_sem_hora_e_sem_alta() -> None:
    r = map_encounter(com(ATENDIMENTO, start_time=None, end_date=None, end_time=None, practitioner_id=None))
    assert r.resource["period"] == {"start": "2025-11-25"}
    assert "participant" not in r.resource
    texto = "\n".join(notas(r))
    assert "precisão de dia" in texto
    assert "finalizado sem data de alta" in texto
    assert "sem prestador" in texto


def test_fuso_configuravel() -> None:
    e = map_encounter(com(ATENDIMENTO, start_time=time(8, 0)), tz="-04:00").resource
    assert e["period"]["start"] == "2025-11-25T08:00:00-04:00"


def test_condition_cid_sem_ponto(snapshot) -> None:
    r = map_condition(DIAGNOSTICO)
    c = r.resource
    codigos = {x["system"]: x["code"] for x in c["code"]["coding"]}
    assert codigos == {ICD10: "J18.9", BR_CID10: "J189"}
    assert c["verificationStatus"]["coding"][0]["code"] == "confirmed"
    assert c["category"][0]["coding"][0]["code"] == "encounter-diagnosis"
    assert "clinicalStatus" not in c
    snapshot("condition_pneumonia", {"resource": c, "notes": r.notes_as_dicts()})


@pytest.mark.parametrize(
    ("cid", "icd"),
    [("I10", "I10"), ("E119", "E11.9"), ("u071", "U07.1"), ("J18.9", "J18.9")],
)
def test_formatacao_cid(cid: str, icd: str) -> None:
    c = map_condition(com(DIAGNOSTICO, cid_code=cid)).resource
    assert c["code"]["coding"][0]["code"] == icd


@pytest.mark.parametrize(
    ("confirmado", "esperado"),
    [("S", "confirmed"), ("N", "provisional"), ("X", "unconfirmed"), (None, None)],
)
def test_verificacao(confirmado: str | None, esperado: str | None) -> None:
    c = map_condition(com(DIAGNOSTICO, verification_code=confirmado, cid_description=None)).resource
    if esperado is None:
        assert "verificationStatus" not in c
    else:
        assert c["verificationStatus"]["coding"][0]["code"] == esperado
    assert c["code"]["text"] == "J18.9"  # sem descrição, cai no próprio código
