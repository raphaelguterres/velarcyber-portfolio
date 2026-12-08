# VELAR — Trajetória de engenharia de segurança

## Ponto de controle — 08/12/2026

O laboratório isolado do Sentinel confirmou os alertas agendados do heartbeat e da rajada sintética persistida. A rajada produziu um alerta com três falhas distintas após deduplicar quatro linhas. O piloto com eventos reais segue condicionado à confirmação de uma assinatura comercial e um workspace autorizados. [Plano e estimativa do piloto](PILOTO-SENTINEL-PRODUCAO.md). Na VPS, o SSH público foi bloqueado após validar administração e deploy pelo NetBird. A home da VELAR e o endereço oficial da Fábrica Gamer foram validados em HTTPS. [Registro técnico, evidências e pendências](SESSAO-2026-12-08.md)


[English version](ROADMAP.md) · Consulte o [painel de pendências de segurança](PENDENCIAS-SEGURANCA.md) para acompanhar prioridades, bloqueios e evidências. O [histórico técnico](../CHANGELOG.md) reúne as entregas por data.

## Ponto de controle operacional — 23/11/2026

- [x] **Checklist de segurança 8/8.** A auditoria do Git privado cobriu 96 arquivos da `main`, 307 versões únicas e 165 commits alcançáveis pelas referências revisadas. A revisão não identificou registros de clientes, e o Gitleaks teve zero achados. Os oito itens refletem o escopo e as datas descritos no checklist. [Resultado e escopo](SECURITY.md#security-validation-checklist)
- [x] **Rotina conferida na VPS.** A retenção semanal do Restic terminou com sucesso em 22/11 às 06h00 BRT. O envio B2 de 23/11 terminou às 04h13 BRT. O agente Wazuh no Kali teve ACK recente às 15h10 BRT de 23/11, depois da retomada e do evento confirmado no Indexer. [Backup](SECURITY.md#security-validation-checklist) · [Retomada do Wazuh](CONTINUOUS-MONITORING.md#retomada-da-central-no-kali)

- [x] **Restauração B2 em laboratório.** O snapshot `8bc5fdf3` passou nos seis hashes, na restauração dos bancos e nos testes do portal, do site e da API. O ensaio levou 71,03 s no Ubuntu já provisionado. [Evidência](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)
- [x] **Troca e reversão públicas de DNS/TLS em homologação.** Dois serviços fictícios responderam após a troca e o rollback em 64,3 s e 28,4 s. O Windows observou o HTTP 503 simulado. A checagem automática do 503 pelos dois resolvedores atingiu o tempo limite. O DNS e os túneis de teste foram removidos. [Evidência](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)
- [x] **Disponibilidade pública na revisão de 23/11.** A raiz do site e a saúde da API de leads responderam HTTP 200 com TLS válido.

O [painel de segurança](PENDENCIAS-SEGURANCA.md) tem 6 dos 10 critérios concluídos no escopo registrado. Continuam abertos SEC-03, SEC-05, SEC-06 e SEC-10.

### Próximas pendências operacionais

1. **Recuperação completa da VPS.** Validar o par B2 de longo prazo do cofre e disponibilizar o artefato exato do portal fora da VPS. Reconstruir os serviços em outra origem com credenciais operacionais e medir o tempo e a perda de dados ponta a ponta. [Runbook](DNS-TLS-RECOVERY.md#credenciais-para-uma-recuperação-de-produção)
2. **Continuidade do Zabbix.** O banco dedicado passou na restauração isolada sob demanda em 23/11. Incluir o banco no backup recorrente e restaurar uma cópia retida com a configuração necessária antes de testar a partida após reboot. Confirmar problema e recuperação do ntfy no celular e corrigir o alerta e o medidor associados ao host padrão `Zabbix server`. [Procedimento e evidência](OPERATIONS.md#zabbix-database-backup-and-restore)
3. **Borda Cloudflare.** Fazer a revisão autenticada de Full (strict), regras WAF, DNSSEC e Authenticated Origin Pulls. Registrar as configurações verificadas e homologar mudanças antes de aplicá-las. [Revisão de borda](EDGE-REVIEW.md)
4. **Portal antes de um piloto real.** Exigir MFA para a equipe VELAR, revisar recuperação de conta e revogação de sessões, validar evidências privadas e concluir na VPS o ciclo de devolução para correção e novo reteste com clientes fictícios. [Roadmap privado do portal](https://github.com/raphaelguterres/velar-security-portal/blob/main/ROADMAP.md#7-critérios-obrigatórios-para-produção)

**Dependências e adiamentos.** A proteção obrigatória da `main` ainda está pendente. O painel registra a dependência de elegibilidade do plano GitHub. A segunda VPS do Wazuh e o Object Lock de produção estão adiados. [Painel de segurança](PENDENCIAS-SEGURANCA.md) · [Decisão de backup](BACKUP-B2.md#recovery-credentials-and-object-lock)

## Fase 01 · Presença segura — implementada
- Registrar o domínio da empresa e encaminhar o tráfego pela Cloudflare.
- Configurar HTTPS até a origem e retirar previews e hostnames legados.
- Recusar solicitações diretas ao hostname oficial na origem.

## Fase 02 · Base defensiva da VPS — implementada
- Criar administrador SSH dedicado com autenticação por chave pública.
- Desativar login SSH de root e autenticação por senha.
- Implantar filtro nftables com rollback e inicialização pelo systemd.
- Implantar Fail2ban para SSH, com bloqueios temporários e evidências observadas.
- Triagem da SSHole/CVE-2026-123158 em 17/11: pacote OpenSSH da VPS Ubuntu 24.04 não afetado segundo a Ubuntu; PAM ativo, senha e root desabilitados no `sshd`, nenhum `sshd` nos containers em execução. [Evidência e condições de reabertura](SSHOLE-CVE-2026-123158.md).

## Fase 03 · Endurecimento dos containers — em andamento
- Substituir o Nginx estático por container sem root, com sistema de arquivos somente leitura e sem capabilities.
- Limitar os processos de Caddy e do portal de clientes em Next.js.
- Raiz somente leitura, tmpfs e limites de memória/processos do portal aplicados e testados em produção em 16/11. O PostgreSQL não publica porta; a rede interna contém apenas portal e banco.
- Imagem corrigida do Caddy fixada no CI privado e aplicada após ensaio real de TLS e rollback. Próximo passo: ampliar o isolamento do Caddy e manter as imagens atualizadas.

## Fase 04 · Monitoramento e detecção — em andamento
- Manter painel privado de saúde do SOC, histórico de métricas e ciclo de vida dos incidentes.
- Manter as verificações de HTTPS público e do estado do Fail2ban. A amostra do Zabbix de 23/11 confirmou o serviço ativo.
- Detecção de Caddy/SSH, rotação e autorização administrativa validadas. Logs sanitizados e portal privado publicados e aceitos na VPS.
- O operador confirmou no celular os e-mails de queda e recuperação do UptimeRobot em testes isolados de 19/11/2026. O Zabbix recebeu métricas da VPS e recência dos backups. O Zabbix entregou ao tópico ntfy no teste controlado, com o recebimento no celular pendente. [Ponto de controle](#ponto-de-controle-operacional--23112026)

### Continuidade do Zabbix

- [x] Em 23/11, verificar o SHA-256 e restaurar um dump do banco dedicado em PostgreSQL 17 isolado. A versão do esquema, as 230 tabelas públicas e as contagens de quatro tabelas de configuração conferiram com a origem. O ambiente de produção seguiu em execução e os recursos temporários foram removidos. [Procedimento](OPERATIONS.md#zabbix-database-backup-and-restore)
- [ ] Incluir o banco dedicado do Zabbix na rotina e restaurar uma cópia retida com a configuração necessária. No backup local concluído às 03h27 de 23/11, o manifesto não listava um artefato do Zabbix e o dump PostgreSQL não incluía o banco dedicado.
- [ ] Após validar o backup recorrente, definir e testar a partida do Zabbix após o reboot da VPS.
- [ ] Confirmar no celular do operador o recebimento de problema e recuperação pelo ntfy.
- [ ] Corrigir o alerta e o medidor associados ao host padrão `Zabbix server`.

### Wazuh · recuperação do Kali e migração 24×7

- [x] **23/11/2026:** a raiz do Kali ficou em modo somente leitura no boot e bloqueou o Docker. Após reaplicar a montagem e iniciar o runtime e os contêineres existentes, o Agent da VPS voltou a ficar ativo no Manager. Um evento novo de SSH autorizado foi localizado no Indexer pelo hash. [Retomada da central](CONTINUOUS-MONITORING.md#retomada-da-central-no-kali)
- [ ] **Segunda VPS adiada em 23/11/2026.** A central em uso é a do Kali. Retomar quando a operação independente do PC for necessária, usando a referência de Ubuntu 24.04 LTS, 4 vCPU, 8 GiB de RAM e 50 GB de disco. [Cotações de referência](CONTINUOUS-MONITORING.md#cotação-da-segunda-vps)
- [ ] **Ao retomar:** validar a central por rede privada com agente de teste, migrar o agente da VELAR com rollback preparado e comprovar ingestão, alerta no celular e restauração do backup da central. O aceite da operação 24×7 inclui um ensaio com o Kali e o PC desligados. [Plano de migração](CONTINUOUS-MONITORING.md#plano-executável-após-disponibilizar-o-host)

## Fase 05 · Backup e recuperação — em andamento
- Dumps locais automáticos do PostgreSQL e snapshots consistentes do SQLite de leads.
- Restauração do PostgreSQL em banco temporário isolado comprovada.
- Em 16/11, passaram a restauração isolada de 13 tabelas PostgreSQL e a integridade do SQLite. Os 7,331 segundos medem apenas esse ensaio pequeno, não o tempo de recuperação de todo o serviço.
- Em 17/11, passaram o upload criptografado com Restic/B2, a leitura integral dos dados remotos e a restauração isolada de arquivos, SQLite e PostgreSQL. Timers do backup local, envio remoto e retenção semanal ativos. O primeiro ciclo automático local → B2 foi observado às 03:29/04:16 BRT com checksums e snapshot correspondente. O portal também passou login sintético sobre o dump novo restaurado em PostgreSQL temporário e rede interna. Próximo passo: reconstrução completa em outro host com credenciais operacionais, arquivos e TLS. Veja as [evidências de recuperação](RECOVERY-VALIDATION.md).
- Em 17/11, um PC separado importou o dump copiado da VPS e iniciou o portal em rede isolada, com SQLite íntegro e nenhuma porta publicada.
- Em 18/11, o segundo ciclo agendado entregou o backup `20261118T062216Z` ao B2 como `c013cfa5`. Às 20:31 BRT, o PC restaurou os bancos e validou o portal isolado. Às 20:44 BRT, recuperou também o site e a API de leads. Às 21:39 BRT, a restauração passou no Ubuntu limpo com Docker provisionado do zero, senha recriada para `velar_auth`, HTTPS de laboratório e um lead fictício gravado em tmpfs. Naquele ensaio, a recuperação de credenciais operacionais e o ensaio público ainda estavam pendentes. [Evidências](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo)

- Ainda em 18/11, a troca e a reversão de DNS/TLS passaram em laboratório com dois servidores sintéticos. A reversão recuperou HTTP 200 após uma falha 503 na saúde do destino. O ensaio público em homologação foi realizado em 23/11 e está registrado abaixo. [Ensaio e runbook](DNS-TLS-RECOVERY.md)

- Em 23/11, o ensaio público em homologação confirmou a troca em 64,3 s e a reversão em 28,4 s. O Windows observou HTTP 503 na origem B. O runner atingiu o tempo limite ao tentar confirmar o 503 pelos dois resolvedores. Após a reversão, o CNAME e os dois túneis de teste foram removidos. [Evidências](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)

- Em 23/11, a restauração isolada do snapshot `8bc5fdf3` concluiu em 71,03 s no Ubuntu já provisionado. Os serviços restaurados passaram com credenciais de teste e sem portas publicadas. [Validação](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)

## Fase 06 · Segurança da aplicação e da cadeia de fornecimento - em andamento
- STRIDE e testes negativos de autenticação, autorização e limite de requisições documentados. IP confiável do cliente, MFA, recuperação de acesso e trilhas de auditoria ainda exigem trabalho separado.
- Revisar CSP, abuso da API, regras WAF da Cloudflare e Authenticated Origin Pulls.
- Gitleaks, Semgrep, Trivy com imagem fixada e gate de implantação/configuração passaram e foram integrados. A proteção obrigatória da branch principal do repositório privado ainda depende de um plano GitHub elegível.

## Fase 07 · Inventário de ativos com NetBox — planejada após recuperação e borda
- Modelar a VPS de produção, containers/serviços, redes privadas, faixas de IP autorizadas e VMs do laboratório (Kali e Windows Server) como inventário e fonte de referência IPAM. Registrar responsável, ambiente e cobertura de backup/monitoramento. Não armazenar senhas, chaves privadas nem dados de clientes no NetBox.
- Começar com 30–60 minutos para desenhar o inventário; depois fazer prova de conceito privada de 4–6 horas. Estimar mais 6–10 horas para implantar em host separado com acesso autenticado, backup, atualizações e teste de restauração isolada. Esforço adicional total aproximado: 10–16 horas, conforme escopo e disponibilidade do host.
- Hospedar o NetBox em servidor separado e dimensionado, preservando a VPS de produção de 2 GiB. Manter acesso privado. O aceite exige inventário utilizável e revisado e recuperação testada.
- Executar após o primeiro ciclo automático do B2, a verificação da origem/borda na Cloudflare e as prioridades do portal. O NetBox melhora a gestão de ativos; a telemetria Wazuh e os controles de backup continuam com suas próprias etapas.

## Automação de deploy estático - homologada para execução manual
- Clone privado da `main` criado no PC e 27 testes do helper aprovados em 17/11. Helper root-owned, baseline correspondente ao blob Git, conta `velar-deploy` restrita, chave exclusiva e environment `production` limitado à `main` configurados. O [status](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) da Actions passou. A [publicação](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) controlada da release `44138016819-1` entregou 36 arquivos, passou HTTP interno e HTTPS público e deixou manifest de rollback. O conteúdo havia sido publicado inicialmente de forma manual. Push e PR não publicam automaticamente. [Runbook](../deploy/README.md).

## Comunicação de segurança e continuidade
- A página institucional explica prevenção, cópias externas e restauração testada com limites explícitos. Publicada em 17/11 com checks internos e HTTP público; [fundamentação](SEGURANCA-E-BACKUP.md) e [registro de deploy](STATIC-RELEASE-20261117.md).
- Próximo marco operacional: reconstruir em outro host com credenciais operacionais, arquivos, TLS/DNS e serviços auxiliares; medir tempo e perda de dados observados.

## Estratégia de evidências públicas
Compartilhar qual risco foi tratado, qual controle foi implementado, como ele foi testado e o que ainda falta. Não publicar garantias de segurança, IPs, dados de clientes nem telemetria privada do SOC.

## Estado do backup externo B2 — 17/11/2026
- Bucket privado e chave de aplicação restrita ao bucket configurados. Repositório Restic 0.16.4 inicializado; upload manual retornou `B2_UPLOAD_OK`.
- `restic check --read-data`, restauração isolada e comparação de checksums passaram. A integridade do SQLite e a importação isolada do dump PostgreSQL passaram. O preflight indica `remote_upload=latest_snapshot_verified` para o backup local mais recente naquele momento.
- Timers do backup local e envio diário habilitados. A retenção semanal do Restic (7 últimos, 14 diários, 4 semanais, 3 mensais) passou na primeira execução manual. O B2 mantém versões anteriores dos objetos por 30 dias; Object Lock está desativado.
- Primeiro ciclo agendado local → B2 confirmado em 17/11: backup `20261117T062916Z` íntegro, snapshot remoto `0b8c01a3`, `B2_UPLOAD_OK` e preflight `remote_upload=latest_snapshot_verified`. O login sintético do portal com esse dump passou; recuperação completa da VPS exige outro ensaio.
- Guardar as chaves B2 e a senha Restic fora do GitHub e do chat; manter cópia recuperável da senha fora da VPS. Veja o [runbook](BACKUP-B2.md).

### Object Lock em produção

**Uso interno da VELAR. Informação privada sobre a proteção de dados de clientes.**

Em 23/11/2026, a VELAR priorizou o backup diário criptografado no B2, o monitoramento da recência e testes de restauração isolada. A senha do Restic e a chave B2 de recuperação de somente leitura ficam no cofre fora da VPS.

**Object Lock adiado.** Reavaliar quando o atendimento a clientes depender dos dados desses backups. Em modo Compliance, as versões protegidas ficam bloqueadas contra exclusão durante a retenção, mesmo para quem tem permissão de excluir no bucket. Se a medida voltar ao plano, validar a recuperação e a interação da retenção com a limpeza dos locks, `forget` e `prune` em laboratório antes de qualquer mudança em produção. [Orientação de recuperação](BACKUP-B2.md#recovery-credentials-and-object-lock)

### Teste de Object Lock no laboratório

Ensaio em espera. Retomar com dados fictícios quando a VELAR voltar a avaliar o Object Lock.

- [x] Preparar um bucket B2 privado de laboratório com retenção padrão de um dia e ensaiar `forget`, `prune` e restauração byte a byte com dados fictícios no Restic 0.16.4.
- [ ] Retomar o [teste automatizado no B2](../infra/test_b2_object_lock.py) com uma chave temporária de leitura e gravação exclusiva do bucket de laboratório. Confirmar a retenção de um dia no painel antes da execução. Digitar as credenciais somente nos prompts ocultos do terminal.
- [ ] Confirmar a limpeza dos locks, `forget`, `prune`, integridade e recuperação por ID das versões protegidas e ocultadas. Em 22/11/2026, o painel voltou a mostrar retenção padrão de um dia no bucket privado de laboratório. Uma chave restrita de duas horas foi criada. Duas tentativas pelo terminal receberam HTTP 401 na autenticação. Ambas pararam antes de gravar dados. A credencial emitida pelo painel mostrou `bypassGovernance` e foi descartada para o ensaio. Uma inspeção no formulário com o bucket de laboratório selecionado confirmou que o painel oferece leitura e gravação, somente leitura ou somente gravação, sem seletor individual para `bypassGovernance`. O fluxo local de emissão pela API foi verificado com dados simulados. Aguarda uma credencial emissora existente para criar uma chave de duas horas restrita ao laboratório, sem `bypassGovernance`, e iniciar o teste no B2. Veja o [comando e os critérios de aceite](ROADMAP.md#object-lock-drill-checkpoint).
- [ ] Validar ao vivo o MCP local de autenticação no laboratório. A negociação `stdio` e a recusa a chaves de escopo amplo passaram em testes simulados. O protótipo consulta a API B2 com a chave do Gerenciador de Credenciais do Windows e retorna apenas o estado da autenticação e da retenção.
