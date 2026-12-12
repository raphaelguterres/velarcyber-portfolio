# VELAR · Detecção de SSH em produção com Microsoft Sentinel

**Decisão em 11/12/2026.** O Microsoft Sentinel fica restrito ao laboratório educacional (`law-velar-sentinel-lab`, Azure for Students) e não assume a detecção de segurança em produção. O Wazuh é o responsável ao vivo pelos eventos de segurança e detecções da VPS. O Zabbix segue com disponibilidade, saúde da VPS e backups. A central Wazuh independente do PC continua em aberto no SEC-06. Este documento fica como registro do laboratório. [Plano da central Wazuh](CONTINUOUS-MONITORING.md)

**Coletor desligado em 11/12/2026.** Em 11/12 às 17h04 de Brasília, o `velar-sentinel-vps.timer` foi desabilitado e parado na VPS. A checagem seguinte retornou `disabled` e `inactive` para o timer, e `active` para `docker`, `fail2ban` e `wazuh-agent`. A VPS deixou de enviar eventos ao workspace. A unidade em execução era a versão de cinco minutos instalada em 09/12. A versão de um minuto com sudo, Fail2ban e HTTP (`77cd397`) não chegou a ser implantada. A configuração em `/etc/velar-sentinel/`, o estado da cota e as unidades continuam na VPS. Para religar, use `systemctl enable --now velar-sentinel-vps.timer`. No mesmo dia, a atribuição `Monitoring Metrics Publisher` do `velar-sentinel-vps-collector` no escopo da DCR `dcr-velar-sentinel-vps-pilot` foi removida no portal. A aba de atribuições passou a mostrar só o Proprietário herdado da assinatura. O certificado do aplicativo continua válido até 08/01/2027 e fica sem permissão de escrita. Para religar, recrie a atribuição na DCR antes de habilitar o timer.

