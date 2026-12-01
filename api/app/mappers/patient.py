"""Paciente do ERP -> Patient FHIR (perfil BR Core quando viável)."""

from __future__ import annotations

from typing import Any

from app.domain import Patient
from app.mappers.common import (
    LOCAL_NS,
    cep,
    compact,
    fhir_date,
    human_name,
    nome_proprio,
    telefone,
)
from app.mappers.documentos import cns_provisorio, motivo_cns_invalido, motivo_cpf_invalido
from app.mappers.notes import MappingResult, Notes
from app.mappers.terminology import GENDER, MARITAL_STATUS, V2_0203, V3_ROLE_CODE

BR_CORE_PATIENT = "https://hl7.org.br/fhir/core/StructureDefinition/br-core-patient"
SYSTEM_CPF = "https://saude.gov.br/sid/cpf"
SYSTEM_CNS = "https://saude.gov.br/sid/cns"
SYSTEM_PRONTUARIO = f"{LOCAL_NS}/sid/prontuario"

SRC = "PACIENTE"


def _identifiers(p: Patient, notes: Notes) -> list[dict[str, Any]]:
    ids: list[dict[str, Any]] = [
        {
            "use": "usual",
            "type": {"coding": [{"system": V2_0203, "code": "MR", "display": "Medical record number"}]},
            "system": SYSTEM_PRONTUARIO,
            "value": p.id,
        }
    ]

    if p.cpf and p.cpf.strip():
        motivo = motivo_cpf_invalido(p.cpf)
        if motivo:
            notes.warning("Patient.identifier:cpf", f"identifier de CPF não emitido: {motivo}", f"{SRC}.NR_CPF")
        else:
            ids.append({"use": "official", "system": SYSTEM_CPF, "value": "".join(filter(str.isdigit, p.cpf))})
            if p.cpf_shared:
                notes.warning(
                    "Patient.identifier:cpf",
                    "CPF duplicado: o mesmo número aparece em outro paciente; emitido mesmo assim",
                    f"{SRC}.NR_CPF",
                )
    else:
        notes.info("Patient.identifier:cpf", "CPF não informado na origem", f"{SRC}.NR_CPF")

    if p.cns and p.cns.strip():
        motivo = motivo_cns_invalido(p.cns)
        if motivo:
            notes.warning("Patient.identifier:cns", f"identifier de CNS não emitido: {motivo}", f"{SRC}.NR_CNS")
        else:
            ids.append({"use": "official", "system": SYSTEM_CNS, "value": p.cns.strip()})
            if cns_provisorio(p.cns):
                notes.info("Patient.identifier:cns", "CNS provisório (começa com 7, 8 ou 9)", f"{SRC}.NR_CNS")
    return ids


def _telecom(p: Patient, notes: Notes) -> list[dict[str, str]]:
    contatos = [
        telefone(p.phone, "home", notes, "Patient.telecom", f"{SRC}.NR_FONE"),
        telefone(p.mobile, "mobile", notes, "Patient.telecom", f"{SRC}.NR_CELULAR"),
    ]
    resultado = [c for c in contatos if c is not None]
    if p.email and p.email.strip():
        resultado.append({"system": "email", "value": p.email.strip().lower(), "use": "home"})
    return resultado


def _address(p: Patient, notes: Notes) -> list[dict[str, Any]]:
    linha = [
        x
        for x in (
            nome_proprio(p.street) if p.street and p.street.strip() else None,
            p.number.strip() if p.number and p.number.strip() else None,
            nome_proprio(p.complement) if p.complement and p.complement.strip() else None,
        )
        if x
    ]
    if not any((linha, p.district, p.city, p.state, p.postal_code)):
        notes.info("Patient.address", "endereço ausente na origem", SRC)
        return []
    return [
        {
            "use": "home",
            "type": "physical",
            "line": linha,
            "district": nome_proprio(p.district) if p.district else None,
            "city": nome_proprio(p.city) if p.city else None,
            "state": p.state,
            "postalCode": cep(p.postal_code),
            "country": "BR",
        }
    ]


def map_patient(p: Patient) -> MappingResult:
    notes = Notes()
    recurso: dict[str, Any] = {
        "resourceType": "Patient",
        "id": p.id,
        "meta": {"profile": [BR_CORE_PATIENT]},
        "identifier": _identifiers(p, notes),
        "active": p.active,
    }

    nomes = [human_name(p.name)]
    if p.social_name and p.social_name.strip():
        nomes.append({"use": "usual", "text": nome_proprio(p.social_name)})
        notes.info("Patient.name", "nome social emitido como name.use=usual", f"{SRC}.NM_SOCIAL")
    recurso["name"] = nomes
    recurso["telecom"] = _telecom(p, notes)

    genero = GENDER.translate(p.sex_code, notes, "Patient.gender", f"{SRC}.TP_SEXO")
    if genero:
        recurso["gender"] = genero.code
        if p.sex_code and p.sex_code.strip().upper() == "I":
            notes.info("Patient.gender", "sexo 'I' (ignorado) traduzido para 'unknown' (ADR 0004)", f"{SRC}.TP_SEXO")
    else:
        notes.info("Patient.gender", "sexo nulo na origem: gender omitido", f"{SRC}.TP_SEXO")

    if p.birth_date:
        recurso["birthDate"] = fhir_date(p.birth_date)
    else:
        notes.warning(
            "Patient.birthDate", "data de nascimento nula na origem: birthDate omitido", f"{SRC}.DT_NASCIMENTO"
        )

    if p.deceased:
        if p.death_date:
            recurso["deceasedDateTime"] = fhir_date(p.death_date)
        else:
            recurso["deceasedBoolean"] = True
            notes.warning("Patient.deceased[x]", "óbito sem data: emitido deceasedBoolean=true", f"{SRC}.DT_OBITO")

    recurso["address"] = _address(p, notes)

    estado = MARITAL_STATUS.translate(p.marital_status_code, notes, "Patient.maritalStatus", f"{SRC}.TP_ESTADO_CIVIL")
    if estado:
        recurso["maritalStatus"] = {"coding": [estado.coding()]}

    if p.mother_name and p.mother_name.strip():
        recurso["contact"] = [
            {
                "relationship": [{"coding": [{"system": V3_ROLE_CODE, "code": "MTH", "display": "mother"}]}],
                "name": {"text": nome_proprio(p.mother_name)},
            }
        ]

    if p.name.isupper():
        notes.info(
            "Patient.name", "nome em maiúsculas na origem convertido para capitalização normal", f"{SRC}.NM_PACIENTE"
        )
    return MappingResult(compact(recurso), notes.freeze())
