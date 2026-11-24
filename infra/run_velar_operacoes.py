"""Run both operations tools through the local MCP stdio transport."""

import asyncio
import json
from pathlib import Path
import sys
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


SITE = "verificar_disponibilidade_site"
ROADMAP = "listar_pendencias_roadmap"


async def run_checks() -> dict[str, Any]:
    server = Path(__file__).with_name("velar_operacoes_mcp.py").resolve()
    params = StdioServerParameters(command=sys.executable, args=[str(server)])
    report = {}
    async with asyncio.timeout(25):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                for name in (SITE, ROADMAP):
                    result = await session.call_tool(name)
                    if result.isError or result.structuredContent is None:
                        report[name] = {"status": "erro", "motivo": "A ferramenta MCP não devolveu um resultado válido."}
                    else:
                        report[name] = result.structuredContent
    return report


if __name__ == "__main__":
    report = asyncio.run(run_checks())
    print(json.dumps(report))
    sys.exit(0 if report[SITE].get("status") == "ok" and "total" in report[ROADMAP] else 1)
