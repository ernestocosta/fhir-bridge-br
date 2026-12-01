from app.mappers import map_organization, map_practitioner
from app.mappers.organization import SYSTEM_CNES
from tests.conftest import notas
from tests.unit.factories import HOSPITAL, PRESTADOR, SETOR, com


def test_practitioner(snapshot) -> None:
    r = map_practitioner(PRESTADOR)
    p = r.resource
    assert p["identifier"][0]["system"].endswith("/sid/conselho/crm/pa")
    assert p["identifier"][0]["value"] == "12345"
    assert p["identifier"][1] == {"system": "https://saude.gov.br/fhir/sid/cpf", "value": "52998224725"}
    assert p["gender"] == "male"
    assert p["name"][0]["text"] == "Joao Pedro dos Santos"
    assert p["qualification"][0]["code"]["coding"][0]["code"] == "225125"
    snapshot("practitioner_crm", {"resource": p, "notes": r.notes_as_dicts()})


def test_practitioner_coren_sem_cpf_valido_e_sem_cbo() -> None:
    r = map_practitioner(
        com(
            PRESTADOR,
            council="COREN",
            cpf="00000000000",
            cbo=None,
            specialty=None,
            email=None,
            sex_code=None,
            phone=None,
        )
    )
    p = r.resource
    assert [i["system"].split("/")[-2] for i in p["identifier"]] == ["coren"]
    assert p["identifier"][0]["type"]["coding"][0]["code"] == "RN"
    assert "gender" not in p and "telecom" not in p
    assert p["qualification"][0]["code"] == {"text": "COREN-PA"}
    assert any("identifier de CPF não emitido" in n for n in notas(r))


def test_hospital(snapshot) -> None:
    r = map_organization(HOSPITAL)
    o = r.resource
    assert o["type"][0]["coding"][0]["code"] == "prov"
    assert {"system": SYSTEM_CNES, "value": "9123456"} in o["identifier"]
    assert o["address"][0]["postalCode"] == "66000-000"
    assert o["name"] == "Hospital Sintetico Santa Aurora"
    snapshot("organization_hospital", {"resource": o, "notes": r.notes_as_dicts()})


def test_setor() -> None:
    o = map_organization(SETOR).resource
    assert o["type"][0]["coding"][0]["code"] == "dept"
    assert o["type"][0]["text"] == "Internação"
    assert o["partOf"] == {"reference": "Organization/un-1"}


def test_setor_inativo_e_tipo_desconhecido() -> None:
    r = map_organization(com(SETOR, active=False, department_type_code="Z", part_of_id=None))
    assert r.resource["active"] is False
    assert r.resource["type"][0]["text"] == "Setor"
    assert "partOf" not in r.resource
    texto = "\n".join(notas(r))
    assert "desativado" in texto and "'Z' desconhecido" in texto


def test_hospital_sem_endereco_e_documentos() -> None:
    o = map_organization(
        com(HOSPITAL, cnes=None, cnpj=None, address_line=None, city=None, phone=None, alias=None)
    ).resource
    assert "identifier" not in o and "address" not in o and "telecom" not in o and "alias" not in o
