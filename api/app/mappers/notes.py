"""Notas de mapeamento: o "porquê" de cada decisão tomada ao traduzir um registro.

Elas alimentam o endpoint /api/mapping e a visão de mapeamento do front.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

FhirResource = dict[str, Any]


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class MappingNote:
    severity: Severity
    element: str
    message: str
    source: str | None = None

    def to_dict(self) -> dict[str, str]:
        dados = {"severity": self.severity.value, "element": self.element, "message": self.message}
        if self.source:
            dados["source"] = self.source
        return dados


@dataclass(slots=True)
class Notes:
    items: list[MappingNote] = field(default_factory=list)

    def info(self, element: str, message: str, source: str | None = None) -> None:
        self.items.append(MappingNote(Severity.INFO, element, message, source))

    def warning(self, element: str, message: str, source: str | None = None) -> None:
        self.items.append(MappingNote(Severity.WARNING, element, message, source))

    def error(self, element: str, message: str, source: str | None = None) -> None:
        self.items.append(MappingNote(Severity.ERROR, element, message, source))

    def freeze(self) -> tuple[MappingNote, ...]:
        return tuple(self.items)


@dataclass(frozen=True, slots=True)
class MappingResult:
    resource: FhirResource
    notes: tuple[MappingNote, ...] = ()

    def notes_as_dicts(self) -> list[dict[str, str]]:
        return [n.to_dict() for n in self.notes]
