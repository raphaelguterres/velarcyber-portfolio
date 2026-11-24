"""Ferramentas locais para operar o site público da VELAR."""

import asyncio
from datetime import datetime, timezone
from pathlib import Path
import re
from time import perf_counter
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations


ROADMAP = Path(__file__).resolve().parents[1] / "docs" / "ROADMAP.md"
CHECKBOX = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+\[ \]\s+(\S.*)$")
PAGINAS = (
    ("https://velarcyber.com/", "<title>VELAR — Segurança com método</title>"),
    ("https://velarcyber.com/exemplo-relatorio.html", "<title>VELAR | Relatório demonstrativo</title>"),
)
LIMITE_BYTES = 32_768
TEMPO_LIMITE = 8

mcp = FastMCP("VELAR Operações")


async def verificar_pagina(cliente: httpx.AsyncClient, url: str, marcador: str) -> dict:
    inicio = perf_counter()
    resultado = {"url": url, "http": None, "marcador_confirmado": None}
    try:
        async with asyncio.timeout(TEMPO_LIMITE):
            async with cliente.stream("GET", url) as resposta:
                resultado["http"] = resposta.status_code
                if resposta.status_code == 200:
                    trecho = bytearray()
                    async for parte in resposta.aiter_bytes(chunk_size=4096):
                        trecho.extend(parte)
                        if len(trecho) >= LIMITE_BYTES:
                            break
                    resultado["marcador_confirmado"] = marcador.encode("utf-8") in trecho

        if resultado["http"] != 200:
            resultado.update(status="falha", motivo="HTTP diferente de 200")
        elif not resultado["marcador_confirmado"]:
            resultado.update(status="falha", motivo="Título esperado ausente")
        else:
            resultado["status"] = "ok"
    except (httpx.TimeoutException, TimeoutError):
        resultado.update(status="inconclusivo", motivo="Tempo limite da consulta")
    except httpx.RequestError:
        resultado.update(status="inconclusivo", motivo="Falha de conexão ou leitura HTTPS")

    resultado["duracao_ms"] = round((perf_counter() - inicio) * 1000)
    return resultado


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
async def verificar_disponibilidade_site() -> dict[str, Any]:
    """Confere HTTP 200 e o título da home e do relatório público da VELAR via HTTPS."""
    async with httpx.AsyncClient(follow_redirects=False) as cliente:
        paginas = await asyncio.gather(
            *(verificar_pagina(cliente, url, marcador) for url, marcador in PAGINAS)
        )
    estados = {pagina["status"] for pagina in paginas}
    if "falha" in estados:
        status = "falha"
    elif "inconclusivo" in estados:
        status = "inconclusivo"
    else:
        status = "ok"
    return {"status": status, "verificado_em_utc": datetime.now(timezone.utc).isoformat(), "paginas": paginas}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def listar_pendencias_roadmap() -> dict[str, Any]:
    """Lista caixas [ ] do roadmap local com a seção e o número da linha."""
    try:
        linhas = ROADMAP.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        raise ValueError("Não foi possível ler docs/ROADMAP.md no workspace.") from None

    secao = "Roadmap"
    pendencias = []
    for numero, linha in enumerate(linhas, start=1):
        if linha.startswith("## "):
            secao = linha[3:].strip()
        item = CHECKBOX.match(linha)
        if item:
            pendencias.append({"secao": secao, "linha": numero, "item": item[1].strip()})
    return {"fonte": "docs/ROADMAP.md", "total": len(pendencias), "pendencias": pendencias}


if __name__ == "__main__":
    mcp.run(transport="stdio")
