# ADR 0012: Aviso de Observation sem performer aceito

- Status: aceito
- Data: 2026-12-01

## Contexto

O validador emite, para parte das observações:

> Best Practice Recommendation: In general, all observations should have a
> performer

`Observation.performer` é 0..* no R4 base e no perfil `vitalsigns`. O aviso
aparece quando a linha de origem não tem profissional: sinal vital com
`CD_PRESTADOR` nulo ou exame ainda não liberado (`CD_PRESTADOR_LIB` nulo).

## Decisão

Não inventar um performer.

1. Atribuir o médico do atendimento ou um "profissional genérico" seria
   afirmar algo que a origem não registra, e `performer` tem peso clínico e
   legal (quem aferiu, quem liberou o laudo).
2. O mapper já registra a ausência em `mapping_notes`, visível na visão de
   mapeamento.

## Consequências

- A proporção de observações sem performer no `REPORT.md` reflete a
  qualidade do cadastro de origem, o que é útil para quem integra um ERP
  real.
