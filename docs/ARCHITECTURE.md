# VELAR Cyber — Production Architecture

**Documentation reviewed 5 December 2026.** The co-located Zabbix pilot resumed automatically after the authorized reboot. The Office recorded a fresh reading after 77 seconds. An independent Wazuh central remains open. [Operations evidence](OPERATIONS.md#5-december-2026-automatic-startup-result) · [Wazuh plan](CONTINUOUS-MONITORING.md)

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
          |-- Wazuh Agent (remote Manager through SSH forwarding)
          |-- Private health & incident dashboard (loopback 8765)
          +-- Local database/website backup timers
```

## Infrastructure monitoring with Zabbix

The VPS pilot runs Zabbix alongside the site and portal, with a loopback frontend, dedicated PostgreSQL database and an independent external HTTPS monitor for outage alerts. Agent 2 sends active TLS-PSK checks to the Zabbix Server receiver on `127.0.0.1:10051`. A separate collector provides container states and health without giving Agent 2 access to the Docker socket. The standalone layout below remains an option if the production VPS lacks headroom.

The operations office listens on loopback and uses read-only collectors for Docker totals, backup dates and Zabbix alert totals. The Office's token was provisioned and verified on the monitored Zabbix on 30 November 2026. Its sole permitted API method is `problem.get` and its read access covers only `VELAR VPS`. [Office collection scope](../escritorio/README.md#leitura-agregada-de-uma-vps) · [Token validation](REVISAO-PENDENCIAS-ESCRITORIO.md#escopo-do-token-do-zabbix)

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
- Monitor host resources, approved service and container health signals, backup freshness and public site reachability. Use the current private health dashboard during rollout and keep Wazuh responsible for security events and detections.
- Send operational metrics and alert state only. Keep lead records, form contents, customer data and security event payloads out of Zabbix.
- Follow the [Zabbix rollout and acceptance procedure](OPERATIONS.md#zabbix-rollout-and-acceptance) and track progress in [Phase 04](ROADMAP.md#phase-04--monitoring-and-detection--in-progress).

## Protection boundaries
- Only the website is fronted by Cloudflare. Direct requests to the origin with the official hostname were tested and returned HTTP 403.
- The official site has valid HTTPS on the origin; authenticated origin pulls and complete Cloudflare configuration review remain pending.
- SSH is key-based, direct root login is disabled, and a dedicated administrator account is used.
- The hardened static Nginx runs as UID 101, with a read-only filesystem, dropped capabilities, no privilege escalation and resource limits.
- Portal and PostgreSQL remain separate from this repository and aren't directly exposed to public interfaces.
- Local SOC dashboard is not publicly routed. The Wazuh Agent connection was pending in the 2 December check after removal of the Kali lab. Central delivery and indexing await verification.

## Deployment and recovery boundaries

- GitHub Actions publishes static files only through a manual workflow on the private `main` branch. The production deployment account can invoke the dedicated helper, which validates the archive and maintains rollback state. [Deploy runbook](../deploy/README.md)
- Scheduled snapshots of the local backup go to a private B2 bucket through Restic. The Ubuntu rehearsal opened that repository using a separate read key and restored the databases, website and lead service in a guest with internal Docker networking. The client portal image came from a SHA-256 verified release artifact. [Recovery evidence](RECOVERY-VALIDATION.md)
- The staging DNS/TLS cutover and rollback were verified on 23 November. A full rebuild with operational credentials and a monitoring destination independent of Kali remain open. [Roadmap](ROADMAP-PTBR.md)

## Paths on the VPS (documentation only)
- Site files: `/srv/velar-v2/`
- Caddy configuration: `/srv/velar-institutional/Caddyfile`
- Local backups: `/var/backups/velar/`
- Monitoring: `/opt/velar-monitor/`
- Portal: `/opt/velar/` (separate private project)

Do not place production credentials, server keys, customer records or backup archives in this repository.
