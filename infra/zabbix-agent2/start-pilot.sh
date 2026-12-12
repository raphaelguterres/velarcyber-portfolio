#!/usr/bin/env bash
set -euo pipefail

compose=(docker compose --project-name velar-zabbix-vps --env-file .env
    -f compose.zabbix-pilot.yml -f compose.zabbix-shared-vps.yml
    -f compose.zabbix-ntfy.yml -f compose.zabbix-agent2.yml)
services=(database server frontend)
declare -A containers

"${compose[@]}" config --quiet
for service in "${services[@]}"; do
    container=$("${compose[@]}" ps --all --quiet "$service")
    if [[ -z "$container" || "$container" == *$'\n'* ]]; then
        printf 'Expected one existing Zabbix container for %s.\n' "$service" >&2
        exit 1
    fi
    containers[$service]=$container
done

wait_for_service() {
    local service=$1 expected=$2 state
    local deadline=$((SECONDS + 120))

    while (( SECONDS < deadline )); do
        state=$(docker inspect --format '{{.State.Status}}{{with .State.Health}} {{.Status}}{{end}}' "${containers[$service]}")
        if [[ "$state" == "$expected" ]]; then
            return 0
        fi
        case "$state" in
            exited*|dead*|*' unhealthy') break ;;
        esac
        sleep 2
    done

    printf 'Zabbix service %s did not reach %s (state: %s).\n' "$service" "$expected" "$state" >&2
    return 1
}

for service in "${services[@]}"; do
    printf 'Starting existing Zabbix service %s.\n' "$service"
    "${compose[@]}" start "$service"
    case "$service" in
        server) wait_for_service "$service" running ;;
        *) wait_for_service "$service" 'running healthy' ;;
    esac
done
