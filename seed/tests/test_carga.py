"""Teste de integração: roda só se DATABASE_URL apontar para um Postgres com a migration aplicada."""

import os

import psycopg
import pytest

from synthgen.carga import carregar, normalizar_url
from synthgen.gerador import Parametros, gerar

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL não definida")


def test_normalizar_url() -> None:
    assert normalizar_url("postgresql+asyncpg://u:s@h/db") == "postgresql://u:s@h/db"
    assert normalizar_url("postgres://u:s@h/db") == "postgresql://u:s@h/db"
    assert normalizar_url("postgresql://u:s@h/db") == "postgresql://u:s@h/db"


def test_carga_idempotente() -> None:
    assert DATABASE_URL
    ds = gerar(Parametros(pacientes=40, atendimentos=120))
    primeira = carregar(ds, DATABASE_URL)
    segunda = carregar(ds, DATABASE_URL)
    assert primeira == segunda == ds.contagens()

    with psycopg.connect(normalizar_url(DATABASE_URL)) as conn:
        row = conn.execute("SELECT count(*) FROM erp.atendimento a JOIN erp.paciente p USING (cd_paciente)").fetchone()
        assert row is not None and row[0] == 120
