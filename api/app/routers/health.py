"""Health check (usado pelo Docker e pelo smoke test)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app import __version__
from app.routers.deps import SettingsDep, SourceDep

router = APIRouter(tags=["Operação"])


@router.get("/health", summary="Saúde da API e da fonte de dados")
async def health(source: SourceDep, settings: SettingsDep) -> JSONResponse:
    banco_ok = await source.ping()
    return JSONResponse(
        status_code=200 if banco_ok else 503,
        content={
            "status": "ok" if banco_ok else "degraded",
            "source": settings.source_kind,
            "database": "ok" if banco_ok else "unreachable",
            "version": __version__,
        },
    )
