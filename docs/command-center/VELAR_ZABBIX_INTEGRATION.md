# VELAR Command Center — Integração com o Zabbix

**Data:** 12/12/2026. Base: Zabbix 8.0.0 [D, `apiinfo.version` em 01/12], API em `http://127.0.0.1:18080/api_jsonrpc.php` na VPS [D]. Nada foi alterado no Zabbix.

## 1. Princípio

```text
Navegador ──HTTP loopback (túnel SSH/NetBird)──▶ Command Center (Node, VPS, 127.0.0.1)
                                                   │  sessão própria + papéis
                                                   ▼
                                       Camada de integração Zabbix
                                       (token Bearer, cache, limites)
                                                   │ 127.0.0.1:18080
                                                   ▼
                                       Zabbix frontend / API JSON-RPC
                                                   │
                                                   ▼
                                       Zabbix Server ◀── Agent 2 (TLS-PSK)
                                                   │
                                                   ▼
                                       PostgreSQL do Zabbix (rede interna)
```

O navegador **nunca** fala com o Zabbix. O token fica só no processo do backend.

## 2. Diagrama de componentes

```mermaid
flowchart LR
  subgraph Operador
    B[Navegador]
  end
  subgraph VPS["VPS (loopback)"]
    subgraph CC["velar-command-center (systemd, Node)"]
      H[HTTP + SSE<br/>auth, CSRF, rate limit]
      S[Serviços de domínio<br/>overview, infra, alerts, backup, security]
      Z[ZabbixClient<br/>cache TTL, breaker, timeout]
      O[Outras fontes<br/>snapshots /run, recovery helper, Wazuh]
    end
    ZA[Zabbix API :18080]
    ZS[Zabbix Server]
    AG[Agent 2]
  end
  W[(Central Wazuh<br/>via NetBird)]
  B -- túnel --> H --> S --> Z --> ZA --> ZS
  AG --> ZS
  S --> O -.opcional.-> W
```

## 3. Fluxo de autenticação

1. **Operador → Command Center:** login com usuário/senha (scrypt) → cookie de sessão `__Host-vcc`. Detalhes em `VELAR_SECURITY_REVIEW.md` §3.2.
2. **Command Center → Zabbix:** token de API estático da conta `svc-command-center`, enviado como `Authorization: Bearer <token>` (padrão já usado em `escritorio/sources.mjs`). Sem `user.login` em runtime, sem senha do Zabbix no servidor.
3. Erro de autenticação no Zabbix (token expirado/revogado) → estado `integration_auth_error`, alerta em Administração, **sem** retentativa em laço.

## 4. Responsabilidades do `ZabbixClient`

| Responsabilidade | Implementação proposta |
| --- | --- |
| Transporte | `fetch` nativo, `redirect: 'error'`, `AbortSignal.timeout(5000)`, leitura limitada a 2 MiB. |
| Métodos | Lista fixa no código; qualquer outro método é recusado antes da rede. |
| Cache | Mapa em memória com TTL por tipo (tabela abaixo) e *single-flight* (requisições simultâneas iguais compartilham a mesma promessa). |
| Limitação | Semáforo de no máximo 2 chamadas simultâneas ao Zabbix; orçamento de ~20 chamadas/min. |
| Retentativa | Somente em erro de rede/timeout: 2 tentativas com backoff exponencial + jitter (0,5 s, 1,5 s). Erros JSON-RPC não são repetidos. |
| Circuit breaker | Abre após 5 falhas consecutivas; meio-aberto após 30 s; enquanto aberto, serve o último valor com `stale: true`. |
| Normalização | Converte para contratos internos (§6); severidade numérica → enum; `clock` → epoch ms; valores com unidade do item. |
| Logs | `{source:"zabbix", method, duration_ms, ok, error_code}` — nunca parâmetros com token. |
| Métricas internas | Latência p50/p95 por método, contagem de erros, estado do breaker, idade do cache. |

### TTL de cache e frequência

| Dado | Método | TTL | Observação |
| --- | --- | --- | --- |
| Inventário de hosts | `host.get` | 10 min | Muda raramente. |
| Itens e últimos valores | `item.get` (`output: lastvalue, lastclock, units, state`) | 60 s | Agent 2 envia a cada 60 s. |
| Problemas ativos | `problem.get` (`recent: false`) | 30 s | Prioridade operacional. |
| Histórico de métricas | `history.get` (≤ 24 h) / `trend.get` (> 24 h) | 5 min | Pontos limitados (≤ 1.500 por série). |
| Eventos/incidentes | `event.get` com `time_from` | 2 min | Paginação por `eventid`. |
| Triggers | `trigger.get` | 5 min | Limites operacionais exibidos nos gráficos. |
| Cenário HTTPS | `httptest.get` + itens `web.test.*` | 60 s | Host `VELAR public website`. |

Polling do servidor é **dirigido pela demanda**: só consulta o que alguma tela aberta precisa, e nada quando não há sessões. Com uma tela aberta, estimativa ≈ 6–12 chamadas/min.

## 5. Conta de serviço (resumo)

Ver `VELAR_SECURITY_REVIEW.md` §3.6. Passos no Zabbix (exigem autorização, executados pelo administrador no frontend):

1. *Users → User roles*: papel `CC read-only` (tipo User), *Access to API* ativado, *Allow list* com os métodos de leitura listados.
2. *Users → User groups*: grupo `CC service`, *Frontend access: Disabled*, permissão **Read** no grupo de hosts de produção.
3. *Users → Users*: `svc-command-center` no grupo acima e com o papel acima.
4. *Users → API tokens*: token com expiração de 90 dias. Entregar direto ao arquivo de credencial na VPS, sem passar por chat ou repositório.
5. Validar com chamada a um método **fora** da lista (ex.: `user.get`) e confirmar a recusa.

