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
sudo systemctl is-active velar-health.timer velar-incidents.timer velar-backup-local.timer
sudo nft list table inet velar_host_guard
sudo cat /var/lib/velar-monitor/status.json
curl -I --resolve velarcyber.com:443:127.0.0.1 https://velarcyber.com
```

## Private SOC dashboard
Bound only to `127.0.0.1:8765`. Connect through authorized SSH local port forwarding. Never publish this port.

## Emergency firewall recovery
From the independent authorized VPS console, if necessary:
```bash
sudo /usr/local/sbin/velar-firewall-emergency
```
This disables the dedicated firewall unit and removes its table. Do not use during ordinary operations.

## Static continuity release — 17 November 2026

The production site received only `index.html` and `continuity.css`, with a checked prior index and HTTP hash smoke. The root-only rollback copy is under `/var/backups/velar/site-deploy/20261117-continuity/`. The GitHub Actions helper was not installed for this release. See [release evidence](STATIC-RELEASE-20261117.md) before any rollback or further static change.

## Backup limitations
Local `/var/backups/velar/` data does not survive total VPS loss. Restic/B2 encryption, retention, checksum verification and an isolated restore have passed. A partial PostgreSQL/portal restore also passed on a separate PC, but it received the files through the VPS. Independent recovery credentials, a full rebuild with DNS/TLS and alert delivery remain separate gates; see [recovery evidence](RECOVERY-VALIDATION.md).
