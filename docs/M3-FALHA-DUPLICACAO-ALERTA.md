# M3 · Duplicação de alerta em resposta simulada

**Revisão documental de 05/12/2026.** A revisão final verificou um único encaminhamento simulado mesmo após duplicata e divergência. [Revisão técnica](M3-REVISAO-TECNICA.md)

**Data do registro** 24/11/2026 · **Estado** Cenário aceito pelo proprietário

## Cenário de falha

O alerta fictício `soar-lab-auth-001` é entregue duas vezes com conteúdo idêntico. A primeira entrega já gerou o caso fictício `caso-lab-001`. O encaminhamento para revisão de identidade foi registrado em `dry-run`, após a aprovação humana fictícia do exemplo. A segunda entrega chega depois dessa conclusão. [Identificador do alerta](M3-CAMPO-REGISTRO-INCIDENTE.md) · [Decisão de resposta simulada](M3-DECISAO-RESPOSTA-SIMULADA.md)

## Decisão esperada

Ao receber novamente o mesmo alerta da fixture, localize o caso pelo `alerta_origem_id`. Preserve o caso e o encaminhamento já registrados e acrescente à auditoria uma ocorrência de **duplicata ignorada**, vinculada ao caso original. Se o identificador coincidir e o conteúdo mudar, registre a divergência e pause para revisão humana antes de tratar a entrada como duplicata.

## Resultado esperado na auditoria

| Ordem | Evento esperado | Referência e decisão |
| --- | --- | --- |
| 1 | Alerta processado | `soar-lab-auth-001` vinculado ao novo `caso-lab-001`. |
| 2 | Aprovação humana fictícia registrada | Aprovação da proposta de encaminhamento para o `caso-lab-001`. |
| 3 | Encaminhamento simulado registrado | Um resultado em `dry-run` para o `caso-lab-001`. |
| 4 | Duplicata ignorada | Segunda entrega de `soar-lab-auth-001`, conteúdo idêntico, vinculada ao mesmo `caso-lab-001`. |

**Critério de verificação.** Antes e depois da segunda entrega, as contagens esperadas são **um caso, uma aprovação e um encaminhamento simulado**. A auditoria deve ganhar somente o registro da duplicata. O revisor compara o identificador do alerta, o identificador do caso, a ordem dos eventos e as contagens.

Esta evidência é um cenário de mesa para o laboratório isolado. A tabela descreve o que a implementação futura deve registrar. [Escopo do laboratório](https://github.com/raphaelguterres/incident-response-soar-lab/blob/ff11f9bb0704c67d3c6a365323f0145364e59f15/README.md)

## Aceite

- [x] <!-- office-step: M3-5-1 --> Em 24/11/2026, o proprietário aceitou neste chat o cenário fictício de duplicação, a decisão de preservar o caso original e os resultados esperados na auditoria como evidência deste passo do M3.
