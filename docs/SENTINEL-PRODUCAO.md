# VELAR · Detecção de SSH em produção com Microsoft Sentinel

**Estado em 08/12/2026.** O workspace isolado passou no teste interativo e persistiu um heartbeat sintético pelo stream versionado. A validação do alerta agendado e o piloto de eventos reais da VPS continuam em aberto. A operação de produção depende de um workspace próprio aprovado. [Evidência do laboratório](ROADMAP-HISTORICO.md#sentinel-em-0812)

~~~mermaid
flowchart LR
    A["Heartbeat sintético"] --> B["API Azure Monitor e DCR"]
    B --> C["Log Analytics: linha confirmada"]
    C --> D["Microsoft Sentinel: disparo em validação"]
~~~

## Escopo e decisão técnica

O site roda na VPS e recebe tráfego pela Cloudflare. O Zabbix monitora disponibilidade, serviços e recência dos backups. O Azure Monitor recebe os eventos sanitizados numa tabela do Log Analytics. O Sentinel usa KQL para detectar falhas de autenticação SSH e interrupção da coleta. A métrica `429` do formulário tem sua própria decisão de transição. [Telemetria do formulário](DECISAO-TELEMETRIA-GRAFANA.md)

A opção inicial usa o contrato do filtro de SSH validado no piloto e a Logs Ingestion API. O `loki.write` do piloto é um destino Loki. O exportador para o Sentinel recebe os eventos sanitizados por NDJSON e envia lotes no formato da API. A ligação desse exportador à fonte da VPS e seu destino Azure ficam para a validação em ambiente autorizado. Use uma DCR dedicada com endpoint de ingestão direto e HTTPS de saída da VPS. [Filtro do piloto](../infra/grafana-telemetry-pilot/ssh-journal.alloy) · [Exportador e ensaio local](../infra/grafana-telemetry-pilot/siem/README.md#exportador-de-eventos-ssh) · [Pré-requisitos do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/prerequisites)

| Campo permitido | Uso |
| --- | --- |
| `TimeGenerated` | Horário UTC de origem, inclusive em reenvios. |
| `Job` | Identificador fixo do fluxo SSH. |
| `Environment` | Ambiente explícito do destino. |
| `Event` | Falha, sucesso de autenticação ou sinal de atividade do coletor. |
| `EventId` | Identificador opaco de origem no stream versionado. Preservado no reenvio. |

O sanitizador retira IP, usuário e mensagem bruta antes de qualquer envio. A investigação autorizada pode recorrer aos registros na origem. O preparador do payload confere os campos do stream escolhido, rejeita o lote se houver dado extra ou ambiente misturado e limita seu tamanho. No stream versionado, o lote transporta `EventId` e a transformação da DCR preserva o campo. Use workspace, DCR e identidade distintos para teste e produção. Dê à identidade de envio apenas `Monitoring Metrics Publisher` na DCR correspondente. [Ensaio do contrato versionado](../infra/grafana-telemetry-pilot/siem/README.md#eventid-estável-da-origem-ao-esquema) · [Papéis do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/roles) · [Ingestão no Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview)

A suíte local passou em **44 testes** nesse ponto em 07/12/2026. O ensaio integrado preservou o ID desde a origem até a transformação da DCR e verificou o reenvio idêntico após `429` e a deduplicação no KQL. Em 08/12 o workspace isolado confirmou o mesmo contrato de campos para um heartbeat sintético. A validação nativa de rajada, atraso e reenvio permanece aberta. [Matriz do ensaio HTTP](../infra/grafana-telemetry-pilot/siem/README.md#exportador-de-eventos-ssh) · [Ensaio integrado](../infra/grafana-telemetry-pilot/siem/README.md#eventid-estável-da-origem-ao-esquema)

```powershell
python -B -m unittest discover -s infra/grafana-telemetry-pilot/siem -v
```

## Aceite antes da operação contínua

| Etapa | Como comprovar |
| --- | --- |
| Conta e custo | Confirmar assinatura, região, retenção e estimativa mensal para o volume medido. Usar o teto já acordado de R$ 50/mês incluindo a VPS. O trial é temporário e o orçamento do Azure notifica consumo. Confirmar o valor após o trial antes de ativar o fluxo contínuo. |
| Sentinel isolado | Repetir os sete cenários de estado e os oito de avaliação agendada no workspace de teste. Registrar disparo, recuperação da condição e perda de sinal em regras distintas. Conferir ingestão tardia, rajada na fronteira da janela, contagem após reenvio e histórico de execução. |
| Ingestão real | Em janela acordada, comprovar um login autorizado e sinais de atividade na tabela de produção. Conferir o contrato de campos, a primeira e a última amostra, o atraso entre origem e avaliação e o volume diário. Usar homologação para induzir falhas. |
| Operação | Registrar o responsável, o canal de avisos e a rotina de triagem. A ausência do sinal pode vir do SSH, do coletor ou do transporte. Erro do avaliador exige checagem da regra. Confirmar o retorno ao normal antes de fechar o incidente. |
| Reversão | Pausar as regras dedicadas à integração e parar seu exportador. Confirmar que a ingestão desse fluxo cessou e que a VPS e os backups seguem observáveis pelo Zabbix. Revogar a permissão da identidade dedicada se o piloto for encerrado. |

O limiar inicial é de três falhas em cinco minutos. A consulta candidata passou localmente na virada da janela, com chegada atrasada por até dez minutos e reenvio do mesmo ID. No Sentinel isolado, valide primeiro a ingestão pelo stream versionado. Confirme relógio, horário de ingestão e atraso do agendador com cadência de cinco minutos e consulta dos últimos 30 minutos. Preserve a janela de correlação de cinco minutos e meça o tempo até o primeiro alerta. [Consulta candidata](../infra/grafana-telemetry-pilot/siem/ssh-scheduled-burst.kql) · [Regras agendadas](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview) · [Atraso de ingestão](https://learn.microsoft.com/en-us/azure/sentinel/ingestion-delay)

A rotina de passagem de operação permanece no [runbook de SSH](RUNBOOK-DETECCAO-SSH.md). Antes do aceite, entregue a configuração sem segredos, os resultados dos testes, o acesso autorizado ao workspace e o procedimento de reversão. [Preços e trial do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/billing) · [Alertas de orçamento do Azure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)

## Orçamento e primeiro evento real

Em 06/12/2026, a referência registrada da VPS era de **R$ 45,15/mês**, com folga de **R$ 4,85** dentro do teto. O catálogo público do Azure retornou **R$ 50,4816/GB** para ingestão e análise do Sentinel no Brasil Sul. Com uma hipótese de 1 KiB faturável por registro, um sinal por minuto durante 31 dias custaria **R$ 2,31**, total de **R$ 47,46** com a VPS antes de impostos e outros medidores. O volume de falhas e sucessos de SSH ainda precisa ser medido. [Referência da VPS](DECISAO-TELEMETRIA-GRAFANA.md#custo-e-limites-considerados-em-0212) · [Tarifa de catálogo](https://prices.azure.com/api/retail/prices?currencyCode=BRL&%24filter=meterName%20eq%20%27Pay-as-you-go%20Analysis%27%20and%20armRegionName%20eq%20%27brazilsouth%27)

Em 08/12, a assinatura **Azure for Students** apareceu como ativa. O workspace isolado ficou em Brazil South, com avaliação do Sentinel até 08/01/2027 às 23h59min59s UTC. O heartbeat sintético teve `_BilledSize` de 132 bytes e o painel exibiu R$ 0,00 ao final. A estimativa acima continua sujeita ao volume real, à retenção e aos demais medidores de produção. [Ponto de retomada](ROADMAP-HISTORICO.md#sentinel-em-0812) · [Oferta estudantil](https://azure.microsoft.com/pt-br/free/students/) · [Avaliação do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/billing#free-trial)

O benefício estudantil tem finalidade educacional. Para a operação comercial da VELAR, falta uma assinatura com faturamento autorizado. O Azure Plan de um parceiro pode usar faturamento em reais, sujeito à forma de pagamento e ao preço mínimos oferecidos pelo parceiro. [Finalidade educacional](https://learn.microsoft.com/pt-br/azure/education-hub/faq) · [Aquisição por parceiro](https://azure.microsoft.com/pt-br/pricing/purchase-options)

No primeiro teste, use um workspace dedicado em Analytics e limite o envio a um evento autorizado de autenticação SSH bem-sucedida. No benefício estudantil, a fonte deve ser um ambiente educacional isolado. Em uma assinatura própria da VELAR, use `Environment = vps-pilot` para o piloto da VPS. Preserve o horário UTC do evento, confira a chegada na tabela e registre `_BilledSize` para refazer a projeção com o tamanho medido. O teste comprova ingestão e esquema. [Tamanho faturável no Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/cost-logs)

Para conferir a chegada, execute no workspace do piloto e compare o horário com o registro da origem.

```kusto
VelarSshSanitized_CL
| where TimeGenerated between (ago(30m) .. now())
| where Job == "velar-ssh-journal" and Environment == "vps-pilot"
| where Event == "ssh_auth_success"
| project TimeGenerated, IngestedAt = ingestion_time(), Event, _BilledSize, _IsBillable
| order by TimeGenerated desc
```

Antes da coleta contínua, compare a projeção usando tamanho faturável, volume real, reenvios, impostos e retenção. A modalidade paga gera alertas de orçamento, e a cota diária de ingestão pode ultrapassar o limite antes de parar a coleta. Para limitar o volume, dedique a tabela a uma só fonte e aplique um limite persistente de envios antes da ingestão. [Limite de gastos](https://learn.microsoft.com/en-us/azure/billing/billing-spending-limit) · [Limite diário](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/daily-cap)
