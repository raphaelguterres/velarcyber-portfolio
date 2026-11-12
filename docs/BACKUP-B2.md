# Backblaze B2 + Restic: offsite recovery runbook

**Status 2026-11-12:** local backup and SHA-256 integrity checks pass; remote B2 repository is **not configured**. Upload timer is deliberately disabled. No disaster-recovery guarantee until the encrypted upload and isolated restore both pass.

## Current VPS preparation
- Restic 0.16.4 installed.
- `/usr/local/sbin/velar-b2-upload`: validates configuration and SHA-256 checksums before uploading the latest local snapshot.
- `/usr/local/sbin/velar-b2-preflight`: root-only safe status report **without printing credentials**.
- `velar-b2-upload.service` and `velar-b2-upload.timer`: scheduled upload around 04:10 local, currently disabled.
- `/etc/velar-b2/`: root-only directory for local configuration and Restic encryption password.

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

## Security and operational cautions
- Restic encryption is only recoverable while the password survives; preserve a second independent protected copy.
- A write-enabled key can often delete remote backups. Consider B2 Object Lock or a separate hardened repository/credential strategy for immutability.
- An offsite upload is not a verified disaster-recovery plan until a standalone restore test succeeds.
- Local backups and remote snapshots can contain customer and authentication data; treat them as sensitive.
- Existing VPS local backup remains active even while B2 is unconfigured.
