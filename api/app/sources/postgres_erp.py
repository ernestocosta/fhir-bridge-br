"""Adaptador de referência: lê o schema `erp` (ERP sintético) no PostgreSQL.

É o único lugar do projeto que conhece SQL e os nomes das tabelas de origem.
Devolve modelos de domínio; relacionados são carregados em lote (ANY(:ids))
para evitar N+1.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.domain import (
    Condition,
    ConditionSearch,
    DateFilter,
    Encounter,
    EncounterDiagnosis,
    EncounterSearch,
    MedicationRequest,
    MedicationRequestSearch,
    Observation,
    ObservationComponent,
    ObservationSearch,
    Organization,
    Page,
    Paging,
    Patient,
    PatientRecord,
    PatientSearch,
    Practitioner,
    SourceRecord,
)
from app.sources.postgres_schema import ler_estrutura

Row = Mapping[str, Any]

_ACENTOS_DE = "ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ"
_ACENTOS_PARA = "AAAAAEEEEIIIIOOOOOUUUUC"


# ---------------------------------------------------------------------------
# Montagem de WHERE com parâmetros nomeados
# ---------------------------------------------------------------------------
class _Where:
    def __init__(self) -> None:
        self.parts: list[str] = []
        self.params: dict[str, Any] = {}
        self._n = 0

    def p(self, valor: Any) -> str:
        self._n += 1
        nome = f"p{self._n}"
        self.params[nome] = valor
        return f":{nome}"

    def add(self, sql: str) -> None:
        self.parts.append(sql)

    def in_(self, coluna: str, valores: Iterable[Any]) -> None:
        lista = list(valores)
        if not lista:
            self.add("FALSE")
            return
        self.add(f"{coluna} IN ({', '.join(self.p(v) for v in lista)})")

    def date(self, coluna: str, f: DateFilter) -> None:
        if f.op == "eq":
            self.add(f"{coluna} BETWEEN {self.p(f.start)} AND {self.p(f.end)}")
        elif f.op == "ne":
            self.add(f"NOT ({coluna} BETWEEN {self.p(f.start)} AND {self.p(f.end)})")
        elif f.op == "gt":
            self.add(f"{coluna} > {self.p(f.end)}")
        elif f.op == "lt":
            self.add(f"{coluna} < {self.p(f.start)}")
        elif f.op == "ge":
            self.add(f"{coluna} >= {self.p(f.start)}")
        else:  # le
            self.add(f"{coluna} <= {self.p(f.end)}")

    def sql(self) -> str:
        return " AND ".join(self.parts) if self.parts else "TRUE"


def _limite(paging: Paging | None) -> str:
    if paging is None:
        return ""
    return f" LIMIT {int(paging.count)} OFFSET {int(paging.offset)}"


def _id_numerico(valor: str, prefixo: str = "") -> int | None:
    if prefixo:
        if not valor.startswith(prefixo):
            return None
        valor = valor[len(prefixo) :]
    # isascii: "²" passa no isdigit, mas não no int
    return int(valor) if valor.isascii() and valor.isdigit() and len(valor) < 10 else None


def _literal_like(valor: str) -> str:
    """Curingas do LIKE digitados na busca valem como texto comum."""
    return valor.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _s(valor: Any) -> str | None:
    """CHAR/VARCHAR -> str sem espaços; vazio vira None."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def _json_safe(valor: Any) -> Any:
    if isinstance(valor, datetime | date | time):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor)
    return valor


# ---------------------------------------------------------------------------
# SQL
# ---------------------------------------------------------------------------
_PACIENTE = """
SELECT p.*,
       (p.nr_cpf IS NOT NULL AND EXISTS (
            SELECT 1 FROM erp.paciente o WHERE o.nr_cpf = p.nr_cpf AND o.cd_paciente <> p.cd_paciente
       )) AS cpf_compartilhado
  FROM erp.paciente p
"""

_ATENDIMENTO = """
SELECT a.*, s.cd_unidade
  FROM erp.atendimento a
  JOIN erp.setor s ON s.cd_setor = a.cd_setor
"""