**Estado em 09/12/2026.** O workspace isolado confirmou alertas agendados com eventos sintéticos. A coleta contínua da VPS do operador ficou ativa no piloto educacional do Azure for Students, com dois logins SSH reais e dois heartbeats agendados confirmados no Sentinel. O teste de reenvio na mesma regra e o uso comercial seguem em aberto. [Evidência do piloto](ROADMAP-PTBR.md#pendências-do-escritório)

![Fluxo planejado da VPS da VELAR ao Microsoft Sentinel e etapas de ativação](../infra/grafana-telemetry-pilot/siem/sentinel-arquitetura-producao.png)

*Proposta anterior à ativação do piloto educacional em 09/12/2026.*

## Escopo e decisão técnica

O site roda na VPS e recebe tráfego pela Cloudflare. O Zabbix monitora disponibilidade, serviços e recência dos backups. O Azure Monitor recebe os eventos sanitizados numa tabela do Log Analytics. O Sentinel usa KQL para detectar falhas de autenticação SSH e interrupção da coleta. A métrica `429` do formulário tem sua própria decisão de transição. [Telemetria do formulário](DECISAO-TELEMETRIA-GRAFANA.md)

A integração com o Sentinel usa o contrato do filtro de SSH validado no piloto e a Logs Ingestion API. O exportador recebe os eventos sanitizados por NDJSON e envia lotes no formato da API. O primeiro par real confirmou a ligação do journal da VPS com o workspace educacional. O envio usa uma DCR dedicada com endpoint de ingestão direto e HTTPS de saída da VPS. [Filtro do piloto](https://github.com/raphaelguterres/velarcyber-website/blob/77cd39720473d3f3650c2aeeaf2a110a5f71d803/infra/grafana-telemetry-pilot/ssh-journal.alloy) · [Exportador e ensaio local](../infra/grafana-telemetry-pilot/siem/README.md#exportador-de-eventos-ssh) · [Pré-requisitos do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/prerequisites)

| Campo permitido | Uso |
| --- | --- |
| `TimeGenerated` | Horário UTC de origem, inclusive em reenvios. |
| `Job` | Identificador fixo do fluxo SSH. |
| `Environment` | Ambiente explícito do destino. |
| `Event` | Falha, sucesso de autenticação ou sinal de atividade do coletor. |
| `EventId` | Identificador opaco de origem no stream versionado. Preservado no reenvio. |

O sanitizador retira IP, usuário e mensagem bruta antes de qualquer envio. A investigação autorizada pode recorrer aos registros na origem. O preparador do payload confere os campos do stream escolhido, rejeita o lote se houver dado extra ou ambiente misturado e limita seu tamanho. No stream versionado, o lote transporta `EventId` e a transformação da DCR preserva o campo. Use workspace, DCR e identidade distintos para teste e produção. Dê à identidade de envio apenas `Monitoring Metrics Publisher` na DCR correspondente. [Ensaio do contrato versionado](../infra/grafana-telemetry-pilot/siem/README.md#eventid-estável-da-origem-ao-esquema) · [Papéis do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/roles) · [Ingestão no Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview)

A suíte local passou em **44 testes** nesse ponto em 07/12/2026. O ensaio integrado preservou o ID desde a origem até a transformação da DCR e verificou o reenvio idêntico após `429` e a deduplicação no KQL. Em 08/12 o workspace isolado confirmou o contrato de campos para um heartbeat sintético. Em 09/12, a consulta ao histórico confirmou alertas agendados para a rajada persistida e para o reenvio em regra separada. Os cenários de ingestão atrasada e de reenvio na mesma regra ainda exigem aceite nativo. [Ensaio integrado](../infra/grafana-telemetry-pilot/siem/README.md#eventid-estável-da-origem-ao-esquema) · [Resultados no Azure](ROADMAP-PTBR.md#pendências-do-escritório)

```powershell
python -B -m unittest discover -s infra/grafana-telemetry-pilot/siem -v
```

## Aceite antes da operação contínua

Os critérios abaixo se aplicam à operação comercial. A coleta contínua no Azure for Students foi validada no piloto educacional com a VPS do operador. [Evidência da coleta contínua](#coleta-contínua-da-vps)

| Etapa | Como comprovar |
| --- | --- |
| Conta e custo | Confirmar a assinatura comercial, a região, a retenção e os medidores aplicáveis. O teto acordado é de R$ 70/mês, incluindo R$ 65/mês previstos para a VPS. Conferir a estimativa pós-trial antes de ativar o fluxo contínuo, pois o orçamento do Azure notifica consumo. |
| Sentinel isolado | Repetir os sete cenários de estado e os oito de avaliação agendada no workspace de teste. Registrar disparo, recuperação da condição e perda de sinal em regras distintas. Conferir ingestão tardia, rajada na fronteira da janela, contagem após reenvio e histórico de execução. |
| Ingestão real | Em janela acordada, comprovar um login autorizado e sinais de atividade na tabela de produção. Conferir o contrato de campos, a primeira e a última amostra, o atraso entre origem e avaliação e o volume diário. Usar homologação para induzir falhas. |
| Operação | Registrar o responsável, o canal de avisos e a rotina de triagem. A ausência do sinal pode vir do SSH, do coletor ou do transporte. Erro do avaliador exige checagem da regra. Confirmar o retorno ao normal antes de fechar o incidente. |
| Reversão | Pausar as regras dedicadas à integração e parar seu exportador. Confirmar que a ingestão desse fluxo cessou e que a VPS e os backups seguem observáveis pelo Zabbix. Revogar a permissão da identidade dedicada se o piloto for encerrado. |

O limiar inicial é de três falhas em cinco minutos. A consulta candidata passou localmente na virada da janela, com chegada atrasada por até dez minutos e reenvio do mesmo ID. No Sentinel isolado, valide primeiro a ingestão pelo stream versionado. Confirme relógio, horário de ingestão e atraso do agendador com cadência de cinco minutos e consulta dos últimos 30 minutos. Preserve a janela de correlação de cinco minutos e meça o tempo até o primeiro alerta. [Consulta candidata](../infra/grafana-telemetry-pilot/siem/ssh-scheduled-burst.kql) · [Regras agendadas](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview) · [Atraso de ingestão](https://learn.microsoft.com/en-us/azure/sentinel/ingestion-delay)

A rotina de passagem de operação permanece no [runbook de SSH](RUNBOOK-DETECCAO-SSH.md). Antes do aceite, entregue a configuração sem segredos, os resultados dos testes, o acesso autorizado ao workspace e o procedimento de reversão. [Preços e trial do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/billing) · [Alertas de orçamento do Azure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)

## Orçamento e primeiro evento real

Em 08/12/2026, a leitura agregada de `ssh.service` e `sshd.service` cobriu **1 a 7 de dezembro completos em UTC**. O journal somou **12.241 registros** e **12.937.111 bytes** em JSON. O filtro do sanitizador reconheceu **101 autenticações bem-sucedidas** e **zero falhas no formato reconhecido**. Os demais registros ficam fora desta estimativa de ingestão. A medição ocorreu na VPS, sem transferência de logs brutos ou gravação no Azure. [Filtro de origem](../infra/grafana-telemetry-pilot/siem/sanitize_ssh_journal.py)

| Item | Base da estimativa mensal |
| --- | --- |
| VPS | **R$ 65,00** de mensalidade futura informada pelo operador. A fatura conferida ainda trazia **R$ 45,15** com desconto. |
| Eventos SSH | **448** registros, ao extrapolar 101 registros de sete para 31 dias e arredondar para cima. |
| Sinal do coletor | **44.640** registros, com um sinal por minuto em 31 dias. |
| Ingestão e análise | **46,17 MB** com 1 KiB faturável por registro. A **R$ 50,4816/GB** no Brasil Sul, a projeção é de **R$ 2,33**. [Tarifa de catálogo](https://prices.azure.com/api/retail/prices?currencyCode=BRL&%24filter=meterName%20eq%20%27Pay-as-you-go%20Analysis%27%20and%20armRegionName%20eq%20%27brazilsouth%27) |
| Total projetado | **R$ 67,33**, com **R$ 2,67** de margem no teto de **R$ 70,00**, antes de impostos e outros medidores. |

A estimativa de 06/12 usava o valor anterior da VPS e ainda aguardava a medição de SSH. [Estimativa histórica](../infra/grafana-telemetry-pilot/siem/sentinel-orcamento-2026-12-06.png)

Em 08/12, a assinatura **Azure for Students** apareceu como ativa. O workspace isolado ficou em Brazil South, com avaliação do Sentinel até 08/01/2027 às 23h59min59s UTC. O heartbeat sintético teve `_BilledSize` de 132 bytes e o painel exibiu R$ 0,00 ao final. A estimativa acima continua sujeita ao volume real, à retenção e aos demais medidores de produção. [Ponto de retomada](ROADMAP-HISTORICO.md#sentinel-em-0812) · [Oferta estudantil](https://azure.microsoft.com/pt-br/free/students/) · [Avaliação do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/billing#free-trial)

O benefício estudantil tem finalidade educacional. Para a operação comercial da VELAR, falta uma assinatura com faturamento autorizado. Em 08/12, a Microsoft confirmou o recebimento do chamado sobre o erro na adesão Pay-As-You-Go. O chamado solicita uma assinatura comercial separada e aguarda orientação de um atendente. [Finalidade educacional](https://learn.microsoft.com/pt-br/azure/education-hub/faq) · [Suporte de assinatura](https://learn.microsoft.com/pt-br/azure/azure-portal/supportability/how-to-create-azure-support-request)

No primeiro teste comercial, use um workspace dedicado em Analytics com a [DCR do piloto da VPS](../infra/grafana-telemetry-pilot/siem/sentinel-dcr-vps-pilot.template.json). Preencha a região e o ID do workspace comercial antes de provisionar. A transformação aceita `Environment = vps-pilot` com IDs opacos no formato `j1_` e preserva o stream V2 e os cinco campos da tabela. Mantenha as regras agendadas desabilitadas durante o teste de ingestão.

Selecione na VPS somente o registro de um login SSH autorizado e um sinal real da unidade do coletor. Passe os dois pelo sanitizador e valide o NDJSON antes de usar a credencial. O modo `--pilot-pair` exige exatamente um evento de cada tipo com IDs estáveis distintos. Use o mesmo modo no exportador com `--pilot-approval-file` para o destino e a janela autorizados, `--attempts 1`, `--daily-event-limit 2` e um banco de cota persistente dedicado ao ensaio. [Arquivo de autorização](PILOTO-SENTINEL-PRODUCAO.md#preparação-técnica-e-trava-de-envio) Confira no Log Analytics os dois `EventId`, os horários UTC de origem, o atraso e o `_BilledSize` de cada evento. Use o tamanho medido para refazer a projeção antes da coleta contínua. [Tamanho faturável no Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/cost-logs)

```bash
python3 infra/grafana-telemetry-pilot/siem/prepare_sentinel_payload.py \
  --environment vps-pilot --stable-event-id --pilot-pair --validate-only < piloto.ndjson
```

Para conferir a chegada, execute no workspace do piloto e compare o horário com o registro da origem.

```kusto
VelarSshSanitized_CL
| where TimeGenerated between (ago(30m) .. now())
| where Job == "velar-ssh-journal" and Environment == "vps-pilot"
| where Event in ("ssh_auth_success", "collector_heartbeat")
| project TimeGenerated, IngestedAt = ingestion_time(), Event, EventId, _BilledSize, _IsBillable
| order by TimeGenerated desc
```

Antes da coleta contínua, compare a projeção usando tamanho faturável, volume real, reenvios, impostos e retenção. A modalidade paga gera alertas de orçamento, e a cota diária de ingestão pode ultrapassar o limite antes de parar a coleta. Para limitar o volume, dedique a tabela a uma só fonte e aplique um limite persistente de envios antes da ingestão. [Limite de gastos](https://learn.microsoft.com/en-us/azure/billing/billing-spending-limit) · [Limite diário](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/daily-cap)

## Coleta contínua da VPS

Em 09/12, a comparação de SHA-256 confirmou os sete arquivos do coletor e das unidades na VPS. A verificação das unidades pelo systemd passou. O timer foi habilitado às 18h24min41s de Brasília. O piloto educacional usa o workspace `law-velar-sentinel-lab` e a DCR exclusiva `dcr-velar-sentinel-vps-pilot`. O Azure confirmou a função `Monitoring Metrics Publisher` para o aplicativo `velar-sentinel-vps-collector` no escopo dessa DCR. A chave privada e a chave usada para gerar IDs opacos ficam sob acesso de root na VPS. O certificado vence em **08/01/2027 às 18h21min28s de Brasília**. Antes de renovar, confira a fatura do período e o limite de R$ 70. Valide o envio com o certificado novo e depois retire o antigo. [Credenciais por certificado](https://learn.microsoft.com/en-us/entra/identity-platform/certificate-credentials)

O timer emite um heartbeat a cada cinco minutos e lê apenas os eventos elegíveis do SSH e do heartbeat no journal da própria VPS. A leitura inicial partiu do fim do journal em 09/12 às 18h22min32s. A cota persistente por dia UTC contabiliza até 1.000 tentativas de envio de registros e 512.000 bytes de payload, com até 700 registros de SSH para preservar espaço para heartbeats. Com a margem de 1 KiB por registro, o teto de 31 dias projeta R$ 1,60 de ingestão e análise pela tarifa pública de Brazil South, consultada em 09/12. O total projetado é de R$ 66,60 com a VPS de R$ 65,00, com margem de R$ 3,40 antes de impostos e outros medidores. [Tarifa de catálogo](https://prices.azure.com/api/retail/prices?currencyCode=BRL&%24filter=meterName%20eq%20%27Pay-as-you-go%20Analysis%27%20and%20armRegionName%20eq%20%27brazilsouth%27)

Confirme o timer ativo na VPS e consulte a tabela no Log Analytics com a consulta acima. O aceite precisa de um login autorizado após a inicialização do cursor e de dois heartbeats de ciclos distintos, com IDs distintos e horários compatíveis com a cadência. Confira `_BilledSize` e se o volume medido segue dentro da estimativa. Trate a projeção e a fatura como medições distintas.

O aceite em 09/12 consultou `VelarSshSanitized_CL` pelo Brave, com `Job=velar-ssh-journal` e `Environment=vps-pilot`, a partir da inicialização do cursor. Cada ID apareceu uma vez. Os horários abaixo estão em Brasília.

| Evento | Origem | Ingestão | Atraso | Bytes faturáveis |
| --- | --- | --- | --- | --- |
| Login SSH por chave para ativar o timer | 18:24:38.945 | 18:25:05.531 | 26,586 s | 126 |
| Heartbeat da rodada das 18h25 | 18:25:00.149 | 18:25:05.531 | 5,382 s | 129 |
| Login SSH por chave para consultar o estado da VPS | 18:25:19.444 | 18:30:06.882 | 287,438 s | 126 |
| Heartbeat da rodada das 18h30 | 18:30:00.230 | 18:30:06.882 | 6,652 s | 129 |

As rodadas das 18h25 e 18h30 retornaram HTTP `204` em uma tentativa cada, sem erros ou descartes. A cota reservou quatro registros e 836 bytes de payload. A tabela registrou **510 bytes faturáveis**. A medição de atraso inclui a espera pela rodada do timer. O timer ficou ativo e habilitado, com nova rodada prevista para 18h35.

Para pausar a coleta, desabilite e pare `velar-sentinel-vps.timer` e pare `velar-sentinel-vps.service`. Preserve o banco de estado para manter o cursor e a cota se houver retomada. Para encerrar o piloto, remova a função de escrita na DCR e o certificado da identidade. Confira a interrupção dos heartbeats no Log Analytics e a continuidade do Zabbix no Escritório.
