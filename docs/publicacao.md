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
| `DATABASE_URL` | conexão direta do Neon, sem `-pooler` | a sessão é aberta como somente leitura, o que o pooler não aceita |
| `MASK_DOCUMENTS` | `true` | esconde o meio de CPF, CNS e telefone |
| `CDN_CACHE_SECONDS` | `86400` | a CDN responde sem acordar a função nem o banco |
| `RATE_LIMIT_PER_MINUTE` | `120` | por IP e por instância |
| `PUBLIC_BASE_URL` | endereço público | links dos Bundles |

## Dados

No build de produção, `scripts/seed-se-vazio.sh` aplica as migrations e carrega
os dados sintéticos **só se o banco estiver vazio**. Para recarregar, esvazie o
schema `erp` e publique de novo.

O cache da CDN começa vazio a cada publicação, então mudança de mapper aparece
assim que a versão nova entra no ar.
