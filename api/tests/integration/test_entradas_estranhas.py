"""Nenhuma entrada do cliente pode virar erro 500."""

from __future__ import annotations

from urllib.parse import quote

import pytest

pytestmark = pytest.mark.integration

VALORES = [
    "\x00", "a\x00b", "%", "_", "\\", "'", "²", "٣", "-1", "9" * 19, "9" * 30, "9" * 5000, "1e5", " ", "😀",
    "|", "|x", "x|", "http://loinc.org|²", ",", "Patient/²", "Patient/" + "9" * 30, "0000", "9999-12-31", "2025-02-30",
]  # fmt: skip
PARAMETROS = {
    "Patient": ["identifier", "name", "birthdate", "gender", "_count", "_offset"],
    "Encounter": ["patient", "date", "status", "class", "_offset"],
    "Observation": ["patient", "category", "code", "date", "_offset"],
    "Condition": ["patient", "code", "_offset"],
    "MedicationRequest": ["patient", "status", "authoredon", "_offset"],
    "Practitioner": ["_count", "_offset"],
    "Organization": ["_count", "_offset"],
}


@pytest.mark.parametrize("tipo", PARAMETROS)
async def test_entrada_estranha_nunca_vira_500(client, tipo) -> None:
    for valor in VALORES:
        for parametro in PARAMETROS[tipo]:
            r = await client.get(f"/fhir/{tipo}", params={parametro: valor})
            assert r.status_code < 500, (parametro, valor[:30])
        for prefixo in ("", "sv-", "ex-", "un-", "st-"):
            for base in ("/fhir", "/api/mapping"):
                r = await client.get(f"{base}/{tipo}/{prefixo}{quote(valor[:100], safe='')}")
                assert r.status_code < 500, (base, prefixo, valor[:30])


@pytest.mark.parametrize("curinga", ["%", "_", "\\"])
async def test_curinga_na_busca_por_nome_nao_traz_todo_mundo(client, curinga) -> None:
    assert (await client.get("/fhir/Patient", params={"name": curinga})).json()["total"] == 0
    assert (await client.get("/fhir/Patient", params={"name": "porto"})).json()["total"] > 0


@pytest.mark.parametrize(
    "rota", ["/fhir/Patient/100270", "/fhir/Patient", "/fhir/metadata", "/api/mapping/Patient/100270"]
)
async def test_head_responde_como_get_sem_corpo(client, rota) -> None:
    r = await client.head(rota)
    assert r.status_code == 200 and r.content == b""
