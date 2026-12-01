# fhir-bridge-br

> Gateway que lê um banco relacional no estilo de ERP hospitalar brasileiro e
> o expõe como API HL7 FHIR R4 (4.0.1), com perfis BR Core da RNDS onde for viável.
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

## Documentos

- [Conformidade BR Core × R4 base](docs/conformidade.md)
- ADRs em [docs/adr](docs/adr)
