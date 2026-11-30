"""Geração e validação de documentos brasileiros FICTÍCIOS.

Os números gerados têm dígito verificador válido (para exercitar a validação
do lado FHIR), mas são aleatórios e não correspondem a pessoas reais
conhecidas. Nunca carregue documentos reais neste projeto.
"""

from __future__ import annotations

import random

# ---------------------------------------------------------------------------
# CPF
# ---------------------------------------------------------------------------


def _cpf_dv(base: str) -> str:
    digitos = [int(c) for c in base]
    for _ in range(2):
        peso = len(digitos) + 1
        soma = sum(d * (peso - i) for i, d in enumerate(digitos))
        resto = soma % 11
        digitos.append(0 if resto < 2 else 11 - resto)
    return "".join(str(d) for d in digitos[-2:])


def gerar_cpf(rng: random.Random) -> str:
    while True:
        base = "".join(str(rng.randint(0, 9)) for _ in range(9))
        if len(set(base)) > 1:  # evita sequências como 111111111
            return base + _cpf_dv(base)


def cpf_valido(cpf: str | None) -> bool:
    if not cpf:
        return False
    numeros = "".join(c for c in cpf if c.isdigit())
    if len(numeros) != 11 or len(set(numeros)) == 1:
        return False
    return _cpf_dv(numeros[:9]) == numeros[9:]


# ---------------------------------------------------------------------------
# CNS (Cartão Nacional de Saúde)
# Definitivo: começa com 1 ou 2. Provisório: começa com 7, 8 ou 9.
# Regra de validação: soma(d[i] * (15 - i)) % 11 == 0.
# ---------------------------------------------------------------------------


def _soma_cns(numeros: str) -> int:
    return sum(int(d) * (15 - i) for i, d in enumerate(numeros))


def _gerar_cns_definitivo(rng: random.Random) -> str | None:
    pis = str(rng.choice((1, 2))) + "".join(str(rng.randint(0, 9)) for _ in range(10))
    soma = sum(int(d) * (15 - i) for i, d in enumerate(pis))
    dv = 11 - (soma % 11)
    if dv == 11:
        dv = 0
    if dv == 10:
        soma += 2
        dv = 11 - (soma % 11)
        if dv == 11:
            dv = 0
        return f"{pis}001{dv}"
    return f"{pis}000{dv}"


def _gerar_cns_provisorio(rng: random.Random) -> str | None:
    corpo = str(rng.choice((7, 8, 9))) + "".join(str(rng.randint(0, 9)) for _ in range(13))
    dv = (11 - (_soma_cns(corpo) % 11)) % 11
    if dv == 10:
        return None
    return f"{corpo}{dv}"


def gerar_cns(rng: random.Random, provisorio: bool = False) -> str:
    gerador = _gerar_cns_provisorio if provisorio else _gerar_cns_definitivo
    while True:
        cns = gerador(rng)
        if cns is not None and cns_valido(cns):
            return cns


def cns_valido(cns: str | None) -> bool:
    if not cns:
        return False
    numeros = "".join(c for c in cns if c.isdigit())
    if len(numeros) != 15 or numeros[0] not in "12789":
        return False
    return _soma_cns(numeros) % 11 == 0


# ---------------------------------------------------------------------------
# CNPJ (apenas para as unidades fictícias)
# ---------------------------------------------------------------------------


def _cnpj_dv(base: str) -> str:
    digitos = [int(c) for c in base]
    for pesos in ((5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2), (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)):
        soma = sum(d * p for d, p in zip(digitos, pesos, strict=True))
        resto = soma % 11
        digitos.append(0 if resto < 2 else 11 - resto)
    return "".join(str(d) for d in digitos[-2:])


def gerar_cnpj(rng: random.Random) -> str:
    base = "".join(str(rng.randint(0, 9)) for _ in range(8)) + "0001"
    return base + _cnpj_dv(base)


def cnpj_valido(cnpj: str | None) -> bool:
    if not cnpj:
        return False
    numeros = "".join(c for c in cnpj if c.isdigit())
    if len(numeros) != 14 or len(set(numeros)) == 1:
        return False
    return _cnpj_dv(numeros[:12]) == numeros[12:]


# ---------------------------------------------------------------------------
# Conselhos profissionais (formato livre, apenas números fictícios)
# ---------------------------------------------------------------------------


def gerar_crm(rng: random.Random) -> str:
    return str(rng.randint(10000, 29999))


def gerar_coren(rng: random.Random) -> str:
    return str(rng.randint(100000, 799999))
