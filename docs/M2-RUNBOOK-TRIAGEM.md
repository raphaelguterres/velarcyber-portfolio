# M2 · Triagem de um envio recusado no formulário da VELAR

**Revisão documental de 05/12/2026.** A evidência do bloqueio na borda segue no reteste isolado. Para consultas operacionais, o Grafana acompanha `429` em produção. [Piloto de telemetria](../infra/grafana-telemetry-pilot/README.md)

**Data do registro** 24/11/2026 · **Estado** Etapa aceita pelo proprietário

## Entrada

Um relato de envio recusado no formulário de avaliação em um ensaio que previa bloqueio no Worker de homologação, acompanhado de ambiente, data e horário, rota, status HTTP e identificador sanitizado da ocorrência. Registre o resultado esperado e o impacto observado no atendimento. Use apenas os metadados necessários à revisão, como respostas HTTP e contagens agregadas.

## Decisão esperada

1. **Confirmar o escopo.** Identifique o ambiente e a revisão da aplicação. Se estiver fora do escopo autorizado ou o ambiente for incerto, encaminhe o relato ao responsável para delimitação antes de enviar novas requisições. [Limites aceitos da validação](M2-LIMITES-VALIDACAO.md)
2. **Classificar o resultado.**

   | Evidência disponível | Decisão |
   | --- | --- |
   | O `429` foi atribuído à camada esperada, a requisição recusada ficou ausente da API e do SQLite, e um envio válido já observado voltou a passar após a janela. | Registrar **controle esperado** e encerrar a triagem do relato com a evidência vinculada. |
   | O envio recusado chegou à API ou foi gravado, ou o envio válido continuou falhando após a janela esperada. | Registrar **desvio confirmado** e encaminhar à área de Aplicações com o impacto observado e as contagens antes e depois. |
   | A camada de origem da resposta ou o efeito na gravação continua incerto. | Registrar **evidência insuficiente** e indicar qual registro falta antes de concluir. |

Se um `429` ocorrer em uma nova sessão de validação, aplique a parada definida no escopo e revise a evidência disponível. Os resultados de retomada abaixo vêm do ensaio histórico.

## Evidência que permite revisar a decisão

Anexe a referência da ocorrência ou do ensaio e registre o ambiente, o horário ou a data disponível, a camada que respondeu, o status HTTP, as contagens de chamadas à API e de linhas no SQLite antes e depois e a decisão com sua justificativa. Para revisar a classificação, confronte a resposta do Worker com a auditoria, o registro de chamadas da API e as contagens do SQLite.

**Aplicação ao ensaio de 24/11/2026.** No Worker temporário de homologação, o envio limitado apareceu na auditoria e recebeu `429`. Antes e depois da recusa, havia duas chamadas à API e duas linhas no SQLite. A requisição recusada ficou ausente nesses dois registros. Após a janela, um novo envio retornou `201` e elevou ambas as contagens para três. **Decisão registrada — controle esperado.** O bloqueio ocorreu no Worker e o formulário voltou a aceitar envios válidos. [Evidência de regressão aceita](M2-CICLO-CORRECAO-AVALIACAO.md#conferência-da-evidência-de-regressão)

## Aceite

- [x] <!-- office-step: M2-5-1 --> Em 24/11/2026, o proprietário aceitou neste chat a etapa de triagem, com a entrada, a decisão esperada e a evidência usada para revisar a classificação do caso de homologação.
