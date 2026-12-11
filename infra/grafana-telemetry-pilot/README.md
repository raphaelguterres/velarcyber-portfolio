# Validação dos alertas da VELAR

**Revisão documental de 05/12/2026.** A consulta de HTTP 429 do formulário está em operação no Grafana Cloud. O alerta SSH via Alloy foi validado com eventos fictícios em 03/12. A coleta contínua de SSH na VPS está em aberto. [Decisão de telemetria](../../docs/DECISAO-TELEMETRIA-GRAFANA.md)

Os caminhos de ferramentas exibidos sem link referem-se à cópia local usada nas verificações.

A simulação começou com consultas à fonte Loki de homologação no Grafana Explore. Um ensaio separado confirmou o ciclo de disparo e recuperação do avaliador agendado com uma contagem sintética.

## Consultas do piloto

Uma rajada de três ou mais respostas HTTP `429` em dois minutos atende ao critério do primeiro alerta.

```logql
sum(count_over_time(
  {job="velar-lead-pilot", environment="homologation"} |= "status=429 " [2m]
)) or vector(0)
```

Dois minutos sem um sinal do coletor atendem ao critério do segundo alerta. O sinal periódico precisa vir da mesma fonte lida pelo Alloy.

```logql
sum(absent_over_time(
  {job="velar-lead-pilot", environment="homologation"} |= "event=collector_heartbeat" [2m]
)) or vector(0)
```

## Evidências de 02/12/2026

| Checagem | Resultado |
| --- | --- |
| Ingestão de homologação | Cinco registros fictícios confirmados no Grafana. Um envio aceito, três bloqueios e um sinal do coletor. O Alloy descartou duas entradas fora do formato. |
| Consulta da janela com os bloqueios | 3 |
| Consulta depois que os bloqueios saíram da janela | 0 |
| Ausência do sinal, com o sinal na janela | 0 |
| Ausência do sinal, na janela seguinte sem sinal | 1 |

Os quatro resultados numéricos vieram de consultas instantâneas no Grafana a partir da mesma execução, com janelas históricas. A recuperação do sinal do Alloy após uma pausa continua em aberto.

### Ciclo do alerta em homologação

A regra de teste avaliou a cada minuto uma contagem PromQL sintética de zero, três e zero. O limiar era de três ocorrências. O Grafana registrou as seguintes transições em 02/12, horário de Brasília.

| Horário | Contagem | Transição |
| --- | ---: | --- |
| 20h34min20s | 3 | Normal → Alerta |
| 20h36min20s | 0 | Alerta → Normal |

