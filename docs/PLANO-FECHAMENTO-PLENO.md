# VELAR — Plano de fechamento técnico

**Revisão documental de 05/12/2026.** A correção das imagens do CI do Sprint 01 entrou na `main` pelo PR #21. O #17 segue em rascunho na sua base de validação; o #19 passou no gate DevSecOps. [Roadmap de segurança](ROADMAP-PTBR.md)

## Checks do PR #17 em 02/12/2026

O commit `35fb13d` tem sete checks aprovados e duas falhas. O Trivy encontrou sete ocorrências HIGH corrigíveis por imagem nas versões fixadas da base de validação. As ocorrências correspondem a três CVEs, `CVE-2026-107494` e `CVE-2026-124709` no OpenSSL e `CVE-2026-140044` no BusyBox e nos pacotes derivados. O gate reproduziu a falha do Trivy. O diff do #17 tem 15 arquivos Markdown. [Diff do PR #17](https://github.com/raphaelguterres/velarcyber-website/pull/17/files) · [CI do #17](https://github.com/raphaelguterres/velarcyber-website/actions/runs/46955690457)

Os candidatos do #18 passaram com zero achados HIGH ou CRITICAL corrigíveis e com os testes do Compose e HTTP. O workflow do #18 usa os artefatos de build apenas na sua branch de validação. Para testar o #17 com as correções, a base de validação precisa apontar para os novos digests. [CI do #18](https://github.com/raphaelguterres/velarcyber-website/actions/runs/46954183572) · [Artefato validado](https://github.com/raphaelguterres/velarcyber-website/actions/runs/46954183572/artifacts/15644358374)

## Decisão proposta para a central de segurança

Manter o Wazuh para telemetria de endpoint e detecções de host. O Zabbix continua responsável pela saúde da VPS e pela recência dos backups. Usar um Ubuntu separado para a central Wazuh quando houver host aprovado. Reservar o Splunk para um laboratório isolado de ingestão e investigação em SPL. [Plano do SEC-06](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/CONTINUOUS-MONITORING.md)

Na leitura de 02/12 às 16h53 no relógio da VPS, o host de produção tinha 2 vCPU, 1.968 MiB de RAM total, aproximadamente 1.012 MiB disponíveis, 31,3 GiB livres na raiz e nenhum swap. O agente Wazuh estava ativo, com conexão em `pending` e sem confirmação do Manager. Essa amostra identifica a lacuna de coleta e registra a capacidade do host naquele momento.

A referência do Splunk Enterprise para uma instância de produção é de 24 vCPU ou 12 núcleos físicos, com 12 GB de RAM. O Splunk Free é adequado para prática isolada de busca e ingestão, com limite de 500 MB/dia, sem autenticação nem alertas. Para 1 a 25 agentes, o quickstart do Wazuh recomenda 4 vCPU, 8 GiB de RAM e 50 GB em uma central única. Separar a central do site preserva a capacidade da VPS e permite investigar quando a origem falha. [Capacidade do Splunk Enterprise](https://help.splunk.com/en/splunk-enterprise/get-started/deployment-capacity-manual/10.6/performance-reference/reference-hardware) · [Licença Splunk Free](https://help.splunk.com/en/data-management/splunk-enterprise-admin-manual/10.6/configure-splunk-licenses/about-splunk-free) · [Quickstart do Wazuh](https://documentation.wazuh.com/current/quickstart.html)

## Critérios de fechamento

| Frente | Trabalho pendente | Evidência para aceite |
| --- | --- | --- |
| Imagens e CI | A correção do Sprint 01 já entrou na `main` pelo #21. O #17 continua em base de validação e falta validar seu diff na base corrigida. | Conferir o artefato de build usado pelo scan e pelo teste HTTP, executar o gate da base atualizada e confirmar o escopo documental do #17. |
| SEC-06 · Coleta independente | Subir a [central temporária no Azure](CONTINUOUS-MONITORING.md#central-temporária-no-azure-para-o-aceite-do-sec-06) e a sonda do Zabbix que acompanha o estado do agente. A operação 24×7 está registrada como [risco aceito](PENDENCIAS-SEGURANCA.md#risco-aceito-do-sec-06). | Com o PC desligado, comprovar a conexão do agente, a chegada e a indexação de um evento autorizado, o alerta de interrupção e sua recuperação. Registrar latência observada e restore da configuração da central. |
| SEC-03 · Recuperação integral | Reconstruir os serviços em outra origem isolada a partir de uma cópia B2, do artefato exato e das credenciais operacionais autorizadas. | Medir o tempo até o serviço funcional e o intervalo de dados que ficaria perdido no instante da falha. Comparar com os objetivos de RTO e RPO. Guardar hashes, testes funcionais e evidência de reversão em homologação. |
| Zabbix · Reteste independente | Receber a saída original do outro operador. | Conferir ID da cópia, SHA-256, total de tabelas públicas, quatro contagens e referência interna do operador. |

O laboratório Splunk pode reaproveitar a detecção CloudTrail de Ohio depois do fechamento da VELAR. O exercício pode usar eventos autorizados e sanitizados para validar ingestão, consulta SPL, controle negativo e investigação por linha do tempo. A aprovação de uma migração operacional dependeria de capacidade, licenciamento, cobertura das detecções atuais e possibilidade de reversão.
