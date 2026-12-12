# VELAR CYBER — Institutional Website

**Documentation reviewed 11 December 2026.** The architecture covers the production VPS, its external dependencies, live detection with Wazuh and the Sentinel lab.

**Private production source and defensive engineering documentation** for [velarcyber.com](https://velarcyber.com).

## Repository scope
- `site/` — current institutional website (HTML, CSS, JavaScript, SVG and versioned third-party frontend assets).
- [Central de acessos da VELAR](docs/ACESSOS.md), com links dos consoles e o atalho privado do Zabbix e do Escritório.
- [Arquitetura e fronteiras de rede](docs/ARCHITECTURE.md) e [controles de segurança](docs/SECURITY.md).
- [Roadmap histórico da VELAR](docs/ROADMAP-HISTORICO.md), da linha de base de produção à ingestão no Sentinel.
- [Roadmap em português](docs/ROADMAP-PTBR.md) e [roadmap técnico do Escritório e do MCP](docs/ROADMAP.md).
- [Operação, monitoramento e rollback](docs/OPERATIONS.md), [recuperação externa com Restic e B2](docs/BACKUP-B2.md) e [aceite da recuperação do Zabbix](infra/MCP-ZABBIX-RECOVERY.md).
- [Pendências e evidências do Escritório](docs/REVISAO-PENDENCIAS-ESCRITORIO.md), [validação do formulário em homologação](docs/M2-FLUXO-FORMULARIO-AVALIACAO.md) e [revisão técnica do laboratório AWS](docs/M4-REVISAO-TECNICA.md).

- Estudos de caso: [central Wazuh fora do PC (SEC-06)](docs/CASE-CENTRAL-WAZUH-SEC06.md) e [recuperação automática do Zabbix](docs/CASE-CONTINUIDADE-ZABBIX.md).
- Revisões de segurança: [diferencial do PR #32](docs/revisoes/REVISAO-DIFERENCIAL-PR32.md), [sharp-edges do PR #32](docs/revisoes/SHARP-EDGES-PR32.md) e [cadeia de suprimentos do MCP](docs/revisoes/SUPPLY-CHAIN-MCP-OPERACOES-2026-12-11.md). Ferramentas usadas: [mapa das skills do Claude Code](docs/MAPA-SKILLS-CLAUDE-CODE.md).

**Not included:** the client portal source, PostgreSQL/SQLite databases, API tokens, passwords, SSH keys, configuration secrets, raw SOC logs, backups or customer data. The portal lives in a separate private repository.

## Production overview

![Arquitetura da VELAR com a borda Cloudflare, os serviços da VPS, a operação privada, os backups externos e o piloto Sentinel](docs/img/velar-arquitetura-vps-2026-12-09.png)

Cloudflare (DNS, reverse proxy, HTTPS/WAF features) -> Caddy on a Stay Cloud VPS -> read-only Nginx static frontend. Contact forms route to a separate localhost-only Python service and SQLite. A separate client portal and PostgreSQL run in Docker.

The initial production baseline was observed on **2026-11-12**. The documentation records later observations by date and environment, including isolated restore, staging and CI evidence. On **11 December 2026**, the public homepage and report returned HTTP 200 at 22:24 BRT, and the recurring Zabbix backup `20261211T062531Z` was 19 hours old, within the 36-hour limit. Automatic Zabbix startup was verified on 5 December. The security dashboard has six of ten controls complete. [Security status](docs/SECURITY-STATUS.md) · [Roadmap checkpoint](docs/ROADMAP-PTBR.md)

Current operational references include the [technical changelog](CHANGELOG.md), the [security dashboard](docs/PENDENCIAS-SEGURANCA.md) and the separate [client portal roadmap](https://github.com/raphaelguterres/velar-security-portal/blob/main/ROADMAP.md). The portal's published documentation records the tenant flows and the private administrative logs panel. The client area remains a demonstration.

## Monitoring and detection

Zabbix and the private Office cover VPS health, services and backup freshness. UptimeRobot checks the public site from outside the VPS. Since 11 December, Wazuh is the live owner of security events on the VPS. A temporary Wazuh central in Azure for Students, reachable only through NetBird, indexed a real SSH event from the VPS agent in about 1.7 seconds as part of the SEC-06 acceptance. Microsoft Sentinel is kept as a lab: its scheduled SSH rules were validated in December, and the VPS collector was disabled on 11 December. The Grafana Cloud rule for Cloudflare `429` has a separate transition plan. [SEC-06 run](docs/CONTINUOUS-MONITORING.md#execução-em-11122026) · [Sentinel lab record](docs/SENTINEL-PRODUCAO.md) · [Form telemetry proposal](docs/DECISAO-TELEMETRIA-GRAFANA.md)

**Case study · Wazuh central outside the operator's PC (SEC-06).** A temporary Wazuh central on Azure, with no public IP and reachable only through NetBird, indexed a controlled SSH login attempt with a non-existent user on the VPS as rule 5710 in about 2 seconds. [Estudo de caso com evidência](docs/CASE-CENTRAL-WAZUH-SEC06.md)

## Segurança gerenciada para sites de clientes

A arquitetura da VELAR é a referência para sites hospedados pela VELAR ou na VPS do cliente. O Wazuh cobre os eventos de segurança da VPS e o Microsoft Sentinel fica restrito ao laboratório. A expansão comercial e o isolamento por cliente têm critérios de aceite próprios. [Padrão de operação e etapas de produção](docs/ROADMAP-HISTORICO.md#operação-de-segurança-para-sites-de-clientes)

## Stack

Cloudflare at the edge, Caddy and a hardened Nginx on the origin, a loopback Python API with SQLite for the form, and a separate Next.js portal with PostgreSQL, all in digest-pinned Docker Compose. The host runs Ubuntu 24.04 with nftables, Fail2ban and NetBird-only administration. Zabbix, UptimeRobot and ntfy handle availability, Wazuh handles security detection, Restic sends encrypted backups to Backblaze B2, and GitHub Actions runs Semgrep, Gitleaks and Trivy before merge. The reason for each choice is in the [stack table](docs/ROADMAP.md#stack-and-why-each-piece) ([português](docs/ROADMAP-PTBR.md#stack-e-por-que-cada-peça)).

## Local preview
```bash
cd site
python3 -m http.server 8000 --bind 127.0.0.1
```
Open `http://127.0.0.1:8000`. The contact form API needs a configured local backend to work.

## Operations MCP

The [local operations MCP](infra/MCP-OPERACOES.md) checks the public website and lists open roadmap checkboxes from this workspace.

The [VELAR Command Center](command-center/README.md) is the private operations dashboard that replaces the former 2.5D office. It reads Zabbix through a least-privilege API account.

## Security principle
All changes must pass review, configuration validation, a production-safe smoke test and rollback planning. Never commit production secrets or customer information.
