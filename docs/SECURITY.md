# Blue Team Security Baseline

**Documentation reviewed 5 December 2026.** The Office received a fresh Zabbix reading 77 seconds after the authorized reboot. The B2 Object Lock trial passed in the lab, and PR #21 merged the Sprint 01 CI image correction. See the [security status](SECURITY-STATUS.md) for remaining acceptance criteria.

Historical production evidence as of 2026-11-12; local review on 2026-11-17. **Not a pentest or security certification.**

## Evidence checkpoint — 2026-11-27

This documentation review reconciles dated production observations, isolated
test results and the status of draft changes.

- The 23 November B2 restore verified six SHA-256 hashes and the PostgreSQL, SQLite, portal, website and lead API checks on an isolated Ubuntu guest. SEC-03 still requires a validated long-term B2 credential pair, the exact portal artifact and a timed rebuild on a separate origin using operational credentials. [SEC-03 status](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/PENDENCIAS-SEGURANCA.md) · [Restore evidence](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)
- The 25 November Zabbix restore verified SHA-256, 230 public tables and four row counts. Draft PR #16 carries that result. Acceptance of the independent operator's retest still requires the original result and internal operator record. [Recovery procedure](../infra/MCP-ZABBIX-RECOVERY.md#reteste-por-outro-operador) · [Draft PR #16](https://github.com/raphaelguterres/velarcyber-website/pull/16)
- In isolated staging, a Cloudflare Worker returned `429` for `POST /api/lead` before the API and SQLite. Native rate limiting in a separate Cloudflare zone and origin mTLS validation remain open. [Application evidence](M2-FLUXO-FORMULARIO-AVALIACAO.md#diagnóstico-do-1101-e-reteste-com-prontidão) · [Open controls](REVISAO-PENDENCIAS-ESCRITORIO.md)
- Trivy and the DevSecOps gate passed on the Nginx update in draft PR #16. The pull request awaits human review. [GitHub Actions run](https://github.com/raphaelguterres/velarcyber-website/actions/runs/46004195353)

See the [security status](SECURITY-STATUS.md) and [roadmap](ROADMAP.md) for evidence and remaining acceptance criteria.

## Local source review - 2026-11-17

See [SECURITY-STATUS.md](SECURITY-STATUS.md) for the item-by-item tracker.
Local source review is not a fresh production audit. No VPS, Cloudflare or
GitHub configuration was changed or certified by this review. Historical
controls below must not be represented as newly tested.

## Historically verified safeguards - 2026-11-12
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

### Firewall and SSH check on 2 December 2026

The read-only VPS check confirmed that `velar-firewall.service` was enabled and successfully loaded the host guard after the 1 December reboot. The nftables input chain was present with explicit drop rules. Fail2ban was active and its nftables chain was present. Effective SSH settings allowed public-key authentication and disabled password authentication and direct root login. This records service startup and loaded rules. It covers the check from the host itself.

## Historical prioritized gaps - 2026-11-12
1. **High — Offsite backup**: Restic + Backblaze B2 prepared but not configured with credentials; disaster recovery still depends on VPS-local backup.
2. **High — Origin authentication**: Cloudflare Authenticated Origin Pulls not enabled; IP restrictions alone are not mTLS.
3. **High — SOC independence**: Wazuh central Manager still depends on SSH forwarding to a separate/lab environment.
4. **Medium — Authentication client IP**: Better Auth logged a client-IP fallback; trusted-proxy configuration and controlled test pending.
5. **Medium — Docker**: Caddy isolation/capabilities and PostgreSQL hardening remain under review.
6. **Medium — External notifications**: Email dispatcher staged; provider SMTP credentials and test still pending.
7. **Medium — Recovery**: Full VPS reboot and end-to-end recovery rehearsal not completed.
8. **Medium — Edge controls**: WAF custom rules, DNSSEC and Full(strict) policy need confirmation in Cloudflare dashboard.
9. **Medium — Supply chain**: Pinned image digests, dependency scans, secret scanning and CI gates pending.

## Production validation checklist - pending fresh evidence
```text
[ ] Secrets and customer data absent from repository
[ ] Changes reviewed, tests repeatable and rollback ready
[ ] HTML/CSS/JS and lead API return expected responses
[ ] Cloudflare traffic succeeds and origin bypass is refused
[ ] SSH access and independent recovery route available
[ ] Database, portal and SOC ports not exposed publicly
[ ] Backups recent and offsite restore tested
[ ] Fail2ban, Wazuh and incident monitoring healthy
```

Public writing and screenshots must be sanitized: no credentials, raw logs, personal information or customer identifiers.

## Validation note — 2026-11-12 (PostgreSQL/Caddy review)
- Applied a 128-PID limit to the production PostgreSQL 17 container with `docker update`; verified `pg_isready`, portal HTTP 200 and public site HTTP 200 without restart.
- PostgreSQL exposes no host port and attaches to internal Docker networking, but `listen_addresses=*` within the container and `ssl=off` were observed. Evaluate authenticated east-west traffic, Docker membership and internal TLS requirements before changing these settings.
- Caddy uses host networking and persistent certificate volumes. Capability and user changes must be rehearsed in parallel, including TLS issuance/renewal, before replacing the live proxy.
- These changes are runtime-level where applicable. Update deployment manifests before future container recreation to avoid configuration drift.

## Published production evidence from November

The following observations retain their original verification dates.

## Production review - 2026-11-18 (BRT)

- Corrected Caddy passed the private CI gate and was applied after verified
  TLS/rollback rehearsal. Cloudflare HTTPS 200 and direct-origin HTTPS 403.
  [Case and scope](VELAR-SEC-001.md).
- Portal hardening is applied: read-only rootfs, tmpfs, 512 MiB and 128 PIDs;
  non-root identity and private bindings preserved. PostgreSQL remained in the
  same healthy container without published ports. Synthetic authentication passed.
  [Production evidence](https://github.com/raphaelguterres/velar-security-portal/blob/f236425/docs/PORTAL-HARDENING.md).
- Scheduled encrypted B2 delivery is active. PostgreSQL, SQLite, the institutional site and the lead API were restored from B2 in the clean Ubuntu lab. The portal passed with a recreated password for its restricted PostgreSQL role. At the time of that review, recovery of operational credentials and public DNS/TLS testing were still pending. [Recovery evidence](RECOVERY-VALIDATION.md)
- The admin logs panel runs on the VPS with private SSH access. Acceptance covered authorization for visitors, customers and the operator, receipt of a sanitized event and logout. [Production acceptance](https://github.com/raphaelguterres/velar-security-portal/blob/main/docs/PRODUCTION-SECURITY-LOGS.md)
- The SSHole review found the observed Ubuntu SSH package outside the scope of CVE-2026-123158. SSH password authentication is disabled and an administrative connection by key passed. [SSHole evidence](SSHOLE-CVE-2026-123158.md)
- The Wazuh destination still depends on Kali. Cloudflare account policies require an authenticated review. The last branch rule request was blocked by plan eligibility. [Open checks](PENDENCIAS-SEGURANCA.md)

## Backup and recovery policy - 2026-11-23 (BRT)

- Keep daily encrypted Restic backups in Backblaze B2. Monitor the time since the last successful upload and repeat isolated restore tests. Keep the Restic password and the dedicated read-only B2 recovery key in an access-controlled vault outside the VPS. [Recovery runbook](BACKUP-B2.md#recovery-credentials-and-object-lock)
- On 23 November, the isolated restore of `8bc5fdf3` passed all six checksum checks and the database and application checks. DNS/TLS cutover and rollback passed on a public staging subdomain. Validation of the long-term B2 key pair and a measured rebuild using operational credentials remain open. [Restore evidence](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) · [Staging DNS/TLS](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)
- Object Lock is deferred. Reassess it when serving customers depends on the data in these backups. Compliance mode protects locked versions against deletion until retention expires, even when a user has deletion permissions. [Roadmap decision](ROADMAP-PTBR.md#object-lock-em-produção)

The current dashboard tracks remaining work. The historical baseline below was observed on 12 November. [Dashboard](PENDENCIAS-SEGURANCA.md) · [Technical history](../CHANGELOG.md)

Evidence-backed implementation record, as of 2026-11-12. **Not a pentest or security certification.**

## Security validation checklist

Evidence reviewed on 23 November 2026 (BRT). Checked items refer to the dated observation or release. Repeat time-sensitive checks before relying on them for a new release.

- [x] No customer records or credential leaks identified in the audited Git content.
  - [x] Private site checks passed on 23 November for known secret patterns and prohibited key and database files. Gitleaks passed on 17 November for the static release PR. [Private site checks](https://github.com/raphaelguterres/velarcyber-website/actions/runs/45218383305) · [Gitleaks](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44126045645)
  - [x] Private repository audit on 23 November 2026. Reviewed the 96 files on `main` at `1f51c2f93f53` and 307 distinct historical file contents and the commit messages from 165 reachable commits across 14 branches and 15 pull-request refs. Checks covered contact records and form exports, database signatures, archives and spreadsheets. The address-like matches were dependency versions or public third-party attribution. Sample data used reserved example addresses, and credential-related assignments were placeholders.
  - [x] Gitleaks 8.30.1 detected the synthetic control and reported zero findings across the history scan and the separate scan of all 307 complete file contents. The audit covers versioned Git content reachable from the reviewed refs.
- [x] Changes reviewed, tests repeatable and rollback ready for the 17 November static release. The merged PRs passed CI, 27 deploy-helper tests passed, and a rollback rehearsal in isolation and a production rollback manifest were recorded. [Release record](STATIC-RELEASE-20261117.md) · [Deploy checklist](../deploy/README.md#6-go--no-go)
- [x] HTML, CSS and JavaScript matched the deployed files in the 17 November Nginx smoke tests. The public website and lead API health endpoint returned HTTP 200. An isolated HTTPS submission with synthetic data passed on 18 November. [Release record](STATIC-RELEASE-20261117.md) · [Deployed smoke checks](https://github.com/raphaelguterres/velarcyber-website/blob/d2952788d484d312fe69b764a5ea3d87793f13a4/deploy/velar_site_deploy.py#L226-L229) · [Isolated recovery test](RECOVERY-VALIDATION.md#reconstrução-isolada-do-site-e-leads-em-18112026)
- [x] Cloudflare returned HTTP 200 and an external connection directly to the origin using the official hostname returned HTTP 403 on 16 November. [Caddy acceptance](VELAR-SEC-001.md#mudança-recuperação-e-resultado)
- [x] An authorized PC authenticated administratively over SSH by key on 17 November. The operator confirmed independent access through the VPS console on 12 November, when firewall rollback was tested. [SSH verification](SSHOLE-CVE-2026-123158.md#evidência-do-ambiente) · [Console recovery procedure](OPERATIONS.md#emergency-firewall-recovery)
- [x] Direct database, portal and SOC ports were private in the 16–18 November production checks. PostgreSQL had no published host port, the portal listened on loopback and SOC access used private SSH. [Architecture](ARCHITECTURE.md#protection-boundaries) · [Portal hardening](https://github.com/raphaelguterres/velar-security-portal/blob/f236425/docs/PORTAL-HARDENING.md)
- [x] Latest B2 upload within the expected interval and isolated restore evidence reviewed.
  - [x] The 18 November scheduled upload reached B2. A separate Ubuntu environment restored the PostgreSQL and SQLite data, site and lead service from B2 and passed integrity and functional checks. [Recovery evidence](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo)
  - [x] On 23 November, the Zabbix sample at 14:11 BRT reported B2 freshness as `ok`. The last successful upload was at 04:13 BRT, within the configured 36-hour limit. Weekly retention finished at 06:00 BRT on 22 November. The 23 November isolated restore of `8bc5fdf3` passed all six manifest checks and recovered services. [Recovery runbook](BACKUP-B2.md) · [Latest restore](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)
- [x] Fail2ban, Wazuh and the incident dashboard passed their recorded checks.
  - [x] Fail2ban's SSH jail responded on 17 November and Zabbix showed the service active at 14:14 BRT on 23 November. The private incident dashboard passed its recorded production access checks. [Fail2ban](SSHOLE-CVE-2026-123158.md#evidência-do-ambiente) · [Dashboard acceptance](https://github.com/raphaelguterres/velar-security-portal/blob/main/docs/PRODUCTION-SECURITY-LOGS.md)
  - [x] The Wazuh agent reconnected to the Kali Manager on 23 November. The VPS recorded a new ACK at 14:28:55 BRT, and a new authorized SSH event from the VPS was matched by hash in the Indexer. This validates delivery through the current Kali central deployment. The independent 24/7 deployment is deferred. [Kali recovery and verification](CONTINUOUS-MONITORING.md#retomada-da-central-no-kali)

Public writing and screenshots must be sanitized: no credentials, raw logs, personal information or customer identifiers.
