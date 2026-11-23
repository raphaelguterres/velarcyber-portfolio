# VELAR — Dashboard de segurança

**Responsável:** Raphael Guterres · **Revisão:** 18/11/2026 (BRT)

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
| SEC-03 | P0 | Backup externo e recuperação | **Parcial. Restauração em Ubuntu limpo validada** | Ciclo local e B2 verificado. O snapshot `c013cfa5` restaurou PostgreSQL, SQLite, portal, site e API de leads em Ubuntu limpo. A senha recriada de `velar_auth` passou via SCRAM e um lead fictício foi salvo por HTTPS de laboratório. Faltam credenciais operacionais de produção e ensaio de troca e reversão de DNS/TLS público em origem separada. [Evidência](RECOVERY-VALIDATION.md) |
| SEC-04 | P1 | Integrar base da infraestrutura | **Concluído** | PR #4 revisado, dois checks aprovados e integrado à main no commit ca73c653. PRs #5/#6 agora usam main como base. [PR #4](https://github.com/raphaelguterres/velarcyber-website/pull/4). |
| SEC-05 | P1 | Exigir gate na branch principal | Bloqueado pelo plano | API da proteção de main retornou 403 pedindo plano elegível. Repositório mantido privado. Checks existem, mas o GitHub não obriga sua aprovação para merge. |
| SEC-06 | P1 | Wazuh contínuo e privado | Segunda VPS adiada | A reconexão pelo Kali e um novo evento no Indexer foram comprovados em 23/11. Retomar a implantação independente quando a operação com o PC desligado for necessária. [Retomada e plano](CONTINUOUS-MONITORING.md) |
| SEC-07 | P1 | Acesso aos logs administrativos | **Validado em produção privada** | Caddy → arquivo sanitizado → portal administrativo funcionando na VPS. No aceite: visitante 401, cliente 403 na API/404 na página, owner autorizado 200, novo evento HTTP visível e logout 401. Arquivo montado somente leitura; acesso operacional por túnel SSH local. [Logs do proxy](CADDY-ACCESS-LOGS.md) e [procedimento do portal](https://github.com/raphaelguterres/velar-security-portal/blob/3514480/docs/SECURITY-LOGS-RELEASE.md). |
| SEC-08 | P1 | Hardening do portal e isolamento do banco | **Validado com a nova imagem em produção** | Release `20261117T023923Z-35786c0d` em estado healthy; npm corrigido na imagem do commit 56238b6, usuário node, raiz somente leitura, capabilities zeradas e NoNewPrivs. PostgreSQL permaneceu no mesmo container, saudável e sem exposição pública. Retidos imagem anterior e backups privados para rollback. Os 38 achados OS residuais estão [triados explicitamente](https://github.com/raphaelguterres/velar-security-portal/blob/3514480/docs/PORTAL-IMAGE-TRIAGE.md). |
| SEC-09 | P2 | Threat model e testes negativos | **Homologação e aceite de acesso concluídos** | Paridade validada em ambiente isolado com onze migrações, dez verificações SQL, oito grupos de integração, 14 Server Actions e oito comandos operacionais, além dos unitários/TypeScript. O aceite real em produção confirmou autorização e logs; a fixture foi removida. MFA, recuperação e auditoria permanecem riscos abertos. [Paridade](https://github.com/raphaelguterres/velar-security-portal/blob/3514480/docs/CODE-RECONCILIATION.md) e [modelo](THREAT-MODEL.md). |
| SEC-10 | P2 | Proteção da borda | Parcial; Cloudflare sem sessão | Às 23:43 BRT, GETs pela VPS e pelo PC retornaram HTTPS 200 via Cloudflare; origem externa direta 403 havia sido confirmada às 23:21. A revisão registrou CSP restritiva e HSTS ausente. Full(strict), WAF, DNSSEC e AOP não confirmados. [Revisão](EDGE-REVIEW.md). |

## Dependências externas confirmadas

**SEC-03, ensaio adicional em 17/11:** o mesmo dump e SQLite foram copiados com SHA-256 conferido para um PC autorizado. O portal iniciou sobre PostgreSQL 17 restaurado em rede Docker interna, retornou HTTP 200 e redirecionou visitante sem sessão; o SQLite passou integridade. Os recursos temporários foram removidos. Como a transferência ainda dependeu da VPS e não incluiu credenciais operacionais, leads e TLS/DNS, o critério permanece **parcial**. [Método e limites](RECOVERY-VALIDATION.md).

**SEC-03, recuperação direta em 18/11:** o PC e o Ubuntu limpo restauraram PostgreSQL, SQLite, site e API de leads do snapshot B2 `c013cfa5`, com SHA-256 aprovado, portal isolado e um lead fictício persistido por HTTPS de laboratório. No Ubuntu limpo, o portal usou uma senha recriada para `velar_auth`. A recuperação das credenciais de produção e a troca e reversão de DNS/TLS público numa origem separada seguem pendentes. [Evidência](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo)

- **Recuperação completa:** o backup B2 e a restauração direta em Ubuntu limpo passaram. Permanecem abertas a recuperação das credenciais de produção e a troca e reversão de DNS/TLS público. Em 23/11, o Object Lock foi adiado. **Uso interno da VELAR. Informação privada sobre a proteção de dados de clientes.** A rotina prioriza backup diário e restauração testada. As credenciais de recuperação B2 e Restic ficam no cofre fora da VPS. Reavaliar Object Lock quando o atendimento a clientes depender desses dados. [Orientação de recuperação](BACKUP-B2.md#recovery-credentials-and-object-lock)
- **GitHub:** plano elegível para proteção obrigatória de branch privada.
- **Wazuh:** para retomar a central independente, selecionar um host permanente com capacidade adequada e administração privada.
- **Cloudflare:** sessão autenticada para conferir e homologar as políticas da zona. O sucesso HTTP não comprova opções do painel.

## Limites e próximos registros

- O SEC-03 passou no ensaio local de troca de DNS e reversão após HTTP 503 com validação de nome TLS. A troca pública e as credenciais operacionais seguem pendentes. [Ensaio e critérios](DNS-TLS-RECOVERY.md)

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
