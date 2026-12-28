# Publicação

A demonstração roda na Vercel, em São Paulo (`gru1`), com o banco no Neon na
mesma região. O `vercel.json` na raiz define dois serviços no mesmo endereço:

| Caminho | Serviço |
|---|---|
| `/api/*`, `/fhir/*`, `/health`, `/docs`, `/openapi.json` | `api/` (FastAPI) |
| o resto | `web/` (arquivos estáticos do Vite) |

## Variáveis de produção

| Variável | Valor | Para quê |
|---|---|---|
| `DATABASE_URL` | conexão direta do Neon, sem `-pooler`, com o usuário `fhir_leitura` | o usuário só tem `SELECT`, e a sessão é aberta como somente leitura (o pooler não aceita essa opção) |
| `MASK_DOCUMENTS` | `true` | esconde o meio de CPF, CNS e telefone |
| `CDN_CACHE_SECONDS` | `86400` | a CDN responde sem acordar a função nem o banco |
| `RATE_LIMIT_PER_MINUTE` | `120` | por IP e por instância |
| `PUBLIC_BASE_URL` | endereço público | links dos Bundles |

## O que fica só no local

A tela "Estrutura do banco" não vai para a internet. Não defina `SCHEMA_VIEW`
nem `VITE_ESTRUTURA` na Vercel. Os motivos e as travas estão na
[ADR 0015](adr/0015-estrutura-do-banco-so-local.md). Para conferir, `/api/schema`
no endereço público precisa devolver 404.

## Dados

A carga usa o usuário dono do banco, que não fica guardado na Vercel. Para carregar
um banco vazio:

1. crie `SEED_DATABASE_URL` em produção, com o usuário dono;
2. publique: `scripts/seed-se-vazio.sh` aplica as migrations e carrega os dados
   sintéticos **só se o banco estiver vazio**;
3. crie o usuário de leitura, se ainda não existir;
4. apague `SEED_DATABASE_URL`.

```sql
CREATE ROLE fhir_leitura LOGIN PASSWORD '...' CONNECTION LIMIT 60;
ALTER ROLE fhir_leitura SET default_transaction_read_only = on;
ALTER ROLE fhir_leitura SET statement_timeout = '10s';
GRANT USAGE ON SCHEMA erp TO fhir_leitura;
GRANT SELECT ON ALL TABLES IN SCHEMA erp TO fhir_leitura;
ALTER DEFAULT PRIVILEGES IN SCHEMA erp GRANT SELECT ON TABLES TO fhir_leitura;
```

O cache da CDN começa vazio a cada publicação, então mudança de mapper aparece
assim que a versão nova entra no ar.