## 6. Contratos de API sugeridos (Command Center → navegador)

Todas as respostas seguem o envelope:

```json
{
  "data": {},
  "meta": {
    "source": "zabbix",
    "observed_at": 1765517325000,
    "fetched_at": 1765517330000,
    "freshness": "fresh | stale | expired",
    "integration": "ok | degraded | unavailable | auth_error",
    "request_id": "…"
  }
}
```

Valores ausentes são `null` com motivo, **nunca** `0`:

```json
{ "value": null, "state": "not_collected | no_data | stale | unsupported", "last_clock": null }
```

### Rotas

| Rota | Papel | Descrição |
| --- | --- | --- |
| `GET /api/v1/overview` | viewer | Estado geral, CPU, RAM, disco, uptime, hosts, problemas por severidade, serviços indisponíveis, backup. |
| `GET /api/v1/hosts` | viewer | Hosts monitorados com disponibilidade e último contato do agente. |
| `GET /api/v1/hosts/{hostid}/metrics?keys=cpu,mem,disk,net,load` | viewer | Últimos valores normalizados. |
| `GET /api/v1/hosts/{hostid}/series?metric=cpu&range=24h` | viewer | Série temporal (history/trend automático). |
| `GET /api/v1/containers` | viewer | Estado/saúde por contêiner (itens LLD do Agent 2) + origem de cada campo. |
| `GET /api/v1/problems?severity_min=2` | viewer | Problemas ativos. |
| `GET /api/v1/events?from=…&to=…&cursor=…` | viewer | Histórico de problemas/recuperações. |
| `POST /api/v1/problems/{eventid}/ack` | operator | Reconhecimento com mensagem (fase posterior, conta separada). |
| `GET /api/v1/backup` | viewer | Local, B2, Zabbix DB, último teste de restauração. |
| `GET /api/v1/security/summary` | viewer | Wazuh/estado do agente/SSH (quando disponível). |
| `GET /api/v1/admin/integrations` | admin | Estado do breaker, latências, erros, idade do cache, versão. |
| `GET /api/v1/stream` | viewer | SSE: `overview`, `problems` e `integration` quando mudam (mínimo 15 s entre envios). |
| `GET /healthz` | — (loopback) | Processo vivo. |
| `GET /readyz` | — (loopback) | Config carregada; não depende do Zabbix (o Zabbix fora não deve derrubar o painel). |

### Exemplo — problema normalizado

```json
{
  "id": "48213",
  "severity": "high",
  "severity_level": 4,
  "name": "Agente Wazuh da VPS sem conexao com a central",
  "host": { "id": "10660", "name": "VELAR VPS" },
  "started_at": 1765510000000,
  "duration_s": 7325,
  "acknowledged": false,
  "suppressed": false,
  "origin": "zabbix",
  "tags": [{ "tag": "component", "value": "wazuh" }]
}
```

## 7. Mapeamento de métricas

> **Confirmado em 12/12/2026** (inventário privado): o host usa `system.cpu.util[,idle,avg1]` e `vm.memory.size[pavailable]` (o Command Center calcula 100 − valor) e **não coleta** uptime, load nem rede. A tabela abaixo é a hipótese original, mantida como referência.

Os nomes de chave abaixo são os padrões do template *Linux by Zabbix agent active* e dos itens personalizados documentados.

| Métrica | Chave provável |
| --- | --- |
| CPU % | `system.cpu.util` |
| Load | `system.cpu.load[all,avg1|avg5|avg15]` |
| RAM disponível / % | `vm.memory.size[available]`, `vm.memory.utilization` |
| Disco raiz | `vfs.fs.dependent.size[/,pused]` ou `vfs.fs.size[/,pused]` |
| Rede | `net.if.in[…]`, `net.if.out[…]` (LLD) |
| Uptime | `system.uptime` |
| Agente disponível | `agent.ping` / disponibilidade ativa do host |
| Docker | itens LLD derivados do snapshot `velar.docker.*` [D] |
| systemd | `systemd.unit.info[…]` [D: "native Agent 2 items"] |
| Backup | `velar.backup.snapshot` e dependentes (`$.zabbix.status`, idades) [D] |
| Wazuh | `velar.wazuh.snapshot` e três itens dependentes [D] |
| Site público | `web.test.fail[Public HTTPS]`, `web.test.rspcode`, `web.test.time` |

## 8. Diferenciação de falhas (regra central)

| Situação | Como é detectada | Como aparece |
| --- | --- | --- |
| Falha real de infraestrutura | Trigger ativa no Zabbix / item com valor fora do limite | Vermelho/âmbar com nome da trigger |
| Falha de integração | Timeout, erro HTTP/JSON-RPC, breaker aberto | Faixa "Zabbix indisponível — exibindo última leitura de HH:MM", dados em cinza |
| Ausência de dados | `lastclock = 0` / item inexistente | "Sem dados" (não zero) |
| Métrica não coletada | Item `state = 1` (unsupported) | "Não suportado" com motivo |
| Dado antigo | `now − lastclock > 3 × intervalo` | Valor esmaecido + "há N min" |

## 9. Migração a partir do Escritório

1. Command Center implementa `problem.get` via API e compara as contagens por severidade com as do `vps-summary.py` durante 7 dias (mesma consulta lógica: triggers ativas, problemas não resolvidos, incluindo reconhecidos/suprimidos).
2. Diferenças registradas e explicadas antes de desligar a leitura direta do banco.
3. Revogar o token do Escritório e a dependência de `sudo docker exec` quando o Escritório for aposentado.
