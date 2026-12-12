# Histórico técnico da VELAR

**Revisão documental de 12/12/2026.**

As datas usam o horário de Brasília. Cada entrada indica onde o resultado foi observado e aponta para o registro do ensaio ou da mudança.

## 12/12/2026

- O Nginx de produção trocou a tag `nginx:alpine` sem digest (mainline 1.31.8) pela imagem própria `velar-nginx:1.30.9-patched`, construída do Dockerfile do `main`. O candidato respondeu igual à produção em 5 rotas antes da troca, a janela foi de cerca de 0,6 s e o container anterior ficou guardado para reversão. [Runbook do Nginx](docs/RUNBOOK-NGINX-PRODUCAO.md)
- O Dependabot passou a propor só patches do Nginx, depois que o filtro por versão não casou com tags com sufixo, e o gate passou a conferir os pacotes de cada imagem pelos pins do próprio Dockerfile. [PR #45](https://github.com/raphaelguterres/velarcyber-website/pull/45)
- O formulário só confirma o envio com HTTP 201 e `ok: true`, com testes no CI. [PR #42](https://github.com/raphaelguterres/velarcyber-website/pull/42)

## 08/12/2026

- O Log Analytics confirmou a gravação de um heartbeat sintético com o `EventId` preservado, 7min36s após o HTTP `204`. O Sentinel de homologação não apresentou alerta agendado na janela observada. As regras de teste e o acesso temporário foram revertidos, e o Azure mostrou R$ 0,00 ao final. [Evidências e próximos aceites](docs/ROADMAP-HISTORICO.md#sentinel-em-0812)
- O [roadmap histórico](docs/ROADMAP-HISTORICO.md) reúne os marcos desde a linha de base de produção de 12/11 e aponta para a evidência de cada etapa.

## 05/12/2026

| Área | Atualização e resultado | Evidência |
| --- | --- | --- |
| Continuidade | Em reboot autorizado, a unidade iniciou o Zabbix com os contêineres e o volume existentes. A unidade terminou em cerca de 40 s, o Escritório recebeu uma leitura em 77 s e o Agent 2 enviou amostra em 90 s. | [Manutenção](docs/OPERATIONS.md#5-december-2026-automatic-startup-result) |
| Verificação em leitura | Home e relatório HTTP 200 às 03h32 BRT. A cópia com o banco do Zabbix, capturada às 03h26 BRT, estava dentro do limite de 36 horas. | [Roadmap](docs/ROADMAP-PTBR.md) · [MCP de recuperação](infra/MCP-ZABBIX-RECOVERY.md) |

## 03/12/2026

- O alerta SSH do Grafana passou em homologação com 12 eventos fictícios e voltou a Normal. A coleta contínua da VPS permanece em aberto. [Piloto Grafana](infra/grafana-telemetry-pilot/README.md#piloto-de-alerta-de-autenticação-ssh)

## 02/12/2026

- O PR #21 foi integrado à `main` às 23h22 BRT. A mudança atualiza o build e o scan das imagens do CI do Sprint 01. O gate DevSecOps do PR #19 passou após a integração. [PR #21](https://github.com/raphaelguterres/velarcyber-website/pull/21) · [Gate do PR #19](https://github.com/raphaelguterres/velarcyber-website/actions/runs/47019168974)
- O ensaio de Object Lock em B2 recuperou cinco objetos protegidos no bucket de laboratório. [Runbook B2](docs/BACKUP-B2.md#object-lock-compatibility)

## 23/11/2026

**Uso interno da VELAR. Informação privada sobre a proteção de dados de clientes.** A rotina segue com backup diário no B2 e credenciais de recuperação no cofre fora da VPS. A VELAR adiou o Object Lock até que o atendimento a clientes dependa dos dados desses backups. [Roadmap](docs/ROADMAP-PTBR.md#object-lock-em-produção) · [Runbook](docs/BACKUP-B2.md#recovery-credentials-and-object-lock)

| Área | Atualização e resultado | Evidência |
| --- | --- | --- |
| Auditoria do Git privado | O checklist registrou 8 de 8 verificações. A revisão de 96 arquivos da main, 307 conteúdos de arquivo e 165 commits no escopo auditado não identificou registros de clientes nem achados do Gitleaks. | [Checklist e escopo](docs/SECURITY.md#security-validation-checklist) |
| Restauração B2 | O Ubuntu isolado confirmou os seis hashes do snapshot `8bc5fdf3` e validou bancos, portal, site e API de leads em 71,03 s. | [Ensaio](docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) |
| DNS/TLS público | Troca e rollback em homologação em 64,3 s e 28,4 s. O Windows observou o 503 induzido. A confirmação automática do 503 pelos dois resolvedores atingiu o tempo limite. O registro e os túneis foram removidos. | [Ensaio](docs/DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste) |
| Wazuh | A central no Kali retomou o recebimento do agente da VPS e um novo evento SSH autorizado foi confirmado no Indexer. | [Retomada](docs/CONTINUOUS-MONITORING.md#retomada-da-central-no-kali) |

## 18/11/2026

| Área | Atualização e resultado | Evidência |
| --- | --- | --- |
| Backup agendado | Backup local `20261118T062216Z` com integridade confirmada. O envio automático entregou o snapshot B2 `c013cfa5` e o preflight verificou a correspondência. | [Runbook B2](docs/BACKUP-B2.md) |
| Credenciais de recuperação | O Backblaze retornou HTTP 401 para o primeiro par. O validador passou a checar a chave e seu escopo antes de pedir a senha Restic. Um par dedicado de leitura passou e abriu o repositório S3. | [Diagnóstico e resultado](docs/RECOVERY-VALIDATION.md#recuperação-de-bancos-diretamente-do-b2-em-18112026) |
| Restauração direta do B2 | Às 20:31, o PC validou SHA-256, importou PostgreSQL, verificou a integridade do SQLite e iniciou o portal em rede isolada. Às 20:44, o ensaio ampliado restaurou o site e a API de leads e registrou um lead fictício por HTTPS de laboratório. | [Bancos](docs/RECOVERY-VALIDATION.md#recuperação-de-bancos-diretamente-do-b2-em-18112026) · [Site e API](docs/RECOVERY-VALIDATION.md#reconstrução-isolada-do-site-e-leads-em-18112026) |
| Ubuntu limpo | Imagem Ubuntu verificada e importada, Docker provisionado do zero e imagem do portal recuperada de um artefato com SHA-256 e revisão conferidos. O ensaio real passou às 21:39, com senha recriada para `velar_auth` via SCRAM, senha errada rejeitada, site por HTTPS interno e lead fictício gravado. O ajuste de permissões foi testado com um SQLite `0600`. A limpeza do ensaio foi confirmada. | [Registro do Ubuntu limpo](docs/RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo) · [Commit](https://github.com/raphaelguterres/velarcyber-website/commit/6a430a7) |
| Verificação em produção | Site público HTTP 200, release estática `44138016819-1` ativa, baseline e Nginx correspondentes e backup mais recente confirmado no B2. | [Release](docs/STATIC-RELEASE-20261117.md) · [Verificações operacionais](docs/OPERATIONS.md#read-only-health-checks) |
| Troca e reversão de DNS/TLS | Em Ubuntu de laboratório, dois servidores HTTPS sintéticos atenderam o mesmo hostname. DNS mudou de origem e voltou após um HTTP 503 induzido. O cliente também recusou um nome de certificado incompatível. A checagem pública confirmou DNS e HTTPS da produção em modo de leitura. | [Ensaio e procedimento público](docs/DNS-TLS-RECOVERY.md) |

## 17/11/2026

| Área | Atualização e resultado | Evidência |
| --- | --- | --- |
| Backup externo | Primeiro ciclo agendado local e B2 confirmado com `20261117T062916Z` e snapshot `0b8c01a3`. A leitura integral do repositório passou. O backup restaurado coincidiu com a cópia local e passou nas verificações de integridade. | [Runbook B2](docs/BACKUP-B2.md) · [Recuperação](docs/RECOVERY-VALIDATION.md) |
| Portal restaurado | O banco descartável e a imagem do portal passaram em login sintético, página protegida, recusa de senha errada e logout. Também houve um ensaio no PC com os bancos transferidos a partir da VPS. | [Recuperação](docs/RECOVERY-VALIDATION.md) |
| Continuidade e deploy | O site recebeu a seção de segurança e continuidade. A publicação inicial foi manual. Depois, o GitHub Actions publicou a release estática `44138016819-1` com conta dedicada e manifest de rollback. | [Release e rollback](docs/STATIC-RELEASE-20261117.md) · [Workflow manual](deploy/README.md) |
| SSHole | A VPS Ubuntu 24.04 foi classificada fora do escopo da CVE-2026-123158. As checagens observaram glibc, PAM, acesso por chave e ausência de `sshd` nos containers em execução. | [Triagem e limites](docs/SSHOLE-CVE-2026-123158.md) |

## 16/11/2026 e base anterior

| Área | Atualização e resultado | Evidência |
| --- | --- | --- |
| Proxy e supply chain | Gate de código, segredos, imagens e configuração. Imagem corrigida do Caddy testada com TLS e rollback em homologação e promovida à VPS. | [DevSecOps](docs/DEVSECOPS.md) · [Caso VELAR-SEC-001](docs/VELAR-SEC-001.md) |
| Portal privado | Fluxos implantados reconciliados com as 11 migrações. A imagem `56238b6` incorporou a correção do npm e passou na aceitação de acesso administrativo e dos logs sanitizados na VPS. O portal e o PostgreSQL mantiveram a exposição restrita. | [Registro do portal](https://github.com/raphaelguterres/velar-security-portal/blob/main/docs/PRODUCTION-SECURITY-LOGS.md) · [Painel de segurança](docs/PENDENCIAS-SEGURANCA.md) |
| Telemetria | Eventos HTTP sanitizados e detecção de 5xx testados. Os registros de staging documentam ingestão e latência. A operação contínua com o PC desligado depende de central independente. | [Observabilidade](docs/OBSERVABILITY.md) · [Plano Wazuh](docs/CONTINUOUS-MONITORING.md) |
| Recuperação local | Restauração isolada de PostgreSQL confirmada, com 13 tabelas verificadas naquele ensaio e integridade do SQLite. | [Registro de recuperação](docs/RECOVERY-VALIDATION.md) |

## Pendências ativas

- Validar o par B2 de longo prazo, disponibilizar o artefato exato e reconstruir os serviços com credenciais operacionais em outra origem. Medir recuperação e perda de dados ponta a ponta.
- Restaurar em isolamento o banco e a configuração do Zabbix, ensaiar a partida após reboot e confirmar ntfy no celular. Revisar as políticas da Cloudflare e retomar o Wazuh independente quando a operação com o PC desligado for necessária.
- Resolver o enforcement da branch privada. A última consulta documentada recebeu HTTP 403 por elegibilidade do plano. SEC-03, SEC-05, SEC-06 e SEC-10 continuam abertos nos respectivos escopos. [Painel de pendências](docs/PENDENCIAS-SEGURANCA.md)
