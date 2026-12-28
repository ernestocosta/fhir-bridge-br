"""Ligações campo a campo: qual coluna da origem virou qual elemento FHIR, e por quê.

Os mappers dizem *o que* sai; aqui fica a leitura humana disso, usada pelo
explorador web por meio de /api/mapping. As regras são declarativas e só geram
uma ligação quando a coluna tem valor e o elemento existe de fato no recurso,
então a tela nunca mostra uma ligação que a API não fez.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.mappers.common import SYSTEM_CNS, SYSTEM_CPF
from app.mappers.documentos import motivo_cns_invalido, motivo_cpf_invalido

SourceRow = tuple[str, dict[str, Any]]


@dataclass(frozen=True, slots=True)
class Rule:
    """`sources`: COLUNA, TABELA.COLUNA ou TABELA#n.COLUNA (n-ésima linha daquela tabela, a partir de 0).

    `targets`: caminhos no recurso; `[campo=valor]` escolhe o item da lista.
    `refused`: elemento que deixa de sair quando o valor não passa na validação.
    """

    sources: tuple[str, ...]
    targets: tuple[str, ...]
    why: str
    refused: str | None = None


LINK_ATENDIMENTO = "O número vira um link para o atendimento."
LINK_PROFISSIONAL = "O código vira um link para o cadastro do profissional."
DATA_HORA = "Data e hora ficavam em colunas separadas e sem fuso. Juntas, valem em qualquer lugar."
GRAFIA = "Só a grafia muda."
DIRETO = "Passa direto."
TELEFONE = "Ganha o código do país e a separação do número."
ATIVO = "S e N viram verdadeiro e falso."
MOTIVOS = {"NR_CPF": motivo_cpf_invalido, "NR_CNS": motivo_cns_invalido}

PATIENT = (
    Rule(
        ("CD_PACIENTE",), ("identifier[0].value",), "O número do prontuário vira um identificador, com quem o emitiu."
    ),
    Rule(
        ("NM_PACIENTE",),
        ("name[0].given", "name[0].family"),
        "O banco guarda o nome inteiro num campo só. O padrão separa nome e sobrenome e usa a grafia normal.",
    ),
    Rule(("NM_SOCIAL",), ("name[use=usual].text",), "O nome social vira o nome de uso, ao lado do nome de registro."),
    Rule(
        ("TP_SEXO",),
        ("gender",),
        "Uma letra só faz sentido neste banco. O padrão usa a palavra completa, igual em qualquer país.",
    ),
    Rule(("DT_NASCIMENTO",), ("birthDate",), "A data já estava no formato certo e passa direto."),
    Rule(
        ("NR_CPF",),
        (f"identifier[system={SYSTEM_CPF}].value",),
        "O dígito verificador é conferido antes de enviar.",
        refused="identifier",
    ),
    Rule(
        ("NR_CNS",),
        (f"identifier[system={SYSTEM_CNS}].value",),
        "O número do Cartão SUS também passa por validação.",
        refused="identifier",
    ),
    Rule(("NM_MAE",), ("contact[0].name.text",), "O nome da mãe vira um contato com o parentesco indicado."),
    Rule(
        ("TP_ESTADO_CIVIL",),
        ("maritalStatus.coding[0].code",),
        "A letra do banco vira o código internacional de estado civil.",
    ),
    Rule(("NR_FONE",), ("telecom[use=home,system=phone].value",), TELEFONE),
    Rule(("NR_CELULAR",), ("telecom[use=mobile].value",), TELEFONE),
    Rule(("DS_EMAIL",), ("telecom[system=email].value",), DIRETO),
    Rule(
        ("DS_ENDERECO", "NR_ENDERECO", "DS_COMPLEMENTO"),
        ("address[0].line",),
        "Rua, número e complemento ficam em colunas separadas e viram um endereço só.",
    ),
    Rule(("NM_BAIRRO",), ("address[0].district",), GRAFIA),
    Rule(("NM_CIDADE",), ("address[0].city",), GRAFIA),
    Rule(("SG_UF",), ("address[0].state",), DIRETO),
    Rule(("NR_CEP",), ("address[0].postalCode",), "O CEP ganha o hífen."),
    Rule(("DT_OBITO",), ("deceasedDateTime",), "A data do óbito passa direto."),
    Rule(("SN_ATIVO",), ("active",), ATIVO),
)

ENCOUNTER = (
    Rule(("CD_ATENDIMENTO",), ("id",), "O número do atendimento identifica o registro."),
    Rule(("CD_PACIENTE",), ("subject.reference",), "O número vira um link para o cadastro do paciente."),
    Rule(("CD_PRESTADOR",), ("participant[0].individual.reference",), LINK_PROFISSIONAL),
    Rule(("CD_SETOR",), ("serviceProvider.reference",), "O setor vira um link para a unidade responsável."),
    Rule(
        ("TP_ATENDIMENTO",),
        ("class.code",),
        "A letra só tem sentido neste banco. O padrão usa o código internacional do tipo de atendimento.",
    ),
    Rule(("DT_ATENDIMENTO", "HR_ATENDIMENTO"), ("period.start",), DATA_HORA),
    Rule(("DT_ALTA", "HR_ALTA"), ("period.end",), "A alta segue a mesma regra da entrada."),
    Rule(("TP_STATUS",), ("status",), "A letra vira a situação por extenso."),
    Rule(("DS_QUEIXA",), ("reasonCode[0].text",), "A queixa vai como motivo do atendimento, em grafia normal."),
    Rule(
        ("CD_MOT_ALTA",),
        ("hospitalization.dischargeDisposition.coding[0].code",),
        "O número do motivo vira o código internacional de destino na alta.",
    ),
)

CONDITION = (
    Rule(
        ("DIAGNOSTICO_ATENDIMENTO.CD_CID",),
        ("code.coding[0].code",),
        "O banco guarda o CID sem ponto. A classificação internacional usa o ponto.",
    ),
    Rule(("CID.DS_CID",), ("code.text",), "A descrição vem de outra tabela e acompanha o código."),
    Rule(("CD_DIAGNOSTICO_ATEND",), ("id",), "O número do registro identifica o diagnóstico."),
    Rule(("CD_ATENDIMENTO",), ("encounter.reference",), LINK_ATENDIMENTO),
    Rule(("SN_CONFIRMADO",), ("verificationStatus.coding[0].code",), "S e N dizem se o diagnóstico foi confirmado."),
    Rule(("DT_DIAGNOSTICO",), ("recordedDate",), DIRETO),
    Rule(("CD_PRESTADOR",), ("recorder.reference",), LINK_PROFISSIONAL),
)

VITAL = (
    Rule(("SINAL_VITAL#0.CD_ATENDIMENTO",), ("encounter.reference",), LINK_ATENDIMENTO),
    Rule(("SINAL_VITAL#0.DT_COLETA", "SINAL_VITAL#0.HR_COLETA"), ("effectiveDateTime",), DATA_HORA),
    Rule(("SINAL_VITAL#0.CD_PRESTADOR",), ("performer[0].reference",), LINK_PROFISSIONAL),
)

VITAL_SIMPLES = (
    Rule(
        ("SINAL_VITAL#0.CD_TIPO_SINAL",),
        ("code.coding[0].code",),
        "O nome curto só existe neste banco. O LOINC é o código usado no mundo todo.",
    ),
    Rule(("SINAL_VITAL#0.VL_SINAL",), ("valueQuantity.value",), "O texto do banco vira um número de verdade."),
    Rule(
        ("TIPO_SINAL_VITAL.DS_UNIDADE",),
        ("valueQuantity.code",),
        "A unidade passa a ser a do UCUM, o padrão mundial de medidas.",
    ),
    *VITAL,
)

PRESSAO = (
    Rule(
        ("SINAL_VITAL#0.VL_SINAL",),
        ("component[0].valueQuantity.value",),
        "A pressão máxima é uma linha no banco. No padrão, ela é metade de uma medida só.",
    ),
    Rule(
        ("SINAL_VITAL#1.VL_SINAL",),
        ("component[1].valueQuantity.value",),
        "A mínima estava em outra linha. O gateway junta as duas porque são do mesmo momento.",
    ),
    Rule(
        ("SINAL_VITAL#0.CD_TIPO_SINAL",),
        ("component[0].code.coding[0].code",),
        "PAS só existe neste banco. No mundo todo, a pressão sistólica tem o código LOINC 8480-6.",
    ),
    Rule(
        ("SINAL_VITAL#1.CD_TIPO_SINAL",),
        ("component[1].code.coding[0].code",),
        "PAD vira o código LOINC da pressão diastólica.",
    ),
    Rule(
        ("TIPO_SINAL_VITAL.DS_UNIDADE",),
        ("component[0].valueQuantity.code",),
        "A unidade passa a ser a do UCUM, o padrão mundial de medidas.",
    ),
    *VITAL,
)

EXAME = (
    Rule(
        ("RESULTADO_EXAME.CD_EXAME",),
        ("code.coding[0].code",),
        "O número só existe neste banco. O LOINC é o código do exame usado no mundo todo.",
    ),
    Rule(("RESULTADO_EXAME.VL_RESULTADO",), ("valueQuantity.value",), "O texto do banco vira um número de verdade."),
    Rule(
        ("RESULTADO_EXAME.DS_RESULTADO",),
        ("valueCodeableConcept.text", "valueString"),
        "O resultado em texto vai em grafia normal.",
    ),
    Rule(
        ("EXAME.DS_UNIDADE",),
        ("valueQuantity.unit",),
        "A unidade vem do cadastro do exame e acompanha o resultado.",
    ),
    Rule(("EXAME.VL_REF_MIN",), ("referenceRange[0].low.value",), "O mínimo esperado vira o início da faixa normal."),
    Rule(("EXAME.VL_REF_MAX",), ("referenceRange[0].high.value",), "O máximo esperado vira o fim da faixa normal."),
    Rule(("RESULTADO_EXAME.CD_ATENDIMENTO",), ("encounter.reference",), LINK_ATENDIMENTO),
    Rule(("RESULTADO_EXAME.DT_COLETA", "RESULTADO_EXAME.HR_COLETA"), ("effectiveDateTime",), DATA_HORA),
    Rule(("RESULTADO_EXAME.DT_LIBERACAO",), ("issued",), "A hora da liberação ganha o fuso."),
    Rule(("RESULTADO_EXAME.TP_STATUS",), ("status",), "A letra vira a situação por extenso."),
    Rule(("RESULTADO_EXAME.CD_PRESTADOR_LIB",), ("performer[0].reference",), LINK_PROFISSIONAL),
)

DOSE = "dosageInstruction[0]"
MEDICATION_REQUEST = (
    Rule(
        ("ITEM_PRESCRICAO.CD_PRODUTO",),
        ("medicationCodeableConcept.coding[0].code",),
        "O código continua o do banco: ainda não há uma tabela brasileira de medicamentos ligada ao projeto.",
    ),
    Rule(
        ("PRODUTO.DS_PRINCIPIO_ATIVO", "PRODUTO.DS_CONCENTRACAO"),
        ("medicationCodeableConcept.text",),
        "Princípio ativo e concentração formam o nome do remédio.",
    ),
    Rule(
        ("ITEM_PRESCRICAO.QT_DOSE", "ITEM_PRESCRICAO.DS_UNIDADE_DOSE"),
        (f"{DOSE}.doseAndRate[0].doseQuantity.value", f"{DOSE}.doseAndRate[0].doseQuantity.unit"),
        "A dose vira um número com unidade padronizada.",
    ),
    Rule(
        ("ITEM_PRESCRICAO.DS_VIA",),
        (f"{DOSE}.route.coding[0].display",),
        "A sigla da via vira o termo do SNOMED, igual em qualquer país.",
    ),
    Rule(
        ("ITEM_PRESCRICAO.NR_INTERVALO_HORAS",),
        (f"{DOSE}.timing.repeat.period", f"{DOSE}.timing.repeat.periodUnit"),
        "O intervalo fica separado em número e unidade, para o computador conseguir calcular.",
    ),
    Rule(
        ("ITEM_PRESCRICAO.SN_SE_NECESSARIO",),
        (f"{DOSE}.asNeededBoolean",),
        "S e N viram verdadeiro e falso: usar só se precisar.",
    ),
    Rule(
        ("ITEM_PRESCRICAO.DS_OBSERVACAO",),
        (f"{DOSE}.additionalInstruction[0].text",),
        "A observação vai junto, em grafia normal.",
    ),
    Rule(("PRESCRICAO.CD_ATENDIMENTO",), ("encounter.reference",), LINK_ATENDIMENTO),
    Rule(("PRESCRICAO.CD_PRESTADOR",), ("requester.reference",), LINK_PROFISSIONAL),
    Rule(("PRESCRICAO.DT_PRESCRICAO", "PRESCRICAO.HR_PRESCRICAO"), ("authoredOn",), DATA_HORA),
    Rule(("PRESCRICAO.DT_VALIDADE",), ("dispenseRequest.validityPeriod.end",), "O fim da validade ganha o fuso."),
    Rule(
        ("PRESCRICAO.TP_STATUS", "ITEM_PRESCRICAO.TP_STATUS"),
        ("status",),
        "A situação da prescrição e a do item se combinam numa só.",
    ),
)

PRACTITIONER = (
    Rule(("NM_PRESTADOR",), ("name[0].given", "name[0].family"), "O padrão separa nome e sobrenome."),
    Rule(("TP_SEXO",), ("gender",), "A letra vira a palavra completa, igual em qualquer país."),
    Rule(
        ("TP_CONSELHO", "NR_CONSELHO", "SG_UF_CONSELHO"),
        ("qualification[0].identifier[0].value",),
        "O registro no conselho vira um identificador, com o conselho e o estado que o emitiram.",
    ),
    Rule(("CD_CBO",), ("qualification[0].code.coding[0].code",), "O código de ocupação passa direto."),
    Rule(("NR_TELEFONE",), ("telecom[system=phone].value",), TELEFONE),
    Rule(("DS_EMAIL",), ("telecom[system=email].value",), DIRETO),
    Rule(("SN_ATIVO",), ("active",), ATIVO),
)

ORGANIZATION = (
    Rule(("NM_UNIDADE",), ("name",), GRAFIA),
    Rule(("NM_FANTASIA",), ("alias[0]",), "O nome fantasia vira um nome alternativo."),
    Rule(("NR_CNES",), ("identifier[system=https://saude.gov.br/fhir/sid/cnes].value",), DIRETO),
    Rule(("NR_CNPJ",), ("identifier[system=https://saude.gov.br/fhir/sid/cnpj].value",), DIRETO),
    Rule(("NR_TELEFONE",), ("telecom[0].value",), TELEFONE),
    Rule(("DS_ENDERECO",), ("address[0].line",), DIRETO),
    Rule(("NM_CIDADE",), ("address[0].city",), GRAFIA),
    Rule(("SG_UF",), ("address[0].state",), DIRETO),
    Rule(("NR_CEP",), ("address[0].postalCode",), "O CEP ganha o hífen."),
    Rule(("NM_SETOR",), ("name",), GRAFIA),
    Rule(("TP_SETOR",), ("type[0].text",), "A letra vira o tipo do setor por extenso."),
    Rule(("CD_UNIDADE",), ("partOf.reference",), "O número vira um link para o hospital ao qual o setor pertence."),
    Rule(("SN_ATIVO",), ("active",), ATIVO),
)


def _rules(resource: dict[str, Any], rows: Sequence[SourceRow]) -> tuple[Rule, ...]:
    tipo = resource["resourceType"]
    if tipo == "Observation":
        if rows and rows[0][0] == "RESULTADO_EXAME":
            return EXAME
        return PRESSAO if "component" in resource else VITAL_SIMPLES
    return {
        "Patient": PATIENT,
        "Encounter": ENCOUNTER,
        "Condition": CONDITION,
        "MedicationRequest": MEDICATION_REQUEST,
        "Practitioner": PRACTITIONER,
        "Organization": ORGANIZATION,
    }.get(tipo, ())


_SELETOR = re.compile(r"\[[^\]]*\]")
_GRUPOS: tuple[tuple[str, tuple[str, ...], tuple[Rule, ...]], ...] = (
    # recurso, tabelas das colunas sem prefixo, regras
    ("Patient", ("PACIENTE",), PATIENT),
    ("Encounter", ("ATENDIMENTO",), ENCOUNTER),
    ("Condition", ("DIAGNOSTICO_ATENDIMENTO",), CONDITION),
    ("Observation", (), (*VITAL_SIMPLES, *PRESSAO, *EXAME)),
    ("MedicationRequest", (), MEDICATION_REQUEST),
    ("Practitioner", ("PRESTADOR",), PRACTITIONER),
    ("Organization", ("UNIDADE", "SETOR"), ORGANIZATION),
)


def destinos_por_coluna(existentes: dict[str, set[str]]) -> dict[tuple[str, str], list[str]]:
    """(TABELA, COLUNA) -> elementos FHIR que ela alimenta, como `Patient.birthDate`.

    `existentes` traz as colunas de cada tabela, para uma regra sem prefixo só valer onde a coluna existe.
    """
    saida: dict[tuple[str, str], list[str]] = {}
    for recurso, padrao, regras in _GRUPOS:
        for regra in regras:
            for origem in regra.sources:
                tabela, _, coluna = origem.rpartition(".")
                for t in (tabela.partition("#")[0],) if tabela else padrao:
                    if coluna not in existentes.get(t, ()):
                        continue
                    lista = saida.setdefault((t, coluna), [])
                    for alvo in regra.targets:
                        nome = f"{recurso}.{_SELETOR.sub('', alvo)}"
                        if nome not in lista:
                            lista.append(nome)
    return saida


_PASSO = re.compile(r"([^.\[\]]+)|\[([^\]]+)\]")


def resolve(resource: Any, path: str) -> tuple[str, Any] | None:
    """Caminho com seletores -> (caminho concreto, valor). None quando o elemento não existe."""
    atual, concreto = resource, ""
    for campo, seletor in _PASSO.findall(path):
        if campo:
            if not isinstance(atual, dict) or campo not in atual:
                return None
            atual, concreto = atual[campo], f"{concreto}.{campo}" if concreto else campo
            continue
        if not isinstance(atual, list):
            return None
        if seletor.isdigit():
            indice: int | None = int(seletor)
        else:
            pares = [p.split("=", 1) for p in seletor.split(",")]
            indice = next((i for i, item in enumerate(atual) if all(item.get(k) == v for k, v in pares)), None)
        if indice is None or indice >= len(atual):
            return None
        atual, concreto = atual[indice], f"{concreto}[{indice}]"
    return concreto, atual


def _source(rows: Sequence[SourceRow], spec: str) -> dict[str, Any] | None:
    """Coluna com valor -> {"row": índice em source_rows, "column": nome}."""
    tabela, _, coluna = spec.rpartition(".")
    tabela, _, ordem = tabela.partition("#")
    candidatas = [i for i, (nome, _) in enumerate(rows) if not tabela or nome == tabela]
    posicao = int(ordem or 0)
    if posicao >= len(candidatas):
        return None
    indice = candidatas[posicao]
    valor = rows[indice][1].get(coluna)
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    return {"row": indice, "column": coluna}


def _porque_recusou(coluna: str, valor: str) -> str:
    motivo = (MOTIVOS[coluna](valor) or "valor recusado").split(" (")[0]
    return f"{motivo}. O gateway não repassa o número e registra o motivo."


def build_links(resource: dict[str, Any], source_rows: Sequence[SourceRow]) -> list[dict[str, Any]]:
    """Ligações deste registro. `source_rows` aceita o nome da tabela com ou sem o schema."""
    rows = [(tabela.rpartition(".")[2], linha) for tabela, linha in source_rows]
    links: list[dict[str, Any]] = []
    for regra in _rules(resource, rows):
        origens = [o for o in (_source(rows, s) for s in regra.sources) if o is not None]
        if not origens:
            continue
        destinos = [r[0] for r in (resolve(resource, t) for t in regra.targets) if r is not None]
        if destinos:
            links.append({"source": origens, "target": destinos, "why": regra.why, "refused": None})
        elif regra.refused:
            coluna = origens[0]["column"]
            porque = _porque_recusou(coluna, str(rows[origens[0]["row"]][1][coluna]))
            links.append({"source": origens, "target": [], "why": porque, "refused": regra.refused})
    return links
