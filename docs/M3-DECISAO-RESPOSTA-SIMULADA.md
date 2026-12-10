# M3 · Decisão de resposta simulada

**Revisão documental de 05/12/2026.** O M3 está concluído no laboratório. O encaminhamento permanece simulado e a aprovação humana foi mantida na revisão final. [Revisão técnica](M3-REVISAO-TECNICA.md)

**Data do registro** 24/11/2026 · **Estado** Evidência aceita pelo proprietário

## Decisão para o alerta fictício

O alerta `soar-lab-auth-001` registra seis falhas de autenticação em cinco minutos para a conta fictícia `conta-lab-01`, no host fictício `host-lab-01`. A regra atribui prioridade média para triagem humana. A resposta proposta é **simular o encaminhamento do caso para revisão de identidade**, registrando a justificativa no histórico local do laboratório. As falhas justificam investigar o contexto da conta. Uma eventual confirmação de incidente cabe à revisão humana. [Regra de classificação](M3-REGRA-CLASSIFICACAO-ALERTAS.md)

## Aprovação humana

O revisor entra **depois do registro da proposta e antes de gravar o resultado da simulação**. Ele confere o identificador do alerta, a justificativa, a conta e o host fictícios, o destino local e o modo `dry-run`. A decisão deve registrar o papel do revisor, horário, aprovação ou recusa e justificativa, vinculados à proposta revisada. Se a proposta mudar, volte ao estado **Aguardando aprovação**.

## Resultado simulado

| Etapa do exemplo | Registro esperado |
| --- | --- |
| Proposta registrada | Aguardando aprovação humana para simular o encaminhamento. |
| Revisor fictício aprova | Aprovação simulada registrada após conferir a justificativa e o escopo local. |
| Conclusão em `dry-run` | **Encaminhamento simulado registrado** no histórico local, vinculado a `alerta_origem_id: soar-lab-auth-001`. As alterações do exemplo se limitam ao registro do laboratório. |

Este é um exemplo de mesa. A aprovação fictícia demonstra o fluxo de decisão. O aceite do proprietário sobre esta evidência fica na seção abaixo. [Escopo e papéis do laboratório](https://github.com/raphaelguterres/incident-response-soar-lab/blob/ff11f9bb0704c67d3c6a365323f0145364e59f15/README.md)

## Quando interromper

- **Aprovação ausente** — pause em **Aguardando aprovação**.
- **Recusa do revisor** — encerre a proposta e registre o motivo.
- **Dados reais, alvo fora do laboratório, conector ativo, tentativa de saída externa ou efeito inesperado** — interrompa imediatamente, registre o motivo e revise o isolamento com o proprietário antes de retomar.

## Aceite

- [x] <!-- office-step: M3-4-1 --> Em 24/11/2026, o proprietário aceitou neste chat a decisão de resposta, o ponto de aprovação humana, o resultado fictício em dry-run e os critérios de interrupção como evidência deste passo do M3.
