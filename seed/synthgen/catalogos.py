"""Catálogos fixos: CID-10 curado, exames, produtos, tipos de sinal vital,
unidades, setores e especialidades. Tudo fictício ou de domínio público."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from importlib import resources


@dataclass(frozen=True)
class Cid:
    codigo: str  # sem ponto, como no legado (ex.: J189)
    descricao: str
    peso: int
    perfil: str  # tipos de atendimento em que faz sentido: A, U, I


@dataclass(frozen=True)
class Exame:
    codigo: int
    nome: str
    material: str | None
    unidade: str | None
    ref_min: Decimal | None
    ref_max: Decimal | None
    media: float | None
    desvio: float | None
    casas: int


@dataclass(frozen=True)
class Produto:
    codigo: int
    descricao: str
    principio_ativo: str | None
    concentracao: str | None
    unidade: str
    medicamento: bool
    dose: Decimal | None
    unidade_dose: str | None
    via: str | None
    intervalo_horas: int | None
    se_necessario: bool


def _ler_csv(nome: str) -> list[dict[str, str]]:
    arquivo = resources.files("synthgen").joinpath("data", nome)
    with arquivo.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _dec(valor: str) -> Decimal | None:
    return Decimal(valor) if valor.strip() else None


@cache
def cids() -> tuple[Cid, ...]:
    return tuple(
        Cid(
            codigo=linha["cd_cid"].replace(".", "").strip(),
            descricao=linha["ds_cid"].strip(),
            peso=int(linha["peso"]),
            perfil=linha["perfil"].strip(),
        )
        for linha in _ler_csv("cid10.csv")
    )


@cache
def exames() -> tuple[Exame, ...]:
    return tuple(
        Exame(
            codigo=int(linha["cd_exame"]),
            nome=linha["nm_exame"],
            material=linha["ds_material"] or None,
            unidade=linha["ds_unidade"] or None,
            ref_min=_dec(linha["vl_ref_min"]),
            ref_max=_dec(linha["vl_ref_max"]),
            media=float(linha["media"]) if linha["media"] else None,
            desvio=float(linha["desvio"]) if linha["desvio"] else None,
            casas=int(linha["casas"]) if linha["casas"] else 0,
        )
        for linha in _ler_csv("exames.csv")
    )


@cache
def produtos() -> tuple[Produto, ...]:
    return tuple(
        Produto(
            codigo=int(linha["cd_produto"]),
            descricao=linha["ds_produto"],
            principio_ativo=linha["ds_principio_ativo"] or None,
            concentracao=linha["ds_concentracao"] or None,
            unidade=linha["ds_unidade"],
            medicamento=linha["sn_medicamento"] == "S",
            dose=_dec(linha["dose"]),
            unidade_dose=linha["unidade_dose"] or None,
            via=linha["via"] or None,
            intervalo_horas=int(linha["intervalo"]) if linha["intervalo"] else None,
            se_necessario=linha["se_necessario"] == "S",
        )
        for linha in _ler_csv("produtos.csv")
    )


# Observações que fazem sentido para cada produto. Fora destas listas, a prescrição sai sem observação.
OBS_DILUIR = "DILUIR EM 100ML SF 0,9%"
OBS_REFEICAO = "APOS AS REFEICOES"
OBSERVACOES_POR_PRODUTO: dict[int, str] = {
    **dict.fromkeys((5002, 5004, 5005, 5011, 5017, 5018), OBS_DILUIR),  # endovenosos, menos o próprio soro
    **dict.fromkeys((5008, 5020, 5021), OBS_REFEICAO),  # metformina, prednisona e AAS
}

# Tipos de sinal vital: código interno -> (descrição, unidade "de legado").
# As unidades estão como o ERP grava (MMHG, BPM...). A conversão para UCUM
# acontece no mapper FHIR, não aqui.
TIPOS_SINAL_VITAL: dict[str, tuple[str, str]] = {
    "PAS": ("PRESSAO ARTERIAL SISTOLICA", "MMHG"),
    "PAD": ("PRESSAO ARTERIAL DIASTOLICA", "MMHG"),
    "FC": ("FREQUENCIA CARDIACA", "BPM"),
    "FR": ("FREQUENCIA RESPIRATORIA", "IRPM"),
    "TAX": ("TEMPERATURA AXILAR", "C"),
    "SPO2": ("SATURACAO DE OXIGENIO", "%"),
    "PESO": ("PESO", "KG"),
    "ALT": ("ALTURA", "CM"),
    "HGT": ("GLICEMIA CAPILAR", "MG/DL"),
    "DOR": ("ESCALA DE DOR (0-10)", "PTS"),
}

# (cd_unidade, nome, fantasia, cidade, uf, cep, telefone, endereco)
UNIDADES: tuple[tuple[int, str, str, str, str, str, str, str], ...] = (
    (
        1,
        "HOSPITAL SINTETICO SANTA AURORA",
        "HOSPITAL SANTA AURORA (FICTICIO)",
        "BELEM",
        "PA",
        "66000000",
        "9130000000",
        "AV. FICTICIA DAS MANGUEIRAS, 1000",
    ),
    (
        2,
        "UNIDADE AMBULATORIAL SINTETICA CENTRO",
        "AMBULATORIO CENTRO (FICTICIO)",
        "BELEM",
        "PA",
        "66010000",
        "9130000001",
        "TV. DOS DADOS SINTETICOS, 250",
    ),
)

# (cd_setor, cd_unidade, nome, tipo, ativo)
SETORES: tuple[tuple[int, int, str, str, str], ...] = (
    (10, 1, "PRONTO ATENDIMENTO", "U", "S"),
    (11, 1, "CLINICA MEDICA", "I", "S"),
    (12, 1, "CLINICA CIRURGICA", "I", "S"),
    (13, 1, "UTI ADULTO", "T", "S"),
    (14, 1, "MATERNIDADE", "I", "S"),
    (15, 1, "LABORATORIO DE ANALISES CLINICAS", "L", "S"),
    (16, 1, "FARMACIA CENTRAL", "F", "S"),
    (17, 1, "AMBULATORIO DE ESPECIALIDADES", "A", "S"),
    (18, 1, "PRONTO SOCORRO (DESATIVADO)", "U", "N"),
    (20, 2, "AMBULATORIO CLINICO", "A", "S"),
    (21, 2, "AMBULATORIO DE CARDIOLOGIA", "A", "S"),
    (22, 2, "POSTO DE COLETA", "L", "S"),
)

# (especialidade, CBO, peso na distribuição de médicos)
ESPECIALIDADES_MEDICAS: tuple[tuple[str, str, int], ...] = (
    ("CLINICA MEDICA", "225125", 14),
    ("CARDIOLOGIA", "225120", 6),
    ("CIRURGIA GERAL", "225225", 6),
    ("ORTOPEDIA E TRAUMATOLOGIA", "225270", 5),
    ("GINECOLOGIA E OBSTETRICIA", "225250", 5),
    ("MEDICINA INTENSIVA", "225150", 4),
    ("PNEUMOLOGIA", "225127", 3),
    ("ENDOCRINOLOGIA", "225155", 3),
    ("NEUROLOGIA", "225112", 3),
    ("PSIQUIATRIA", "225133", 2),
)

# (função, CBO, peso)
FUNCOES_ENFERMAGEM: tuple[tuple[str, str, int], ...] = (
    ("ENFERMAGEM", "223505", 2),
    ("TECNICO DE ENFERMAGEM", "322205", 3),
)

# Especialidades preferidas por setor (o resto cai em clínica médica)
ESPECIALIDADE_POR_SETOR: dict[int, tuple[str, ...]] = {
    10: ("CLINICA MEDICA", "CIRURGIA GERAL", "ORTOPEDIA E TRAUMATOLOGIA"),
    11: ("CLINICA MEDICA", "PNEUMOLOGIA", "CARDIOLOGIA", "NEUROLOGIA"),
    12: ("CIRURGIA GERAL", "ORTOPEDIA E TRAUMATOLOGIA"),
    13: ("MEDICINA INTENSIVA",),
    14: ("GINECOLOGIA E OBSTETRICIA",),
    17: ("ENDOCRINOLOGIA", "PNEUMOLOGIA", "NEUROLOGIA", "PSIQUIATRIA", "ORTOPEDIA E TRAUMATOLOGIA"),
    20: ("CLINICA MEDICA", "GINECOLOGIA E OBSTETRICIA"),
    21: ("CARDIOLOGIA",),
}

CIDADES_PACIENTE: tuple[tuple[str, str, str, int], ...] = (
    # (cidade, uf, prefixo de CEP, peso)
    ("BELEM", "PA", "66", 60),
    ("ANANINDEUA", "PA", "67", 15),
    ("MARITUBA", "PA", "67", 6),
    ("BENEVIDES", "PA", "68", 3),
    ("CASTANHAL", "PA", "68", 4),
    ("ABAETETUBA", "PA", "68", 3),
)

QUEIXAS: dict[str, tuple[str, ...]] = {
    "A": (
        "RETORNO",
        "CONSULTA DE ROTINA",
        "RENOVACAO DE RECEITA",
        "AVALIACAO DE EXAMES",
        "DOR LOMBAR HA 2 SEMANAS",
        "CANSACO",
    ),
    "U": (
        "FEBRE HA 3 DIAS",
        "DOR ABDOMINAL",
        "CEFALEIA INTENSA",
        "FALTA DE AR",
        "DOR TORACICA",
        "VOMITOS E DIARREIA",
        "QUEDA DA PROPRIA ALTURA",
        "TOSSE PRODUTIVA",
    ),
    "I": (
        "INTERNACAO PARA TRATAMENTO CLINICO",
        "INTERNACAO CIRURGICA ELETIVA",
        "TRANSFERENCIA DO PRONTO ATENDIMENTO",
        "PARTO",
    ),
}

# Diagnósticos crônicos que podem acompanhar o paciente entre atendimentos
CIDS_CRONICOS: tuple[str, ...] = ("I10", "E119", "E780", "E039", "N189", "J459", "F411", "E669")
