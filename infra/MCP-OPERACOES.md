# MCP de Operações da VELAR

**Revisão documental de 05/12/2026.** Na checagem das 03h32 de Brasília, a home e o relatório responderam HTTP 200 com os títulos esperados. A leitura do roadmap confirmou quatro caixas operacionais abertas. [Roadmap](../docs/ROADMAP-PTBR.md)

| Ferramenta | Resultado |
| --- | --- |
| `verificar_disponibilidade_site` | Consulta a página inicial e o relatório demonstrativo em `velarcyber.com`. Registra horário UTC, código HTTP, presença do título e duração da consulta. |
| `listar_pendencias_roadmap` | Lê as caixas `[ ]` de `docs/ROADMAP.md` com a seção e a linha de cada item. |

O servidor roda localmente por `stdio`, sob demanda, com ferramentas de leitura. A consulta de disponibilidade usa HTTPS com validação de certificado e considera redirecionamento, resposta diferente de HTTP 200 e título inesperado uma falha da verificação. Problemas de rede ou tempo limite são inconclusivos sobre a disponibilidade do site.

## Instalação no Codex para Windows

Na raiz do projeto, com Python 3.11 ou superior:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r .\infra\requirements-mcp-operacoes.lock.txt
$pythonVelarMcp = (Resolve-Path .\.venv\Scripts\python.exe).Path
$servidorVelarMcp = (Resolve-Path .\infra\velar_operacoes_mcp.py).Path
codex mcp add velar-operacoes -- $pythonVelarMcp $servidorVelarMcp
codex mcp get velar-operacoes
```

O arquivo `requirements-mcp-operacoes.lock.txt` fixa a versão exata e o hash de cada pacote, inclusive das dependências indiretas. Com `--require-hashes`, o pip recusa qualquer arquivo diferente do registrado. Para atualizar, edite os intervalos em `requirements-mcp-operacoes.txt` e gere o lockfile de novo com o comando anotado no topo dele.

Em uma sessão que carregue a configuração, peça **“Verifique o site da VELAR e liste as pendências do roadmap.”**

## Execução agendada

A partir da raiz, execute `.\.venv\Scripts\python.exe .\infra\run_velar_operacoes.py`. O comando inicia o servidor local via `stdio`, chama as duas ferramentas e retorna JSON. O código de saída é zero quando as páginas estão saudáveis e o roadmap pôde ser lido. Em caso de falha, consulte os estados no JSON ou a saída de erro do processo.

As verificações de backup e restauração usam o [MCP de continuidade do Zabbix](MCP-ZABBIX-RECOVERY.md).
