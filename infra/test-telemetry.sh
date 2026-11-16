#!/usr/bin/env bash
set -euo pipefail

infra_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
compose=(docker compose --project-name "velar-telemetry-$$" --env-file /dev/null -f "$infra_dir/compose.sprint01.yml")
events=$(mktemp)
cleanup() {
    status=$?
    if (( status != 0 )); then
        "${compose[@]}" ps -a || true
    fi
    rm -f -- "$events"
    "${compose[@]}" down --volumes
}
trap cleanup EXIT

"${compose[@]}" up -d
endpoint=$("${compose[@]}" port proxy 8080)
[[ "$endpoint" == 127.0.0.1:* ]]

request() {
    curl --noproxy '*' --silent --show-error --max-time 5 \
        "$@" \
        --header 'X-Velar-Lab: velar-header-marker' \
        --output /dev/null --write-out '%{http_code}' \
        "http://$endpoint/?check=velar-query-marker"
}

[[ $(request --retry 10 --retry-connrefused --retry-delay 1) == 200 ]]
"${compose[@]}" stop website
[[ $(request) == 502 ]]
"${compose[@]}" exec -T proxy cat /data/velar-access.jsonl > "$events"
python3 "$infra_dir/wazuh/check_events.py" "$events"

if [[ -n ${VELAR_WAZUH_MANAGER:-} ]]; then
    python3 "$infra_dir/wazuh/check_events.py" "$events" --select-status 200 |
        docker exec -i "$VELAR_WAZUH_MANAGER" /var/ossec/bin/wazuh-logtest -q -U 111300:0:json
    python3 "$infra_dir/wazuh/check_events.py" "$events" --select-status 502 |
        docker exec -i "$VELAR_WAZUH_MANAGER" /var/ossec/bin/wazuh-logtest -q -U 111301:7:json
    echo "Wazuh matched the actual Caddy HTTP 200 at level 0 and HTTP 502 at level 7."
fi
