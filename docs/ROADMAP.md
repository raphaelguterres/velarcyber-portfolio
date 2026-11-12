# VELAR — Security Engineering Trajectory

## Phase 01 · Secure presence — implemented
- Register the company domain, route traffic through Cloudflare.
- Configure HTTPS to origin, suppress preview and legacy hostnames.
- Deny direct requests to official hostname at the origin.

## Phase 02 · Host defensive baseline — implemented
- Dedicated SSH administrator using public-key login.
- Disable root SSH and password authentication.
- Deploy nftables host filter with rollback and systemd startup.
- Deploy Fail2ban SSH jail with timed bans; observe evidence.

## Phase 03 · Container hardening — in progress
- Replace static Nginx with non-root, read-only, capability-free container.
- Constrain processes for Caddy and Next.js client portal.
- Next: parallel Caddy hardening with TLS persistence, PostgreSQL isolation review, pinned image versions.

## Phase 04 · Monitoring and detection — in progress
- Private SOC health dashboard, metrics history and incident lifecycle.
- Add application HTTP checks and Fail2ban checks.
- Next: controlled detection tests, external alert delivery and independent Wazuh central infrastructure.

## Phase 05 · Backup and recovery — urgent
- Local automated dumps of PostgreSQL and consistent SQLite lead snapshots.
- Validate PostgreSQL restore in separate temporary database.
- Next: encrypted Backblaze B2 Restic backups, retention, key escrow and full isolated disaster recovery.

## Phase 06 · Application / supply-chain security — pending
- Better Auth trusted client IP and rate limiting tests.
- CSP review, API abuse cases, Cloudflare WAF rules and authenticated origin pulls.
- SAST/secret scanning, dependency auditing, IaC test gates and sanitized evidence.

## Public evidence strategy
Share *what risk was addressed, what control was implemented, how it was tested, what remains*, without making security guarantees or exposing IP addresses, customer data or private SOC telemetry.
