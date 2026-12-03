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

The test builds the images defined in the Compose model, validates both
server configurations, and starts the containers from those local builds. It checks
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

The Sprint 01 Compose model uses local builds from `Dockerfile.nginx-patched`
and `Dockerfile.caddy-patched`. Both Dockerfiles pin their base images by
digest and their patched runtime packages by version. GitHub Actions builds
the images once for the DevSecOps gate, then uses the checksummed image
archive for the Trivy scan and the HTTP tests. The production VPS release
uses a separate workflow.
