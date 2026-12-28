"""Estrutura do banco de origem. Só existe quando o projeto roda no computador de quem desenvolve (ADR 0015)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from starlette.exceptions import HTTPException

from app.mappers.links import destinos_por_coluna
from app.routers.deps import SourceDep

router = APIRouter(prefix="/api/schema", tags=["Estrutura do banco (só local)"])

LOCAIS = {"localhost", "127.0.0.1", "[::1]"}

DESCRICOES = {
    "unidade": "O hospital e as unidades ligadas a ele.",
    "setor": "Onde o paciente é atendido dentro da unidade, como UTI ou pronto-socorro.",
    "prestador": "Médicos e outros profissionais, com o registro no conselho.",
    "paciente": "O cadastro da pessoa: nome, documentos, contato e endereço.",
    "atendimento": "Cada passagem do paciente pelo hospital. É a tabela que liga quase todas as outras.",
    "cid": "A lista de doenças da CID-10, sem o ponto no código.",
    "diagnostico_atendimento": "As doenças registradas em cada atendimento.",
    "tipo_sinal_vital": "Os nomes curtos dos sinais vitais e a unidade de cada um.",
    "sinal_vital": "Cada medida tomada, uma por linha. A pressão ocupa duas.",
    "exame": "Os exames que o laboratório faz, com a faixa normal.",
    "resultado_exame": "O resultado de cada exame do paciente.",
    "produto": "Os medicamentos, com princípio ativo e concentração.",
    "prescricao": "A receita feita num atendimento, com médico e validade.",
    "item_prescricao": "Cada remédio da receita: dose, via e intervalo.",
}


def _so_local(request: Request) -> None:
    """Responde como rota inexistente quando o endereço não é o do próprio computador."""
    nomes = [request.headers.get("host", ""), *request.headers.getlist("x-forwarded-host")]
    for nome in nomes:
        if nome.rsplit(":", 1)[0].lower() not in LOCAIS and nome.lower() not in LOCAIS:
            raise HTTPException(404, "Not Found")


@router.get("", summary="Tabelas, colunas e ligações do banco de origem")
async def schema(request: Request, source: SourceDep) -> dict[str, Any]:
    _so_local(request)
    tabelas = await source.describe_schema()
    destinos = destinos_por_coluna(
        {str(t["name"]).upper(): {str(c["name"]).upper() for c in t["columns"]} for t in tabelas}
    )
    for t in tabelas:
        t["description"] = DESCRICOES.get(t["name"], "")
        for c in t["columns"]:
            c["fhir"] = destinos.get((t["name"].upper(), c["name"].upper()), [])
    return {"tables": tabelas}
