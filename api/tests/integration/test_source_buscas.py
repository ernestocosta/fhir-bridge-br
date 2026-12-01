"""Buscas do adaptador PostgresErpSource conferidas contra contagens SQL diretas.

Cada teste calcula o total esperado com uma consulta escrita à mão sobre as
tabelas de origem (sem reaproveitar o SQL do adaptador) e compara com o
`total` do Bundle devolvido pela API.
"""

import operator
from collections.abc import Callable
from typing import Any

import pytest

from app.domain import (
    ConditionSearch,
    DateFilter,
    MedicationRequestSearch,
    ObservationSearch,
    ObservationSelector,
    Paging,
    PatientSearch,
)
from app.sources.postgres_erp import PostgresErpSource

pytestmark = pytest.mark.integration

Sql = Callable[..., list[tuple[Any, ...]]]

LOINC = "http://loinc.org"
CPF = "https://saude.gov.br/fhir/sid/cpf"
CNS = "https://saude.gov.br/fhir/sid/cns"
PRONTUARIO = "https://ernestocosta.com/fhir-bridge-br/sid/prontuario"
LOCAL_EXAME = "https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-exame"

# Data de corte no meio do período do seed (2023-12-01 a 2026-11-30)
CORTE = "2026-06-15"
PREFIXOS = {"eq": "=", "ge": ">=", "le": "<=", "gt": ">", "lt": "<"}
COMPARA: dict[str, Callable[[str, str], bool]] = {
    "eq": operator.eq,
    "ge": operator.ge,
    "le": operator.le,
    "gt": operator.gt,
    "lt": operator.lt,
}

# PAD com PAS no mesmo atendimento/data/hora vira componente do painel de pressão
_PAD_DOBRADA = """
    sv.cd_tipo_sinal = 'PAD' AND EXISTS (
        SELECT 1 FROM erp.sinal_vital s2
         WHERE s2.cd_atendimento = sv.cd_atendimento AND s2.cd_tipo_sinal = 'PAS'
           AND s2.dt_coleta = sv.dt_coleta AND s2.hr_coleta IS NOT DISTINCT FROM sv.hr_coleta)
"""


def _contar(sql: Sql, consulta: str, *params: Any) -> int:
    return int(sql(consulta, *params)[0][0])


async def _total(client: Any, caminho: str, params: Any) -> dict[str, Any]:
    r = await client.get(caminho, params=params)
    assert r.status_code == 200, r.text
    corpo: dict[str, Any] = r.json()
    assert corpo["resourceType"] == "Bundle"
    return corpo


def _ids(bundle: dict[str, Any]) -> list[str]:
    return [e["resource"]["id"] for e in bundle.get("entry", [])]


@pytest.fixture(scope="module")
def paciente_com_exames(sql: Sql) -> int:
    """Paciente com mais resultados de hemoglobina, antes e depois do corte."""
    return int(
        sql(
            """SELECT a.cd_paciente FROM erp.resultado_exame r
                 JOIN erp.atendimento a ON a.cd_atendimento = r.cd_atendimento
                WHERE r.cd_exame = 1001
                GROUP BY a.cd_paciente
               HAVING min(r.dt_coleta) < %s AND max(r.dt_coleta) >= %s
                ORDER BY count(*) DESC, a.cd_paciente LIMIT 1""",
            CORTE,
            CORTE,
        )[0][0]
    )


@pytest.fixture(scope="module")
def dia_com_movimento(sql: Sql) -> str:
    """Dia com atendimentos, exames e prescrições, para o prefixo eq não dar zero."""
    return str(
        sql(
            """SELECT a.dt_atendimento FROM erp.atendimento a
                WHERE EXISTS (SELECT 1 FROM erp.resultado_exame r WHERE r.dt_coleta = a.dt_atendimento)
                  AND EXISTS (SELECT 1 FROM erp.prescricao p WHERE p.dt_prescricao = a.dt_atendimento)
                  AND EXISTS (SELECT 1 FROM erp.sinal_vital s WHERE s.dt_coleta = a.dt_atendimento
                                                               AND s.cd_tipo_sinal = 'FC')
                GROUP BY a.dt_atendimento ORDER BY count(*) DESC, a.dt_atendimento LIMIT 1"""
        )[0][0]
    )


