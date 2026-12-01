"""Prestador do ERP -> Practitioner FHIR (R4 base)."""

from __future__ import annotations

from typing import Any

from app.domain import Practitioner
from app.mappers.common import LOCAL_NS, compact, human_name, telefone
from app.mappers.documentos import motivo_cpf_invalido
from app.mappers.notes import MappingResult, Notes
from app.mappers.patient import SYSTEM_CPF
from app.mappers.terminology import GENDER, V2_0203

SYSTEM_CBO = f"{LOCAL_NS}/CodeSystem/cbo"
SRC = "PRESTADOR"


def conselho_system(conselho: str, uf: str) -> str:
    """Ex.: CRM do PA -> https://fhir-bridge-br.example.org/sid/conselho/crm/pa"""
    return f"{LOCAL_NS}/sid/conselho/{conselho.strip().lower()}/{uf.strip().lower()}"


def map_practitioner(pr: Practitioner) -> MappingResult:
    notes = Notes()
    identificadores: list[dict[str, Any]] = [
        {
            "use": "official",
            "type": {"coding": [{"system": V2_0203, "code": "MD" if pr.council == "CRM" else "RN"}]},
            "system": conselho_system(pr.council, pr.council_state),
            "value": pr.council_number.strip(),
        }
    ]
    if pr.cpf and pr.cpf.strip():
        motivo = motivo_cpf_invalido(pr.cpf)
        if motivo:
            notes.warning("Practitioner.identifier:cpf", f"identifier de CPF não emitido: {motivo}", f"{SRC}.NR_CPF")
        else:
            identificadores.append({"system": SYSTEM_CPF, "value": pr.cpf.strip()})

    recurso: dict[str, Any] = {
        "resourceType": "Practitioner",
        "id": pr.id,
        "identifier": identificadores,
        "active": pr.active,
        "name": [human_name(pr.name)],
        "telecom": [
            telefone(pr.phone, "work", notes, "Practitioner.telecom", f"{SRC}.NR_TELEFONE"),
            {"system": "email", "value": pr.email.strip().lower(), "use": "work"} if pr.email else None,
        ],
    }

    genero = GENDER.translate(pr.sex_code, notes, "Practitioner.gender", f"{SRC}.TP_SEXO")
    if genero:
        recurso["gender"] = genero.code

    qualificacao: dict[str, Any] = {
        "identifier": [{"system": conselho_system(pr.council, pr.council_state), "value": pr.council_number}],
        "code": {"text": f"{pr.council}-{pr.council_state} {pr.specialty or ''}".strip()},
    }
    if pr.cbo:
        qualificacao["code"]["coding"] = [{"system": SYSTEM_CBO, "code": pr.cbo, "display": pr.specialty or pr.cbo}]
        notes.info(
            "Practitioner.qualification",
            "CBO emitido com sistema local: o CodeSystem de CBO da RNDS não foi incorporado nesta versão",
            f"{SRC}.CD_CBO",
        )
    recurso["qualification"] = [qualificacao]
    return MappingResult(compact(recurso), notes.freeze())
