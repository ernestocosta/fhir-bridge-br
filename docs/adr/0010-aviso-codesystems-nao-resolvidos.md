# ADR 0010: Aviso de CodeSystem não encontrado (códigos locais e BRCID10) aceito

- Status: aceito
- Data: 2026-12-01

## Contexto

O validador emite avisos do tipo:

> A definition for the code system '<url>' could not be found, so this coding
> was not checked. The CodeableConcept is still valid: another coding is in
> the value set

> A definition for CodeSystem '<url>' could not be found, so the code cannot
> be validated

para estes sistemas:

| System | Onde aparece |
|---|---|
| `https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-exame` | Observation (exames) |
| `https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-tipo-sinal-vital` | Observation (sinais vitais) |
| `https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-produto` | MedicationRequest |
| `https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-via-administracao` | MedicationRequest |
| `https://ernestocosta.com/fhir-bridge-br/CodeSystem/cbo` | Practitioner |
| `http://www.saude.gov.br/fhir/r4/CodeSystem/BRCID10` | Condition |

São os códigos internos do ERP (ADR 0008) e a CID-10 brasileira.

## Decisão

Manter os codings e aceitar o aviso.

1. **Códigos locais** são a ponte para a origem: permitem rastrear o código
   do ERP e buscar por ele (`code=<system>|1001`). Quando existe código
   padrão (LOINC, v3, SNOMED), ele vem **antes** no `coding` e é o que o
   validador confere ("another coding is in the value set"). Quando não
   existe (produto, CBO), o aviso registra exatamente isso: o código não é
   verificável fora da instituição.
2. **BRCID10** é a CID-10 na edição brasileira, com o código sem ponto, como
   a RNDS usa. O CodeSystem não está nos pacotes carregados para os recursos
   R4 base, então o validador não o resolve. O mesmo diagnóstico vai também
   em `http://hl7.org/fhir/sid/icd-10`, que é verificado (exceto A90/A91, que
   só existem na edição brasileira; ver o warning do mapper).
3. Não publicamos CodeSystems locais "fantasma" só para silenciar o aviso:
   um CodeSystem com `content = not-present` não validaria nada.

## Consequências

- Esses avisos não indicam erro de mapeamento; indicam códigos sem
  terminologia nacional mapeada (limitação já descrita em
  `docs/conformidade.md`).
- Evolução possível: publicar os CodeSystems locais completos em
  `https://ernestocosta.com/fhir-bridge-br` (ou gerá-los a partir das tabelas
  do ERP) e carregá-los no validador com `-ig`.
