# VELAR Cyber · Roadmap histórico

**12 de novembro a 8 de dezembro de 2026.** O primeiro marco verificável no GitHub é o registro da linha de base do site da VELAR em produção. A trajetória documenta como o projeto evoluiu da publicação do site para monitoramento, recuperação e detecção de segurança. Os horários abaixo são de Brasília. [Commit inicial](https://github.com/raphaelguterres/velarcyber-website/commit/5f9c841601e0374ba71fc300eea748accf23f418) · [Histórico técnico](../CHANGELOG.md)

## O caminho até aqui

| Data | Marco e evidência |
| --- | --- |
| 12/11 | **Linha de base em produção.** Site público atrás da Cloudflare e do Caddy, com acesso administrativo por chave SSH e regras persistentes de firewall. [Registro dos controles](SECURITY-STATUS.md#salvaguardas-registradas-em-1211) |
| 16–17/11 | **Publicação controlada e recuperação.** O primeiro ciclo agendado de backup local e externo com Restic e Backblaze B2 foi conferido. A release estática passou pelo GitHub Actions com conta dedicada e procedimento de rollback. [Ciclo de backup](RECOVERY-VALIDATION.md#primeiro-ciclo-automático-local--b2--17112026) · [Release e rollback](STATIC-RELEASE-20261117.md) |
| 18–19/11 | **Monitoramento em produção.** O piloto do Zabbix entrou na VPS com PostgreSQL dedicado e cenário HTTPS. O UptimeRobot passou a medir a disponibilidade externa, com queda e recuperação verificadas em ensaio isolado. [Monitoramento e detecção](ROADMAP.md#phase-04--monitoring-and-detection--in-progress) |
| 23–24/11 | **Operação e segurança da aplicação.** O MCP reuniu checagens do site, pendências e evidências de recuperação. O Escritório privado foi instalado na VPS. Em homologação, o Worker retornou HTTP `429` sem chamar a API nem gravar no SQLite. Um novo envio após a janela retornou HTTP `201` e gravou. [Commit do MCP](https://github.com/raphaelguterres/velarcyber-website/commit/27dce4388b74617f578fecc22f5a85f56006c087) · [Escritório](../escritorio/README.md) · [Case público do Worker](https://github.com/raphaelguterres/cloudflare-429-edge-lab) |
| 25/11 | **Restauração do Zabbix em isolamento.** A VELAR concluiu o restore em **22,82 s**, com SHA-256, 230 tabelas públicas e quatro contagens conferidos. O aceite por outro operador ficou aberto. [Resultado e escopo](CASE-CONTINUIDADE-ZABBIX.md#resultados) |
| 01/12 | **Partida manual após reboot.** O Zabbix precisou ser iniciado em ordem depois do reboot autorizado. A manutenção confirmou a preservação do banco e a retomada do monitoramento. [Resultado da manutenção](OPERATIONS.md#1-december-2026-maintenance-result) |
| 02–03/12 | **DevSecOps e telemetria.** O CI do Sprint 01 passou com as imagens corrigidas do Caddy e do Nginx. O Grafana consultou os `429` do formulário em produção com acesso de leitura. Em homologação, um alerta de SSH disparou com eventos sintéticos enviados pelo Alloy e recuperou. [PR do CI](https://github.com/raphaelguterres/velarcyber-website/pull/21) · [Evidências da telemetria](../infra/grafana-telemetry-pilot/README.md) |
| 05/12 | **Recuperação automática em produção.** O procedimento automatizado por `systemd` iniciou os componentes do Zabbix em ordem e preservou o volume. O Escritório recebeu uma leitura nova em **77 s**, e o Agent 2 entregou uma amostra em **90 s** após o boot. [Resultado da manutenção](OPERATIONS.md#5-december-2026-automatic-startup-result) |
| 06–07/12 | **Detecção SSH em KQL.** O laboratório verificou cenários de rajada, perda de sinal, atraso e reenvio. O exportador foi exercitado contra uma API simulada, com identificadores de evento estáveis para deduplicação. [Consultas e evidências do laboratório](../infra/grafana-telemetry-pilot/siem/README.md) |
| 08/12 | **Primeira ingestão persistida no Sentinel.** Um heartbeat sintético passou pela API de ingestão e foi consultado no Log Analytics. O teste ocorreu em um workspace Azure isolado. [Evidências e aceites](ROADMAP-PTBR.md#validação-de-detecção-no-sentinel) |

## Sentinel em 08/12

- **Ingestão comprovada.** A API recebeu um heartbeat sintético de 207 bytes e respondeu HTTP `204` às **15h13min54s**. A consulta encontrou a linha às **15h21min30s**, **7min36s** depois, com `EventId` e horário de origem preservados. O DCR registrou uma linha recebida, zero descartes e zero erros de transformação. [Evidência operacional](ROADMAP-PTBR.md#validação-de-detecção-no-sentinel)
- **Disparo agendado em aberto.** A prévia KQL encontrou o heartbeat persistido. Entre **15h25min29s** e **15h42min19s**, a consulta a `SecurityAlert` encontrou zero alertas correspondentes à regra de teste. O painel informa que o histórico de execução pode aparecer 90 minutos após a conclusão de uma rodada. [Evidência do agendamento](ROADMAP-PTBR.md#validação-de-detecção-no-sentinel)
- **Custo observado e reversão.** O Azure exibiu **R$ 0,00** na conferência final. As três regras de teste foram desabilitadas e a permissão, a credencial e a identidade temporárias foram removidas. O ensaio foi executado no Azure, sem acesso à VPS. [Registro do laboratório](ROADMAP-PTBR.md#validação-de-detecção-no-sentinel)

## Aceites em aberto

- Conferir a execução nativa no histórico do Sentinel e validar a rajada persistida antes de avaliar a coleta contínua da VPS. [Runbook de detecção SSH](RUNBOOK-DETECCAO-SSH.md#aceite-no-workspace-isolado-do-sentinel) · [Critérios para produção](SENTINEL-PRODUCAO.md)
- Concluir a observação de sete dias após o reboot e validar o resultado original do restore por outro operador. [Observação pós-reboot](OPERATIONS.md#post-reboot-observation) · [Acompanhamento do reteste](https://github.com/raphaelguterres/velarcyber-website/pull/16)

[Roadmap operacional em português](ROADMAP-PTBR.md) · [Roadmap técnico](ROADMAP.md)
