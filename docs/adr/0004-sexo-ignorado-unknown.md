# ADR 0004: Sexo 'I' (ignorado) vira `unknown`

- Status: aceito
- Data: 2026-12-01

## Contexto

O ERP grava `TP_SEXO` como `M`, `F`, `I` ou nulo. `Patient.gender` usa o value
set obrigatório `administrative-gender` (`male`, `female`, `other`,
`unknown`). Os códigos `M` e `F` não geram dúvida; o `I` e o nulo, sim.

`other` no FHIR significa que o sexo administrativo é conhecido e não é
masculino nem feminino. `I` no legado é quase sempre "não preenchido no
cadastro", ou seja, ausência de informação.

## Decisão

| Origem | `Patient.gender` | Nota de mapeamento |
|---|---|---|
| `M` | `male` | — |
| `F` | `female` | — |
| `I` | `unknown` | info: "sexo 'I' traduzido para unknown (ADR 0004)" |
| nulo | omitido | info: "sexo nulo na origem: gender omitido" |
| outro código | `unknown` (fallback) | warning com o código recebido |

Nulo e `I` são tratados de forma diferente de propósito: nulo é ausência do
dado e por isso o elemento fica de fora; `I` é um valor explícito do
cadastro, que dizia "não sabemos".

## Consequências

- Nenhum paciente com `I` aparece como `other`, o que evitaria uma afirmação
  que a origem não faz.
- Buscas `gender=unknown` devolvem os pacientes `I`; pacientes com sexo nulo
  não casam com nenhum valor de `gender`.
- Se o hospital passar a registrar identidade de gênero ou sexo de outra
  forma, será necessário um campo e um ConceptMap próprios.
