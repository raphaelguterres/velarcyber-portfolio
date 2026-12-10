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
