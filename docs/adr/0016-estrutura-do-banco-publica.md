# ADR 0016: Estrutura do banco no site público

- Status: aceito
- Data: 2026-12-30
- Substitui: [ADR 0015](0015-estrutura-do-banco-so-local.md)

## Contexto

A ADR 0015 deixou a tela "Estrutura do banco" só no ambiente local. Mas o banco é
sintético e as migrations em `db/` já são públicas, então a trava não protegia
nada e escondia de quem visita o site uma parte útil do projeto.

## Decisão

A tela e a rota `/api/schema` passam a existir também na demonstração pública.
A rota devolve nomes, tipos, chaves e a contagem de linhas, nunca o conteúdo.

`SCHEMA_VIEW=false` remove a rota, e ela só é criada para a fonte sintética
(`postgres_erp`). Um adaptador para banco real não a herda.

## Consequências

- A tela busca a estrutura só quando é aberta, e a CDN guarda a resposta.
- Com um banco real, `/api/schema` e `/api/mapping` precisam ficar fechadas.
