# Sanitized deployment skeleton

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

The runnable manifest uses official image index digests from
[Docker Hub Nginx](https://hub.docker.com/layers/library/nginx/1.30.6-alpine-slim/images/sha256-ad9dfc1e587169b5eaa810deae98c9c33a588fbc1482396f62eb712efed5df98)
and [Docker Hub Caddy](https://hub.docker.com/layers/library/caddy/2-alpine/).
Update each tag and digest together and rerun the lab to review the update.
