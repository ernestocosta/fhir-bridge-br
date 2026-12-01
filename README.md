# fhir-bridge-br

> Gateway que lê um banco relacional no estilo de ERP hospitalar brasileiro e
> o expõe como API HL7 FHIR R4 (4.0.1), com perfis BR Core da RNDS onde for viável.
>
> **Dados 100% sintéticos. Projeto educacional, sem vínculo com o Ministério da Saúde.**

🚧 Em construção. Este README será completado na Fase 6.

## Estado atual

- [x] Fase 1: schema de origem (`db/`) e gerador de dados sintéticos (`seed/`)
- [x] Fase 2: camada de mapeamento FHIR (`api/app/mappers`)
- [ ] Fase 3: API FHIR somente leitura
- [ ] Fase 4: validação oficial e CI
- [ ] Fase 5: explorador web
- [ ] Fase 6: documentação e entrega

## Rodando o banco com dados sintéticos

```bash
cp .env.example .env
docker compose up -d db
docker compose run --rm seed
```