def _dia(prefixo: str, dia_com_movimento: str) -> str:
    return dia_com_movimento if prefixo == "eq" else CORTE


# ---------------------------------------------------------------------------
# Prefixos de data
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("prefixo", list(PREFIXOS))
async def test_encounter_prefixos_de_data(client, sql, prefixo, dia_com_movimento) -> None:
    dia = _dia(prefixo, dia_com_movimento)
    esperado = _contar(sql, f"SELECT count(*) FROM erp.atendimento WHERE dt_atendimento {PREFIXOS[prefixo]} %s", dia)
    bundle = await _total(client, "/fhir/Encounter", {"date": f"{prefixo}{dia}", "_count": 100})
    assert bundle["total"] == esperado > 0
    for e in bundle["entry"]:
        inicio = e["resource"]["period"]["start"][:10]
        assert COMPARA[prefixo](inicio, dia), (prefixo, inicio, dia)


@pytest.mark.parametrize("prefixo", list(PREFIXOS))
async def test_observation_lab_prefixos_de_data(client, sql, prefixo, dia_com_movimento) -> None:
    dia = _dia(prefixo, dia_com_movimento)
    esperado = _contar(sql, f"SELECT count(*) FROM erp.resultado_exame WHERE dt_coleta {PREFIXOS[prefixo]} %s", dia)
    bundle = await _total(client, "/fhir/Observation", {"category": "laboratory", "date": f"{prefixo}{dia}"})
    hgt = _contar(
        sql,
        f"SELECT count(*) FROM erp.sinal_vital WHERE cd_tipo_sinal = 'HGT' AND dt_coleta {PREFIXOS[prefixo]} %s",
        dia,
    )
    # categoria laboratory = resultados de exame + glicemia capilar (HGT)
    assert bundle["total"] == esperado + hgt > 0


@pytest.mark.parametrize("prefixo", list(PREFIXOS))
async def test_observation_vital_prefixos_de_data(client, sql, prefixo, dia_com_movimento) -> None:
    dia = _dia(prefixo, dia_com_movimento)
    esperado = _contar(
        sql,
        f"SELECT count(*) FROM erp.sinal_vital WHERE cd_tipo_sinal = 'FC' AND dt_coleta {PREFIXOS[prefixo]} %s",
        dia,
    )
    bundle = await _total(client, "/fhir/Observation", {"code": f"{LOINC}|8867-4", "date": f"{prefixo}{dia}"})
    assert bundle["total"] == esperado > 0


@pytest.mark.parametrize("prefixo", list(PREFIXOS))
async def test_medication_request_prefixos_de_data(client, sql, prefixo, dia_com_movimento) -> None:
    dia = _dia(prefixo, dia_com_movimento)
    esperado = _contar(
        sql,
        f"""SELECT count(*) FROM erp.item_prescricao i
              JOIN erp.prescricao p ON p.cd_prescricao = i.cd_prescricao
              JOIN erp.produto pr ON pr.cd_produto = i.cd_produto
             WHERE pr.sn_medicamento = 'S' AND p.dt_prescricao {PREFIXOS[prefixo]} %s""",
        dia,
    )
    bundle = await _total(client, "/fhir/MedicationRequest", {"authoredon": f"{prefixo}{dia}"})
    assert bundle["total"] == esperado > 0


