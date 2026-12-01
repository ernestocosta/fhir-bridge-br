"""Utilitários compartilhados pelos mappers (datas, nomes, telefones, referências)."""

from __future__ import annotations

import re
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from app.mappers.notes import Notes

# Belém não tem horário de verão: UTC-03:00 fixo.
DEFAULT_TZ = "-03:00"

# Namespace para identificadores e códigos locais (não oficiais) do projeto. Não pode ser
# example.org/.com: o validador oficial recusa URLs de exemplo fora de exemplos (ADR 0008).
LOCAL_NS = "https://ernestocosta.com/fhir-bridge-br"

# Identificadores nacionais com os systems fixados pelo BR Core
# (br.gov.saude.br-core.fhir, canonical https://br-core.saude.gov.br/fhir; ADR 0007)
SYSTEM_CPF = "https://saude.gov.br/fhir/sid/cpf"
SYSTEM_CNS = "https://saude.gov.br/fhir/sid/cns"
SYSTEM_CNES = "https://saude.gov.br/fhir/sid/cnes"
SYSTEM_CNPJ = "https://saude.gov.br/fhir/sid/cnpj"
# Systems antigos dos NamingSystems da RNDS (sem /fhir/): aceitos só na busca
LEGACY_SYSTEM_CPF = "https://saude.gov.br/sid/cpf"
LEGACY_SYSTEM_CNS = "https://saude.gov.br/sid/cns"

_PARTICULAS = {"da", "das", "de", "do", "dos", "e"}


def fhir_date(valor: date | None) -> str | None:
    return valor.isoformat() if valor else None


def fhir_datetime(dia: date | None, hora: time | None, tz: str = DEFAULT_TZ) -> str | None:
    """Junta data e hora vindas de colunas separadas.

    Sem hora, devolve só a data (dateTime aceita precisão de dia). Com hora,
    o FHIR exige fuso, por isso o offset fixo da instalação.
    """
    if dia is None:
        return None
    if hora is None:
        return dia.isoformat()
    return f"{dia.isoformat()}T{hora.strftime('%H:%M:%S')}{tz}"


def fhir_instant(momento: datetime | None, tz: str = DEFAULT_TZ) -> str | None:
    if momento is None:
        return None
    return f"{momento.strftime('%Y-%m-%dT%H:%M:%S')}{tz}"


def reference(resource_type: str, resource_id: str | None, display: str | None = None) -> dict[str, str] | None:
    if not resource_id:
        return None
    ref = {"reference": f"{resource_type}/{resource_id}"}
    if display:
        ref["display"] = display
    return ref


def nome_proprio(nome: str) -> str:
    """'MARIA DA CONCEIÇÃO' -> 'Maria da Conceição' (preserva acentos)."""
    partes = nome.strip().lower().split()
    return " ".join(p if p in _PARTICULAS and i > 0 else p.capitalize() for i, p in enumerate(partes))


def human_name(nome: str, use: str = "official") -> dict[str, Any]:
    texto = nome_proprio(nome)
    partes = texto.split()
    resultado: dict[str, Any] = {"use": use, "text": texto}
    if len(partes) > 1:
        resultado["family"] = partes[-1]
        resultado["given"] = partes[:-1]
    elif partes:
        resultado["given"] = partes
    return resultado


def somente_digitos(valor: str | None) -> str:
    return re.sub(r"\D", "", valor or "")


def telefone(valor: str | None, uso: str, notes: Notes, element: str, source: str) -> dict[str, str] | None:
    """Normaliza telefones gravados com ou sem máscara para '+55 91 98830-7450'."""
    if not valor or not valor.strip():
        return None
    digitos = somente_digitos(valor)
    if len(digitos) == 11:
        formatado = f"+55 {digitos[:2]} {digitos[2:7]}-{digitos[7:]}"
    elif len(digitos) == 10:
        formatado = f"+55 {digitos[:2]} {digitos[2:6]}-{digitos[6:]}"
    else:
        notes.warning(element, f"telefone fora do padrão (DDD + número), mantido como veio: {valor!r}", source)
        formatado = valor.strip()
    if formatado != valor:
        notes.info(element, f"telefone normalizado de {valor!r}", source)
    return {"system": "phone", "value": formatado, "use": uso}


def cep(valor: str | None) -> str | None:
    digitos = somente_digitos(valor)
    if len(digitos) == 8:
        return f"{digitos[:5]}-{digitos[5:]}"
    return valor.strip() if valor and valor.strip() else None


def decimal_json(valor: Decimal) -> int | float:
    """Decimal -> número JSON sem perder a escala útil (37.0 vira 37.0, 120 vira 120)."""
    expoente = valor.as_tuple().exponent
    if isinstance(expoente, int) and expoente >= 0:
        return int(valor)
    return float(valor)


def compact(recurso: dict[str, Any]) -> dict[str, Any]:
    """Remove chaves com None, listas e dicts vazios (FHIR não aceita elementos vazios)."""
    limpo: dict[str, Any] = {}
    for chave, valor in recurso.items():
        if isinstance(valor, dict):
            valor = compact(valor)
        elif isinstance(valor, list):
            valor = [compact(v) if isinstance(v, dict) else v for v in valor]
            valor = [v for v in valor if v not in (None, {}, [], "")]
        if valor in (None, {}, [], ""):
            continue
        limpo[chave] = valor
    return limpo
