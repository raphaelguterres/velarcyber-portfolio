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

Validation through **2026-11-18 (BRT)** covers production and recovery. The corrected Caddy passed TLS checks in production. The latest observed scheduled backup reached B2, and the clean Ubuntu lab restored the databases, portal, site and lead API directly from snapshot `c013cfa5`. A full production recovery still requires operational credentials and a public DNS/TLS cutover and rollback rehearsal on a separate origin. [Security dashboard](docs/PENDENCIAS-SEGURANCA.md) · [Caddy case](docs/VELAR-SEC-001.md) · [Recovery record](docs/RECOVERY-VALIDATION.md)

The current production static source, including the mobile presentation and
diagnostic section, was reconciled with main. The continuity copy was deployed
on 17 November with a static-only backup and public smoke checks. The public page explains these controls without exposing private
telemetry or promising complete disaster recovery.

## Segurança e continuidade

Na VELAR, acesso restrito e mudanças verificadas reduzem a chance de incidentes. Backups automáticos com cópia externa criptografada ajudam a recuperar dados e serviço. Em 18/11, o ensaio em Ubuntu limpo conferiu os hashes, restaurou PostgreSQL e SQLite, testou uma nova senha do papel restrito do portal e gravou um lead fictício por HTTPS de laboratório. O teste levou 99,8 segundos com o Ubuntu já provisionado, incluindo a digitação das credenciais de backup. [Método e limites](docs/RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo)

O site é publicado somente por comando manual na `main`, com conta de deploy dedicada, testes, validação HTTP e cópia para rollback. O [status](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) e a [publicação](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) da release `44138016819-1` passaram. Evidências, limites e próximos passos estão no [roadmap em português](docs/ROADMAP-PTBR.md) e no [painel de segurança](docs/PENDENCIAS-SEGURANCA.md).

## Local preview
```bash
cd site
python3 -m http.server 8000 --bind 127.0.0.1
```
Open `http://127.0.0.1:8000`. The contact form API needs a configured local backend to work.

## Security principle
All changes must pass review, configuration validation, a production-safe smoke test and rollback planning. Never commit production secrets or customer information.
