# ADR 0007: Pacote BR Core usado na validação e regra para declarar o perfil

- Status: aceito
- Data: 2026-12-01

## Contexto

Até a Fase 3, `Patient.meta.profile` apontava para
`https://hl7.org.br/fhir/core/StructureDefinition/br-core-patient`. A Fase 4
exige validar contra o mesmo pacote que esse canonical representa.

Ao conferir o guia publicado em `https://hl7.org.br/fhir/core/`:

- `hl7.org.br/fhir/core` é o **endereço onde o guia está publicado**, não o
  canonical. O guia "Core do Brasil" tem package id
  `br.gov.saude.br-core.fhir`, versão **1.7.1** (release STU1 de
  2026-10-21), FHIR 4.0.1, e canonical **`https://br-core.saude.gov.br/fhir`**.
  O perfil de paciente é
  `https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient`.
  O canonical antigo não resolvia para nada no validador.
- O mesmo pacote é o "BR Core" do Ministério da Saúde (publicador do guia) e o
  que o site da HL7 Brasil hospeda. Não são dois perfis concorrentes.
- Os **perfis RNDS legados** (`BRIndividuo-1.0` e afins, canonical
  `http://www.saude.gov.br/fhir/r4/...`) são modelos de envio de documentos à
  RNDS. Esta API é somente leitura e não monta os Bundles de envio
  (ver `docs/conformidade.md`), então esses perfis não se aplicam.
- O pacote **não está no registro oficial** (`packages.fhir.org` responde Not
  Found para `br.gov.saude.br-core.fhir`), nem as dependências
  `br.gov.saude.ips.fhir` e `br.gov.saude.terminologia.fhir`.
- O BR Core 1.7.1 declara `br.gov.saude.terminologia.fhir` **1.2.0**, mas a
  versão publicada em `terminologia.saude.gov.br/fhir` é a **1.1.0**
  (1.2.0 não existe nem no endereço versionado).
- As fatias `identifier:cpf` e `identifier:cns` do perfil fixam
  `system` = `https://saude.gov.br/fhir/sid/cpf|cns`, `use` = `official` e
  `type` = v2-0203 `TAX` (CPF) / `HC` (CNS). Os systems que usávamos
  (`https://saude.gov.br/sid/...`, dos NamingSystems antigos da RNDS) não
  casavam com as fatias.
- O invariante `br-core-pat-2` (error) exige CPF ou CNS, e `gender` é 1..1.
  No seed, há pacientes sem nenhum documento válido e pacientes com sexo nulo:
  dados de origem que o gateway não pode inventar.

## Decisão

1. **Validar Patient contra `br.gov.saude.br-core.fhir#1.7.1`** (HL7 Brasil /
   Ministério da Saúde), e não contra os perfis RNDS legados.
2. Corrigir o canonical para
   `https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient`
   (mapper e CapabilityStatement).
3. `validator/run.sh` instala o pacote e as dependências direto dos sites
   oficiais, tentando primeiro o endereço versionado
   (`https://hl7.org.br/fhir/core/v1.7.1/package.tgz`), e só aceita o
   arquivo se o `package.json` tiver exatamente o nome e a versão esperados.
4. A dependência `br.gov.saude.terminologia.fhir` 1.2.0 é trocada pela 1.1.0
   publicada. A troca é feita de forma explícita (`FHIR_DEP_OVERRIDES`),
   aparece no log e no cabeçalho do `REPORT.md`.
5. CPF, CNS, CNES e CNPJ passam a usar os systems do BR Core
   (`https://saude.gov.br/fhir/sid/...`), com `use` e `type` das fatias. A
   busca continua aceitando os systems antigos da RNDS.
6. **O mapper só declara o perfil BR Core quando o recurso cumpre os
   obrigatórios que dependem da origem**: CPF ou CNS válido e sexo
   preenchido. Sem isso, o Patient sai como R4 base (sem `meta.profile`) e
   com um warning em `mapping_notes` dizendo o que faltou. O validador valida
   cada Patient contra o perfil que ele declara, e o relatório mostra quantos
   da amostra declaram BR Core.
7. Validador fixado em `validator_cli` **7.0.6**, conferido por SHA-256.

## Consequências

- Declarar o perfil passa a ser uma afirmação verificável: todo Patient com
  `meta.profile` do BR Core passa no validador oficial.
- Pacientes sem documento ou sem sexo continuam disponíveis, só que sem a
  promessa de conformidade, e o motivo aparece na visão de mapeamento.
- Quando a terminologia 1.2.0 for publicada (ou o pacote entrar no registro
  oficial), basta remover a troca em `FHIR_DEP_OVERRIDES` e/ou a entrada em
  `FHIR_PACKAGES_EXTRA`.
- Consumidores que filtravam pelo system antigo de CPF/CNS no JSON devem
  passar a usar o novo. A busca aceita os dois.
