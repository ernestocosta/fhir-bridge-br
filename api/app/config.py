"""Configuração via variáveis de ambiente (.env)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://fhirbridge:fhirbridge@localhost:5432/fhirbridge"
    source_kind: Literal["postgres_erp"] = "postgres_erp"
    cors_origins: str = "http://localhost:5173"
    rate_limit_per_minute: int = 600
    log_level: str = "INFO"
    fhir_tz_offset: str = "-03:00"
    public_base_url: str | None = None
    mask_documents: bool = False
    # estrutura do banco em /api/schema; desligue se a fonte tiver dados reais (ADR 0016)
    schema_view: bool = True
    db_pool_size: int = 5
    # segundos que a CDN pode guardar as respostas de /fhir e /api (0 desliga)
    cdn_cache_seconds: int = 0

    @field_validator("database_url")
    @classmethod
    def _driver_async(cls, valor: str) -> str:
        for prefixo in ("postgresql+psycopg://", "postgresql://", "postgres://"):
            if valor.startswith(prefixo):
                valor = "postgresql+asyncpg://" + valor[len(prefixo) :]
                break
        partes = urlsplit(valor)
        if not partes.query:
            return valor
        # provedores gerenciados entregam parâmetros da libpq, que o asyncpg não conhece
        query = [("ssl" if k == "sslmode" else k, v) for k, v in parse_qsl(partes.query) if k != "channel_binding"]
        return urlunsplit(partes._replace(query=urlencode(query)))

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
