"""Diagnóstico do atendimento (CID-10) -> Condition FHIR (R4 base)."""

from __future__ import annotations

from typing import Any

from app.domain import Condition
from app.mappers.common import compact, fhir_date, reference
from app.mappers.notes import MappingResult, Notes
from app.mappers.terminology import (
    BR_CID10,
    CID10_SO_BRASIL,
    COND_CATEGORY,
    CONDITION_VERIFICATION,
    ICD10,
    cid_com_ponto,
    cid_sem_ponto,
)

SRC = "DIAGNOSTICO_ATENDIMENTO"


def map_condition(c: Condition) -> MappingResult:
    notes = Notes()
    bruto = c.cid_code.strip().upper()
    com_ponto = cid_com_ponto(bruto)
    sem_ponto = cid_sem_ponto(bruto)
    descricao = c.cid_description or com_ponto

    if bruto != com_ponto:
        notes.info(
            "Condition.code", f"CID-10 {bruto!r} reformatado para {com_ponto!r} no sistema ICD-10", f"{SRC}.CD_CID"
        )

    codings: list[dict[str, Any]] = [
        # display da OMS é em inglês; a descrição em português do ERP vai no BRCID10 e em text
        {"system": ICD10, "code": com_ponto},
        {"system": BR_CID10, "code": sem_ponto, "display": descricao},
    ]
    if sem_ponto in CID10_SO_BRASIL:
        codings = codings[1:]
        notes.warning(
            "Condition.code",
            f"CID-10 {com_ponto} só existe na edição brasileira (OMS 2019 usa A97.x): emitido só em BRCID10",
            f"{SRC}.CD_CID",
        )

    recurso: dict[str, Any] = {
        "resourceType": "Condition",
        "id": c.id,
        "category": [
            {"coding": [{"system": COND_CATEGORY, "code": "encounter-diagnosis", "display": "Encounter Diagnosis"}]}
        ],
        "code": {
            "coding": codings,
            "text": descricao,
        },
        "subject": reference("Patient", c.patient_id),
        "encounter": reference("Encounter", c.encounter_id),
        "recordedDate": fhir_date(c.recorded_date),
        "recorder": reference("Practitioner", c.recorder_id),
    }

    verificacao = CONDITION_VERIFICATION.translate(
        c.verification_code, notes, "Condition.verificationStatus", f"{SRC}.SN_CONFIRMADO"
    )
    if verificacao:
        recurso["verificationStatus"] = {"coding": [verificacao.coding()]}
    else:
        notes.info(
            "Condition.verificationStatus",
            "confirmação não informada: verificationStatus omitido",
            f"{SRC}.SN_CONFIRMADO",
        )

    notes.info(
        "Condition.clinicalStatus",
        "omitido: o ERP não registra resolução do diagnóstico (permitido para encounter-diagnosis)",
        SRC,
    )
    if c.rank_code == "P":
        notes.info("Condition", "diagnóstico principal: rank 1 em Encounter.diagnosis", f"{SRC}.TP_DIAGNOSTICO")
    return MappingResult(compact(recurso), notes.freeze())
