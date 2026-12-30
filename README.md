# fhir-bridge-br

[![CI](https://github.com/ernestocosta/fhir-bridge-br/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ernestocosta/fhir-bridge-br/actions/workflows/ci.yml)

**O mesmo paciente, em duas línguas.** Um gateway que lê um banco no estilo dos
sistemas hospitalares brasileiros e o entrega como API HL7 FHIR R4, o padrão que
outros sistemas de saúde conseguem ler. O explorador web mostra cada campo do
banco ligado ao campo FHIR que ele virou, com o motivo da mudança.

**[Abrir o explorador](https://fhir-bridge-br.vercel.app)** ·
[API (Swagger)](https://fhir-bridge-br.vercel.app/docs) ·
[CapabilityStatement](https://fhir-bridge-br.vercel.app/fhir/metadata)

![Explorador com um cadastro à esquerda, o recurso FHIR à direita e o CPF inválido marcado como não enviado](docs/img/explorador.png)

> Dados 100% sintéticos. Projeto educacional, sem vínculo com o Ministério da Saúde.

*In short: a read-only HL7 FHIR R4 gateway over a synthetic Brazilian hospital
database, validated against the official HL7 validator and the BR Core profile.*

## O problema

O prontuário fica em tabelas com nomes e códigos que só aquele sistema entende:
`TP_SEXO = 'F'`, `CD_CID = 'J039'`, a pressão arterial em duas linhas, a hora
sem fuso. Para outro hospital usar esse dado, alguém precisa traduzir. E traduzir
bem inclui saber quando **não** repassar, como no CPF `00000000000` que a recepção
digita para conseguir salvar o cadastro.

| No banco | Em FHIR | O que o gateway faz |
|---|---|---|
| `J039` | `J03.9` | põe o ponto que a CID-10 internacional usa |
| `PAS 106` e `PAD 66`, duas linhas | uma `Observation` com dois componentes | junta as medidas do mesmo momento, com LOINC e UCUM |
| `2025-01-06` + `00:18:00` | `2025-01-06T00:18:00-03:00` | combina data e hora e acrescenta o fuso |
| CPF `00000000000` | não enviado | confere o dígito, recusa e registra o motivo |

## Como funciona

```mermaid
flowchart LR
  subgraph origem [Banco sintético]
    pg[(PostgreSQL<br/>schema erp)]
  end
  subgraph api [API FastAPI]
    fonte[Adaptador da fonte] --> dominio[Modelos de domínio]
    dominio --> mappers[Mappers FHIR<br/>+ notas e ligações]
    mappers --> rotas["/fhir e /api/mapping"]
  end
  pg --> fonte
  rotas --> web[Explorador React]
  rotas --> clientes[Outros sistemas]
  validador[Validador oficial HL7] -. a cada push .-> rotas
```

- **Os mappers são funções puras.** Não conhecem SQL nem HTTP. Recebem um modelo
  de domínio e devolvem o recurso e as notas do que foi mudado ou recusado.
- **A fonte é trocável.** Só `api/app/sources` conhece as tabelas. Ler outro
  sistema é escrever outro adaptador ([ADR 0005](docs/adr/0005-fontes-de-dados.md)).
- **O explorador não inventa ligação.** A API informa qual coluna gerou qual
  campo, e só quando os dois lados existem naquele registro.

## O que é conferido

A cada push, o CI sobe tudo em containers e roda:

- o **validador oficial da HL7** em 364 recursos, com o perfil BR Core em
  Patient. Qualquer erro derruba o CI ([último relatório](validator/REPORT.md)).
- os testes unitários e de integração da API, com Postgres real;
- os testes e o build do explorador;
- 13 chamadas de ponta a ponta, direto na API e passando pelo nginx.

O que segue o BR Core, o que fica no R4 base e os avisos que restam estão em
[docs/conformidade.md](docs/conformidade.md).

## Rodar no seu computador

Precisa do Docker. Funciona sem configurar nada:

```bash
git clone https://github.com/ernestocosta/fhir-bridge-br.git
cd fhir-bridge-br
docker compose up -d --build
docker compose run --rm seed
```

| O quê | Onde |
|---|---|
| Explorador | http://localhost:5173 |
| Swagger | http://localhost:8090/docs |
| Um paciente em FHIR | http://localhost:8090/fhir/Patient/100270 |
| Estrutura do banco | http://localhost:5173/#estrutura |
| Adminer (opcional) | `docker compose up -d adminer` e http://localhost:8081 |

A tela da estrutura mostra as tabelas, as chaves e em que campo FHIR cada coluna
vira. Também está no [site público](https://fhir-bridge-br.vercel.app/#estrutura),
porque o banco é sintético ([ADR 0016](docs/adr/0016-estrutura-do-banco-publica.md)).

Para mudar portas ou senhas, copie `.env.example` para `.env`. A senha do banco
só vale na criação do volume. Se a API ficar `unhealthy` depois de você trocar a
senha, recrie o banco com `docker compose down -v` (apaga os dados sintéticos) e
rode o seed de novo.

<details>
<summary>Testes, validador e desenvolvimento</summary>

```bash
# API: unitários e integração num banco descartável
docker compose run --rm --build api-tests

# Explorador, com a API de pé
cd web && npm ci && npm test && npm run dev

# Chamadas de ponta a ponta
bash scripts/smoke.sh

# Validador oficial (Java 17+, python3 e curl)
bash validator/run.sh
```

O `validator/run.sh` baixa o `validator_cli` conferido por SHA-256, instala o BR
Core, busca uma amostra pela API e grava `validator/REPORT.md`. Aceita
`SAMPLE_SIZE`, `BASE_URL` e `FHIR_TX`.

</details>

## API

Somente leitura, com `Patient`, `Encounter`, `Condition`, `Observation`,
`MedicationRequest`, `Practitioner` e `Organization`.

```bash
B=https://fhir-bridge-br.vercel.app
curl "$B/fhir/Patient?name=porto&_count=5"
curl "$B/fhir/Observation?patient=100270&category=vital-signs"
curl "$B/fhir/Patient/100270/\$everything"
curl "$B/api/mapping/Patient/100270"   # origem, recurso, ligações e notas
```

Erros saem como `OperationOutcome`. A busca aceita paginação (`_count`,
`_offset`) e prefixos de data (`ge`, `lt` e outros).

## Pastas

| Pasta | O que tem |
|---|---|
| `db/` | migrations do schema de origem |
| `seed/` | gerador dos dados sintéticos (mesma semente, mesmo banco) |
| `api/` | FastAPI: fonte, domínio, mappers e rotas |
| `web/` | explorador em React e TypeScript |
| `validator/` | validador oficial e último relatório |
| `docs/` | conformidade, publicação e [decisões de arquitetura](docs/adr) |

## Limites

- Lê, mas não recebe dados: não há criação nem alteração de recursos.
- Não tem autenticação, porque só serve dados sintéticos. Com dados reais, ela
  seria obrigatória, e `/api/mapping` precisaria ficar fechado.
- Medicamentos saem com o código do banco. Ainda não há uma tabela brasileira
  ligada ao projeto.
- Na demonstração pública, CPF, CNS e telefone aparecem com o meio escondido
  ([ADR 0014](docs/adr/0014-documentos-mascarados-na-demonstracao.md)).

Feito por [Ernesto Costa](https://ernestocosta.com).