_OBSERVACOES = """
WITH obs AS (
    SELECT 'vital'::text AS kind,
           sv.cd_sinal_vital AS num_id,
           a.cd_paciente,
           sv.cd_atendimento,
           sv.cd_tipo_sinal::text AS local_code,
           t.ds_tipo_sinal::text AS local_name,
           sv.sn_cancelado::text AS status_code,
           sv.dt_coleta AS dt,
           sv.hr_coleta AS hr,
           sv.vl_sinal::numeric AS valor,
           NULL::text AS texto,
           t.ds_unidade::text AS unidade,
           NULL::timestamp AS issued,
           sv.cd_prestador AS performer,
           NULL::numeric AS ref_min,
           NULL::numeric AS ref_max,
           pad.cd_sinal_vital AS comp_id,
           pad.vl_sinal::numeric AS comp_valor,
           pad.ds_unidade::text AS comp_unidade
      FROM erp.sinal_vital sv
      JOIN erp.atendimento a ON a.cd_atendimento = sv.cd_atendimento
      JOIN erp.tipo_sinal_vital t ON t.cd_tipo_sinal = sv.cd_tipo_sinal
      LEFT JOIN LATERAL (
            SELECT p.cd_sinal_vital, p.vl_sinal, tp.ds_unidade
              FROM erp.sinal_vital p
              JOIN erp.tipo_sinal_vital tp ON tp.cd_tipo_sinal = p.cd_tipo_sinal
             WHERE sv.cd_tipo_sinal = 'PAS'
               AND p.cd_atendimento = sv.cd_atendimento
               AND p.cd_tipo_sinal = 'PAD'
               AND p.dt_coleta = sv.dt_coleta
               AND p.hr_coleta IS NOT DISTINCT FROM sv.hr_coleta
             ORDER BY p.cd_sinal_vital
             LIMIT 1
      ) pad ON TRUE
     WHERE NOT (
            sv.cd_tipo_sinal = 'PAD' AND EXISTS (
                SELECT 1 FROM erp.sinal_vital s2
                 WHERE s2.cd_atendimento = sv.cd_atendimento
                   AND s2.cd_tipo_sinal = 'PAS'
                   AND s2.dt_coleta = sv.dt_coleta
                   AND s2.hr_coleta IS NOT DISTINCT FROM sv.hr_coleta
            )
     )
    UNION ALL
    SELECT 'lab'::text,
           r.cd_resultado,
           a.cd_paciente,
           r.cd_atendimento,
           r.cd_exame::text,
           e.nm_exame::text,
           r.tp_status::text,
           r.dt_coleta,
           r.hr_coleta,
           r.vl_resultado::numeric,
           r.ds_resultado::text,
           e.ds_unidade::text,
           r.dt_liberacao,
           r.cd_prestador_lib,
           e.vl_ref_min::numeric,
           e.vl_ref_max::numeric,
           NULL::integer,
           NULL::numeric,
           NULL::text
      FROM erp.resultado_exame r
      JOIN erp.atendimento a ON a.cd_atendimento = r.cd_atendimento
      JOIN erp.exame e ON e.cd_exame = r.cd_exame
)
"""

_DIAGNOSTICOS = """
SELECT d.*, a.cd_paciente, c.ds_cid
  FROM erp.diagnostico_atendimento d
  JOIN erp.atendimento a ON a.cd_atendimento = d.cd_atendimento
  JOIN erp.cid c ON c.cd_cid = d.cd_cid
"""

_ITENS = """
SELECT i.cd_item_prescricao, i.cd_prescricao, i.cd_produto, i.qt_dose, i.ds_unidade_dose, i.ds_via,
       i.ds_frequencia, i.nr_intervalo_horas, i.nr_dias, i.sn_se_necessario, i.ds_observacao,
       i.tp_status AS tp_status_item,
       p.cd_atendimento, p.cd_prestador, p.dt_prescricao, p.hr_prescricao, p.dt_validade,
       p.tp_status AS tp_status_prescricao,
       a.cd_paciente,
       pr.ds_produto, pr.ds_principio_ativo, pr.ds_concentracao
  FROM erp.item_prescricao i
  JOIN erp.prescricao p ON p.cd_prescricao = i.cd_prescricao
  JOIN erp.atendimento a ON a.cd_atendimento = p.cd_atendimento
  JOIN erp.produto pr ON pr.cd_produto = i.cd_produto
"""


