# VELAR · Laboratório SIEM para eventos SSH

Estas consultas trabalham com eventos sintéticos de uma VPS e o mesmo tipo de sinal que o piloto já entregou ao Grafana. Use o [runbook](../../../docs/RUNBOOK-DETECCAO-SSH.md) para triagem, critérios de aceite e reversão.

## Contrato de ingestão

| Campo KQL | Campo SPL e Sigma | Valor esperado |
| --- | --- | --- |
| `TimeGenerated` | `_time` no Splunk | Horário do evento em UTC. |
| `Job` | `job` | `velar-ssh-journal`. |
| `Environment` | `environment` | `homologation`. |
| `Event` | `event` | `ssh_auth_failure`, `ssh_auth_success` ou `collector_heartbeat`. |
| `EventId` | Campo do fluxo KQL de rajada agendada | Identificador opaco de origem, preservado no reenvio. O fluxo de quatro campos continua disponível. |

A ingestão de laboratório deve mapear os rótulos e a linha sanitizada para esses campos. Use a hora de origem, nunca a de importação. Prepare a tabela `VelarSshSanitized_CL` no Sentinel e o índice `velar_lab` com sourcetype `velar:ssh:json` no Splunk antes de executar as consultas nesses motores. A amostra do piloto da VPS usa `environment=vps-pilot` e fica fora dessas consultas.

O ensaio de estado conta eventos numa janela móvel de cinco minutos que inclui o início e exclui o fim. O mínimo de três falhas gera a sinalização de rajada. Zero sinais de atividade gera um aviso independente, inclusive quando a mesma janela contém falhas. Se a plataforma devolver erro ou timeout, trate a avaliação como inconclusiva e acione a verificação da fonte. A consulta de rajada agendada usa os horários dos eventos como fim da janela e explicita suas fronteiras abaixo.

## Implementações e validação

| Artefato | Resultado desta etapa | Aceite em ambiente de teste |
| --- | --- | --- |
| [KQL para Sentinel](ssh-window.kql) | O parser oficial da Microsoft retornou zero diagnósticos. A execução local com dados sintéticos passou nos sete cenários. | Repetir no Sentinel de teste. Validar separação de alertas, atraso de ingestão, deduplicação e retorno à operação normal. |
| [KQL de rajada agendada](ssh-scheduled-burst.kql) | Oito cenários passaram em 18 avaliações locais. A análise da consulta retornou zero diagnósticos com Kusto.Language 12.4.1. O fluxo com `EventId` foi validado da origem ao esquema em loopback. | Confirmar ingestão, resultado e latência do alerta agendado no workspace isolado. |
| [SPL para Splunk](ssh-window.spl) | Consulta candidata revisada contra o contrato. | Executar com o sourcetype de teste, conferir extração e horário e medir a avaliação das duas condições. |
| [Evento Sigma](ssh-failure.yml) e [correlação](ssh-failure-burst.yml) | Os YAML passaram nos schemas oficiais. pySigma 2.4.0 e seu backend Splunk 3.0.1 converteram a correlação para SPL. | O SPL gerado usa `bin _time span=5m`, com blocos fixos. Use a consulta móvel acima para a VELAR e compare o caso que cruza a fronteira. Sigma cobre a rajada. A perda do sinal tem regra própria. |

