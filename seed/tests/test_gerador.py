from collections import Counter
from datetime import datetime, time

import pytest

from synthgen.catalogos import TIPOS_SINAL_VITAL, cids, exames, produtos
from synthgen.documentos import cns_valido, cpf_valido
from synthgen.gerador import TABELAS, Dataset, Parametros, gerar


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return gerar(Parametros())


def _por_id(ds: Dataset, tabela: str, chave: str) -> dict[object, dict]:
    return {linha[chave]: linha for linha in ds.tabelas[tabela]}


def test_volumes_padrao(ds: Dataset) -> None:
    c = ds.contagens()
    assert c["paciente"] == 500
    assert c["atendimento"] == 2000
    assert c["prestador"] == 100
    assert c["sinal_vital"] > 10_000
    assert c["resultado_exame"] > 3_000
    assert c["prescricao"] > 1_000
    assert c["diagnostico_atendimento"] > 1_500


def test_reprodutivel_com_mesma_seed() -> None:
    p = Parametros(pacientes=60, atendimentos=200)
    assert gerar(p).tabelas == gerar(p).tabelas


def test_seed_diferente_gera_dados_diferentes() -> None:
    a = gerar(Parametros(seed=1, pacientes=60, atendimentos=200))
    b = gerar(Parametros(seed=2, pacientes=60, atendimentos=200))
    assert a.tabelas["paciente"] != b.tabelas["paciente"]


def test_linhas_tem_exatamente_as_colunas_da_tabela(ds: Dataset) -> None:
    for tabela, colunas in TABELAS.items():
        for linha in ds.tabelas[tabela]:
            assert set(linha) == set(colunas), tabela


def test_chaves_primarias_unicas(ds: Dataset) -> None:
    for tabela, colunas in TABELAS.items():
        ids = [linha[colunas[0]] for linha in ds.tabelas[tabela]]
        assert len(ids) == len(set(ids)), tabela


def test_integridade_referencial(ds: Dataset) -> None:
    pacientes = _por_id(ds, "paciente", "cd_paciente")
    prestadores = _por_id(ds, "prestador", "cd_prestador")
    setores = _por_id(ds, "setor", "cd_setor")
    atendimentos = _por_id(ds, "atendimento", "cd_atendimento")
    prescricoes = _por_id(ds, "prescricao", "cd_prescricao")
    cid_ids = {c.codigo for c in cids()}
    exame_ids = {e.codigo for e in exames()}
    produto_ids = {p.codigo for p in produtos()}

    for a in atendimentos.values():
        assert a["cd_paciente"] in pacientes
        assert a["cd_setor"] in setores
        assert a["cd_prestador"] is None or a["cd_prestador"] in prestadores
    for d in ds.tabelas["diagnostico_atendimento"]:
        assert d["cd_atendimento"] in atendimentos
        assert d["cd_cid"] in cid_ids
    for s in ds.tabelas["sinal_vital"]:
        assert s["cd_atendimento"] in atendimentos
        assert s["cd_tipo_sinal"] in TIPOS_SINAL_VITAL
    for r in ds.tabelas["resultado_exame"]:
        assert r["cd_atendimento"] in atendimentos
        assert r["cd_exame"] in exame_ids
    for p in prescricoes.values():
        assert p["cd_atendimento"] in atendimentos
        assert p["cd_prestador"] in prestadores
    for i in ds.tabelas["item_prescricao"]:
        assert i["cd_prescricao"] in prescricoes
        assert i["cd_produto"] in produto_ids


def test_todo_paciente_tem_atendimento(ds: Dataset) -> None:
    com_atendimento = {a["cd_paciente"] for a in ds.tabelas["atendimento"]}
    assert com_atendimento == {p["cd_paciente"] for p in ds.tabelas["paciente"]}


def test_coerencia_temporal(ds: Dataset) -> None:
    pacientes = _por_id(ds, "paciente", "cd_paciente")
    ultimo_atend: dict[int, datetime] = {}
    for a in ds.tabelas["atendimento"]:
        pac = pacientes[a["cd_paciente"]]
        if pac["dt_nascimento"] is not None:
            assert a["dt_atendimento"] >= pac["dt_nascimento"]
        inicio = datetime.combine(a["dt_atendimento"], a["hr_atendimento"] or time(0))
        assert pac["dt_cadastro"] <= inicio
        if a["dt_alta"] is not None:
            assert a["dt_alta"] >= a["dt_atendimento"]
        ultimo_atend[a["cd_paciente"]] = max(ultimo_atend.get(a["cd_paciente"], inicio), inicio)
        assert a["dt_atendimento"] <= Parametros().referencia

    for pac in pacientes.values():
        if pac["sn_obito"] == "S":
            assert pac["dt_obito"] is not None
            assert pac["dt_obito"] >= ultimo_atend[pac["cd_paciente"]].date()


