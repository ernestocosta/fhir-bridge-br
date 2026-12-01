# ADR 0005: Fontes de dados plugáveis e adaptadores para ERPs reais fora do repositório

- Status: aceito
- Data: 2026-12-01

## Contexto

O valor do gateway está em ler dados de sistemas hospitalares que já existem.
O repositório, porém, é público e só pode conter dados sintéticos. Um
adaptador para um ERP real carregaria detalhes de schema de um fornecedor,
credenciais e, no pior caso, dados de pacientes.

## Decisão

1. A API conversa com a origem só por meio do Protocol `SourceRepository`
   (`api/app/sources/base.py`), cujos métodos assíncronos devolvem modelos de
   domínio neutros (`api/app/domain`). Os mappers FHIR recebem somente esses
   modelos, nunca linhas SQL nem sessões.
2. A fonte é escolhida por `SOURCE_KIND` no `.env`. Este repositório traz só
   `postgres_erp` (`PostgresErpSource`), que lê o schema sintético `erp`.
3. Adaptadores para ERPs reais (por exemplo, um ERP sobre Oracle) **não fazem
   parte deste repositório público**. Quando existirem, devem:
   - viver em um pacote privado, instalado só no ambiente controlado da
     instituição;
   - conectar com um **usuário de banco somente leitura**, com acesso apenas
     às tabelas e views necessárias;
   - rodar em rede interna, sem expor a API à internet;
   - **nunca exportar dados de pacientes** para fora desse ambiente: nada de
     dumps, fixtures, snapshots de teste ou logs com dados reais;
   - converter os códigos locais do ERP para o vocabulário de referência do
     domínio (o mesmo do ERP sintético), para que os ConceptMaps continuem
     valendo.
4. Logs estruturados registram método, rota, status e tempo, mas não o corpo
   das respostas.

## Consequências

- Trocar de ERP significa escrever um adaptador novo; API, mappers, testes
  dos mappers e front não mudam.
- O endpoint `/api/mapping` mostra linhas de origem. Com um ERP real ele
  expõe dados identificáveis e deve ser desligado ou protegido por
  autenticação nesse ambiente.
- Os testes de integração públicos cobrem só o adaptador sintético.
