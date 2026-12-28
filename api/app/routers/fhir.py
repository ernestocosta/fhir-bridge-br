"""Endpoints FHIR R4 somente leitura sob /fhir."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from functools import partial
from typing import Any

from fastapi import APIRouter, Request

from app.config import Settings
from app.domain import (
    ConditionSearch,
    EncounterSearch,
    MedicationRequestSearch,
    ObservationSearch,
    ObservationSelector,
    Paging,
    PatientSearch,
)
from app.fhir.bundle import base_url, searchset
from app.fhir.capability import capability_statement
from app.fhir.masking import mask_resource
from app.fhir.outcome import FhirError, FhirJSONResponse, InvalidParameter, NotFound
from app.fhir.params import parse_dates, parse_paging, parse_reference, parse_tokens
from app.mappers import (
    map_condition,
    map_encounter,
    map_medication_request,
    map_observation,
    map_organization,
    map_patient,
    map_practitioner,
)
from app.mappers.common import LEGACY_SYSTEM_CNS, LEGACY_SYSTEM_CPF, SYSTEM_CNS, SYSTEM_CPF
from app.mappers.patient import SYSTEM_PRONTUARIO
from app.mappers.terminology import (
    BR_CID10,
    ENCOUNTER_CLASS,
    ENCOUNTER_STATUS,
    GENDER,
    ICD10,
    LOCAL_EXAME,
    LOCAL_TIPO_SINAL,
    LOINC,
    OBS_CATEGORY,
    V3_ACT_CODE,
    VITAL_CODES,
    cid_sem_ponto,
    local_codes_for_category,
    local_codes_for_loinc,
    medication_status_pairs,
)
from app.routers.deps import SettingsDep, SourceDep
from app.sources import SourceRepository

router = APIRouter(prefix="/fhir", tags=["FHIR R4"])

GENEROS = {"male", "female", "other", "unknown"}
STATUS_ENCOUNTER = {
    "planned", "arrived", "triaged", "in-progress", "onleave", "finished", "cancelled", "entered-in-error", "unknown",
}  # fmt: skip
STATUS_MEDICATION = {"active", "on-hold", "cancelled", "completed", "entered-in-error", "stopped", "draft", "unknown"}
IDENTIFIER_SYSTEMS = {
    SYSTEM_CPF: "cpf",
    SYSTEM_CNS: "cns",
    SYSTEM_PRONTUARIO: "mrn",
    # systems antigos da RNDS continuam aceitos na busca (ADR 0007)
    LEGACY_SYSTEM_CPF: "cpf",
    LEGACY_SYSTEM_CNS: "cns",
}

Selectors = list[tuple[str, tuple[str, ...] | None]]


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------
def _bundle(
    request: Request, settings: Settings, resources: list[dict[str, Any]], total: int, paging: Paging | None
) -> FhirJSONResponse:
    base = base_url(request.url, settings.public_base_url)
    if settings.mask_documents:
        resources = [mask_resource(r) for r in resources]
    corpo = searchset(
        url=request.url,
        base=base,
        resources=resources,
        total=total,
        paging=paging,
        query_items=list(request.query_params.multi_items()),
    )
    return FhirJSONResponse(corpo)


def _validar_codigos(parametro: str, codigos: Iterable[str], validos: set[str]) -> list[str]:
    lista = list(codigos)
    invalidos = [c for c in lista if c not in validos]
    if invalidos:
        raise InvalidParameter(parametro, f"código(s) {invalidos} fora do value set ({', '.join(sorted(validos))})")
    return lista


def _patient_ref(request: Request) -> str | None:
    valores = request.query_params.getlist("patient") or request.query_params.getlist("subject")
    if not valores:
        return None
    if len(valores) > 1 or "," in valores[0]:
        raise InvalidParameter("patient", "informe um único paciente")
    return parse_reference("patient", valores[0], "Patient")


def _intersect(a: Selectors, b: Selectors) -> Selectors:
    resultado: Selectors = []
    for tipo_a, codigos_a in a:
        for tipo_b, codigos_b in b:
            if tipo_a != tipo_b:
                continue
            if codigos_a is None:
                codigos = codigos_b
            elif codigos_b is None:
                codigos = codigos_a
            else:
                codigos = tuple(c for c in codigos_a if c in codigos_b)
            if codigos is None or codigos:
                resultado.append((tipo_a, codigos))
    return resultado


def _selectors_por_codigo(tokens: list[tuple[str | None, str]]) -> Selectors:
    selecionados: Selectors = []
    for sistema, codigo in tokens:
        if sistema in (None, LOINC):
            selecionados += local_codes_for_loinc(codigo)
        if sistema in (None, LOCAL_TIPO_SINAL) and codigo.upper() in VITAL_CODES:
            selecionados.append(("vital", (codigo.upper(),)))
        if sistema in (None, LOCAL_EXAME) and codigo.isascii() and codigo.isdigit():
            selecionados.append(("lab", (codigo,)))
    return selecionados


# ---------------------------------------------------------------------------
# metadata
# ---------------------------------------------------------------------------
@router.get("/metadata", summary="CapabilityStatement")
async def metadata(request: Request, settings: SettingsDep) -> FhirJSONResponse:
    return FhirJSONResponse(capability_statement(base_url(request.url, settings.public_base_url)))


# ---------------------------------------------------------------------------
# Patient
# ---------------------------------------------------------------------------
@router.get("/Patient", summary="Busca de pacientes")
async def search_patient(
    request: Request,
    source: SourceDep,
    settings: SettingsDep,
) -> FhirJSONResponse:
    q = request.query_params
    paging = parse_paging(q.get("_count"), q.get("_offset"))
    kind: Any = None
    valor: str | None = None

    identificadores = parse_tokens("identifier", q.getlist("identifier"))
    if len(identificadores) > 1:
        raise InvalidParameter("identifier", "informe um único identifier")
    if identificadores:
        sistema, valor = identificadores[0]
        if sistema is not None:
            kind = IDENTIFIER_SYSTEMS.get(sistema.rstrip("/"))
            if kind is None:
                return _bundle(request, settings, [], 0, paging)  # sistema desconhecido: nada casa

    sexos: tuple[str, ...] | None = None
    generos = parse_tokens("gender", q.getlist("gender"))
    if generos:
        sexos = GENDER.reverse(_validar_codigos("gender", (c for _, c in generos), GENEROS))

    criterio = PatientSearch(
        identifier_kind=kind,
        identifier_value=valor,
        name=q.get("name") or None,
        birthdate=parse_dates("birthdate", q.getlist("birthdate")),
        sex_codes=sexos,
        paging=paging,
    )
    pagina = await source.search_patients(criterio)
    return _bundle(request, settings, [map_patient(p).resource for p in pagina.items], pagina.total, paging)


@router.get("/Patient/{patient_id}/$everything", summary="Tudo do paciente ($everything)")
async def patient_everything(
    request: Request,
    patient_id: str,
    source: SourceDep,
    settings: SettingsDep,
) -> FhirJSONResponse:
    registro = await source.patient_everything(patient_id)
    if registro is None:
        raise NotFound("Patient", patient_id)
    tz = settings.fhir_tz_offset
    recursos = [
        map_patient(registro.patient).resource,
        *(map_encounter(e, tz=tz).resource for e in registro.encounters),
        *(map_condition(c).resource for c in registro.conditions),
        *(map_observation(o, tz=tz).resource for o in registro.observations),
        *(map_medication_request(m, tz=tz).resource for m in registro.medication_requests),
        *(map_practitioner(p).resource for p in registro.practitioners),
        *(map_organization(o).resource for o in registro.organizations),
    ]
    return _bundle(request, settings, recursos, len(recursos), None)


# ---------------------------------------------------------------------------
# Encounter
# ---------------------------------------------------------------------------
@router.get("/Encounter", summary="Busca de atendimentos")
async def search_encounter(
    request: Request,
    source: SourceDep,
    settings: SettingsDep,
) -> FhirJSONResponse:
    q = request.query_params
    paging = parse_paging(q.get("_count"), q.get("_offset"))

    status: tuple[str, ...] | None = None
    tokens_status = parse_tokens("status", q.getlist("status"))
    if tokens_status:
        codigos = _validar_codigos("status", (c for _, c in tokens_status), STATUS_ENCOUNTER)
        status = ENCOUNTER_STATUS.reverse(codigos)

    classes: tuple[str, ...] | None = None
    tokens_classe = parse_tokens("class", q.getlist("class"))
    if tokens_classe:
        classes = ENCOUNTER_CLASS.reverse(c.upper() for s, c in tokens_classe if s in (None, V3_ACT_CODE))

    criterio = EncounterSearch(
        patient_id=_patient_ref(request),
        date=parse_dates("date", q.getlist("date")),
        status_codes=status,
        class_codes=classes,
        paging=paging,
    )
    pagina = await source.search_encounters(criterio)
    tz = settings.fhir_tz_offset
    return _bundle(request, settings, [map_encounter(e, tz=tz).resource for e in pagina.items], pagina.total, paging)


# ---------------------------------------------------------------------------
# Observation
# ---------------------------------------------------------------------------
@router.get("/Observation", summary="Busca de sinais vitais e exames")
async def search_observation(
    request: Request,
    source: SourceDep,
    settings: SettingsDep,
) -> FhirJSONResponse:
    q = request.query_params
    paging = parse_paging(q.get("_count"), q.get("_offset"))

    por_categoria: Selectors | None = None
    categorias = parse_tokens("category", q.getlist("category"))
    if categorias:
        por_categoria = []
        for sistema, codigo in categorias:
            if sistema in (None, OBS_CATEGORY):
                por_categoria += local_codes_for_category(codigo)

    por_codigo: Selectors | None = None
    codigos = parse_tokens("code", q.getlist("code"))
    if codigos:
        por_codigo = _selectors_por_codigo(codigos)

    if por_categoria is not None and por_codigo is not None:
        selecao: Selectors | None = _intersect(por_categoria, por_codigo)
    else:
        selecao = por_categoria if por_categoria is not None else por_codigo

    criterio = ObservationSearch(
        patient_id=_patient_ref(request),
        selectors=None if selecao is None else tuple(ObservationSelector(k, c) for k, c in selecao),  # type: ignore[arg-type]
        date=parse_dates("date", q.getlist("date")),
        paging=paging,
    )
    pagina = await source.list_observations(criterio)
    tz = settings.fhir_tz_offset
    return _bundle(request, settings, [map_observation(o, tz=tz).resource for o in pagina.items], pagina.total, paging)


# ---------------------------------------------------------------------------
# Condition
# ---------------------------------------------------------------------------
@router.get("/Condition", summary="Busca de diagnósticos (CID-10)")
async def search_condition(
    request: Request,
    source: SourceDep,
    settings: SettingsDep,
) -> FhirJSONResponse:
    q = request.query_params
    paging = parse_paging(q.get("_count"), q.get("_offset"))
    cids: tuple[str, ...] | None = None
    tokens = parse_tokens("code", q.getlist("code"))
    if tokens:
        cids = tuple(cid_sem_ponto(c) for s, c in tokens if s in (None, ICD10, BR_CID10))
    pagina = await source.list_conditions(
        ConditionSearch(patient_id=_patient_ref(request), cid_codes=cids, paging=paging)
    )
    return _bundle(request, settings, [map_condition(c).resource for c in pagina.items], pagina.total, paging)


# ---------------------------------------------------------------------------
# MedicationRequest
# ---------------------------------------------------------------------------
@router.get("/MedicationRequest", summary="Busca de itens de prescrição")
async def search_medication_request(
    request: Request,
    source: SourceDep,
    settings: SettingsDep,
) -> FhirJSONResponse:
    q = request.query_params
    paging = parse_paging(q.get("_count"), q.get("_offset"))
    pares: tuple[tuple[str, str], ...] | None = None
    tokens = parse_tokens("status", q.getlist("status"))
    if tokens:
        pares = medication_status_pairs(_validar_codigos("status", (c for _, c in tokens), STATUS_MEDICATION))
    criterio = MedicationRequestSearch(
        patient_id=_patient_ref(request),
        status_pairs=pares,
        authored=parse_dates("authoredon", q.getlist("authoredon")),
        paging=paging,
    )
    pagina = await source.list_medication_requests(criterio)
    tz = settings.fhir_tz_offset
    recursos = [map_medication_request(m, tz=tz).resource for m in pagina.items]
    return _bundle(request, settings, recursos, pagina.total, paging)


# ---------------------------------------------------------------------------
# Practitioner e Organization (cadastros pequenos: só paginação)
# ---------------------------------------------------------------------------
@router.get("/Practitioner", summary="Lista de profissionais")
async def search_practitioner(request: Request, source: SourceDep, settings: SettingsDep) -> FhirJSONResponse:
    q = request.query_params
    paging = parse_paging(q.get("_count"), q.get("_offset"))
    pagina = await source.search_practitioners(paging)
    return _bundle(request, settings, [map_practitioner(p).resource for p in pagina.items], pagina.total, paging)


@router.get("/Organization", summary="Lista de unidades e setores")
async def search_organization(request: Request, source: SourceDep, settings: SettingsDep) -> FhirJSONResponse:
    q = request.query_params
    paging = parse_paging(q.get("_count"), q.get("_offset"))
    pagina = await source.search_organizations(paging)
    return _bundle(request, settings, [map_organization(o).resource for o in pagina.items], pagina.total, paging)


# ---------------------------------------------------------------------------
# read
# ---------------------------------------------------------------------------
def leitores(source: SourceRepository, tz: str) -> dict[str, tuple[Callable[[str], Any], Callable[[Any], Any]]]:
    """Tipo de recurso -> (busca por id na fonte, mapper). Usado também por /api/mapping."""
    return {
        "Patient": (source.get_patient, map_patient),
        "Practitioner": (source.get_practitioner, map_practitioner),
        "Organization": (source.get_organization, map_organization),
        "Encounter": (source.get_encounter, partial(map_encounter, tz=tz)),
        "Condition": (source.get_condition, map_condition),
        "Observation": (source.get_observation, partial(map_observation, tz=tz)),
        "MedicationRequest": (source.get_medication_request, partial(map_medication_request, tz=tz)),
    }


@router.get("/{resource_type}/{resource_id}", summary="Leitura por id")
async def read(
    resource_type: str,
    resource_id: str,
    source: SourceDep,
    settings: SettingsDep,
) -> FhirJSONResponse:
    tabela = leitores(source, settings.fhir_tz_offset)
    if resource_type not in tabela:
        raise FhirError(404, "not-supported", f"tipo de recurso {resource_type!r} não é suportado por este servidor")
    buscar, mapear = tabela[resource_type]
    objeto = await buscar(resource_id)
    if objeto is None:
        raise NotFound(resource_type, resource_id)
    recurso = mapear(objeto).resource
    return FhirJSONResponse(mask_resource(recurso) if settings.mask_documents else recurso)


@router.get("/{resource_type}", summary="Tipo de recurso não suportado", include_in_schema=False)
async def unsupported(resource_type: str) -> FhirJSONResponse:
    raise FhirError(404, "not-supported", f"busca em {resource_type!r} não é suportada por este servidor")
