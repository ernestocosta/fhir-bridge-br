"""Logs estruturados em JSON e rate limit simples por IP (em memória)."""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.fhir.outcome import outcome_response

logger = logging.getLogger("fhir_bridge")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        dados: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "extra_fields", None)
        if isinstance(extra, dict):
            dados.update(extra)
        if record.exc_info:
            dados["exc"] = self.formatException(record.exc_info)
        return json.dumps(dados, ensure_ascii=False, default=str)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    raiz = logging.getLogger()
    raiz.handlers = [handler]
    raiz.setLevel(level.upper())
    for nome in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(nome).handlers = []
        logging.getLogger(nome).propagate = nome != "uvicorn.access"  # o middleware já loga cada request


def _cliente(request: Request) -> str:
    # o último endereço é o que o proxy mais próximo escreveu; os anteriores vêm do
    # cliente e podem ser inventados para escapar do limite
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.rsplit(",", 1)[-1].strip()
    return request.client.host if request.client else "desconhecido"


class HeadAsGetMiddleware:
    """Atende HEAD em toda rota GET: mesmos cabeçalhos, sem corpo."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "HEAD":
            await self.app(scope, receive, send)
            return

        async def sem_corpo(mensagem: Message) -> None:
            if mensagem["type"] == "http.response.body":
                mensagem = {**mensagem, "body": b""}
            await send(mensagem)

        await self.app({**scope, "method": "GET"}, receive, sem_corpo)


def _tem_byte_nulo(request: Request) -> bool:
    """O Postgres não aceita \\x00 em texto, e nenhum parâmetro válido tem."""
    return "\x00" in request.url.path or "%00" in request.url.query or "\x00" in request.url.query


class RequestMiddleware(BaseHTTPMiddleware):
    """Loga cada request em JSON, propaga X-Request-ID e aplica rate limit por IP."""

    def __init__(self, app: ASGIApp, rate_limit_per_minute: int = 600, cdn_cache_seconds: int = 0) -> None:
        super().__init__(app)
        self.limite = rate_limit_per_minute
        self.cache_cdn = cdn_cache_seconds
        self._janelas: dict[str, tuple[int, int]] = {}

    def _excedeu(self, cliente: str) -> bool:
        if self.limite <= 0:
            return False
        minuto = int(time.time() // 60)
        janela, contagem = self._janelas.get(cliente, (minuto, 0))
        if janela != minuto:
            janela, contagem = minuto, 0
        contagem += 1
        self._janelas[cliente] = (janela, contagem)
        if len(self._janelas) > 10_000:  # evita crescer sem limite
            self._janelas = {k: v for k, v in self._janelas.items() if v[0] == minuto}
        return contagem > self.limite

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        cliente = _cliente(request)
        inicio = time.perf_counter()

        if self._excedeu(cliente):
            resposta: Response = outcome_response(
                429,
                "throttled",
                f"limite de {self.limite} requisições por minuto excedido",
                headers={"Retry-After": "60"},
            )
        elif _tem_byte_nulo(request):
            resposta = outcome_response(400, "invalid", "a requisição contém um byte nulo")
        else:
            resposta = await call_next(request)

        resposta.headers["X-Request-ID"] = request_id
        if self.cache_cdn > 0 and resposta.status_code == 200 and request.url.path.startswith(("/fhir/", "/api/")):
            # só a CDN guarda (o navegador não), e cada publicação começa com o cache vazio
            resposta.headers["CDN-Cache-Control"] = f"public, max-age={self.cache_cdn}"
        logger.info(
            "request",
            extra={
                "extra_fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    # a busca fica de fora: nela vêm nome, CPF e data de nascimento
                    "status": resposta.status_code,
                    "duration_ms": round((time.perf_counter() - inicio) * 1000, 1),
                    "client": cliente,
                }
            },
        )
        return resposta
