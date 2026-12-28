"""Endpoint da demo: mostra a(s) linha(s) de origem ao lado do recurso FHIR gerado."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.fhir.masking import mask_resource, mask_row, mask_text
from app.fhir.outcome import FhirError, NotFound
from app.mappers.links import build_links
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
    linhas = [(r.table, r.row) for r in objeto.provenance]
    recurso, notas = resultado.resource, resultado.notes_as_dicts()
    links = build_links(recurso, linhas)
    if settings.mask_documents:
        brutas = [linha for _, linha in linhas]
        notas = [{**n, "message": mask_text(n["message"], brutas)} for n in notas]
        linhas = [(tabela, mask_row(linha)) for tabela, linha in linhas]
        recurso = mask_resource(recurso)
    return {
        "resourceType": resource_type,
        "id": resource_id,
        "source_kind": settings.source_kind,
        "source_rows": [{"table": tabela, "row": linha} for tabela, linha in linhas],
        "fhir_resource": recurso,
        "links": links,
        "mapping_notes": notas,
    }
