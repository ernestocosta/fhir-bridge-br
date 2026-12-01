"""Tabelas de tradução de terminologia (ConceptMaps simples, em código).

Cada ConceptMap traduz um código local para um Coding FHIR. Código nulo
significa "não informado" e quem chama decide se omite o elemento. Código
desconhecido nunca quebra: cai no fallback do value set (quando houver) e
gera uma nota de mapeamento.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from app.mappers.common import LOCAL_NS
from app.mappers.notes import Notes

# ---------------------------------------------------------------------------
# Sistemas de código
# ---------------------------------------------------------------------------
LOINC = "http://loinc.org"
SNOMED = "http://snomed.info/sct"
UCUM = "http://unitsofmeasure.org"
ICD10 = "http://hl7.org/fhir/sid/icd-10"
BR_CID10 = "http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10"
ADMIN_GENDER = "http://hl7.org/fhir/administrative-gender"
V3_ACT_CODE = "http://terminology.hl7.org/CodeSystem/v3-ActCode"
V3_NULL_FLAVOR = "http://terminology.hl7.org/CodeSystem/v3-NullFlavor"
V3_MARITAL = "http://terminology.hl7.org/CodeSystem/v3-MaritalStatus"
V3_ROLE_CODE = "http://terminology.hl7.org/CodeSystem/v3-RoleCode"
V2_0203 = "http://terminology.hl7.org/CodeSystem/v2-0203"
OBS_CATEGORY = "http://terminology.hl7.org/CodeSystem/observation-category"
DATA_ABSENT = "http://terminology.hl7.org/CodeSystem/data-absent-reason"
COND_CATEGORY = "http://terminology.hl7.org/CodeSystem/condition-category"
COND_VER_STATUS = "http://terminology.hl7.org/CodeSystem/condition-ver-status"
DIAGNOSIS_ROLE = "http://terminology.hl7.org/CodeSystem/diagnosis-role"
DISCHARGE = "http://terminology.hl7.org/CodeSystem/discharge-disposition"
PARTICIPATION = "http://terminology.hl7.org/CodeSystem/v3-ParticipationType"
ORG_TYPE = "http://terminology.hl7.org/CodeSystem/organization-type"
OBS_INTERPRETATION = "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation"

# Sistemas locais (códigos internos do ERP de exemplo)
LOCAL_TIPO_SINAL = f"{LOCAL_NS}/CodeSystem/erp-tipo-sinal-vital"
LOCAL_EXAME = f"{LOCAL_NS}/CodeSystem/erp-exame"
LOCAL_PRODUTO = f"{LOCAL_NS}/CodeSystem/erp-produto"
LOCAL_VIA = f"{LOCAL_NS}/CodeSystem/erp-via-administracao"


@dataclass(frozen=True, slots=True)
class Code:
    system: str
    code: str
    display: str

    def coding(self) -> dict[str, str]:
        return {"system": self.system, "code": self.code, "display": self.display}


@dataclass(frozen=True, slots=True)
class ConceptMap:
    name: str
    mapping: dict[str, Code]
    fallback: Code | None = None

    def translate(self, local: str | None, notes: Notes, element: str, source: str) -> Code | None:
        """Traduz um código local. None = não informado (sem nota); desconhecido = fallback + nota."""
        if local is None or not str(local).strip():
            return None
        chave = str(local).strip().upper()
        if chave in self.mapping:
            return self.mapping[chave]
        if self.fallback is not None:
            notes.warning(
                element,
                f"código {local!r} não existe no ConceptMap {self.name}; usado o fallback {self.fallback.code!r}",
                source,
            )
            return self.fallback
        notes.warning(element, f"código {local!r} não existe no ConceptMap {self.name}; elemento omitido", source)
        return None

    def reverse(self, targets: Iterable[str]) -> tuple[str, ...]:
        """Códigos locais cuja tradução está em `targets` (para traduzir buscas)."""
        alvo = set(targets)
        return tuple(local for local, code in self.mapping.items() if code.code in alvo)


# ---------------------------------------------------------------------------
# Pessoas
# ---------------------------------------------------------------------------
GENDER = ConceptMap(
    "sexo->administrative-gender",
    {
        "M": Code(ADMIN_GENDER, "male", "Male"),
        "F": Code(ADMIN_GENDER, "female", "Female"),
        # ADR 0004: 'I' (ignorado) vira unknown, não other
        "I": Code(ADMIN_GENDER, "unknown", "Unknown"),
    },
    fallback=Code(ADMIN_GENDER, "unknown", "Unknown"),
)

MARITAL_STATUS = ConceptMap(
    "estado-civil->v3-MaritalStatus",
    {
        "S": Code(V3_MARITAL, "S", "Never Married"),
        "C": Code(V3_MARITAL, "M", "Married"),
        "V": Code(V3_MARITAL, "W", "Widowed"),
        "D": Code(V3_MARITAL, "D", "Divorced"),
        "U": Code(V3_MARITAL, "T", "Domestic partner"),
    },
    fallback=Code(V3_NULL_FLAVOR, "UNK", "unknown"),
)

# ---------------------------------------------------------------------------
# Atendimento
# ---------------------------------------------------------------------------
ENCOUNTER_STATUS = ConceptMap(
    "status-atendimento->encounter-status",
    {
        "A": Code("http://hl7.org/fhir/encounter-status", "in-progress", "In Progress"),
        "F": Code("http://hl7.org/fhir/encounter-status", "finished", "Finished"),
        "C": Code("http://hl7.org/fhir/encounter-status", "cancelled", "Cancelled"),
    },
    fallback=Code("http://hl7.org/fhir/encounter-status", "unknown", "Unknown"),
)

ENCOUNTER_CLASS = ConceptMap(
    "tipo-atendimento->v3-ActCode",
    {
        "A": Code(V3_ACT_CODE, "AMB", "ambulatory"),
        "U": Code(V3_ACT_CODE, "EMER", "emergency"),
        "I": Code(V3_ACT_CODE, "IMP", "inpatient encounter"),
    },
    fallback=Code(V3_NULL_FLAVOR, "UNK", "unknown"),
)

DISCHARGE_DISPOSITION = ConceptMap(
    "motivo-alta->discharge-disposition",
    {
        "1": Code(DISCHARGE, "home", "Home"),
        "2": Code(DISCHARGE, "aadvice", "Left against advice"),
        "3": Code(DISCHARGE, "other-hcf", "Other healthcare facility"),
        "4": Code(DISCHARGE, "exp", "Expired"),
    },
    fallback=Code(DISCHARGE, "oth", "Other"),
)

DEPARTMENT_TYPE = {
    "A": "Ambulatório",
    "U": "Urgência e emergência",
    "I": "Internação",
    "T": "Terapia intensiva",
    "L": "Laboratório",
    "F": "Farmácia",
}

# ---------------------------------------------------------------------------
# Diagnóstico
# ---------------------------------------------------------------------------
CONDITION_VERIFICATION = ConceptMap(
    "confirmado->condition-ver-status",
    {
        "S": Code(COND_VER_STATUS, "confirmed", "Confirmed"),
        "N": Code(COND_VER_STATUS, "provisional", "Provisional"),
    },
    fallback=Code(COND_VER_STATUS, "unconfirmed", "Unconfirmed"),
)


# Códigos da CID-10 brasileira (DATASUS) que a ICD-10 da OMS (edição 2019, a do servidor de
# terminologia) não tem mais: a OMS trocou A90/A91 por A97.x. Mapear para A97.x exigiria
# informação clínica que o ERP não grava (sinais de alarme), então esses saem só em BRCID10.
CID10_SO_BRASIL = frozenset({"A90", "A91"})


def cid_com_ponto(codigo: str) -> str:
    """'J189' -> 'J18.9'; 'I10' continua 'I10'."""
    limpo = codigo.replace(".", "").strip().upper()
    return f"{limpo[:3]}.{limpo[3:]}" if len(limpo) > 3 else limpo


def cid_sem_ponto(codigo: str) -> str:
    return codigo.replace(".", "").strip().upper()


# ---------------------------------------------------------------------------
# Observações: códigos internos -> LOINC + categoria + unidade UCUM
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ObservationCode:
    category: str  # vital-signs | laboratory | survey
    codings: tuple[Code, ...]
    ucum: Code | None = None
    components: tuple[Code, ...] = field(default_factory=tuple)

    @property
    def primary(self) -> Code:
        return self.codings[0]


def _ucum(code: str, display: str | None = None) -> Code:
    return Code(UCUM, code, display or code)


VITAL_CODES: dict[str, ObservationCode] = {
    # PAS + PAD viram um único painel de pressão (perfil vital signs do R4)
    "PAS": ObservationCode(
        "vital-signs",
        (Code(LOINC, "85354-9", "Blood pressure panel with all children optional"),),
        components=(
            Code(LOINC, "8480-6", "Systolic blood pressure"),
            Code(LOINC, "8462-4", "Diastolic blood pressure"),
        ),
    ),
    "PAD": ObservationCode(
        "vital-signs",
        (Code(LOINC, "8462-4", "Diastolic blood pressure"),),
        _ucum("mm[Hg]", "mmHg"),
    ),
    "FC": ObservationCode("vital-signs", (Code(LOINC, "8867-4", "Heart rate"),), _ucum("/min", "/min")),
    "FR": ObservationCode("vital-signs", (Code(LOINC, "9279-1", "Respiratory rate"),), _ucum("/min", "/min")),
    "TAX": ObservationCode("vital-signs", (Code(LOINC, "8310-5", "Body temperature"),), _ucum("Cel", "°C")),
    "SPO2": ObservationCode(
        "vital-signs",
        (
            Code(LOINC, "2708-6", "Oxygen saturation in Arterial blood"),
            Code(LOINC, "59408-5", "Oxygen saturation in Arterial blood by Pulse oximetry"),
        ),
        _ucum("%"),
    ),
    "PESO": ObservationCode("vital-signs", (Code(LOINC, "29463-7", "Body weight"),), _ucum("kg")),
    "ALT": ObservationCode("vital-signs", (Code(LOINC, "8302-2", "Body height"),), _ucum("cm")),
    # Glicemia capilar é exame à beira do leito, não sinal vital no FHIR
    "HGT": ObservationCode("laboratory", (Code(LOINC, "2339-0", "Glucose [Mass/volume] in Blood"),), _ucum("mg/dL")),
    "DOR": ObservationCode(
        "survey",
        (Code(LOINC, "72514-3", "Pain severity - 0-10 verbal numeric rating [Score] - Reported"),),
        _ucum("{score}", "score"),
    ),
}

LAB_CODES: dict[str, ObservationCode] = {
    "1001": ObservationCode("laboratory", (Code(LOINC, "718-7", "Hemoglobin [Mass/volume] in Blood"),), _ucum("g/dL")),
    "1002": ObservationCode(
        "laboratory",
        (Code(LOINC, "4544-3", "Hematocrit [Volume Fraction] of Blood by Automated count"),),
        _ucum("%"),
    ),
    "1003": ObservationCode(
        "laboratory",
        (Code(LOINC, "6690-2", "Leukocytes [#/volume] in Blood by Automated count"),),
        _ucum("/mm3", "/mm³"),
    ),
    "1004": ObservationCode(
        "laboratory",
        (Code(LOINC, "777-3", "Platelets [#/volume] in Blood by Automated count"),),
        _ucum("10*3/uL", "mil/mm³"),
    ),
    "1010": ObservationCode(
        "laboratory", (Code(LOINC, "1558-6", "Fasting glucose [Mass/volume] in Serum or Plasma"),), _ucum("mg/dL")
    ),
    "1011": ObservationCode(
        "laboratory", (Code(LOINC, "4548-4", "Hemoglobin A1c/Hemoglobin.total in Blood"),), _ucum("%")
    ),
    "1020": ObservationCode(
        "laboratory", (Code(LOINC, "2160-0", "Creatinine [Mass/volume] in Serum or Plasma"),), _ucum("mg/dL")
    ),
    "1021": ObservationCode(
        "laboratory", (Code(LOINC, "3091-6", "Urea [Mass/volume] in Serum or Plasma"),), _ucum("mg/dL")
    ),
    "1030": ObservationCode(
        "laboratory", (Code(LOINC, "2951-2", "Sodium [Moles/volume] in Serum or Plasma"),), _ucum("mmol/L")
    ),
    "1031": ObservationCode(
        "laboratory", (Code(LOINC, "2823-3", "Potassium [Moles/volume] in Serum or Plasma"),), _ucum("mmol/L")
    ),
    "1040": ObservationCode(
        "laboratory", (Code(LOINC, "1988-5", "C reactive protein [Mass/volume] in Serum or Plasma"),), _ucum("mg/L")
    ),
    "1050": ObservationCode(
        "laboratory",
        (Code(LOINC, "1920-8", "Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma"),),
        _ucum("U/L"),
    ),
    "1051": ObservationCode(
        "laboratory",
        (Code(LOINC, "1742-6", "Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma"),),
        _ucum("U/L"),
    ),
    "1060": ObservationCode(
        "laboratory", (Code(LOINC, "2093-3", "Cholesterol [Mass/volume] in Serum or Plasma"),), _ucum("mg/dL")
    ),
    "1070": ObservationCode(
        "laboratory",
        (Code(LOINC, "3016-3", "Thyrotropin [Units/volume] in Serum or Plasma"),),
        _ucum("m[IU]/L", "mUI/L"),
    ),
    # 1080 (NS1 dengue) fica sem LOINC de propósito: não há mapeamento curado.
}

# Unidades do legado -> UCUM (usadas quando o código não tem unidade fixa)
LEGACY_UNITS: dict[str, Code] = {
    "MMHG": _ucum("mm[Hg]", "mmHg"),
    "BPM": _ucum("/min"),
    "IRPM": _ucum("/min"),
    "C": _ucum("Cel", "°C"),
    "%": _ucum("%"),
    "KG": _ucum("kg"),
    "CM": _ucum("cm"),
    "MG/DL": _ucum("mg/dL"),
    "PTS": _ucum("{score}", "score"),
    "G/DL": _ucum("g/dL"),
    "/MM3": _ucum("/mm3", "/mm³"),
    "MIL/MM3": _ucum("10*3/uL", "mil/mm³"),
    "MMOL/L": _ucum("mmol/L"),
    "MG/L": _ucum("mg/L"),
    "U/L": _ucum("U/L"),
    "MUI/L": _ucum("m[IU]/L", "mUI/L"),
}

LAB_STATUS = ConceptMap(
    "status-exame->observation-status",
    {
        "P": Code("http://hl7.org/fhir/observation-status", "registered", "Registered"),
        "L": Code("http://hl7.org/fhir/observation-status", "final", "Final"),
        "C": Code("http://hl7.org/fhir/observation-status", "cancelled", "Cancelled"),
    },
    fallback=Code("http://hl7.org/fhir/observation-status", "unknown", "Unknown"),
)

VITAL_STATUS = ConceptMap(
    "sinal-cancelado->observation-status",
    {
        "N": Code("http://hl7.org/fhir/observation-status", "final", "Final"),
        "S": Code("http://hl7.org/fhir/observation-status", "entered-in-error", "Entered in Error"),
    },
    fallback=Code("http://hl7.org/fhir/observation-status", "unknown", "Unknown"),
)

TEXT_RESULTS: dict[str, Code] = {
    "REAGENTE": Code(SNOMED, "10828004", "Positive"),
    "NAO REAGENTE": Code(SNOMED, "260385009", "Negative"),
}

CATEGORY_DISPLAY = {"vital-signs": "Vital Signs", "laboratory": "Laboratory", "survey": "Survey"}


def observation_code(kind: str, local_code: str) -> ObservationCode | None:
    tabela = VITAL_CODES if kind == "vital" else LAB_CODES
    return tabela.get(local_code.strip().upper() if kind == "vital" else local_code.strip())


def local_codes_for_category(category: str) -> list[tuple[str, tuple[str, ...] | None]]:
    """Categoria FHIR -> pares (tipo, códigos locais). None = todos os códigos daquele tipo."""
    if category == "vital-signs":
        return [("vital", tuple(c for c, oc in VITAL_CODES.items() if oc.category == "vital-signs"))]
    if category == "laboratory":
        return [("lab", None), ("vital", tuple(c for c, oc in VITAL_CODES.items() if oc.category == "laboratory"))]
    if category == "survey":
        return [("vital", tuple(c for c, oc in VITAL_CODES.items() if oc.category == "survey"))]
    return []


def local_codes_for_loinc(loinc: str) -> list[tuple[str, tuple[str, ...] | None]]:
    """Código LOINC -> pares (tipo, códigos locais) que o produzem."""
    vitais = tuple(c for c, oc in VITAL_CODES.items() if loinc in {x.code for x in (*oc.codings, *oc.components)})
    labs = tuple(c for c, oc in LAB_CODES.items() if loinc in {x.code for x in oc.codings})
    pares: list[tuple[str, tuple[str, ...] | None]] = []
    if vitais:
        pares.append(("vital", vitais))
    if labs:
        pares.append(("lab", labs))
    return pares


# ---------------------------------------------------------------------------
# Medicamentos
# ---------------------------------------------------------------------------
ROUTE = ConceptMap(
    "via->SNOMED route",
    {
        "VO": Code(SNOMED, "26643006", "Oral route"),
        "EV": Code(SNOMED, "47625008", "Intravenous route"),
        "IM": Code(SNOMED, "78421000", "Intramuscular route"),
        "SC": Code(SNOMED, "34206005", "Subcutaneous route"),
        "INAL": Code(SNOMED, "447694001", "Respiratory tract route"),
    },
)

DOSE_UNITS: dict[str, Code] = {
    "MG": _ucum("mg"),
    "G": _ucum("g"),
    "MCG": _ucum("ug", "mcg"),
    "ML": _ucum("mL"),
    "UI": _ucum("[iU]", "UI"),
    "JATO": _ucum("{puff}", "jato"),
    "UN": _ucum("{unit}", "unidade"),
}

MED_STATUS_SYSTEM = "http://hl7.org/fhir/CodeSystem/medicationrequest-status"
PRESCRIPTION_CODES = ("A", "S", "F", "C")
ITEM_CODES = ("A", "S")


def medication_status(prescricao: str | None, item: str | None, notes: Notes, source: str) -> str:
    """Status FHIR a partir do status da prescrição e do item."""
    p = (prescricao or "").strip().upper()
    i = (item or "").strip().upper()
    if p not in PRESCRIPTION_CODES or i not in ITEM_CODES:
        notes.warning(
            "MedicationRequest.status",
            f"combinação de status desconhecida (prescrição={prescricao!r}, item={item!r}); usado 'unknown'",
            source,
        )
        return "unknown"
    if p == "C":
        return "cancelled"
    if p == "S" or i == "S":
        return "stopped"
    if p == "A":
        return "active"
    return "completed"


def medication_status_pairs(targets: Iterable[str]) -> tuple[tuple[str, str], ...]:
    """Status FHIR pedidos na busca -> pares (prescrição, item) locais."""
    alvo = set(targets)
    descarte = Notes()
    return tuple(
        (p, i) for p in PRESCRIPTION_CODES for i in ITEM_CODES if medication_status(p, i, descarte, "busca") in alvo
    )
