# VELAR Cyber · Demonstração de defesa

**Revisão documental de 08/12/2026.** Na checagem pública de 05/12 às 03h32 de Brasília, a home e o relatório responderam HTTP 200. A tabela identifica o ambiente de cada evidência. [Trajetória e evidências](ROADMAP-HISTORICO.md)

## Ver Grafana e Zabbix ao mesmo tempo

Abra o [Escritório privado](../escritorio/README.md#abrir-o-painel-da-vps-no-windows) pelo atalho com túnel SSH e, em outra janela do navegador, abra o Grafana Cloud. No Windows, encaixe as duas janelas lado a lado. O Escritório mostra a leitura do Zabbix e os resumos da VPS e dos backups. O Grafana mostra a regra que consulta os bloqueios do formulário na Cloudflare e o histórico do alerta de SSH ensaiado em homologação.

Para uma tela interna única, o Grafana Cloud oferece um plugin de fonte de dados do Zabbix e uma conexão privada chamada PDC. Essa integração ainda precisa ser ensaiada. Antes de adotá-la, confirme os requisitos do plano, o consumo na VPS e as permissões mínimas para os dados escolhidos. Use uma credencial de leitura própria e preserve a API atrás da rede privada. [Plugin do Zabbix](https://grafana.com/docs/plugins/alexanderzobnin-zabbix-app/latest/configure/) · [Conexão privada do Grafana Cloud](https://grafana.com/docs/grafana-cloud/observe-and-act/connect-externally-hosted/private-data-source-connect/)

## O que mostrar no LinkedIn

Nos Destaques, mantenha o post da VELAR e use um vídeo curto para mostrar o Grafana ao lado do Escritório. Identifique a origem e a data de cada evidência. Para oferecer interação a terceiros, crie uma demonstração separada com dados agregados ou fictícios claramente rotulados. Use uma fonte exclusiva para os dados que for publicar e mantenha os painéis operacionais e a API do Zabbix no acesso privado. [Compartilhamento do Grafana](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/) · [Post da VELAR](https://www.linkedin.com/feed/update/urn:li:activity:7534480236361637888/)

| Evidência | Ambiente | Resultado |
| --- | --- | --- |
| HTTPS do site | Produção, conexão pública | Em 05/12/2026, uma conexão com o domínio público negociou TLS 1.3 e verificou o nome e a cadeia do certificado. A home e o relatório retornaram HTTP 200. |
| Bloqueio do formulário | Homologação isolada | O Worker retornou HTTP 429, o envio não chegou à API e o SQLite permaneceu sem nova gravação. [Case público](https://github.com/raphaelguterres/cloudflare-429-edge-lab) |
| Regra do formulário no Grafana | Produção, consulta em leitura | O Grafana Cloud consulta o HTTP 429 da Cloudflare com permissão de leitura. |
| Alerta de SSH no Grafana | Homologação | O Alloy enviou 12 eventos fictícios. O alerta disparou com três falhas e voltou a Normal com zero cinco minutos depois. A coleta contínua de SSH segue pendente. |
| Recuperação do Zabbix | Produção, reinício autorizado | A partida automática terminou em cerca de 40 segundos. O Escritório recebeu uma leitura nova em 77 segundos. [Case de continuidade](CASE-CONTINUIDADE-ZABBIX.md) |
| Restauração da cópia do Zabbix | Teste isolado executado pela VELAR | Restauração concluída em 22,82 s, com SHA-256, 230 tabelas públicas e quatro contagens conferidas. [Registro do resultado](CASE-CONTINUIDADE-ZABBIX.md#resultados) |
| Ingestão no Microsoft Sentinel | Workspace Azure isolado | Um heartbeat sintético foi consultado no Log Analytics 7min36s após o HTTP `204`, com `EventId` preservado. O disparo agendado continua em aberto. [Evidência do ensaio](ROADMAP-HISTORICO.md#sentinel-em-0812) |

## Próxima verificação de criptografia

O comunicado conjunto de 02/12/2026 sobre preparação pós-quântica reforça a importância de identificar onde cada camada usa criptografia. A verificação pública observou a sessão do visitante até a Cloudflare. A configuração TLS entre Cloudflare e VPS tem uma checagem própria em aberto, assim como qualquer afirmação de proteção pós-quântica do fluxo completo. [Comunicado conjunto](https://www.nsa.gov/Press-Room/Press-Releases-Statements/Press-Release-View/article/4662453/joint-statement-from-oncd-nsa-and-cisa-on-recent-advances-in-cryptographic-and/) · [TLS da Cloudflare até a origem](https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-to-origin/)
