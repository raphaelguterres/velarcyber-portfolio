# VELAR — Piloto de logs e detecção com Grafana Cloud

**Revisão documental de 05/12/2026.** O Grafana Cloud consulta os bloqueios do formulário na Cloudflare. O alerta SSH via Alloy completou a rodada sintética de 03/12 e a coleta na VPS ainda era uma etapa futura naquela data. O Zabbix retomou a leitura após o reboot autorizado de 05/12. [Piloto](../infra/grafana-telemetry-pilot/README.md) · [Resultado da manutenção](OPERATIONS.md#5-december-2026-automatic-startup-result)

**Decisão em 2 de dezembro de 2026**  
**Estado** — Ingestão de homologação verificada. A avaliação agendada da regra de produção para `429` passou no Grafana Cloud, inclusive após a rotação da credencial de leitura da Cloudflare. A nova credencial vence em 01/01/2027. Os avisos ficam no painel.

## Estado em 08/12/2026

O Zabbix cobre a VPS, os serviços e a saúde dos backups. A regra do Grafana Cloud que lê os HTTP `429` da Cloudflare tem um aceite próprio para qualquer transição. No laboratório Azure, a ingestão de um heartbeat sintético no Sentinel foi confirmada. O disparo nativo e a coleta contínua ainda aguardavam validação naquela data. [Evidência e aceites](ROADMAP-HISTORICO.md#sentinel-em-0812) · [Plano do Sentinel](SENTINEL-PRODUCAO.md)

## Estado em 09/12/2026

O Sentinel confirmou alertas agendados em homologação e no piloto educacional, e em 11/12 ficou restrito ao laboratório. O Wazuh é o responsável ao vivo pelos eventos de segurança da VPS. O Zabbix segue com a saúde da VPS, dos serviços e dos backups. A regra do formulário no Grafana tem aceite próprio para qualquer transição. Para retirar a regra, valide no substituto a coleta agendada do HTTP 429, o disparo, a recuperação e a distinção entre zero e falha de leitura. [Coleta no Sentinel](SENTINEL-PRODUCAO.md#coleta-contínua-da-vps) · [Telemetria do formulário](ROADMAP-PTBR.md#pendências-do-escritório)

## Aceite, retirada e reversão

1. Reaproveite o probe GraphQL e o padrão de snapshots do Agent 2 em homologação isolada. Use acesso de leitura ao Analytics restrito à zona, com credencial própria salva fora do Git. Guarde contagem, janela, amostragem e horário da última leitura válida. [Padrão existente](OPERATIONS.md#services-and-backup-freshness) · [Permissão de Analytics](https://developers.cloudflare.com/analytics/graphql-api/getting-started/authentication/api-token-auth/)
2. Reproduza a cadência de um minuto, a janela de dois minutos, o atraso de cinco minutos e o limiar de três respostas `429`. Compare janelas UTC idênticas com a fonte. Use dados sintéticos para confirmar zero válido, disparo, recuperação, atraso e falha de consulta. Confirme onde o operador recebe o aviso. [Critério registrado no piloto](../infra/grafana-telemetry-pilot/README.md#consulta-autenticada-de-02122026)
3. Passe ao segundo operador as configurações sem segredos, o teste reproduzível, o canal de aviso e a referência de acesso ao cofre. Registre quem aceitou o serviço, a última leitura válida em cada caminho e o horário da transição. O aceite da métrica do formulário é separado da validação de SSH no Sentinel.
4. Após o aceite em uma janela autorizada, pause apenas a regra `429` dedicada no Grafana e confirme que o novo caminho continua avaliando. Para reverter, reative a regra preservada, confirme uma nova avaliação e pause a regra substituta para evitar alertas em duplicidade. Registre o motivo e os horários. Revogue a credencial antiga dedicada ao Grafana depois da janela de reversão e da conferência de seus consumidores.

## Por que esta arquitetura

A VPS atual roda o site e o Zabbix. Na leitura de 02/12, tinha 2 vCPU, cerca de 2 GiB de RAM total e cerca de 1 GiB disponível. Após a retirada da VM Kali, o agente Wazuh na VPS seguia ativo, com a conexão ao Manager em `pending` e sem confirmação de recebimento. A central completa em Docker pede 4 núcleos, 8 GB de RAM e 50 GB para imagens e dados. Uma proposta de segunda VPS por R$ 172/mês, informada pelo responsável, excede o teto de R$ 50/mês para esta etapa. [Plano anterior do SEC-06](CONTINUOUS-MONITORING.md) · [Requisitos do Wazuh](https://documentation.wazuh.com/current/deployment-options/docker/wazuh-container.html)

| Componente | Papel escolhido |
| --- | --- |
| **Zabbix** | Continua acompanhando disponibilidade, recursos do host e recência dos backups. |
| **Grafana Alloy** | Coletor na VPS existente. Envia um conjunto de eventos selecionados e sanitizados. O primeiro ensaio usa somente eventos de homologação. |
| **Grafana Cloud Free** | Recebe e guarda os logs, permite consultas e avalia regras de alerta fora da VPS. Os registros que já chegaram continuam consultáveis se a origem cair. |
| **Wazuh em outra VPS** | Opção para uma etapa que exija detecções de endpoint, integridade de arquivos e outras capacidades do agente. A central separada teria CPU, memória, disco, retenção e recuperação próprios. |

O Grafana complementa a monitoração do Zabbix. Para esta etapa ele atende à busca e à detecção a partir dos logs selecionados. A cobertura de endpoint do Wazuh continua como requisito em aberto quando aplicável. A prova de entrega ao Manager e de indexação do agente Wazuh continua pendente no SEC-06. [Alertas de logs no Grafana](https://grafana.com/docs/grafana-cloud/observe-and-act/connect-externally-hosted/data-sources/loki/alerting/) · [Capacidades do agente Wazuh](https://documentation.wazuh.com/current/getting-started/components/wazuh-agent.html)

## Custo e limites

| Caminho | Custo estimado em 02/12/2026 | Observação |
| --- | ---: | --- |
| VPS da VELAR e Grafana Cloud Free | R$ 0 adicional. VPS atual a R$ 45,15/mês. | O plano Free inclui até 50 GB de logs por mês e 14 dias de retenção. Começar com uma única fonte e conferir consumo antes de ampliar. |
| Segunda VPS para Wazuh, exemplo Contabo Cloud VPS 4 | Cerca de R$ 33,39/mês e R$ 45,54 no primeiro mês, adicionais à VPS atual. | Configurador mensal consultado com 4 vCPU, 8 GB RAM e 100 GB SSD. Preço de referência de €5,50/mês e €2,00 de ativação. Câmbio de referência de R$ 6,0715 por euro, antes de taxas de pagamento e adicionais de região. |

Com orçamento de R$ 50 **incluindo** a VPS atual, o piloto gratuito cabe no teto. Uma segunda VPS pode caber se o teto for de custo **adicional**, com confirmação do total e da renovação na região escolhida. [Grafana Cloud Logs](https://grafana.com/products/cloud/logs/) · [Configurador da Contabo](https://contabo.com/en-us/vps/cloud-vps-core-4) · [Câmbio de referência do BCE](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html?date=2026-12-02)

## Piloto e evidência para o portfólio

1. Reaproveitar o ensaio de rate limiting do formulário. Observar o status HTTP no Worker ou no executor que recebe a resposta da borda. As requisições bloqueadas ali terminam antes de chegar à API que grava no SQLite.
2. Encaminhar um evento estruturado com horário, ambiente, método, rota normalizada, código HTTP e identificador de teste. Excluir corpo, cabeçalhos, IPs, e-mails, tokens e parâmetros de URL. Manter o acesso ao Grafana e o token de envio fora do repositório.
3. Validar uma sequência de `429` que dispara o alerta, um fluxo normal que fica silencioso e uma pausa na coleta detectada por uma regra de ausência de sinal. Registrar o retorno ao normal e a latência entre evento e notificação.
4. Medir CPU, RAM e volume diário do Alloy antes e depois de ligar uma fonte. Conferir o site e o Zabbix durante o piloto. Se houver degradação, parar o coletor e revisar a fonte e o volume.

**Verificado no replay local de 02/12.** Dois envios resultaram em `201`. O envio bloqueado retornou `429`, e a API e o SQLite ficaram com duas entradas. Os controles de método e rota retornaram `404`. O envio após a janela retornou `201`, criou a terceira linha e a verificação de integridade do SQLite passou. O replay executou em loopback com dados fictícios. [Evidência anterior do Worker em homologação](https://github.com/raphaelguterres/cloudflare-429-edge-lab/blob/0dc62ad9144971a9da30d4b246514fb74dfcbf0e/docs/evidencias.md)

**Grafana e Cloudflare em 02/12.** O Grafana recebeu cinco eventos fictícios selecionados pelo Alloy. As consultas do piloto identificaram a rajada de três `429`, o retorno da contagem a zero e a ausência do sinal do coletor. Em produção, a API da Cloudflare retornou zero `429` em `POST /api/lead` entre 01/12 às 18h28 e 02/12 às 18h28 de Brasília. A janela final de 30 minutos também retornou zero. A consulta de controle encontrou tráfego na mesma zona. A janela de produção foi medida só pela API de Analytics. [Resultados e limites da medição](../infra/grafana-telemetry-pilot/README.md#consulta-autenticada-de-02122026)

A leitura de produção roda no Grafana Cloud pela fonte Infinity. A regra verifica o agregado de dois minutos a cada minuto e distingue falha da fonte de ausência de bloqueios. Essa integração usa a API da Cloudflare diretamente e dispensa um coletor na VPS para esta métrica. O Alloy de homologação continua separado. [Regra de produção](https://<stack-privado>.grafana.net/alerting/grafana/bg63jm1d2gnb4e/view)

O reteste independente do restore do Zabbix permanece pendente de aceite com a saída original do outro operador.
