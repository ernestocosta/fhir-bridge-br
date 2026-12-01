"""Listagem de Practitioner e Organization (usada pelo validador para pegar todos)."""

from typing import Any

import pytest

pytestmark = pytest.mark.integration


def _ids(bundle: dict[str, Any]) -> list[str]:
    return [e["resource"]["id"] for e in bundle.get("entry", [])]


async def test_lista_todos_os_practitioners(client, sql) -> None:
    esperados = [str(r[0]) for r in sql("SELECT cd_prestador FROM erp.prestador ORDER BY cd_prestador")]
    vistos: list[str] = []
    offset = 0
    while True:
        r = (await client.get("/fhir/Practitioner", params={"_count": 30, "_offset": offset})).json()
        assert r["total"] == len(esperados)
        vistos += _ids(r)
        offset += 30
        if offset >= r["total"]:
            break
    assert vistos == esperados
    assert all(e["resource"]["resourceType"] == "Practitioner" for e in r["entry"])


async def test_lista_unidades_e_depois_setores(client, sql) -> None:
    unidades = [f"un-{r[0]}" for r in sql("SELECT cd_unidade FROM erp.unidade ORDER BY 1")]
    setores = [f"st-{r[0]}" for r in sql("SELECT cd_setor FROM erp.setor ORDER BY 1")]
    tudo = (await client.get("/fhir/Organization", params={"_count": 100})).json()
    assert tudo["total"] == len(unidades) + len(setores)
    assert _ids(tudo) == unidades + setores

    # página que atravessa a fronteira entre unidades e setores
    meio = (await client.get("/fhir/Organization", params={"_count": 3, "_offset": len(unidades) - 1})).json()
    assert _ids(meio) == (unidades + setores)[len(unidades) - 1 : len(unidades) + 2]
    alem = (await client.get("/fhir/Organization", params={"_count": 3, "_offset": 999})).json()
    assert alem["total"] == len(unidades) + len(setores) and not alem.get("entry")


async def test_busca_aceita_system_antigo_da_rnds(client, sql) -> None:
    cpf, cns = sql(
        "SELECT nr_cpf, nr_cns FROM erp.paciente WHERE nr_cpf IS NOT NULL AND nr_cpf <> '00000000000' "
        "AND nr_cns IS NOT NULL ORDER BY cd_paciente LIMIT 1"
    )[0]
    for system, valor in (("https://saude.gov.br/sid/cpf", cpf), ("https://saude.gov.br/sid/cns", cns.strip())):
        novo = system.replace("/sid/", "/fhir/sid/")
        antigo = (await client.get("/fhir/Patient", params={"identifier": f"{system}|{valor}"})).json()
        atual = (await client.get("/fhir/Patient", params={"identifier": f"{novo}|{valor}"})).json()
        assert antigo["total"] == atual["total"] >= 1
        assert _ids(antigo) == _ids(atual)
