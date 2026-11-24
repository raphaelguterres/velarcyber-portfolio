# VELAR — Security Engineering Trajectory

[Versão em português brasileiro](ROADMAP-PTBR.md)

See the [security dashboard](PENDENCIAS-SEGURANCA.md) for priorities, blockers and evidence, and the [changelog](../CHANGELOG.md) for the delivery timeline.

## Operational checkpoint — 23 November 2026

- [x] **Security checklist 8/8.** The private Git audit covered 96 files on `main`, 307 distinct file versions and 165 commits reachable from the reviewed refs. The review identified no customer records, and Gitleaks reported zero findings. The eight checks reflect the scope and dates recorded in the checklist. [Audit result and scope](SECURITY.md#security-validation-checklist)
- [x] **VPS routine confirmed.** Weekly Restic retention finished successfully at 06:00 BRT on 22 November. The B2 upload finished at 04:13 BRT on 23 November. The Wazuh agent had a fresh ACK from Kali at 15:10 BRT on 23 November following recovery and confirmation of a new event in the Indexer. [Backup checks](SECURITY.md#security-validation-checklist) · [Wazuh recovery](CONTINUOUS-MONITORING.md#retomada-da-central-no-kali)

- [x] **B2 laboratory restore.** Snapshot `8bc5fdf3` passed all six checksum checks, the database restore and the portal, site and lead API tests. The rehearsal took 71.03 s on the pre-provisioned Ubuntu guest. [Evidence](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)
- [x] **Public DNS/TLS cutover and rollback in staging.** Two synthetic services responded after cutover and rollback in 64.3 s and 28.4 s. Windows observed the induced HTTP 503. The automated check for the same 503 across both resolvers timed out. The test DNS record and tunnels were removed. [Evidence](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)
- [x] **Public availability sampled on 23 November.** The website root and lead API health endpoint returned HTTP 200 with valid TLS.

The [security dashboard](PENDENCIAS-SEGURANCA.md) has 6 of its 10 criteria complete within the recorded scope. SEC-03, SEC-05, SEC-06 and SEC-10 remain open.

### Remaining operational work

1. **Full VPS recovery.** Validate the long-term B2 key pair in the vault and make the exact portal release artifact available off the VPS. Rebuild services on another origin with operational credentials and measure end-to-end recovery time and data loss. [Runbook](DNS-TLS-RECOVERY.md#credenciais-para-uma-recuperação-de-produção)
2. **Zabbix continuity.** The dedicated database passed an isolated on-demand restore on 23 November. Add it to the recurring backup and restore a retained copy with the required configuration before testing startup after reboot. Confirm both ntfy problem and recovery notifications on the operator's phone and correct the alert and gauge associated with the default `Zabbix server` host. [Checklist and evidence](OPERATIONS.md#zabbix-database-backup-and-restore)
3. **Cloudflare edge.** Review Full (strict), WAF rules, DNSSEC and Authenticated Origin Pulls in an authenticated session. Record what is verified and rehearse changes before applying them. [Edge review](EDGE-REVIEW.md)
4. **Portal readiness for a real pilot.** Require MFA for the VELAR team, review account recovery and session revocation, validate private evidence handling, and complete the return-for-correction and new retest flow on the VPS using synthetic customers. [Private portal roadmap](https://github.com/raphaelguterres/velar-security-portal/blob/main/ROADMAP.md#7-critérios-obrigatórios-para-produção)

**Dependencies and deferrals.** Mandatory `main` protection remains pending. The security dashboard records the GitHub plan eligibility dependency. The second Wazuh VPS and production Object Lock are deferred. [Security dashboard](PENDENCIAS-SEGURANCA.md) · [Backup decision](BACKUP-B2.md#recovery-credentials-and-object-lock)

## Phase 01 · Secure presence — implemented
- Register the company domain, route traffic through Cloudflare.
- Configure HTTPS to origin, suppress preview and legacy hostnames.
- Deny direct requests to official hostname at the origin.

## Phase 02 · Host defensive baseline — implemented
- Dedicated SSH administrator using public-key login.
- Disable root SSH and password authentication.
- Deploy nftables host filter with rollback and systemd startup.
- Deploy Fail2ban SSH jail with timed bans; observe evidence.
- SSHole/CVE-2026-123158 triaged on 17 November: Ubuntu 24.04 OpenSSH is classified as not affected by Ubuntu; PAM is enabled, SSH password and root login are disabled, and running containers have no `sshd` process. [Evidence and reopening criteria](SSHOLE-CVE-2026-123158.md).

## Phase 03 · Container hardening — in progress
- Replace static Nginx with non-root, read-only, capability-free container.
- Constrain processes for Caddy and Next.js client portal.
- Portal read-only rootfs, tmpfs and memory/PID limits applied and tested in production on 16/11. PostgreSQL has no published port; its internal network contains only the portal and database.
- Corrected Caddy image pinned in private CI and applied after real TLS/rollback rehearsal. Next: additional Caddy isolation and continued image maintenance.

## Phase 04 · Monitoring and detection — in progress
- Private SOC health dashboard, metrics history and incident lifecycle.
- Maintain the public HTTPS and Fail2ban service checks. The 23 November Zabbix sample confirmed the service was active.
- Caddy/SSH detection, rotation and admin authorization validated. Sanitized production logs and the private portal were deployed and accepted on the VPS.
- The operator confirmed UptimeRobot outage and recovery emails on the phone in isolated tests on 19 November 2026. Zabbix received VPS metrics and backup freshness data. Zabbix delivered to the ntfy topic in a controlled test. Receipt on the phone remains pending. [Operational checkpoint](#operational-checkpoint--23-november-2026)

### Zabbix continuity checks

- [x] On 23 November, verify SHA-256 and restore a custom-format dump of the dedicated Zabbix database into isolated PostgreSQL 17. The schema version, 230 public tables and counts for four configuration tables matched the source. The production stack stayed up, and the temporary resources were removed. [Restore procedure](OPERATIONS.md#zabbix-database-backup-and-restore)
- [ ] Add the dedicated Zabbix database to the recurring backup and restore a retained copy with the required configuration. The latest local backup finalized at 03:27 BRT on 23 November contained neither a dedicated artifact nor the Zabbix database in the PostgreSQL cluster dump.
- [ ] After verifying the recurring backup, define and test Zabbix startup after a host reboot.
- [ ] Confirm receipt of both ntfy problem and recovery notifications on the operator's phone.
- [ ] Correct the alert and gauge associated with the default `Zabbix server` host.

### Wazuh · Kali recovery and 24/7 migration

- [x] **23 November 2026:** Kali booted with its root filesystem read-only, which prevented Docker from starting. Reapplying the mount configuration and starting the runtime and existing containers restored the VPS agent's active connection to the Manager. A new authorized SSH event was matched by hash in the Indexer. [Recovery record](CONTINUOUS-MONITORING.md#retomada-da-central-no-kali)
- [ ] **Second VPS deferred on 23 November 2026.** The current central deployment runs on Kali. Revisit when operation independent of the PC is needed. The reference configuration is Ubuntu 24.04 LTS, 4 vCPUs, 8 GiB of RAM and 50 GB of disk. [Reference quotes](CONTINUOUS-MONITORING.md#cotação-da-segunda-vps)
- [ ] **When resumed:** validate the private deployment with a test agent, move the VELAR agent with rollback ready, and prove event ingestion, mobile alert delivery and restore of the central backup. Acceptance includes a rehearsal with Kali and the PC powered off. [Migration plan](CONTINUOUS-MONITORING.md#plano-executável-após-disponibilizar-o-host)

## Phase 05 · Backup and recovery — in progress
- Local automated dumps of PostgreSQL and consistent SQLite lead snapshots.
- PostgreSQL restore into an isolated temporary database verified.
- On 16/11, isolated restoration of 13 PostgreSQL tables and SQLite integrity passed; 7.331 seconds is the observed small restore duration, not a full-service RTO.
- On 17/11, an encrypted Restic/B2 upload, full data read and isolated restore of files, SQLite and PostgreSQL passed. Local, remote and weekly retention timers are active. The first automatic local-to-B2 cycle passed at 03:29/04:16 BRT with matching remote snapshot and checksums. The current portal image passed synthetic login against the new dump restored into isolated PostgreSQL. Next: a full rebuild on another host with operational role credentials, files and TLS. See [recovery evidence](RECOVERY-VALIDATION.md).
- On 17 November, a separate authorized PC imported a dump copied from the VPS and started the portal using private Docker networking and no published ports. SQLite integrity passed.
- On 18 November, the second scheduled cycle uploaded `20261118T062216Z` as B2 snapshot `c013cfa5`. At 20:31 BRT, the PC restored the databases and checked the isolated portal. At 20:44 BRT, it also recovered the site and lead service. At 21:39 BRT, the restore passed in the clean Ubuntu guest with a newly provisioned Docker engine, a recreated `velar_auth` password, laboratory HTTPS and a synthetic lead saved in tmpfs. At that point, recovery of operational credentials and the public rehearsal were still pending. [Recovery evidence](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo)

- Later on 18 November, the local DNS/TLS cutover and rollback passed across two synthetic servers. Rollback restored HTTP 200 after the candidate health check returned 503. The public staging rehearsal followed on 23 November and is recorded below. [Evidence and runbook](DNS-TLS-RECOVERY.md)

- On 23 November, the public rehearsal observed cutover in 64.3 s and rollback in 28.4 s. Windows observed HTTP 503 from origin B. The runner timed out while trying to confirm the 503 using both resolvers. After rollback, the test CNAME and both tunnels were removed. [Evidence](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)

- On 23 November, the isolated restore of snapshot `8bc5fdf3` completed in 71.03 s on the pre-provisioned Ubuntu guest. The recovered services passed with test credentials and no host ports published. [Validation](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)

## Phase 06 · Application / supply-chain security - in progress
- STRIDE and negative authentication/authorization/rate-limiting tests documented; trusted client IP, MFA, recovery and audit trails remain separate work.
- CSP review, API abuse cases, Cloudflare WAF rules and authenticated origin pulls.
- Gitleaks, Semgrep, pinned-image Trivy and deployment/configuration gate passed and integrated. Mandatory branch protection still requires an eligible GitHub plan for this private repository.

## Phase 07 · Asset inventory with NetBox — planned, after recovery and edge gates
- Model the VELAR production VPS, containers/services, private networks, authorized IP ranges and laboratory VMs (Kali and Windows Server) as an inventory and IPAM source of truth. Record ownership, environment and backup/monitoring coverage; never store passwords, private keys or customer records in NetBox.
- Start with a 30–60 minute inventory design, then a 4–6 hour private proof of concept. Estimate another 6–10 hours for a separately hosted deployment with authenticated access, backups, upgrades and an isolated restore test. Total additional effort: approximately 10–16 hours, dependent on scope and host availability.
- Keep NetBox on a separate adequately sized host from the existing 2 GiB production VPS. Do not make the inventory service public by default. The acceptance gate is a usable, reviewed inventory and tested recovery, not installation alone.
- Sequence after the first automatic B2 cycle, Cloudflare origin/edge verification and the portal security priorities. NetBox improves asset management and does not replace Wazuh telemetry or the existing backup controls.

## Static deployment automation - validated for manual execution
- A private main checkout was created on the PC and 27 helper tests passed on 17 November. The root-owned helper, Git-blob-matched baseline, restricted `velar-deploy` account, dedicated key and `production` environment limited to `main` are configured. The Actions [status run](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) passed. The controlled [publish run](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) released 36 static files as `44138016819-1`, passed local and public HTTP checks and retained a rollback manifest. The content was initially published manually. Pushes and PRs do not deploy automatically. [Runbook](../deploy/README.md).

## Security and continuity communication
- The institutional page explains prevention, offsite backups and tested restoration with explicit limits. Published on 17 November with internal and public HTTP checks; [rationale (PT-BR)](SEGURANCA-E-BACKUP.md) and [release record](STATIC-RELEASE-20261117.md).
- Next operational gate: rebuild on another host with operational credentials, files, TLS/DNS and auxiliary services; measure observed recovery time and data gap.

## Public evidence strategy
Share *what risk was addressed, what control was implemented, how it was tested, what remains*, without making security guarantees or exposing IP addresses, customer data or private SOC telemetry.

## B2 offsite status — 2026-11-17
- Private bucket and bucket-restricted application key configured. Restic 0.16.4 repository initialized; manual upload returned `B2_UPLOAD_OK`.
- `restic check --read-data`, isolated restore and checksum comparison passed. SQLite integrity and isolated PostgreSQL SQL import passed. The preflight reports `remote_upload=latest_snapshot_verified` for the currently newest local backup.
- Daily upload and local backup timers are enabled; weekly Restic retention (7 last, 14 daily, 4 weekly, 3 monthly) passed its first manual run. B2 retains prior object versions for 30 days. Object Lock is disabled.
- The first scheduled local-to-B2 cycle passed on 17 November: local backup `20261117T062916Z` with valid checksums, remote snapshot `0b8c01a3`, `B2_UPLOAD_OK` and preflight `remote_upload=latest_snapshot_verified`. Synthetic portal login against this dump passed; full VPS recovery remains a separate test.
- Keep B2 keys and the Restic password outside GitHub and chat; maintain a recoverable password copy outside the VPS. See [runbook](BACKUP-B2.md).

### Production Object Lock

**VELAR internal use only. Private information about protecting customer data.**

The 23 November 2026 decision prioritizes daily encrypted B2 backups, backup freshness monitoring and isolated restore tests. Keep the Restic password and the read-only B2 recovery key in a vault outside the VPS.

**Object Lock is deferred.** Reassess it when serving customers depends on the data in these backups. In Compliance mode, protected object versions cannot be deleted before retention expires, even by users with bucket deletion permissions. Before any production rollout, validate recovery and how retention affects lock cleanup, `forget` and `prune` in the lab. [Recovery policy](BACKUP-B2.md#recovery-credentials-and-object-lock)

### Object Lock drill checkpoint

The drill is on hold. Resume with synthetic data when VELAR reassesses Object Lock.

- [x] Create a separate private B2 lab bucket, `velar-object-lock-lab-20261119-a7f2`. The Backblaze console confirmed one-day default retention on 19 November 2026. Production Object Lock was shown as disabled during the inspection.
- [x] Rehearse locally with Restic 0.16.4 and two synthetic snapshots. `forget`, `prune`, data integrity checks and both byte-for-byte restores passed.
- [ ] Run the [isolated Object Lock test script](../infra/test_b2_object_lock.py) from the repository root on a workstation with Python 3.9 or later and Restic 0.16.4. Confirm the lab bucket's one-day default retention in the Backblaze console. Create a fresh two-hour read/write key restricted to that exact bucket if the previous key has expired. Leave the key's filename prefix blank so the script can create a fresh test prefix. Enter the key ID and secret at the hidden terminal prompts.

```powershell
python infra/test_b2_object_lock.py velar-object-lock-lab-20261119-a7f2 --console-retention-confirmed
```

If Restic is outside `PATH`, add `--restic` followed by the path to the Restic 0.16.4 executable. Keep the checkboxes below open until the live run passes.

- [ ] Back up two generations of synthetic data. Confirm that Restic removes its active locks and that B2 records hide markers. Run `forget --keep-last 1`, then `prune --max-unused 0`. Run `check --read-data` and verify a restore of the retained snapshot byte for byte.
- [ ] Confirm that the forgotten snapshot and at least one pruned data pack are hidden and that their uploaded versions remain protected. Retrieve the required historical versions by ID, reconstruct the pre-prune repository in a separate local directory, and use Restic to verify and restore the old snapshot byte for byte. Record the live results before any production rollout.