# ---------------------------------------------------------------------------
# Linha -> domínio
# ---------------------------------------------------------------------------
def _paciente(r: Row, prov: tuple[SourceRecord, ...] = ()) -> Patient:
    return Patient(
        id=str(r["cd_paciente"]),
        name=str(r["nm_paciente"]).strip(),
        social_name=_s(r["nm_social"]),
        sex_code=_s(r["tp_sexo"]),
        birth_date=r["dt_nascimento"],
        cpf=_s(r["nr_cpf"]),
        cns=_s(r["nr_cns"]),
        cpf_shared=bool(r["cpf_compartilhado"]),
        mother_name=_s(r["nm_mae"]),
        marital_status_code=_s(r["tp_estado_civil"]),
        phone=_s(r["nr_fone"]),
        mobile=_s(r["nr_celular"]),
        email=_s(r["ds_email"]),
        street=_s(r["ds_endereco"]),
        number=_s(r["nr_endereco"]),
        complement=_s(r["ds_complemento"]),
        district=_s(r["nm_bairro"]),
        city=_s(r["nm_cidade"]),
        state=_s(r["sg_uf"]),
        postal_code=_s(r["nr_cep"]),
        deceased=r["sn_obito"] == "S",
        death_date=r["dt_obito"],
        active=r["sn_ativo"] == "S",
        provenance=prov,
    )


def _atendimento(r: Row, diags: Sequence[EncounterDiagnosis] = (), prov: tuple[SourceRecord, ...] = ()) -> Encounter:
    return Encounter(
        id=str(r["cd_atendimento"]),
        patient_id=str(r["cd_paciente"]),
        class_code=str(r["tp_atendimento"]).strip(),
        status_code=str(r["tp_status"]).strip(),
        start_date=r["dt_atendimento"],
        start_time=r["hr_atendimento"],
        end_date=r["dt_alta"],
        end_time=r["hr_alta"],
        organization_id=f"st-{r['cd_setor']}",
        facility_id=f"un-{r['cd_unidade']}",
        practitioner_id=str(r["cd_prestador"]) if r["cd_prestador"] is not None else None,
        reason_text=_s(r["ds_queixa"]),
        discharge_code=str(r["cd_mot_alta"]) if r["cd_mot_alta"] is not None else None,
        diagnoses=tuple(diags),
        provenance=prov,
    )


def _observacao(r: Row, prov: tuple[SourceRecord, ...] = ()) -> Observation:
    vital = r["kind"] == "vital"
    componentes: tuple[ObservationComponent, ...] = ()
    if r["comp_id"] is not None:
        componentes = (ObservationComponent(f"sv-{r['comp_id']}", "PAD", r["comp_valor"], _s(r["comp_unidade"])),)
    return Observation(
        id=f"{'sv' if vital else 'ex'}-{r['num_id']}",
        kind="vital" if vital else "lab",
        patient_id=str(r["cd_paciente"]),
        encounter_id=str(r["cd_atendimento"]),
        local_code=str(r["local_code"]).strip(),
        local_name=str(r["local_name"]).strip(),
        status_code=str(r["status_code"]).strip(),
        effective_date=r["dt"],
        effective_time=r["hr"],
        value=r["valor"],
        value_text=_s(r["texto"]),
        unit=_s(r["unidade"]),
        issued=r["issued"],
        performer_id=str(r["performer"]) if r["performer"] is not None else None,
        reference_low=r["ref_min"],
        reference_high=r["ref_max"],
        components=componentes,
        provenance=prov,
    )


def _diagnostico(r: Row, prov: tuple[SourceRecord, ...] = ()) -> Condition:
    return Condition(
        id=str(r["cd_diagnostico_atend"]),
        patient_id=str(r["cd_paciente"]),
        encounter_id=str(r["cd_atendimento"]),
        cid_code=str(r["cd_cid"]).strip(),
        cid_description=_s(r["ds_cid"]),
        rank_code=_s(r["tp_diagnostico"]),
        verification_code=_s(r["sn_confirmado"]),
        recorded_date=r["dt_diagnostico"],
        recorder_id=str(r["cd_prestador"]) if r["cd_prestador"] is not None else None,
        provenance=prov,
    )


