# VELAR Cyber — Production Architecture

**Documentation reviewed 11 December 2026.** The co-located Zabbix pilot resumed automatically after the authorized reboot, with a fresh Office reading after 77 seconds. Since 11 December, Wazuh is the live owner of VPS security events and Sentinel is restricted to the lab, with the VPS collector disabled. The diagram image below is from 9 December and still shows the Sentinel flow. [Operations evidence](OPERATIONS.md#5-december-2026-automatic-startup-result) · [SEC-06 run](CONTINUOUS-MONITORING.md#execução-em-11122026) · [Sentinel lab record](SENTINEL-PRODUCAO.md)

![Arquitetura da VELAR com site e operação privada, monitoramento externo, backups e detecção SSH no Sentinel](img/velar-arquitetura-vps-2026-12-09.png)

Initial production baseline observed on 2026-11-12. The Zabbix pilot was deployed on the shared VPS on 2026-11-18. On 2026-11-24, the private operations office delivered live aggregate readings through a Windows SSH tunnel. The [operations guide](OPERATIONS.md#zabbix-rollout-and-acceptance) records the deployment and open acceptance checks.

```text
Internet -> Cloudflare DNS / TLS / reverse proxy
         -> Stay Cloud VPS (Ubuntu 24.04)
          |-- host nftables firewall + Fail2ban SSH
          |-- Caddy reverse proxy 80/443
          |    |-- Hardened Nginx static site (loopback 8091)
          |    +-- Python lead API / SQLite (loopback 8090)
          |-- Next.js client portal (loopback 3000, separate repository)
          |    +-- PostgreSQL 17 on internal Docker network
          |-- Private operations office (access through SSH)
          |-- Zabbix Agent 2 -> co-located Zabbix and dedicated PostgreSQL
          |-- Local backup timers -> Restic -> private Backblaze B2
          |-- Wazuh agent -> NetBird -> temporary Wazuh central (Azure, SEC-06)
          +-- Sentinel collector (disabled 11 Dec 2026; lab only)
```

## Infrastructure monitoring with Zabbix

The VPS pilot runs Zabbix alongside the site and portal, with a loopback frontend, dedicated PostgreSQL database and an independent external HTTPS monitor for outage alerts. Agent 2 sends active TLS-PSK checks to the Zabbix Server receiver on `127.0.0.1:10051`. A separate collector provides container states and health without giving Agent 2 access to the Docker socket. The standalone layout below remains an option if the production VPS lacks headroom.

The operations office listens on loopback and uses read-only collectors for Docker totals, backup dates and Zabbix alert totals. The Office's token was provisioned and verified on the monitored Zabbix on 30 November 2026. Its sole permitted API method is `problem.get` and its read access covers only `VELAR VPS`. [Office collection scope, now the Command Center](../command-center/README.md) · [Token validation](REVISAO-PENDENCIAS-ESCRITORIO.md#escopo-do-token-do-zabbix)

```text
Independent monitoring host
 |-- Zabbix Server + dedicated database
 |-- Private Zabbix frontend for operators
 |-- External HTTPS checks through Cloudflare -> VELAR public site
 +-- Alert delivery through an approved channel

VELAR production VPS (Zabbix Agent 2 active checks)
 -> outbound TLS over a private route -> Zabbix Server
```

- Use an independent monitoring host so public HTTPS checks and alert delivery can continue during a VELAR VPS outage. Keep the frontend and database private and restrict the agent receiver to the private route. Use per-host TLS credentials and avoid an inbound agent listener on the production VPS.
- Monitor host resources, approved service and container health signals, backup freshness and public site reachability. Use the private Office for aggregate operational readings.
- Send operational metrics and alert state only. Keep lead records, form contents, customer data and security event payloads out of Zabbix.
- Follow the [Zabbix rollout and acceptance procedure](OPERATIONS.md#zabbix-rollout-and-acceptance) and track progress in [Phase 04](ROADMAP.md#phase-04--monitoring-and-detection--in-progress).

## External services and private operations

| Flow | Operational scope |
| --- | --- |
| UptimeRobot → public HTTPS through Cloudflare | Independent availability check from outside the VPS. |
| Operator → private NetBird route and key-based SSH → Office | Read-only access to aggregated Zabbix, backup and Docker state. |
| Local timers → Restic → private Backblaze B2 | Encrypted external copies. Retained-copy tests and recovery prerequisites are recorded separately. |
| Cloudflare Analytics → Grafana Cloud | Form `429` counts. Migration has separate acceptance criteria. |
| VPS Wazuh agent → NetBird → Wazuh central | Live security detection since 11 December. The temporary central runs in Azure for Students with no public IP, and NetBird ACLs allow only the VPS on ports 1514–1515 and the operator on 443. |
| VPS SSH journal → sanitized collector → Azure Monitor → Sentinel | Lab only. The collector was disabled on 11 December. It removed usernames, IP addresses and raw messages before upload. |

Until the collector was disabled on 11 December, Sentinel evaluated two rules scoped to `velar-ssh-journal/vps-pilot`. The rules detect three distinct SSH failures in five minutes and a heartbeat absence longer than 15 minutes. The 9 December acceptance recorded scheduled alerts with synthetic events and a return to zero matches when each condition recovered in KQL. The existing Wazuh central connection and commercial Sentinel rollout have separate acceptance criteria. [Alert runbook](RUNBOOK-DETECCAO-SSH.md#alertas-da-vps-no-piloto-do-azure-for-students) · [Backup procedure](BACKUP-B2.md) · [Grafana transition](DECISAO-TELEMETRIA-GRAFANA.md) · [Wazuh plan](CONTINUOUS-MONITORING.md)

## Protection boundaries
- Only the website is fronted by Cloudflare. Direct requests to the origin with the official hostname were tested and returned HTTP 403.
- The official site has valid HTTPS on the origin; authenticated origin pulls and complete Cloudflare configuration review remain pending.
- SSH is key-based, direct root login is disabled, and a dedicated administrator account is used.
- The hardened static Nginx runs as UID 101, with a read-only filesystem, dropped capabilities, no privilege escalation and resource limits. Since 12 December it uses the in-house `velar-nginx:1.30.9-patched` image built from [`infra/Dockerfile.nginx-patched`](../infra/Dockerfile.nginx-patched). [Nginx runbook](RUNBOOK-NGINX-PRODUCAO.md)
- Portal and PostgreSQL remain separate from this repository and aren't directly exposed to public interfaces.
- Local SOC dashboard is not publicly routed. On 11 December, the Wazuh agent connected to the temporary central over NetBird and a real SSH event was indexed. The rest of the SEC-06 acceptance and 24×7 operation remain open. [Accepted risk](PENDENCIAS-SEGURANCA.md#risco-aceito-do-sec-06)

## Paths on the VPS (documentation only)
- Site files: `/srv/velar-v2/`
- Caddy configuration: `/srv/velar-institutional/Caddyfile`
- Local backups: `/var/backups/velar/`
- Monitoring: `/opt/velar-monitor/`
- Portal: `/opt/velar/` (separate private project)

Do not place production credentials, server keys, customer records or backup archives in this repository.
