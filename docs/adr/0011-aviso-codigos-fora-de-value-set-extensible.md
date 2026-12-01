# ADR 0011: Aviso de códigos fora de value sets extensible aceito

- Status: aceito
- Data: 2026-12-01

## Contexto

O validador emite:

> None of the codings provided are in the value set '<VS>', and a coding SHALL
> come from this value set unless it has no suitable code

em três situações, todas com binding **extensible**:

| Recurso | Elemento | Código emitido | Value set |
|---|---|---|---|
| Patient | `contact.relationship` | v3-RoleCode `MTH` (mãe) | `patient-contactrelationship` (v2-0131) |
| Practitioner | `identifier.type` (COREN) | v2-0203 `RN` | `identifier-type` |
| Patient sem perfil BR Core | `identifier.type` (CNS) | v2-0203 `HC` | `identifier-type` |

Binding extensible permite outro código quando o value set não tem um
adequado.

## Decisão

Manter os códigos.

1. **Mãe**: o `patient-contactrelationship` (tabela v2-0131) só tem papéis
   de contato (`N` parente, `C` contato de emergência, `E` empregador...).
   Nenhum diz "mãe". `NM_MAE` no ERP é filiação, não contato de emergência;
   trocar por `N` perderia a informação. `MTH` é o código preciso.
2. **COREN**: `RN` (Registered Nurse Number) é o tipo exato na tabela
   v2-0203; o subconjunto `identifier-type` do R4 só traz tipos genéricos
   (`MD`, `MR`, `TAX`...). O CRM usa `MD`, que está no value set.
3. **CNS**: `HC` é o código que a própria fatia `identifier:cns` do BR Core
   fixa. Para os poucos Patient que saem sem o perfil BR Core (ADR 0007),
   o `HC` cai no binding genérico do R4 base e gera o aviso. Usar outro
   código só nesses casos tornaria o mesmo identificador inconsistente.

## Consequências

- O aviso documenta escolhas deliberadas por precisão; nenhum consumidor
  perde informação.
- Se um consumidor exigir códigos do value set, dá para acrescentar um
  segundo coding (ex.: v2-0131 `N` ao lado de `MTH`) sem remover o preciso.
