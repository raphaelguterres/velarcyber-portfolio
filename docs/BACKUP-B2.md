# Backblaze B2 + Restic: offsite recovery runbook

**Status 2026-11-17 (BRT):** private Backblaze B2 repository is configured; the first encrypted upload, full repository data check, isolated file restore, checksum comparison, SQLite integrity check and isolated PostgreSQL SQL import passed. The upload and weekly retention timers are enabled. The first automatic local-to-B2 cycle passed on 17 November at 03:29/04:16 BRT. Synthetic portal login against the restored dump passed in an isolated internal Docker network. Full VPS reconstruction with operational credentials, files and TLS remains untested.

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
4. Consider a separate read-only key for recovery and bucket versioning/Object Lock with a tested retention policy for ransomware resilience. Validate costs and restic prune behavior before enforcing immutable retention.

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

## Security and operational cautions
- Restic encryption is only recoverable while the password survives; preserve a second independent protected copy.
- A write-enabled key can often delete remote backups. Consider B2 Object Lock or a separate hardened repository/credential strategy for immutability.
- The offsite file/database restore passed. Synthetic application login on the restored dump passed. Recovery of operational role credentials, DNS/TLS and a VPS rebuild have not been tested; do not claim a complete disaster recovery rehearsal.
- Local backups and remote snapshots can contain customer and authentication data; treat them as sensitive.
- Local and remote timers are active; the first automatic upload passed. Monitor later failures and repeat isolated restores.