async def test_precisao_de_mes_e_intervalo_fechado(client, sql) -> None:
    mes = _contar(
        sql, "SELECT count(*) FROM erp.atendimento WHERE dt_atendimento BETWEEN '2026-06-01' AND '2026-06-30'"
    )
    assert (await _total(client, "/fhir/Encounter", {"date": "2026-06"}))["total"] == mes > 0

    fora = _contar(
        sql, "SELECT count(*) FROM erp.atendimento WHERE dt_atendimento NOT BETWEEN '2026-06-01' AND '2026-06-30'"
    )
    assert (await _total(client, "/fhir/Encounter", {"date": "ne2026-06"}))["total"] == fora

    ano = _contar(sql, "SELECT count(*) FROM erp.resultado_exame WHERE dt_coleta BETWEEN '2025-01-01' AND '2025-12-31'")
    lab = await _total(
        client, "/fhir/Observation", [("code", f"{LOCAL_EXAME}|1001,{LOCAL_EXAME}|1002"), ("date", "2025")]
    )
    so_hb_ht = _contar(
        sql,
        "SELECT count(*) FROM erp.resultado_exame "
        "WHERE cd_exame IN (1001, 1002) AND dt_coleta BETWEEN '2025-01-01' AND '2025-12-31'",
    )
    assert lab["total"] == so_hb_ht and 0 < so_hb_ht < ano

    # sa/eb são tratados como gt/lt (colunas DATE, sem sobreposição de intervalo)
    depois = _contar(
        sql,
        "SELECT count(*) FROM erp.prescricao p JOIN erp.item_prescricao i USING (cd_prescricao) "
        "JOIN erp.produto pr USING (cd_produto) WHERE pr.sn_medicamento = 'S' AND p.dt_prescricao > '2026-11-01'",
    )
    assert (await _total(client, "/fhir/MedicationRequest", {"authoredon": "sa2026-11-01"}))["total"] == depois


# ---------------------------------------------------------------------------
# Combinações patient + category + code + date
# ---------------------------------------------------------------------------
async def test_observation_patient_category_code_date(client, sql, paciente_com_exames) -> None:
    p = paciente_com_exames
    esperado = _contar(
        sql,
        """SELECT count(*) FROM erp.resultado_exame r JOIN erp.atendimento a USING (cd_atendimento)
            WHERE a.cd_paciente = %s AND r.cd_exame = 1001 AND r.dt_coleta >= %s""",
        p,
        CORTE,
    )
    params = {
        "patient": f"Patient/{p}",
        "category": "laboratory",
        "code": f"{LOINC}|718-7",
        "date": f"ge{CORTE}",
        "_count": 100,
    }
    bundle = await _total(client, "/fhir/Observation", params)
    assert bundle["total"] == esperado > 0
    for e in bundle["entry"]:
        o = e["resource"]
        assert o["subject"]["reference"] == f"Patient/{p}"
        assert o["code"]["coding"][0]["code"] == "718-7"
        assert o["effectiveDateTime"][:10] >= CORTE

    antes = _contar(
        sql,
        """SELECT count(*) FROM erp.resultado_exame r JOIN erp.atendimento a USING (cd_atendimento)
            WHERE a.cd_paciente = %s AND r.cd_exame = 1001 AND r.dt_coleta < %s""",
        p,
        CORTE,
    )
    params["date"] = f"lt{CORTE}"
    assert (await _total(client, "/fhir/Observation", params))["total"] == antes > 0

    # o mesmo exame pelo código local, sem categoria
    sem_categoria = {"patient": str(p), "code": f"{LOCAL_EXAME}|1001"}
    assert (await _total(client, "/fhir/Observation", sem_categoria))["total"] == esperado + antes


async def test_observation_vitais_do_paciente_com_painel_de_pressao(client, sql, paciente_com_exames) -> None:
    p = paciente_com_exames
    esperado = _contar(
        sql,
        f"""SELECT count(*) FROM erp.sinal_vital sv JOIN erp.atendimento a USING (cd_atendimento)
             WHERE a.cd_paciente = %s AND sv.dt_coleta >= %s
               AND sv.cd_tipo_sinal IN ('PAS', 'PAD', 'FC', 'FR', 'TAX', 'SPO2', 'PESO', 'ALT')
               AND NOT ({_PAD_DOBRADA})""",
        p,
        CORTE,
    )
    bundle = await _total(
        client, "/fhir/Observation", {"patient": p, "category": "vital-signs", "date": f"ge{CORTE}", "_count": 100}
    )
    assert bundle["total"] == esperado > 0


