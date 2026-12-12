# VELAR Cyber · Demonstração de defesa

**Revisão documental de 09/12/2026.** Na checagem pública de 05/12 às 03h32 de Brasília, a home e o relatório responderam HTTP 200. A tabela identifica o ambiente de cada evidência. [Trajetória e evidências](ROADMAP-HISTORICO.md)

## Ver a operação lado a lado

Abra o Escritório ou o Zabbix pelo atalho com túnel SSH. Em outra janela, abra o Microsoft Sentinel para conferir a chegada de SSH e heartbeat da VPS ao piloto educacional. Para mostrar a telemetria de HTTP 429 da Cloudflare, abra a regra dedicada no Grafana Cloud. No Windows, encaixe as janelas lado a lado. Os links dos consoles ficam num mapa de acessos mantido fora do repositório.

## O que mostrar no LinkedIn

Use o diagrama público da arquitetura e evidências sanitizadas do 429, da recuperação do Zabbix e do piloto educacional do Sentinel. Identifique a origem, o ambiente e a data de cada evidência. Mantenha os painéis operacionais e a API do Zabbix em acesso privado. [Post da arquitetura](https://www.linkedin.com/feed/update/urn:li:activity:7536564580257398784/) · [Diagrama e trajetória](ROADMAP-HISTORICO.md)

| Evidência | Ambiente | Resultado |
| --- | --- | --- |
| HTTPS do site | Produção, conexão pública | Em 05/12/2026, uma conexão com o domínio público negociou TLS 1.3 e verificou o nome e a cadeia do certificado. A home e o relatório retornaram HTTP 200. |
| Bloqueio do formulário | Homologação isolada | O Worker retornou HTTP 429, o envio não chegou à API e o SQLite permaneceu sem nova gravação. [Case público](https://github.com/raphaelguterres/cloudflare-429-edge-lab) |
| Regra do formulário no Grafana | Produção, consulta em leitura | O Grafana Cloud consulta o HTTP 429 da Cloudflare com permissão de leitura. |
| Alerta de SSH no Grafana | Homologação histórica | O Alloy enviou 12 eventos fictícios. O alerta disparou com três falhas e voltou a Normal com zero cinco minutos depois. [Evidência do piloto](../infra/grafana-telemetry-pilot/README.md) |
| Recuperação do Zabbix | Produção, reinício autorizado | A partida automática terminou em cerca de 40 segundos. O Escritório recebeu uma leitura nova em 77 segundos. [Case de continuidade](CASE-CONTINUIDADE-ZABBIX.md) |
| Restauração da cópia do Zabbix | Teste isolado executado pela VELAR | Restauração concluída em 22,82 s, com SHA-256, 230 tabelas públicas e quatro contagens conferidas. [Registro do resultado](CASE-CONTINUIDADE-ZABBIX.md#resultados) |
| Alertas no Microsoft Sentinel | Homologação no Azure for Students | A ingestão do heartbeat sintético preservou o `EventId`. As regras registraram alertas agendados de falha de SSH e perda de heartbeat. O KQL de homologação confirmou a recuperação das condições. [Evidência do ensaio](RUNBOOK-DETECCAO-SSH.md#alertas-da-vps-no-piloto-do-azure-for-students) |
| Coleta da VPS no Microsoft Sentinel | Piloto educacional com dados da VPS real | Dois logins SSH autorizados por chave e dois heartbeats de ciclos distintos chegaram ao Log Analytics. A coleta contínua e as duas regras dedicadas foram habilitadas. [Evidência do piloto](SENTINEL-PRODUCAO.md#coleta-contínua-da-vps) |

## Próxima verificação de criptografia

O comunicado conjunto de 02/12/2026 sobre preparação pós-quântica reforça a importância de identificar onde cada camada usa criptografia. A verificação pública observou a sessão do visitante até a Cloudflare. A configuração TLS entre Cloudflare e VPS tem uma checagem própria em aberto, assim como qualquer afirmação de proteção pós-quântica do fluxo completo. [Comunicado conjunto](https://www.nsa.gov/Press-Room/Press-Releases-Statements/Press-Release-View/article/4662453/joint-statement-from-oncd-nsa-and-cisa-on-recent-advances-in-cryptographic-and/) · [TLS da Cloudflare até a origem](https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-to-origin/)
