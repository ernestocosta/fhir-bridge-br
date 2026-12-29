"""Gerador determinístico de dados sintéticos pt-BR para o schema ERP.

Toda aleatoriedade vem de um único `random.Random(seed)` e de uma instância
Faker semeada com o mesmo valor; a data de referência é fixa. Mesma seed +
mesmos parâmetros = mesmo banco, byte a byte.
"""

from __future__ import annotations

import random
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, ClassVar

from faker import Faker

from synthgen import catalogos as cat
from synthgen.documentos import gerar_cnpj, gerar_cns, gerar_coren, gerar_cpf, gerar_crm

Linha = dict[str, Any]

# Ordem de carga (respeita FKs) e colunas de cada tabela
TABELAS: dict[str, tuple[str, ...]] = {
    "unidade": (
        "cd_unidade", "nm_unidade", "nm_fantasia", "nr_cnes", "nr_cnpj", "ds_endereco",
        "nm_cidade", "sg_uf", "nr_cep", "nr_telefone", "sn_ativo",
    ),
    "setor": ("cd_setor", "cd_unidade", "nm_setor", "tp_setor", "sn_ativo"),
    "prestador": (
        "cd_prestador", "nm_prestador", "nr_cpf", "tp_sexo", "tp_conselho", "nr_conselho",
        "sg_uf_conselho", "cd_cbo", "ds_especialidade", "nr_telefone", "ds_email", "sn_ativo",
    ),
    "paciente": (
        "cd_paciente", "nm_paciente", "nm_social", "tp_sexo", "dt_nascimento", "nr_cpf",
        "nr_cns", "nm_mae", "tp_estado_civil", "nr_fone", "nr_celular", "ds_email",
        "ds_endereco", "nr_endereco", "ds_complemento", "nm_bairro", "nm_cidade", "sg_uf",
        "nr_cep", "sn_obito", "dt_obito", "dt_cadastro", "sn_ativo",
    ),
    "cid": ("cd_cid", "ds_cid"),
    "tipo_sinal_vital": ("cd_tipo_sinal", "ds_tipo_sinal", "ds_unidade"),
    "exame": (
        "cd_exame", "nm_exame", "ds_material", "ds_unidade", "vl_ref_min", "vl_ref_max", "sn_ativo",
    ),
    "produto": (
        "cd_produto", "ds_produto", "ds_principio_ativo", "ds_concentracao", "ds_unidade",
        "sn_medicamento", "sn_ativo",
    ),
    "atendimento": (
        "cd_atendimento", "cd_paciente", "cd_prestador", "cd_setor", "tp_atendimento",
        "dt_atendimento", "hr_atendimento", "dt_alta", "hr_alta", "tp_status", "ds_queixa",
        "cd_mot_alta",
    ),
    "diagnostico_atendimento": (
        "cd_diagnostico_atend", "cd_atendimento", "cd_cid", "tp_diagnostico", "sn_confirmado",
        "dt_diagnostico", "cd_prestador",
    ),
    "sinal_vital": (
        "cd_sinal_vital", "cd_atendimento", "cd_tipo_sinal", "vl_sinal", "dt_coleta",
        "hr_coleta", "cd_prestador", "sn_cancelado",
    ),
    "resultado_exame": (
        "cd_resultado", "cd_atendimento", "cd_exame", "dt_coleta", "hr_coleta", "dt_liberacao",
        "vl_resultado", "ds_resultado", "tp_status", "cd_prestador_lib",
    ),
    "prescricao": (
        "cd_prescricao", "cd_atendimento", "cd_prestador", "dt_prescricao", "hr_prescricao",
        "dt_validade", "tp_status",
    ),
    "item_prescricao": (
        "cd_item_prescricao", "cd_prescricao", "cd_produto", "qt_dose", "ds_unidade_dose",
        "ds_via", "ds_frequencia", "nr_intervalo_horas", "nr_dias", "sn_se_necessario",
        "ds_observacao", "tp_status",
    ),
}  # fmt: skip


@dataclass(frozen=True)
class Parametros:
    seed: int = 20261130
    pacientes: int = 500
    atendimentos: int = 2000
    medicos: int = 60
    enfermagem: int = 40
    referencia: date = date(2026, 11, 30)
    anos_historico: int = 3


@dataclass
class Dataset:
    tabelas: dict[str, list[Linha]] = field(default_factory=lambda: {t: [] for t in TABELAS})

    def contagens(self) -> dict[str, int]:
        return {t: len(linhas) for t, linhas in self.tabelas.items()}


@dataclass
class _PerfilPaciente:
    """Estado clínico "latente" que dá coerência aos dados de um paciente."""

    cronicos: list[str]
    peso: float
    altura: float