async def test_observation_categoria_e_codigo_que_nao_se_cruzam(client, sql, paciente_com_exames) -> None:
    # hemoglobina não é sinal vital: interseção vazia, Bundle vazio e não erro
    params = {"patient": paciente_com_exames, "category": "vital-signs", "code": f"{LOINC}|718-7", "date": f"ge{CORTE}"}
    bundle = await _total(client, "/fhir/Observation", params)
    assert (bundle["total"] == 0 and "entry" not in bundle) or bundle["entry"] == []

    # HGT: glicemia capilar por LOINC dentro da categoria laboratory
    hgt = _contar(sql, "SELECT count(*) FROM erp.sinal_vital WHERE cd_tipo_sinal = 'HGT' AND dt_coleta >= %s", CORTE)
    lab = await _total(
        client, "/fhir/Observation", {"category": "laboratory", "code": f"{LOINC}|2339-0", "date": f"ge{CORTE}"}
    )
    assert lab["total"] == hgt > 0


async def test_encounter_patient_status_class_date(client, sql) -> None:
    p = _contar(
        sql,
        """SELECT cd_paciente FROM erp.atendimento WHERE tp_atendimento = 'I' AND tp_status = 'F'
            GROUP BY cd_paciente ORDER BY count(*) DESC, cd_paciente LIMIT 1""",
    )
    esperado = _contar(
        sql,
        """SELECT count(*) FROM erp.atendimento
            WHERE cd_paciente = %s AND tp_atendimento = 'I' AND tp_status = 'F' AND dt_atendimento >= '2024-01-01'""",
        p,
    )
    params = {"patient": f"Patient/{p}", "class": "IMP", "status": "finished", "date": "ge2024-01-01"}
    assert (await _total(client, "/fhir/Encounter", params))["total"] == esperado > 0


async def test_medication_request_patient_status_authoredon(client, sql) -> None:
    (p,) = sql(
        """SELECT a.cd_paciente FROM erp.item_prescricao i
             JOIN erp.prescricao pr ON pr.cd_prescricao = i.cd_prescricao
             JOIN erp.atendimento a ON a.cd_atendimento = pr.cd_atendimento
            GROUP BY a.cd_paciente ORDER BY count(*) DESC, a.cd_paciente LIMIT 1"""
    )[0]
    esperado = _contar(
        sql,
        """SELECT count(*) FROM erp.item_prescricao i
             JOIN erp.prescricao p ON p.cd_prescricao = i.cd_prescricao
             JOIN erp.atendimento a ON a.cd_atendimento = p.cd_atendimento
             JOIN erp.produto pr ON pr.cd_produto = i.cd_produto
            WHERE pr.sn_medicamento = 'S' AND a.cd_paciente = %s
              AND p.tp_status = 'F' AND i.tp_status = 'A' AND p.dt_prescricao >= '2024-01-01'""",
        p,
    )
    params = {"patient": p, "status": "completed", "authoredon": "ge2024-01-01", "_count": 100}
    bundle = await _total(client, "/fhir/MedicationRequest", params)
    assert bundle["total"] == esperado > 0
    assert {m["resource"]["status"] for m in bundle["entry"]} == {"completed"}

    # status sem par local correspondente (draft): Bundle vazio, não erro
    assert (await _total(client, "/fhir/MedicationRequest", {"patient": p, "status": "draft"}))["total"] == 0


