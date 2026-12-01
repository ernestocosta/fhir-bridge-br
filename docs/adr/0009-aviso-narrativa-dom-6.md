# ADR 0009: Aviso dom-6 (recursos sem narrativa) aceito

- Status: aceito
- Data: 2026-12-01

## Contexto

O validador oficial emite, para todo recurso da amostra, o aviso de boa
prática:

> Constraint failed: dom-6: 'A resource should have narrative for robust
> management' (Best Practice Recommendation)

`DomainResource.text` é 0..1 no R4 base e no `br-core-patient`. O `dom-6` é
uma recomendação (severidade warning), não uma regra de conformidade.

## Decisão

Os mappers **não geram** `text` (narrativa XHTML).

1. A narrativa serve para um humano ler o recurso sem entender a estrutura.
   Gerada automaticamente a partir dos mesmos campos, ela só repete o JSON
   e precisa ser mantida em sincronia com cada mudança de mapper.
2. Uma narrativa com `status=generated` mal feita é pior que nenhuma: quem lê
   o XHTML assume que ele reflete o recurso inteiro.
3. Quem precisa de visualização usa o explorador web (Fase 5) e a visão de
   mapeamento (`/api/mapping/{tipo}/{id}`), que mostram o recurso e a origem.

## Consequências

- O aviso aparece uma vez por recurso no `REPORT.md` e é o mais frequente.
- Se algum consumidor exigir narrativa, dá para gerá-la num único ponto (por
  exemplo, no router) a partir do recurso já mapeado, com
  `text.status = generated`, sem tocar nos mappers.
