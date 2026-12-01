from datetime import date

import pytest

from app.mappers import map_patient
from app.mappers.patient import BR_CORE_PATIENT, SYSTEM_CNS, SYSTEM_CPF, SYSTEM_PRONTUARIO
from tests.conftest import notas
from tests.unit.factories import PACIENTE, com


def _ids(recurso: dict) -> dict[str, str]:
    return {i["system"]: i["value"] for i in recurso.get("identifier", [])}


def test_paciente_completo(snapshot) -> None:
    r = map_patient(PACIENTE)
    p = r.resource
    assert p["resourceType"] == "Patient"
    assert p["meta"]["profile"] == [BR_CORE_PATIENT]
    assert _ids(p) == {SYSTEM_PRONTUARIO: "100002", SYSTEM_CPF: "52998224725", SYSTEM_CNS: "127398590140003"}
    assert p["gender"] == "female"
    assert p["birthDate"] == "2003-04-12"
    assert p["name"][0] == {
        "use": "official",
        "text": "Maria Novaes da Silva Dias",
        "family": "Dias",
        "given": ["Maria", "Novaes", "da", "Silva"],
    }
    assert {t["value"] for t in p["telecom"]} == {"+55 91 3498-7803", "+55 91 98830-7450", "maria.dias56@example.com"}
    assert p["address"][0]["postalCode"] == "66776-612"
    assert p["address"][0]["line"] == ["Vereda Pacheco", "3274", "Apto 125"]
    assert p["maritalStatus"]["coding"][0]["code"] == "D"
    assert p["contact"][0]["name"]["text"] == "Bella Oliveira Azevedo"
    assert "deceasedBoolean" not in p and "deceasedDateTime" not in p
    snapshot("patient_completo", {"resource": p, "notes": r.notes_as_dicts()})


@pytest.mark.parametrize(
    ("cpf", "motivo"),
    [
        ("00000000000", "todos os dígitos iguais"),
        ("11111111111", "todos os dígitos iguais"),
        ("52998224726", "dígito verificador inválido"),
        ("123", "3 dígitos"),
    ],
)
def test_cpf_invalido_nao_emite_identifier(cpf: str, motivo: str) -> None:
    r = map_patient(com(PACIENTE, cpf=cpf))
    assert SYSTEM_CPF not in _ids(r.resource)
    assert any("identifier:cpf" in n and motivo in n for n in notas(r))


def test_cpf_duplicado_emite_com_warning() -> None:
    r = map_patient(com(PACIENTE, cpf_shared=True))
    assert _ids(r.resource)[SYSTEM_CPF] == "52998224725"
    assert any(n.startswith("warning|Patient.identifier:cpf|CPF duplicado") for n in notas(r))


def test_cpf_nulo_gera_nota_informativa() -> None:
    r = map_patient(com(PACIENTE, cpf=None))
    assert SYSTEM_CPF not in _ids(r.resource)
    assert any("CPF não informado" in n for n in notas(r))


@pytest.mark.parametrize(
    ("sexo", "esperado"),
    [("M", "male"), ("F", "female"), ("I", "unknown"), ("m", "male")],
)
def test_genero(sexo: str, esperado: str) -> None:
    assert map_patient(com(PACIENTE, sex_code=sexo)).resource["gender"] == esperado


def test_sexo_ignorado_registra_adr() -> None:
    r = map_patient(com(PACIENTE, sex_code="I"))
    assert any("ADR 0004" in n for n in notas(r))


def test_sexo_nulo_omite_gender() -> None:
    r = map_patient(com(PACIENTE, sex_code=None))
    assert "gender" not in r.resource
    assert any("gender omitido" in n for n in notas(r))


def test_sexo_desconhecido_usa_fallback_unknown() -> None:
    r = map_patient(com(PACIENTE, sex_code="X"))
    assert r.resource["gender"] == "unknown"
    assert any(n.startswith("warning|Patient.gender|código 'X'") for n in notas(r))


def test_nascimento_nulo_omite_birthdate() -> None:
    r = map_patient(com(PACIENTE, birth_date=None))
    assert "birthDate" not in r.resource
    assert any("birthDate omitido" in n for n in notas(r))


def test_obito_com_data() -> None:
    r = map_patient(com(PACIENTE, deceased=True, death_date=date(2026, 3, 1), active=False))
    assert r.resource["deceasedDateTime"] == "2026-03-01"
    assert "deceasedBoolean" not in r.resource
    assert r.resource["active"] is False


def test_obito_sem_data() -> None:
    r = map_patient(com(PACIENTE, deceased=True, death_date=None))
    assert r.resource["deceasedBoolean"] is True
    assert "deceasedDateTime" not in r.resource
    assert any("deceasedBoolean=true" in n for n in notas(r))


def test_cns_provisorio_e_invalido() -> None:
    provisorio = map_patient(com(PACIENTE, cns="826018159083011"))
    assert _ids(provisorio.resource).get(SYSTEM_CNS) == "826018159083011"
    assert any("CNS provisório" in n for n in notas(provisorio))

    invalido = map_patient(com(PACIENTE, cns="127398590140004"))
    assert SYSTEM_CNS not in _ids(invalido.resource)
    assert any("identifier de CNS não emitido" in n for n in notas(invalido))


def test_estado_civil_desconhecido_vira_nullflavor() -> None:
    r = map_patient(com(PACIENTE, marital_status_code="Z"))
    assert r.resource["maritalStatus"]["coding"][0]["code"] == "UNK"
    assert any("ConceptMap estado-civil" in n for n in notas(r))


def test_campos_opcionais_ausentes() -> None:
    minimo = com(
        PACIENTE,
        social_name=None,
        cpf=None,
        cns=None,
        mother_name=None,
        marital_status_code=None,
        phone=None,
        mobile=None,
        email=None,
        street=None,
        number=None,
        complement=None,
        district=None,
        city=None,
        state=None,
        postal_code=None,
    )
    p = map_patient(minimo).resource
    for ausente in ("telecom", "address", "maritalStatus", "contact"):
        assert ausente not in p
    assert [i["system"] for i in p["identifier"]] == [SYSTEM_PRONTUARIO]


def test_nome_social_e_telefone_fora_do_padrao() -> None:
    r = map_patient(com(PACIENTE, social_name="ALEX", phone="3222"))
    assert r.resource["name"][1] == {"use": "usual", "text": "Alex"}
    assert any("telefone fora do padrão" in n for n in notas(r))
