# Microsoft Sentinel · Plano do piloto de produção

**Decisão em 08/12/2026.** O piloto está planejado e o envio fica condicionado à confirmação de uma assinatura comercial autorizada da VELAR, do workspace dedicado e do custo efetivo. A consulta somente leitura encontrou um diretório, uma assinatura habilitada (`Azure for Students`) e um workspace de Log Analytics (`law-velar-sentinel-lab`, Brazil South). Esse workspace está reservado ao laboratório educacional. A conta consultada não mostrou uma assinatura comercial nem um workspace de produção aprovado. Nenhum recurso de produção foi criado e nenhum log da VPS foi enviado. [Oferta Azure for Students](https://azure.microsoft.com/en-us/free/students/) · [Evidência da rajada no laboratório](SESSAO-2026-12-08.md#rajada-sintética-persistida-no-sentinel)

## Volume medido na origem

A VPS contou localmente, nas unidades `ssh.service` e `sshd.service`, as mensagens `Accepted` e `Failed` dos métodos que o sanitizador reconhece. A consulta retornou somente contagens. O volume abaixo exclui outras mensagens de SSH, incluindo eventos que o filtro não exportaria.

| Janela em UTC | Sucessos | Falhas | Observação |
| --- | ---: | ---: | --- |
| 01/12 a 07/12, sete dias completos | 101 | 0 | 14,4 por dia em média e pico de 48 em um dia. |
| 08/11 a 07/12, janela consultada | 3.587 | 58 | Primeiro registro SSH disponível em 11/11. São 27 dias de calendário cobertos, cerca de 135 eventos por dia nessas datas, com pico de 1.351. |
| Após o fechamento do SSH público em 08/12, cerca de 1h22 de amostra | 9 | 0 | Amostra curta para verificar o filtro; não serve de base mensal. |

No laboratório, a regra agendada contou três falhas distintas em quatro linhas sintéticas persistidas. Essa evidência valida deduplicação e disparo naquele ambiente. O piloto medirá separadamente os bytes faturáveis do fluxo real.

## Custo estimado

O catálogo público consultado em 08/12 retornou **R$ 50,4816 por GB** para `Sentinel / Pay-as-you-go Analysis` em Brazil South. O modelo usa o medidor combinado do plano Analytics simplificado, 31 dias, um heartbeat por minuto (1.440 por dia), **1.024 bytes faturáveis por registro como margem de planejamento** e 1 GB decimal. O heartbeat sintético do laboratório mediu 132 bytes faturáveis. O volume de produção pode variar. A base de **R$ 45,15/mês** da VPS vem do registro operacional de dezembro e deve ser conferida na fatura. [Catálogo público em BRL](https://prices.azure.com/api/retail/prices?currencyCode=BRL&%24filter=armRegionName%20eq%20%27brazilsouth%27%20and%20meterName%20eq%20%27Pay-as-you-go%20Analysis%27) · [Medidores e dimensão faturável do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/billing)

| Cenário de 31 dias | GB estimados | Azure, ingestão e análise | Total com a VPS |
| --- | ---: | ---: | ---: |
| Média dos sete dias + heartbeat | 0,0462 | R$ 2,33 | R$ 47,48 |
| Média dos 27 dias cobertos + heartbeat | 0,0500 | R$ 2,52 | R$ 47,67 |
| Maior dia observado repetido diariamente + heartbeat | 0,0886 | R$ 4,47 | R$ 49,62 |
| Limite proposto de 2.000 registros/dia, incluindo heartbeat e tentativas de envio | 0,0635 | R$ 3,20 | R$ 48,35 |

No piloto de 14 dias, a projeção proporcional é de **R$ 1,05** para a média recente e **R$ 1,45** no limite proposto. São estimativas de consumo, sem impostos, eventual câmbio da fatura, retenção adicional ou cobranças de outros recursos. O cálculo não usa avaliação gratuita. O teto combinado registrado é **R$ 50/mês**, com **R$ 4,85** de margem para Azure pela referência atual da VPS.

A proposta de limite de 2.000 registros/dia é uma proteção no exportador, a implementar e testar antes do piloto. O contador precisa persistir após reinício, considerar reenvios e sinalizar bloqueios pelo Zabbix. Reserve capacidade para o heartbeat e priorize falhas de autenticação diante de pressão. Ajuste o limite com o tamanho faturável observado. Configure alertas de orçamento e considere um limite diário do workspace como proteção complementar. Orçamento é notificação, e o limite diário do Azure pode exceder o volume configurado. [Orçamentos do Azure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets) · [Limite diário do Log Analytics](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/daily-cap)

## Liberação e execução

1. **Confirmar conta e custo.** Identificar a assinatura que a VELAR autoriza para cobrança, o responsável pelo aceite e o preço efetivo em Brazil South, incluindo impostos e retenção. Aprovar a projeção dentro do teto antes de construir o ambiente. Selecionar o plano Analytics por consumo e a retenção mínima que atenda à política da VELAR dentro da franquia aplicável.
2. **Preparar um workspace dedicado.** Criar tabela, DCR direta e identidade exclusivas do piloto comercial. Conceder à identidade de ingestão apenas `Monitoring Metrics Publisher` na DCR. A transformação e as regras devem filtrar `Environment = vps-pilot`, com testes separados do filtro `homologation` do laboratório. Permitir horário UTC, `Job`, `Environment`, `Event` e `EventId` opaco. IP, usuário, texto bruto, cursor e chave HMAC ficam na VPS. [Ingestão via DCR](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview)
3. **Validar antes de coletar continuamente.** Depois da autorização, testar primeiro com dados sintéticos no destino comercial. Conferir esquema, identidade, limitação de envio e desligamento. Em janela acordada, enviar um evento real de login autorizado e um heartbeat sanitizado. Conferir `_BilledSize`, atraso, campos, deduplicação e ausência de dados brutos. Recalcular o custo com as amostras e registrar a decisão antes de iniciar os 14 dias. A rajada e a perda de sinal podem ser simuladas com dados sintéticos.
4. **Acompanhar e encerrar.** Conferir diariamente volume, erros, projeção e recebimento de heartbeats. Pausar o exportador se a projeção combinada ultrapassar R$ 50, se houver dado fora do esquema ou se o destino mudar. Para desfazer o piloto, parar o exportador, desativar as regras dedicadas, revogar a permissão da DCR e confirmar que a ingestão cessou. O Zabbix segue como fonte de disponibilidade da VPS.
