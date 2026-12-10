# Sanitized deployment skeleton

**Documentation reviewed 5 December 2026.** The shared VPS startup sequence was verified on 5 December. [Operations](../docs/OPERATIONS.md) · [CI in main](../docs/DEVSECOPS.md)

These manifests are **reference examples only**, not a full copy of production. They do not include TLS private keys, DNS credentials, Compose secrets, Wazuh registration keys or server-specific firewall rules.

- `compose.site.example.yml`: non-root read-only static web container on loopback.
- `nginx.conf.example`: Nginx configured for unprivileged port 8080 and temporary files under /tmp.
- `Caddyfile.example`: minimal reverse-proxy pattern.

## Before deployment
Review and pin image digests, test on a staging port, validate Nginx and Caddy configs, inspect unexpected ports and review volumes. Preserve the previous image and container until rollback is tested. Never run these examples against production without checking the active architecture.

## Sprint 01 local lab

Run from the repository root on Linux or WSL with Docker Compose v2, Bash and curl.

```bash
bash infra/test-sprint01.sh
```

The test validates the Compose model, runs `nginx -t` and `caddy validate`
with the pinned runtime images, then starts both containers. It checks
that only Caddy publishes a host port (an ephemeral IPv4 loopback port),
that the proxy serves the exact checked-in homepage with security headers,
and that a missing path returns 404. The script removes its test
containers, network and volumes when it exits.

Both services run as UID/GID 101 with read-only root filesystems and all
Linux capabilities dropped. Writable runtime directories use tmpfs.
The lab serves static files over local HTTP and requires zero credentials.
TLS, Cloudflare and the contact form backend are outside the lab scope.
The PR workflow runs the same test on a hosted runner without deployment
credentials.

The Compose file builds Caddy and Nginx using Dockerfiles with digest-pinned bases. The workflow reuses the same built images for scanning and HTTP tests. Review the Dockerfile references and rerun the lab when updating either base. [PR #21](https://github.com/raphaelguterres/velarcyber-website/pull/21)

## Zabbix pilot

Run the isolated pilot on an independent Linux monitoring host with Docker Compose v2. The Compose project uses Zabbix 8.0 LTS and its own PostgreSQL 17 database. Only the frontend is published, on IPv4 loopback port 18080. The Zabbix server has outbound connectivity for HTTPS checks. The database is on an internal network. Review current image patches and record resolved digests before operational deployment.

For the shared VELAR VPS, use project name `velar-zabbix-vps` and add `-f infra/compose.zabbix-shared-vps.yml` after the base file on every Compose command. This caps the pilot at 768 MiB of RAM and 0.90 vCPU in total while automatic startup on the monitored VPS is provided by the systemd unit verified on 5 December. The Compose restart policies remain independent of that unit. When initializing an empty pilot database, check host headroom first, then start only the database with `VELAR_ZABBIX_DB_LIMIT=768m`. Stream the image's `create.sql.gz` through `gzip -dc` in a noninteractive one-off container to `psql -X -v ON_ERROR_STOP=1` inside the dedicated database container. If running a script over SSH standard input, redirect the one-off container's input from `/dev/null`. The SQL file manages its own transaction. Remove the override before starting the full project, bringing the database back to 256 MiB. When invoking Compose through `sudo`, pass the override explicitly to the privileged process.

From the repository root, create a protected local configuration file and start the pilot. Reuse the same file across restarts because the database credential is set at volume initialization.

```bash
umask 077
if [ ! -e infra/.env.zabbix-pilot ]; then
  printf 'VELAR_ZABBIX_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)" > infra/.env.zabbix-pilot
fi
docker compose --env-file infra/.env.zabbix-pilot -f infra/compose.zabbix-pilot.yml config --quiet
docker compose --env-file infra/.env.zabbix-pilot -f infra/compose.zabbix-pilot.yml up -d
```

Access `http://127.0.0.1:18080` locally or forward that loopback port through authorized SSH. After initialization, sign in using the [Zabbix initial login procedure](https://www.zabbix.com/documentation/8.0/en/manual/installation/frontend#log-in) and change the default administrator password immediately.

In **Data collection → Hosts**, create a monitored host named `VELAR public website` with no agent interface. Add a scenario named `Public HTTPS` with a 1-minute interval and a GET step named `Home` for `https://velarcyber.com/`. Set the expected status to `200`, require the stable title `VELAR — Segurança com método`, and enable certificate and hostname verification. Confirm the actual title before adopting it as the required string. In **Monitoring → Latest data**, verify the response code, duration and failed-step count.

For initial alert tuning, use the following problem expression to require three consecutive failures. Set a recovery expression of `last(/VELAR public website/web.test.fail[Public HTTPS])=0` and verify problem and recovery delivery to the approved channel on a controlled test target. See the [operations guide](../docs/OPERATIONS.md#zabbix-rollout-and-acceptance).

```text
count(/VELAR public website/web.test.fail[Public HTTPS],#3,"gt",0)=3
```

Stop the pilot with `docker compose --env-file infra/.env.zabbix-pilot -f infra/compose.zabbix-pilot.yml down`. This preserves the database volume. Agent connectivity and production deployment are later rollout steps.
