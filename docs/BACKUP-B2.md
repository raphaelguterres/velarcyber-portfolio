# Backblaze B2 + Restic: offsite recovery runbook

**Documentation reviewed 5 December 2026.** The Object Lock trial passed in the lab bucket on 2 December. The 5 December recovery MCP check confirmed the freshness of the recurring Zabbix backup. Full offsite rebuild acceptance remains in [SEC-03](RECOVERY-VALIDATION.md).

Tool paths without links refer to the local workspace used for the recorded checks.

**Status 2026-11-19:** the upload timer is active, and Zabbix monitors the age of the last `B2_UPLOAD_OK` marker. An isolated restore from the 04:12 São Paulo snapshot passed Restic verification, all six SHA-256 checks, SQLite integrity and foreign-key checks, site archive validation and PostgreSQL 17 import and row-count comparison. The test used private temporary storage and a PostgreSQL container without network or published ports. The temporary container, volume and restored files were removed. [Restore evidence and remaining items](ROADMAP.md#phase-05--backup-and-recovery--urgent).

## Current VPS preparation
- Restic 0.16.4 installed.
- `/usr/local/sbin/velar-b2-upload`: validates configuration and SHA-256 checksums before uploading the latest local snapshot.
- `/usr/local/sbin/velar-b2-preflight`: root-only safe status report **without printing credentials**.
- `velar-b2-upload.service` and `velar-b2-upload.timer`: active schedule for uploads around 04:10 local.
- `/etc/velar-b2/`: root-only directory for local configuration and Restic encryption password.

## Retention and independent access verified on 2026-11-19

- Restic groups snapshots by host and tags. Its policy keeps the latest 7 snapshots and the applicable selections of 14 daily, 4 weekly and 3 monthly snapshots. The active `velar-b2-retention.timer` is scheduled for Sundays at 06:00 São Paulo time. The last recorded successful run was 2026-11-17 at 02:29:32. The next timer run shown at verification was 2026-11-22 at 06:00.
- The [read-only Restic policy simulation](https://restic.readthedocs.io/en/v0.16.4/060_forget.html) preserved all 4 current snapshots across 3 backup dates, including the newest on 2026-11-19 at 04:12:21. There were no candidates for removal. The recent repository history covers one week and one month so far.
- The [B2 bucket metadata](https://www.backblaze.com/apidocs/b2-list-buckets) confirmed a private bucket and a lifecycle rule that removes already-hidden versions after 30 days. The rule has no age-based hiding of current uploads. A Backblaze console capture supplied by the operator on 2026-11-19 showed `Object Lock: Disabled`. The check was read-only.
- The operator confirmed access to the Restic password and both B2 application key fields in a vault outside the VPS. No values were collected. Authentication to the repository was tested from the VPS.

## Recovery credentials and Object Lock

Keep the Restic password and the dedicated read-only B2 recovery key in the access-controlled vault outside the VPS. In the 23 November 2026 off-VPS exercise, an isolated Ubuntu guest restored snapshot `8bc5fdf3`. All six SHA-256 checks passed, and PostgreSQL, SQLite, the portal, the site and the lead API were verified. The long-term recovery key pair in the vault still needs to be validated from a separate authorized machine. [Isolated restore evidence](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026)

Full VPS recovery (SEC-03) also requires the exact portal release artifact available off the VPS, a rebuild on another origin with operational credentials and end-to-end measurement of recovery time and data loss. DNS/TLS cutover and rollback were tested on a staging subdomain with synthetic origins. [Recovery prerequisites](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/DNS-TLS-RECOVERY.md#credenciais-para-uma-recuperação-de-produção)

Production Object Lock remains deferred. The 23 November decision calls for reassessing it when customer service depends on the data in these backups. Validate version recovery, retention and Restic maintenance in the separate B2 lab before any production decision.

- The current priority is a daily encrypted B2 backup, monitoring for stale uploads and isolated restore tests. The 23 November 2026 decision defers Object Lock until serving customers depends on the data in these backups.

## Object Lock compatibility

**Decision on 2026-11-19:** defer enabling Object Lock on the production bucket until the S3 workflow passes in a separate test bucket. The production configuration was inspected without changes. Backblaze allows activation on an existing bucket, and bucket-level activation is irreversible. With no default retention, new uploads have no automatic lock. A later default applies to uploads and copies going forward, while existing versions require their own retention. [Backblaze Object Lock](https://www.backblaze.com/docs/cloud-storage-object-lock)

Restic 0.16.4 uses an S3 delete by object name without `versionId`. Backblaze documents that this operation adds a delete marker, while permanent deletion targets a version ID. The read-only version inventory showed 27 lock uploads and 27 lock hide markers under the current production configuration. This supports the expectation that normal lock cleanup and logical `forget` and `prune` can work through markers. It does not establish behavior with retention enabled. Protected versions can remain stored and billable until their retention expires and B2 can process the lifecycle rule. A protected version hidden by a marker still requires a recovery procedure that can retrieve that version and reconstruct a consistent repository. [Restic S3 backend source](https://github.com/restic/restic/blob/v0.16.4/internal/backend/s3/s3.go#L332-L344) and [Backblaze S3 deletion](https://www.backblaze.com/apidocs/s3-delete-object).

For acceptance, use a separate private B2 bucket, a scoped test key and synthetic data with the same Restic S3 path. Use a short test retention in that isolated bucket. Create successive snapshots, verify that normal operations leave no visible stale locks, and exercise `forget` and `prune` with a snapshot actually eligible for removal. Confirm the expected hide markers and protected versions through version listing. Run `restic check --read-data` and test a normal restore of a retained snapshot. Also recover an older protected state into an independent repository and restore from it. Record storage accounting, beginning and end of version retention, and cleanup behavior before making a production decision.

Run the [isolated drill](../infra/test_b2_object_lock.py) from a workstation with Restic 0.16.4. It requires a private bucket named `velar-object-lock-lab-<suffix>` with one-day default retention and a key restricted to that exact bucket, without Governance bypass. It prompts for the lab key in the local terminal and writes only synthetic data under a fresh repository prefix. If the bucket-scoped key cannot read retention metadata, verify one-day retention in the lab console and add `--console-retention-confirmed`. In this case the drill also verifies that B2 rejects permanent deletion of the hidden synthetic versions before downloading them by version ID. The retained synthetic objects stay in the test bucket until retention allows cleanup.

An independently protected copy in a different bucket with distinct credentials is an option if immutable retention must be decoupled from production cleanup. Preserve the current lifecycle behavior that deletes hidden versions after 30 days and leaves live objects visible.

### MCP local para autenticação no laboratório

O servidor MCP (`infra/velar_b2_auth_mcp.py`) usa a API do Backblaze B2 e o Gerenciador de Credenciais do Windows. A ferramenta `verificar_acesso_b2` consulta a chave temporária, confirma que ela só tem acesso ao bucket de laboratório e devolve o estado da autenticação e da retenção quando esta for legível. Nenhum ID de chave, segredo ou token é retornado ao cliente MCP.

1. No Windows, prepare um ambiente Python local com `python -m pip install "mcp>=1.20,<2" "keyring>=25,<26"`.
2. Depois de emitir pela API uma chave temporária exclusiva do laboratório, cadastre-a com `python infra/velar_b2_auth_mcp.py --cadastrar-chave`. Os dois prompts têm entrada oculta. A chave é validada antes de ser salva no cofre local.
3. Configure seu cliente MCP com transporte `stdio`, o caminho do `python.exe` desse ambiente como comando e o caminho absoluto de `infra/velar_b2_auth_mcp.py` como único argumento. Chame `verificar_acesso_b2` sem parâmetros.
4. Para retirar a credencial local após o uso, rode `python infra/velar_b2_auth_mcp.py --remover-chave`. Isso só limpa a entrada do cofre do Windows. A chave expira no Backblaze no prazo configurado.

O MCP consulta apenas o laboratório. Em 25/11/2026, a opção **Read and Write** do painel incluiu `bypassGovernance` em uma chave restrita ao bucket com Object Lock. O executor bloqueou a operação antes de acessar arquivos do bucket.

### Emissão da chave para o ensaio de Object Lock

A pessoa que já tem uma credencial emissora autorizada usa o executor local (`infra/run_b2_lab_with_new_key.py`) e informa o ID e o segredo da mesma credencial nos dois prompts ocultos. O executor exige `writeKeys` para emitir, `listBuckets` para localizar o bucket e `readBucketRetentions` para confirmar Object Lock e a retenção de um dia. `writeKeys` dá poder de emitir outras chaves na conta. Preserve as chaves atuais da produção, incluindo a chave mestra. Gerar uma nova chave mestra invalida a anterior. [Capacidades das chaves do B2](https://www.backblaze.com/docs/cloud-storage-application-key-capabilities) · [Chaves de aplicação](https://www.backblaze.com/docs/cloud-storage-application-keys)

O executor chama `b2_create_key` com apenas o ID do bucket privado do laboratório em `bucketIds` e validade de 7.200 segundos. A chave de teste recebe `listBuckets`, `listFiles`, `readFiles`, `writeFiles`, `deleteFiles`, `readBucketRetentions` e `readFileRetentions`. `deleteFiles` permite o fluxo do Restic de limpeza de locks e `prune`. A chave sai sem `writeKeys` e sem `bypassGovernance`. O executor confere a resposta da API antes de iniciar o ensaio com Restic 0.16.4 e dados sintéticos. [API de emissão](https://www.backblaze.com/apidocs/b2-create-key)

O ensaio no B2 passou em 02/12/2026 com o Restic 0.16.4. O executor confirmou o bucket privado de laboratório, a retenção padrão de um dia e a chave de duas horas restrita ao bucket, sem `bypassGovernance`. Passaram a limpeza dos locks, o `forget`, o `prune`, a verificação de integridade e os restores atual e histórico. O restore histórico usou IDs de versão de cinco objetos ocultos protegidos. [Evidência do laboratório](REVISAO-PENDENCIAS-ESCRITORIO.md#ensaio-restic-para-o-b2)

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

## Historical backup acceptance and restore drills

The sections below record the November recovery drills and their original environments.

## Verified acceptance record — 17 November 2026

- Bucket: private and dedicated to this VPS, reached through the B2 S3 endpoint in the US East region; restricted standard application key. The key and Restic password are not recorded here.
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
- A write-enabled key can often delete remote backups. Consider B2 Object Lock or a separate hardened repository/credential strategy for immutability.
- An offsite upload is not a verified disaster-recovery plan until a standalone restore test succeeds.
- Local backups and remote snapshots can contain customer and authentication data; treat them as sensitive.
- The VPS local backup and B2 upload have separate schedules and freshness readings.