def test_status_e_alta_coerentes(ds: Dataset) -> None:
    for a in ds.tabelas["atendimento"]:
        if a["tp_status"] in ("A", "C"):
            assert a["dt_alta"] is None and a["cd_mot_alta"] is None
        else:
            assert a["cd_mot_alta"] in (1, 2, 3, 4)


def test_existem_internacoes_em_aberto(ds: Dataset) -> None:
    abertas = [a for a in ds.tabelas["atendimento"] if a["tp_atendimento"] == "I" and a["tp_status"] == "A"]
    assert len(abertas) >= 3


def test_documentos_validos_exceto_placeholder(ds: Dataset) -> None:
    for p in ds.tabelas["paciente"]:
        if p["nr_cpf"] not in (None, "00000000000"):
            assert cpf_valido(p["nr_cpf"])
        if p["nr_cns"] is not None:
            assert cns_valido(p["nr_cns"])


def test_sujeira_realista_presente(ds: Dataset) -> None:
    """A camada de mapeamento precisa ter o que tratar."""
    pacientes = ds.tabelas["paciente"]
    sexos = Counter(p["tp_sexo"] for p in pacientes)
    assert {"M", "F", "I", None} <= set(sexos)
    assert any(p["nr_cpf"] == "00000000000" for p in pacientes)
    assert any(p["nr_cpf"] is None for p in pacientes)
    assert any(p["nr_cns"] is None for p in pacientes)
    assert any(p["nr_cns"] and p["nr_cns"][0] in "789" for p in pacientes)  # CNS provisório
    assert any(p["dt_nascimento"] is None for p in pacientes)
    assert any(p["nr_celular"] and "(" in p["nr_celular"] for p in pacientes)  # telefone com máscara
    assert any(a["hr_atendimento"] is None for a in ds.tabelas["atendimento"])
    assert any(a["tp_status"] == "F" and a["dt_alta"] is None for a in ds.tabelas["atendimento"])
    assert any(s["vl_sinal"] is None for s in ds.tabelas["sinal_vital"])
    assert any(s["sn_cancelado"] == "S" for s in ds.tabelas["sinal_vital"])
    assert any(d["sn_confirmado"] is None for d in ds.tabelas["diagnostico_atendimento"])
    itens = ds.tabelas["item_prescricao"]
    assert any(i["nr_intervalo_horas"] is None and i["ds_frequencia"] for i in itens)
    nao_medicamentos = {p.codigo for p in produtos() if not p.medicamento}
    assert any(i["cd_produto"] in nao_medicamentos for i in itens)


def test_cid_sem_ponto_como_no_legado(ds: Dataset) -> None:
    assert all("." not in linha["cd_cid"] for linha in ds.tabelas["cid"])


def test_sinais_vitais_em_faixas_plausiveis(ds: Dataset) -> None:
    faixas = {
        "PAS": (50, 250),
        "PAD": (25, 150),
        "FC": (30, 220),
        "FR": (5, 60),
        "TAX": (33, 42),
        "SPO2": (70, 100),
        "DOR": (0, 10),
    }
    for s in ds.tabelas["sinal_vital"]:
        if s["vl_sinal"] is None or s["cd_tipo_sinal"] not in faixas:
            continue
        minimo, maximo = faixas[s["cd_tipo_sinal"]]
        assert minimo <= float(s["vl_sinal"]) <= maximo, s


def test_exames_liberados_tem_resultado(ds: Dataset) -> None:
    for r in ds.tabelas["resultado_exame"]:
        if r["tp_status"] == "L":
            assert r["dt_liberacao"] is not None
            assert (r["vl_resultado"] is None) != (r["ds_resultado"] is None)
        else:
            assert r["vl_resultado"] is None and r["ds_resultado"] is None


def test_partos_somente_em_mulheres(ds: Dataset) -> None:
    pacientes = _por_id(ds, "paciente", "cd_paciente")
    atendimentos = _por_id(ds, "atendimento", "cd_atendimento")
    for d in ds.tabelas["diagnostico_atendimento"]:
        if d["cd_cid"] in ("O80", "Z349"):
            assert pacientes[atendimentos[d["cd_atendimento"]]["cd_paciente"]]["tp_sexo"] == "F"


def test_observacao_combina_com_a_via(ds: Dataset) -> None:
    vias = {"DILUIR EM 100ML SF 0,9%": "EV", "APOS AS REFEICOES": "VO"}
    com_observacao = [i for i in ds.tabelas["item_prescricao"] if i["ds_observacao"]]
    assert {i["ds_observacao"] for i in com_observacao} == set(vias)
    for i in com_observacao:
        assert i["ds_via"] == vias[i["ds_observacao"]], i
        assert i["cd_produto"] != 5012, "soro não se dilui em soro"
