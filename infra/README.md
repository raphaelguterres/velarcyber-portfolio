# Sanitized deployment skeleton

These manifests are **reference examples only**, not a full copy of production. They do not include TLS private keys, DNS credentials, Compose secrets, Wazuh registration keys or server-specific firewall rules.

- `compose.site.example.yml`: non-root read-only static web container on loopback.
- `nginx.conf.example`: Nginx configured for unprivileged port 8080 and temporary files under /tmp.
- `Caddyfile.example`: minimal reverse-proxy pattern.

## Before deployment
Review and pin image digests, test on a staging port, validate Nginx and Caddy configs, inspect unexpected ports and review volumes. Preserve the previous image and container until rollback is tested. Never run these examples against production without checking the active architecture.
