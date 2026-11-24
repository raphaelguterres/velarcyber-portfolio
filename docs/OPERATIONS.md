# Operations and Rollback

## Production change procedure
1. Record the container image, mounts, configuration hash and current status.
2. Back up Caddy config and monitor definitions. Preserve the previous working container.
3. Start candidate on a new *loopback-only* port with non-root user and restricted resources.
4. Compare response codes and frontend asset hashes, validate Caddy config.
5. Change one upstream and reload Caddy; perform smoke tests, database and monitoring checks.
6. Keep rollback available until the new deployment is stable.
7. Only then disable the previous container's restart policy.

## Read-only health checks
```bash
sudo docker ps --format '{{.Names}} {{.Status}}'
sudo systemctl is-active ssh docker velar-firewall fail2ban wazuh-agent
sudo systemctl is-active velar-health.timer velar-incidents.timer velar-backup-local.timer velar-b2-upload.timer
sudo /usr/local/sbin/velar-b2-preflight
sudo /usr/local/sbin/velar-site-deploy status
sudo nft list table inet velar_host_guard
sudo cat /var/lib/velar-monitor/status.json
curl -I --resolve velarcyber.com:443:127.0.0.1 https://velarcyber.com
```

## Private SOC dashboard
Bound only to `127.0.0.1:8765`. Connect through authorized SSH local port forwarding. Never publish this port.

## Zabbix database backup and restore

Check available memory and disk space before testing. Identify the database service in the dedicated Zabbix Compose project and create a custom-format `pg_dump` in a private temporary directory. Verify the SHA-256 checksum and restore with `pg_restore --exit-on-error --single-transaction` using the source PostgreSQL image, a temporary volume, resource limits, no network and no published ports.

Compare the required and optional schema versions, the number of public tables and row counts for `hosts`, `items`, `triggers` and `users` against the source. Confirm production container IDs and start times, check the public website and remove the temporary resources.

On 23 November 2026, this exercise passed. The restored database had 230 public tables and all four counts matched. The recurrent local backup finalized at 03:27 BRT contained six artifacts and no dedicated Zabbix database or schema. Add the dedicated database to the recurring backup workflow and restore a retained copy with the required configuration before testing automatic startup. The [roadmap](ROADMAP.md#zabbix-continuity-checks) tracks the outstanding work.

## Emergency firewall recovery
From the independent authorized VPS console, if necessary:
```bash
sudo /usr/local/sbin/velar-firewall-emergency
```
This disables the dedicated firewall unit and removes its table. Do not use during ordinary operations.

## Static continuity release — 17 November 2026

The initial continuity update replaced `index.html` and added `continuity.css` after checking the prior index hash. Later on 17 November, the manually triggered workflow published static release `44138016819-1` with its own rollback manifest. A read-only check on 18 November confirmed the release was active and Nginx matched its baseline. Use the workflow runbook for the active release and the historical record for the initial manual update. [Deploy and rollback](../deploy/README.md) · [Release evidence](STATIC-RELEASE-20261117.md)

## Backup limitations

**VELAR internal use only. Private information about protecting customer data.** Review the [off-VPS credential and Object Lock policy](BACKUP-B2.md#recovery-credentials-and-object-lock) for the current backup routine and the criteria for reassessing immutability.

Restore the external Restic/B2 copy if the VPS is lost. On 23 November, the isolated Ubuntu guest restored PostgreSQL, SQLite, the portal, the site and the lead API from snapshot `8bc5fdf3` and verified HTTPS. Public DNS/TLS cutover and rollback passed on a staging subdomain with synthetic origins. UptimeRobot outage and recovery emails reached the operator's phone in the 19 November test. The long-term B2 key pair, the rebuild with operational credentials and the Zabbix ntfy phone test remain open. [Recovery procedure](BACKUP-B2.md) · [Restore evidence](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) · [DNS/TLS evidence](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)