async def test_condition_patient_e_code(client, sql) -> None:
    cid, n = sql("SELECT cd_cid, count(*) FROM erp.diagnostico_atendimento GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 1")[0]
    bundle = await _total(client, "/fhir/Condition", {"code": f"http://hl7.org/fhir/sid/icd-10|{cid}"})
    assert bundle["total"] == n
    p = _contar(
        sql,
        "SELECT a.cd_paciente FROM erp.diagnostico_atendimento d JOIN erp.atendimento a USING (cd_atendimento) "
        "WHERE d.cd_cid = %s ORDER BY 1 LIMIT 1",
        cid,
    )
    esperado = _contar(
        sql,
        "SELECT count(*) FROM erp.diagnostico_atendimento d JOIN erp.atendimento a USING (cd_atendimento) "
        "WHERE d.cd_cid = %s AND a.cd_paciente = %s",
        cid,
        p,
    )
    assert (await _total(client, "/fhir/Condition", {"patient": p, "code": cid}))["total"] == esperado > 0
    # sistema de código que o servidor não conhece: nada casa
    assert (await _total(client, "/fhir/Condition", {"code": f"urn:outro|{cid}"}))["total"] == 0


# ---------------------------------------------------------------------------
# identifier com e sem system
# ---------------------------------------------------------------------------
async def test_identifier_cpf_com_e_sem_system(client, sql) -> None:
    cpf = sql(
        "SELECT nr_cpf FROM erp.paciente WHERE nr_cpf IS NOT NULL AND nr_cpf <> '00000000000' "
        "ORDER BY cd_paciente LIMIT 1"
    )[0][0]
    esperado = _contar(sql, "SELECT count(*) FROM erp.paciente WHERE nr_cpf = %s", cpf)
    assert (await _total(client, "/fhir/Patient", {"identifier": f"{CPF}|{cpf}"}))["total"] == esperado == 1
    sem_system = _contar(sql, "SELECT count(*) FROM erp.paciente WHERE nr_cpf = %s OR nr_cns = %s", cpf, cpf)
    assert (await _total(client, "/fhir/Patient", {"identifier": cpf}))["total"] == sem_system
    assert (await _total(client, "/fhir/Patient", {"identifier": f"|{cpf}"}))["total"] == sem_system
    # CPF no system de CNS não casa
    assert (await _total(client, "/fhir/Patient", {"identifier": f"{CNS}|{cpf}"}))["total"] == 0


async def test_identifier_placeholder_repetido(client, sql) -> None:
    # a busca é pelo valor gravado; o mapper só deixa de emitir o identifier
    esperado = _contar(sql, "SELECT count(*) FROM erp.paciente WHERE nr_cpf = '00000000000'")
    assert (await _total(client, "/fhir/Patient", {"identifier": f"{CPF}|00000000000"}))["total"] == esperado > 1


async def test_identifier_cns_com_e_sem_system(client, sql) -> None:
    cns = sql("SELECT nr_cns FROM erp.paciente WHERE nr_cns IS NOT NULL ORDER BY cd_paciente LIMIT 1")[0][0].strip()
    esperado = _contar(sql, "SELECT count(*) FROM erp.paciente WHERE nr_cns = %s", cns)
    assert (await _total(client, "/fhir/Patient", {"identifier": f"{CNS}|{cns}"}))["total"] == esperado > 0
    sem_system = _contar(sql, "SELECT count(*) FROM erp.paciente WHERE nr_cpf = %s OR nr_cns = %s", cns, cns)
    assert (await _total(client, "/fhir/Patient", {"identifier": cns}))["total"] == sem_system


async def test_identifier_prontuario_com_e_sem_system(client, sql) -> None:
    cd = _contar(sql, "SELECT cd_paciente FROM erp.paciente ORDER BY cd_paciente OFFSET 7 LIMIT 1")
    com_system = await _total(client, "/fhir/Patient", {"identifier": f"{PRONTUARIO}|{cd}"})
    assert com_system["total"] == 1 and _ids(com_system) == [str(cd)]
    sem_system = _contar(
        sql,
        "SELECT count(*) FROM erp.paciente WHERE nr_cpf = %s OR nr_cns = %s OR cd_paciente = %s",
        str(cd),
        str(cd),
        cd,
    )
    assert (await _total(client, "/fhir/Patient", {"identifier": str(cd)}))["total"] == sem_system == 1
    # prontuário não numérico nunca casa
    assert (await _total(client, "/fhir/Patient", {"identifier": f"{PRONTUARIO}|abc"}))["total"] == 0


