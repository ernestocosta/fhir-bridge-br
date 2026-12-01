"""OperationOutcome e a resposta application/fhir+json."""

from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse

FHIR_JSON = "application/fhir+json"


class FhirJSONResponse(JSONResponse):
    media_type = FHIR_JSON


class FhirError(Exception):
    """Erro que vira OperationOutcome com o status HTTP certo."""

    def __init__(self, status_code: int, code: str, diagnostics: str, expression: str | None = None) -> None:
        super().__init__(diagnostics)
        self.status_code = status_code
        self.code = code
        self.diagnostics = diagnostics
        self.expression = expression


class NotFound(FhirError):
    def __init__(self, resource_type: str, resource_id: str) -> None:
        super().__init__(404, "not-found", f"{resource_type}/{resource_id} não encontrado")


class InvalidParameter(FhirError):
    def __init__(self, parametro: str, mensagem: str) -> None:
        super().__init__(400, "invalid", f"parâmetro {parametro!r} inválido: {mensagem}", parametro)


def operation_outcome(
    code: str, diagnostics: str, severity: str = "error", expression: str | None = None
) -> dict[str, Any]:
    issue: dict[str, Any] = {"severity": severity, "code": code, "diagnostics": diagnostics}
    if expression:
        issue["expression"] = [expression]
    return {"resourceType": "OperationOutcome", "issue": [issue]}


def outcome_response(
    status_code: int, code: str, diagnostics: str, expression: str | None = None, headers: dict[str, str] | None = None
) -> FhirJSONResponse:
    return FhirJSONResponse(
        status_code=status_code,
        content=operation_outcome(code, diagnostics, expression=expression),
        headers=headers,
    )
