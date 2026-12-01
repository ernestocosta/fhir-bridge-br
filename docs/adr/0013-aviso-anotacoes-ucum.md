# ADR 0013: Aviso de anotações UCUM ({score}, {puff}) aceito

- Status: aceito
- Data: 2026-12-01

## Contexto

O validador emite:

> UCUM Codes that contain human readable annotations like {score} can be
> misleading (e.g. they are ignored when comparing units). Best Practice is
> not to depend on annotations in the UCUM code

em dois casos:

| Recurso | Dado | Unidade |
|---|---|---|
| Observation | escala de dor 0-10 (LOINC 72514-3) | `{score}` |
| MedicationRequest | dose inalatória em jatos | `{puff}` (unit `jato`) |

## Decisão

Manter as anotações.

1. `{score}` é a unidade de exemplo do próprio LOINC 72514-3 e a forma usual
   de dizer "escore sem dimensão" em UCUM. A alternativa, `1`, é igualmente
   válida e perde a leitura humana.
2. `{puff}` é a forma UCUM de contar jatos; o `unit` em português (`jato`)
   é o texto do ERP, mantido para quem lê. O aviso, nesse caso, também sugere
   que `unit` contenha a anotação: preferimos o texto da origem.
3. Nenhuma das duas medidas é convertida entre unidades pelo gateway, que é
   o cenário em que anotações enganam.

## Consequências

- O aviso é informativo para esses dois códigos e não afeta outras medidas,
  que usam unidades UCUM sem anotação (`mm[Hg]`, `/min`, `Cel`, `kg`...).