def _item(r: Row, prov: tuple[SourceRecord, ...] = ()) -> MedicationRequest:
    return MedicationRequest(
        id=str(r["cd_item_prescricao"]),
        prescription_id=str(r["cd_prescricao"]),
        patient_id=str(r["cd_paciente"]),
        encounter_id=str(r["cd_atendimento"]),
        requester_id=str(r["cd_prestador"]),
        product_code=str(r["cd_produto"]),
        product_name=str(r["ds_produto"]).strip(),
        active_ingredient=_s(r["ds_principio_ativo"]),
        strength=_s(r["ds_concentracao"]),
        prescription_status_code=str(r["tp_status_prescricao"]).strip(),
        item_status_code=str(r["tp_status_item"]).strip(),
        authored_date=r["dt_prescricao"],
        authored_time=r["hr_prescricao"],
        dose=r["qt_dose"],
        dose_unit=_s(r["ds_unidade_dose"]),
        route_code=_s(r["ds_via"]),
        frequency_text=_s(r["ds_frequencia"]),
        interval_hours=r["nr_intervalo_horas"],
        duration_days=r["nr_dias"],
        as_needed=r["sn_se_necessario"] == "S",
        note=_s(r["ds_observacao"]),
        valid_until=r["dt_validade"],
        provenance=prov,
    )


def _prestador(r: Row, prov: tuple[SourceRecord, ...] = ()) -> Practitioner:
    return Practitioner(
        id=str(r["cd_prestador"]),
        name=str(r["nm_prestador"]).strip(),
        council=str(r["tp_conselho"]).strip(),
        council_number=str(r["nr_conselho"]).strip(),
        council_state=str(r["sg_uf_conselho"]).strip(),
        cpf=_s(r["nr_cpf"]),
        sex_code=_s(r["tp_sexo"]),
        cbo=_s(r["cd_cbo"]),
        specialty=_s(r["ds_especialidade"]),
        phone=_s(r["nr_telefone"]),
        email=_s(r["ds_email"]),
        active=r["sn_ativo"] == "S",
        provenance=prov,
    )


def _unidade(r: Row, prov: tuple[SourceRecord, ...] = ()) -> Organization:
    return Organization(
        id=f"un-{r['cd_unidade']}",
        kind="facility",
        name=str(r["nm_unidade"]).strip(),
        alias=_s(r["nm_fantasia"]),
        cnes=_s(r["nr_cnes"]),
        cnpj=_s(r["nr_cnpj"]),
        address_line=_s(r["ds_endereco"]),
        city=_s(r["nm_cidade"]),
        state=_s(r["sg_uf"]),
        postal_code=_s(r["nr_cep"]),
        phone=_s(r["nr_telefone"]),
        active=r["sn_ativo"] == "S",
        provenance=prov,
    )


def _setor(r: Row, prov: tuple[SourceRecord, ...] = ()) -> Organization:
    return Organization(
        id=f"st-{r['cd_setor']}",
        kind="department",
        name=str(r["nm_setor"]).strip(),
        department_type_code=_s(r["tp_setor"]),
        part_of_id=f"un-{r['cd_unidade']}",
        active=r["sn_ativo"] == "S",
        provenance=prov,
    )


