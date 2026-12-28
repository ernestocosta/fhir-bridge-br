"""Limite por IP, byte nulo, HEAD, /health e curingas da busca."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.fhir.outcome import InvalidParameter
from app.fhir.params import MAX_OFFSET, parse_paging
from app.main import create_app
from app.observability import RequestMiddleware
from app.sources.postgres_erp import _id_numerico, _literal_like


def _cliente(app) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://t")


def _app_minimo(limite: int) -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestMiddleware, rate_limit_per_minute=limite)

    @app.get("/health")
    async def ok() -> dict[str, bool]:
        return {"ok": True}

    return app


@pytest.fixture(autouse=True)
def _minuto_parado(monkeypatch) -> None:
    monkeypatch.setattr("app.observability.time.time", lambda: 1_000_000.0)


async def test_endereco_inventado_nao_escapa_do_limite() -> None:
    async with _cliente(_app_minimo(3)) as c:
        # o cliente troca o começo da lista; o proxy acrescenta o endereço real no fim
        codigos = [
            (await c.get("/health", headers={"X-Forwarded-For": f"1.2.3.{i}, 203.0.113.9"})).status_code
            for i in range(5)
        ]
        assert codigos == [200, 200, 200, 429, 429]
        outro = await c.get("/health", headers={"X-Forwarded-For": "203.0.113.10"})
        assert outro.status_code == 200


@pytest.mark.parametrize("url", ["/health?x=a%00b", "/health%00"])
async def test_byte_nulo_devolve_400(url) -> None:
    async with _cliente(_app_minimo(0)) as c:
        r = await c.get(url)
    assert r.status_code == 400 and r.json()["resourceType"] == "OperationOutcome"


class _Fonte:
    def __init__(self, respostas) -> None:
        self.respostas = iter(respostas)
        self.chamadas = 0

    async def ping(self) -> bool:
        self.chamadas += 1
        return next(self.respostas)

    async def close(self) -> None: ...


async def test_health_guarda_o_resultado_e_aceita_head(monkeypatch) -> None:
    agora = {"t": 100.0}
    monkeypatch.setattr("app.routers.health.time.monotonic", lambda: agora["t"])
    fonte = _Fonte([True, False, True])
    app = create_app(Settings(rate_limit_per_minute=0), source=fonte)
    async with app.router.lifespan_context(app), _cliente(app) as c:
        assert [(await c.get("/health")).status_code for _ in range(5)] == [200] * 5
        assert fonte.chamadas == 1
        cabeca, inteiro = await c.head("/health"), await c.get("/health")
        assert cabeca.status_code == 200 and cabeca.content == b""
        assert cabeca.headers["content-length"] == inteiro.headers["content-length"]
        agora["t"] += 16
        assert (await c.get("/health")).status_code == 503
        agora["t"] += 3  # falha vale 2 s
        assert (await c.get("/health")).status_code == 200
        assert fonte.chamadas == 3


def test_offset_tem_teto() -> None:
    assert parse_paging(None, str(MAX_OFFSET)).offset == MAX_OFFSET
    with pytest.raises(InvalidParameter):
        parse_paging(None, str(MAX_OFFSET + 1))


def test_curingas_e_digitos_estranhos() -> None:
    assert _literal_like(r"50%_\ ") == r"50\%\_\\ "
    assert _id_numerico("²") is None and _id_numerico("١٢") is None and _id_numerico("12") == 12
