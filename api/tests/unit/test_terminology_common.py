from datetime import date, datetime, time
from decimal import Decimal

import pytest

from app.mappers.common import cep, compact, decimal_json, fhir_datetime, fhir_instant, human_name, nome_proprio
from app.mappers.documentos import cns_provisorio, motivo_cns_invalido, motivo_cpf_invalido
from app.mappers.notes import MappingNote, Notes, Severity
from app.mappers.terminology import (
    ENCOUNTER_STATUS,
    GENDER,
    ROUTE,
    cid_com_ponto,
    cid_sem_ponto,
    local_codes_for_category,
    local_codes_for_loinc,
    medication_status_pairs,
    observation_code,
)


def test_conceptmap_reverse_para_buscas() -> None:
    assert GENDER.reverse(["male"]) == ("M",)
    assert set(GENDER.reverse(["unknown"])) == {"I"}
    assert ENCOUNTER_STATUS.reverse(["finished", "cancelled"]) == ("F", "C")
    assert ENCOUNTER_STATUS.reverse(["planned"]) == ()


def test_conceptmap_sem_fallback_omite() -> None:
    notes = Notes()
    assert ROUTE.translate("XX", notes, "route", "ITEM.DS_VIA") is None
    assert "elemento omitido" in notes.items[0].message
    assert ROUTE.translate(None, notes, "route", "x") is None
    assert len(notes.items) == 1  # nulo não gera nota


def test_categorias_e_loinc() -> None:
    vitais = dict(local_codes_for_category("vital-signs"))
    assert set(vitais["vital"] or ()) == {"PAS", "PAD", "FC", "FR", "TAX", "SPO2", "PESO", "ALT"}
    lab = local_codes_for_category("laboratory")
    assert ("lab", None) in lab and ("vital", ("HGT",)) in lab
    assert local_codes_for_category("survey") == [("vital", ("DOR",))]
    assert local_codes_for_category("imaging") == []
    assert local_codes_for_loinc("8480-6") == [("vital", ("PAS",))]
    assert local_codes_for_loinc("8462-4") == [("vital", ("PAS", "PAD"))]
    assert local_codes_for_loinc("718-7") == [("lab", ("1001",))]
    assert local_codes_for_loinc("0000-0") == []
    assert observation_code("vital", "pas") is not None
    assert observation_code("lab", "1080") is None


def test_status_de_medicamento_reverso() -> None:
    assert medication_status_pairs(["active"]) == (("A", "A"),)
    assert set(medication_status_pairs(["stopped"])) == {("A", "S"), ("S", "A"), ("S", "S"), ("F", "S")}
    assert medication_status_pairs(["draft"]) == ()


def test_cid() -> None:
    assert cid_com_ponto("j189") == "J18.9"
    assert cid_com_ponto("I10") == "I10"
    assert cid_sem_ponto("J18.9") == "J189"


def test_datas() -> None:
    assert fhir_datetime(None, time(1, 2)) is None
    assert fhir_datetime(date(2026, 1, 2), None) == "2026-01-02"
    assert fhir_datetime(date(2026, 1, 2), time(13, 5)) == "2026-01-02T13:05:00-03:00"
    assert fhir_instant(None) is None
    assert fhir_instant(datetime(2026, 1, 2, 3, 4, 5)) == "2026-01-02T03:04:05-03:00"


def test_nomes() -> None:
    assert nome_proprio("ANA DA SILVA E SOUZA") == "Ana da Silva e Souza"
    assert nome_proprio("DE PAULA") == "De Paula"  # partícula no início fica maiúscula
    assert human_name("MADONNA") == {"use": "official", "text": "Madonna", "given": ["Madonna"]}


def test_utilitarios() -> None:
    assert cep("66776612") == "66776-612"
    assert cep("123") == "123"
    assert cep(None) is None
    assert decimal_json(Decimal("120")) == 120
    assert decimal_json(Decimal("36.50")) == 36.5
    assert compact({"a": None, "b": [], "c": {"d": None}, "e": [None, {"f": ""}], "g": 0}) == {"g": 0}


@pytest.mark.parametrize(
    ("cns", "motivo"),
    [
        ("127398590140003", None),
        ("12739859014000", "14 dígitos"),
        ("327398590140003", "não é 1, 2, 7, 8 ou 9"),
        ("127398590140004", "dígito verificador"),
    ],
)
def test_cns(cns: str, motivo: str | None) -> None:
    resultado = motivo_cns_invalido(cns)
    assert resultado is None if motivo is None else motivo in (resultado or "")


def test_documentos_auxiliares() -> None:
    assert motivo_cpf_invalido("529.982.247-25") is None
    assert cns_provisorio("826018159083011")
    assert not cns_provisorio("127398590140003")


def test_notas() -> None:
    notes = Notes()
    notes.error("X", "falhou")
    assert notes.freeze() == (MappingNote(Severity.ERROR, "X", "falhou"),)
    assert notes.items[0].to_dict() == {"severity": "error", "element": "X", "message": "falhou"}
