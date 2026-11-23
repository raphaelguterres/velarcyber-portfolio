# Backblaze B2 + Restic: offsite recovery runbook

**Status 2026-11-23 (BRT).** The scheduled upload completed at 04:13. A scoped read-only key opened Restic off the VPS. Snapshot `8bc5fdf3` passed all six SHA-256 checks, and the databases, portal, site and lead API passed the isolated rehearsal in 71.03 seconds from the snapshot query on the pre-provisioned guest. The long-term B2 key pair, exact portal release artifact and full VPS rebuild remain open. [Recovery evidence](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)

**Previous checkpoint, 2026-11-18 (BRT).** The second scheduled backup passed. Local snapshot `20261118T062216Z` completed at 03:22:32 and the matching B2 snapshot `c013cfa5` was confirmed at 04:13:00. At 20:31, the PC restored the databases directly from B2 and passed the isolated portal check. At 20:44, the extended rehearsal restored the website and lead service and completed a test HTTPS submission. The full VPS rebuild remains open. [Recovery evidence](RECOVERY-VALIDATION.md#reconstrução-isolada-do-site-e-leads-em-18112026)

## Recovery credentials and Object Lock

**VELAR internal use only. Private information about protecting customer data.**

- Keep the Restic repository password and the B2 read-only recovery key (ID and secret) in an access-controlled vault outside the VPS. Confirm they are accessible from a separate authorized device. Store the credential values only in the vault or the authorized environment that requires them. Keep backups and customer records out of GitHub and public materials.
- The current priority is a daily encrypted B2 backup, monitoring for stale uploads and isolated restore tests. The 23 November 2026 decision defers Object Lock until serving customers depends on the data in these backups.
- Compliance mode protects locked object versions from deletion until the retention period expires, even when a user has bucket deletion permissions. If VELAR revisits this control, validate version recovery, retention and Restic maintenance in an isolated environment first. [Backblaze Object Lock](https://www.backblaze.com/docs/cloud-storage-object-lock)

## Current VPS preparation
- Restic 0.16.4 installed.
- `/usr/local/sbin/velar-b2-upload`: validates configuration and SHA-256 checksums before uploading the latest local snapshot.
- `/usr/local/sbin/velar-b2-preflight`: root-only safe status report **without printing credentials**.
- `velar-b2-upload.service` and `velar-b2-upload.timer`: enabled; the first scheduled upload ran at 04:16 BRT on 17 November after the 03:29 local backup.
- `/etc/velar-b2/`: root-only directory for local configuration and Restic encryption password.
- `velar-b2-retention.service` and `.timer`: weekly Sunday 06:00 BRT; manual run returned `B2_RETENTION_OK` after `restic check`.

## 1. Backblaze dashboard (manual, no secrets in GitHub)
1. Create a new **private** B2 bucket with a globally unique name; record the bucket name and its S3 endpoint, such as `s3.us-west-004.backblazeb2.com`. Use the real endpoint from the bucket dashboard.
2. Create a **standard Application Key** restricted to this bucket; never use the master key. Grant read/write/list capabilities required by Restic. Include list-all-bucket-names if the S3 integration requires listing buckets. Avoid permissions beyond the backup's purpose.
3. Keep the key ID, secret application key and generated Restic password in a password manager, **outside the VPS**. The secret key may be shown only once.
4. Use a separate read-only key scoped to the production backup bucket and repository prefix for recovery. Keep it with the Restic password in the off-VPS vault. See the [recovery policy above](#recovery-credentials-and-object-lock).

## 2. VPS secrets (manual via protected SSH/console)
Do **not** paste real credentials in chats, issue trackers, shell command lines or GitHub. Add them using a root-only local editor to:
- `/etc/velar-b2/config.env`: 
```ini
RESTIC_REPOSITORY='s3:https://s3.REGION.backblazeb2.com/BUCKET_NAME/velar-production'
AWS_ACCESS_KEY_ID='BACKBLAZE_APPLICATION_KEY_ID'
AWS_SECRET_ACCESS_KEY='BACKBLAZE_APPLICATION_KEY_SECRET'
```
- `/etc/velar-b2/restic-password`: a unique, long random encryption password, backed up in a password manager and stored as a single text line.

Files must be owned by root, mode `0600`. Directory mode `0700`. Never print their contents to logs or the dashboard. The S3 repository URL must be verified to match the actual private bucket, not this placeholder.

## 3. Initialize, upload, restore and activate
Run the preflight first:
```bash
sudo /usr/local/sbin/velar-b2-preflight
```
After secrets are securely staged, initialize the *empty* repository with Restic's `init` command in a root-only interactive shell with the necessary variables exported. Never initialize an existing repository or change the encryption password without verifying access to old snapshots.

Trigger one controlled upload:
```bash
sudo systemctl start velar-b2-upload.service
sudo systemctl status velar-b2-upload.service --no-pager
```
Then verify snapshots and **restore an encrypted snapshot to an isolated, nonproduction directory**. Check its hashes and PostgreSQL/SQLite consistency. Do not restore into the live production data directories.

Only after remote and restore validation:
```bash
sudo systemctl enable --now velar-b2-upload.timer
sudo systemctl list-timers velar-b2-upload.timer
```
Monitor the timer for failed jobs and test periodic restores. Configure retention deliberately, accounting for object versions and cloud storage bills.

## Verified acceptance record — 17 November 2026

- Bucket: private `velarcyber-backup-<servidor>`, S3 endpoint `s3.us-east-005.backblazeb2.com`; restricted standard application key. The key and Restic password are not recorded here.
- Local source: `/var/backups/velar/20261116T062656Z`; remote Restic repository `65b705d1`, snapshot `bb6ad767` (tagged `velar-production,automated`). Manual upload returned `B2_UPLOAD_OK`.
- `restic check --read-data`: all 14 packs read, no errors. Isolated restore: 11 files/directories, 218.428 MiB, `diff -qr` identical to the local source. Manifest SHA-256, `files.tar.gz`, SQLite `PRAGMA integrity_check`, compressed PostgreSQL dump and isolated PostgreSQL 17 import with `ON_ERROR_STOP=1` passed.
- Preflight now checks that the latest local backup path has a matching remote snapshot: `remote_upload=latest_snapshot_verified`. Secrets remain outside output.
- Restic retention: `--group-by host,tags --keep-last 7 --keep-daily 14 --keep-weekly 4 --keep-monthly 3 --prune`; the first manual run retained the sole snapshot and `restic check` found no errors. The grouping excludes the date-changing backup path.
- B2 lifecycle: keep prior object versions for 30 days, as configured in the console; Object Lock remains disabled. Object versions and Restic snapshots have separate retention mechanisms.
- First scheduled cycle: `velar-backup-local.service` started at 03:29:16 BRT, completed at 03:29:32 with all six listed checksum entries OK and backup `/var/backups/velar/20261117T062916Z` (~219M). `velar-b2-upload.service` started at 04:16:16 and saved snapshot `0b8c01a3` for that exact path at 04:16:34. The service logged `B2_UPLOAD_OK` and finished successfully at 04:16:37. Subsequent preflight reported the same latest local backup and `remote_upload=latest_snapshot_verified`. A follow-up `restic check --read-data` and isolated restore of this newer snapshot also passed (11 files/directories, 218.435 MiB): `diff -qr` matched the local backup; SHA-256 manifest, dump gzip and SQLite integrity passed. The temporary restore was removed. The newer local dump, byte-matched to the B2 restore, was then imported into disposable PostgreSQL 17 with fatal SQL errors. The current portal image passed synthetic login, protected page, wrong-password rejection and logout against that restored database in an internal Docker network without published ports (exit 0).

```bash
sudo systemctl list-timers velar-backup-local.timer velar-b2-upload.timer velar-b2-retention.timer --no-pager
sudo journalctl -u velar-backup-local.service -u velar-b2-upload.service --since '2026-11-17 03:00:00' -n 40 --no-pager
sudo /usr/local/sbin/velar-b2-preflight
```

## Database recovery drill directly from B2 on Windows

1. Retrieve the Restic repository password from its copy outside the VPS. In Backblaze, use a [Read Only application key](https://www.backblaze.com/docs/en/cloud-storage-application-keys) restricted to the backup bucket and the `velar-production/` prefix. Keep the key ID and secret in the password manager. Use the region and bucket shown in the Backblaze console.
2. Open an interactive PowerShell terminal in the private repository clone. Start Docker Desktop with the Linux context and ensure `postgres:17` and `velar-portal:release-56238b6` are available locally. Use Python 3.11 or later and [Restic](https://github.com/restic/restic/releases). The script accepts `--restic PATH` for a verified portable binary.
3. Set `$repo` to the B2 repository URL in the form `s3:https://s3.REGION.backblazeb2.com/BUCKET_NAME/velar-production`. Run the command below for the 18 November snapshot. Enter the B2 Key ID and Application Key from the same credential record in the hidden local prompts. The script verifies the pair and its access scope with Backblaze before asking for the Restic password. An HTTP 401 at this stage means Backblaze rejected the B2 credential pair. Verify the saved pair or create a dedicated read-only key for the same bucket and prefix.

```powershell
python scripts/recovery/validate_b2_workstation_restore.py --repository $repo --snapshot c013cfa5 --backup-stamp 20261118T062216Z
```

After `B2_KEY_SCOPE_OK`, the script checks that Restic can open the repository over S3, with a 30-second limit. It then has five minutes to download the PostgreSQL dump, leads SQLite database and SHA-256 manifest to a temporary directory. It checks both hashes, imports and checks the databases, and verifies portal HTTP 200 and the anonymous redirect on an isolated Docker network. Record `B2_DATABASE_RESTORE_OK`, `OFFHOST_RESTORE_OK` and the snapshot ID on success. The reported download and verification time covers those selected files.

### Website, lead service and local HTTPS

Add `--with-site` to include the site rehearsal. The [site validator](../scripts/recovery/validate_site_restore.py) requires the listed Nginx, Caddy and Python images to be available in Docker Desktop. The script streams `files.tar.gz` from B2, verifies SHA-256 and stages only the public website and the lead service's Python source. The archive also contains private keys and production configuration. Those entries stay out of the staging directory.

Caddy issues a test certificate for `velar-recovery.test` in an internal Docker network. The client checks the certificate chain and name, the restored index hash, lead API health and an HTTPS submission saved to a disposable SQLite copy. Record `B2_PUBLIC_COMPONENTS_RESTORE_OK` and `SITE_RESTORE_OK` in addition to the database markers. The network, containers and temporary files are removed at the end. Public DNS, certificate renewal and the operational credentials require their own recovery checks.

### Clean Ubuntu WSL rehearsal

1. Import a clean Ubuntu 24.04 LTS image as `velar-recovery-lab` under WSL 2. Verify the image SHA-256 against the [Ubuntu archive](https://releases.ubuntu.com/noble/). Use the separate guest for the steps below.
2. In the guest, install `docker.io` and `restic` from the signed Ubuntu repositories. Before starting Docker, set its `data-root` to `/var/lib/velar-recovery-docker` in `/etc/docker/daemon.json`. Write `velar-recovery-lab` to `/etc/velar-recovery-lab` in the guest. The validator checks that marker, the WSL kernel and the local Docker socket so the commands run against the lab engine.
3. Use the pinned Nginx, Caddy and Python images in [validate_site_restore.py](../scripts/recovery/validate_site_restore.py). For this rehearsal, PostgreSQL 17 was pulled by digest `sha256:ff87138949ad9a46f32ff23bd6852b52ce024a13dffe9b4087be98292cdd3b4f` and tagged `postgres:17` in the guest. Check the saved portal Docker archive against SHA-256 `69c31f9e5dc2db02a221ece66c2c9971a63a07f8311bdbede82137e0a1f71041`, load it as `velar-portal:release-56238b6` and verify the source revision label `56238b64fec1e34c8f26f2f9bc4d61d1a396cbc6`. The PC copy was used for this rehearsal. Keep the artifact and its checksum available independently of the production VPS.
4. Run the B2 validator interactively as root inside the guest using `python3` and `--with-site`. With the PostgreSQL snapshot imported, the script verifies the privileges of the restored `velar_auth` database role, assigns a fresh ephemeral password and tests correct and incorrect passwords over TCP with SCRAM. The portal uses that restricted role. For leads, the script gives only the service UID read access to a disposable seed copy. The restored SQLite keeps its original ownership and permissions, and the lead service writes only to its copy in tmpfs. Recovery of operational credentials and full VM bootstrapping remain open. Public DNS/TLS cutover and rollback were verified on a staging subdomain with synthetic origins on 23 November. [DNS/TLS evidence](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)

## Security and operational cautions
- Restic encryption is only recoverable while the password survives; preserve a second independent protected copy.
- A backup key with deletion permissions can delete remote backups while Object Lock is disabled. See the [reassessment criteria](#recovery-credentials-and-object-lock).
- Offsite restore passed in the lab. The public staging rehearsal confirmed DNS/TLS cutover and rollback. End-to-end VPS recovery requires the long-term key pair, operational credentials, the exact release artifact and a measured rebuild on another origin. [Recovery checklist](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)
- Local backups and remote snapshots can contain customer and authentication data; treat them as sensitive.
- Local and remote timers are active; the first automatic upload passed. Monitor later failures and repeat isolated restores.
