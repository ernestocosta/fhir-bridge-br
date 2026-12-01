from datetime import date

import pytest

from app.domain import DateFilter, Paging
from app.fhir.capability import capability_statement
from app.fhir.outcome import InvalidParameter
from app.fhir.params import parse_date, parse_dates, parse_paging, parse_reference, parse_tokens


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("2025-01-31", DateFilter("eq", date(2025, 1, 31), date(2025, 1, 31))),
        ("ge2025-01", DateFilter("ge", date(2025, 1, 1), date(2025, 1, 31))),
        ("le2024", DateFilter("le", date(2024, 1, 1), date(2024, 12, 31))),
        ("lt2024-02", DateFilter("lt", date(2024, 2, 1), date(2024, 2, 29))),
        ("sa2025-03-01T10:00:00-03:00", DateFilter("gt", date(2025, 3, 1), date(2025, 3, 1))),
        ("eb2025-03-01T10:00Z", DateFilter("lt", date(2025, 3, 1), date(2025, 3, 1))),
    ],
)
def test_parse_date(valor: str, esperado: DateFilter) -> None:
    assert parse_date("date", valor) == esperado


@pytest.mark.parametrize("valor", ["xx", "2025-13-01", "2025-02-30", "gx2025", "25-01-01", ""])
def test_parse_date_invalida(valor: str) -> None:
    with pytest.raises(InvalidParameter):
        parse_date("date", valor)


def test_parse_dates_repetido_e_lista() -> None:
    assert len(parse_dates("date", ["ge2025", "le2025-06"])) == 2
    with pytest.raises(InvalidParameter):
        parse_dates("date", ["2025,2026"])


def test_parse_tokens() -> None:
    assert parse_tokens("code", ["http://loinc.org|718-7,8867-4", "|X"]) == [
        ("http://loinc.org", "718-7"),
        (None, "8867-4"),
        (None, "X"),
    ]
    for ruim in (["a|"], ["a,,b"]):
        with pytest.raises(InvalidParameter):
            parse_tokens("code", ruim)


def test_parse_reference() -> None:
    assert parse_reference("patient", "Patient/123", "Patient") == "123"
    assert parse_reference("patient", "123", "Patient") == "123"
    assert parse_reference("patient", "http://x/fhir/Patient/9/", "Patient") == "9"
    for ruim in ("Practitioner/1", " "):
        with pytest.raises(InvalidParameter):
            parse_reference("patient", ruim, "Patient")


def test_parse_paging() -> None:
    assert parse_paging(None, None) == Paging(20, 0)
    assert parse_paging("500", "10") == Paging(100, 10)
    assert parse_paging("0", "") == Paging(0, 0)
    for count, offset in (("x", None), ("-1", None), (None, "y"), (None, "-5")):
        with pytest.raises(InvalidParameter):
            parse_paging(count, offset)


def test_capability_statement() -> None:
    cap = capability_statement("http://x")
    patient = next(r for r in cap["rest"][0]["resource"] if r["type"] == "Patient")
    assert {p["name"] for p in patient["searchParam"]} >= {"identifier", "name", "birthdate", "gender"}
    assert patient["operation"][0]["name"] == "everything"
    pratico = next(r for r in cap["rest"][0]["resource"] if r["type"] == "Practitioner")
    # Practitioner e Organization: listagem paginada, sem parâmetros de filtro
    assert pratico["interaction"] == [{"code": "read"}, {"code": "search-type"}]
    assert {p["name"] for p in pratico["searchParam"]} == {"_count", "_offset"}
    assert patient["supportedProfile"] == ["https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient"]
