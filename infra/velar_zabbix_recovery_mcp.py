"""MCP local para a continuidade do banco do Zabbix da VELAR."""

import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations


mcp = FastMCP("VELAR Zabbix Recovery")
HELPER = "/usr/local/sbin/velar-zabbix-recovery"


def call_vps(command: list[str], timeout: int) -> dict[str, Any]:
    host = os.environ.get("VELAR_ZABBIX_SSH_HOST", "")
    identity = os.environ.get("VELAR_ZABBIX_SSH_IDENTITY", "")
    user = os.environ.get("VELAR_ZABBIX_SSH_USER", "velar-admin")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", host) or not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        return {"status": "inconclusivo", "motivo": "configure_o_destino_ssh_local"}
    if not identity or not Path(identity).is_file():
        return {"status": "inconclusivo", "motivo": "configure_a_chave_ssh_local"}
    ssh = "ssh"
    if os.name == "nt":
        if not os.environ.get("ProgramData"):
            return {"status": "inconclusivo", "motivo": "configure_programdata_no_mcp"}
        ssh = str(Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/OpenSSH/ssh.exe")
    try:
        reply = subprocess.run(
            [ssh, "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "IdentitiesOnly=yes",
             "-o", "ClearAllForwardings=yes", "-o", "ConnectTimeout=7", "-o", "ServerAliveInterval=15",
             "-i", identity, "-l", user, host, *command], stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"status": "inconclusivo", "motivo": "tempo_limite_da_operacao"}
    except OSError:
        return {"status": "inconclusivo", "motivo": "cliente_ssh_indisponivel"}
    if reply.returncode == 255:
        return {"status": "inconclusivo", "motivo": "conexao_ssh_indisponivel"}
    try:
        result = json.loads(reply.stdout)
    except ValueError:
        result = None
    if not isinstance(result, dict) or "status" not in result:
        return {"status": "falha", "motivo": "backend_remoto_indisponivel"}
    return result


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def verificar_backup_zabbix() -> dict[str, Any]:
    """Verifica cobertura e idade do banco Zabbix no último backup local finalizado."""
    return call_vps(["sudo", "-n", HELPER, "status"], timeout=20)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True))
def restaurar_copia_retida_zabbix(snapshot: str | None = None) -> dict[str, Any]:
    """Testa uma cópia retida em PostgreSQL temporário isolado na VPS e devolve métricas."""
    if snapshot is not None and not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", snapshot):
        raise ValueError("Use o identificador do backup no formato AAAAMMDDTHHMMSSZ.")
    arguments = ["sudo", "-n", HELPER, "restore"]
    if snapshot is not None:
        arguments.append(snapshot)
    return call_vps(arguments, timeout=360)


if __name__ == "__main__":
    mcp.run(transport="stdio")
