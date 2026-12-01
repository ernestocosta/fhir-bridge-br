# ADR 0006: Recursos FHIR gerados como dicts, validados pelo validador oficial

- Status: aceito
- Data: 2026-12-01

## Contexto

O plano previa testar o pacote `fhircraft` para tipar os recursos R4 com
Pydantic v2. O `fhir.resources` >= 7 não serve porque só tem R4B/R5.

Em 2026-12-01, o `fhircraft` 0.9.0 falhou já no `import`: o arquivo de
unidades UCUM que ele carrega no `pint` usa um alias (`i.U.`) que a versão
atual do `pint` rejeita (`DefinitionSyntaxError`). Fixar uma versão antiga do
`pint` só para isso traria uma dependência frágil para o coração do projeto.

## Decisão

1. Os mappers montam os recursos como `dict[str, Any]` (alias `FhirResource`),
   com funções pequenas e tipadas para cada estrutura (Coding, Quantity,
   Reference, HumanName). O pacote `app.mappers` passa em `mypy --strict`.
2. `compact()` remove elementos vazios antes de devolver o recurso, porque o
   FHIR não aceita `null`, `""`, `[]` nem `{}`.
3. A conformidade estrutural e de terminologia fica com o HL7 FHIR Validator
   oficial (Fase 4), que é a referência de qualquer forma.
4. Snapshots JSON em `api/tests/snapshots/` congelam a saída de cada mapper
   e tornam qualquer mudança visível em code review.

## Consequências

- Sem modelo tipado, um erro de nome de elemento só aparece nos snapshots ou
  no validador oficial, não no type checker.
- Zero dependência extra no caminho crítico da API.
- Se o `fhircraft` (ou outra lib R4 com Pydantic v2) estabilizar, dá para
  validar a saída dos mappers nos testes sem mudar os mappers.
