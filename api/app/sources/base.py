"""Contrato das fontes de dados.

Qualquer adaptador (o Postgres de exemplo, ou um ERP real rodando fora deste
repositório) implementa este Protocol e devolve apenas modelos de domínio.
A API e os mappers nunca sabem de onde os dados vieram.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from app.domain import (
    Condition,
    ConditionSearch,
    Encounter,
    EncounterSearch,
    MedicationRequest,
    MedicationRequestSearch,
    Observation,
    ObservationSearch,
    Organization,
    Page,
    Paging,
    Patient,
    PatientRecord,
    PatientSearch,
    Practitioner,
)


@runtime_checkable
class SourceRepository(Protocol):
    """Fonte somente leitura. Métodos `get_*` devolvem None quando o id não existe."""

    async def get_patient(self, patient_id: str) -> Patient | None: ...

    async def search_patients(self, criteria: PatientSearch) -> Page[Patient]: ...

    async def get_encounter(self, encounter_id: str) -> Encounter | None: ...

    async def search_encounters(self, criteria: EncounterSearch) -> Page[Encounter]: ...

    async def get_observation(self, observation_id: str) -> Observation | None: ...

    async def list_observations(self, criteria: ObservationSearch) -> Page[Observation]: ...

    async def get_condition(self, condition_id: str) -> Condition | None: ...

    async def list_conditions(self, criteria: ConditionSearch) -> Page[Condition]: ...

    async def get_medication_request(self, request_id: str) -> MedicationRequest | None: ...

    async def list_medication_requests(self, criteria: MedicationRequestSearch) -> Page[MedicationRequest]: ...

    async def get_practitioner(self, practitioner_id: str) -> Practitioner | None: ...

    async def get_organization(self, organization_id: str) -> Organization | None: ...

    async def describe_schema(self) -> list[dict[str, Any]]:
        """Tabelas, colunas e chaves da origem, para a tela local da estrutura do banco."""
        ...

    async def search_practitioners(self, paging: Paging) -> Page[Practitioner]: ...

    async def search_organizations(self, paging: Paging) -> Page[Organization]: ...

    async def patient_everything(self, patient_id: str) -> PatientRecord | None: ...

    async def ping(self) -> bool: ...

    async def close(self) -> None: ...
