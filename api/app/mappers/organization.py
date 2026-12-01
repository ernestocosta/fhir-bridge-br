"""Unidade (hospital) e setor do ERP -> Organization FHIR (R4 base)."""

from __future__ import annotations

from typing import Any

from app.domain import Organization
from app.mappers.common import LOCAL_NS, cep, compact, nome_proprio, telefone
from app.mappers.notes import MappingResult, Notes
from app.mappers.terminology import DEPARTMENT_TYPE, ORG_TYPE

SYSTEM_CNES = "https://saude.gov.br/sid/cnes"
SYSTEM_CNPJ = f"{LOCAL_NS}/sid/cnpj"


def map_organization(org: Organization) -> MappingResult:
    notes = Notes()
    fonte = "UNIDADE" if org.kind == "facility" else "SETOR"

    recurso: dict[str, Any] = {
        "resourceType": "Organization",
        "id": org.id,
        "active": org.active,
        "name": nome_proprio(org.name),
        "alias": [nome_proprio(org.alias)] if org.alias else None,
    }

    if org.kind == "facility":
        recurso["type"] = [{"coding": [{"system": ORG_TYPE, "code": "prov", "display": "Healthcare Provider"}]}]
        recurso["identifier"] = [
            {"system": SYSTEM_CNES, "value": org.cnes} if org.cnes else None,
            {"system": SYSTEM_CNPJ, "value": org.cnpj} if org.cnpj else None,
        ]
        if org.cnes:
            notes.info("Organization.identifier:cnes", "CNES fictício (dados sintéticos)", f"{fonte}.NR_CNES")
        recurso["telecom"] = [telefone(org.phone, "work", notes, "Organization.telecom", f"{fonte}.NR_TELEFONE")]
        if org.address_line or org.city:
            recurso["address"] = [
                {
                    "use": "work",
                    "line": [org.address_line] if org.address_line else None,
                    "city": nome_proprio(org.city) if org.city else None,
                    "state": org.state,
                    "postalCode": cep(org.postal_code),
                    "country": "BR",
                }
            ]
    else:
        tipo = DEPARTMENT_TYPE.get((org.department_type_code or "").upper())
        recurso["type"] = [
            {
                "coding": [{"system": ORG_TYPE, "code": "dept", "display": "Hospital Department"}],
                "text": tipo or "Setor",
            }
        ]
        if org.department_type_code and tipo is None:
            notes.warning(
                "Organization.type",
                f"tipo de setor {org.department_type_code!r} desconhecido; emitido só como 'dept'",
                f"{fonte}.TP_SETOR",
            )
        if org.part_of_id:
            recurso["partOf"] = {"reference": f"Organization/{org.part_of_id}"}
        if not org.active:
            notes.info("Organization.active", "setor desativado na origem", f"{fonte}.SN_ATIVO")
    return MappingResult(compact(recurso), notes.freeze())
