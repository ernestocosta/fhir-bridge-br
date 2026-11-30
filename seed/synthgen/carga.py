"""Carga do dataset no Postgres via COPY (rápido e transacional)."""

from __future__ import annotations

import psycopg

from synthgen.gerador import TABELAS, Dataset


def normalizar_url(url: str) -> str:
    """psycopg aceita apenas postgresql://; remove sufixos de driver do SQLAlchemy."""
    for prefixo in ("postgresql+asyncpg://", "postgresql+psycopg://", "postgres://"):
        if url.startswith(prefixo):
            return "postgresql://" + url[len(prefixo) :]
    return url


def carregar(dataset: Dataset, database_url: str) -> dict[str, int]:
    with psycopg.connect(normalizar_url(database_url)) as conn:
        with conn.cursor() as cur:
            # limpa tudo em ordem reversa numa única instrução (idempotente)
            nomes = ", ".join(f"erp.{t}" for t in reversed(TABELAS))
            cur.execute(f"TRUNCATE {nomes} CASCADE")
            for tabela, colunas in TABELAS.items():
                linhas = dataset.tabelas[tabela]
                with cur.copy(f"COPY erp.{tabela} ({', '.join(colunas)}) FROM STDIN") as copy:
                    for linha in linhas:
                        copy.write_row(tuple(linha[c] for c in colunas))
        conn.commit()
        conn.autocommit = True
        with conn.cursor() as cur:
            contagens: dict[str, int] = {}
            for tabela in TABELAS:
                cur.execute(f"ANALYZE erp.{tabela}")
                cur.execute(f"SELECT count(*) FROM erp.{tabela}")
                row = cur.fetchone()
                contagens[tabela] = int(row[0]) if row else 0
    return contagens
