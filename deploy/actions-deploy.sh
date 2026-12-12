#!/usr/bin/env bash
# Run only from the manual Actions workflow on the protected default branch.
set -Eeuo pipefail
umask 077

operation="${OPERATION:-}"
case "$operation" in status|transport-check|publish|rollback) ;; *) echo "Invalid operation" >&2; exit 2 ;; esac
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
# Keep the existing pinned SSH host identity while switching to the NetBird
# address. The private transport is mandatory: an absent variable or an
# unavailable VPN stops the operation instead of falling back to the public host.
: "${VELAR_DEPLOY_PRIVATE_HOST:?Environment variable missing: VELAR_DEPLOY_PRIVATE_HOST (NetBird transport is required)}"
private_host="$VELAR_DEPLOY_PRIVATE_HOST"
if ! [[ "$private_host" =~ ^100\.([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})$ ]] ||
   ! (( 10#${BASH_REMATCH[1]} >= 64 && 10#${BASH_REMATCH[1]} <= 127 &&
        10#${BASH_REMATCH[2]} <= 255 && 10#${BASH_REMATCH[3]} <= 255 )); then
  echo "Expected a NetBird IPv4 address in 100.64.0.0/10" >&2
  exit 2
fi
route="$(ip -o -4 route get "$private_host")"
[[ " $route " == *" dev wt0 "* ]] || {
  echo "The VPS is not reachable through the NetBird interface" >&2
  exit 2
}
host_key_alias="$VELAR_DEPLOY_HOST"
if (( 10#$port != 22 )); then
  host_key_alias="[$host_key_alias]:$port"
fi
ssh_options+=(-o "HostKeyAlias=$host_key_alias" -o BindInterface=wt0)
target="$private_host"
port=22
remote="${VELAR_DEPLOY_USER}@${target}"

if [[ "$operation" == "transport-check" ]]; then
  : "${VELAR_DEPLOY_PRIVATE_HOST:?Private transport must be configured for this check}"
  probe="$(ssh -p "$port" "${ssh_options[@]}" "$remote" \
    'mktemp /var/lib/velar-deploy/incoming/.transport-check.XXXXXXXXXX')"
  [[ "$probe" =~ ^/var/lib/velar-deploy/incoming/\.transport-check\.[A-Za-z0-9]{10}$ ]] || {
    echo "Unexpected staging path returned by the VPS" >&2
    exit 1
  }
  trap 'ssh -p "$port" "${ssh_options[@]}" "$remote" "rm -f -- $probe" >/dev/null || true; rm -rf -- "$workspace"' EXIT
  printf 'velar-private-deploy-check\n' > "$workspace/probe"
  scp -P "$port" "${ssh_options[@]}" "$workspace/probe" "$remote:$probe"
  local_checksum="$(sha256sum "$workspace/probe")"
  remote_checksum="$(ssh -p "$port" "${ssh_options[@]}" "$remote" "sha256sum $probe")"
  [[ "${local_checksum%% *}" == "${remote_checksum%% *}" ]] || {
    echo "Private SCP upload checksum does not match" >&2
    exit 1
  }
  ssh -p "$port" "${ssh_options[@]}" "$remote" "rm -f -- $probe"
  trap 'rm -rf -- "$workspace"' EXIT
  ssh -p "$port" "${ssh_options[@]}" "$remote" \
    "sudo -n /usr/local/sbin/velar-site-deploy status"
  echo "Private deploy transport verified: SSH status and SCP checksum."
  exit 0
fi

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
