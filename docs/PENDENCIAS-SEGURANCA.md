# VELAR — Dashboard de segurança

**Revisão documental de 05/12/2026.** O painel mantém seis de dez critérios concluídos. Os itens abertos são SEC-03, SEC-05, SEC-06 e SEC-10. A recuperação automática do Zabbix foi comprovada em 05/12. [Roadmap e evidências](ROADMAP-PTBR.md)

**Responsável:** Raphael Guterres · **Checkpoint anterior:** 23/11/2026 (BRT)

O painel acompanha os dez critérios originais. Validação em laboratório não
significa implantação em produção. Riscos residuais continuam registrados.

**Triagem adicional (fora dos dez critérios):** SSHole/CVE-2026-123158 foi classificada como **não aplicável à VPS Ubuntu 24.04 observada**, com PAM ativo, senha SSH desativada e nenhum `sshd` nos containers em execução. Não houve troca de pacote ou reinício do SSH por essa CVE. [Evidências e limites](SSHOLE-CVE-2026-123158.md).

| Critérios | Concluídos no escopo indicado | Abertos |
| ---: | ---: | ---: |
| 10 | 6 | 4 |

## Estado e evidência

| ID | Prioridade | Pendência | Estado | Evidência e próximo passo |
| --- | --- | --- | --- | --- |
| SEC-01 | P0 | Caddy corrigido no CI | **Concluído** | Digest privado fixado; Gitleaks, Semgrep, Trivy, configuração e gate aprovados no SHA 90fb559. PR #5 integrado à main. [CI](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43993750632). |
| SEC-02 | P0 | Atualizar proxy público | **Validado em produção** | Caddy corrigido promovido às 22:14 BRT após TLS/rollback em homologação. Cloudflare 200, origem externa 403; portal, banco e Wazuh saudáveis. Anterior preservado para rollback. [Caso VELAR-SEC-001](VELAR-SEC-001.md). |
| SEC-03 | P0 | Backup externo e recuperação | **Parcial. Restauração isolada e DNS/TLS de homologação comprovados** | O snapshot `8bc5fdf3` passou nos seis hashes e nos testes de PostgreSQL, SQLite, portal, site e API. A troca e o rollback públicos passaram no subdomínio de teste. Faltam validar o par B2 de longo prazo, disponibilizar o artefato exato do portal e reconstruir os serviços com credenciais operacionais em outra origem, com medição ponta a ponta. As metas propostas (RPO de 24 h; RTO de 4 h para site e formulário e de 8 h para portal e Zabbix) e os scripts do ensaio numa VM descartável estão em [RTO e RPO](RTO-RPO.md). [Restauração](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) · [DNS/TLS](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste) |
| SEC-04 | P1 | Integrar base da infraestrutura | **Concluído** | PR #4 revisado, dois checks aprovados e integrado à main no commit ca73c653. PRs #5/#6 agora usam main como base. [PR #4](https://github.com/raphaelguterres/velarcyber-website/pull/4). |
| SEC-05 | P1 | Exigir gate na branch principal | Bloqueado pelo plano no repositório privado | API da proteção de main retornou 403 pedindo plano elegível. Repositório mantido privado. Checks existem, mas o GitHub não obriga sua aprovação para merge. Em 12/12, o repositório público [velarcyber-portfolio](https://github.com/raphaelguterres/velarcyber-portfolio), cópia limpa do privado, recebeu proteção na `main`: PR obrigatório para quem não é administrador, conversas resolvidas, sem force push e sem exclusão. Lá o gate não roda, porque o Actions está desligado (os workflows dependem de recursos do privado), e o administrador mantém o envio direto da sincronização. O critério segue aberto até o gate ser obrigatório no privado. |
| SEC-06 | P1 | Wazuh contínuo e privado | Aceite em andamento em central temporária. Operação 24×7 como risco aceito | A reconexão e a indexação via Kali foram comprovadas em 23/11. Após a retirada do Kali, a checagem de 02/12 encontrou `pending` e nenhum `last_ack`. Em 11/12, a central temporária subiu no Azure for Students (Chile Central), sem IP público e acessível só pelo NetBird. O agente da VPS conectou e um login SSH foi indexado em cerca de 1,7 s. Em 12/12, o alerta da sonda foi comprovado até o ntfy: queda avisada 42 s depois da parada do agente e recuperação 97 s depois da volta. Faltam as 24 horas com o PC desligado, a recriação da central e o encerramento. [Plano da central temporária](CONTINUOUS-MONITORING.md#central-temporária-no-azure-para-o-aceite-do-sec-06) · [Risco aceito](#risco-aceito-do-sec-06) |
| SEC-07 | P1 | Acesso aos logs administrativos | **Validado em produção privada** | Caddy → arquivo sanitizado → portal administrativo funcionando na VPS. No aceite: visitante 401, cliente 403 na API/404 na página, owner autorizado 200, novo evento HTTP visível e logout 401. Arquivo montado somente leitura; acesso operacional por túnel SSH local. [Logs do proxy](CADDY-ACCESS-LOGS.md) e [procedimento do portal](https://github.com/raphaelguterres/velar-security-portal/blob/3514480/docs/SECURITY-LOGS-RELEASE.md). |
| SEC-08 | P1 | Hardening do portal e isolamento do banco | **Validado com a nova imagem em produção** | Release `20261117T023923Z-35786c0d` em estado healthy; npm corrigido na imagem do commit 56238b6, usuário node, raiz somente leitura, capabilities zeradas e NoNewPrivs. PostgreSQL permaneceu no mesmo container, saudável e sem exposição pública. Retidos imagem anterior e backups privados para rollback. Os 38 achados OS residuais estão [triados explicitamente](https://github.com/raphaelguterres/velar-security-portal/blob/3514480/docs/PORTAL-IMAGE-TRIAGE.md). |
| SEC-09 | P2 | Threat model e testes negativos | **Homologação e aceite de acesso concluídos** | Paridade validada em ambiente isolado com onze migrações, dez verificações SQL, oito grupos de integração, 14 Server Actions e oito comandos operacionais, além dos unitários/TypeScript. O aceite real em produção confirmou autorização e logs; a fixture foi removida. MFA, recuperação e auditoria permanecem riscos abertos. [Paridade](https://github.com/raphaelguterres/velar-security-portal/blob/3514480/docs/CODE-RECONCILIATION.md) e [modelo](THREAT-MODEL.md). |
| SEC-10 | P2 | Proteção da borda | **Parcial. Revisão de políticas pendente** | A evidência anterior registra HTTPS 200 via Cloudflare, recusa 403 do acesso direto à origem e HSTS ausente na amostra. O acesso autenticado à zona foi usado no ensaio de homologação de 23/11. Full (strict), WAF, DNSSEC e Authenticated Origin Pulls ainda precisam de revisão. [Revisão](EDGE-REVIEW.md) |

## Dependências externas confirmadas

**SEC-03, ensaio adicional em 17/11:** o mesmo dump e SQLite foram copiados com SHA-256 conferido para um PC autorizado. O portal iniciou sobre PostgreSQL 17 restaurado em rede Docker interna, retornou HTTP 200 e redirecionou visitante sem sessão; o SQLite passou integridade. Os recursos temporários foram removidos. Como a transferência ainda dependeu da VPS e não incluiu credenciais operacionais, leads e TLS/DNS, o critério permanece **parcial**. [Método e limites](RECOVERY-VALIDATION.md).

**SEC-03, recuperação direta em 18/11:** o PC e o Ubuntu limpo restauraram PostgreSQL, SQLite, site e API de leads do snapshot B2 `c013cfa5`, com SHA-256 aprovado, portal isolado e um lead fictício persistido por HTTPS de laboratório. No Ubuntu limpo, o portal usou uma senha recriada para `velar_auth`. Na rodada de 18/11, as credenciais operacionais e a troca pública ainda estavam pendentes. [Evidência](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo)

- **Recuperação completa:** o backup B2, a restauração em Ubuntu isolado e a troca e reversão de DNS/TLS em homologação passaram. Para a recuperação integral, faltam o par B2 de longo prazo validado, o artefato exato, as credenciais operacionais e a reconstrução medida em outra origem. Em 23/11, o Object Lock foi adiado. **Uso interno da VELAR. Informação privada sobre a proteção de dados de clientes.** A rotina prioriza backup diário e restauração testada. As credenciais de recuperação B2 e Restic ficam no cofre fora da VPS. Reavaliar Object Lock quando o atendimento a clientes depender desses dados. [Orientação de recuperação](BACKUP-B2.md#recovery-credentials-and-object-lock)
- **GitHub:** plano elegível para proteção obrigatória de branch privada.
- **Wazuh:** a VM temporária do SEC-06 roda no Azure for Students com orçamento de US$ 15 e deve ser apagada ao fim do aceite. A central permanente depende de um host dedicado, conforme o risco aceito abaixo.
- **Cloudflare:** revisar as políticas da zona em sessão autenticada e homologar mudanças antes de aplicar. O ensaio no subdomínio registrou o comportamento de DNS/TLS de teste.

## Risco aceito do SEC-06

**Aceito por Raphael Guterres em 11/12/2026.** A VELAR opera sem central Wazuh permanente. O agente continua instalado na VPS, mas sem um Manager recebendo eventos fora das janelas de teste.

| Campo | Registro |
| --- | --- |
| Risco | Um ataque ou uma falha na VPS fora de uma janela de teste não gera evento indexado nem alerta de segurança do Wazuh. A investigação depende dos logs locais da VPS e do backup. |
| Motivo | A VPS do site tem 2 vCPU e cerca de 2 GiB de RAM. O quickstart do Wazuh recomenda 4 vCPU e 8 GiB para a central. Instalar no mesmo host poria o site, o portal e o banco em risco de falta de memória. Um host dedicado tem custo recorrente sem cliente que o justifique nesta fase. [Capacidade e cotações](CONTINUOUS-MONITORING.md#cotação-da-segunda-vps) |
| Controles compensatórios em vigor | SSH público fechado desde 08/12, com administração só pelo NetBird. Login SSH por chave e senha desativada. Fail2ban e firewall da VPS ativos. Zabbix com saúde da VPS e recência dos backups, com avisos pelo ntfy. Cópia externa no B2 com Restic. |
| Controle compensatório a implantar | Alerta do Zabbix quando o `wazuh-agent` parar. A sonda instalada em 11/12 também alerta quando a conexão sai de `connected`. Depois do encerramento da central, o gatilho deve passar a olhar só o serviço, para não disparar no estado `pending` conhecido. |
| Validação da capacidade | O aceite do SEC-06 em [central temporária](CONTINUOUS-MONITORING.md#central-temporária-no-azure-para-o-aceite-do-sec-06) comprova que a coleta, os alertas e a recuperação funcionam fora do PC. A configuração fica guardada para recriar a central. |
| Gatilhos de revisão | O primeiro cliente com dados sob responsabilidade da VELAR, um incidente de segurança na VPS ou a revisão trimestral em 11/03/2027, o que vier primeiro. |
| Ao revisar | Contratar host dedicado, recriar a central a partir da configuração guardada e repetir as etapas 3 a 6 do plano. |

## Limites e próximos registros

- O ensaio público do SEC-03 confirmou troca e rollback pelos dois resolvedores. O Windows observou o HTTP 503 simulado e o runner atingiu o tempo limite na confirmação do 503 pelos dois resolvedores. [Ensaio e critérios](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)

O restore local de 16/11 levou 7,331 s, sem medir recuperação da VPS inteira.
O snapshot tinha aproximadamente 18 h 33 min naquele ensaio. Em 17/11, upload e restore externos passaram. O primeiro ciclo automático
local → B2 também passou às 03:29/04:16 BRT, com snapshot remoto correspondente. Cada encerramento exige commit ou
ensaio reproduzível.

Na checagem adicional após o release, um cliente HTTP (`urllib`) recebeu 403;
requisições com `http.client` pela VPS, inclusive com query nova, e pelo PC
retornaram 200. Não foi identificada a regra responsável pela diferença nem
alterada a proteção da borda. Esses resultados não comprovam a configuração
do painel Cloudflare e não representam falha do portal privado.

O roadmap técnico e as evidências permanecem no GitHub privado. O site comercial
não recebeu o dashboard técnico. [Roadmap](ROADMAP.md) · [Runbook B2](BACKUP-B2.md).

## Portal: paridade e publicação privada verificadas

As migrações 005–011 e seis verificadores originais foram recuperados para o
Git. Onze migrações e dez verificações SQL reconstruíram um esquema equivalente
ao da VPS, incluindo permissões e RLS. A imagem atual e o novo painel de logs
passaram nos respectivos ensaios. [Reconciliação](https://github.com/raphaelguterres/velar-security-portal/blob/c46d014/docs/SCHEMA-RECONCILIATION.md).

A reconciliação fechou a lacuna do esquema e também recuperou a gestão de
achados, edição, comentários e retestes a partir das fontes originais verificadas.
O npm global foi atualizado para 11.21.2 e os comandos operacionais foram
preservados. Os dois deploys legados foram bloqueados antes de upload, Docker
ou DDL; o processo novo não reaplicou migrações nem recriou o banco.

A publicação privada da imagem do commit `56238b6` foi confirmada em
16/11/2026, com verificação final às **23:45:23 BRT**, pelo change
`20261117T023923Z-35786c0d`. O processo independente
do SSH transitou por queued/applying/healthy em 10,52 segundos, incluindo
aceite de autenticação, autorização, evento novo e limpeza da conta comum
temporária. Esse intervalo descreve a aplicação e os checks, não uma medição
independente de indisponibilidade.

| Identidade da imagem aplicada | SHA-256 |
| --- | --- |
| Configuração OCI | `4942212bcdc9def321488cc71528881d41c4b6f38f1572d34b143bae8f7c5b83` |
| Manifesto canônico / ID no runtime | `fb0334dc68ddfd0e0279fae7fec734adf08666c30d225d9f5a82d7c44d5a1ee7` |
| Arquivo de transporte | `532d545fd3aa477499d0a24b31433228a888128f379657cc4eee419b3f417a1a` |

A [evidência estruturada de produção](https://github.com/raphaelguterres/velar-security-portal/blob/main/docs/evidence/production-portal-20261116.json)
confirma o banco preservado e saudável, smoke anterior de login aprovado,
capabilities zeradas, NoNewPrivs, raiz e mount de logs somente leitura,
publicação apenas em loopback e guarda de rollback inativa após sucesso.
A amostra final continha 17 eventos sanitizados e a consulta HTTPS pública
retornou 200.

O arquivo de logs contém apenas a telemetria permitida e metadados básicos do
logger; o portal recebe uma projeção de quatro campos. Certificados, outros logs
e socket Docker não são montados no portal. A conta operacional autorizada usa
tenant interno separado e a administração continua acessível por SSH, sem
publicar a porta do portal na internet.

A contagem permanece **6 de 10 critérios no escopo indicado**: SEC-07 já era
contado como validado em laboratório e agora tem evidência de produção. As
quatro frentes abertas são recuperação completa da VPS,
plano GitHub, host permanente do Wazuh e configuração autenticada do Cloudflare.

O scan final resolveu os seis achados corrigíveis do npm, mas conservou **38
ocorrências OS (37 HIGH e 1 CRITICAL, 11 CVEs)** sem versão corrigida reportada
para a série examinada. O alcance e as pré-condições foram analisados; isso
não equivale a uma imagem sem vulnerabilidades. A [triagem privada](https://github.com/raphaelguterres/velar-security-portal/blob/3514480/docs/PORTAL-IMAGE-TRIAGE.md)
registra as limitações, os controles e os critérios de reabertura. Backup externo foi validado em restore isolado; recuperação completa da
aplicação segue pendente, independentemente do sucesso do portal.
