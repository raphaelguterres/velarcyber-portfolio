# VELAR Cyber — Production Architecture

Production topology observed on 12 November, with deployment and recovery updates through 18 November 2026 (BRT).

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

## Protection boundaries
- Only the website is fronted by Cloudflare. Direct requests to the origin with the official hostname were tested and returned HTTP 403.
- The official site has valid HTTPS on the origin; authenticated origin pulls and complete Cloudflare configuration review remain pending.
- SSH is key-based, direct root login is disabled, and a dedicated administrator account is used.
- The hardened static Nginx runs as UID 101, with a read-only filesystem, dropped capabilities, no privilege escalation and resource limits.
- Portal and PostgreSQL remain separate from this repository and aren't directly exposed to public interfaces.
- Local SOC dashboard is not publicly routed. Wazuh Agent depends on the lab tunnel for central event delivery.

## Deployment and recovery boundaries

- GitHub Actions publishes static files only through a manual workflow on the private `main` branch. The production deployment account can invoke the dedicated helper, which validates the archive and maintains rollback state. [Deploy runbook](../deploy/README.md)
- Scheduled snapshots of the local backup go to a private B2 bucket through Restic. The Ubuntu rehearsal opened that repository using a separate read key and restored the databases, website and lead service in a guest with internal Docker networking. The client portal image came from a SHA-256 verified release artifact. [Recovery evidence](RECOVERY-VALIDATION.md)
- Public DNS/TLS cutover and rollback on a separate origin, production credential recovery and a monitoring destination independent of Kali remain open. [Roadmap](ROADMAP-PTBR.md)

## Paths on the VPS (documentation only)
- Site files: `/srv/velar-v2/`
- Caddy configuration: `/srv/velar-institutional/Caddyfile`
- Local backups: `/var/backups/velar/`
- Monitoring: `/opt/velar-monitor/`
- Portal: `/opt/velar/` (separate private project)

Do not place production credentials, server keys, customer records or backup archives in this repository.