# ---------------------------------------------------------------------------
# Adaptador
# ---------------------------------------------------------------------------
class PostgresErpSource:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    @classmethod
    def from_url(cls, url: str, pool_size: int = 5) -> PostgresErpSource:
        # a API nunca grava: a sessão nasce somente leitura, além da permissão do usuário (ver docs/publicacao.md)
        sessao = {"server_settings": {"default_transaction_read_only": "on"}}
        return cls(
            # hide_parameters: um erro do banco não leva os valores da busca para o log
            create_async_engine(url, pool_size=pool_size, pool_pre_ping=True, connect_args=sessao, hide_parameters=True)
        )

    async def close(self) -> None:
        await self.engine.dispose()

    async def describe_schema(self) -> list[dict[str, Any]]:
        return await ler_estrutura(self.engine)

    async def ping(self) -> bool:
        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    # ------------------------------------------------------------ utilidades
    @staticmethod
    async def _all(conn: AsyncConnection, sql: str, params: dict[str, Any] | None = None) -> list[Row]:
        resultado = await conn.execute(text(sql), params or {})
        return [dict(r) for r in resultado.mappings().all()]

    @staticmethod
    async def _count(conn: AsyncConnection, sql: str, params: dict[str, Any]) -> int:
        resultado = await conn.execute(text(f"SELECT count(*) FROM ({sql}) t"), params)
        return int(resultado.scalar_one())

    async def _origem(self, conn: AsyncConnection, tabela: str, chave: str, valor: Any) -> SourceRecord | None:
        linhas = await self._all(conn, f"SELECT * FROM erp.{tabela} WHERE {chave} = :v", {"v": valor})
        if not linhas:
            return None
        return SourceRecord(
            table=f"ERP.{tabela.upper()}",
            row={k.upper(): _json_safe(v) for k, v in linhas[0].items()},
        )

    async def _proveniencia(
        self, conn: AsyncConnection, pares: Iterable[tuple[str, str, Any]]
    ) -> tuple[SourceRecord, ...]:
        registros = [await self._origem(conn, t, c, v) for t, c, v in pares if v is not None]
        return tuple(r for r in registros if r is not None)

    # -------------------------------------------------------------- pacientes
    async def get_patient(self, patient_id: str) -> Patient | None:
        cd = _id_numerico(patient_id)
        if cd is None:
            return None
        async with self.engine.connect() as conn:
            linhas = await self._all(conn, _PACIENTE + " WHERE p.cd_paciente = :id", {"id": cd})
            if not linhas:
                return None
            prov = await self._proveniencia(conn, [("paciente", "cd_paciente", cd)])
            return _paciente(linhas[0], prov)

    async def search_patients(self, criteria: PatientSearch) -> Page[Patient]:
        w = _Where()
        if criteria.identifier_value is not None:
            valor = criteria.identifier_value.strip()
            kind = criteria.identifier_kind
            opcoes: list[str] = []
            if kind in (None, "cpf"):
                opcoes.append(f"p.nr_cpf = {w.p(valor)}")
            if kind in (None, "cns"):
                opcoes.append(f"p.nr_cns = {w.p(valor)}")
            if kind in (None, "mrn") and _id_numerico(valor) is not None:
                opcoes.append(f"p.cd_paciente = {w.p(_id_numerico(valor))}")
            w.add(f"({' OR '.join(opcoes)})" if opcoes else "FALSE")
        if criteria.name:
            termo = w.p(f"%{_literal_like(criteria.name.strip())}%")
            de, para = w.p(_ACENTOS_DE), w.p(_ACENTOS_PARA)
            normal = f"translate(upper({{}}), {de}, {para})"
            w.add(
                f"({normal.format('p.nm_paciente')} LIKE {normal.format(termo)} "
                f"OR {normal.format("coalesce(p.nm_social, '')")} LIKE {normal.format(termo)})"
            )
        for f in criteria.birthdate:
            w.date("p.dt_nascimento", f)
        if criteria.sex_codes is not None:
            w.in_("p.tp_sexo", criteria.sex_codes)

        base = f"{_PACIENTE} WHERE {w.sql()}"
        async with self.engine.connect() as conn:
            total = await self._count(conn, base, w.params)
            linhas = await self._all(conn, base + " ORDER BY p.cd_paciente" + _limite(criteria.paging), w.params)
        return Page(tuple(_paciente(r) for r in linhas), total)

    # ----------------------------------------------------------- atendimentos
    async def _diagnosticos_de(self, conn: AsyncConnection, ids: Sequence[int]) -> dict[int, list[EncounterDiagnosis]]:
        if not ids:
            return {}
        linhas = await self._all(
            conn,
            "SELECT cd_diagnostico_atend, cd_atendimento, tp_diagnostico FROM erp.diagnostico_atendimento "
            "WHERE cd_atendimento = ANY(:ids) ORDER BY cd_diagnostico_atend",
            {"ids": list(ids)},
        )
        por_atendimento: dict[int, list[EncounterDiagnosis]] = defaultdict(list)
        for r in linhas:
            por_atendimento[r["cd_atendimento"]].append(
                EncounterDiagnosis(str(r["cd_diagnostico_atend"]), str(r["tp_diagnostico"]).strip())
            )
        return por_atendimento

    async def get_encounter(self, encounter_id: str) -> Encounter | None:
        cd = _id_numerico(encounter_id)
        if cd is None:
            return None
        async with self.engine.connect() as conn:
            linhas = await self._all(conn, _ATENDIMENTO + " WHERE a.cd_atendimento = :id", {"id": cd})
            if not linhas:
                return None
            diags = await self._diagnosticos_de(conn, [cd])
            prov = await self._proveniencia(conn, [("atendimento", "cd_atendimento", cd)])
            return _atendimento(linhas[0], diags.get(cd, ()), prov)

    def _where_atendimentos(self, criteria: EncounterSearch) -> _Where:
        w = _Where()
        if criteria.patient_id is not None:
            cd = _id_numerico(criteria.patient_id)
            w.add("FALSE" if cd is None else f"a.cd_paciente = {w.p(cd)}")
        for f in criteria.date:
            w.date("a.dt_atendimento", f)
        if criteria.status_codes is not None:
            w.in_("a.tp_status", criteria.status_codes)
        if criteria.class_codes is not None:
            w.in_("a.tp_atendimento", criteria.class_codes)
        return w

    async def _atendimentos(
        self, conn: AsyncConnection, criteria: EncounterSearch, paginar: bool = True
    ) -> Page[Encounter]:
        w = self._where_atendimentos(criteria)
        base = f"{_ATENDIMENTO} WHERE {w.sql()}"
        total = await self._count(conn, base, w.params)
        linhas = await self._all(
            conn,
            base + " ORDER BY a.dt_atendimento, a.cd_atendimento" + (_limite(criteria.paging) if paginar else ""),
            w.params,
        )
        diags = await self._diagnosticos_de(conn, [r["cd_atendimento"] for r in linhas])
        return Page(tuple(_atendimento(r, diags.get(r["cd_atendimento"], ())) for r in linhas), total)

    async def search_encounters(self, criteria: EncounterSearch) -> Page[Encounter]:
        async with self.engine.connect() as conn:
            return await self._atendimentos(conn, criteria)

    # ------------------------------------------------------------ observações
    @staticmethod
    def _where_observacoes(criteria: ObservationSearch) -> _Where:
        w = _Where()
        if criteria.patient_id is not None:
            cd = _id_numerico(criteria.patient_id)
            w.add("FALSE" if cd is None else f"cd_paciente = {w.p(cd)}")
        if criteria.selectors is not None:
            opcoes = []
            for sel in criteria.selectors:
                parte = f"kind = {w.p(sel.kind)}"
                if sel.local_codes is not None:
                    if not sel.local_codes:
                        continue
                    parte += f" AND local_code IN ({', '.join(w.p(c) for c in sel.local_codes)})"
                opcoes.append(f"({parte})")
            w.add(f"({' OR '.join(opcoes)})" if opcoes else "FALSE")
        for f in criteria.date:
            w.date("dt", f)
        return w

    async def _observacoes(
        self, conn: AsyncConnection, criteria: ObservationSearch, paginar: bool = True
    ) -> Page[Observation]:
        w = self._where_observacoes(criteria)
        base = f"{_OBSERVACOES} SELECT * FROM obs WHERE {w.sql()}"
        total = await self._count(conn, base, w.params)
        linhas = await self._all(
            conn,
            base + " ORDER BY dt, hr NULLS FIRST, kind, num_id" + (_limite(criteria.paging) if paginar else ""),
            w.params,
        )
        return Page(tuple(_observacao(r) for r in linhas), total)

    async def get_observation(self, observation_id: str) -> Observation | None:
        kind, prefixo = ("vital", "sv-") if observation_id.startswith("sv-") else ("lab", "ex-")
        cd = _id_numerico(observation_id, prefixo)
        if cd is None:
            return None
        async with self.engine.connect() as conn:
            linhas = await self._all(
                conn, f"{_OBSERVACOES} SELECT * FROM obs WHERE kind = :k AND num_id = :id", {"k": kind, "id": cd}
            )
            if not linhas:
                return None
            r = linhas[0]
            if kind == "vital":
                pares = [
                    ("sinal_vital", "cd_sinal_vital", cd),
                    ("sinal_vital", "cd_sinal_vital", r["comp_id"]),
                    ("tipo_sinal_vital", "cd_tipo_sinal", r["local_code"]),
                ]
            else:
                pares = [("resultado_exame", "cd_resultado", cd), ("exame", "cd_exame", int(r["local_code"]))]
            return _observacao(r, await self._proveniencia(conn, pares))

    async def list_observations(self, criteria: ObservationSearch) -> Page[Observation]:
        async with self.engine.connect() as conn:
            return await self._observacoes(conn, criteria)

    # ----------------------------------------------------------- diagnósticos
    async def _diagnosticos(
        self, conn: AsyncConnection, criteria: ConditionSearch, paginar: bool = True
    ) -> Page[Condition]:
        w = _Where()
        if criteria.patient_id is not None:
            cd = _id_numerico(criteria.patient_id)
            w.add("FALSE" if cd is None else f"a.cd_paciente = {w.p(cd)}")
        if criteria.cid_codes is not None:
            w.in_("d.cd_cid", criteria.cid_codes)
        base = f"{_DIAGNOSTICOS} WHERE {w.sql()}"
        total = await self._count(conn, base, w.params)
        linhas = await self._all(
            conn,
            base + " ORDER BY d.dt_diagnostico, d.cd_diagnostico_atend" + (_limite(criteria.paging) if paginar else ""),
            w.params,
        )
        return Page(tuple(_diagnostico(r) for r in linhas), total)

    async def get_condition(self, condition_id: str) -> Condition | None:
        cd = _id_numerico(condition_id)
        if cd is None:
            return None
        async with self.engine.connect() as conn:
            linhas = await self._all(conn, _DIAGNOSTICOS + " WHERE d.cd_diagnostico_atend = :id", {"id": cd})
            if not linhas:
                return None
            prov = await self._proveniencia(
                conn, [("diagnostico_atendimento", "cd_diagnostico_atend", cd), ("cid", "cd_cid", linhas[0]["cd_cid"])]
            )
            return _diagnostico(linhas[0], prov)

    async def list_conditions(self, criteria: ConditionSearch) -> Page[Condition]:
        async with self.engine.connect() as conn:
            return await self._diagnosticos(conn, criteria)

    # ----------------------------------------------------------- prescrições
    async def _itens(
        self, conn: AsyncConnection, criteria: MedicationRequestSearch, paginar: bool = True
    ) -> Page[MedicationRequest]:
        w = _Where()
        w.add("pr.sn_medicamento = 'S'")  # seringa, luva etc. não são MedicationRequest
        if criteria.patient_id is not None:
            cd = _id_numerico(criteria.patient_id)
            w.add("FALSE" if cd is None else f"a.cd_paciente = {w.p(cd)}")
        if criteria.status_pairs is not None:
            if criteria.status_pairs:
                pares = " OR ".join(
                    f"(p.tp_status = {w.p(pp)} AND i.tp_status = {w.p(ii)})" for pp, ii in criteria.status_pairs
                )
                w.add(f"({pares})")
            else:
                w.add("FALSE")
        for f in criteria.authored:
            w.date("p.dt_prescricao", f)
        base = f"{_ITENS} WHERE {w.sql()}"
        total = await self._count(conn, base, w.params)
        linhas = await self._all(
            conn,
            base + " ORDER BY p.dt_prescricao, i.cd_item_prescricao" + (_limite(criteria.paging) if paginar else ""),
            w.params,
        )
        return Page(tuple(_item(r) for r in linhas), total)

    async def get_medication_request(self, request_id: str) -> MedicationRequest | None:
        cd = _id_numerico(request_id)
        if cd is None:
            return None
        async with self.engine.connect() as conn:
            linhas = await self._all(
                conn, _ITENS + " WHERE pr.sn_medicamento = 'S' AND i.cd_item_prescricao = :id", {"id": cd}
            )
            if not linhas:
                return None
            r = linhas[0]
            prov = await self._proveniencia(
                conn,
                [
                    ("item_prescricao", "cd_item_prescricao", cd),
                    ("prescricao", "cd_prescricao", r["cd_prescricao"]),
                    ("produto", "cd_produto", r["cd_produto"]),
                ],
            )
            return _item(r, prov)

    async def list_medication_requests(self, criteria: MedicationRequestSearch) -> Page[MedicationRequest]:
        async with self.engine.connect() as conn:
            return await self._itens(conn, criteria)

    # ---------------------------------------------------- prestador e unidade
    async def get_practitioner(self, practitioner_id: str) -> Practitioner | None:
        cd = _id_numerico(practitioner_id)
        if cd is None:
            return None
        async with self.engine.connect() as conn:
            linhas = await self._all(conn, "SELECT * FROM erp.prestador WHERE cd_prestador = :id", {"id": cd})
            if not linhas:
                return None
            prov = await self._proveniencia(conn, [("prestador", "cd_prestador", cd)])
            return _prestador(linhas[0], prov)

    async def get_organization(self, organization_id: str) -> Organization | None:
        async with self.engine.connect() as conn:
            if (cd := _id_numerico(organization_id, "un-")) is not None:
                linhas = await self._all(conn, "SELECT * FROM erp.unidade WHERE cd_unidade = :id", {"id": cd})
                prov = await self._proveniencia(conn, [("unidade", "cd_unidade", cd)])
                return _unidade(linhas[0], prov) if linhas else None
            if (cd := _id_numerico(organization_id, "st-")) is not None:
                linhas = await self._all(conn, "SELECT * FROM erp.setor WHERE cd_setor = :id", {"id": cd})
                prov = await self._proveniencia(conn, [("setor", "cd_setor", cd)])
                return _setor(linhas[0], prov) if linhas else None
        return None

    async def search_practitioners(self, paging: Paging) -> Page[Practitioner]:
        async with self.engine.connect() as conn:
            total = await self._count(conn, "SELECT 1 FROM erp.prestador", {})
            linhas = await self._all(conn, "SELECT * FROM erp.prestador ORDER BY cd_prestador" + _limite(paging))
        return Page(tuple(_prestador(r) for r in linhas), total)

    async def search_organizations(self, paging: Paging) -> Page[Organization]:
        """Unidades (un-*) primeiro, depois setores (st-*), cada grupo pelo código."""
        chaves = """
            SELECT 0 AS grupo, cd_unidade AS cd FROM erp.unidade
            UNION ALL
            SELECT 1, cd_setor FROM erp.setor
        """
        async with self.engine.connect() as conn:
            total = await self._count(conn, chaves, {})
            pagina = await self._all(conn, f"SELECT * FROM ({chaves}) k ORDER BY grupo, cd" + _limite(paging))
            unidades = [r["cd"] for r in pagina if r["grupo"] == 0]
            setores = [r["cd"] for r in pagina if r["grupo"] == 1]
            linhas_un = await self._all(
                conn, "SELECT * FROM erp.unidade WHERE cd_unidade = ANY(:ids) ORDER BY cd_unidade", {"ids": unidades}
            )
            linhas_st = await self._all(
                conn, "SELECT * FROM erp.setor WHERE cd_setor = ANY(:ids) ORDER BY cd_setor", {"ids": setores}
            )
        return Page(tuple([*(_unidade(r) for r in linhas_un), *(_setor(r) for r in linhas_st)]), total)

    # ---------------------------------------------------------- $everything
    async def patient_everything(self, patient_id: str) -> PatientRecord | None:
        cd = _id_numerico(patient_id)
        if cd is None:
            return None
        async with self.engine.connect() as conn:
            linhas = await self._all(conn, _PACIENTE + " WHERE p.cd_paciente = :id", {"id": cd})
            if not linhas:
                return None
            pid = str(cd)
            encontros = await self._atendimentos(conn, EncounterSearch(patient_id=pid), paginar=False)
            condicoes = await self._diagnosticos(conn, ConditionSearch(patient_id=pid), paginar=False)
            observacoes = await self._observacoes(conn, ObservationSearch(patient_id=pid), paginar=False)
            itens = await self._itens(conn, MedicationRequestSearch(patient_id=pid), paginar=False)

            prestadores_ids = {
                int(x)
                for x in (
                    *(e.practitioner_id for e in encontros.items),
                    *(c.recorder_id for c in condicoes.items),
                    *(o.performer_id for o in observacoes.items),
                    *(m.requester_id for m in itens.items),
                )
                if x is not None
            }
            setores_ids = {int(e.organization_id[3:]) for e in encontros.items}
            prestadores = await self._all(
                conn,
                "SELECT * FROM erp.prestador WHERE cd_prestador = ANY(:ids) ORDER BY cd_prestador",
                {"ids": sorted(prestadores_ids)},
            )
            setores = await self._all(
                conn,
                "SELECT * FROM erp.setor WHERE cd_setor = ANY(:ids) ORDER BY cd_setor",
                {"ids": sorted(setores_ids)},
            )
            unidades = await self._all(
                conn,
                "SELECT * FROM erp.unidade WHERE cd_unidade = ANY(:ids) ORDER BY cd_unidade",
                {"ids": sorted({s["cd_unidade"] for s in setores})},
            )
        return PatientRecord(
            patient=_paciente(linhas[0]),
            encounters=encontros.items,
            conditions=condicoes.items,
            observations=observacoes.items,
            medication_requests=itens.items,
            practitioners=tuple(_prestador(r) for r in prestadores),
            organizations=tuple([*(_unidade(r) for r in unidades), *(_setor(r) for r in setores)]),
        )
