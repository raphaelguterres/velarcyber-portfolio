#!/usr/bin/env bash
# Run only from the manual Actions workflow on the protected default branch.
set -Eeuo pipefail
umask 077

operation="${OPERATION:-}"
case "$operation" in status|publish|rollback) ;; *) echo "Invalid operation" >&2; exit 2 ;; esac
: "${VELAR_DEPLOY_HOST:?Environment secret missing: VELAR_DEPLOY_HOST}"
: "${VELAR_DEPLOY_USER:?Environment secret missing: VELAR_DEPLOY_USER}"
: "${VELAR_DEPLOY_SSH_KEY:?Environment secret missing: VELAR_DEPLOY_SSH_KEY}"
: "${VELAR_DEPLOY_KNOWN_HOSTS:?Environment secret missing: VELAR_DEPLOY_KNOWN_HOSTS}"

[[ "$VELAR_DEPLOY_HOST" =~ ^[A-Za-z0-9.-]+$ ]] || { echo "Invalid host" >&2; exit 2; }
[[ "$VELAR_DEPLOY_USER" =~ ^[a-z_][a-z0-9_-]*$ ]] || { echo "Invalid username" >&2; exit 2; }
port="${VELAR_DEPLOY_PORT:-22}"
[[ "$port" =~ ^[0-9]{1,5}$ ]] && ((10#$port > 0 && 10#$port < 65536)) || { echo "Invalid SSH port" >&2; exit 2; }

workspace="$(mktemp -d)"
trap 'rm -rf -- "$workspace"' EXIT
printf '%s\n' "$VELAR_DEPLOY_SSH_KEY" > "$workspace/key"
printf '%s\n' "$VELAR_DEPLOY_KNOWN_HOSTS" > "$workspace/known_hosts"
chmod 600 "$workspace/key" "$workspace/known_hosts"
ssh_options=(
  -i "$workspace/key"
  -o BatchMode=yes
  -o IdentitiesOnly=yes
  -o StrictHostKeyChecking=yes
  -o UserKnownHostsFile="$workspace/known_hosts"
  -o ConnectTimeout=12
  -o ConnectionAttempts=2
  -o ForwardAgent=no
  -o PasswordAuthentication=no
  -o LogLevel=ERROR
)
remote="${VELAR_DEPLOY_USER}@${VELAR_DEPLOY_HOST}"

if [[ "$operation" == "status" ]]; then
  ssh -p "$port" "${ssh_options[@]}" "$remote" \
    "sudo -n /usr/local/sbin/velar-site-deploy status"
  exit 0
fi

if [[ "$operation" == "rollback" ]]; then
  release="${ROLLBACK_RELEASE_ID:-}"
  [[ "$release" =~ ^[0-9]{7,20}-[0-9]{1,3}$ ]] || { echo "Invalid rollback release ID" >&2; exit 2; }
  ssh -p "$port" "${ssh_options[@]}" "$remote" \
    "sudo -n /usr/local/sbin/velar-site-deploy rollback $release"
  exit 0
fi

# Only the checked-out, reviewed main branch can be packaged by this workflow.
[[ "${GITHUB_REF:-}" == "refs/heads/main" ]] || { echo "Publication only allowed from main" >&2; exit 2; }
[[ "${GITHUB_RUN_ID:-}" =~ ^[0-9]{7,20}$ && "${GITHUB_RUN_ATTEMPT:-}" =~ ^[0-9]{1,3}$ ]] || {
  echo "Invalid GitHub run metadata" >&2; exit 2;
}
release="${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
test -s site/index.html
test -s site/style.css
test -s site/v7-form.js
tar -C site -czf "$workspace/site.tar.gz" .
sha256sum "$workspace/site.tar.gz" | awk '{print $1}' > "$workspace/sha256.txt"

ssh -p "$port" "${ssh_options[@]}" "$remote" \
  "install -d -m 0700 /var/lib/velar-deploy/incoming/$release"
scp -P "$port" "${ssh_options[@]}" \
  "$workspace/site.tar.gz" "$workspace/sha256.txt" \
  "$remote:/var/lib/velar-deploy/incoming/$release/"
ssh -p "$port" "${ssh_options[@]}" "$remote" \
  "sudo -n /usr/local/sbin/velar-site-deploy publish $release"

echo "Site release $release published and verified on Nginx loopback."
# Public Cloudflare response is informative only; WAF may block GitHub-hosted runners.
if curl -fsSI --retry 1 --connect-timeout 6 --max-time 15 https://velarcyber.com/ >/dev/null; then
  echo "Cloudflare public HTTPS returned a successful response."
else
  echo "::warning::Public HTTPS smoke check from GitHub runner was inconclusive; verify from an authorized client."
fi
