"""Sinais vitais e resultados de exame -> Observation FHIR.

- Sinais vitais seguem o perfil vital signs do R4 (LOINC + categoria vital-signs);
  PAS e PAD do mesmo momento viram um painel de pressão com dois componentes.
- Exames laboratoriais usam LOINC + categoria laboratory.
- Código interno sem mapeamento curado não quebra: sai só com o código local
  e uma nota de mapeamento.
"""

from __future__ import annotations

from typing import Any

from app.domain import Observation
from app.mappers.common import DEFAULT_TZ, compact, decimal_json, fhir_datetime, fhir_instant, reference
from app.mappers.notes import MappingResult, Notes
from app.mappers.terminology import (
    CATEGORY_DISPLAY,
    DATA_ABSENT,
    LAB_STATUS,
    LEGACY_UNITS,
    LOCAL_EXAME,
    LOCAL_TIPO_SINAL,
    OBS_CATEGORY,
    TEXT_RESULTS,
    VITAL_STATUS,
    Code,
    ObservationCode,
    observation_code,
)

VITAL_SIGNS_PROFILE = "http://hl7.org/fhir/StructureDefinition/vitalsigns"


def _quantity(
    valor: Any, unidade_legado: str | None, fixa: Code | None, notes: Notes, element: str, source: str
) -> dict[str, Any]:
    ucum = fixa
    if ucum is None and unidade_legado:
        ucum = LEGACY_UNITS.get(unidade_legado.strip().upper())
    if ucum is None:
        if unidade_legado:
            notes.warning(element, f"unidade {unidade_legado!r} sem equivalente UCUM; emitida só como texto", source)
            return {"value": decimal_json(valor), "unit": unidade_legado}
        return {"value": decimal_json(valor)}
    if unidade_legado and unidade_legado.strip().upper() not in (ucum.code.upper(), ucum.display.upper()):
        notes.info(element, f"unidade do legado {unidade_legado!r} convertida para UCUM {ucum.code!r}", source)
    return {"value": decimal_json(valor), "unit": ucum.display, "system": ucum.system, "code": ucum.code}


def _absent(element: str, notes: Notes, source: str) -> dict[str, Any]:
    notes.warning(element, "valor nulo na origem: emitido dataAbsentReason=unknown", source)
    return {"coding": [{"system": DATA_ABSENT, "code": "unknown", "display": "Unknown"}]}


def _component(code: Code, valor: Any, unidade: str | None, notes: Notes, source: str) -> dict[str, Any]:
    item: dict[str, Any] = {"code": {"coding": [code.coding()], "text": code.display}}
    elemento = f"Observation.component[{code.code}]"
    if valor is None:
        item["dataAbsentReason"] = _absent(elemento, notes, source)
    else:
        item["valueQuantity"] = _quantity(valor, unidade, LEGACY_UNITS["MMHG"], notes, elemento, source)
    return item


def _code_concept(
    mapa: ObservationCode | None, local_system: str, o: Observation, notes: Notes, source: str
) -> dict[str, Any]:
    local = {"system": local_system, "code": o.local_code, "display": o.local_name}
    if mapa is None:
        notes.warning(
            "Observation.code",
            f"código interno {o.local_code!r} ({o.local_name}) sem mapeamento LOINC curado; emitido só o código local",
            source,
        )
        return {"coding": [local], "text": o.local_name.capitalize()}
    if mapa.components:
        # painel: o código local (PAS) descreve só a sistólica, então fica de fora
        return {"coding": [c.coding() for c in mapa.codings], "text": mapa.primary.display}
    return {"coding": [*(c.coding() for c in mapa.codings), local], "text": mapa.primary.display}


