# fhir-bridge-br

[![CI](https://github.com/ernestocosta/fhir-bridge-br/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ernestocosta/fhir-bridge-br/actions/workflows/ci.yml)

> Gateway que lê um banco relacional no estilo de ERP hospitalar brasileiro e
> o expõe como API HL7 FHIR R4 (4.0.1), com o perfil BR Core (`br.gov.saude.br-core.fhir`)
> onde a origem permite.
>
> **Dados 100% sintéticos. Projeto educacional, sem vínculo com o Ministério da Saúde.**

🚧 Em construção. Este README será completado na Fase 6.

## Estado atual

- [x] Fase 1: schema de origem (`db/`) e gerador de dados sintéticos (`seed/`)
- [x] Fase 2: camada de mapeamento FHIR (`api/app/mappers`)
- [x] Fase 3: API FHIR somente leitura (`api/`)
- [x] Fase 4: validação oficial e CI
- [x] Fase 5: explorador web (`web/`)
- [ ] Fase 6: documentação e entrega

## Rodando

```bash
cp .env.example .env
docker compose up -d --build
docker compose run --rm seed
bash scripts/smoke.sh
```

| O quê | Onde |
|---|---|
| Explorador web | http://localhost:5173 |
| CapabilityStatement | http://localhost:8090/fhir/metadata |
| Swagger | http://localhost:8090/docs |
| Visão de mapeamento | http://localhost:8090/api/mapping/Patient/100002 |
| Adminer (opcional) | `docker compose up -d adminer` e http://localhost:8081 |

Testes (unitários + integração com Postgres real):

```bash
docker compose run --rm --build api-tests
```

O `--build` garante que a imagem de testes reflita o código atual. Não rode
`docker compose exec api pytest`: a imagem `runtime` da API não tem as
dependências de desenvolvimento (pytest, httpx, mypy) instaladas.

Explorador web em modo de desenvolvimento, com a API de pé:

```bash
cd web
npm ci
npm run dev
```

Numa demonstração aberta na internet, use `MASK_DOCUMENTS=true`: CPF, CNS e
telefone saem com o meio escondido ([ADR 0014](docs/adr/0014-documentos-mascarados-na-demonstracao.md)).

## Validação oficial (HL7 FHIR Validator)

Com a API de pé e o seed carregado:

```bash
bash validator/run.sh
```

O script baixa o `validator_cli` 7.0.6 (conferido por SHA-256, cache em
`validator/.cache`), instala o BR Core 1.7.1 e dependências a partir dos sites
oficiais, busca pela API uma amostra de 50 recursos por tipo (Practitioner e
Organization: todos) e valida com `-version 4.0.1`, Patient contra o BR Core.
Gera `validator/report.json` e `validator/REPORT.md` e sai com código 1 se
houver qualquer issue de severidade `error`.

Precisa de Java 17+ (usamos 21), `python3` e `curl`. Variáveis úteis:
`SAMPLE_SIZE`, `BASE_URL`, `FHIR_TX` (`n/a` desliga o servidor de
terminologia). Resultado atual: [validator/REPORT.md](validator/REPORT.md).

## Integração contínua

`.github/workflows/ci.yml` roda em todo push e pull request:

1. `ruff check` e `ruff format --check`
2. `mypy --strict` em `api/app/mappers`
3. tipos, testes e build de `web`
4. `docker compose up -d db api web` e seed
5. `api-tests` com cobertura mínima de 80% em `app/mappers`
6. `scripts/smoke.sh`, direto na API e pelo explorador
7. `validator/run.sh` (falha com qualquer issue `error` do validador)

`report.json`, `REPORT.md` e `coverage.xml` ficam como artefatos da execução,
e o `REPORT.md` também aparece no resumo do job.

## Documentos

- [Conformidade BR Core × R4 base](docs/conformidade.md)
- ADRs em [docs/adr](docs/adr)