O Sentinel aplica uma cadência agendada e um atraso de avaliação próprios. Meça essa latência de saída no laboratório da ferramenta. Os 932 ms do piloto da VPS correspondem à captura local do evento. [Agendamento do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview) · [Janelas no Splunk](https://help.splunk.com/en/splunk-enterprise/search/search-manual/10.6/specify-time-ranges/specify-time-modifiers-in-your-search) · [Conversor Sigma para Splunk](https://github.com/SigmaHQ/pySigma-backend-splunk)

Na raiz do projeto, rode o teste de referência:

```text
python -B infra/grafana-telemetry-pilot/siem/test_ssh_window.py -v
```

Os dez casos incluem rajada, controle negativo, ausência de sinal, recuperação, erro de consulta, isolamento entre ambientes e fronteiras de janela. Eles exercitam o contrato do laboratório.

## Ensaio KQL de 06/12/2026

O [gerador de cenários](ssh_kql_scenarios.py) acrescentou uma tabela sintética `datatable` e fixou o relógio para reproduzir cada janela. A consulta versionada permaneceu intacta. O tradutor DuckDB KQL 1.1.4 executou cada cenário em DuckDB 2.0.1, em memória, com escrita desabilitada. O [resultado JSON](ssh-kql-evidence-2026-12-06.json) registra a versão dos motores, o SHA-256 do texto da consulta e os valores esperados e obtidos.

| Cenário | Falhas | Sinais do coletor | Resultado observado |
| --- | ---: | ---: | --- |
| Normal | 0 | 1 | Nenhuma condição ativa |
| Abaixo do limiar | 2 | 1 | Nenhuma condição ativa |
| Disparo | 3 | 1 | Rajada |
| Recuperação | 0 | 1 | Rajada encerrada na janela |
| Perda de sinal | 0 | 0 | Perda de sinal |
| Sinal restaurado | 0 | 1 | Perda de sinal encerrada na janela |
| Coexistência | 3 | 0 | Rajada e perda de sinal |

![Resumo visual do ensaio KQL, com disparo, recuperação, perda de sinal e próxima validação no Sentinel](ssh-kql-evidence-2026-12-06.png)

Use um ambiente Python dedicado e execute os comandos na raiz do projeto.

```powershell
python -m pip install 'duckdb-kql[duckdb]==1.1.4' 'duckdb==2.0.1'
python -B infra/grafana-telemetry-pilot/siem/ssh_kql_scenarios.py --run-local
```

Para repetir um caso no Log Analytics de teste, gere a consulta completa. O `datatable` evita criar tabela ou enviar dados da VPS para este passo.

```powershell
python -B infra/grafana-telemetry-pilot/siem/ssh_kql_scenarios.py --case disparo
```

O portal do Azure mostrou zero assinaturas acessíveis no diretório autenticado. A execução da consulta no workspace isolado e o histórico das regras agendadas ainda aguardam acesso ao ambiente de teste. Nesse ambiente, compare as sete saídas de estado. Para o agendamento, exercite a consulta de rajada abaixo e uma regra separada para `CollectorGap`. Registre o horário da ingestão, o primeiro alerta e a primeira avaliação saudável depois de cada falha. Confira o estado do incidente separadamente e use o [runbook](../../../docs/RUNBOOK-DETECCAO-SSH.md#aceite-impacto-e-reversão) para passagem de operação e reversão. [Regras agendadas do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview)

## Rajada SSH em avaliações agendadas

Em 07/12/2026, a [consulta KQL](ssh-scheduled-burst.kql) passou em **8 cenários e 18 avaliações locais**. O executor usou tabelas sintéticas em memória, com relógios controlados, DuckDB KQL 1.1.4 e DuckDB 2.0.1. A suíte SIEM completa passou em **35 testes**. Kusto.Language 12.4.1 também analisou a consulta original com zero diagnósticos sintáticos ou semânticos. O ensaio teve custo adicional zero e a VPS ficou intacta.

| Cenário | Resultado observado |
| --- | --- |
| Três falhas cruzando a virada de janela | Duas falhas estavam disponíveis na primeira avaliação e a terceira chegou na seguinte. A consulta gerou uma detecção com três falhas e zero detecções na avaliação posterior. |
| Evento atrasado | Uma falha mais antiga completou a rajada ao chegar depois de duas falhas mais novas. A consulta admitiu o atraso de exatamente dez minutos e excluiu o de dez minutos e um segundo. |
| Evento duplicado | Duas falhas únicas e uma cópia ficaram abaixo do limiar. A cópia de uma falha já detectada também passou sem novo disparo. Eventos com IDs distintos contaram separadamente mesmo quando tinham o mesmo horário. |

![Resultados locais da rajada SSH em KQL com virada de janela, atraso e duplicata](ssh-rajada-agendada-teste-2026-12-07.png)

A janela móvel considera o horário de origem. Para cada falha candidata, ela cobre `(fim − 5 min, fim]`, incluindo a falha no fim. A regra usa `ingestion_time()` como horário aproximado de chegada e avalia o intervalo anterior de cinco minutos `[início, fim)`. Uma janela fica elegível quando pelo menos três falhas únicas estão disponíveis e havia menos de três antes desse intervalo. A consulta retorna no máximo uma janela representativa em cada execução. O histórico local confirmou o comportamento em avaliações sucessivas. Valide também execuções puladas ou repetidas pelo agendador antes do aceite. [Atraso de ingestão](https://learn.microsoft.com/en-us/azure/sentinel/ingestion-delay)

`EventId` precisa ser opaco, único por evento original e persistente no reenvio, assim como `TimeGenerated`. A consulta usa a primeira chegada elegível por ID e descarta colisões de ID com horários de origem diferentes entre as cópias avaliadas. O contrato com esse campo passou no ensaio integrado local descrito abaixo. O critério de aceite no Sentinel isolado usa avaliação a cada cinco minutos, consulta dos últimos 30 minutos e disparo com pelo menos um resultado. Confira o atraso real, o histórico de alertas e a saúde do agendador. [Configuração das regras agendadas](https://learn.microsoft.com/en-us/azure/sentinel/scheduled-rules-overview)

Execute o [teste de regressão](test_ssh_scheduled_burst.py) na raiz do projeto, em um ambiente Python com as versões abaixo. A instalação só é necessária se elas ainda estiverem ausentes.

```powershell
python -m pip install 'duckdb-kql[duckdb]==1.1.4' 'duckdb==2.0.1'
python -B -m unittest discover -s infra/grafana-telemetry-pilot/siem -p test_ssh_scheduled_burst.py -v
```

## Validação no Kusto público

Em 07/12/2026, por volta de 01h30 de Brasília, as consultas interativas rodaram no banco `ContosoSales` do cluster público `help` do Azure Data Explorer. As entradas foram tabelas `datatable` montadas com os dados do laboratório e horários fixos. As consultas usaram apenas essas tabelas em memória. No ensaio de rajada, o horário sintético de chegada substituiu `ingestion_time()`, como no teste de regressão. [Cluster público](https://learn.microsoft.com/en-us/azure/data-explorer/web-ui-samples-query) · [Fixture de estados](ssh_kql_scenarios.py) · [Fixture de rajada](test_ssh_scheduled_burst.py)

Os sete estados devolveram as contagens e condições esperadas. O disparo registrou três falhas e um sinal do coletor. Na coexistência, as três falhas e a ausência de sinal ativaram as duas condições. A recuperação da rajada e a restauração do sinal limparam as condições correspondentes.

| Cenário de rajada | Avaliações aprovadas |
| --- | ---: |
| Fronteira entre avaliações | 3/3 |
| Dois IDs distintos no mesmo horário e reenvios | 3/3 |
| ID duplicado ou vazio | 2/2 |
| Atraso acima do limite | 1/1 |
| Variação no horário da avaliação dentro da janela | 3/3 |
| Chegada tardia completa uma rajada anterior | 4/4 |
| Atraso exatamente no limite | 1/1 |
| Fronteira inferior da janela e isolamento do fluxo | 1/1 |
| **Total** | **18/18** |

O aceite do Sentinel ainda exige a execução no workspace isolado, ingestão com horário real de chegada e histórico das regras agendadas. [Roteiro de aceite](../../../docs/RUNBOOK-DETECCAO-SSH.md#aceite-no-workspace-isolado-do-sentinel)

## Exportador de eventos SSH

O [exportador](export_sentinel_events.py) lê NDJSON sanitizado da entrada padrão, limita o lote a 512 KiB e aceita o `EventId` de origem no stream versionado com a opção `--stable-event-id`. O modo de ensaio só aceita eventos `homologation` e um endereço em `127.0.0.1`. Para um futuro piloto Azure, o exportador usa o endpoint HTTPS de ingestão da DCR e lê o token curto de um arquivo protegido indicado por `--token-file`. Os registros de execução contêm estado, contagem e tamanho do lote. [Contrato REST da Logs Ingestion API](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview#rest-api-call)

| Situação simulada | Resultado observado em 07/12/2026 |
| --- | --- |
| Conexão recusada | Duas tentativas no cenário com limite de duas. O executor terminou com erro de conexão. |
| HTTP `429` seguido de `204` | Duas requisições com o mesmo lote sanitizado. O segundo envio foi confirmado. |
| `Retry-After` maior que 60 segundos | Uma tentativa. O executor informou limitação pelo destino, sem antecipar o reenvio. |
| Conexão interrompida após a leitura do lote ou resposta `503` | Uma requisição por cenário. O executor registrou entrega incerta. Confira a origem do evento e a tabela de destino antes de autorizar outro envio. |
| Cota diária de eventos ou bytes atingida | A próxima tentativa foi bloqueada antes da conexão. O limite persistiu em novos processos. Com cota para um lote e dois processos concorrentes, só um envio chegou à API. |
| Campo extra no NDJSON ou host fora de loopback no modo simulado | O executor rejeitou a entrada antes de tentar o envio. |

Cada tentativa reserva em SQLite os bytes do lote e o total de eventos para o dia UTC. O mesmo arquivo de cota precisa ser usado entre execuções. Reenvios também consomem cota. Os contadores locais estimam o volume na origem. A cobrança efetiva depende do tamanho faturável e dos demais medidores do Azure. [Tratamento de HTTP 429](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/tutorial-logs-ingestion-code#troubleshooting) · [Plano e orçamento](../../../docs/SENTINEL-PRODUCAO.md#orçamento-e-primeiro-evento-real)

Os **11 testes do exportador** passaram na suíte SIEM de **27 testes**. As chamadas HTTP usaram uma API temporária em `127.0.0.1`, com dados sintéticos. O ensaio não usou a VPS nem uma assinatura Azure. Execute da raiz do projeto.

```powershell
python -B -m unittest discover -s infra/grafana-telemetry-pilot/siem -p test_export_sentinel_events.py -v
```

![Resultados do exportador SSH testado contra API simulada local](exportador-sentinel-teste-2026-12-07.png)

### EventId sintético no exportador

O ensaio de transporte adicionou `--synthetic-event-id` ao modo `--mock-api`, limitado à homologação em `127.0.0.1`. O `EventId` vem do próprio evento sintético como UUIDv4 em minúsculas. O exportador preservou IDs distintos no mesmo horário e reenviou o lote byte a byte após um `429`. Os quatro testes confirmaram esse transporte, a rejeição de um ID inválido, a exigência da opção explícita e a restrição ao simulador. A suíte SIEM passou em 39 testes nessa etapa, incluindo 15 do exportador.

Reproduza o ensaio sem configurar Azure. A própria suíte abre a API temporária em loopback.

```powershell
python -B -m unittest discover -s infra/grafana-telemetry-pilot/siem -p test_export_sentinel_events.py -v
```

## EventId estável da origem ao esquema

O [sanitizador](sanitize_ssh_journal.py) lê uma entrada JSON por linha no formato de `journalctl -o json`. Seleciona falhas e sucessos de autenticação das unidades `ssh.service` e `sshd.service` e o sinal de atividade da unidade dedicada. Gera `EventId` com HMAC-SHA-256 sobre o identificador do host e o cursor recebido, usando uma chave de 32 bytes dedicada. Só emite o horário UTC de origem, o tipo de evento, os rótulos do fluxo e o ID opaco `j1_…`. O IP, o usuário, o texto bruto e os metadados usados para gerar o ID ficam na origem. [Campos e serialização do journal](https://www.freedesktop.org/software/systemd/man/258/systemd.journal-fields.html)

Ao reenviar, preserve o `EventId` e `TimeGenerated` do lote sanitizado. O mesmo cursor capturado e a mesma chave também reproduzem o ID após reiniciar o processo. O systemd pode descrever a mesma entrada com mais de uma representação textual do cursor. Por isso, para recuperação, guarde o lote sanitizado da primeira leitura até confirmar a entrega. Gere uma chave dedicada por integração, proteja o arquivo com acesso restrito e preserve-a durante a vida dos lotes que ela identificou. A rotação exige concluir ou preservar esses lotes antes de recalcular IDs. [Representações de cursor](https://www.freedesktop.org/software/systemd/man/257/sd_journal_get_cursor.html)

O [preparador](prepare_sentinel_payload.py) e o [exportador](export_sentinel_events.py) validam os cinco campos com `--stable-event-id`. O exportador usa `Custom-VelarSshSanitizedV2`. A [DCR de homologação](sentinel-dcr-homologation.template.json) declara `EventId` como texto e preserva o valor na [tabela do Log Analytics](sentinel-table.schema.json). A transformação da DCR filtra o ambiente, e a consulta KQL deduplica na avaliação. O stream de quatro campos continua disponível para os consumidores existentes. Os arquivos Azure são modelos locais para um workspace isolado. [Contrato da API do Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview)

| Verificação com dados sintéticos em 07/12/2026 | Resultado |
| --- | --- |
| Dois processos leram o mesmo registro | Mesmo ID e horário de origem. Dois registros distintos com o mesmo horário tiveram IDs distintos. |
| A API em `127.0.0.1` respondeu `429` e depois `204` | O segundo envio repetiu o primeiro byte a byte, preservando todos os IDs. |
| Duas falhas únicas e uma cópia após a transformação da DCR | O KQL retornou zero detecções. |
| Terceira falha única e reenvio na avaliação seguinte | O KQL retornou uma detecção com três falhas únicas. Depois do reenvio retornou zero novas detecções. |

![Fluxo de EventId do journal ao KQL e resultado de 44 testes locais](sentinel-event-id-teste-2026-12-07.png)

A suíte SIEM passou em **44 testes**. Para reproduzir o ensaio integrado na raiz do projeto, use as dependências do teste KQL acima e rode o comando abaixo. O teste cria uma API temporária em loopback, um arquivo de cota descartável e uma chave sintética. O aceite nativo ainda precisa confirmar ingestão, latência e histórico de alertas no workspace isolado. [Roteiro de aceite e reversão](../../../docs/RUNBOOK-DETECCAO-SSH.md#aceite-no-workspace-isolado-do-sentinel)

```powershell
python -B -m unittest discover -s infra/grafana-telemetry-pilot/siem -p test_sentinel_event_id_pipeline.py -v
```

## Rascunhos das regras do Sentinel

O [gerador local](render_sentinel_scheduled_rule.py) monta os corpos JSON de rajada e perda de sinal usando as consultas versionadas. Os dois rascunhos saem com as regras desabilitadas e criação de incidentes desligada. No teste de perda de sinal, o KQL só retorna linha quando o coletor fica sem atividade. A preparação do arquivo é local e o aceite de ingestão e agendamento continua no workspace isolado. [Parâmetros, evidência e encerramento](../../../docs/RUNBOOK-DETECCAO-SSH.md#preparar-as-regras-de-homologação)

Em 07/12/2026, as duas consultas tiveram zero diagnósticos no analisador Kusto.Language 12.4.1. O ensaio sintético da regra de perda de sinal retornou zero linhas em operação normal, durante rajada com sinal recente e após a recuperação. Retornou uma linha com o sinal ausente, inclusive quando havia três falhas de SSH. Os três testes novos elevaram a suíte SIEM a **47 testes aprovados**.

![Duas regras do Sentinel preparadas localmente, com 47 testes aprovados e aceite nativo pendente](sentinel-regras-agendadas-2026-12-07.png)

```powershell
python -B -m unittest discover -s infra/grafana-telemetry-pilot/siem -p test_sentinel_scheduled_rule_drafts.py -v
```

## Validação interativa no workspace isolado do Sentinel

Em 08/12/2026, a assinatura Azure for Students apareceu como **Ativa** e o Sentinel foi habilitado em `law-velar-sentinel-lab`, no grupo `rg-velar-sentinel-lab`, em Brazil South. O portal confirmou a avaliação gratuita até **08/01/2027 às 23h59min59s UTC**, com até 10 GB/dia para Analytics no período. A seção Educação mostrou US$ 0,00 de custo e US$ 100 de crédito disponível antes e depois do ensaio. [Cobertura da avaliação](https://learn.microsoft.com/en-us/azure/sentinel/billing#free-trial)

Em **Microsoft Sentinel → Logs**, sete cenários de [estado](ssh_kql_scenarios.py) retornaram as contagens esperadas. A rajada de três falhas sinalizou disparo com o coletor ativo. Perda e retorno de sinal mudaram apenas a condição correspondente. As 18 avaliações da [consulta de rajada](ssh-scheduled-burst.kql) reutilizaram os oito cenários sintéticos de regressão, com relógio fixo e horário de chegada simulado.

| Cenário de rajada | Avaliações aprovadas | Detecções |
| --- | ---: | ---: |
| Atraso acima do limite | 1/1 | 0 |
| Atraso da execução | 3/3 | 1 |
| Atraso exatamente no limite | 1/1 | 1 |
| Chegada tardia que completa a rajada | 4/4 | 1 |
| Duplicata e ID vazio | 2/2 | 0 |
| Fronteira inferior da janela móvel | 1/1 | 0 |
| IDs distintos no mesmo horário e reenvio | 3/3 | 1 |
| Virada da janela | 3/3 | 1 |

Nessa primeira rodada, os eventos existiram em tabelas `datatable` dentro das consultas. O envio persistido ocorreu em uma rodada posterior de 08/12.

## Ingestão persistida e agendamento em 08/12/2026

| Verificação | Resultado no workspace isolado |
| --- | --- |
| API e transformação | Um heartbeat sintético de 207 bytes recebeu HTTP `204` às 15h13min54s de Brasília. O DCR registrou uma chamada, uma linha, zero descartes e zero erros de transformação. |
| Persistência | A consulta confirmou uma linha às 15h21min30s, **7min36s** após o `204`. O registro preservou o `EventId` e o horário de origem de 15h13min49s. O horário de ingestão foi 15h20min13s e o campo `_BilledSize` foi 132 bytes. |
| Agendamento | A prévia KQL contou três falhas únicas na rodada com `datatable`. A regra sobre o heartbeat persistido encontrou uma linha na prévia, mas a consulta a `SecurityAlert` retornou zero alertas correspondentes até 15h42min19s. O painel informa que o histórico da execução pode levar 90 minutos após a rodada. |
| Custo e reversão | R$ 0,00 no Azure Educação ao final da avaliação. Três regras ficaram desabilitadas e o acesso temporário de escrita, a credencial e a identidade do ensaio foram removidos. |

A revisão de 09/12 confirmou os alertas agendados da rajada e do heartbeat persistidos. O reenvio na mesma regra agendada e o aceite comercial seguem em validação. [Roadmap histórico](../../../docs/ROADMAP-HISTORICO.md#sentinel-em-0812) · [Roteiro de aceite](../../../docs/RUNBOOK-DETECCAO-SSH.md#aceite-no-workspace-isolado-do-sentinel)

## Coleta contínua e alertas da VPS em 09/12/2026

O [coletor da VPS](collect_sentinel_vps.py) envia SSH sanitizado e heartbeats por uma [DCR dedicada](sentinel-dcr-vps-pilot.template.json) no Azure for Students. O [timer do systemd](velar-sentinel-vps.timer) roda a cada cinco minutos e o coletor reserva a cota diária em estado local persistente. O workspace confirmou dois logins reais e dois heartbeats em rodadas distintas. As regras ativas do Sentinel consultam somente o fluxo `velar-ssh-journal/vps-pilot`. Os dois disparos de homologação apareceram em `SecurityAlert` e as consultas sintéticas retornaram zero após a recuperação. [Coleta e orçamento](../../../docs/SENTINEL-PRODUCAO.md#coleta-contínua-da-vps) · [Evidência e reversão](../../../docs/RUNBOOK-DETECCAO-SSH.md#alertas-da-vps-no-piloto-do-azure-for-students)

Eventos de sudo só são aceitos quando os campos confiáveis do journal mostram o binário do sudo (`_UID=0` e `_COMM=sudo`). Um usuário comum pode escrever `SYSLOG_IDENTIFIER=sudo` com `logger -t sudo`, mas não consegue forjar esses campos. Logins SSH bem-sucedidos e eventos de sudo têm prioridade: saem antes do ruído (falhas de SSH, Fail2ban e erros HTTP), podem tirar ruído de uma fila cheia e contam com uma reserva de 400 eventos da cota diária que o ruído não consome.

Os comandos abaixo geram os corpos das regras desabilitadas para revisão e a matriz nativa de homologação.

```powershell
python -B infra/grafana-telemetry-pilot/siem/render_sentinel_scheduled_rule.py --environment vps-pilot --rule burst
python -B infra/grafana-telemetry-pilot/siem/render_sentinel_scheduled_rule.py --environment vps-pilot --rule collector-gap
python -B infra/grafana-telemetry-pilot/siem/render_sentinel_rule_fixture.py --matrix
```
