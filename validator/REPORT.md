# Relatório de validação FHIR

Gerado por `validator/run.sh`. Não edite à mão.

| Item | Valor |
|---|---|
| Data (UTC) | 2026-12-01T16:52:02Z |
| Validador | HL7 FHIR Validator 7.0.6 |
| Versão FHIR | 4.0.1 |
| IG para Patient | `br.gov.saude.br-core.fhir#1.7.1` (perfil `https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient`) |
| Patient declarando o perfil BR Core | 48 de 50 (os demais validados como R4 base) |
| Servidor de terminologia | https://tx.fhir.org |
| Dependências substituídas | `br.gov.saude.br-core.fhir#1.7.1:br.gov.saude.terminologia.fhir=1.1.0` |
| Amostra | 50 por tipo; Practitioner e Organization completos |

## Resultado por recurso

| Recurso | Validados | Válidos | Erros | Avisos | Informativos |
|---|---:|---:|---:|---:|---:|
| Patient | 50 | 50 | 0 | 93 | 48 |
| Encounter | 50 | 50 | 0 | 50 | 0 |
| Observation | 50 | 50 | 0 | 108 | 20 |
| Condition | 50 | 50 | 0 | 100 | 0 |
| MedicationRequest | 50 | 50 | 0 | 150 | 0 |
| Practitioner | 100 | 100 | 0 | 240 | 0 |
| Organization | 14 | 14 | 0 | 14 | 0 |
| **Total** | **364** | **364** | **0** | **755** | **68** |

Válido = nenhuma issue de severidade `error` ou `fatal`.

## 10 mensagens mais frequentes

| # | Severidade | Ocorrências | Recursos | Mensagem |
|---:|---|---:|---|---|
| 1 | warning | 364 | Condition, Encounter, MedicationRequest, Observation, Organization, Patient, Practitioner | Constraint failed: dom-6: 'A resource should have narrative for robust management' (defined in http://hl7.org/fhir/StructureDefinition/DomainResource) (Best Practice Recommendation) |
| 2 | warning | 100 | Practitioner | A definition for CodeSystem 'https://ernestocosta.com/fhir-bridge-br/CodeSystem/cbo' could not be found, so the code cannot be validated |
| 3 | warning | 50 | MedicationRequest | A definition for CodeSystem 'https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-produto' could not be found, so the code cannot be validated |
| 4 | warning | 50 | Condition | A definition for the code system 'http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10' could not be found, so this coding was not checked. The CodeableConcept is still valid: another coding is in the value set |
| 5 | warning | 50 | MedicationRequest | A definition for the code system 'https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-via-administracao' could not be found, so this coding was not checked. The CodeableConcept is still valid: another coding is in the value set |
| 6 | information | 48 | Patient | This element does not match any known slice defined in the profile https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient\|1.7.1 (this may not be a problem, but you should check that it's not intended to match a slice) |
| 7 | warning | 43 | Patient | None of the codings provided are in the value set 'Patient Contact Relationship ' (http://hl7.org/fhir/ValueSet/patient-contactrelationship\|4.0.1), and a coding SHALL come from this value set unless it has no suitable code (note that the validator cannot judge what is suitable) (codes = http://terminology.hl7.org/CodeSystem/v3-RoleCode#MTH) |
| 8 | warning | 40 | Practitioner | None of the codings provided are in the value set 'IdentifierType' (http://hl7.org/fhir/ValueSet/identifier-type\|4.0.1), and a coding SHALL come from this value set unless it has no suitable code (note that the validator cannot judge what is suitable) (codes = http://terminology.hl7.org/CodeSystem/v2-0203#RN) |
| 9 | warning | 27 | Observation | A definition for the code system 'https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-tipo-sinal-vital' could not be found, so this coding was not checked. The CodeableConcept is still valid: another coding is in the value set |
| 10 | warning | 19 | Observation | A definition for the code system 'https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-exame' could not be found, so this coding was not checked. The CodeableConcept is still valid: another coding is in the value set |

Avisos aceitos e o motivo de cada um: ADRs em `docs/adr/` (ver `docs/conformidade.md`).
