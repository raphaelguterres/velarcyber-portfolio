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

## Production overview
Cloudflare (DNS, reverse proxy, HTTPS/WAF features) -> Caddy on a Stay Cloud VPS -> read-only Nginx static frontend. Contact forms route to a separate localhost-only Python service and SQLite. A separate client portal and PostgreSQL run in Docker.

The repo is an **audited snapshot of source files**, not an infrastructure deployment or proof of complete security. State described in the docs reflects the verification recorded on **2026-11-12**.

## Local preview
```bash
cd site
python3 -m http.server 8000 --bind 127.0.0.1
```
Open `http://127.0.0.1:8000`. The contact form API needs a configured local backend to work.

## Security principle
All changes must pass review, configuration validation, a production-safe smoke test and rollback planning. Never commit production secrets or customer information.
