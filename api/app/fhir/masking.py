"""Esconde parte de CPF, CNS e telefone nas respostas (MASK_DOCUMENTS=true).

Os números do seed são gerados, mas um CPF com dígito verificador certo pode
coincidir com o de alguém real. Numa demonstração aberta na internet eles saem
mascarados (ADR 0014). Fora dela fica desligado, para o recurso seguir o BR Core.
"""

from __future__ import annotations

from typing import Any

from app.mappers.common import SYSTEM_CNS, SYSTEM_CPF

COLUNAS = {"NR_CPF", "NR_CNS", "NR_FONE", "NR_CELULAR", "NR_TELEFONE"}
SISTEMAS = {SYSTEM_CPF, SYSTEM_CNS}


def mask(valor: str) -> str:
    """Mantém 3 dígitos no começo e 2 no fim. Repetidos (00000000000) não identificam ninguém e ficam."""
    digitos = [c for c in valor if c.isdigit()]
    if len(set(digitos)) <= 1:
        return valor
    saida, visto = [], 0
    for c in valor:
        if c.isdigit():
            visto += 1
            saida.append(c if visto <= 3 or visto > len(digitos) - 2 else "*")
        else:
            saida.append(c)
    return "".join(saida)


def mask_row(linha: dict[str, Any]) -> dict[str, Any]:
    return {k: mask(v) if k in COLUNAS and isinstance(v, str) else v for k, v in linha.items()}


def mask_text(texto: str, linhas: list[dict[str, Any]]) -> str:
    """Troca no texto das notas os valores que foram escondidos nas linhas de origem."""
    for linha in linhas:
        for coluna in COLUNAS & linha.keys():
            valor = linha[coluna]
            if isinstance(valor, str) and valor:
                texto = texto.replace(valor, mask(valor))
    return texto


def mask_resource(recurso: dict[str, Any]) -> dict[str, Any]:
    novo = dict(recurso)
    if "identifier" in recurso:
        novo["identifier"] = [
            {**i, "value": mask(i["value"])} if i.get("system") in SISTEMAS else i for i in recurso["identifier"]
        ]
    if "telecom" in recurso:
        novo["telecom"] = [
            {**t, "value": mask(t["value"])} if t.get("system") == "phone" else t for t in recurso["telecom"]
        ]
    return novo
