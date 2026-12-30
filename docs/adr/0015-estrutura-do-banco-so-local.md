# ADR 0015: Estrutura do banco só no ambiente local

- Status: substituído pela [ADR 0016](0016-estrutura-do-banco-publica.md)
- Data: 2026-12-28

## Contexto

Ver tabelas, colunas e chaves ajuda quem desenvolve ou estuda o projeto. Num
site público, o mesmo mapa é informação de graça para quem procura uma brecha.

## Decisão

A tela "Estrutura do banco" existe só no computador de quem roda o projeto, com
três travas independentes:

1. `SCHEMA_VIEW` vem desligada. O `docker-compose.yml` liga. Sem ela, ou com a
   variável `VERCEL` presente, a rota `/api/schema` não é criada.
2. Ligada, a rota só responde quando o endereço pedido é `localhost`,
   `127.0.0.1` ou `[::1]`. Num domínio, túnel ou IP de rede, devolve 404.
3. O código da tela só entra no pacote com `VITE_ESTRUTURA=1`. O build padrão,
   que é o da Vercel, não o contém, e o CI confere isso.

## Consequências

- A tela não abre por outro aparelho da rede, só no próprio computador.
- Isso não torna a estrutura secreta: as migrations em `db/` a descrevem, e
  `/api/mapping` mostra as colunas dos registros de exemplo. Como o banco é
  sintético, tudo bem. Com um banco real, `/api/mapping` também sairia do ar.
