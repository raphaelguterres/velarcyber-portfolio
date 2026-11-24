# VELAR CYBER — Institutional Website

**Private production source and defensive engineering documentation** for [velarcyber.com](https://velarcyber.com).

## Repository scope
- `site/` — current institutional website (HTML, CSS, JavaScript, SVG and versioned third-party frontend assets).
- `docs/ARCHITECTURE.md` — production components and network boundaries, with no credentials.
- `docs/SECURITY.md` — implemented controls, verified evidence and outstanding risks.
- `docs/OPERATIONS.md` — safe deployment, rollback, monitoring and recovery workflow.
- `docs/ROADMAP.md` — security-focused implementation trajectory.

**Not included:** the client portal source, PostgreSQL/SQLite databases, API tokens, passwords, SSH keys, configuration secrets, raw SOC logs, backups or customer data. The portal lives in a separate private repository.

## Engineering evidence

- [Histórico consolidado de atualizações](CHANGELOG.md)
- [Restauração do backup e ensaio em Ubuntu limpo](docs/RECOVERY-VALIDATION.md)
- [Ensaio de DNS/TLS e plano de recuperação de credenciais](docs/DNS-TLS-RECOVERY.md)
- [Diário de engenharia e caso para portfólio](docs/SECURITY-ENGINEERING-JOURNAL.md)
- [Telemetria, detecção e resposta](docs/OBSERVABILITY.md)
- [Por que segurança e backup precisam caminhar juntos](docs/SEGURANCA-E-BACKUP.md)
- [Release do site e rollback](docs/STATIC-RELEASE-20261117.md)
- [Deploy estático manual pela Actions](deploy/README.md)
- [Triagem SSHole / OpenSSH na VPS](docs/SSHOLE-CVE-2026-123158.md)

## Production overview
Cloudflare (DNS, reverse proxy, HTTPS/WAF features) -> Caddy on a Stay Cloud VPS -> read-only Nginx static frontend. Contact forms route to a separate localhost-only Python service and SQLite. A separate client portal and PostgreSQL run in Docker.

The 23 November 2026 BRT checkpoint records the isolated B2 restore of snapshot `8bc5fdf3` and public DNS/TLS cutover and rollback on a staging subdomain. The public website and lead API health endpoint returned HTTPS 200 in the review. The full VPS recovery still requires validation of the long-term B2 key pair, the exact release artifact and a measured rebuild with operational credentials. [Security dashboard](docs/PENDENCIAS-SEGURANCA.md) · [Caddy case](docs/VELAR-SEC-001.md) · [Recovery record](docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)

The current production static source, including the mobile presentation and
diagnostic section, was reconciled with main. The continuity copy was deployed
on 17 November with a static-only backup and public smoke checks. The public page explains these controls without exposing private
telemetry or promising complete disaster recovery.

## Segurança e continuidade

Na VELAR, acesso restrito e mudanças verificadas reduzem a chance de incidentes. Os backups têm cópia externa criptografada. Em 23/11, o Ubuntu isolado verificou os seis hashes do snapshot B2, restaurou PostgreSQL e SQLite, iniciou o portal e gravou um lead fictício por HTTPS. O ensaio levou 71,03 segundos a partir da consulta do snapshot com o laboratório já provisionado. [Método e limites](docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)

O site é publicado somente por comando manual na `main`, com conta de deploy dedicada, testes, validação HTTP e cópia para rollback. O [status](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) e a [publicação](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) da release `44138016819-1` passaram. Evidências, limites e próximos passos estão no [roadmap em português](docs/ROADMAP-PTBR.md) e no [painel de segurança](docs/PENDENCIAS-SEGURANCA.md).

## MCP de operações

O [MCP local](infra/MCP-OPERACOES.md) verifica o HTTPS do site e do relatório público e lista as caixas abertas do roadmap. O cliente permite chamar as duas ferramentas em uma execução agendada.

## Local preview
```bash
cd site
python3 -m http.server 8000 --bind 127.0.0.1
```
Open `http://127.0.0.1:8000`. The contact form API needs a configured local backend to work.

## Security principle
All changes must pass review, configuration validation, a production-safe smoke test and rollback planning. Never commit production secrets or customer information.
