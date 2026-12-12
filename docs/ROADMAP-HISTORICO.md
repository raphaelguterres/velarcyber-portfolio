# VELAR Cyber · Roadmap histórico

**12 de novembro a 9 de dezembro de 2026.** O primeiro marco verificável no GitHub é o registro da linha de base do site da VELAR em produção. A trajetória documenta como o projeto evoluiu da publicação do site para monitoramento, recuperação e detecção de segurança. Os horários abaixo são de Brasília. [Commit inicial](https://github.com/raphaelguterres/velarcyber-website/commit/5f9c841601e0374ba71fc300eea748accf23f418) · [Histórico técnico](../CHANGELOG.md)

## Arquitetura de referência em 09/12

![Arquitetura da VELAR com a borda Cloudflare, os serviços da VPS, a operação privada, os backups externos e o piloto Sentinel](img/velar-arquitetura-vps-2026-12-09.png)

O diagrama registra o tráfego web, a operação privada, as cópias externas e a coleta de SSH da própria VPS para o piloto educacional do Sentinel. O diagrama anterior registra o estágio de ensaio com eventos sintéticos. [Arquitetura documentada](ARCHITECTURE.md) · [Diagrama de 08/12](img/velar-arquitetura-vps-2026-12-08.png)

## O caminho até aqui

| Data | Marco e evidência |
| --- | --- |
| 12/11 | **Linha de base em produção.** Site público atrás da Cloudflare e do Caddy, com acesso administrativo por chave SSH e regras persistentes de firewall. [Registro dos controles](SECURITY-STATUS.md#salvaguardas-registradas-em-1211) |
| 16–17/11 | **Publicação controlada e recuperação.** O primeiro ciclo agendado de backup local e externo com Restic e Backblaze B2 foi conferido. A release estática passou pelo GitHub Actions com conta dedicada e procedimento de rollback. [Ciclo de backup](RECOVERY-VALIDATION.md#primeiro-ciclo-automático-local--b2--17112026) · [Release e rollback](STATIC-RELEASE-20261117.md) |
| 18–19/11 | **Monitoramento em produção.** O piloto do Zabbix entrou na VPS com PostgreSQL dedicado e cenário HTTPS. O UptimeRobot passou a medir a disponibilidade externa, com queda e recuperação verificadas em ensaio isolado. [Monitoramento e detecção](ROADMAP.md#phase-04--monitoring-and-detection--in-progress) |
| 23–24/11 | **Operação e segurança da aplicação.** O MCP reuniu checagens do site, pendências e evidências de recuperação. O Escritório privado foi instalado na VPS. Em homologação, o Worker retornou HTTP `429` sem chamar a API nem gravar no SQLite. Um novo envio após a janela retornou HTTP `201` e gravou. [Commit do MCP](https://github.com/raphaelguterres/velarcyber-website/commit/27dce4388b74617f578fecc22f5a85f56006c087) · [Escritório, hoje o Command Center](../command-center/README.md) · [Case público do Worker](https://github.com/raphaelguterres/cloudflare-429-edge-lab) |
| 25/11 | **Restauração do Zabbix em isolamento.** A VELAR concluiu o restore em **22,82 s**, com SHA-256, 230 tabelas públicas e quatro contagens conferidos. O aceite por outro operador ficou aberto. [Resultado e escopo](CASE-CONTINUIDADE-ZABBIX.md#resultados) |
| 01/12 | **Partida manual após reboot.** O Zabbix precisou ser iniciado em ordem depois do reboot autorizado. A manutenção confirmou a preservação do banco e a retomada do monitoramento. [Resultado da manutenção](OPERATIONS.md#1-december-2026-maintenance-result) |
| 02–03/12 | **DevSecOps e telemetria.** O CI do Sprint 01 passou com as imagens corrigidas do Caddy e do Nginx. O Grafana consultou os `429` do formulário em produção com acesso de leitura. Em homologação, um alerta de SSH disparou com eventos sintéticos enviados pelo Alloy e recuperou. [PR do CI](https://github.com/raphaelguterres/velarcyber-website/pull/21) · [Evidências da telemetria](../infra/grafana-telemetry-pilot/README.md) |
| 05/12 | **Recuperação automática em produção.** O procedimento automatizado por `systemd` iniciou os componentes do Zabbix em ordem e preservou o volume. O Escritório recebeu uma leitura nova em **77 s**, e o Agent 2 entregou uma amostra em **90 s** após o boot. [Resultado da manutenção](OPERATIONS.md#5-december-2026-automatic-startup-result) |
| 06–07/12 | **Detecção SSH em KQL.** O laboratório verificou cenários de rajada, perda de sinal, atraso e reenvio. O exportador foi exercitado contra uma API simulada, com identificadores de evento estáveis para deduplicação. [Consultas e evidências do laboratório](../infra/grafana-telemetry-pilot/siem/README.md) |
| 08/12 | **Primeira ingestão persistida no Sentinel.** Um heartbeat sintético passou pela API de ingestão e foi consultado no Log Analytics. O teste ocorreu em um workspace Azure isolado. [Evidências e aceites](ROADMAP-PTBR.md#pendências-do-escritório) |
| 09/12 | **Primeiros eventos reais da VPS no Sentinel.** Um login SSH por chave e um heartbeat da VPS chegaram à assinatura Azure for Students. A consulta confirmou os dois IDs, uma ocorrência por ID e 255 bytes faturáveis. A credencial e a permissão de escrita foram removidas após o ensaio. [Evidência do piloto](ROADMAP-PTBR.md#pendências-do-escritório) |
| 09/12 | **Coleta contínua e alertas da VPS.** O piloto educacional confirmou dois logins reais e dois heartbeats agendados. O Sentinel ativou as regras de rajada SSH e perda de heartbeat para a VPS da VELAR. As duas geraram alertas agendados em homologação e voltaram a zero ocorrências na recuperação simulada em KQL. [Resultado e reversão](RUNBOOK-DETECCAO-SSH.md#alertas-da-vps-no-piloto-do-azure-for-students) |

## Sentinel em 08/12

- **Ingestão comprovada.** A API recebeu um heartbeat sintético de 207 bytes e respondeu HTTP `204` às **15h13min54s**. A consulta encontrou a linha às **15h21min30s**, **7min36s** depois, com `EventId` e horário de origem preservados. O DCR registrou uma linha recebida, zero descartes e zero erros de transformação. [Evidência operacional](ROADMAP-PTBR.md#pendências-do-escritório)
- **Disparo agendado confirmado na revisão de 09/12.** A consulta inicial, encerrada às 15h42min19s de 08/12, retornou zero alertas para a regra do heartbeat. A revisão posterior encontrou quatro alertas nativos, incluindo a regra do heartbeat persistido e a regra da rajada persistida. A tabela registrou quatro falhas sintéticas com três IDs distintos. O reenvio na mesma regra agendada segue em validação. [Evidência do agendamento](ROADMAP-PTBR.md#pendências-do-escritório)
- **Custo observado e reversão.** O Azure exibiu **R$ 0,00** na conferência final. As três regras de teste foram desabilitadas e a permissão, a credencial e a identidade temporárias foram removidas. O ensaio foi executado no Azure, sem acesso à VPS. [Registro do laboratório](ROADMAP-PTBR.md#pendências-do-escritório)
- **Preparação comercial.** A leitura agregada de sete dias de SSH da VPS confirmou a base de volume do piloto. A primeira estimativa foi **R$ 67,33/mês**, com teto de **R$ 70/mês**. O suporte do Azure confirmou o recebimento do chamado de inscrição Pay-As-You-Go. A aceitação comercial mantém critérios próprios. [Medição, premissas e aceite](SENTINEL-PRODUCAO.md#orçamento-e-primeiro-evento-real)

## Sentinel em 09/12

O coletor da VPS envia eventos SSH sanitizados e um heartbeat a cada cinco minutos. O Sentinel avalia três falhas distintas em cinco minutos e mais de 15 minutos sem um heartbeat válido. As regras temporárias de homologação foram desabilitadas depois de ambos os disparos aparecerem em `SecurityAlert`. No pré-voo da fonte real, apareceram seis heartbeats em 30 minutos e zero condições de alerta. Com o limite de ingestão na origem, a projeção do piloto é **R$ 66,60/mês** com a VPS, antes de impostos e outros medidores. [Regras, evidências e reversão](RUNBOOK-DETECCAO-SSH.md#alertas-da-vps-no-piloto-do-azure-for-students)

## Operação de segurança para sites de clientes

A arquitetura da VELAR serve de referência para uma operação gerenciada. O mesmo conjunto de controles vale para um site hospedado pela VELAR e para um site na VPS do cliente. Cada ambiente pode usar componentes equivalentes, com evidências dos controles no aceite.

| Controle | Evidência de aceite |
| --- | --- |
| Borda e acesso | HTTPS verificado, serviços internos em rede privada, firewall e acesso administrativo por chave. |
| Monitoramento | Disponibilidade do site, saúde da VPS e dos serviços, estado dos backups e dono de cada alerta. |
| Recuperação | Cópia externa verificada e restauração isolada com tempo e integridade registrados. |
| Segregação por cliente | Acesso, coleta e consulta limitados ao ambiente autorizado. Num host compartilhado, isolar redes, serviços, credenciais e armazenamento. Para o Sentinel, usar workspace por cliente como referência e avaliar a gestão por acesso delegado. |

### Do laboratório à coleta real no Sentinel

O objetivo é consultar no Azure os logs reais de todas as fontes operacionais e de segurança aprovadas para cada ambiente, com visibilidade por cliente e controle de volume.

1. **Preparar o ambiente operacional da VELAR.** Confirmar a assinatura e o workspace de produção, inventariar os logs e medir o volume de cada fonte. Definir retenção, permissões e limite no coletor antes de habilitar o envio contínuo.
2. **Validar a primeira fonte real.** A coleta de SSH e heartbeat da VPS da VELAR passou no piloto educacional da Azure for Students em 09/12. Os disparos foram confirmados em homologação e a recuperação da condição foi validada em KQL. [Critérios e resultado](RUNBOOK-DETECCAO-SSH.md#alertas-da-vps-no-piloto-do-azure-for-students)
3. **Ampliar a visibilidade por fonte.** Adicionar metadados HTTP do Caddy, eventos de systemd e Docker, backups, firewall e auditoria da aplicação. A coleta de borda da Cloudflare e as fontes de cada cliente passam por aceite próprio. Definir os campos coletados por fonte e remover na origem tokens, cookies, conteúdo de formulários e segredos.
4. **Aplicar o padrão ao primeiro cliente.** Autorizar as fontes, definir acesso e retenção, verificar a separação entre clientes e repetir os testes de monitoramento e recuperação antes de assumir a operação. [Gestão de workspaces do Sentinel por cliente](https://learn.microsoft.com/en-us/azure/lighthouse/how-to/manage-sentinel-workspaces)

## Aceites em aberto

- Validar o reenvio na mesma regra agendada do Sentinel e confirmar a assinatura e o isolamento exigidos para o primeiro cliente. [Runbook de detecção SSH](RUNBOOK-DETECCAO-SSH.md#aceite-no-workspace-isolado-do-sentinel) · [Critérios para produção](SENTINEL-PRODUCAO.md)
- Concluir a observação de sete dias após o reboot e validar o resultado original do restore por outro operador. [Observação pós-reboot](OPERATIONS.md#automatic-zabbix-startup-after-reboot) · [Acompanhamento do reteste](https://github.com/raphaelguterres/velarcyber-website/pull/16)

[Roadmap operacional em português](ROADMAP-PTBR.md) · [Roadmap técnico](ROADMAP.md)
