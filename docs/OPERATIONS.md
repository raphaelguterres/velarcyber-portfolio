# Operations and Rollback

**Documentation reviewed 5 December 2026.**

Tool paths without links refer to the local workspace used for the recorded checks.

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

## Zabbix rollout and acceptance

Deployment status is tracked in the [roadmap](ROADMAP.md). For a pilot on the production VPS, start with the read-only capacity check below. Use the [isolated Compose project and HTTPS scenario](../infra/README.md#zabbix-pilot) as the deployment basis. For an independent monitoring host, start with the external HTTPS scenario, then add telemetry from the production VPS.

The shared pilot uses Compose project `velar-zabbix-vps` from `~/.local/share/velar-zabbix-pilot/` on the VPS. The Zabbix panel is bound to `127.0.0.1:18080`. Forward this port through an authenticated SSH session. The dedicated panel credential is stored in `.panel-password` in that private directory. The startup unit starts the existing stack after a host reboot, as verified on 5 December. Use the same Compose manifests when starting or stopping it, including the ntfy and Agent 2 overlays. The `stop` command retains the database.

On 25 November 2026, a full WSL virtual machine reboot verified that the three lab containers stayed stopped until manual startup. The frontend became healthy and PostgreSQL retained its schema and test row. On 30 November, the memory gauge moved to active `VELAR VPS` telemetry and an alert for stale telemetry was enabled. The legacy passive trigger was disabled after the healthy-path check. On 1 December, the shared VPS passed the reboot and manual startup check. [WSL rehearsal](REVISAO-PENDENCIAS-ESCRITORIO.md#ensaio-de-partida-do-zabbix) · [Monitoring correction](REVISAO-PENDENCIAS-ESCRITORIO.md#alerta-e-medidor-do-host-padrão-do-zabbix) · [Maintenance evidence](#1-december-2026-maintenance-result)

### Shared VPS reboot and manual Zabbix startup

Run the reboot only in an authorized maintenance window with the provider console authenticated and tested independently of SSH. The shared VPS also serves the public site. From a second machine, verify the home and report pages before the reboot and after access returns.

**Maintenance window.** The owner selected Tuesday, 1 December 2026, from 20:00 to 20:30 Brasília time (23:00 to 23:30 UTC) and authorized the reboot and manual Zabbix startup only if `uptime` succeeds through the StayCloud console within that window. Use the first five minutes for the console, backup and public-site checks. Allow the remaining time for manual startup, verification and recovery if needed.

**Provider console.** In StayCloud, open **VPS → Minhas VPS → Gerenciar → Console SSH**. StayCloud documents this browser console as a recovery route outside the guest network when the usual SSH path is blocked. On 30 November 2026, the provider console reported that the server was responding, and a read-only check on the VPS confirmed one authenticated root shell on the serial device `ttyS0`. The browser session later showed disconnected. Early on 1 December, the browser console reconnected via `serial0` and returned `uptime` from the authenticated VPS shell. The output showed 20 days, 3 hours and 36 minutes of uptime. This check took place before the maintenance window. Reconnect to the provider console at the start of the maintenance window and run `uptime` there before proceeding with the reboot. Keep the working firewall and SSH configuration during this check. [StayCloud console guide](https://help.staycloud.com/artigos/como-acessar-sua-vps-pelo-console-ssh-do-painel)

**Before the reboot.** Confirm the site, SSH and Docker are healthy. Use the Zabbix recovery MCP to confirm that the latest finalized copy covers the Zabbix database and is within the 36-hour window. Record the copy ID, this host's boot ID, the three container IDs and the PostgreSQL volume name. Confirm all three containers are running with restart policy `no`.

The read-only check early on 1 December found the authenticated serial shell still present on `ttyS0`. SSH and Docker were active. Both public pages and the private Zabbix API returned HTTP 200, and copy `20261130T062140Z` was within the backup window. Check the browser console and refresh this baseline when the maintenance window opens.

The 1 December rehearsal also confirmed that `sudo -n -l -- /usr/bin/systemctl reboot` lists permission for the orderly reboot. The Agent 2 memory sample was 42 seconds old, and the Office event stream showed an OK Zabbix reading 46 seconds old with `demo: false`. Use `sudo -n /usr/bin/systemctl reboot` once after confirming the console and fresh baseline inside the authorized window.

On 1 December the local backup started at 03:27:40 and finished successfully at 03:28:17 Brasília time. The recovery MCP confirmed Zabbix coverage for the finalized copy `20261201T062740Z`, captured at 03:27:57. The afternoon check still returned `ok`. Its age is projected to be 16h32 at 20:00 and 17h02 at 20:30, within the 36-hour limit. Recheck backup status with the recovery MCP at the start of the window. [Backup evidence](ROADMAP.md#operational-checkpoint--30-november-2026)

The 1 December afternoon baseline showed a boot timestamp of 10 November at 21:09:36 Brasília time and a boot ID SHA-256 prefix of `9c3f833e739a`, from `sha256sum /proc/sys/kernel/random/boot_id | cut -c1-12`. The running Zabbix containers reported these start times in UTC: database `2026-11-19T02:09:35Z`, frontend `2026-11-19T02:09:41Z`, and server `2026-11-19T05:03:11Z`. Capture fresh values inside the window before any reboot.

At 18:48 on the VPS clock on 1 December, the monitored host's latest Agent 2 memory sample was 10 seconds old. The Office stream returned HTTP 200 with `demo: false` and an OK Zabbix alert reading five seconds old. The public home and report returned HTTP 200 at 18:46 Brasília time, and the recovery MCP still reported `ok` for `20261201T062740Z`.

The 1 December origin check requested the home and report pages directly on loopback using `--resolve velarcyber.com:443:127.0.0.1`. Both returned HTTP 200 with TLS verification and the expected page titles. Repeat the direct origin check after reboot along with the public page checks.

In the `velar-admin` SSH session, enter the deployed project directory and define this function. Load it again in the new session after reboot.

```sh
cd "$HOME/.local/share/velar-zabbix-pilot"
zabbix_compose() {
  sudo -n docker compose --project-name velar-zabbix-vps --env-file .env \
    -f compose.zabbix-pilot.yml -f compose.zabbix-shared-vps.yml \
    -f compose.zabbix-ntfy.yml -f compose.zabbix-agent2.yml "$@"
}
zabbix_compose config --quiet
cat /proc/sys/kernel/random/boot_id
zabbix_compose ps --all --no-trunc
sudo -n docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.service"}} {{.Id}} {{.HostConfig.RestartPolicy.Name}} {{range .Mounts}}{{if eq .Type "volume"}}{{.Name}} {{end}}{{end}}' \
  $(zabbix_compose ps --all --quiet)
```

Run the following read-only query before the reboot and again after starting the database. Record both results.

```sh
zabbix_compose exec -T database psql -X -qAt -v ON_ERROR_STOP=1 -U zabbix -d zabbix \
  -c "BEGIN READ ONLY; SELECT mandatory, optional FROM dbversion; SELECT count(*) FROM hosts WHERE host = 'VELAR VPS' OR name = 'VELAR VPS'; COMMIT;"
```

The preparation on 30 November 2026 validated the four Compose manifests and returned schema `8000000|8000000` and one matching monitored host. The private Zabbix API and the Office health endpoint each returned HTTP 200. Capture a fresh baseline at the start of the maintenance window.

**After the authorized reboot.**

1. Reconnect over SSH or use the provider console if needed. Confirm the boot ID changed, Docker is active and the public pages respond again. Run `zabbix_compose ps --all --no-trunc` and record that all three original Zabbix containers are stopped before manual startup. If the boot ID is unchanged, a container already started or any ID differs, record the discrepancy and investigate before proceeding.
2. Run `zabbix_compose start database`. Wait for `database` to show `healthy` in `zabbix_compose ps --all`. Confirm the volume name matches and rerun the SQL query. Expect the same schema and monitored-host count as before. Allow up to two minutes for the health check before investigating.
3. Run `zabbix_compose start server` and confirm it is running. Run `zabbix_compose start frontend` and wait for it to become healthy. Compare all three container IDs and restart policies with the baseline. Compose `start` uses the existing containers and the existing volume.
4. Check the Zabbix API and Office health from loopback. In **Monitoring → Latest data**, confirm that Agent 2 delivered a new sample for `VELAR VPS` after startup. In the Office, check that the Zabbix alert source has a fresh successful reading. A successful reading may show open alerts.

```sh
curl -fsS --max-time 8 -w '\nhttp=%{http_code}\n' \
  -H 'Content-Type: application/json-rpc' \
  --data '{"jsonrpc":"2.0","method":"apiinfo.version","params":{},"id":1}' \
  http://127.0.0.1:18080/api_jsonrpc.php
curl -fsS --max-time 8 -o /dev/null -w 'http=%{http_code}\n' http://127.0.0.1:8781/health
systemctl is-active zabbix-agent2.service velar-escritorio.service \
  velar-zabbix-docker.timer velar-zabbix-backups.timer
```

If SSH or the site fails to return, switch to the provider console and prioritize recovery of the shared VPS. If a Zabbix check fails, leave the existing containers and volume in place, inspect the affected service status and logs, and record the test as incomplete. If the check points to the database, keep the server and frontend stopped until the cause is understood.

Record the maintenance window, public checks, boot ID change, container and volume matches, health checks, PostgreSQL results, and timestamps of the first Agent 2 sample and refreshed alert reading. The separate operator's restore retest has its own acceptance criteria. [Reboot evidence](REVISAO-PENDENCIAS-ESCRITORIO.md#ensaio-de-partida-do-zabbix) · [Independent restore retest](../infra/MCP-ZABBIX-RECOVERY.md#reteste-por-outro-operador)

#### 1 December 2026 maintenance result

- The scheduled maintenance ran inside the authorized 20:00–20:30 Brasília window. The authenticated StayCloud `serial0` console returned `uptime` at 20:05:10 on the VPS clock. The recovery MCP returned `ok` for `20261201T062740Z`, and the pre-reboot baseline confirmed SSH, Docker, the Compose configuration and the database.
- The VPS reported a new boot at 20:06:00. The boot ID SHA-256 prefix changed from `9c3f833e739a` to `4316719c96cb`. SSH and Docker returned, and all three original Zabbix containers were stopped with restart policy `no`.
- Manual startup on the VPS clock began with PostgreSQL at 20:07:25, then Zabbix Server at 20:07:49 and the frontend at 20:07:50. The container IDs, restart policies and PostgreSQL volume matched the baseline. PostgreSQL and the frontend reached `healthy`. The database kept schema `8000000|8000000` and one matching monitored host.
- After SSH returned, both public pages and direct HTTPS origin returned HTTP 200 with the expected titles. The external check recorded HTTP 521 during the reboot. The Zabbix API returned HTTP 200 and version `8.0.0`. The Office health returned HTTP 200 and its event stream recorded Zabbix `ok` at 20:08:22 with `demo: false`. Agent 2 delivered a memory sample at 20:09:20 after startup. The Office, Agent 2 and the two Zabbix collection timers were active.
- The independent restore retest still needs the original operator result and reference. PRs #13, #16 and #17 were verified in draft.

### Automatic Zabbix startup after reboot

The [startup script](https://github.com/raphaelguterres/velarcyber-website/blob/a72ecac66310bf39c50568e409eeacf73ff714a6/infra/zabbix-agent2/start-pilot.sh) and [systemd unit](https://github.com/raphaelguterres/velarcyber-website/blob/a72ecac66310bf39c50568e409eeacf73ff714a6/infra/zabbix-agent2/velar-zabbix-startup.service) reproduce the verified manual sequence after Docker starts. The script requires one existing container per service. It starts PostgreSQL and waits for its health check, starts Zabbix Server, then starts the frontend and waits for its health check. Compose `start` preserves the containers and database volume.

**Isolated test on 2 December 2026.** The script rejected a project with missing containers. After an isolated WSL reboot, systemd started the three original containers in order with Docker Compose 2.40.3. The boot ID changed, container IDs and restart policies matched the baseline, and the PostgreSQL schema and test row survived. The private API returned Zabbix 8.0.0. The lab used synthetic data and unpublished ports. The startup unit is ready for a VPS maintenance window. The VPS stayed on the verified manual startup procedure during this test.

Before enabling the unit on the VPS, confirm the latest backup and the deployed Compose directory. Install the root-owned script at `/usr/local/lib/velar-zabbix/start-pilot.sh` and the unit at `/etc/systemd/system/velar-zabbix-startup.service`, then reload systemd and enable the unit without starting it. In the authorized reboot window, verify a successful unit result, the same container IDs and PostgreSQL volume, a fresh Agent 2 sample and the Office reading. Check the site outside the VPS and confirm the firewall and Fail2ban returned. Disable the unit to restore manual startup on the next reboot.

To check sustained operation, record the Office alert source, backup freshness and external site availability each day for seven days after the VPS test. The unit verifies the boot sequence. Ongoing source health is tracked by the monitoring checks. Independent restore acceptance still uses the other operator's original result.

#### 5 December 2026 automatic startup result

The StayCloud serial console returned `uptime`, the recovery MCP confirmed backup `20261204T062458Z` within the 36-hour limit, and both public pages returned HTTP 200. After the owner authorized the immediate maintenance, the VPS received one orderly reboot and reported a new boot ID.

- The startup unit completed with exit code 0 about 40 seconds after boot. It started PostgreSQL, Zabbix Server and the frontend in order. The original containers and PostgreSQL volume matched the baseline. The database kept schema `8000000|8000000` and one matching monitored host. PostgreSQL and the frontend became healthy, and the private API returned Zabbix 8.0.0.
- The Office first displayed a fresh successful Zabbix reading 77 seconds after boot on the VPS clock. Agent 2 delivered a fresh memory sample 90 seconds after boot. SSH, Docker, the firewall, Fail2ban, the Office and both collection timers were active.
- The external checks captured HTTP 521 during the restart and verified HTTP 200 for both public pages about 32 seconds after the first observed HTTP 521. The direct origin also returned HTTP 200 for both pages. That 32-second interval uses external probe times. The service startup intervals use the VPS clock.

The test required no manual Zabbix start. A later read-only check at 03:32 BRT returned HTTP 200 for both public pages. The recovery MCP confirmed backup `20261205T062558Z`, captured at 03:26 BRT, within the 36-hour threshold. The seven-day observation and independent restore retest remain open.

### VPS metrics with Agent 2

The `VELAR VPS` host receives active checks every minute over TLS-PSK. The agent overlay (`infra/compose.zabbix-agent2.yml`) binds Zabbix Server's receiver to `127.0.0.1:10051`. Agent 2 has no passive listener. Keep the PSK under `/etc/zabbix/` and in Zabbix host encryption settings.

The Agent 2 systemd files and collector (`infra/zabbix-agent2/`) run a separate Docker inventory collector every minute. It reads container names, runtime states and available Docker health checks, then writes a sanitized snapshot readable by the `zabbix` group. Agent 2 reads that snapshot without Docker socket access. A stale snapshot is rejected after three minutes. Container discovery creates state and health items for each container, including stopped containers. `not reported` indicates Docker did not report a health status for that container.

In **Monitoring → Latest data**, filter by `VELAR VPS`. Check CPU utilization, available and used RAM, root filesystem usage and free space, and the Docker totals, states and health. For service status, run `systemctl is-active zabbix-agent2.service velar-zabbix-docker.timer`. Roll back by disabling those two units and recreating only Zabbix Server with its prior manifests, omitting the Agent 2 overlay. Keep the ntfy overlay for alerts.

### Services and backup freshness

In **Monitoring → Latest data**, filter the `VELAR VPS` host by the `systemd` or `backup` component tag. Native Agent 2 items report the active state of selected services, sockets and timers every minute. Two separate items report the latest systemd result for the local backup and B2 upload jobs.

The backup freshness collector runs every five minutes. The local success time comes from `SHA256SUMS` in the newest finalized backup directory with the required nonempty archives. The [local backup procedure](BACKUP-B2.md) validates checksums before publishing that directory. B2 success comes from the latest exact `B2_UPLOAD_OK` message in the upload service journal. The collector publishes timestamps and ages, with status `ok` through 36 hours, `stale` after 36 hours and `unknown` if success evidence is missing. Missing timestamps or ages are discarded by Zabbix. When the status is `unknown`, any older numeric value in Latest data is historical.

Check the collector with `systemctl status velar-zabbix-backups.timer` or `sudo journalctl -u velar-zabbix-backups.service`. To revert the backup collector, disable its timer, restore the previous Agent 2 configuration from `/etc/zabbix/velar-agent2.conf.before-backup-checks` and restart only Agent 2. The collector reads backup metadata and journal evidence. Backup restore has its own acceptance test.

### Zabbix database backup and restore

Identify the `database` service in the `velar-zabbix-vps` Compose project and check available memory and disk space. Create a custom-format `pg_dump` of the `zabbix` database in a private temporary directory and verify its SHA-256 checksum. Restore with `pg_restore --exit-on-error --single-transaction` into a disposable container using the same PostgreSQL image as the source, its own volume, resource limits, no network and no published ports.

Compare the required and optional schema versions from `dbversion`, the number of public tables and row counts for `hosts`, `items`, `triggers` and `users` against the source. Confirm that the production containers retain their IDs and start times, check the public site again, and remove the temporary dump, container and volume. Record sanitized results in the roadmap. Verify the recurring backup separately by restoring a retained copy that contains the dedicated Zabbix database.

The [Zabbix recovery MCP](../infra/MCP-ZABBIX-RECOVERY.md) checks recurring backup coverage and runs the retained-copy drill. The existing local backup adds the Zabbix archive and metadata before building its SHA-256 manifest. The backup collector reports dedicated database coverage to the `VELAR VPS` host.

On 25 November 2026, snapshot `20261125T062207Z` restored in isolated PostgreSQL in 22.82 seconds. The restore confirmed SHA-256, 230 public tables and four configuration-table counts. The independent retest remains open until the operator's original response and internal record are available. [Restore JSON](https://github.com/raphaelguterres/velarcyber-website/blob/6bd6ba63709aeee1b2f38ecd81de191ea9a1bca7/restore-zabbix-20261125.json) · [Draft PR #16](https://github.com/raphaelguterres/velarcyber-website/pull/16) · [Acceptance fields](../infra/MCP-ZABBIX-RECOVERY.md#reteste-por-outro-operador)

### Private ntfy notifications

The `VELAR public HTTPS via ntfy` action sends a notification after three consecutive failures and sends a recovery on the first successful check after the failure. The webhook uses the existing private `indexer-alerts` topic, with a dedicated write-only publisher whose token is stored as a secret Zabbix macro. Include the ntfy Compose overlay (`infra/compose.zabbix-ntfy.yml`) when recreating the pilot. It connects only Zabbix Server to the ntfy Docker network, leaving published ports unchanged.

For a delivery test, use a separate host and action scoped to its trigger. Start with a healthy HTTP test, switch the test to a controlled non-200 endpoint, then restore the healthy endpoint. Verify one problem and one recovery message in ntfy and disable the test action and host. Delivery on an operator's device and outage detection independent of the VELAR VPS are tracked separately in the roadmap.

The private ntfy topic received both events in the 18 November HTTPS exercise and in the separate 23 November backup-age exercise. Direct receipt of both pairs on the operator's phone is pending. The operator already confirmed both external UptimeRobot email events on the phone. [Delivery evidence](REVISAO-PENDENCIAS-ESCRITORIO.md#detecção-e-recuperação)

### External availability and email alerts

UptimeRobot runs the availability check and sends [email alerts](https://help.uptimerobot.com/en/articles/11360978-understanding-notification-channels-in-uptimerobot) outside the VELAR VPS. The operator signs in with the email address that should receive notifications. Assign the email contact to both DOWN and UP events on the production and test monitors. Confirm that new mail notifications are enabled in the operator's existing mail app on the phone.

Create the production HTTPS monitor for `https://velarcyber.com/` and confirm its first healthy check. This monitors public availability through Cloudflare. A reported outage can originate in the VPS, DNS, Cloudflare or the site itself. The initial preflight returned HTTP 200 and `CF-Cache-Status: DYNAMIC`. Recheck cache behavior if CDN rules change.

For the isolated test, create a keyword monitor named `[TESTE] VELAR | Avisos externos` for `https://velarcyber.com/exemplo-relatorio.html`. Establish UP using the marker `Relatório demonstrativo`. In that test monitor only, require a nonexistent marker and wait for DOWN and the first email. Restore the original marker and wait for UP and the recovery email. Record event times and confirm receipt in the phone mail app before marking the test complete. Then pause the test monitor. Keep the production monitor active throughout.

### Capacity check for the shared VPS

Run this in an authenticated VPS shell during normal activity and repeat during a busy period. Docker stats require an account with Docker access. These commands inspect capacity without changing services.

```bash
nproc
free -m
df -h / /var/lib/docker
vmstat 2 6
sudo docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'
```

Compare available memory and swap activity, CPU idle and I/O wait, and Docker disk space across both samples. Use the measured margin to set per-service CPU and memory limits before starting the pilot. Keep the frontend bound to loopback and verify the site and portal before and after startup. If the site or portal degrades, stop the pilot Compose project while preserving its database volume. An HTTPS check running on this VPS shares its failure domain. Use an external checker and validate failure and recovery delivery independently.

1. Provision Zabbix Server, a dedicated database and a private frontend on the monitoring host. Select a supported release and record the version, access path, backup and restore procedure. Configure a private route for agent traffic.
2. From the monitoring host, check `https://velarcyber.com/` through Cloudflare. Verify the certificate and hostname, expected HTTP status and a stable page marker. Record latency and configure certificate expiry monitoring separately. Use read-only checks and validate lead submissions separately with an approved test scope.
3. Baseline production resource usage. Pilot Zabbix Agent 2 active checks with per-host TLS credentials. Collect CPU, memory, disk usage, service state and freshness of the last successful backup. Add container health through the existing health monitor where available or an approved limited collector. Keep the agent out of the Docker group and deny direct access to the Docker socket.
4. Start with alerts for repeated HTTPS failure, missing telemetry, critical disk usage and overdue backups. Record each threshold, observation window and recipient. Verify an alert and a recovery notification using a controlled test target, then confirm the production checks still pass.
5. Verify metrics arrive, the monitoring frontend and database remain private, backups of the Zabbix configuration and database can be restored and resource use stays within the recorded limits. Record test dates and sanitized results in the roadmap before marking deployment complete.

If the pilot affects production, stop the Zabbix agent and revert only the access rules introduced for the rollout. Keep the external HTTPS check and the existing health monitor available during rollback.

References: [Zabbix web monitoring](https://www.zabbix.com/documentation/current/en/manual/web_monitoring), [active agent checks](https://www.zabbix.com/documentation/current/en/manual/concepts/agent) and [TLS configuration](https://www.zabbix.com/documentation/current/en/manual/security).

## Emergency firewall recovery
From the independent authorized VPS console, if necessary:
```bash
sudo /usr/local/sbin/velar-firewall-emergency
```
This disables the dedicated firewall unit and removes its table. Do not use during ordinary operations.

## Static continuity release — 17 November 2026

The initial continuity update replaced `index.html` and added `continuity.css` after checking the prior index hash. Later on 17 November, the manually triggered workflow published static release `44138016819-1` with its own rollback manifest. A read-only check on 18 November confirmed the release was active and Nginx matched its baseline. Use the workflow runbook for the active release and the historical record for the initial manual update. [Deploy and rollback](../deploy/README.md) · [Release evidence](STATIC-RELEASE-20261117.md)

## Backup limitations
Local `/var/backups/velar/` data does not survive total VPS loss. Restic/B2 encryption, retention, key escrow, independent offsite restore and alert delivery are required.

On 23 November 2026, an isolated Ubuntu guest restored PostgreSQL, SQLite, the portal, the site and the lead API from B2 snapshot `8bc5fdf3`. Public DNS/TLS cutover and rollback passed separately on a staging subdomain. Full VPS recovery (SEC-03) remains open. The next exercise requires the long-term B2 recovery key pair, the exact portal release artifact accessible off the VPS and operational credentials for another origin. Rebuild the services there, exercise the alerts and measure recovery time and data loss end to end. [B2 recovery prerequisites](BACKUP-B2.md#recovery-credentials-and-object-lock) · [Restore evidence](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) · [DNS/TLS recovery runbook](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/DNS-TLS-RECOVERY.md#credenciais-para-uma-recuperação-de-produção)