O alerta ficou ativo por 2 minutos. As transições ficaram no painel do Grafana. [Histórico da regra de homologação](https://<stack-privado>.grafana.net/alerting/grafana/ag63t4yx7g3cwe/view?tab=history)

### Resposta vazia e erro de consulta

Uma regra separada usou dados embutidos no Infinity e avaliou a cada minuto. O Grafana registrou todas as transições em 02/12, horário de Brasília.

| Horário | Transição | Resposta simulada |
| --- | --- | --- |
| 20h51min20s | Normal → Sem dados | Lista vazia |
| 20h52min20s | Sem dados → Normal | Contagem zero |
| 20h53min20s | Normal → Erro | Falha de consulta |
| 20h54min20s | Erro → Normal | Contagem zero |

A recuperação apareceu na avaliação seguinte em cada cenário. [Histórico do teste da fonte](https://<stack-privado>.grafana.net/alerting/grafana/fg63umrhricqoe/view?tab=history)

## Sinal real do formulário

A amostra de até 600 linhas do Nginx da VPS nas últimas 24 horas registrou tráfego real, sem POST para `/api/lead`. O contêiner observado não declarava uma rota específica para esse endpoint. Para medir os bloqueios na borda sem criar envios de teste em produção, o probe GraphQL em leitura (`cloudflare_lead_probe.py`) consulta a Cloudflare por uma janela fechada de 30 minutos e devolve apenas o total e o intervalo de amostragem.

O probe recebe o ID da zona e um token Analytics Read limitado a ela pelo ambiente local. Erros de autorização, resposta inválida e zona indisponível resultam em erro. Uma resposta válida sem ocorrências gera zero.

### Consulta autenticada de 02/12/2026

| Filtro na zona de produção | Janela em Brasília | Resultado da API |
| --- | --- | --- |
| `POST /api/lead`, resposta `429` na borda | 02/12, 17h58–18h28 | 0 |
| `POST /api/lead`, resposta `429` na borda | 01/12 18h28 a 02/12 18h28 | 0 |
| Controle `GET /`, resposta `200` na borda | 01/12 18h28 a 02/12 18h28 | `count=2927`, `sampleInterval=1.00931` |

As duas consultas de `429` responderam com a zona esperada e sem grupos correspondentes. O controle com tráfego conhecido confirmou acesso aos dados da zona. O conjunto `httpRequestsAdaptiveGroups` pode usar amostragem. Os zeros descrevem o resultado da consulta nas janelas observadas. A operação acessou somente a API de Analytics. [Amostragem do GraphQL](https://developers.cloudflare.com/analytics/graphql-api/sampling/)

A fonte dedicada VELAR Cloudflare Analytics no Grafana Infinity consulta somente `https://api.cloudflare.com`. A janela fixa e uma janela móvel devolveram `count_429=0` no Explore. A regra de produção avalia a cada minuto e dispara a partir de três respostas `429` em dois minutos, com cinco minutos de atraso para a consolidação dos dados. O avaliador distingue uma contagem válida igual a zero dos estados `NoData` e `Error`. [Regra no Grafana](https://<stack-privado>.grafana.net/alerting/grafana/bg63jm1d2gnb4e/view)

A avaliação agendada inicial foi confirmada com duração de 1 segundo e uma instância em estado Normal. Em 02/12, a fonte passou a usar uma credencial de 30 dias com `Analytics: Read` apenas na zona da VELAR, válida até 01/01/2027. A conferência das 20h24 de Brasília confirmou uma avaliação agendada Normal após a troca. Os avisos ficam no painel do Grafana. O disparo e a recuperação foram observados na regra sintética de homologação. [Infinity e alertas](https://grafana.com/docs/plugins/yesoreyeram-infinity-datasource/latest/query/)

## Piloto de alerta de autenticação SSH

Configuração do Alloy (`ssh.alloy`) · Consulta LogQL (`ssh-failures.logql`)

O piloto usa um exportador de teste separado. A variável `VELAR_GRAFANA_SSH_PILOT_LOG` aponta para um arquivo de homologação com caminho absoluto. O Alloy aceita apenas os eventos exatos `event=ssh_auth_failure`, `event=ssh_auth_success` e `event=collector_heartbeat`. Descarta registros que tenham campos extras, como IP ou usuário, e remove o caminho do arquivo antes de enviar. Configure o destino e a autenticação com as mesmas variáveis de Loki do piloto do formulário.

A regra de homologação avalia a cada minuto e dispara a partir de três falhas em cinco minutos. As conexões aceitas não entram na contagem. Com um sinal de coleta recente e nenhuma falha, a consulta retorna zero. Sem falhas e sem sinal de coleta na janela, a regra usa `NoData`. Falha ou timeout da consulta têm estado `Error`. A política padrão tem zero rotas e aponta para o destino `empty`. [Regra de SSH no Grafana Cloud](https://<stack-privado>.grafana.net/alerting/grafana/fg66qlopj72m8f/view)

Em 03/12/2026, o Alloy encaminhou cinco eventos de teste para um destino local e descartou duas entradas fora do formato. No Loki isolado, a consulta retornou zero com coleta ativa, três falhas na janela, zero após a recuperação e nenhuma série sem sinal. O Grafana isolado registrou `NoData`, Normal, disparo e recuperação.

No Grafana Cloud, o Alloy enviou 12 eventos fictícios e encerrou com código zero. A primeira avaliação registrou `NoData` às 16h15min40s. O histórico mostrou disparo com três falhas às 16h25min40s e retorno a Normal com zero às 16h30min40s, horário de Brasília. O coletor de homologação foi encerrado ao final. A coleta contínua e o envio de eventos reais da VPS seguem pendentes. [Histórico da regra](https://<stack-privado>.grafana.net/alerting/grafana/fg66qlopj72m8f/view?tab=history)

### Coleta contínua de SSH pelo journal

**Arquivado em 11/12/2026.** O caminho do SSH pelo Alloy e pelo Grafana Cloud não foi para produção: o Wazuh é o responsável pelos eventos de segurança da VPS. A configuração do Alloy e a unidade saíram da pasta e seguem nos links fixos abaixo. As unidades do sinal de atividade ficam, porque o coletor do Sentinel depende delas.

O [coletor candidato](https://github.com/raphaelguterres/velarcyber-website/blob/77cd39720473d3f3650c2aeeaf2a110a5f71d803/infra/grafana-telemetry-pilot/ssh-journal.alloy) lê os registros das unidades do SSH e do serviço de [sinal de atividade](velar-ssh-heartbeat.service). O [timer](velar-ssh-heartbeat.timer) solicita o sinal a cada minuto. O systemd exige que `ssh.service` já esteja ativo para emitir o sinal, sem iniciar ou reiniciar o SSH. Em sistemas que usam `sshd.service`, ajuste a dependência do sinal para a unidade confirmada. As leituras usam seletores exatos por unidade, com o mesmo processamento e destino Loki. O Alloy substitui a mensagem inteira por uma constante local e mantém só os rótulos `job` e `environment`. Entradas como `Invalid user` ficam fora da contagem para evitar somá-las a um `Failed password` posterior da mesma tentativa. [Leitura do journal no Alloy](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.journal/) · [Processamento local](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.process/)

Para validar o candidato, use uma instância dedicada do Alloy com acesso de leitura ao journal, destino Loki controlado, credencial só de escrita fora do Git e `VELAR_GRAFANA_SSH_ENVIRONMENT=homologation`. Confira se as unidades reais do serviço correspondem aos filtros e use um diretório de estado dedicado e persistente para o cursor.

A [unidade candidata do Alloy](https://github.com/raphaelguterres/velarcyber-website/blob/77cd39720473d3f3650c2aeeaf2a110a5f71d803/infra/grafana-telemetry-pilot/velar-ssh-alloy.service) usa uma conta dinâmica sem login e recebe acesso de leitura pelo grupo `systemd-journal`. Esse grupo dá acesso ao journal do sistema. Os seletores do Alloy limitam quais unidades entram na coleta e os estágios de processamento limitam o que sai para o Loki. A unidade reserva a porta 12355 no loopback, desativa relatórios de uso e mantém o cursor em um diretório próprio. O arquivo `collector.env` contém o destino, a instância e o ambiente. O token fica em arquivo separado, acessível ao administrador. O systemd disponibiliza uma cópia para a conta de serviço em `CREDENTIALS_DIRECTORY`. Para ensaio fora do systemd, aponte essa variável para o diretório de teste que contém `loki-token`. [Credenciais do systemd](https://freedesktop.org/software/systemd/man/latest/systemd.exec.html#LoadCredential=) · [Autenticação do Loki](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.write/#basic_auth)

```logql
sum(count_over_time({job="velar-ssh-journal", environment="homologation"} |= "event=ssh_auth_failure" [5m]))
or
(
  0 * sum(count_over_time({job="velar-ssh-journal", environment="homologation"} |= "event=collector_heartbeat" [5m]))
)
```

Além da regra de três falhas em cinco minutos, use uma regra de ausência de sinal. Ela deve avisar separadamente se não houver `collector_heartbeat` por cinco minutos, inclusive quando ainda houver alguma falha de SSH na janela.

```logql
absent_over_time({job="velar-ssh-journal", environment="homologation"} |= "event=collector_heartbeat" [5m])
```

1. Confirme zero falhas com sinal recente. Injete eventos sintéticos no journal de homologação e compare três falhas contabilizadas com uma autenticação aceita e entradas fora do formato.
2. Confirme o disparo, a volta a zero após a janela e a ausência de dados após pausar o sinal no laboratório. Registre os horários e verifique se o Loki reteve apenas os eventos sanitizados.
3. Antes de ativar na VPS, valide a leitura com a conta do coletor e confirme o escopo do destino. Após aprovação, confira um evento real autorizado, meça a latência até o alerta e documente a triagem. A reversão é parar o timer e a instância dedicada do Alloy.

**Ensaio de 06/12/2026 às 22h10 de Brasília.** No Linux local isolado, Alloy 1.22.0 leu eventos sintéticos do journal e enviou ao Loki 3.7.0. A rodada confirmou zero com sinal ativo, três falhas, uma autenticação aceita e seis mensagens descartadas. A consulta mostrou apenas as mensagens sanitizadas e os rótulos previstos ou gerados pelo Loki. O intervalo observado entre o início da emissão das falhas e a primeira consulta com as três foi de 1,40 s.

Consultas com uma janela acelerada de cinco segundos confirmaram retorno a zero, ausência de série e o sinal de perda de coleta. O ensaio mediu ingestão e consulta. A avaliação agendada desta fonte e a coleta de eventos reais da VPS permanecem em aberto. Na primeira tentativa de contagem, entradas idênticas após a sanitização e com o mesmo timestamp apareceram como uma só no Loki. O ensaio final usou amostras com horários distintos.

**Pré-checagem da VPS em 06/12/2026 às 22h16 de Brasília.** `ssh.service` e `ssh.socket` estavam ativos. A conta de operação existente conectou pelo SSH, mas a consulta ao journal foi recusada por falta de permissão. O binário, o serviço e a conta do Alloy ainda não existiam na VPS. A amostra de RAM disponível foi de 980 MiB. A leitura da fonte e o consumo do coletor precisam ser validados durante um piloto autorizado.

**Conta de serviço validada no laboratório às 22h21.** O systemd iniciou o Alloy sem root com a conta dinâmica, o grupo de leitura e uma credencial fictícia carregada de arquivo. A consulta confirmou três falhas e uma autenticação aceita no journal de teste. O sinal de atividade foi recebido, a contagem voltou a zero na janela acelerada e a regra de ausência distinguiu a perda do sinal. A primeira consulta que encontrou as três falhas chegou cerca de 1,42 s após o início da emissão no laboratório. A revisão da unidade passou em `systemd-analyze verify`.

### Piloto temporário na VPS em 06/12/2026

O piloto usou Alloy 1.22.0 com SHA-256 conferido contra a publicação oficial. A instância rodou sem root, com a conta dinâmica e a leitura do journal, e ficou limitada a 90 segundos. O primeiro ensaio na VPS confirmou um novo login autorizado no receptor privado local em 659 ms.

Na rodada com o Grafana Cloud, a primeira tentativa de emitir o sinal falhou porque a conta dinâmica não conseguia consultar o barramento do systemd. A dependência foi transferida para `Requisite=ssh.service`, de modo que o próprio systemd verifica o estado da unidade SSH. O reteste confirmou os dois registros previstos, sem IP, usuário ou mensagem bruta.

| Evidência | Resultado |
| --- | --- |
| Sinal de atividade e autenticação autorizada | 22h33min52s de Brasília no Grafana Explore, no stream `job=velar-ssh-journal`, `environment=vps-pilot` |
| Ingestão do Grafana Cloud | HTTP 204, dois registros aceitos |
| Tempo do login até a cópia capturada no receptor local | 932 ms para a amostra da rodada com o Grafana |
| Recursos | Pico de aproximadamente 144 MiB de RAM no coletor |
| Encerramento | Serviço temporário inativo, sem habilitação no boot. Token de escrita do ensaio revogado. |
| Verificações do site | Home e relatório responderam HTTP 200 antes e depois da rodada com o Grafana. |

O tempo de 932 ms mede a cópia local. A tela do Grafana confirmou a presença dos eventos, e o tempo até a avaliação agendada permanece em aberto. O piloto enviou uma autenticação bem-sucedida e um sinal. O disparo por falhas e a recuperação da nova regra devem ser ensaiados em um stream separado de homologação antes do monitoramento contínuo.

O [runbook de detecção SSH](../../docs/RUNBOOK-DETECCAO-SSH.md) registra critérios de decisão, impacto, escalonamento, reversão e passagem de operação. O [laboratório SIEM](siem/README.md) reaproveita o contrato de eventos em KQL, SPL e Sigma com dados sintéticos.

## Homologação no Microsoft Sentinel em 08/12

O Log Analytics confirmou a primeira amostra sintética do coletor. A regra agendada continua em validação. [Resultados e limites](siem/README.md#ingestão-persistida-e-agendamento-em-08122026)