async def test_identifier_system_desconhecido(client) -> None:
    assert (await _total(client, "/fhir/Patient", {"identifier": "urn:oid:1.2.3|123"}))["total"] == 0


# ---------------------------------------------------------------------------
# _count e _offset
# ---------------------------------------------------------------------------
async def test_count_no_limite_e_acima(client, sql) -> None:
    total = _contar(sql, "SELECT count(*) FROM erp.atendimento")
    no_limite = await _total(client, "/fhir/Encounter", {"_count": 100})
    assert no_limite["total"] == total and len(no_limite["entry"]) == 100

    acima = await _total(client, "/fhir/Encounter", {"_count": 101})
    assert acima["total"] == total and len(acima["entry"]) == 100
    assert _ids(acima) == _ids(no_limite)
    proximo = next(link["url"] for link in acima["link"] if link["relation"] == "next")
    assert "_count=100" in proximo and "_offset=100" in proximo

    zero = await _total(client, "/fhir/Encounter", {"_count": 0})
    assert zero["total"] == total and not zero.get("entry")


async def test_offset_alem_do_total(client, sql) -> None:
    total = _contar(sql, "SELECT count(*) FROM erp.paciente")
    bundle = await _total(client, "/fhir/Patient", {"_count": 10, "_offset": total + 50})
    assert bundle["total"] == total and not bundle.get("entry")
    relacoes = {link["relation"] for link in bundle["link"]}
    assert "next" not in relacoes and "previous" in relacoes

    ultima = await _total(client, "/fhir/Patient", {"_count": 10, "_offset": total - 3})
    assert len(ultima["entry"]) == 3 and "next" not in {link["relation"] for link in ultima["link"]}


async def test_paginas_cobrem_o_resultado_sem_repetir(client, sql) -> None:
    esperado = _contar(
        sql, "SELECT count(*) FROM erp.resultado_exame WHERE cd_exame = 1040 AND dt_coleta >= '2026-01-01'"
    )
    vistos: list[str] = []
    offset = 0
    while True:
        params = {"code": f"{LOINC}|1988-5", "date": "ge2026-01-01", "_count": 100, "_offset": offset}
        pagina = await _total(client, "/fhir/Observation", params)
        assert pagina["total"] == esperado
        vistos += _ids(pagina)
        offset += 100
        if offset >= esperado:
            break
    assert len(vistos) == len(set(vistos)) == esperado > 100


# ---------------------------------------------------------------------------
# Códigos sem correspondência local
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "params",
    [
        {"code": f"{LOINC}|94500-6"},  # LOINC válido sem exame local
        {"code": "94500-6"},
        {"code": f"{LOINC}|1234-5", "category": "laboratory"},
        {"code": f"{LOCAL_EXAME}|999999"},
        {"code": "urn:outro|718-7"},
        {"category": "imaging"},
        {"category": "laboratory", "code": f"{LOINC}|8867-4,{LOINC}|94500-6"},
    ],
)
async def test_observation_codigo_sem_correspondencia_devolve_bundle_vazio(client, params) -> None:
    r = await client.get("/fhir/Observation", params=params)
    assert r.status_code == 200
    bundle = r.json()
    assert bundle["resourceType"] == "Bundle" and bundle["total"] == 0 and not bundle.get("entry")


async def test_loinc_conhecido_e_desconhecido_na_mesma_lista(client, sql) -> None:
    esperado = _contar(sql, "SELECT count(*) FROM erp.resultado_exame WHERE cd_exame = 1001")
    bundle = await _total(client, "/fhir/Observation", {"code": f"{LOINC}|94500-6,{LOINC}|718-7"})
    assert bundle["total"] == esperado


# ---------------------------------------------------------------------------
# Adaptador direto: caminhos que a API não alcança sozinha
# ---------------------------------------------------------------------------
@pytest.fixture
def fonte(app: Any) -> PostgresErpSource:
    source: PostgresErpSource = app.state.source
    return source


