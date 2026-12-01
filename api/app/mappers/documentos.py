"""Validação de CPF e CNS (devolve o motivo da recusa, para as notas de mapeamento)."""

from __future__ import annotations


def _cpf_dv(base: str) -> str:
    digitos = [int(c) for c in base]
    for _ in range(2):
        peso = len(digitos) + 1
        soma = sum(d * (peso - i) for i, d in enumerate(digitos))
        resto = soma % 11
        digitos.append(0 if resto < 2 else 11 - resto)
    return "".join(str(d) for d in digitos[-2:])


def motivo_cpf_invalido(cpf: str) -> str | None:
    """None quando o CPF é válido; senão, o motivo em português."""
    numeros = "".join(c for c in cpf if c.isdigit())
    if len(numeros) != 11:
        return f"CPF com {len(numeros)} dígitos (esperado 11)"
    if len(set(numeros)) == 1:
        return "CPF com todos os dígitos iguais (placeholder do legado)"
    if _cpf_dv(numeros[:9]) != numeros[9:]:
        return "CPF com dígito verificador inválido"
    return None


def motivo_cns_invalido(cns: str) -> str | None:
    numeros = "".join(c for c in cns if c.isdigit())
    if len(numeros) != 15:
        return f"CNS com {len(numeros)} dígitos (esperado 15)"
    if numeros[0] not in "12789":
        return "CNS começa com dígito que não é 1, 2, 7, 8 ou 9"
    if sum(int(d) * (15 - i) for i, d in enumerate(numeros)) % 11 != 0:
        return "CNS com dígito verificador inválido"
    return None


def cns_provisorio(cns: str) -> bool:
    return cns.strip()[:1] in ("7", "8", "9")
