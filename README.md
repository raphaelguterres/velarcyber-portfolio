# VELAR CYBER — Institutional Website

**Documentation reviewed 8 December 2026.** Production observations and open acceptance criteria are summarized below.

**Private production source and defensive engineering documentation** for [velarcyber.com](https://velarcyber.com).

## Repository scope
- `site/` — current institutional website (HTML, CSS, JavaScript, SVG and versioned third-party frontend assets).
- [Arquitetura e fronteiras de rede](docs/ARCHITECTURE.md) e [controles de segurança](docs/SECURITY.md).
- [Roadmap em português](docs/ROADMAP-PTBR.md) e [roadmap técnico do Escritório e do MCP](docs/ROADMAP.md).
- [Operação, monitoramento e rollback](docs/OPERATIONS.md), [recuperação externa com Restic e B2](docs/BACKUP-B2.md) e [aceite da recuperação do Zabbix](infra/MCP-ZABBIX-RECOVERY.md).
- [Pendências e evidências do Escritório](docs/REVISAO-PENDENCIAS-ESCRITORIO.md), [validação do formulário em homologação](docs/M2-FLUXO-FORMULARIO-AVALIACAO.md) e [revisão técnica do laboratório AWS](docs/M4-REVISAO-TECNICA.md).

**Not included:** the client portal source, PostgreSQL/SQLite databases, API tokens, passwords, SSH keys, configuration secrets, raw SOC logs, backups or customer data. The portal lives in a separate private repository.

## Production overview

![Diagrama da VPS da VELAR com o fluxo do site, o acesso privado, os backups externos e o laboratório Azure](docs/img/velar-arquitetura-vps-2026-12-08.png)
Cloudflare (DNS, reverse proxy, HTTPS/WAF features) -> Caddy on a Stay Cloud VPS -> read-only Nginx static frontend. Contact forms route to a separate localhost-only Python service and SQLite. A separate client portal and PostgreSQL run in Docker.

The initial production baseline was observed on **2026-11-12**. The documentation records later observations by date and environment, including isolated restore, staging and CI evidence. On **5 December 2026**, the public homepage and report returned HTTP 200 at 03:32 BRT. The recurring Zabbix backup was within the 36-hour limit. The automatic startup test produced a fresh Office reading 77 seconds after boot. The operations checklist has four open items, and the security dashboard has six of ten controls complete. [Security status](docs/SECURITY-STATUS.md) · [Roadmap checkpoint](docs/ROADMAP-PTBR.md)

Current operational references include the [technical changelog](CHANGELOG.md), the [security dashboard](docs/PENDENCIAS-SEGURANCA.md) and the separate [client portal roadmap](https://github.com/raphaelguterres/velar-security-portal/blob/main/ROADMAP.md). The portal's published documentation records the tenant flows and the private administrative logs panel. The client area remains a demonstration.

## Project timeline

The [VELAR roadmap history](docs/ROADMAP-HISTORICO.md) begins with the 12 November production baseline and records the changes through the 8 December Sentinel lab.

## Monitoring and detection

Zabbix and the private Office cover VPS health, services and backup freshness. On 8 December, a synthetic SSH collector heartbeat was persisted in an isolated Microsoft Sentinel workspace. Log Analytics showed the original event ID and source timestamp 7m36s after API acceptance. The native scheduled alert and continuous VPS ingestion remain open. The Grafana Cloud rule for Cloudflare `429` has its own transition criteria. [Sentinel lab evidence](infra/grafana-telemetry-pilot/siem/README.md#ingestão-persistida-e-agendamento-em-08122026) · [Production readiness](docs/SENTINEL-PRODUCAO.md) · [Form telemetry proposal](docs/DECISAO-TELEMETRIA-GRAFANA.md)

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

## Segurança e continuidade

Na VELAR, acesso restrito e mudanças verificadas reduzem a chance de incidentes. Os backups têm cópia externa criptografada. Em 23/11, o Ubuntu isolado verificou os seis hashes do snapshot B2, restaurou PostgreSQL e SQLite, iniciou o portal e gravou um lead fictício por HTTPS. O ensaio levou 71,03 segundos a partir da consulta do snapshot com o laboratório já provisionado. [Método e limites](docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)

O site é publicado somente por comando manual na `main`, com conta de deploy dedicada, testes, validação HTTP e cópia para rollback. O [status](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) e a [publicação](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) da release `44138016819-1` passaram. Evidências, limites e próximos passos estão no [roadmap em português](docs/ROADMAP-PTBR.md) e no [painel de segurança](docs/PENDENCIAS-SEGURANCA.md).

## Segurança gerenciada para sites de clientes

A arquitetura da VELAR é a referência para sites hospedados pela VELAR ou na VPS do cliente. A entrega inclui controles de acesso, monitoramento, backup e recuperação verificável. O objetivo é operar o Microsoft Sentinel com logs reais e acesso isolado por cliente, começando pela VPS da VELAR. [Padrão de operação e etapas de produção](docs/ROADMAP-HISTORICO.md#operação-de-segurança-para-sites-de-clientes)

## Local preview
```bash
cd site
python3 -m http.server 8000 --bind 127.0.0.1
```
Open `http://127.0.0.1:8000`. The contact form API needs a configured local backend to work.

## Operations MCP

The [local operations MCP](infra/MCP-OPERACOES.md) checks the public website and lists open roadmap checkboxes from this workspace.

The [private 2.5D operations office](escritorio/README.md) brings the security roadmap and connected telemetry together in a live dashboard.

## Security principle
All changes must pass review, configuration validation, a production-safe smoke test and rollback planning. Never commit production secrets or customer information.
