"""Fontes de dados (adaptadores) e a fábrica que escolhe uma por SOURCE_KIND."""

from __future__ import annotations

from app.config import Settings
from app.sources.base import SourceRepository


def build_source(settings: Settings) -> SourceRepository:
    """Escolhe o adaptador pelo SOURCE_KIND do .env.

    Adaptadores para ERPs reais não vivem neste repositório público
    (ver docs/adr/0005-fontes-de-dados.md).
    """
    if settings.source_kind == "postgres_erp":
        from app.sources.postgres_erp import PostgresErpSource

        return PostgresErpSource.from_url(settings.database_url, pool_size=settings.db_pool_size)
    raise ValueError(f"SOURCE_KIND desconhecido: {settings.source_kind!r}")  # pragma: no cover


__all__ = ["SourceRepository", "build_source"]
