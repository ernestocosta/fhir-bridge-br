"""Estrutura do schema de origem lida do catálogo do Postgres: tabelas, colunas, chaves e contagens."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

_COLUNAS = text("""
SELECT c.relname AS tabela, a.attname AS coluna, format_type(a.atttypid, a.atttypmod) AS tipo,
       a.attnotnull AS obrigatoria
  FROM pg_attribute a
  JOIN pg_class c ON c.oid = a.attrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname = :schema AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
 ORDER BY c.relname, a.attnum
""")

_CHAVES = text("""
SELECT c.relname AS tabela, k.contype::text AS tipo, r.relname AS destino,
       ARRAY(SELECT a.attname::text FROM unnest(k.conkey) WITH ORDINALITY u(n, i)
               JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = u.n ORDER BY u.i) AS colunas,
       ARRAY(SELECT a.attname::text FROM unnest(k.confkey) WITH ORDINALITY u(n, i)
               JOIN pg_attribute a ON a.attrelid = k.confrelid AND a.attnum = u.n ORDER BY u.i) AS alvos
  FROM pg_constraint k
  JOIN pg_class c ON c.oid = k.conrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
  LEFT JOIN pg_class r ON r.oid = k.confrelid
 WHERE n.nspname = :schema AND k.contype IN ('p', 'f')
 ORDER BY c.relname, k.conname
""")

_TIPOS = {
    "character varying": "varchar",
    "timestamp without time zone": "timestamp",
    "timestamp with time zone": "timestamptz",
    "time without time zone": "time",
    "character(": "char(",
}


def _tipo_curto(tipo: str) -> str:
    for longo, curto in _TIPOS.items():
        tipo = tipo.replace(longo, curto)
    return tipo


async def ler_estrutura(engine: AsyncEngine, schema: str = "erp") -> list[dict[str, Any]]:
    async with engine.connect() as conn:
        colunas = (await conn.execute(_COLUNAS, {"schema": schema})).mappings().all()
        chaves = (await conn.execute(_CHAVES, {"schema": schema})).mappings().all()
        tabelas: dict[str, dict[str, Any]] = {}
        for c in colunas:
            t = tabelas.setdefault(c["tabela"], {"name": c["tabela"], "rows": 0, "columns": []})
            t["columns"].append(
                {
                    "name": c["coluna"],
                    "type": _tipo_curto(c["tipo"]),
                    "required": c["obrigatoria"],
                    "primary_key": False,
                    "references": None,
                }
            )
        for k in chaves:
            alvos = k["alvos"] or [None] * len(k["colunas"])
            por_nome = {c["name"]: c for c in tabelas[k["tabela"]]["columns"]}
            for coluna, alvo in zip(k["colunas"], alvos, strict=True):
                if k["tipo"] == "p":
                    por_nome[coluna]["primary_key"] = True
                else:
                    por_nome[coluna]["references"] = {"table": k["destino"], "column": alvo}
        for nome, t in tabelas.items():
            # os nomes vêm do catálogo do próprio banco, não do cliente
            identificador = f'"{schema}"."{nome}"'
            t["rows"] = (await conn.execute(text(f"SELECT count(*) FROM {identificador}"))).scalar_one()
    return list(tabelas.values())
