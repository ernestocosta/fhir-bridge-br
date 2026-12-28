"""Health check (usado pelo Docker e pelo smoke test)."""

from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.routers.deps import SettingsDep, SourceDep
from app.sources import SourceRepository

router = APIRouter(tags=["Operação"])

VALIDADE_S = 15.0


class PingGuardado:
    """Guarda o resultado do ping por alguns segundos: chamar /health em série não vira carga no banco."""

    def __init__(self, source: SourceRepository, validade: float = VALIDADE_S) -> None:
        self._source = source
        self._validade = validade
        self._ate = 0.0
        self._ok = False
        self._trava = asyncio.Lock()

    async def ok(self) -> bool:
        async with self._trava:
            if time.monotonic() >= self._ate:
                self._ok = await self._source.ping()
                # falha vale menos tempo, para a volta do banco aparecer logo
                self._ate = time.monotonic() + (self._validade if self._ok else min(self._validade, 2.0))
            return self._ok


@router.get("/health", summary="Saúde da API e da fonte de dados")
async def health(request: Request, source: SourceDep, settings: SettingsDep) -> JSONResponse:
    estado = request.app.state
    if getattr(estado, "ping", None) is None:
        estado.ping = PingGuardado(source)
    banco_ok = await estado.ping.ok()
    return JSONResponse(
        status_code=200 if banco_ok else 503,
        content={
            "status": "ok" if banco_ok else "degraded",
            "source": settings.source_kind,
            "database": "ok" if banco_ok else "unreachable",
            "version": __version__,
        },
    )