def _sem_acento(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _arred(valor: float, casas: int) -> Decimal:
    return Decimal(str(round(valor, casas))) if casas else Decimal(round(valor))


class Gerador:
    def __init__(self, params: Parametros) -> None:
        self.p = params
        self.rng = random.Random(params.seed)
        self.fake = Faker("pt_BR")
        self.fake.seed_instance(params.seed)
        self.ds = Dataset()
        self._medicos_por_esp: dict[str, list[int]] = defaultdict(list)
        self._enfermagem: list[int] = []
        self._perfil: dict[int, _PerfilPaciente] = {}
        self._pacientes: dict[int, Linha] = {}
        self._diag_por_atend: dict[int, list[str]] = defaultdict(list)
        self._seq: dict[str, int] = {
            "diagnostico_atendimento": 7_000_000,
            "sinal_vital": 8_000_000,
            "resultado_exame": 9_000_000,
            "prescricao": 6_000_000,
            "item_prescricao": 6_500_000,
        }

    # ------------------------------------------------------------------ util
    def _id(self, tabela: str) -> int:
        self._seq[tabela] += 1
        return self._seq[tabela]

    def _chance(self, p: float) -> bool:
        return self.rng.random() < p

    def _hora(self, inicio: int = 0, fim: int = 23) -> time:
        return time(self.rng.randint(inicio, fim), self.rng.randint(0, 59))

    def _add(self, tabela: str, linha: Linha) -> None:
        self.ds.tabelas[tabela].append(linha)

    def _nome_pessoa(self, sexo: str | None) -> str:
        if sexo == "M":
            primeiro = self.fake.first_name_male()
        elif sexo == "F":
            primeiro = self.fake.first_name_female()
        else:
            primeiro = self.fake.first_name()
        sobrenomes = [self.fake.last_name() for _ in range(self.rng.choice((1, 2, 2, 3)))]
        return " ".join([primeiro, *sobrenomes]).upper()

    def _telefone(self) -> str | None:
        if self._chance(0.15):
            return None
        numero = f"91{self.rng.randint(3000, 3999)}{self.rng.randint(0, 9999):04d}"
        # sujeira: às vezes com máscara, às vezes só dígitos
        if self._chance(0.4):
            return f"({numero[:2]}) {numero[2:6]}-{numero[6:]}"
        return numero

    def _celular(self) -> str | None:
        if self._chance(0.08):
            return None
        numero = f"919{self.rng.randint(8000, 9999)}{self.rng.randint(0, 9999):04d}"
        if self._chance(0.5):
            return f"({numero[:2]}) {numero[2:7]}-{numero[7:]}"
        return numero

    # ------------------------------------------------------------ catálogos
    def _catalogos(self) -> None:
        for cd, nome, fantasia, cidade, uf, cep, fone, endereco in cat.UNIDADES:
            self._add(
                "unidade",
                {
                    "cd_unidade": cd,
                    "nm_unidade": nome,
                    "nm_fantasia": fantasia,
                    "nr_cnes": f"{9_000_000 + self.rng.randint(0, 999_999):07d}",
                    "nr_cnpj": gerar_cnpj(self.rng),
                    "ds_endereco": endereco,
                    "nm_cidade": cidade,
                    "sg_uf": uf,
                    "nr_cep": cep,
                    "nr_telefone": fone,
                    "sn_ativo": "S",
                },
            )
        for cd, unidade, nome, tipo, ativo in cat.SETORES:
            self._add(
                "setor",
                {"cd_setor": cd, "cd_unidade": unidade, "nm_setor": nome, "tp_setor": tipo, "sn_ativo": ativo},
            )
        for c in cat.cids():
            self._add("cid", {"cd_cid": c.codigo, "ds_cid": c.descricao})
        for cd, (desc, unid) in cat.TIPOS_SINAL_VITAL.items():
            self._add("tipo_sinal_vital", {"cd_tipo_sinal": cd, "ds_tipo_sinal": desc, "ds_unidade": unid})
        for e in cat.exames():
            self._add(
                "exame",
                {
                    "cd_exame": e.codigo,
                    "nm_exame": e.nome,
                    "ds_material": e.material,
                    "ds_unidade": e.unidade,
                    "vl_ref_min": e.ref_min,
                    "vl_ref_max": e.ref_max,
                    "sn_ativo": "S",
                },
            )
        for pr in cat.produtos():
            self._add(
                "produto",
                {
                    "cd_produto": pr.codigo,
                    "ds_produto": pr.descricao,
                    "ds_principio_ativo": pr.principio_ativo,
                    "ds_concentracao": pr.concentracao,
                    "ds_unidade": pr.unidade,
                    "sn_medicamento": "S" if pr.medicamento else "N",
                    "sn_ativo": "S",
                },
            )

    # ----------------------------------------------------------- prestadores
    def _prestadores(self) -> None:
        cd = 3000
        especialidades = [e for e, _, _ in cat.ESPECIALIDADES_MEDICAS]
        pesos = [w for _, _, w in cat.ESPECIALIDADES_MEDICAS]
        cbos = {e: cbo for e, cbo, _ in cat.ESPECIALIDADES_MEDICAS}
        # garante ao menos 1 médico por especialidade, o resto por peso
        escolhas = especialidades + self.rng.choices(especialidades, pesos, k=self.p.medicos - len(especialidades))
        for esp in escolhas:
            cd += 1
            sexo = self.rng.choice(("M", "F"))
            nome = self._nome_pessoa(sexo)
            self._add(
                "prestador",
                {
                    "cd_prestador": cd,
                    "nm_prestador": nome,
                    "nr_cpf": None if self._chance(0.2) else gerar_cpf(self.rng),
                    "tp_sexo": sexo,
                    "tp_conselho": "CRM",
                    "nr_conselho": gerar_crm(self.rng),
                    "sg_uf_conselho": "PA",
                    "cd_cbo": cbos[esp],
                    "ds_especialidade": esp,
                    "nr_telefone": self._celular(),
                    "ds_email": None if self._chance(0.3) else self._email(nome, "example.org"),
                    "sn_ativo": "N" if self._chance(0.05) else "S",
                },
            )
            self._medicos_por_esp[esp].append(cd)

        funcoes = [f for f, _, _ in cat.FUNCOES_ENFERMAGEM]
        pesos_f = [w for _, _, w in cat.FUNCOES_ENFERMAGEM]
        cbos_f = {f: cbo for f, cbo, _ in cat.FUNCOES_ENFERMAGEM}
        for funcao in self.rng.choices(funcoes, pesos_f, k=self.p.enfermagem):
            cd += 1
            sexo = self.rng.choices(("M", "F"), (25, 75))[0]
            nome = self._nome_pessoa(sexo)
            self._add(
                "prestador",
                {
                    "cd_prestador": cd,
                    "nm_prestador": nome,
                    "nr_cpf": None if self._chance(0.2) else gerar_cpf(self.rng),
                    "tp_sexo": sexo,
                    "tp_conselho": "COREN",
                    "nr_conselho": gerar_coren(self.rng),
                    "sg_uf_conselho": "PA",
                    "cd_cbo": cbos_f[funcao],
                    "ds_especialidade": funcao,
                    "nr_telefone": self._celular(),
                    "ds_email": None,
                    "sn_ativo": "S",
                },
            )
            self._enfermagem.append(cd)

    def _email(self, nome: str, dominio: str) -> str:
        partes = _sem_acento(nome).lower().split()
        return f"{partes[0]}.{partes[-1]}{self.rng.randint(1, 99)}@{dominio}"

    # ------------------------------------------------------------- pacientes
    def _data_nascimento(self) -> date:
        faixa = self.rng.choices(
            ((0, 11), (12, 17), (18, 39), (40, 59), (60, 79), (80, 98)),
            (8, 6, 30, 28, 21, 7),
        )[0]
        idade = self.rng.randint(*faixa)
        return self.p.referencia - timedelta(days=idade * 365 + self.rng.randint(0, 364))

    def _idade(self, nascimento: date | None, em: date) -> int:
        if nascimento is None:
            return 40
        return em.year - nascimento.year - ((em.month, em.day) < (nascimento.month, nascimento.day))

    def _pacientes_gerar(self) -> None:
        pesos_cidade = [w for *_, w in cat.CIDADES_PACIENTE]
        for i in range(self.p.pacientes):
            cd = 100_001 + i
            sexo = self.rng.choices(("M", "F", "I", None), (47, 49, 2, 2))[0]
            nascimento = self._data_nascimento()
            nasc_gravado = None if self._chance(0.01) else nascimento
            idade = self._idade(nascimento, self.p.referencia)
            nome = self._nome_pessoa(sexo)

            # CPF: crianças pequenas muitas vezes sem CPF; 1% com placeholder "zerado"
            if self._chance(0.01):
                cpf: str | None = "00000000000"
            elif self._chance(0.35 if idade < 12 else 0.07):
                cpf = None
            else:
                cpf = gerar_cpf(self.rng)
            cns = None if self._chance(0.25) else gerar_cns(self.rng, provisorio=self._chance(0.1))

            cidade, uf, prefixo_cep, _ = self.rng.choices(cat.CIDADES_PACIENTE, pesos_cidade)[0]
            if self._chance(0.05):
                cidade, uf, prefixo_cep = "SAO LUIS", "MA", "65"

            estado_civil = None
            if idade >= 18:
                estado_civil = self.rng.choices(("S", "C", "V", "D", "U", None), (35, 35, 6, 8, 10, 6))[0]

            nm_social = None
            if sexo in ("M", "F") and idade >= 16 and self._chance(0.015):
                nm_social = self._nome_pessoa("F" if sexo == "M" else "M").split()[0]

            # perfil latente
            cronicos: list[str] = []
            if idade >= 35:
                for cid_cronico, prob in (("I10", 0.35), ("E119", 0.15), ("E780", 0.15), ("E669", 0.1)):
                    if self._chance(prob * (1.4 if idade >= 60 else 1.0)):
                        cronicos.append(cid_cronico)
                if sexo == "F" and self._chance(0.08):
                    cronicos.append("E039")
                if idade >= 60 and self._chance(0.06):
                    cronicos.append("N189")
            if self._chance(0.06):
                cronicos.append("J459")
            if idade >= 18 and self._chance(0.05):
                cronicos.append("F411")

            if idade >= 18:
                altura = self.rng.gauss(171 if sexo == "M" else 160, 7)
                peso = max(42.0, self.rng.gauss(78 if sexo == "M" else 67, 13) + (8 if "E669" in cronicos else 0))
            else:
                altura = 50 + idade * 6.2 + self.rng.gauss(0, 4)
                peso = max(3.0, 3.3 + idade * 2.6 + self.rng.gauss(0, 2))
            self._perfil[cd] = _PerfilPaciente(cronicos=cronicos, peso=peso, altura=altura)

            linha: Linha = {
                "cd_paciente": cd,
                "nm_paciente": nome,
                "nm_social": nm_social,
                "tp_sexo": sexo,
                "dt_nascimento": nasc_gravado,
                "nr_cpf": cpf,
                "nr_cns": cns,
                "nm_mae": None if self._chance(0.15) else self._nome_pessoa("F"),
                "tp_estado_civil": estado_civil,
                "nr_fone": self._telefone(),
                "nr_celular": self._celular(),
                "ds_email": None if self._chance(0.45) else self._email(nome, "example.com"),
                "ds_endereco": None if self._chance(0.03) else _sem_acento(self.fake.street_name()).upper(),
                "nr_endereco": self.rng.choices((str(self.rng.randint(1, 3500)), "S/N", None), (80, 10, 10))[0],
                "ds_complemento": self.rng.choice((None, None, None, "CASA", f"APTO {self.rng.randint(101, 1204)}")),
                "nm_bairro": _sem_acento(self.fake.bairro()).upper(),
                "nm_cidade": cidade,
                "sg_uf": uf,
                "nr_cep": None if self._chance(0.05) else f"{prefixo_cep}{self.rng.randint(0, 999_999):06d}",
                "sn_obito": "N",
                "dt_obito": None,
                "dt_cadastro": None,  # definido depois do primeiro atendimento
                "sn_ativo": "S",
                "_nascimento_real": nascimento,
            }
            self._pacientes[cd] = linha

    # ---------------------------------------------------------- atendimentos
    def _medico_para_setor(self, setor: int) -> int:
        preferidas = cat.ESPECIALIDADE_POR_SETOR.get(setor, ("CLINICA MEDICA",))
        candidatos = [m for e in preferidas for m in self._medicos_por_esp.get(e, [])]
        if not candidatos:
            candidatos = self._medicos_por_esp["CLINICA MEDICA"]
        return self.rng.choice(candidatos)

    def _cid_principal(self, tipo: str, sexo: str | None, idade: int) -> str:
        candidatos: list[cat.Cid] = []
        for c in cat.cids():
            if tipo not in c.perfil:
                continue
            if c.codigo in ("O80", "Z349") and (sexo != "F" or not 15 <= idade <= 45):
                continue
            if c.codigo in ("I219", "I200", "I48", "I509", "I639", "N189", "J441") and idade < 35:
                continue
            candidatos.append(c)
        return self.rng.choices(candidatos, [c.peso for c in candidatos])[0].codigo

    def _atendimentos_gerar(self) -> None:
        pacientes = list(self._pacientes)
        # todo paciente tem pelo menos 1 atendimento; o restante segue uma cauda longa
        extras = max(0, self.p.atendimentos - len(pacientes))
        atividade = [self.rng.paretovariate(1.6) for _ in pacientes]
        donos = pacientes + self.rng.choices(pacientes, atividade, k=extras)

        inicio = self.p.referencia - timedelta(days=365 * self.p.anos_historico)
        brutos: list[Linha] = []
        for cd_paciente in donos:
            pac = self._pacientes[cd_paciente]
            nascimento: date = pac["_nascimento_real"]
            menor = max(inicio, nascimento)
            dias = (self.p.referencia - menor).days
            if self._chance(0.04):
                # concentra alguns atendimentos nos últimos dias (internações em aberto para a demo)
                dias = min(dias, 6)
                menor = self.p.referencia - timedelta(days=dias)
            data = menor + timedelta(days=self.rng.randint(0, max(dias, 0)))
            idade = self._idade(nascimento, data)
            tipo = self.rng.choices(("A", "U", "I"), (55, 30, 15))[0]
            cid_principal = self._cid_principal(tipo, pac["tp_sexo"], idade)

            if tipo == "A":
                setor = self.rng.choice((17, 20, 21) if idade >= 18 else (17, 20))
                if setor == 21 and cid_principal not in ("I10", "I48", "I509", "E780"):
                    setor = 20
                hora = self._hora(7, 17)
            elif tipo == "U":
                setor = 10
                hora = self._hora()
            else:
                if cid_principal == "O80":
                    setor = 14
                elif cid_principal in ("K358", "K802", "S525", "S826", "N200"):
                    setor = 12
                elif self._chance(0.12) and idade >= 18:
                    setor = 13
                else:
                    setor = 11
                hora = self._hora()

            brutos.append(
                {
                    "cd_paciente": cd_paciente,
                    "tp_atendimento": tipo,
                    "cd_setor": setor,
                    "dt_atendimento": data,
                    "_hora_real": hora,
                    "_cid": cid_principal,
                    "_idade": idade,
                }
            )

        # IDs em ordem cronológica, como uma sequence de ERP
        brutos.sort(key=lambda a: (a["dt_atendimento"], a["_hora_real"], a["cd_paciente"]))
        for i, a in enumerate(brutos):
            a["cd_atendimento"] = 4_000_001 + i
            self._finalizar_atendimento(a)

        self._obitos_e_cadastro()

    def _finalizar_atendimento(self, a: Linha) -> None:
        tipo = a["tp_atendimento"]
        inicio = datetime.combine(a["dt_atendimento"], a["_hora_real"])
        ref_fim = datetime.combine(self.p.referencia, time(23, 59))

        if tipo == "A":
            duracao = timedelta(minutes=self.rng.randint(15, 70))
        elif tipo == "U":
            duracao = timedelta(hours=self.rng.uniform(1.5, 14))
        else:
            dias = self.rng.choices((1, 2, 3, 4, 5, 7, 10, 14, 21), (8, 14, 16, 14, 12, 12, 10, 8, 6))[0]
            if a["cd_setor"] == 13:
                dias += self.rng.randint(2, 8)
            duracao = timedelta(days=dias, hours=self.rng.uniform(-6, 6))
        fim = inicio + duracao

        status = "F"
        if self._chance(0.03):
            status = "C"
        elif fim > ref_fim:
            status = "A"

        a["cd_prestador"] = None if self._chance(0.02) else self._medico_para_setor(a["cd_setor"])
        a["hr_atendimento"] = None if self._chance(0.03) else a["_hora_real"]
        a["tp_status"] = status
        a["ds_queixa"] = None if self._chance(0.2) else self.rng.choice(cat.QUEIXAS[tipo])
        a["_inicio"] = inicio
        if status == "F":
            # sujeira: 5% dos ambulatoriais fechados sem data de alta
            if tipo == "A" and self._chance(0.05):
                a["dt_alta"], a["hr_alta"] = None, None
            else:
                a["dt_alta"], a["hr_alta"] = fim.date(), time(fim.hour, fim.minute)
            a["cd_mot_alta"] = self.rng.choices((1, 2, 3), (94, 3, 3))[0]
            a["_fim"] = fim
        else:
            a["dt_alta"], a["hr_alta"], a["cd_mot_alta"] = None, None, None
            a["_fim"] = ref_fim if status == "A" else inicio
        self._add("atendimento", a)

    def _obitos_e_cadastro(self) -> None:
        por_paciente: dict[int, list[Linha]] = defaultdict(list)
        for a in self.ds.tabelas["atendimento"]:
            por_paciente[a["cd_paciente"]].append(a)
        for cd, atends in por_paciente.items():
            pac = self._pacientes[cd]
            primeiro = atends[0]
            cadastro = primeiro["_inicio"] - timedelta(minutes=self.rng.randint(5, 60 * 24 * 30))
            nascimento = datetime.combine(pac["_nascimento_real"], time(0, 0))
            pac["dt_cadastro"] = max(cadastro, min(nascimento, primeiro["_inicio"]))
            ultimo = atends[-1]
            idade = ultimo["_idade"]
            prob = 0.25 if idade >= 70 else 0.08
            if (
                ultimo["tp_atendimento"] == "I"
                and ultimo["tp_status"] == "F"
                and ultimo["dt_alta"] is not None
                and self._chance(prob)
            ):
                ultimo["cd_mot_alta"] = 4
                pac["sn_obito"] = "S"
                pac["dt_obito"] = ultimo["dt_alta"]
                pac["sn_ativo"] = "N"
        for pac in self._pacientes.values():
            self._add("paciente", pac)

    # ------------------------------------------------------------ diagnóstico
    def _diagnosticos(self) -> None:
        for a in self.ds.tabelas["atendimento"]:
            if a["tp_status"] == "C" or self._chance(0.08):
                continue
            perfil = self._perfil[a["cd_paciente"]]
            cids = [a["_cid"]]
            secundarios = [c for c in perfil.cronicos if c != a["_cid"]]
            n_sec = self.rng.randint(0, 3 if a["tp_atendimento"] == "I" else 1)
            cids += self.rng.sample(secundarios, min(n_sec, len(secundarios)))
            for ordem, cid in enumerate(cids):
                self._add(
                    "diagnostico_atendimento",
                    {
                        "cd_diagnostico_atend": self._id("diagnostico_atendimento"),
                        "cd_atendimento": a["cd_atendimento"],
                        "cd_cid": cid,
                        "tp_diagnostico": "P" if ordem == 0 else "S",
                        "sn_confirmado": self.rng.choices(("S", "N", None), (75, 15, 10))[0],
                        "dt_diagnostico": a["dt_atendimento"],
                        "cd_prestador": a["cd_prestador"],
                    },
                )
            self._diag_por_atend[a["cd_atendimento"]] = cids

    # ----------------------------------------------------------- sinais vitais
    def _valor_sinal(self, tipo: str, a: Linha, perfil: _PerfilPaciente, cids: list[str]) -> float:
        idade = a["_idade"]
        g = self.rng.gauss
        febre = any(c in cids for c in ("A90", "J189", "J111", "J039", "N390", "U071", "R509", "B349", "L039"))
        resp = any(c in cids for c in ("J189", "J441", "U071", "J459"))
        crianca = idade < 12
        if tipo == "PAS":
            return g(148 if "I10" in perfil.cronicos else (100 if crianca else 122), 14)
        if tipo == "PAD":
            return g(92 if "I10" in perfil.cronicos else (62 if crianca else 78), 9)
        if tipo == "FC":
            return g((105 if crianca else 80) + (14 if febre else 0), 11)
        if tipo == "FR":
            return g((24 if crianca else 17) + (5 if resp else 0), 2.5)
        if tipo == "TAX":
            return g(38.4 if febre and self._chance(0.6) else 36.4, 0.35)
        if tipo == "SPO2":
            return min(100.0, g(92 if resp else 97.5, 2 if resp else 1))
        if tipo == "PESO":
            return perfil.peso + g(0, 0.6)
        if tipo == "ALT":
            return perfil.altura
        if tipo == "HGT":
            return g(195 if "E119" in perfil.cronicos else 102, 45 if "E119" in perfil.cronicos else 14)
        return float(self.rng.choices(range(11), (30, 8, 10, 10, 9, 9, 7, 6, 5, 3, 3))[0])  # DOR

    def _registrar_sinais(self, a: Linha, quando: datetime, tipos: tuple[str, ...]) -> None:
        perfil = self._perfil[a["cd_paciente"]]
        cids = self._diag_por_atend.get(a["cd_atendimento"], [a["_cid"]])
        enfermeiro = None if self._chance(0.1) else self.rng.choice(self._enfermagem)
        hora_nula = self._chance(0.02)
        for tipo in tipos:
            valor = self._valor_sinal(tipo, a, perfil, cids)
            casas = 1 if tipo in ("TAX", "PESO") else 0
            self._add(
                "sinal_vital",
                {
                    "cd_sinal_vital": self._id("sinal_vital"),
                    "cd_atendimento": a["cd_atendimento"],
                    "cd_tipo_sinal": tipo,
                    "vl_sinal": None if self._chance(0.01) else _arred(max(valor, 0.0), casas),
                    "dt_coleta": quando.date(),
                    "hr_coleta": None if hora_nula else time(quando.hour, quando.minute),
                    "cd_prestador": enfermeiro,
                    "sn_cancelado": "S" if self._chance(0.01) else "N",
                },
            )

    def _sinais_vitais(self) -> None:
        core = ("PAS", "PAD", "FC", "FR", "TAX", "SPO2")
        for a in self.ds.tabelas["atendimento"]:
            if a["tp_status"] == "C":
                continue
            inicio: datetime = a["_inicio"]
            perfil = self._perfil[a["cd_paciente"]]
            diabetico = "E119" in perfil.cronicos
            if a["tp_atendimento"] == "A":
                if self._chance(0.6):
                    extras = ("PESO", "ALT") if self._chance(0.5) else ()
                    self._registrar_sinais(a, inicio + timedelta(minutes=5), ("PAS", "PAD", "FC", *extras))
            elif a["tp_atendimento"] == "U":
                tipos = core + (("HGT",) if diabetico or self._chance(0.15) else ()) + ("DOR",)
                self._registrar_sinais(a, inicio + timedelta(minutes=self.rng.randint(5, 30)), tipos)
                if self._chance(0.4):
                    self._registrar_sinais(a, inicio + timedelta(hours=self.rng.uniform(2, 5)), core)
            else:
                fim: datetime = a["_fim"]
                self._registrar_sinais(a, inicio + timedelta(minutes=20), (*core, "PESO", "ALT", "DOR"))
                por_dia = 4 if a["cd_setor"] == 13 else 3
                momento = inicio + timedelta(hours=24 / por_dia)
                limite = min(fim, inicio + timedelta(days=12))
                while momento < limite:
                    tipos = core + (("HGT",) if diabetico else ())
                    self._registrar_sinais(a, momento + timedelta(minutes=self.rng.randint(-40, 40)), tipos)
                    momento += timedelta(hours=24 / por_dia)

    # ------------------------------------------------------------------ exames
    PAINEIS: ClassVar[dict[str, tuple[int, ...]]] = {
        "hemograma": (1001, 1002, 1003, 1004),
        "bioquimica": (1010, 1020, 1021, 1030, 1031),
        "inflamatorio": (1040,),
        "hepatico": (1050, 1051),
        "ambulatorial": (1010, 1011, 1060, 1070, 1020),
    }

    def _valor_exame(self, ex: cat.Exame, perfil: _PerfilPaciente, cids: list[str]) -> float:
        assert ex.media is not None and ex.desvio is not None
        media, desvio = ex.media, ex.desvio * 0.5
        infeccao = any(c in cids for c in ("J189", "N390", "K358", "L039", "U071", "J111"))
        if ex.codigo in (1010, 1011) and "E119" in perfil.cronicos:
            media = 168 if ex.codigo == 1010 else 8.1
            desvio = 40 if ex.codigo == 1010 else 1.2
        elif ex.codigo in (1003, 1040) and infeccao:
            media = 15500 if ex.codigo == 1003 else 95
            desvio = 4000 if ex.codigo == 1003 else 50
        elif ex.codigo in (1020, 1021) and "N189" in perfil.cronicos:
            media = 2.6 if ex.codigo == 1020 else 85
        elif ex.codigo == 1060 and "E780" in perfil.cronicos:
            media = 245
        return max(self.rng.gauss(media, desvio), 0.01)

    def _coletar(self, a: Linha, quando: datetime, painel: tuple[int, ...]) -> None:
        exames = {e.codigo: e for e in cat.exames()}
        perfil = self._perfil[a["cd_paciente"]]
        cids = self._diag_por_atend.get(a["cd_atendimento"], [a["_cid"]])
        recente = (datetime.combine(self.p.referencia, time(23, 59)) - quando) < timedelta(days=2)
        for cd in painel:
            ex = exames[cd]
            status = self.rng.choices(("L", "P", "C"), (60, 40, 0) if recente else (95, 2, 3))[0]
            valor: Decimal | None = None
            texto: str | None = None
            liberacao: datetime | None = None
            if status == "L":
                liberacao = quando + timedelta(hours=self.rng.uniform(1.5, 8))
                if ex.media is None:
                    texto = "REAGENTE" if "A90" in cids and self._chance(0.75) else "NAO REAGENTE"
                else:
                    valor = _arred(self._valor_exame(ex, perfil, cids), ex.casas)
            self._add(
                "resultado_exame",
                {
                    "cd_resultado": self._id("resultado_exame"),
                    "cd_atendimento": a["cd_atendimento"],
                    "cd_exame": cd,
                    "dt_coleta": quando.date(),
                    "hr_coleta": time(quando.hour, quando.minute),
                    "dt_liberacao": liberacao,
                    "vl_resultado": valor,
                    "ds_resultado": texto,
                    "tp_status": status,
                    "cd_prestador_lib": self.rng.choice(self._medicos_por_esp["CLINICA MEDICA"]) if liberacao else None,
                },
            )

    def _exames(self) -> None:
        for a in self.ds.tabelas["atendimento"]:
            if a["tp_status"] == "C":
                continue
            inicio: datetime = a["_inicio"]
            cids = self._diag_por_atend.get(a["cd_atendimento"], [a["_cid"]])
            tipo = a["tp_atendimento"]
            if tipo == "A":
                if self._chance(0.25) and a["_idade"] >= 12:
                    self._coletar(a, inicio + timedelta(minutes=30), self.PAINEIS["ambulatorial"])
            elif tipo == "U":
                if self._chance(0.45):
                    painel = self.PAINEIS["hemograma"] + self.PAINEIS["inflamatorio"]
                    if self._chance(0.5):
                        painel += self.PAINEIS["bioquimica"]
                    if "A90" in cids:
                        painel += (1080,)
                    self._coletar(a, inicio + timedelta(minutes=self.rng.randint(20, 90)), painel)
            else:
                admissao = (
                    self.PAINEIS["hemograma"]
                    + self.PAINEIS["bioquimica"]
                    + self.PAINEIS["inflamatorio"]
                    + (self.PAINEIS["hepatico"] if self._chance(0.4) else ())
                )
                self._coletar(a, inicio + timedelta(hours=1), admissao)
                momento = inicio + timedelta(days=self.rng.choice((2, 3)))
                limite = min(a["_fim"], inicio + timedelta(days=12))
                while momento < limite:
                    controle = datetime.combine(momento.date(), time(6, self.rng.randint(0, 50)))
                    self._coletar(a, controle, self.PAINEIS["hemograma"] + self.PAINEIS["inflamatorio"])
                    momento += timedelta(days=self.rng.choice((2, 3)))

    # ------------------------------------------------------------- prescrição
    def _itens_para(self, a: Linha, cids: list[str]) -> list[int]:
        tipo = a["tp_atendimento"]
        perfil = self._perfil[a["cd_paciente"]]
        hospitalar = tipo in ("U", "I")
        itens: list[int] = []
        itens.append(self.rng.choice((5002, 5017)) if hospitalar else self.rng.choice((5001, 5003)))
        if any(c in cids for c in ("J189", "N390", "L039", "K358")):
            itens.append(5004 if hospitalar else 5013)
        if any(c in cids for c in ("J039", "J111")) and not hospitalar:
            itens.append(self.rng.choice((5013, 5014)))
        if any(c in cids for c in ("A09", "K297", "R104")):
            itens.append(self.rng.choice((5011, 5023)) if hospitalar else 5006)
        if any(c in cids for c in ("J459", "J441")):
            itens += [5019, 5020] if not hospitalar else [5019, 5024]
        cronicos = {"I10": 5007, "E119": 5008, "E780": 5022, "E039": 5025}
        for cid, produto in cronicos.items():
            if cid in perfil.cronicos and (tipo != "U" or self._chance(0.3)):
                itens.append(produto)
        if tipo == "I":
            itens.append(5005)
            if a["_idade"] >= 18 and self._chance(0.7):
                itens.append(5010)
            if "E119" in perfil.cronicos:
                itens.append(5009)
            if any(c in cids for c in ("I219", "I200", "I639")):
                itens.append(5021)
            if "I509" in cids:
                itens.append(5016)
            if self._chance(0.3):
                itens.append(self.rng.choice((5090, 5091, 5092)))  # material: não é medicamento
        if hospitalar and self._chance(0.6):
            itens.append(5012)
        return list(dict.fromkeys(itens))  # remove duplicados mantendo ordem

    def _frequencia(self, intervalo: int | None, se_necessario: bool) -> str | None:
        if intervalo is None:
            return None
        texto = "1X AO DIA" if intervalo == 24 else f"{intervalo}/{intervalo}H"
        if se_necessario:
            texto = f"SN {texto}" if self._chance(0.5) else "SE NECESSARIO"
        return texto

    def _observacao(self, pr: cat.Produto) -> str | None:
        if not pr.medicamento:
            return None
        # sorteia sempre e filtra depois, para a mesma semente continuar dando a mesma base
        sorteada = self.rng.choice((None, None, None, cat.OBS_DILUIR, cat.OBS_REFEICAO))
        return sorteada if sorteada == cat.OBSERVACOES_POR_PRODUTO.get(pr.codigo) else None

    def _prescrever(self, a: Linha, quando: datetime, cids: list[str], ultima: bool) -> None:
        produtos = {p.codigo: p for p in cat.produtos()}
        tipo = a["tp_atendimento"]
        if self._chance(0.02):
            status = "C"
        elif self._chance(0.02):
            status = "S"
        elif tipo == "I" and ultima and a["tp_status"] == "A":
            status = "A"
        else:
            status = "F"
        cd_presc = self._id("prescricao")
        nr_dias = self.rng.choice((5, 7, 10, 30, 30, 90)) if tipo == "A" else None
        validade = quando + (timedelta(days=nr_dias) if nr_dias else timedelta(hours=24))
        prescritor = a["cd_prestador"] or self._medico_para_setor(a["cd_setor"])
        self._add(
            "prescricao",
            {
                "cd_prescricao": cd_presc,
                "cd_atendimento": a["cd_atendimento"],
                "cd_prestador": prescritor,
                "dt_prescricao": quando.date(),
                "hr_prescricao": None if self._chance(0.02) else time(quando.hour, quando.minute),
                "dt_validade": None if self._chance(0.05) else validade,
                "tp_status": status,
            },
        )
        for cd_produto in self._itens_para(a, cids):
            pr = produtos[cd_produto]
            intervalo = pr.intervalo_horas
            self._add(
                "item_prescricao",
                {
                    "cd_item_prescricao": self._id("item_prescricao"),
                    "cd_prescricao": cd_presc,
                    "cd_produto": cd_produto,
                    "qt_dose": pr.dose if pr.medicamento else Decimal(1),
                    "ds_unidade_dose": pr.unidade_dose if pr.medicamento else "UN",
                    "ds_via": pr.via,
                    "ds_frequencia": self._frequencia(intervalo, pr.se_necessario),
                    # sujeira: 10% sem intervalo numérico, só o texto
                    "nr_intervalo_horas": None if intervalo is None or self._chance(0.1) else intervalo,
                    "nr_dias": nr_dias if pr.medicamento else None,
                    "sn_se_necessario": "S" if pr.se_necessario else "N",
                    "ds_observacao": self._observacao(pr),
                    "tp_status": "S" if self._chance(0.05) else "A",
                },
            )

    def _prescricoes(self) -> None:
        for a in self.ds.tabelas["atendimento"]:
            if a["tp_status"] == "C":
                continue
            cids = self._diag_por_atend.get(a["cd_atendimento"], [a["_cid"]])
            inicio: datetime = a["_inicio"]
            tipo = a["tp_atendimento"]
            if tipo == "A":
                if self._chance(0.35):
                    self._prescrever(a, inicio + timedelta(minutes=20), cids, ultima=True)
            elif tipo == "U":
                if self._chance(0.7):
                    self._prescrever(a, inicio + timedelta(minutes=self.rng.randint(15, 60)), cids, ultima=True)
            else:
                dias = min(max((a["_fim"].date() - inicio.date()).days, 1), 15)
                for d in range(dias):
                    if d == 0:
                        quando = inicio + timedelta(minutes=40)
                    else:
                        quando = datetime.combine(inicio.date() + timedelta(days=d), self._hora(8, 11))
                    self._prescrever(a, quando, cids, ultima=d == dias - 1)

    # ---------------------------------------------------------------- execução
    def gerar(self) -> Dataset:
        self._catalogos()
        self._prestadores()
        self._pacientes_gerar()
        self._atendimentos_gerar()
        self._diagnosticos()
        self._sinais_vitais()
        self._exames()
        self._prescricoes()
        # remove campos auxiliares (prefixo "_") antes da carga
        for linhas in self.ds.tabelas.values():
            for linha in linhas:
                for chave in [k for k in linha if k.startswith("_")]:
                    del linha[chave]
        return self.ds


def gerar(params: Parametros | None = None) -> Dataset:
    return Gerador(params or Parametros()).gerar()
