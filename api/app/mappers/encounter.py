"""Atendimento do ERP -> Encounter FHIR (R4 base)."""

from __future__ import annotations

from typing import Any

from app.domain import Encounter
from app.mappers.common import DEFAULT_TZ, compact, fhir_datetime, reference
from app.mappers.notes import MappingResult, Notes
from app.mappers.terminology import (
    DIAGNOSIS_ROLE,
    DISCHARGE_DISPOSITION,
    ENCOUNTER_CLASS,
    ENCOUNTER_STATUS,
    PARTICIPATION,
)

SRC = "ATENDIMENTO"


def map_encounter(e: Encounter, *, tz: str = DEFAULT_TZ) -> MappingResult:
    notes = Notes()

    status = ENCOUNTER_STATUS.translate(e.status_code, notes, "Encounter.status", f"{SRC}.TP_STATUS")
    if status is None:
        notes.warning("Encounter.status", "status nulo na origem; usado 'unknown'", f"{SRC}.TP_STATUS")
        status_code = "unknown"
    else:
        status_code = status.code

    classe = ENCOUNTER_CLASS.translate(e.class_code, notes, "Encounter.class", f"{SRC}.TP_ATENDIMENTO")
    if classe is None:
        classe = ENCOUNTER_CLASS.fallback
        notes.warning("Encounter.class", "tipo de atendimento nulo; usado NullFlavor UNK", f"{SRC}.TP_ATENDIMENTO")
    assert classe is not None

    inicio = fhir_datetime(e.start_date, e.start_time, tz)
    if e.start_time is None:
        notes.warning(
            "Encounter.period.start", "hora de início nula: período com precisão de dia", f"{SRC}.HR_ATENDIMENTO"
        )
    else:
        notes.info(
            "Encounter.period.start",
            f"DT_ATENDIMENTO + HR_ATENDIMENTO combinados com fuso {tz}",
            f"{SRC}.DT_ATENDIMENTO",
        )
    fim = fhir_datetime(e.end_date, e.end_time, tz)
    if (
        inicio is not None
        and fim is not None
        and e.start_date == e.end_date
        and (e.start_time is None) != (e.end_time is None)
    ):
        # data sem hora x data com hora no mesmo dia não são comparáveis (per-1 fica indeterminado):
        # os dois lados ficam com precisão de dia
        inicio = fim = e.start_date.isoformat()
        notes.info(
            "Encounter.period",
            "início e alta no mesmo dia com só uma das horas preenchida: período com precisão de dia",
            f"{SRC}.HR_ATENDIMENTO",
        )
    if status_code == "finished" and fim is None:
        notes.warning("Encounter.period.end", "atendimento finalizado sem data de alta na origem", f"{SRC}.DT_ALTA")

    recurso: dict[str, Any] = {
        "resourceType": "Encounter",
        "id": e.id,
        "status": status_code,
        "class": classe.coding(),
        "subject": reference("Patient", e.patient_id),
        "participant": [
            {
                "type": [{"coding": [{"system": PARTICIPATION, "code": "ATND", "display": "attender"}]}],
                "individual": reference("Practitioner", e.practitioner_id),
            }
        ]
        if e.practitioner_id
        else None,
        "period": {"start": inicio, "end": fim},
        "reasonCode": [{"text": e.reason_text.strip().capitalize()}] if e.reason_text else None,
        "serviceProvider": reference("Organization", e.organization_id),
    }

    if e.practitioner_id is None:
        notes.warning("Encounter.participant", "atendimento sem prestador responsável na origem", f"{SRC}.CD_PRESTADOR")

    diagnosticos = []
    for ordem, d in enumerate(sorted(e.diagnoses, key=lambda x: (x.rank_code != "P", x.condition_id)), start=1):
        item: dict[str, Any] = {"condition": reference("Condition", d.condition_id), "rank": ordem}
        if d.rank_code != "P":
            item["use"] = {"coding": [{"system": DIAGNOSIS_ROLE, "code": "CM", "display": "Comorbidity diagnosis"}]}
        diagnosticos.append(item)
    recurso["diagnosis"] = diagnosticos

    if e.discharge_code is not None:
        destino = DISCHARGE_DISPOSITION.translate(
            e.discharge_code, notes, "Encounter.hospitalization.dischargeDisposition", f"{SRC}.CD_MOT_ALTA"
        )
        if destino:
            recurso["hospitalization"] = {"dischargeDisposition": {"coding": [destino.coding()]}}

    return MappingResult(compact(recurso), notes.freeze())
