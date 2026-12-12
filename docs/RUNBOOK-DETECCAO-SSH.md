# VELAR · Operação do controle de detecção SSH

## Escopo e evidência atual

Em 06/12/2026, um piloto temporário na VPS enviou um login autorizado e um sinal de atividade sanitizados por Alloy ao Loki. O Grafana Explore confirmou os dois eventos. O pico de memória do coletor foi de aproximadamente 144 MiB, e as sondas da home e do relatório retornaram HTTP 200 antes e depois. Os 932 ms medem do login à captura no receptor local. A latência até a avaliação agendada, o volume diário e a coleta contínua seguem como itens de aceite. O serviço temporário foi parado e seu token de escrita foi revogado. [Registro do piloto](../infra/grafana-telemetry-pilot/README.md#piloto-temporário-na-vps-em-06122026)

O Alloy da VELAR lê as unidades SSH selecionadas no journal e envia apenas o tipo de evento e os rótulos do fluxo. Um operador autorizado pode consultar o journal na VPS ao investigar um caso. Identidade, IP, mensagem bruta e credenciais ficam de fora do SIEM e das evidências de portfólio. O grupo `systemd-journal` concede leitura do journal do sistema à conta de serviço. A seleção no Alloy restringe as entradas processadas e a saída. [Configuração](https://github.com/raphaelguterres/velarcyber-website/blob/77cd39720473d3f3650c2aeeaf2a110a5f71d803/infra/grafana-telemetry-pilot/ssh-journal.alloy)

## Decisão e resposta do operador

| Sinal | Decisão | Ação e evidência |
| --- | --- | --- |
| Três ou mais falhas em cinco minutos | Abrir triagem de rajada. | Registrar janela e total. Conferir mudanças e acessos autorizados no período. Se houver evidência adicional, iniciar investigação do host com o responsável pela VPS. |
| Mais de 15 minutos sem sinal da VPS no Sentinel | Abrir triagem de cobertura, mesmo se a janela ainda contiver falhas de SSH. | Conferir o timer, o coletor e o destino. Usar a última chegada confirmada como início do intervalo a investigar. Registrar a primeira amostra nova após a recuperação. |
| Erro do avaliador ou da consulta | Marcar a avaliação como inconclusiva. | Conferir erros de autenticação, conectividade e estado da fonte. Retestar a consulta após corrigir a causa e registrar o intervalo em que a regra ficou sem uma leitura confiável. |
| Zero falhas com sinal recente | Registrar operação normal. | Acompanhar a recência do sinal e a disponibilidade pública pelas sondas existentes. |

O limiar inicial abre triagem. A contagem é por fluxo e pode agrupar origens diferentes. A técnica [MITRE ATT&CK T1110](https://attack.mitre.org/techniques/T1110/) serve como hipótese de investigação. Antes de conter, valide o contexto com o operador da VPS. Um login suspeito confirmado ou um indício de comprometimento exige escalonamento imediato. A contenção depende de decisão humana e do procedimento autorizado para o incidente.

Durante a triagem, mantenha um registro por rajada ou falha de cobertura. Anote o responsável pelo plantão, a janela em UTC, as verificações, a decisão e a evidência de recuperação. Após o encerramento, registre o que gerou o sinal e qualquer ajuste de limiar ou consulta. Valide o ajuste repetindo o cenário que motivou a mudança e um cenário normal.

## Aceite, impacto e reversão

1. O responsável pela mudança identifica o ambiente, a consulta versionada, a conta de coleta e o destino de teste. Confirma que o site e o relatório respondem e que há folga de memória e de ingestão para a janela.
2. Um operador diferente segue o roteiro de homologação. Deve obter contagem positiva, controle negativo, recuperação e perda de sinal. Deve confirmar no destino os campos efetivamente recebidos e registrar o tempo entre evento, ingestão e avaliação agendada. Não induza falhas de autenticação na VPS para exercitar o limiar.
3. Acompanhe a memória do coletor e o volume de eventos enquanto a coleta estiver ativa. Registre as leituras junto com a disponibilidade do site e a saúde dos backups. O resultado de 144 MiB é a referência do piloto curto. O limite para operação contínua deve ser acordado com o responsável pela VPS antes da ativação.
4. Interrompa o piloto diante de exposição de campo proibido, degradação dos serviços, perda de telemetria persistente ou aumento de consumo fora do limite acordado. Pause apenas as regras deste piloto e pare o timer, o sinal de atividade e o coletor dedicados. Use os nomes da janela quando as unidades forem transitórias.
5. Confira que o coletor e o timer estão inativos, que a porta local do coletor fechou e que o stream do piloto deixou de receber registros. Revogue somente a credencial de escrita do piloto. Verifique de novo as sondas públicas e o backup do Zabbix. Registre quem decidiu a reversão, o motivo, os horários e o resultado.

Para uma instalação que usa as unidades candidatas versionadas, a parada e a checagem são:

```bash
sudo systemctl stop velar-ssh-heartbeat.timer velar-ssh-heartbeat.service velar-ssh-alloy.service
systemctl show -p ActiveState velar-ssh-heartbeat.timer velar-ssh-heartbeat.service velar-ssh-alloy.service
```

## Passagem de operação

O responsável pela VPS autoriza a janela e a contenção. O operador segue a matriz de decisão, coleta a evidência e comunica o impacto. O revisor executa os casos de homologação e registra seu próprio aceite. Para trocar de plantão, entregue a última amostra válida, as janelas de alerta, os casos abertos, o canal de escalonamento acordado, o procedimento de parada e a referência à credencial no cofre.

O pacote de passagem deve permitir que outro operador localize o evento, diferencie falha de coleta de falha de autenticação, reproduza os testes sintéticos e execute a reversão. Registre a data, o operador e o resultado quando esse ensaio independente for feito. O aceite independente da restauração do Zabbix continua como entrega própria.

## Portabilidade para outros SIEMs

O piloto temporário com Grafana comprova a entrega histórica dos eventos da VPS. No Sentinel, o KQL passou em consulta interativa e uma amostra sintética foi persistida em homologação. O SPL serve como segunda implementação, e o Sigma descreve a rajada em um formato portátil. Consulte o [contrato e os testes do laboratório](../infra/grafana-telemetry-pilot/siem/README.md) antes de transportar as regras. Compare os tempos de ingestão e avaliação de cada ferramenta na sua própria janela de teste. [Decisão de telemetria](DECISAO-TELEMETRIA-GRAFANA.md) · [Regras agendadas no Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview) · [Correlação Sigma](https://sigmahq.io/sigma-specification/specification/sigma-correlation-rules-specification.html)

### Aceite no workspace isolado do Sentinel

Em 08/12/2026, o `law-velar-sentinel-lab` passou em sete cenários de estado e em 18 avaliações interativas de rajada com dados sintéticos. O primeiro heartbeat persistido apareceu 7min36s após a aceitação pela API. O disparo nativo ainda estava em conferência naquela rodada. A confirmação de 09/12 está na seção de alertas da VPS abaixo. Use acesso de leitura para consultar o workspace e limite a administração de regras a quem opera o laboratório. Para envio de logs, limite a identidade ao DCR dedicado. [Resultados do ensaio](../infra/grafana-telemetry-pilot/siem/README.md#ingestão-persistida-e-agendamento-em-08122026) · [Funções e permissões do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/roles#built-in-azure-roles-for-microsoft-sentinel)

O fluxo versionado transporta `TimeGenerated`, `Job`, `Environment`, `Event` e `EventId`, um identificador estável por evento. O ensaio local cobriu sanitização, reenvio por loopback, transformação da DCR e deduplicação no KQL. Antes de habilitar a regra, repita o ensaio com o stream versionado em um workspace isolado. Compare o `EventId` e o horário armazenados após reenvio e verifique que duas falhas distintas no mesmo horário preservam IDs distintos. Para reverter, pause a regra de homologação e interrompa os envios desse stream. Preserve a evidência da rodada. [Ensaio integrado](../infra/grafana-telemetry-pilot/siem/README.md#eventid-estável-da-origem-ao-esquema)

| Etapa | Evidência de aceite |
| --- | --- |
| Consulta no Log Analytics | Rode os casos sintéticos com `datatable`, seguindo o [roteiro do laboratório](../infra/grafana-telemetry-pilot/siem/README.md). Registre o identificador do caso, a versão da consulta e os valores esperados e observados para rajada e perda de sinal. |
| Regras agendadas | Exercite as regras dedicadas de rajada e perda de sinal no workspace de teste. Para cada caso, registre duração e intervalo da janela, hora UTC do evento, hora de ingestão, avaliação agendada, criação do alerta e primeira avaliação saudável. Confirme se as avaliações sobrepostas geraram alertas repetidos. Confira o estado do incidente separadamente. [Agendamento](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview#query-scheduling) · [Atraso de ingestão](https://learn.microsoft.com/en-us/azure/sentinel/ingestion-delay) |
| Encerramento | Pause as duas regras de teste e confira o estado no Sentinel. Registre a referência das evidências e o veredito de cada etapa. Preserve os dados e os resultados na área autorizada do laboratório. |

Para os casos com alerta, calcule evento → ingestão, ingestão → alerta e evento → alerta. Se faltar um desses horários, registre a lacuna. O teste com `datatable` comprova a consulta no motor nativo. O histórico das regras comprova o comportamento agendado. A operação contínua na VPS tem seu próprio [aceite de produção](SENTINEL-PRODUCAO.md#aceite-antes-da-operação-contínua).

#### Preparar as regras de homologação

O [gerador local](../infra/grafana-telemetry-pilot/siem/render_sentinel_scheduled_rule.py) imprime dois corpos JSON de regra agendada para revisão. Execute a partir da raiz do projeto.

```powershell
python -B infra/grafana-telemetry-pilot/siem/render_sentinel_scheduled_rule.py --rule burst
python -B infra/grafana-telemetry-pilot/siem/render_sentinel_scheduled_rule.py --rule collector-gap
```

As duas regras são geradas desabilitadas e com criação de incidentes desligada. Usam avaliação a cada cinco minutos, consulta dos últimos 30 minutos e um alerta por avaliação com resultado. A rajada correlaciona três falhas únicas em uma janela móvel de cinco minutos, usando a consulta versionada. A regra de perda de sinal filtra `CollectorGap` para produzir uma linha apenas quando a consulta conclui com zero sinais nos últimos cinco minutos. [Formato REST da regra](https://learn.microsoft.com/en-us/rest/api/securityinsights/alert-rules/create-or-update?view=rest-securityinsights-2025-09-01)

No workspace isolado, confira se a tabela já recebeu um sinal recente e revise as automações que podem reagir a alertas antes da ativação de teste. Use timestamps UTC atuais e registre o horário de cada envio. Aguarde a janela de consulta ficar livre de eventos da rodada anterior antes de começar outra. Para observar o comportamento do agendador, separe o horário da janela consultada, o início da execução e a criação do alerta. O Sentinel aplica cinco minutos de atraso ao agendamento. Se a telemetria de integridade já estiver disponível no workspace, confira também `_SentinelHealth()`. [Agendamento e atraso](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview) · [Integridade das regras](https://learn.microsoft.com/en-us/azure/sentinel/monitor-analytics-rule-integrity)

No primeiro envio, use apenas um `collector_heartbeat` sintético com UTC atual. A tabela `VelarSshSanitized_CL` precisa existir antes da DCR direta, na mesma região. Envie pelo stream `Custom-VelarSshSanitizedV2` com `--stable-event-id`, usando o endpoint de ingestão e a identidade autorizada na DCR do laboratório. Depois do retorno `204`, confirme uma linha com `EventId` e hora de origem preservados e `ArrivedAt` preenchido. O `204` comprova a aceitação da chamada, enquanto a linha comprova a chegada ao workspace. [Logs Ingestion API](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview#configuration) · [Horário aproximado de ingestão](https://learn.microsoft.com/en-us/kusto/query/ingestion-time-function?view=azure-monitor)

Na primeira entrega para uma tabela nova, consulte o mesmo `EventId` por até 15 minutos após o `204` antes de classificar a persistência como inconclusiva. Preserve o lote original e evite repetir um envio aceito apenas porque a consulta ainda está vazia. [Latência da primeira ingestão](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/tutorial-logs-ingestion-code#troubleshooting)

```kusto
VelarSshSanitized_CL
| where TimeGenerated > ago(45m)
| where Job == "velar-ssh-journal" and Environment == "homologation"
| project TimeGenerated, ArrivedAt = ingestion_time(), Event, EventId
| order by ArrivedAt asc
```

Se `ArrivedAt` estiver nulo ou a linha não aparecer, registre a falha da ingestão e investigue a tabela ou a DCR antes de testar a regra de rajada. Mantenha sinais sintéticos a cada minuto durante os testes de rajada. Pare os sinais apenas no ensaio de perda do coletor.

| Passo no workspace isolado | Evidência esperada |
| --- | --- |
| Manter sinais de atividade e enviar duas falhas únicas mais a cópia de uma delas | As duas regras executam com sucesso, sem gerar alerta. |
| Enviar a terceira falha única dentro da janela móvel | A regra de rajada gera um alerta. A de sinal fica silenciosa enquanto houver atividade recente. |
| Interromper os sinais por uma janela completa após o cenário de rajada | Uma avaliação bem-sucedida com zero sinais gera alerta de perda. Uma execução com erro exige checagem do avaliador. |
| Retomar os sinais de atividade e aguardar uma avaliação bem-sucedida | O sinal fresco aparece na tabela e a regra de perda deixa de gerar novos alertas. Enquanto a ausência persistir, avaliações sucessivas podem gerar alertas. |

Para o cenário de fronteira, escolha uma marca UTC de cinco minutos e programe as falhas para 90 e 60 segundos antes e 30 segundos depois. Preserve ID e horário de origem na cópia e registre as chegadas. Envie toda a sequência antes de inspecionar os alertas, pois o agendamento pode rodar depois do terceiro envio. Compare as janelas a partir dos horários registrados e confirme se as chegadas ficaram nos intervalos esperados.

Para o cenário tardio, use outra marca UTC de cinco minutos, `T`. Gere três eventos com horários de origem `T−4min`, `T−3min30s` e `T−3min`. Envie o segundo e o terceiro logo após gerá-los, com uma cópia do segundo. Retenha o primeiro até `T+1min`. O caso exercita a chegada tardia quando o segundo e o terceiro chegam antes de `T`, o primeiro chega em `[T, T+5min)` e seu atraso real é de até dez minutos. Aguarde as avaliações correspondentes e a avaliação seguinte. Espere zero alertas de rajada antes da chegada tardia, um após essa chegada e nenhum novo na avaliação seguinte. Se os horários de ingestão não atenderem às condições, registre o caso como inconclusivo e repita em uma nova janela.

Guarde os horários e identificadores dos alertas do exercício e desabilite as regras ao terminar. O fim da condição é verificado pela presença de um sinal fresco e pela próxima avaliação bem-sucedida sem novo alerta.

### Alertas da VPS no piloto do Azure for Students

Em **09/12/2026**, o portal confirmou a implantação `CustomDeployment-20261209185748` no grupo `rg-velar-sentinel-lab`. As duas regras da VPS foram criadas habilitadas e as duas regras temporárias ficaram desabilitadas. O piloto utiliza a assinatura existente e manteve a projeção de **R$ 66,60/mês** com a VPS. Foram adicionadas apenas regras agendadas no workspace existente. Os registros sintéticos ficaram nas consultas inline. [Modelo de cobrança](https://learn.microsoft.com/en-us/azure/sentinel/billing)

As consultas usam a tabela Analytics `VelarSshSanitized_CL` com `Job=velar-ssh-journal` e `Environment=vps-pilot`. A rajada conta três falhas com IDs distintos em uma janela móvel de cinco minutos, aceita atraso de ingestão de até dez minutos e evita repetir a mesma passagem de limiar. A perda de sinal dispara quando a consulta encontra zero heartbeats válidos nos últimos 15 minutos. Os dez minutos de folga sobre a cadência do coletor absorvem uma rodada perdida e atrasos curtos de ingestão. Para limitar repetição durante uma indisponibilidade prolongada, o alerta de perda de sinal pausa novas avaliações por 30 minutos após disparar.

Avalie as duas regras a cada cinco minutos com janela de consulta de 30 minutos e limiar de resultado maior que zero. O destino é o próprio Sentinel, com um alerta por avaliação elegível. O operador da VPS revisa o histórico e confirma a recuperação quando a condição volta a zero. No alerta de cobertura, confira também a origem e a ingestão do primeiro heartbeat novo. Para pausar a detecção, desabilite os dois IDs de regra da VPS e mantenha o coletor ativo para a investigação.

Para reproduzir a homologação, gere a matriz abaixo e rode o KQL em **Microsoft Sentinel → Logs**. Ela verifica o resultado em dados inline, incluindo o retorno a zero. O registro de disparo nativo vem das regras temporárias de homologação em `SecurityAlert`.

```powershell
python -B infra/grafana-telemetry-pilot/siem/render_sentinel_rule_fixture.py --matrix
```

| Regra ativa | ID no workspace | Disparo agendado em homologação, horário de Brasília | Ensaio de recuperação no KQL |
| --- | --- | --- | --- |
| VELAR VPS - Rajada de falhas SSH | `2d42f957-83dd-452a-8394-66932ae818d2` | 18h55min22s, `ASI Scheduled Alerts` | 0 registros na janela seguinte à saída das falhas do intervalo de disparo |
| VELAR VPS - Perda do sinal SSH | `31633c9c-d480-4526-8ce2-d556b6a1df41` | 18h55min21s, `ASI Scheduled Alerts` | 0 registros após a volta de um heartbeat válido na janela |

A matriz nativa passou em sete cenários. As mesmas consultas do agendamento com relógio fixado produziram uma linha por disparo e zero por recuperação. O pré-voo da fonte real encontrou seis heartbeats em 30 minutos e zero condições de alerta. A homologação confirmou a recuperação da condição no avaliador KQL. Nenhum incidente precisou ser aberto ou encerrado pelo ensaio.
