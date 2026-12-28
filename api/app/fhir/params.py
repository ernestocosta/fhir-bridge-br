"""Parse dos parâmetros de busca FHIR (date, token, reference, _count, _offset)."""

from __future__ import annotations

import calendar
import re
from collections.abc import Sequence
from datetime import date
from typing import cast

from app.domain import DateFilter, DateOp, Paging
from app.fhir.outcome import InvalidParameter

DEFAULT_COUNT = 20
MAX_COUNT = 100
MAX_OFFSET = 1_000_000

_RE_DATA = re.compile(
    r"^(?P<prefixo>eq|ne|gt|lt|ge|le|sa|eb)?"
    r"(?P<ano>\d{4})(?:-(?P<mes>\d{2})(?:-(?P<dia>\d{2})"
    r"(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?)?)?$"
)
_PREFIXOS: dict[str, DateOp] = {"sa": "gt", "eb": "lt"}


def parse_date(parametro: str, valor: str) -> DateFilter:
    """'ge2025-01-01' -> DateFilter(ge, 2025-01-01, 2025-01-01); '2025' -> ano inteiro.

    A hora, quando enviada, é descartada: as colunas de origem são DATE.
    """
    m = _RE_DATA.match(valor.strip())
    if not m:
        raise InvalidParameter(parametro, f"{valor!r} não é uma data FHIR (ex.: 2025-01-31, ge2025-01, le2025)")
    prefixo: str = m["prefixo"] or "eq"
    op = cast(DateOp, _PREFIXOS.get(prefixo, prefixo))
    ano = int(m["ano"])
    try:
        if m["dia"]:
            inicio = fim = date(ano, int(m["mes"]), int(m["dia"]))
        elif m["mes"]:
            mes = int(m["mes"])
            inicio = date(ano, mes, 1)
            fim = date(ano, mes, calendar.monthrange(ano, mes)[1])
        else:
            inicio, fim = date(ano, 1, 1), date(ano, 12, 31)
    except ValueError as exc:
        raise InvalidParameter(parametro, f"{valor!r}: {exc}") from exc
    return DateFilter(op, inicio, fim)


def parse_dates(parametro: str, valores: Sequence[str]) -> tuple[DateFilter, ...]:
    """Parâmetro repetido = AND (ex.: date=ge2025-01-01&date=le2025-12-31)."""
    filtros: list[DateFilter] = []
    for valor in valores:
        if "," in valor:
            raise InvalidParameter(parametro, "listas (OR) de datas não são suportadas; repita o parâmetro para AND")
        filtros.append(parse_date(parametro, valor))
    return tuple(filtros)


def parse_tokens(parametro: str, valores: Sequence[str]) -> list[tuple[str | None, str]]:
    """'system|code,code2' -> [(system, code), (None, code2)]. '|code' = sem sistema explícito."""
    tokens: list[tuple[str | None, str]] = []
    for valor in valores:
        for parte in valor.split(","):
            parte = parte.strip()
            if not parte:
                raise InvalidParameter(parametro, "token vazio")
            if "|" in parte:
                sistema, codigo = parte.split("|", 1)
                if not codigo:
                    raise InvalidParameter(parametro, f"{parte!r} sem código depois do '|'")
                tokens.append((sistema or None, codigo))
            else:
                tokens.append((None, parte))
    return tokens


def parse_reference(parametro: str, valor: str, tipo: str) -> str:
    """'Patient/123', '123' ou URL completa -> '123'."""
    valor = valor.strip().rstrip("/")
    if not valor:
        raise InvalidParameter(parametro, "referência vazia")
    partes = valor.split("/")
    if len(partes) >= 2:
        if partes[-2] != tipo:
            raise InvalidParameter(parametro, f"esperada referência para {tipo}, recebido {valor!r}")
        return partes[-1]
    return valor


def parse_paging(count: str | None, offset: str | None) -> Paging:
    try:
        n = DEFAULT_COUNT if count in (None, "") else int(count)
    except ValueError as exc:
        raise InvalidParameter("_count", f"{count!r} não é inteiro") from exc
    try:
        inicio = 0 if offset in (None, "") else int(offset)
    except ValueError as exc:
        raise InvalidParameter("_offset", f"{offset!r} não é inteiro") from exc
    if n < 0:
        raise InvalidParameter("_count", "não pode ser negativo")
    if inicio < 0:
        raise InvalidParameter("_offset", "não pode ser negativo")
    if inicio > MAX_OFFSET:
        raise InvalidParameter("_offset", f"o máximo é {MAX_OFFSET}")
    return Paging(count=min(n, MAX_COUNT), offset=inicio)
