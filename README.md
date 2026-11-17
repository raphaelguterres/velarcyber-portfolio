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

- [Diário de engenharia e caso para portfólio](docs/SECURITY-ENGINEERING-JOURNAL.md)
- [Telemetria, detecção e resposta](docs/OBSERVABILITY.md)
- [Por que segurança e backup precisam caminhar juntos](docs/SEGURANCA-E-BACKUP.md)
- [Release do site e rollback](docs/STATIC-RELEASE-20261117.md)
- [Deploy estático manual pela Actions](deploy/README.md)
- [Triagem SSHole / OpenSSH na VPS](docs/SSHOLE-CVE-2026-123158.md)

## Production overview
Cloudflare (DNS, reverse proxy, HTTPS/WAF features) -> Caddy on a Stay Cloud VPS -> read-only Nginx static frontend. Contact forms route to a separate localhost-only Python service and SQLite. A separate client portal and PostgreSQL run in Docker.

Current validation is recorded through **2026-11-17 (BRT)** in the
[security dashboard](docs/PENDENCIAS-SEGURANCA.md), separating laboratory tests,
production changes and external blockers. The [Caddy case](docs/VELAR-SEC-001.md)
follows triage, private CI distribution, TLS/rollback rehearsal and the verified
production fix. The [recovery record](docs/RECOVERY-VALIDATION.md) documents
local and B2 isolated restores, the first scheduled upload and synthetic
portal login against a restored database. A partial portal and database drill also passed on a separate PC with isolated networking. A full VPS rebuild and independent recovery after losing VPS access remain pending. These are scoped
engineering records, not proof of complete security.

The current production static source, including the mobile presentation and
diagnostic section, was reconciled with main. The continuity copy was deployed
on 17 November with a static-only backup and public smoke checks. The public page explains these controls without exposing private
telemetry or promising complete disaster recovery.

## Segurança e continuidade

Uma aplicação em produção precisa reduzir a chance de incidentes e também conseguir recuperar seus dados e serviço quando um controle falha. Na VELAR, isso se traduz em acesso restrito, alterações verificadas, backup local e externo criptografado, conferência de integridade e ensaios de restauração. O primeiro ciclo automático local → B2 e um login sintético do portal sobre banco restaurado foram validados em 17/11/2026. A reconstrução completa da VPS em outro host ainda é um marco aberto; por isso, não declaramos tempo de recuperação garantido.

O site é publicado somente por comando manual na `main`, com conta de deploy dedicada, testes, validação HTTP e cópia para rollback. O [status](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) e a [publicação](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) da release `44138016819-1` passaram. Evidências, limites e próximos passos estão no [roadmap em português](docs/ROADMAP-PTBR.md) e no [painel de segurança](docs/PENDENCIAS-SEGURANCA.md).

## Local preview
```bash
cd site
python3 -m http.server 8000 --bind 127.0.0.1
```
Open `http://127.0.0.1:8000`. The contact form API needs a configured local backend to work.

## Security principle
All changes must pass review, configuration validation, a production-safe smoke test and rollback planning. Never commit production secrets or customer information.
