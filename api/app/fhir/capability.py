"""CapabilityStatement coerente com o que a API implementa de fato."""

from __future__ import annotations

from typing import Any

from app import __version__
from app.mappers.patient import BR_CORE_PATIENT

# (nome, tipo, documentação) por recurso. Todos aceitam search-type com _count e _offset.
SEARCH_PARAMS: dict[str, list[tuple[str, str, str]]] = {
    "Patient": [
        (
            "identifier",
            "token",
            "system|value. CPF e CNS (systems do BR Core) e prontuário local",
        ),
        ("name", "string", "Contém, sem diferenciar maiúsculas nem acentos (nome civil ou social)"),
        ("birthdate", "date", "Prefixos eq, ne, gt, lt, ge, le"),
        ("gender", "token", "male | female | other | unknown"),
    ],
    "Encounter": [
        ("patient", "reference", "Patient/{id} ou {id}"),
        ("date", "date", "Sobre a data de início do atendimento; prefixos eq, ne, gt, lt, ge, le"),
        ("status", "token", "planned | in-progress | finished | cancelled | unknown ..."),
        ("class", "token", "v3-ActCode: AMB, EMER, IMP"),
    ],
    "Observation": [
        ("patient", "reference", "Patient/{id} ou {id}"),
        ("category", "token", "vital-signs | laboratory | survey"),
        ("code", "token", "LOINC (http://loinc.org|8867-4) ou código local"),
        ("date", "date", "Sobre a data da coleta; prefixos eq, ne, gt, lt, ge, le"),
    ],
    "Condition": [
        ("patient", "reference", "Patient/{id} ou {id}"),
        ("code", "token", "CID-10 com ou sem ponto (J18.9 ou J189)"),
    ],
    "MedicationRequest": [
        ("patient", "reference", "Patient/{id} ou {id}"),
        ("status", "token", "active | stopped | completed | cancelled | unknown ..."),
        ("authoredon", "date", "Prefixos eq, ne, gt, lt, ge, le"),
    ],
    # só paginação (_count/_offset): cadastros pequenos, listados por inteiro
    "Practitioner": [],
    "Organization": [],
}

PROFILES: dict[str, list[str]] = {
    "Patient": [BR_CORE_PATIENT],
    "Observation": ["http://hl7.org/fhir/StructureDefinition/vitalsigns"],
}


def capability_statement(base: str) -> dict[str, Any]:
    recursos: list[dict[str, Any]] = []
    for tipo, params in SEARCH_PARAMS.items():
        recurso: dict[str, Any] = {
            "type": tipo,
            "interaction": [{"code": "read"}, {"code": "search-type"}],
            "versioning": "no-version",
            "readHistory": False,
            "searchParam": [
                {"name": "_count", "type": "number", "documentation": "Padrão 20, máximo 100"},
                {"name": "_offset", "type": "number", "documentation": "Deslocamento para paginação"},
                *({"name": n, "type": t, "documentation": d} for n, t, d in params),
            ],
        }
        if tipo in PROFILES:
            recurso["supportedProfile"] = PROFILES[tipo]
        if tipo == "Patient":
            recurso["operation"] = [
                {"name": "everything", "definition": "http://hl7.org/fhir/OperationDefinition/Patient-everything"}
            ]
        recursos.append(recurso)

    return {
        "resourceType": "CapabilityStatement",
        "status": "active",
        "date": "2026-12-01",
        "publisher": "fhir-bridge-br (projeto educacional, dados sintéticos)",
        "kind": "instance",
        "software": {"name": "fhir-bridge-br", "version": __version__},
        "implementation": {
            "description": "Gateway FHIR R4 somente leitura sobre um ERP hospitalar sintético",
            "url": f"{base}/fhir",
        },
        "fhirVersion": "4.0.1",
        "format": ["application/fhir+json", "json"],
        "rest": [
            {
                "mode": "server",
                "documentation": "Somente leitura. Erros retornam OperationOutcome.",
                "resource": recursos,
            }
        ],
    }
