# VELAR — Security Engineering Trajectory

Consulte o [dashboard de pendências de segurança](PENDENCIAS-SEGURANCA.md) para acompanhar prioridades, bloqueios e evidências.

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
- Portal read-only rootfs, tmpfs and memory/PID limits applied and tested in production on 16/11. PostgreSQL has no published port; its internal network contains only the portal and database.
- Corrected Caddy image pinned in private CI and applied after real TLS/rollback rehearsal. Next: additional Caddy isolation and continued image maintenance.

## Phase 04 · Monitoring and detection — in progress
- Private SOC health dashboard, metrics history and incident lifecycle.
- Add application HTTP checks and Fail2ban checks.
- Caddy/SSH detection, rotation and admin authorization validated in the lab. Next: permanent sanitized production logs, private portal deployment, external alerts and independent Wazuh central infrastructure.

## Phase 05 · Backup and recovery — urgent
- Local automated dumps of PostgreSQL and consistent SQLite lead snapshots.
- Validate PostgreSQL restore in separate temporary database.
- On 16/11, isolated restoration of 13 PostgreSQL tables and SQLite integrity passed; 7.331 seconds is the observed small restore duration, not a full-service RTO.
- Next: encrypted Backblaze B2 Restic backups, retention, key escrow and full isolated disaster recovery.

## Phase 06 · Application / supply-chain security — in progress
- STRIDE and negative authentication/authorization/rate-limiting tests documented; trusted client IP, MFA, recovery and audit trails remain separate work.
- CSP review, API abuse cases, Cloudflare WAF rules and authenticated origin pulls.
- Gitleaks, Semgrep, pinned-image Trivy and deployment/configuration gate passed and integrated. Mandatory branch protection still requires an eligible GitHub plan for this private repository.

## Public evidence strategy
Share *what risk was addressed, what control was implemented, how it was tested, what remains*, without making security guarantees or exposing IP addresses, customer data or private SOC telemetry.

## B2 offsite backup preflight — 2026-11-12
- Restic 0.16.4 installed; upload script and systemd service/timer already staged but disabled.
- Latest local backup checksum manifest validated for six artifacts (PostgreSQL dump, SQLite snapshot, tar archive, container inventory, volume inventory and README).
- Upload script syntax check passed; safe negative-path test returned `B2_NOT_CONFIGURED: no remote upload attempted`.
- Missing: private Backblaze B2 bucket and restricted application key, `/etc/velar-b2/config.env` and `/etc/velar-b2/restic-password`, encrypted repository initialization, offsite test restore and only then timer enablement.
- Do not commit credentials or paste encryption passwords into a conversation. Keep a recoverable copy of the Restic encryption password outside the VPS.
