import random

import pytest

from synthgen.documentos import (
    cnpj_valido,
    cns_valido,
    cpf_valido,
    gerar_cnpj,
    gerar_cns,
    gerar_cpf,
)


@pytest.fixture
def rng() -> random.Random:
    return random.Random(123)


def test_cpf_gerado_sempre_valido(rng: random.Random) -> None:
    for _ in range(2000):
        cpf = gerar_cpf(rng)
        assert len(cpf) == 11 and cpf.isdigit()
        assert cpf_valido(cpf)


@pytest.mark.parametrize("cpf", ["52998224725", "529.982.247-25"])
def test_cpf_conhecido_valido(cpf: str) -> None:
    # 529.982.247-25 é o exemplo didático clássico de CPF válido
    assert cpf_valido(cpf)


@pytest.mark.parametrize("cpf", [None, "", "00000000000", "11111111111", "52998224726", "123"])
def test_cpf_invalido(cpf: str | None) -> None:
    assert not cpf_valido(cpf)


@pytest.mark.parametrize("provisorio", [False, True])
def test_cns_gerado_sempre_valido(rng: random.Random, provisorio: bool) -> None:
    for _ in range(2000):
        cns = gerar_cns(rng, provisorio=provisorio)
        assert len(cns) == 15 and cns.isdigit()
        assert cns_valido(cns)
        assert (cns[0] in "789") is provisorio


@pytest.mark.parametrize("cns", [None, "", "123456789012345", "300000000000000", "28823702800000"])
def test_cns_invalido(cns: str | None) -> None:
    assert not cns_valido(cns)


def test_cns_digito_alterado_fica_invalido(rng: random.Random) -> None:
    cns = gerar_cns(rng)
    ultimo = (int(cns[-1]) + 1) % 10
    assert not cns_valido(cns[:-1] + str(ultimo))


def test_cnpj_gerado_valido(rng: random.Random) -> None:
    for _ in range(500):
        assert cnpj_valido(gerar_cnpj(rng))


@pytest.mark.parametrize("cnpj", [None, "", "11111111111111", "11222333000182"])
def test_cnpj_invalido(cnpj: str | None) -> None:
    assert not cnpj_valido(cnpj)
