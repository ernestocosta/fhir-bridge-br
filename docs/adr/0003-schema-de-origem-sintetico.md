# ADR 0003: Schema de origem sintético no estilo de ERP hospitalar

- Status: aceito
- Data: 2026-11-30

## Contexto

O gateway precisa de uma fonte relacional parecida com o que se encontra em
hospitais brasileiros para que a camada de mapeamento FHIR tenha problemas
reais a resolver. Usar o schema de um fornecedor real traria risco de
propriedade intelectual e de exposição de dados, e usar um schema "limpo"
esconderia justamente o trabalho de interoperabilidade.

## Decisão

1. Criar um schema próprio, `ERP`, com tabelas e colunas em português e em
   maiúsculas, chaves numéricas e prefixos clássicos (`CD_`, `NM_`, `DT_`,
   `HR_`, `TP_`, `SN_`, `NR_`, `DS_`, `VL_`, `QT_`). Não replica nenhum
   produto comercial.
2. Escrever a DDL sem aspas. O Postgres dobra identificadores não citados
   para minúsculas (`ERP.PACIENTE` vira `erp.paciente`), como acontece em
   qualquer legado migrado de Oracle. Isso evita aspas em toda consulta e
   mantém a leitura em maiúsculas no código-fonte da migration.
3. Introduzir "sujeira" proposital e documentada:
   - sexo `M`/`F`/`I` e nulo;
   - data e hora em colunas separadas, com hora às vezes nula;
   - CPF nulo e CPF placeholder `00000000000`;
   - CNS definitivo e provisório, às vezes ausente;
   - CID-10 gravado sem ponto (`J189`);
   - unidades de medida do legado (`MMHG`, `BPM`, `C`) em vez de UCUM;
   - exames com código interno (o LOINC só existe no mapper);
   - status de 1 letra em atendimento, exame e prescrição;
   - frequência de prescrição às vezes só em texto livre (`SN 6/6H`);
   - produtos que não são medicamento (seringa, luva) misturados nos itens;
   - atendimento ambulatorial fechado sem data de alta.
4. Gerar os dados com seed fixa e data de referência fixa (2026-11-30), de
   modo que o mesmo comando produza o mesmo banco.
5. CPF, CNS, CNPJ, CNES, CRM e COREN são fictícios, com dígito verificador
   válido quando o documento tem um. Unidades e domínios de e-mail usam nomes
   explicitamente fictícios (`example.com`, "HOSPITAL SINTETICO ...").

## Consequências

- A camada de mapeamento ganha casos concretos para testar (nulos, códigos
  desconhecidos, conversão de unidade, junção de data e hora).
- Por serem aleatórios, os números de documento podem coincidir por acaso
  com documentos existentes. Eles nunca são associados a dados de pessoas
  reais, e o projeto deixa claro que tudo é sintético.
- Trocar a fonte por um ERP real exigiria apenas novos mappers e consultas;
  a API FHIR não depende do formato da origem.
