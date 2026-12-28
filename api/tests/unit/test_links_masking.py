"""Ligações campo a campo e máscara de documentos."""

from __future__ import annotations

from app.fhir.masking import mask, mask_resource, mask_row, mask_text
from app.mappers.common import SYSTEM_CPF
from app.mappers.links import build_links, resolve


def test_resolve_aceita_indice_e_seletor() -> None:
    r = {"telecom": [{"system": "email", "value": "a"}, {"system": "phone", "use": "home", "value": "b"}]}
    assert resolve(r, "telecom[0].value") == ("telecom[0].value", "a")
    assert resolve(r, "telecom[use=home,system=phone].value") == ("telecom[1].value", "b")
    for ausente in ("telecom[5].value", "telecom[use=x].value", "name", "telecom[0].value[0]", "telecom.value"):
        assert resolve(r, ausente) is None


def test_ligacao_so_existe_com_valor_nos_dois_lados() -> None:
    linhas = [("ERP.PACIENTE", {"CD_PACIENTE": 1, "TP_SEXO": None, "NM_BAIRRO": "MARCO", "DS_EMAIL": " "})]
    links = build_links({"resourceType": "Patient", "identifier": [{"value": "1"}]}, linhas)
    assert [(x["source"], x["target"]) for x in links] == [
        ([{"row": 0, "column": "CD_PACIENTE"}], ["identifier[0].value"])
    ]


def test_cpf_recusado_vira_ligacao_sem_destino() -> None:
    links = build_links({"resourceType": "Patient"}, [("PACIENTE", {"NR_CPF": "00000000000"})])
    assert links[0]["target"] == [] and links[0]["refused"] == "identifier"
    assert links[0]["why"].startswith("CPF com todos os dígitos iguais. ")


def test_tipo_sem_regras_devolve_lista_vazia() -> None:
    assert build_links({"resourceType": "Basic"}, []) == []


def test_mask_esconde_o_meio_e_preserva_a_forma() -> None:
    assert mask("80473217813") == "804******13"
    assert mask("+55 91 98496-8682") == "+55 9* *****-**82"
    assert mask("00000000000") == "00000000000"


def test_mask_nas_linhas_no_recurso_e_nas_notas() -> None:
    linha = {"NR_CPF": "80473217813", "NR_CNS": None, "NM_PACIENTE": "ANA 80473217813"}
    assert mask_row(linha)["NR_CPF"] == "804******13"
    assert mask_text("número '80473217813' recusado", [linha]) == "número '804******13' recusado"
    recurso = {
        "identifier": [{"system": SYSTEM_CPF, "value": "80473217813"}, {"system": "x", "value": "100270"}],
        "telecom": [{"system": "phone", "value": "9131795878"}, {"system": "email", "value": "a@example.com"}],
    }
    novo = mask_resource(recurso)
    assert [i["value"] for i in novo["identifier"]] == ["804******13", "100270"]
    assert [t["value"] for t in novo["telecom"]] == ["913*****78", "a@example.com"]
    assert recurso["identifier"][0]["value"] == "80473217813"
