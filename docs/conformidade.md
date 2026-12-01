# Conformidade: o que segue BR Core e o que segue o R4 base

Versão FHIR: **R4 (4.0.1)**. Todos os dados são sintéticos.

Este documento é honesto sobre o que foi conferido. Até a Fase 4 (validação
oficial com o HL7 FHIR Validator), os perfis declarados ainda não passaram
pelo validador.

## Resumo por recurso

| Recurso | Perfil declarado | Situação |
|---|---|---|
| Patient | BR Core Patient (`https://hl7.org.br/fhir/core/StructureDefinition/br-core-patient`) | Segue BR Core onde viável: CPF e CNS com os systems oficiais da RNDS. A validar na Fase 4. |
| Observation (sinais vitais) | `http://hl7.org/fhir/StructureDefinition/vitalsigns` (R4 base) | LOINC, categoria `vital-signs` e unidades UCUM do perfil; pressão como painel 85354-9. |
| Observation (laboratório) | R4 base | LOINC + categoria `laboratory`. |
| Encounter | R4 base | Classe v3-ActCode (AMB, EMER, IMP). |
| Condition | R4 base | CID-10 em dois sistemas (ICD-10 internacional com ponto e BRCID10 sem ponto). |
| MedicationRequest | R4 base | Produto com código interno: não há terminologia brasileira de medicamentos mapeada. |
| Practitioner | R4 base | Conselho profissional com system local. |
| Organization | R4 base | CNES com o system oficial; CNPJ com system local. |

## Identificadores e sistemas

| Dado | System | Origem do system |
|---|---|---|
| CPF | `https://saude.gov.br/sid/cpf` | NamingSystem da RNDS/BR Core |
| CNS | `https://saude.gov.br/sid/cns` | NamingSystem da RNDS/BR Core |
| CNES | `https://saude.gov.br/sid/cnes` | NamingSystem da RNDS |
| Prontuário | `https://fhir-bridge-br.example.org/sid/prontuario` | Local (do projeto) |
| CRM/COREN | `https://fhir-bridge-br.example.org/sid/conselho/{crm\|coren}/{uf}` | Local |
| CNPJ | `https://fhir-bridge-br.example.org/sid/cnpj` | Local |
| CID-10 | `http://hl7.org/fhir/sid/icd-10` e `http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10` | HL7 / RNDS |

## Limitações conhecidas

- **Perfis RNDS de troca** (Registro de Atendimento Clínico, Resultado de
  Exame etc.) não são implementados: eles exigem Bundles específicos de
  envio, e esta API é somente leitura.
- **Medicamentos**: sem mapeamento para uma terminologia nacional; o produto
  sai com código interno e texto.
- **CBO**: emitido com system local; o CodeSystem de CBO da RNDS não foi
  incorporado.
- **Exame NS1 de dengue** (código interno 1080) fica sem LOINC de propósito:
  sem mapeamento curado, é melhor emitir só o código local do que chutar.
- **Glicemia capilar** (`HGT`) é classificada como `laboratory`, não como
  sinal vital, porque o FHIR não a trata como sinal vital.
- **Condition.clinicalStatus** é omitido: o ERP não registra resolução do
  diagnóstico (permitido para a categoria `encounter-diagnosis`).
- **Fuso horário** fixo em `-03:00` (Belém não tem horário de verão),
  configurável por `FHIR_TZ_OFFSET`.

## Regras para dado sujo

| Situação na origem | Resultado FHIR | Nota em `mapping_notes` |
|---|---|---|
| CPF com todos os dígitos iguais ou DV inválido | identifier de CPF não emitido | warning com o motivo |
| CPF repetido em outro paciente | identifier emitido normalmente | warning "CPF duplicado" |
| `TP_SEXO` = `I` | `gender=unknown` | info (ADR 0004) |
| `TP_SEXO` nulo | `gender` omitido | info |
| `DT_NASCIMENTO` nula | `birthDate` omitido | warning |
| `SN_OBITO`='S' com data | `deceasedDateTime` | — |
| `SN_OBITO`='S' sem data | `deceasedBoolean=true` | warning |
| Código fora de uma tabela de tradução | fallback do value set (`unknown`, NullFlavor `UNK`, `oth`...) ou elemento omitido | warning com o código recebido |
| Valor de sinal vital nulo | `dataAbsentReason=unknown` | warning |
| Hora nula | dateTime com precisão de dia | warning |
| Unidade sem equivalente UCUM | `Quantity` só com `unit` em texto | warning |
| Código de exame sem LOINC | só o código local | warning |
| Frequência só em texto (`SN 6/6H`) | intervalo extraído do texto | info |