async def test_leituras_inexistentes_ou_malformadas(fonte) -> None:
    for leitura, ids in (
        (fonte.get_patient, ("abc", "999999999")),
        (fonte.get_encounter, ("abc", "999999999")),
        (fonte.get_condition, ("abc", "999999999")),
        (fonte.get_medication_request, ("abc", "999999999")),
        (fonte.get_practitioner, ("abc", "999999999")),
        (fonte.get_observation, ("sv-abc", "sv-999999999", "ex-999999999", "999")),
        (fonte.get_organization, ("un-999", "st-999", "xx-1", "un-")),
        (fonte.patient_everything, ("abc", "999999999")),
    ):
        for valor in ids:
            assert await leitura(valor) is None, (leitura.__name__, valor)


async def test_observation_de_sinal_vital_traz_proveniencia_do_par(fonte, sql) -> None:
    pas = _contar(
        sql,
        """SELECT sv.cd_sinal_vital FROM erp.sinal_vital sv WHERE sv.cd_tipo_sinal = 'PAS'
             AND EXISTS (SELECT 1 FROM erp.sinal_vital d WHERE d.cd_atendimento = sv.cd_atendimento
                           AND d.cd_tipo_sinal = 'PAD' AND d.dt_coleta = sv.dt_coleta
                           AND d.hr_coleta IS NOT DISTINCT FROM sv.hr_coleta)
           ORDER BY 1 LIMIT 1""",
    )
    obs = await fonte.get_observation(f"sv-{pas}")
    assert obs is not None and len(obs.components) == 1
    assert [p.table for p in obs.provenance] == ["ERP.SINAL_VITAL", "ERP.SINAL_VITAL", "ERP.TIPO_SINAL_VITAL"]


async def test_seletores_e_listas_vazias_nao_casam_nada(fonte) -> None:
    vazio = await fonte.list_observations(ObservationSearch(selectors=(ObservationSelector("lab", ()),)))
    assert vazio.total == 0 and vazio.items == ()
    nenhum = await fonte.list_observations(ObservationSearch(selectors=()))
    assert nenhum.total == 0
    sem_sexo = await fonte.search_patients(PatientSearch(sex_codes=()))
    assert sem_sexo.total == 0
    sem_status = await fonte.list_medication_requests(MedicationRequestSearch(status_pairs=()))
    assert sem_status.total == 0
    sem_cid = await fonte.list_conditions(ConditionSearch(cid_codes=()))
    assert sem_cid.total == 0
    paciente_invalido = await fonte.list_conditions(ConditionSearch(patient_id="abc"))
    assert paciente_invalido.total == 0


async def test_identifier_kind_mrn_direto(fonte, sql) -> None:
    cd = _contar(sql, "SELECT min(cd_paciente) FROM erp.paciente")
    pagina = await fonte.search_patients(PatientSearch(identifier_kind="mrn", identifier_value=f" {cd} "))
    assert pagina.total == 1 and pagina.items[0].id == str(cd)
    assert (await fonte.search_patients(PatientSearch(identifier_kind="mrn", identifier_value="x1"))).total == 0


async def test_filtro_de_data_ne_e_paginacao_direta(fonte, sql) -> None:
    from datetime import date

    corte = date(2026, 6, 15)
    esperado = _contar(sql, "SELECT count(*) FROM erp.paciente WHERE dt_nascimento <> %s", corte)
    pagina = await fonte.search_patients(
        PatientSearch(birthdate=(DateFilter("ne", corte, corte),), paging=Paging(count=3, offset=2))
    )
    assert pagina.total == esperado and len(pagina.items) == 3


async def test_ping_falha_com_banco_inacessivel() -> None:
    fora = PostgresErpSource.from_url("postgresql+asyncpg://ninguem:x@127.0.0.1:1/nada", pool_size=1)
    try:
        assert await fora.ping() is False
    finally:
        await fora.close()
