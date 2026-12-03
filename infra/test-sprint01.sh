#!/usr/bin/env bash
set -euo pipefail

infra_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
compose=(docker compose --project-name "velar-sprint01-$$" --env-file /dev/null -f "$infra_dir/compose.sprint01.yml")

"${compose[@]}" config --quiet
case "$#:${1-}" in
    0:) "${compose[@]}" build ;;
    1:--no-build)
        images=$("${compose[@]}" config --images)
        while IFS= read -r image; do
            docker image inspect "$image" >/dev/null
        done <<< "$images"
        ;;
    *) printf 'Usage: %s [--no-build]\n' "$0" >&2; exit 2 ;;
esac
cleanup() {
    status=$?
    if (( status != 0 )); then
        "${compose[@]}" logs --no-color || true
    fi
    "${compose[@]}" down --volumes
}
trap cleanup EXIT

"${compose[@]}" run --rm --no-deps website -t
"${compose[@]}" run --rm --no-deps proxy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
"${compose[@]}" up --no-build -d
endpoint=$("${compose[@]}" port proxy 8080)
[[ "$endpoint" == 127.0.0.1:* ]]
[[ -z $("${compose[@]}" port website 8080 2>/dev/null || true) ]]

headers=$(curl --noproxy '*' --retry 10 --retry-connrefused --retry-delay 1 --max-time 5 --fail --silent --show-error --dump-header - --output /dev/null "http://$endpoint/")
for header in 'X-Content-Type-Options: nosniff' 'X-Frame-Options: DENY' 'Referrer-Policy: strict-origin-when-cross-origin'; do
    printf '%s\n' "$headers" | tr -d '\r' | grep --ignore-case --fixed-strings --line-regexp "$header" >/dev/null
done

curl --noproxy '*' --fail --silent --show-error --max-time 5 "http://$endpoint/" | cmp - "$infra_dir/../site/index.html"
status_code=$(curl --noproxy '*' --silent --show-error --max-time 5 --output /dev/null --write-out '%{http_code}' "http://$endpoint/__velar_sprint01_missing__")
[[ "$status_code" == 404 ]]
echo "Compose, Nginx, Caddy, loopback, headers and static responses passed."
