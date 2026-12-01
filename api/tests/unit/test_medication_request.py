from decimal import Decimal

import pytest

from app.mappers import map_medication_request
from app.mappers.medication_request import intervalo_do_texto
from app.mappers.terminology import SNOMED
from tests.conftest import notas
from tests.unit.factories import ITEM, com


def test_item_ativo(snapshot) -> None:
    r = map_medication_request(ITEM)
    m = r.resource
    assert m["status"] == "active"
    assert m["intent"] == "order"
    assert m["groupIdentifier"]["value"] == "6000001"
    assert m["authoredOn"] == "2025-11-25T04:29:00-03:00"
    dose = m["dosageInstruction"][0]
    assert dose["timing"]["repeat"] == {"frequency": 1, "period": 12, "periodUnit": "h"}
    assert dose["route"]["coding"][0] == {"system": SNOMED, "code": "47625008", "display": "Intravenous route"}
    assert dose["doseAndRate"][0]["doseQuantity"] == {
        "value": 1,
        "unit": "g",
        "system": "http://unitsofmeasure.org",
        "code": "g",
    }
    assert dose["text"] == "1 G EV 12/12H"
    assert m["dispenseRequest"]["validityPeriod"]["end"] == "2025-11-26T04:29:00-03:00"
    snapshot("medicationrequest_ceftriaxona", {"resource": m, "notes": r.notes_as_dicts()})


@pytest.mark.parametrize(
    ("prescricao", "item", "esperado"),
    [
        ("A", "A", "active"),
        ("A", "S", "stopped"),
        ("S", "A", "stopped"),
        ("F", "A", "completed"),
        ("C", "A", "cancelled"),
        ("C", "S", "cancelled"),
        ("X", "A", "unknown"),
        ("A", None, "unknown"),
    ],
)
def test_status(prescricao: str, item: str | None, esperado: str) -> None:
    r = map_medication_request(com(ITEM, prescription_status_code=prescricao, item_status_code=item))
    assert r.resource["status"] == esperado
    if esperado == "unknown":
        assert any("combinação de status desconhecida" in n for n in notas(r))


@pytest.mark.parametrize(
    ("texto", "horas"),
    [
        ("8/8H", 8),
        ("SN 6/6H", 6),
        ("1X AO DIA", 24),
        ("3X AO DIA", 8),
        ("SE NECESSARIO", None),
        (None, None),
        ("5X AO DIA", None),
    ],
)
def test_intervalo_do_texto(texto: str | None, horas: int | None) -> None:
    assert intervalo_do_texto(texto) == horas


def test_intervalo_nulo_extraido_do_texto() -> None:
    r = map_medication_request(com(ITEM, interval_hours=None, frequency_text="SN 6/6H", as_needed=True))
    dose = r.resource["dosageInstruction"][0]
    assert dose["timing"]["repeat"]["period"] == 6
    assert dose["asNeededBoolean"] is True
    assert any("extraído do texto" in n for n in notas(r))


def test_frequencia_nao_interpretavel() -> None:
    r = map_medication_request(com(ITEM, interval_hours=None, frequency_text="SE NECESSARIO"))
    assert "timing" not in r.resource["dosageInstruction"][0]
    assert any("não interpretável" in n for n in notas(r))


def test_via_e_unidade_desconhecidas_e_duracao() -> None:
    r = map_medication_request(com(ITEM, route_code="XX", dose_unit="CX", duration_days=7, dose=Decimal("2.5")))
    dose = r.resource["dosageInstruction"][0]
    assert dose["route"]["coding"] == [
        {"system": "https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-via-administracao", "code": "XX"}
    ]
    assert dose["doseAndRate"][0]["doseQuantity"] == {"value": 2.5, "unit": "CX"}
    assert dose["timing"]["repeat"]["boundsDuration"]["value"] == 7
    texto = "\n".join(notas(r))
    assert "código 'XX'" in texto and "sem equivalente UCUM" in texto


def test_campos_opcionais_ausentes() -> None:
    m = map_medication_request(
        com(
            ITEM,
            dose=None,
            dose_unit=None,
            route_code=None,
            frequency_text=None,
            interval_hours=None,
            note=None,
            valid_until=None,
            authored_time=None,
            active_ingredient=None,
            strength=None,
        )
    )
    assert m.resource["dosageInstruction"] == [{"sequence": 1}]
    assert "dispenseRequest" not in m.resource
    assert m.resource["authoredOn"] == "2025-11-25"
    assert m.resource["medicationCodeableConcept"]["text"] == "CEFTRIAXONA 1G FA"
