"""O que a pessoa procura não pode aparecer no log."""

from __future__ import annotations

import json
import logging

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.observability import JsonFormatter
from app.sources.postgres_erp import PostgresErpSource

pytestmark = pytest.mark.integration


async def test_busca_nao_vai_para_o_log(client, caplog) -> None:
    with caplog.at_level(logging.INFO):
        r = await client.get("/fhir/Patient", params={"name": "marcadordelog", "identifier": "80473217813"})
    assert r.status_code == 200
    linhas = [JsonFormatter().format(r) for r in caplog.records if r.name == "fhir_bridge"]
    assert any(json.loads(linha).get("path") == "/fhir/Patient" for linha in linhas)
    assert not any("marcadordelog" in linha or "80473217813" in linha for linha in linhas)


async def test_erro_do_banco_nao_mostra_os_valores(banco) -> None:
    fonte = PostgresErpSource.from_url(banco)
    try:
        with pytest.raises(DBAPIError) as erro:
            async with fonte.engine.connect() as conn:
                await conn.execute(text("SELECT 1/0 WHERE CAST(:v AS text) IS NOT NULL"), {"v": "marcadordelog"})
        assert "marcadordelog" not in str(erro.value)
    finally:
        await fonte.close()
