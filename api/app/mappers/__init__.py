"""Mappers puros: modelo de domínio -> recurso FHIR R4 + notas de mapeamento.

Nenhum mapper conhece SQL, sessões ou a fonte de dados.
"""

from app.mappers.condition import map_condition
from app.mappers.encounter import map_encounter
from app.mappers.medication_request import map_medication_request
from app.mappers.notes import MappingNote, MappingResult, Severity
from app.mappers.observation import map_observation
from app.mappers.organization import map_organization
from app.mappers.patient import map_patient
from app.mappers.practitioner import map_practitioner

__all__ = [
    "MappingNote",
    "MappingResult",
    "Severity",
    "map_condition",
    "map_encounter",
    "map_medication_request",
    "map_observation",
    "map_organization",
    "map_patient",
    "map_practitioner",
]
