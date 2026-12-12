"""Open the private VELAR operations panels through SSH."""

import argparse
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
import webbrowser


HOST = "127.0.0.1"
LOCAL_PORT = 8781
URL = f"http://{HOST}:{LOCAL_PORT}"
ZABBIX_PORT = 18080
ZABBIX_URL = f"http://{HOST}:{ZABBIX_PORT}"
SETTINGS = Path(__file__).with_name(".env.escritorio.local")


def ssh_command(include_zabbix=False):
    try:
        settings = dict(
            line.split("=", 1)
            for line in SETTINGS.read_text(encoding="utf-8-sig").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )
        remote = settings["SSH_HOST"].strip()
        private_host = settings.get("SSH_PRIVATE_HOST", "").strip() or remote
        user = settings["SSH_USER"].strip()
        identity = Path(settings["SSH_IDENTITY"].strip()).expanduser()
    except (KeyError, OSError, ValueError) as exc:
        raise RuntimeError("Falta configurar o acesso SSH privado do Escritório.") from exc

    host_pattern = r"[A-Za-z0-9][A-Za-z0-9.:-]*"
    if not all(re.fullmatch(host_pattern, host) for host in (remote, private_host)):
        raise RuntimeError("O endereço SSH do Escritório é inválido.")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", user) or not identity.is_file():
        raise RuntimeError("Confira o usuário e o caminho da chave SSH do Escritório.")
    command = [
        "ssh", "-N", "-T", "-o", "StrictHostKeyChecking=yes",
        "-o", "ExitOnForwardFailure=yes", "-o", "ConnectTimeout=10",
        "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
        "-o", "IdentitiesOnly=yes", "-i", str(identity), "-l", user,
        "-L", f"{HOST}:{LOCAL_PORT}:{HOST}:8781",
    ]
    if private_host != remote:
        command.extend(("-o", f"HostKeyAlias={remote}"))
    if include_zabbix:
        command.extend(("-L", f"{HOST}:{ZABBIX_PORT}:{HOST}:18080"))
    return [*command, private_host]


def read_office(tunnel):
    http = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if tunnel.poll() is not None:
            raise RuntimeError("O SSH encerrou antes de conectar ao Escritório.")
        try:
            with http.open(f"{URL}/health", timeout=3) as response:
                if response.read(16).strip() == b"ok":
                    break
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(0.3)
    else:
        raise RuntimeError("O Escritório da VPS não respondeu pelo túnel SSH.")

    deadline = time.monotonic() + 15
    try:
        with http.open(f"{URL}/api/events", timeout=10) as response:
            for line in response:
                if time.monotonic() >= deadline:
                    break
                if line.startswith(b"data: "):
                    packet = json.loads(line[6:])
                    if packet.get("demo") is False and packet.get("stations"):
                        return packet["stations"]
    except (URLError, TimeoutError, ConnectionError, ValueError) as exc:
        raise RuntimeError("O painel abriu, mas a leitura da VPS não chegou.") from exc
    raise RuntimeError("O painel abriu sem confirmar dados da VPS.")


def check_zabbix(tunnel):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if tunnel.poll() is not None:
            raise RuntimeError("O SSH encerrou antes de conectar ao Zabbix.")
        try:
            with closing(HTTPConnection(HOST, ZABBIX_PORT, timeout=3)) as http:
                http.request("GET", "/")
                with http.getresponse() as response:
                    if response.status == 200:
                        page = response.read(65536).lower()
                        if b"zabbix" in page and b'name="password"' in page:
                            return
        except (HTTPException, OSError):
            pass
        time.sleep(0.3)
    raise RuntimeError("A página de login do Zabbix não respondeu pelo túnel SSH.")


def main():
    parser = argparse.ArgumentParser(description="Abrir o Escritório privado da VELAR.")
    parser.add_argument("--paineis", action="store_true", help="Abrir o Escritório e o Zabbix.")
    parser.add_argument("--verificar", action="store_true", help="Conferir o acesso e fechar o túnel.")
    args = parser.parse_args()

    try:
        with socket.socket() as port:
            if port.connect_ex((HOST, LOCAL_PORT)) == 0:
                raise RuntimeError(
                    f"A porta local {LOCAL_PORT} já está em uso. Se for o Escritório local "
                    "ou outro túnel, encerre-o pelo terminal em que foi iniciado e tente novamente. "
                    "Para manter os dois acessos, use a alternativa IPv6: "
                    "ssh -N -L '[::1]:8781:127.0.0.1:8781' <operador>@<host-privado> "
                    "e acesse http://localhost:8781/."
                )
        if args.paineis:
            with socket.socket() as port:
                if port.connect_ex((HOST, ZABBIX_PORT)) == 0:
                    raise RuntimeError(
                        f"A porta local {ZABBIX_PORT} já está em uso. Confira se já existe "
                        "um túnel para o Zabbix antes de iniciar outro."
                    )
        with subprocess.Popen(ssh_command(args.paineis)) as tunnel:
            try:
                stations = read_office(tunnel)
                print(f"Escritório da VPS confirmado em {URL}/", flush=True)
                for label, name in (("Alertas", "alerts"), ("Backups", "backup"), ("Docker", "infra")):
                    state = stations.get(name, {})
                    print(f"{label}: {state.get('status', 'unavailable')}", flush=True)
                if args.paineis:
                    check_zabbix(tunnel)
                    print(f"Login do Zabbix confirmado em {ZABBIX_URL}/", flush=True)
                if args.verificar:
                    return 0
                urls = (URL, ZABBIX_URL) if args.paineis else (URL,)
                for url in urls:
                    try:
                        browser_opened = webbrowser.open(f"{url}/")
                    except (OSError, webbrowser.Error):
                        browser_opened = False
                    if not browser_opened:
                        print(f"O navegador não abriu automaticamente. Abra manualmente {url}/", flush=True)
                print("Mantenha este terminal aberto enquanto usa o painel. Ctrl+C encerra o túnel.", flush=True)
                return tunnel.wait()
            finally:
                if tunnel.poll() is None:
                    tunnel.terminate()
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError) as exc:
        print(f"Escritório: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
