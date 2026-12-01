"""Modelos de domínio neutros.

São a fronteira entre as fontes de dados (adaptadores) e os mappers FHIR:
não conhecem SQL, sessões nem FHIR. Datas e horas chegam separadas porque é
assim que a maioria dos ERPs grava; juntar as duas é trabalho do mapper.

Os campos `*_code` carregam o vocabulário local de referência (o do ERP de
exemplo: 'M'/'F'/'I', 'A'/'F'/'C' etc.). Um adaptador para outro ERP converte
os códigos dele para esse vocabulário, e as tabelas de tradução (ConceptMaps)
em `app.mappers.terminology` cuidam do resto.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class SourceRecord:
    """Linha de origem que deu origem a um objeto de domínio (para a visão de mapeamento)."""

    table: str
    row: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Patient:
    id: str
    name: str
    social_name: str | None = None
    sex_code: str | None = None
    birth_date: date | None = None
    cpf: str | None = None
    cns: str | None = None
    cpf_shared: bool = False  # o mesmo CPF aparece em outro paciente
    mother_name: str | None = None
    marital_status_code: str | None = None
    phone: str | None = None
    mobile: str | None = None
    email: str | None = None
    street: str | None = None
    number: str | None = None
    complement: str | None = None
    district: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    deceased: bool = False
    death_date: date | None = None
    active: bool = True
    provenance: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class Practitioner:
    id: str
    name: str
    council: str  # CRM | COREN
    council_number: str
    council_state: str
    cpf: str | None = None
    sex_code: str | None = None
    cbo: str | None = None
    specialty: str | None = None
    phone: str | None = None
    email: str | None = None
    active: bool = True
    provenance: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class Organization:
    id: str
    kind: Literal["facility", "department"]
    name: str
    alias: str | None = None
    cnes: str | None = None
    cnpj: str | None = None
    department_type_code: str | None = None
    part_of_id: str | None = None
    address_line: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    phone: str | None = None
    active: bool = True
    provenance: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class EncounterDiagnosis:
    condition_id: str
    rank_code: str  # P=principal S=secundário


@dataclass(frozen=True, slots=True)
class Encounter:
    id: str
    patient_id: str
    class_code: str
    status_code: str
    start_date: date
    organization_id: str
    start_time: time | None = None
    end_date: date | None = None
    end_time: time | None = None
    practitioner_id: str | None = None
    facility_id: str | None = None
    reason_text: str | None = None
    discharge_code: str | None = None
    diagnoses: tuple[EncounterDiagnosis, ...] = ()
    provenance: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class Condition:
    id: str
    patient_id: str
    encounter_id: str
    cid_code: str
    recorded_date: date
    cid_description: str | None = None
    rank_code: str | None = None
    verification_code: str | None = None
    recorder_id: str | None = None
    provenance: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class ObservationComponent:
    """Medida que compõe outra (ex.: diastólica junto da sistólica)."""

    source_id: str
    local_code: str
    value: Decimal | None
    unit: str | None


@dataclass(frozen=True, slots=True)
class Observation:
    id: str
    kind: Literal["vital", "lab"]
    patient_id: str
    encounter_id: str
    local_code: str
    local_name: str
    status_code: str
    effective_date: date
    effective_time: time | None = None
    value: Decimal | None = None
    value_text: str | None = None
    unit: str | None = None
    issued: datetime | None = None
    performer_id: str | None = None
    reference_low: Decimal | None = None
    reference_high: Decimal | None = None
    components: tuple[ObservationComponent, ...] = ()
    provenance: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class MedicationRequest:
    id: str
    prescription_id: str
    patient_id: str
    encounter_id: str
    requester_id: str
    product_code: str
    product_name: str
    prescription_status_code: str
    item_status_code: str
    authored_date: date
    authored_time: time | None = None
    active_ingredient: str | None = None
    strength: str | None = None
    dose: Decimal | None = None
    dose_unit: str | None = None
    route_code: str | None = None
    frequency_text: str | None = None
    interval_hours: int | None = None
    duration_days: int | None = None
    as_needed: bool = False
    note: str | None = None
    valid_until: datetime | None = None
    provenance: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class PatientRecord:
    """Tudo o que se sabe de um paciente ($everything)."""

    patient: Patient
    encounters: tuple[Encounter, ...] = ()
    conditions: tuple[Condition, ...] = ()
    observations: tuple[Observation, ...] = ()
    medication_requests: tuple[MedicationRequest, ...] = ()
    practitioners: tuple[Practitioner, ...] = ()
    organizations: tuple[Organization, ...] = ()


@dataclass(frozen=True, slots=True)
class Page[T]:
    items: tuple[T, ...]
    total: int


# ---------------------------------------------------------------------------
# Critérios de busca (já traduzidos para o vocabulário local)
# ---------------------------------------------------------------------------

DateOp = Literal["eq", "ne", "gt", "lt", "ge", "le"]


@dataclass(frozen=True, slots=True)
class DateFilter:
    """Intervalo fechado [start, end] (precisão do valor pedido) + comparador."""

    op: DateOp
    start: date
    end: date


@dataclass(frozen=True, slots=True)
class Paging:
    count: int = 20
    offset: int = 0


@dataclass(frozen=True, slots=True)
class PatientSearch:
    identifier_kind: Literal["cpf", "cns", "mrn"] | None = None
    identifier_value: str | None = None
    name: str | None = None
    birthdate: tuple[DateFilter, ...] = ()
    sex_codes: tuple[str, ...] | None = None  # None = sem filtro; () = nada casa
    include_null_sex: bool = False
    paging: Paging = field(default_factory=Paging)


@dataclass(frozen=True, slots=True)
class EncounterSearch:
    patient_id: str | None = None
    date: tuple[DateFilter, ...] = ()
    status_codes: tuple[str, ...] | None = None
    class_codes: tuple[str, ...] | None = None
    paging: Paging = field(default_factory=Paging)


@dataclass(frozen=True, slots=True)
class ObservationSelector:
    """Um tipo de observação (vital/lab) e, opcionalmente, os códigos locais aceitos."""

    kind: Literal["vital", "lab"]
    local_codes: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class ObservationSearch:
    patient_id: str | None = None
    selectors: tuple[ObservationSelector, ...] | None = None  # None = tudo
    date: tuple[DateFilter, ...] = ()
    paging: Paging = field(default_factory=Paging)


@dataclass(frozen=True, slots=True)
class ConditionSearch:
    patient_id: str | None = None
    cid_codes: tuple[str, ...] | None = None
    paging: Paging = field(default_factory=Paging)


@dataclass(frozen=True, slots=True)
class MedicationRequestSearch:
    patient_id: str | None = None
    status_pairs: tuple[tuple[str, str], ...] | None = None  # (status da prescrição, status do item)
    authored: tuple[DateFilter, ...] = ()
    paging: Paging = field(default_factory=Paging)
