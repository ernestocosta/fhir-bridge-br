"""Objetos de domínio de exemplo para os testes dos mappers."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from app.domain import (
    Condition,
    Encounter,
    EncounterDiagnosis,
    MedicationRequest,
    Observation,
    ObservationComponent,
    Organization,
    Patient,
    Practitioner,
)

PACIENTE = Patient(
    id="100002",
    name="MARIA NOVAES DA SILVA DIAS",
    sex_code="F",
    birth_date=date(2003, 4, 12),
    cpf="52998224725",
    cns="127398590140003",
    mother_name="BELLA OLIVEIRA AZEVEDO",
    marital_status_code="D",
    phone="9134987803",
    mobile="(91) 98830-7450",
    email="Maria.Dias56@Example.com",
    street="VEREDA PACHECO",
    number="3274",
    complement="APTO 125",
    district="VILA MANGUEIRAS",
    city="BELEM",
    state="PA",
    postal_code="66776612",
)

PRESTADOR = Practitioner(
    id="3001",
    name="JOAO PEDRO DOS SANTOS",
    council="CRM",
    council_number="12345",
    council_state="PA",
    cpf="52998224725",
    sex_code="M",
    cbo="225125",
    specialty="CLINICA MEDICA",
    phone="91988887777",
    email="joao.santos@example.org",
)

ATENDIMENTO = Encounter(
    id="4001929",
    patient_id="100002",
    class_code="I",
    status_code="F",
    start_date=date(2025, 11, 25),
    start_time=time(3, 49),
    end_date=date(2025, 11, 30),
    end_time=time(10, 15),
    organization_id="st-11",
    facility_id="un-1",
    practitioner_id="3001",
    reason_text="INTERNACAO PARA TRATAMENTO CLINICO",
    discharge_code="1",
    diagnoses=(EncounterDiagnosis("7000002", "S"), EncounterDiagnosis("7000001", "P")),
)

DIAGNOSTICO = Condition(
    id="7000001",
    patient_id="100002",
    encounter_id="4001929",
    cid_code="J189",
    cid_description="Pneumonia não especificada",
    rank_code="P",
    verification_code="S",
    recorded_date=date(2025, 11, 25),
    recorder_id="3001",
)

PRESSAO = Observation(
    id="8000101",
    kind="vital",
    patient_id="100002",
    encounter_id="4001929",
    local_code="PAS",
    local_name="PRESSAO ARTERIAL SISTOLICA",
    status_code="N",
    effective_date=date(2025, 11, 25),
    effective_time=time(4, 9),
    value=Decimal("142"),
    unit="MMHG",
    performer_id="3061",
    components=(ObservationComponent("8000102", "PAD", Decimal("91"), "MMHG"),),
)

FREQUENCIA = replace(
    PRESSAO,
    id="8000103",
    local_code="FC",
    local_name="FREQUENCIA CARDIACA",
    value=Decimal("88"),
    unit="BPM",
    components=(),
)

HEMOGLOBINA = Observation(
    id="9000001",
    kind="lab",
    patient_id="100002",
    encounter_id="4001929",
    local_code="1001",
    local_name="HEMOGLOBINA",
    status_code="L",
    effective_date=date(2025, 11, 25),
    effective_time=time(4, 49),
    value=Decimal("13.4"),
    unit="g/dL",
    issued=datetime(2025, 11, 25, 9, 30),
    performer_id="3002",
    reference_low=Decimal("12.0"),
    reference_high=Decimal("17.5"),
)

ITEM = MedicationRequest(
    id="6500001",
    prescription_id="6000001",
    patient_id="100002",
    encounter_id="4001929",
    requester_id="3001",
    product_code="5004",
    product_name="CEFTRIAXONA 1G FA",
    active_ingredient="CEFTRIAXONA",
    strength="1 G",
    prescription_status_code="A",
    item_status_code="A",
    authored_date=date(2025, 11, 25),
    authored_time=time(4, 29),
    dose=Decimal("1"),
    dose_unit="G",
    route_code="EV",
    frequency_text="12/12H",
    interval_hours=12,
    note="DILUIR EM 100ML SF 0,9%",
    valid_until=datetime(2025, 11, 26, 4, 29),
)

HOSPITAL = Organization(
    id="un-1",
    kind="facility",
    name="HOSPITAL SINTETICO SANTA AURORA",
    alias="HOSPITAL SANTA AURORA (FICTICIO)",
    cnes="9123456",
    cnpj="11222333000181",
    address_line="AV. FICTICIA DAS MANGUEIRAS, 1000",
    city="BELEM",
    state="PA",
    postal_code="66000000",
    phone="9130000000",
)

SETOR = Organization(id="st-11", kind="department", name="CLINICA MEDICA", department_type_code="I", part_of_id="un-1")


def com(obj: Any, **campos: Any) -> Any:
    return replace(obj, **campos)
