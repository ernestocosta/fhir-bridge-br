# ADR 0008: Namespace dos identificadores e códigos locais

- Status: aceito
- Data: 2026-12-01

## Contexto

Prontuário, conselho profissional, número de prescrição, CBO e os códigos
internos do ERP (exames, tipos de sinal vital, produtos, vias) não têm system
oficial. Até a Fase 3 eles usavam `https://fhir-bridge-br.example.org/...`.

A primeira execução do HL7 FHIR Validator marcou **todas** essas URLs com
severidade `error`: *"Example URLs are not allowed in this context"*. Domínios
de exemplo (`example.org`, `example.com`, `example.net`) só são aceitos em
recursos de exemplo, não em dados que um servidor entrega.

## Decisão

`LOCAL_NS` passa a ser `https://ernestocosta.com/fhir-bridge-br`, um domínio
controlado pelo autor do projeto. Os systems locais ficam:

| Dado | System |
|---|---|
| Prontuário | `https://ernestocosta.com/fhir-bridge-br/sid/prontuario` |
| CRM/COREN | `https://ernestocosta.com/fhir-bridge-br/sid/conselho/{crm\|coren}/{uf}` |
| Prescrição | `https://ernestocosta.com/fhir-bridge-br/sid/prescricao` |
| CBO | `https://ernestocosta.com/fhir-bridge-br/CodeSystem/cbo` |
| Códigos do ERP | `https://ernestocosta.com/fhir-bridge-br/CodeSystem/erp-*` |

A constante continua centralizada em `app/mappers/common.py`; um teste de
regressão garante que nenhum mapper emita system em domínio de exemplo.

## Consequências

- Os systems são estáveis e pertencem a quem mantém o projeto. Publicar os
  CodeSystems locais nesse endereço fica como evolução (ver ADR 0010).
- Uma instalação real deve trocar `LOCAL_NS` pelo domínio da instituição,
  como faria com qualquer identificador local.
