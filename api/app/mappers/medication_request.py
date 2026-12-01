"""Item de prescrição -> MedicationRequest FHIR (um recurso por item, R4 base).

A prescrição (cabeçalho) vira groupIdentifier, para que os itens da mesma
prescrição continuem agrupados.
"""

from __future__ import annotations

import re
from typing import Any

from app.domain import MedicationRequest
from app.mappers.common import DEFAULT_TZ, LOCAL_NS, compact, decimal_json, fhir_datetime, fhir_instant, reference
from app.mappers.notes import MappingResult, Notes
from app.mappers.terminology import DOSE_UNITS, LOCAL_PRODUTO, LOCAL_VIA, ROUTE, medication_status

SYSTEM_PRESCRICAO = f"{LOCAL_NS}/sid/prescricao"
SRC = "ITEM_PRESCRICAO"

_RE_INTERVALO = re.compile(r"(\d{1,2})\s*/\s*\1\s*H")
_RE_VEZES_DIA = re.compile(r"(\d)\s*X\s*AO\s*DIA")


def intervalo_do_texto(texto: str | None) -> int | None:
    """'8/8H' -> 8; 'SN 6/6H' -> 6; '1X AO DIA' -> 24; '3X AO DIA' -> 8; resto -> None."""
    if not texto:
        return None
    normalizado = texto.upper()
    if m := _RE_INTERVALO.search(normalizado):
        return int(m.group(1))
    if m := _RE_VEZES_DIA.search(normalizado):
        vezes = int(m.group(1))
        return 24 // vezes if vezes and 24 % vezes == 0 else None
    return None


def _dosagem(m: MedicationRequest, notes: Notes) -> dict[str, Any]:
    dosagem: dict[str, Any] = {"sequence": 1}
    partes_texto: list[str] = []
    if m.dose is not None:
        partes_texto.append(f"{decimal_json(m.dose)} {m.dose_unit or ''}".strip())
    partes_texto += [x.strip() for x in (m.route_code, m.frequency_text) if x and x.strip()]
    if partes_texto:
        dosagem["text"] = " ".join(partes_texto)
    if m.note:
        dosagem["additionalInstruction"] = [{"text": m.note.strip().capitalize()}]

    intervalo = m.interval_hours
    if intervalo is None:
        intervalo = intervalo_do_texto(m.frequency_text)
        if intervalo is not None:
            notes.info(
                "MedicationRequest.dosageInstruction.timing",
                f"intervalo de {intervalo}h extraído do texto {m.frequency_text!r} (NR_INTERVALO_HORAS nulo)",
                f"{SRC}.DS_FREQUENCIA",
            )
        elif m.frequency_text:
            notes.warning(
                "MedicationRequest.dosageInstruction.timing",
                f"frequência {m.frequency_text!r} não interpretável; mantida só no texto",
                f"{SRC}.DS_FREQUENCIA",
            )
    if intervalo:
        repeticao: dict[str, Any] = {"frequency": 1, "period": intervalo, "periodUnit": "h"}
        if m.duration_days:
            repeticao["boundsDuration"] = {
                "value": m.duration_days,
                "unit": "d",
                "system": "http://unitsofmeasure.org",
                "code": "d",
            }
        dosagem["timing"] = {"repeat": repeticao}

    if m.as_needed:
        dosagem["asNeededBoolean"] = True

    if m.route_code:
        via = ROUTE.translate(m.route_code, notes, "MedicationRequest.dosageInstruction.route", f"{SRC}.DS_VIA")
        codings = [{"system": LOCAL_VIA, "code": m.route_code.upper()}]
        if via:
            codings.insert(0, via.coding())
        dosagem["route"] = {"coding": codings, "text": m.route_code.upper()}

    if m.dose is not None:
        unidade = DOSE_UNITS.get((m.dose_unit or "").strip().upper())
        quantidade: dict[str, Any] = {"value": decimal_json(m.dose)}
        if unidade:
            quantidade.update({"unit": unidade.display, "system": unidade.system, "code": unidade.code})
        else:
            quantidade["unit"] = m.dose_unit
            notes.warning(
                "MedicationRequest.dosageInstruction.doseAndRate",
                f"unidade de dose {m.dose_unit!r} sem equivalente UCUM",
                f"{SRC}.DS_UNIDADE_DOSE",
            )
        dosagem["doseAndRate"] = [{"doseQuantity": quantidade}]
    return dosagem


def map_medication_request(m: MedicationRequest, *, tz: str = DEFAULT_TZ) -> MappingResult:
    notes = Notes()
    status = medication_status(m.prescription_status_code, m.item_status_code, notes, "PRESCRICAO.TP_STATUS")
    notes.info(
        "MedicationRequest.status",
        f"status {status!r} derivado de prescrição={m.prescription_status_code!r} e item={m.item_status_code!r}",
        "PRESCRICAO.TP_STATUS + ITEM_PRESCRICAO.TP_STATUS",
    )

    nome = m.product_name.strip()
    recurso: dict[str, Any] = {
        "resourceType": "MedicationRequest",
        "id": m.id,
        "status": status,
        "intent": "order",
        "groupIdentifier": {"system": SYSTEM_PRESCRICAO, "value": m.prescription_id},
        "medicationCodeableConcept": {
            "coding": [{"system": LOCAL_PRODUTO, "code": m.product_code, "display": nome}],
            "text": " ".join(x for x in (m.active_ingredient, m.strength) if x) or nome,
        },
        "subject": reference("Patient", m.patient_id),
        "encounter": reference("Encounter", m.encounter_id),
        "authoredOn": fhir_datetime(m.authored_date, m.authored_time, tz),
        "requester": reference("Practitioner", m.requester_id),
        "dosageInstruction": [_dosagem(m, notes)],
    }
    notes.info(
        "MedicationRequest.medicationCodeableConcept",
        "produto emitido com código interno: não há terminologia brasileira de medicamentos mapeada nesta versão",
        "PRODUTO.CD_PRODUTO",
    )
    if m.valid_until:
        recurso["dispenseRequest"] = {"validityPeriod": {"end": fhir_instant(m.valid_until, tz)}}
    if m.authored_time is None:
        notes.warning(
            "MedicationRequest.authoredOn", "hora da prescrição nula: precisão de dia", "PRESCRICAO.HR_PRESCRICAO"
        )
    return MappingResult(compact(recurso), notes.freeze())
