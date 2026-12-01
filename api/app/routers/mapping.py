"""Endpoint da demo: mostra a(s) linha(s) de origem ao lado do recurso FHIR gerado."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.fhir.outcome import FhirError, NotFound
from app.routers.deps import SettingsDep, SourceDep
from app.routers.fhir import leitores

router = APIRouter(prefix="/api/mapping", tags=["Visão de mapeamento"])


@router.get("/{resource_type}/{resource_id}", summary="Origem -> FHIR com notas de mapeamento")
async def mapping(
    resource_type: str,
    resource_id: str,
    source: SourceDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    tabela = leitores(source, settings.fhir_tz_offset)
    if resource_type not in tabela:
        raise FhirError(404, "not-supported", f"tipo de recurso {resource_type!r} não é suportado")
    buscar, mapear = tabela[resource_type]
    objeto = await buscar(resource_id)
    if objeto is None:
        raise NotFound(resource_type, resource_id)
    resultado = mapear(objeto)
    return {
        "resourceType": resource_type,
        "id": resource_id,
        "source_kind": settings.source_kind,
        "source_rows": [{"table": r.table, "row": r.row} for r in objeto.provenance],
        "fhir_resource": resultado.resource,
        "mapping_notes": resultado.notes_as_dicts(),
    }
