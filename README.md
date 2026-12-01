# fhir-bridge-br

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
- [ ] Fase 4: validação oficial e CI
- [ ] Fase 5: explorador web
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

## Documentos

- [Conformidade BR Core × R4 base](docs/conformidade.md)
- ADRs em [docs/adr](docs/adr)
