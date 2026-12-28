# ADR 0014: Documentos mascarados na demonstração pública

- Status: aceito
- Data: 2026-12-28

## Contexto

O seed gera CPF e CNS com dígito verificador correto, porque o gateway os
valida. Não existe faixa de CPF reservada para testes, então um número gerado
pode coincidir com o de uma pessoa real. O mesmo vale para telefones.

## Decisão

`MASK_DOCUMENTS=true` esconde o meio de CPF, CNS e telefone em `/fhir` e em
`/api/mapping`, inclusive no texto das notas. Números com todos os dígitos
iguais ficam visíveis: não identificam ninguém e são o exemplo de valor
recusado. O padrão é `false`.

## Consequências

- A demonstração pública deve rodar sempre com a máscara ligada.
- Com ela ligada, o `value` do CPF e do CNS deixa de seguir o BR Core. A
  validação oficial (`validator/run.sh`) roda com a máscara desligada.
- A máscara vale para os campos listados em `app/fhir/masking.py`. Ela não é
  anonimização e não autoriza usar dados reais.
