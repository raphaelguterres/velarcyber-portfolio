#!/usr/bin/env bash
set -euo pipefail
umask 077

hostname=velar-cutover.test
primary=127.0.0.2
recovery=127.0.0.3
dns_port=10553
https_port=18443
for tool in openssl python3 dnsmasq dig curl; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done

lab=$(mktemp -d -t velar-dns-tls.XXXXXXXX)
pids=()
cleanup() {
    local pid
    for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
    for pid in "${pids[@]}"; do wait "$pid" 2>/dev/null || true; done
    rm -r -- "$lab"
    echo 'DNS_TLS_LAB_CLEANUP_OK'
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=VELAR Cutover Lab CA' \
    -keyout "$lab/ca.key" -out "$lab/ca.pem" >"$lab/openssl.log" 2>&1
printf 'subjectAltName=DNS:%s\nextendedKeyUsage=serverAuth\n' "$hostname" >"$lab/tls.ext"
for origin in primary recovery; do
    openssl req -newkey rsa:2048 -nodes -subj "/CN=$hostname" \
        -keyout "$lab/$origin.key" -out "$lab/$origin.csr" >>"$lab/openssl.log" 2>&1
    openssl x509 -req -in "$lab/$origin.csr" -CA "$lab/ca.pem" -CAkey "$lab/ca.key" \
        -CAcreateserial -days 1 -extfile "$lab/tls.ext" -out "$lab/$origin.crt" >>"$lab/openssl.log" 2>&1
done

cat >"$lab/origin.py" <<'PY'
import json
import ssl
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/api/lead/health"):
            self.send_error(404)
            return
        failed = self.path == "/api/lead/health" and (lab / f"{origin}.unhealthy").exists()
        payload = json.dumps({"origin": origin, "healthy": not failed}, separators=(",", ":")).encode()
        self.send_response(503 if failed else 200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


address, port, origin, directory = sys.argv[1:]
lab = Path(directory)
with HTTPServer((address, int(port)), Handler) as server:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(lab / f"{origin}.crt", lab / f"{origin}.key")
    server.socket = context.wrap_socket(server.socket, server_side=True)
    (lab / f"{origin}.ready").touch()
    server.serve_forever()
PY

for origin in primary recovery; do
    python3 "$lab/origin.py" "${!origin}" "$https_port" "$origin" "$lab" >"$lab/$origin.log" 2>&1 &
    pids+=("$!")
done
printf '%s %s\n' "$primary" "$hostname" >"$lab/hosts"
dnsmasq --keep-in-foreground --conf-file=/dev/null --no-hosts --no-resolv --user="$(id -un)" \
    --listen-address=127.0.0.1 --bind-interfaces --port="$dns_port" \
    --pid-file= --local=/.test/ --addn-hosts="$lab/hosts" >"$lab/dns.log" 2>&1 &
dns_pid=$!
pids+=("$dns_pid")

resolve() {
    dig @127.0.0.1 -p "$dns_port" "$hostname." A +short +tries=1 +timeout=1 2>/dev/null
}

wait_for_dns() {
    local expected=$1 attempt
    for attempt in {1..30}; do
        kill -0 "$dns_pid" || { cat "$lab/dns.log" >&2; return 1; }
        if [[ $(resolve) == "$expected" ]]; then return 0; fi
        sleep 0.1
    done
    echo "DNS did not resolve to $expected" >&2
    return 1
}

point_dns_to() {
    printf '%s %s\n' "$1" "$hostname" >"$lab/hosts.next"
    mv -- "$lab/hosts.next" "$lab/hosts"
    kill -HUP "$dns_pid"
    wait_for_dns "$1"
}

probe() {
    local origin=$1 endpoint=$2 expected_code=$3 expected_health=$4 address status
    address=$(resolve)
    [[ $address == "${!origin}" ]]
    status=$(curl --silent --show-error --max-time 3 --noproxy '*' --cacert "$lab/ca.pem" \
        --resolve "$hostname:$https_port:$address" --output "$lab/body" --write-out '%{http_code}' \
        "https://$hostname:$https_port$endpoint")
    [[ $status == "$expected_code" ]]
    [[ $(cat "$lab/body") == "{\"origin\":\"$origin\",\"healthy\":$expected_health}" ]]
}

wait_for_dns "$primary"
for attempt in {1..30}; do
    if [[ -e $lab/primary.ready && -e $lab/recovery.ready ]]; then break; fi
    sleep 0.1
done
if [[ ! -e $lab/primary.ready || ! -e $lab/recovery.ready ]]; then
    cat "$lab/primary.log" "$lab/recovery.log" >&2
    exit 1
fi
probe primary / 200 true
probe primary /api/lead/health 200 true
echo 'DNS_TLS_BASELINE_OK origin=primary site=200 health=200'

tls_code=0
curl --silent --show-error --max-time 3 --noproxy '*' --cacert "$lab/ca.pem" \
    --resolve "wrong-name.test:$https_port:$primary" --output /dev/null \
    "https://wrong-name.test:$https_port/" 2>"$lab/wrong-name.log" || tls_code=$?
[[ $tls_code == 60 ]]
echo 'DNS_TLS_NAME_MISMATCH_REJECTED curl=60'

point_dns_to "$recovery"
probe recovery / 200 true
probe recovery /api/lead/health 200 true
echo 'DNS_TLS_CUTOVER_OK origin=recovery site=200 health=200'

touch "$lab/recovery.unhealthy"
probe recovery /api/lead/health 503 false
echo 'DNS_TLS_ROLLBACK_TRIGGER status=503'

point_dns_to "$primary"
probe primary / 200 true
probe primary /api/lead/health 200 true
echo 'DNS_TLS_ROLLBACK_OK origin=primary site=200 health=200'
