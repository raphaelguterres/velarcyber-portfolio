# Blue Team Security Baseline

**VELAR internal use only. Private security documentation about protecting customer data.**

## Production review - 2026-11-18 (BRT)

- Corrected Caddy passed the private CI gate and was applied after verified
  TLS/rollback rehearsal. Cloudflare HTTPS 200 and direct-origin HTTPS 403.
  [Case and scope](VELAR-SEC-001.md).
- Portal hardening is applied: read-only rootfs, tmpfs, 512 MiB and 128 PIDs;
  non-root identity and private bindings preserved. PostgreSQL remained in the
  same healthy container without published ports. Synthetic authentication passed.
  [Production evidence](https://github.com/raphaelguterres/velar-security-portal/blob/f236425/docs/PORTAL-HARDENING.md).
- Scheduled encrypted B2 delivery is active. PostgreSQL, SQLite, the institutional site and the lead API were restored from B2 in the clean Ubuntu lab. The portal passed with a recreated password for its restricted PostgreSQL role. Recovery of production service credentials and a public DNS/TLS cutover and rollback on a separate origin remain open. [Recovery evidence](RECOVERY-VALIDATION.md)
- The admin logs panel runs on the VPS with private SSH access. Acceptance covered authorization for visitors, customers and the operator, receipt of a sanitized event and logout. [Production acceptance](https://github.com/raphaelguterres/velar-security-portal/blob/main/docs/PRODUCTION-SECURITY-LOGS.md)
- The SSHole review found the observed Ubuntu SSH package outside the scope of CVE-2026-123158. SSH password authentication is disabled and an administrative connection by key passed. [SSHole evidence](SSHOLE-CVE-2026-123158.md)
- The Wazuh destination still depends on Kali. Cloudflare account policies require an authenticated review. The last branch rule request was blocked by plan eligibility. [Open checks](PENDENCIAS-SEGURANCA.md)

## Backup and recovery policy - 2026-11-23 (BRT)

- Keep daily encrypted Restic backups in Backblaze B2. Monitor the time since the last successful upload and repeat isolated restore tests. Keep the Restic password and the dedicated read-only B2 recovery key in an access-controlled vault outside the VPS. [Recovery runbook](BACKUP-B2.md#recovery-credentials-and-object-lock)
- Object Lock is deferred. Reassess it when serving customers depends on the data in these backups. Compliance mode protects locked versions against deletion until retention expires, even when a user has deletion permissions. [Roadmap decision](ROADMAP-PTBR.md#object-lock-em-produção)

The current dashboard tracks remaining work. The historical baseline below was observed on 12 November. [Dashboard](PENDENCIAS-SEGURANCA.md) · [Technical history](../CHANGELOG.md)

Evidence-backed implementation record, as of 2026-11-12. **Not a pentest or security certification.**

## Verified safeguards
- Cloudflare path: HTTP 200; direct-origin request for official hostname: HTTP 403.
- TLS on origin and reverse proxy; source access controlled in Caddy.
- Dedicated SSH administrator with key, SSH root login and password authentication disabled.
- Persistent nftables input guard active and enabled; rollback tested, independent console access confirmed by operator. A full reboot persistence test has not been performed.
- Fail2ban SSH jail monitored, 5 attempts per 10 minutes, 60-minute bans.
- Static website: non-root, read-only Nginx with dropped capabilities and resource constraints.
- Caddy and client portal PID limits applied; portal already uses user node, cap-drop ALL, no-new-privileges.
- Database is on Docker internal network; application-facing ports remain in loopback.
- Backups: PostgreSQL logical export, consistent SQLite lead backup, website and selected configs; integrity via SHA-256.
- Isolated PostgreSQL import verified matching 13 application tables and record counts at test time.
- 12-check health monitoring and private incident dashboard running on VPS.

## Historical prioritized gaps - 2026-11-12
1. **High — Offsite backup**: On 12 November the VPS-local backup was the recovery source. Encrypted offsite backups and an isolated restore were subsequently verified. [Recovery evidence](RECOVERY-VALIDATION.md)
2. **High — Origin authentication**: Cloudflare Authenticated Origin Pulls not enabled; IP restrictions alone are not mTLS.
3. **High — SOC independence**: Wazuh central Manager still depends on SSH forwarding to a separate/lab environment.
4. **Medium — Authentication client IP**: Better Auth logged a client-IP fallback; trusted-proxy configuration and controlled test pending.
5. **Medium — Docker**: Caddy isolation/capabilities and PostgreSQL hardening remain under review.
6. **Medium — External notifications**: Email dispatcher staged; provider SMTP credentials and test still pending.
7. **Medium — Recovery**: Full VPS reboot and end-to-end recovery rehearsal not completed.
8. **Medium — Edge controls**: WAF custom rules, DNSSEC and Full(strict) policy need confirmation in Cloudflare dashboard.
9. **Medium — Supply chain**: Pinned image digests, dependency scans, secret scanning and CI gates pending.

## Security validation checklist
```text
[ ] Secrets and customer data absent from repository
[ ] Changes reviewed, tests repeatable and rollback ready
[ ] HTML/CSS/JS and lead API return expected responses
[ ] Cloudflare traffic succeeds and origin bypass is refused
[ ] SSH access and independent recovery route available
[ ] Database, portal and SOC ports not exposed publicly
[ ] Latest B2 upload within the expected interval and isolated restore evidence reviewed
[ ] Fail2ban, Wazuh and incident monitoring healthy
```

Public writing and screenshots must be sanitized: no credentials, raw logs, personal information or customer identifiers.

## Validation note — 2026-11-12 (PostgreSQL/Caddy review)
- Applied a 128-PID limit to the production PostgreSQL 17 container with `docker update`; verified `pg_isready`, portal HTTP 200 and public site HTTP 200 without restart.
- PostgreSQL exposes no host port and attaches to internal Docker networking, but `listen_addresses=*` within the container and `ssl=off` were observed. Evaluate authenticated east-west traffic, Docker membership and internal TLS requirements before changing these settings.
- Caddy uses host networking and persistent certificate volumes. Capability and user changes must be rehearsed in parallel, including TLS issuance/renewal, before replacing the live proxy.
- These changes are runtime-level where applicable. Update deployment manifests before future container recreation to avoid configuration drift.
