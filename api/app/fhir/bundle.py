"""Bundle searchset com total e links self/next/previous."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from starlette.datastructures import URL

from app.domain import Paging


def base_url(url: URL, public_base: str | None) -> str:
    """Raiz pública da API (sem barra final)."""
    if public_base:
        return public_base.rstrip("/")
    return f"{url.scheme}://{url.netloc}"


def _link(
    relacao: str, url: URL, base: str, itens: list[tuple[str, str]], paging: Paging, offset: int
) -> dict[str, str]:
    params = [(k, v) for k, v in itens if k not in ("_count", "_offset")]
    params += [("_count", str(paging.count)), ("_offset", str(offset))]
    return {"relation": relacao, "url": f"{base}{url.path}?{urlencode(params)}"}


def searchset(
    *,
    url: URL,
    base: str,
    resources: list[dict[str, Any]],
    total: int,
    paging: Paging | None,
    query_items: list[tuple[str, str]],
) -> dict[str, Any]:
    links: list[dict[str, str]] = []
    if paging is None:
        links.append({"relation": "self", "url": f"{base}{url.path}"})
    else:
        links.append(_link("self", url, base, query_items, paging, paging.offset))
        if paging.count and paging.offset + paging.count < total:
            links.append(_link("next", url, base, query_items, paging, paging.offset + paging.count))
        if paging.offset > 0:
            anterior = max(paging.offset - (paging.count or paging.offset), 0)
            links.append(_link("previous", url, base, query_items, paging, anterior))

    return {
        "resourceType": "Bundle",
        "id": str(uuid.uuid4()),
        "meta": {"lastUpdated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")},
        "type": "searchset",
        "total": total,
        "link": links,
        "entry": [
            {
                "fullUrl": f"{base}/fhir/{r['resourceType']}/{r['id']}",
                "resource": r,
                "search": {"mode": "match"},
            }
            for r in resources
        ],
    }