def map_observation(o: Observation, *, tz: str = DEFAULT_TZ) -> MappingResult:
    notes = Notes()
    vital = o.kind == "vital"
    src = "SINAL_VITAL" if vital else "RESULTADO_EXAME"
    mapa = observation_code(o.kind, o.local_code)
    categoria = mapa.category if mapa else ("vital-signs" if vital else "laboratory")

    status_map = VITAL_STATUS if vital else LAB_STATUS
    status = status_map.translate(
        o.status_code, notes, "Observation.status", f"{src}.{'SN_CANCELADO' if vital else 'TP_STATUS'}"
    )
    status_code = status.code if status else "unknown"

    recurso: dict[str, Any] = {
        "resourceType": "Observation",
        "id": o.id,
        "status": status_code,
        "category": [
            {
                "coding": [
                    {"system": OBS_CATEGORY, "code": categoria, "display": CATEGORY_DISPLAY.get(categoria, categoria)}
                ]
            }
        ],
        "code": _code_concept(
            mapa, LOCAL_TIPO_SINAL if vital else LOCAL_EXAME, o, notes, f"{src}.CD_{'TIPO_SINAL' if vital else 'EXAME'}"
        ),
        "subject": reference("Patient", o.patient_id),
        "encounter": reference("Encounter", o.encounter_id),
        "effectiveDateTime": fhir_datetime(o.effective_date, o.effective_time, tz),
        "issued": fhir_instant(o.issued, tz),
        "performer": [reference("Practitioner", o.performer_id)],
    }
    if o.performer_id is None:
        coluna = "CD_PRESTADOR" if vital else "CD_PRESTADOR_LIB"
        notes.info(
            "Observation.performer", "sem profissional na origem: performer omitido (ADR 0012)", f"{src}.{coluna}"
        )
    if mapa and categoria == "vital-signs":
        recurso["meta"] = {"profile": [VITAL_SIGNS_PROFILE]}
    if o.effective_time is None:
        notes.warning("Observation.effectiveDateTime", "hora da coleta nula: precisão de dia", f"{src}.HR_COLETA")

    elemento_valor = "Observation.value[x]"
    if mapa and mapa.components:
        # painel de pressão arterial: sistólica (este registro) + diastólica (componente)
        diastolica = next((c for c in o.components if c.local_code.upper() == "PAD"), None)
        recurso["component"] = [
            _component(mapa.components[0], o.value, o.unit, notes, f"{src}.VL_SINAL"),
            _component(
                mapa.components[1],
                diastolica.value if diastolica else None,
                diastolica.unit if diastolica else None,
                notes,
                f"{src}.VL_SINAL",
            ),
        ]
        if diastolica is None:
            notes.warning("Observation.component", "sistólica sem diastólica no mesmo momento", src)
        else:
            notes.info(
                "Observation.component",
                f"PAS ({o.id}) e PAD ({diastolica.source_id}) do mesmo momento agrupadas no painel 85354-9",
                src,
            )
    elif o.value is not None:
        recurso["valueQuantity"] = _quantity(
            o.value, o.unit, mapa.ucum if mapa else None, notes, elemento_valor, f"{src}.VL_*"
        )
    elif o.value_text:
        texto = o.value_text.strip().upper()
        codigo = TEXT_RESULTS.get(texto)
        if codigo:
            recurso["valueCodeableConcept"] = {"coding": [codigo.coding()], "text": o.value_text.strip().capitalize()}
        else:
            recurso["valueString"] = o.value_text.strip()
    elif status_code in ("final", "amended", "corrected", "preliminary"):
        recurso["dataAbsentReason"] = _absent(elemento_valor, notes, f"{src}.VL_*")

    if not vital and (o.reference_low is not None or o.reference_high is not None):
        faixa: dict[str, Any] = {}
        ucum = mapa.ucum if mapa else None
        for chave, valor in (("low", o.reference_low), ("high", o.reference_high)):
            if valor is not None:
                faixa[chave] = {"value": decimal_json(valor)}
                if ucum:
                    faixa[chave].update({"unit": ucum.display, "system": ucum.system, "code": ucum.code})
        recurso["referenceRange"] = [faixa]

    if o.kind == "vital" and o.local_code.upper() == "HGT":
        notes.info("Observation.category", "glicemia capilar classificada como laboratory, não vital-signs", src)
    return MappingResult(compact(recurso), notes.freeze())
