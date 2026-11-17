# VELAR — Dashboard de segurança

**Responsável:** Raphael Guterres · **Revisão:** 16/11/2026 (BRT)

O painel acompanha os dez critérios originais. Validação em laboratório não
significa implantação em produção. Riscos residuais continuam registrados.

| Critérios | Concluídos no escopo indicado | Abertos |
| ---: | ---: | ---: |
| 10 | 6 | 4 |

## Estado e evidência

| ID | Prioridade | Pendência | Estado | Evidência e próximo passo |
| --- | --- | --- | --- | --- |
| SEC-01 | P0 | Caddy corrigido no CI | **Concluído** | Digest privado fixado; Gitleaks, Semgrep, Trivy, configuração e gate aprovados no SHA 90fb559. PR #5 integrado à main. [CI](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43993750632). |
| SEC-02 | P0 | Atualizar proxy público | **Validado em produção** | Caddy corrigido promovido às 22:14 BRT após TLS/rollback em homologação. Cloudflare 200, origem externa 403; portal, banco e Wazuh saudáveis. Anterior preservado para rollback. [Caso VELAR-SEC-001](VELAR-SEC-001.md). |
| SEC-03 | P0 | Backup externo e recuperação | Parcial; B2 sem configuração | Restore local real passou: 13 tabelas PostgreSQL, contagens iguais ao dump, SQLite íntegro. Faltam upload criptografado, restore externo e recuperação funcional da aplicação. [Evidência](RECOVERY-VALIDATION.md). |
| SEC-04 | P1 | Integrar base da infraestrutura | **Concluído** | PR #4 revisado, dois checks aprovados e integrado à main no commit ca73c653. PRs #5/#6 agora usam main como base. [PR #4](https://github.com/raphaelguterres/velarcyber-website/pull/4). |
| SEC-05 | P1 | Exigir gate na branch principal | Bloqueado pelo plano | API da proteção de main retornou 403 pedindo plano elegível. Repositório mantido privado. Checks existem, mas o GitHub não obriga sua aprovação para merge. |
| SEC-06 | P1 | Wazuh contínuo e privado | Bloqueado por infraestrutura | Agente conectado; central ainda depende do Kali. VPS tem aproximadamente 2 GiB. Falta host permanente adequado e ensaio com PC desligado. [Plano](CONTINUOUS-MONITORING.md). |
| SEC-07 | P1 | Acesso aos logs administrativos | **Validado em laboratório** | Visitante 401, cliente 403, admin 200; rotação, revogação e logout passaram. Painel ainda não implantado na VPS. [PR do portal](https://github.com/raphaelguterres/velar-security-portal/pull/1), commit 63e75eb. |
| SEC-08 | P1 | Hardening do portal e isolamento do banco | **Validado em produção** | Portal somente leitura, tmpfs 64 MiB, 512 MiB/128 PIDs. Imagem e ambiente preservados; banco no mesmo container, saudável e sem portas públicas. Login, sessão e logout sintéticos passaram. [Evidência](https://github.com/raphaelguterres/velar-security-portal/blob/f236425/docs/PORTAL-HARDENING.md). |
| SEC-09 | P2 | Threat model e testes negativos | **Concluído em homologação** | STRIDE, controles OWASP, autenticação/autorização e rate limiting documentados. Sete grupos de integração, três testes unitários e TypeScript passaram. MFA, recuperação e auditoria permanecem riscos abertos. [Modelo](THREAT-MODEL.md) e [PR do portal](https://github.com/raphaelguterres/velar-security-portal/pull/1). |
| SEC-10 | P2 | Proteção da borda | Parcial; Cloudflare sem sessão | Público HTTPS 200, origem HTTPS direta 403 com TLS validado e CSP restritiva; HSTS ausente. Full(strict), WAF, DNSSEC e AOP não confirmados. [Revisão](EDGE-REVIEW.md). |

## Dependências externas confirmadas

- **B2:** configuração e senha Restic ausentes; navegador está na tela de login. Faltam bucket privado e chave restrita. Segredos entram apenas no ambiente protegido.
- **GitHub:** plano elegível para proteção obrigatória de branch privada.
- **Wazuh:** host permanente com capacidade adequada e administração privada.
- **Cloudflare:** sessão autenticada para conferir e homologar as políticas da zona. O sucesso HTTP não comprova opções do painel.

## Limites e próximos registros

O restore local levou 7,331 s, sem medir recuperação da VPS inteira. O snapshot
tinha aproximadamente 18 h 33 min. O timer externo permanece desabilitado até
upload e restore aprovados. Cada encerramento exige commit ou ensaio reproduzível.

O roadmap técnico e as evidências permanecem no GitHub privado. O site comercial
não recebeu o dashboard técnico. [Roadmap](ROADMAP.md) · [Runbook B2](BACKUP-B2.md).

## Portal: avanço adicional e limite de implantação

As migrações 005–011 e seis verificadores originais foram recuperados para o
Git. Onze migrações e dez verificações SQL reconstruíram um esquema equivalente
ao da VPS, incluindo permissões e RLS. A imagem atual e o novo painel de logs
passaram nos respectivos ensaios. [Reconciliação](https://github.com/raphaelguterres/velar-security-portal/blob/c46d014/docs/SCHEMA-RECONCILIATION.md).

Isso fecha a lacuna de versionamento do esquema. A publicação do código novo
do portal ainda requer revisar o deploy legado e a paridade dos fluxos de
edição/reteste. O painel de logs permanece em homologação; SEC-07 registra
a validação de acesso, e não uma implantação já realizada.
