from decimal import Decimal

import pytest

from app.mappers import map_observation
from app.mappers.observation import VITAL_SIGNS_PROFILE
from app.mappers.terminology import LOINC
from tests.conftest import notas
from tests.unit.factories import FREQUENCIA, HEMOGLOBINA, PRESSAO, com


def _loinc(recurso: dict) -> list[str]:
    return [c["code"] for c in recurso["code"]["coding"] if c["system"] == LOINC]


def test_pressao_vira_painel_com_componentes(snapshot) -> None:
    r = map_observation(PRESSAO)
    o = r.resource
    assert _loinc(o) == ["85354-9"]
    assert o["meta"]["profile"] == [VITAL_SIGNS_PROFILE]
    assert o["category"][0]["coding"][0]["code"] == "vital-signs"
    assert o["effectiveDateTime"] == "2025-11-25T04:09:00-03:00"
    sistolica, diastolica = o["component"]
    assert sistolica["code"]["coding"][0]["code"] == "8480-6"
    assert sistolica["valueQuantity"] == {
        "value": 142,
        "unit": "mmHg",
        "system": "http://unitsofmeasure.org",
        "code": "mm[Hg]",
    }
    assert diastolica["code"]["coding"][0]["code"] == "8462-4"
    assert diastolica["valueQuantity"]["value"] == 91
    assert "valueQuantity" not in o
    snapshot("observation_pressao", {"resource": o, "notes": r.notes_as_dicts()})


def test_pressao_sem_diastolica_e_sistolica_nula() -> None:
    r = map_observation(com(PRESSAO, components=(), value=None))
    sistolica, diastolica = r.resource["component"]
    assert sistolica["dataAbsentReason"]["coding"][0]["code"] == "unknown"
    assert diastolica["dataAbsentReason"]["coding"][0]["code"] == "unknown"
    assert any("sem diastólica" in n for n in notas(r))


def test_frequencia_cardiaca_converte_unidade() -> None:
    r = map_observation(FREQUENCIA)
    assert _loinc(r.resource) == ["8867-4"]
    assert r.resource["valueQuantity"]["code"] == "/min"
    assert any("'BPM' convertida para UCUM '/min'" in n for n in notas(r))


@pytest.mark.parametrize(
    ("codigo", "loinc", "categoria", "ucum"),
    [
        ("TAX", ["8310-5"], "vital-signs", "Cel"),
        ("SPO2", ["2708-6", "59408-5"], "vital-signs", "%"),
        ("PESO", ["29463-7"], "vital-signs", "kg"),
        ("ALT", ["8302-2"], "vital-signs", "cm"),
        ("FR", ["9279-1"], "vital-signs", "/min"),
        ("HGT", ["2339-0"], "laboratory", "mg/dL"),
        ("DOR", ["72514-3"], "survey", "{score}"),
    ],
)
def test_tabela_de_sinais(codigo: str, loinc: list[str], categoria: str, ucum: str) -> None:
    o = map_observation(com(FREQUENCIA, local_code=codigo, unit=None, value=Decimal("36.5"))).resource
    assert _loinc(o) == loinc
    assert o["category"][0]["coding"][0]["code"] == categoria
    assert o["valueQuantity"]["code"] == ucum
    assert ("meta" in o) is (categoria == "vital-signs")


def test_sinal_cancelado_e_valor_nulo() -> None:
    cancelado = map_observation(com(FREQUENCIA, status_code="S")).resource
    assert cancelado["status"] == "entered-in-error"

    nulo = map_observation(com(FREQUENCIA, value=None))
    assert nulo.resource["status"] == "final"
    assert nulo.resource["dataAbsentReason"]["coding"][0]["code"] == "unknown"
    assert any("dataAbsentReason" in n for n in notas(nulo))


def test_sinal_sem_hora() -> None:
    r = map_observation(com(FREQUENCIA, effective_time=None))
    assert r.resource["effectiveDateTime"] == "2025-11-25"
    assert any("hora da coleta nula" in n for n in notas(r))


def test_exame_liberado(snapshot) -> None:
    r = map_observation(HEMOGLOBINA)
    o = r.resource
    assert _loinc(o) == ["718-7"]
    assert o["status"] == "final"
    assert o["valueQuantity"]["value"] == 13.4
    assert o["issued"] == "2025-11-25T09:30:00-03:00"
    assert o["referenceRange"][0]["low"]["value"] == 12.0
    assert "meta" not in o
    snapshot("observation_hemoglobina", {"resource": o, "notes": r.notes_as_dicts()})


@pytest.mark.parametrize(("status", "esperado"), [("P", "registered"), ("C", "cancelled"), ("Q", "unknown")])
def test_exame_sem_resultado(status: str, esperado: str) -> None:
    o = map_observation(com(HEMOGLOBINA, status_code=status, value=None, issued=None)).resource
    assert o["status"] == esperado
    assert "valueQuantity" not in o and "dataAbsentReason" not in o


def test_exame_textual_vira_snomed() -> None:
    base = com(HEMOGLOBINA, local_code="1080", local_name="SOROLOGIA DENGUE NS1", value=None, unit=None)
    positivo = map_observation(com(base, value_text="REAGENTE"))
    assert positivo.resource["valueCodeableConcept"]["coding"][0]["code"] == "10828004"
    # 1080 não tem LOINC curado: sai só com o código local
    assert _loinc(positivo.resource) == []
    assert any("sem mapeamento LOINC" in n for n in notas(positivo))

    livre = map_observation(com(base, value_text="INDETERMINADO"))
    assert livre.resource["valueString"] == "INDETERMINADO"


def test_codigo_e_unidade_desconhecidos() -> None:
    r = map_observation(com(HEMOGLOBINA, local_code="9999", local_name="EXAME NOVO", unit="UNID/X"))
    o = r.resource
    assert o["code"]["coding"] == [
        {
            "system": "https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-exame",
            "code": "9999",
            "display": "EXAME NOVO",
        }
    ]
    assert o["valueQuantity"] == {"value": 13.4, "unit": "UNID/X"}
    texto = "\n".join(notas(r))
    assert "sem mapeamento LOINC" in texto and "sem equivalente UCUM" in texto
    assert "high" in o["referenceRange"][0] and "unit" not in o["referenceRange"][0]["high"]


def test_codigo_desconhecido_sem_unidade() -> None:
    o = map_observation(
        com(HEMOGLOBINA, local_code="9999", unit=None, reference_low=None, reference_high=None)
    ).resource
    assert o["valueQuantity"] == {"value": 13.4}
    assert "referenceRange" not in o
