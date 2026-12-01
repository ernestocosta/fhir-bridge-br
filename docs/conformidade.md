# Conformidade: o que segue BR Core e o que segue o R4 base

Versão FHIR: **R4 (4.0.1)**. Todos os dados são sintéticos.

Este documento é honesto sobre o que foi conferido. Desde a Fase 4, uma
amostra da API passa pelo **HL7 FHIR Validator oficial** a cada push
(`validator/run.sh`, resultado em [`validator/REPORT.md`](../validator/REPORT.md)).
O CI falha com qualquer issue de severidade `error`; os avisos que ficam têm
um ADR cada (0009 a 0013).

## Resumo por recurso

| Recurso | Perfil declarado | Situação |
|---|---|---|
| Patient | BR Core Patient (`https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient`, pacote `br.gov.saude.br-core.fhir#1.7.1`) | Validado contra o BR Core. O perfil só é declarado quando o paciente tem CPF ou CNS válido e sexo preenchido (ADR 0007); sem isso, sai como R4 base. |
| Observation (sinais vitais) | `http://hl7.org/fhir/StructureDefinition/vitalsigns` (R4 base) | LOINC, categoria `vital-signs` e unidades UCUM do perfil; pressão como painel 85354-9. |
| Observation (laboratório) | R4 base | LOINC + categoria `laboratory`. |
| Encounter | R4 base | Classe v3-ActCode (AMB, EMER, IMP). |
| Condition | R4 base | CID-10 em dois sistemas (ICD-10 internacional com ponto, sem display, e BRCID10 sem ponto, com a descrição em português). A90/A91 só em BRCID10. |
| MedicationRequest | R4 base | Produto com código interno: não há terminologia brasileira de medicamentos mapeada. |
| Practitioner | R4 base | Conselho profissional com system local. |
| Organization | R4 base | CNES com o system oficial; CNPJ com system local. |

## Identificadores e sistemas

| Dado | System | Origem do system |
|---|---|---|
| CPF | `https://saude.gov.br/fhir/sid/cpf` (`use=official`, type v2-0203 `TAX`) | BR Core (fatia `identifier:cpf`) |
| CNS | `https://saude.gov.br/fhir/sid/cns` (`use=official`, type v2-0203 `HC`) | BR Core (fatia `identifier:cns`) |
| CNES | `https://saude.gov.br/fhir/sid/cnes` | BR Core |
| CNPJ | `https://saude.gov.br/fhir/sid/cnpj` | BR Core |
| Prontuário | `https://ernestocosta.com/fhir-bridge-br/sid/prontuario` | Local (ADR 0008) |
| CRM/COREN | `https://ernestocosta.com/fhir-bridge-br/sid/conselho/{crm\|coren}/{uf}` | Local (ADR 0008) |
| CID-10 | `http://hl7.org/fhir/sid/icd-10` e `http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10` | HL7 / RNDS |

Os systems antigos da RNDS (`https://saude.gov.br/sid/cpf` e `/cns`)
continuam aceitos no parâmetro de busca `identifier`.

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
| Sem CPF nem CNS válidos, ou sem sexo | Patient R4 base, sem `meta.profile` do BR Core | warning com o que faltou (ADR 0007) |
| Início e alta no mesmo dia com só uma das horas | `period` com precisão de dia nos dois lados | info |
| CID-10 só da edição brasileira (A90, A91) | só o coding BRCID10 | warning |
| Observação sem profissional | `performer` omitido | info (ADR 0012) |
