# VELAR Command Center — Auditoria de arquitetura

**Data da auditoria:** 12/12/2026 (somente leitura). **Branch inspecionada:** `feat/sentinel-fontes-ao-vivo` (HEAD `8481c13`), mais a branch local `chore/importa-trabalho-codex-20261211` (commit `485ab26`), onde está o código do Escritório.

Legenda usada em todo o documento:

- **[V] Verificado** — lido no código, no Git ou obtido por ferramenta nesta auditoria.
- **[D] Documentado** — afirmado na documentação do repositório, sem reverificação nesta auditoria.
- **[H] Hipótese** — inferência razoável, não confirmada.
- **[?] Desconhecido** — não pôde ser verificado sem acesso que esta fase não usa.

## 1. Conclusão principal

O repositório **não é uma aplicação web com framework**. É um site institucional estático (HTML/CSS/JS sem build) mais um acervo grande de documentação operacional, ferramentas Python de deploy/SIEM e manifestos de infraestrutura. **[V]**

O ativo mais relevante para o Command Center já existe: o **Escritório de operações** (`escritorio/`), um painel privado em Node.js sem dependências, com servidor HTTP próprio, Server-Sent Events, CSP restritiva, bind em loopback e unidade systemd endurecida, **já em execução na VPS** e já consumindo Zabbix, coletor Docker e coletor de backups. **[V código] [D implantação]**

**Recomendação:** o Command Center deve ser a evolução do Escritório (mesma base técnica, nova camada de dados, nova UI), e não um projeto novo com framework. Detalhes em `VELAR_IMPLEMENTATION_ROADMAP.md`.

## 2. Inventário do repositório

| Área | Conteúdo | Estado |
| --- | --- | --- |
| `site/` | Site público: `index.html`, `home.css`, `app.js`, `v7-form.js`, páginas `privacidade`, `exemplo-relatorio`, `reteste-formulario`; vendor GSAP 3.12.5, ScrollTrigger, three.js r128 | [V] |
| `deploy/` | `velar_site_deploy.py` (helper root com `status/publish/rollback`), `actions-deploy.sh`, candidato Caddy, logs de acesso do Caddy, testes `unittest` | [V] |
| `infra/` | Exemplos de Compose/Caddy/Nginx, Dockerfiles com base pinada por digest, laboratório Sprint 01, MCPs Python (`velar_operacoes_mcp.py`, `velar_zabbix_recovery_mcp.py` — este **não rastreado**), piloto SIEM/Sentinel, scripts da central Wazuh SEC-06 | [V] |
| `escritorio/` (main) | Somente `README.md` e um `__pycache__` | [V] |
| `escritorio/` (branch `chore/importa-trabalho-codex-20261211`) | `server.mjs`, `sources.mjs`, `vps-source.mjs`, `vps-summary.py`, `daily-plan.mjs`, `chat-start.mjs`, `public/*` (UI), 3 arquivos de teste, unidade systemd | [V] — **branch apenas local**, não está em nenhum remoto |
| `quadro/` | `index.html` "quadro de serviços", não rastreado, paleta clara/escura própria | [V] |
| `scripts/recovery/` | Validações de restauração (B2, site, estação de trabalho), ensaio de DNS/TLS | [V] |
| `docs/` | ~65 documentos: arquitetura, operações, segurança, roadmap, runbooks, marcos M2–M4 | [V] |
| `.github/workflows/` | `devsecops.yml` (Gitleaks, Semgrep, build, Trivy, testes, gate), `velar-vps-deploy.yml` (deploy manual via NetBird), `caddy-candidate.yml`, `site-security.yml`, `sprint01-infra.yml`, `telemetry.yml` | [V] |

Histórico Git: 162 commits na branch atual; evolução de "site estático + baseline de segurança" (nov/2026) para Zabbix (18/11), backup B2 (17–25/11), Escritório (24/11), deploy por NetBird (PR #26), Sentinel (dez) e Wazuh SEC-06 (11/12). **[V]**

## 3. Stack identificada

### 3.1 Site público [V]

- HTML/CSS/JS puro, sem bundler, sem `package.json`, sem TypeScript.
- Página ativa carrega apenas `home.css`, `app.js` e `v7-form.js`.
- **15 arquivos de `site/` não são referenciados por nenhuma página** (`centered.css`, `continuity.css`, `responsive.css`, `velar-globe*.js/css`, `velar-orbit*.css`, `*.mobile-20261112.*`, `v7-form-diagnostico.js`, entre outros) e mesmo assim são publicados pelo deploy.
- Identidade atual: monocromática (`--ink #111`, `--panel #1b1b1b`, `--paper #f1f1ef`, `--line #3a3a3a`), Arial/Helvetica, títulos com `letter-spacing` negativo, ícones SVG de traço 1.5. **Não há vermelho na identidade publicada.**

### 3.2 Escritório (base proposta para o Command Center) [V]

| Aspecto | Implementação |
| --- | --- |
| Runtime | Node.js ≥ 22, apenas módulos nativos (`node:http`, `node:fs`, `node:child_process`). Zero dependências npm. |
| Servidor | `server.mjs`: rotas fixas, `GET/HEAD` + um `POST /api/daily/start`; valida `Host` (somente `127.0.0.1`/`localhost` na porta), bloqueia `Sec-Fetch-Site: cross-site`, CSP `default-src 'none'`, `nosniff`, `no-referrer`, `no-store`. |
| Tempo real | SSE em `/api/events`, quadro a cada 5 s, limite de 32 clientes, descarta clientes lentos. |
| Fontes | `sources.mjs`: sonda HTTPS (60 s), snapshot Docker (`/run/velar-zabbix-docker/snapshot.json`, máx. 3 min), snapshot de backups (`/run/velar-zabbix-backups/snapshot.json`, máx. 20 min), `problem.get` do Zabbix com token Bearer (60 s), roadmap Markdown. |
| Modo remoto | `vps-source.mjs` executa `vps-summary.py` na VPS por SSH a cada 60 s; o script lê os snapshots e **consulta o PostgreSQL do Zabbix diretamente** via `sudo -n docker exec … psql`. |
| Estados | `ok`, `warning`, `unknown`, `info`, `pending`, `done`; ausência de dado vira `unknown` ("Coleta ausente ou vencida"), nunca zero. |
| Testes | `node:test`, 15 testes (plano diário, ponte de chat, incidentes). **Executados nesta auditoria a partir de uma cópia exportada: 15/15 passaram (Node v24.14.0 local).** |
| Implantação | `velar-escritorio.service`: `DynamicUser`, `SupplementaryGroups=zabbix`, `ProtectSystem=strict`, `NoNewPrivileges`, `PrivateTmp`, porta 8781 em loopback. |
| Acesso | Túnel SSH pela rota NetBird (`abrir_escritorio.py`, ausente no checkout atual). **Sem autenticação própria na aplicação.** |
| UI | `public/`: planta 2.5D em canvas, avatares, `office.css` (paleta escura azul-petróleo/menta, Inter/Segoe UI). Inclui `sonic.js` e `spider-man.js` — personagens de terceiros. |

### 3.3 Ferramentas Python [V]

- `deploy/velar_site_deploy.py` e testes; `infra/grafana-telemetry-pilot/siem/*` (coletor Sentinel, sanitização de journal SSH, KQL) com testes; MCPs com `httpx` e SDK MCP.
- O ambiente local exige `uv run python` (um hook bloqueia `python` direto). Os testes Python **não foram executados** nesta auditoria para não criar/alterar ambientes.

## 4. Infraestrutura de produção

Nenhum comando foi executado na VPS. As informações vêm da documentação e de duas ferramentas MCP somente leitura.

### 4.1 Verificado nesta auditoria (12/12/2026, ~05:28 UTC)

- `https://velarcyber.com/` → HTTP 200, título esperado, 301 ms; `exemplo-relatorio.html` → HTTP 200, 279 ms (MCP `velar-operacoes`).
- Backup do Zabbix: snapshot `20261211T062531Z`, idade 83.100 s (23 h), limite 129.600 s (36 h), estado `ok` (MCP `velar-zabbix-recovery`).

### 4.2 Topologia documentada [D]

```text
Internet → Cloudflare (DNS, proxy, TLS, WAF)
        → VPS Stay Cloud, Ubuntu 24.04, 2 vCPU, ~1.968 MiB RAM, sem swap
          ├─ nftables (velar_host_guard) + Fail2ban SSH
          ├─ Caddy :80/:443  ─┬─ Nginx estático   127.0.0.1:8091
          │                   └─ API de leads Py  127.0.0.1:8090 (SQLite)
          ├─ Portal Next.js 127.0.0.1:3000 + PostgreSQL 17 (rede Docker interna)
          ├─ Zabbix 8.0 (Compose velar-zabbix-vps): frontend 127.0.0.1:18080,
          │   trapper 127.0.0.1:10051, PostgreSQL dedicado, teto 768 MiB / 0,90 vCPU
          ├─ Zabbix Agent 2 (ativo, TLS-PSK, sem listener passivo, sem socket Docker)
          ├─ Coletores: velar-zabbix-docker.timer (1 min), velar-zabbix-backups.timer (5 min)
          ├─ Escritório 127.0.0.1:8781 (systemd)
          ├─ Painel SOC legado 127.0.0.1:8765
          ├─ ntfy (somente 127.0.0.1; tópico privado indexer-alerts)
          ├─ Restic → Backblaze B2 (backup local diário ~03:25 BRT + upload)
          ├─ Wazuh agent → NetBird → central temporária Azure (1514/1515)
          └─ NetBird (administração e deploy por CI)
```

### 4.3 Respostas ao item 4 do brief

| # | Pergunta | Resposta |
| --- | --- | --- |
| 1 | Serviços que podem alimentar o Command Center | Zabbix API (métricas, problemas, eventos, triggers, itens Docker/systemd/backup) [D]; snapshots `/run/velar-zabbix-*` [D]; helper `velar-zabbix-recovery status` [V]; Wazuh API na central (55000) [H]; UptimeRobot API (externa) [H]. |
| 2 | Endpoints internos | `127.0.0.1:18080/api_jsonrpc.php` [D, API respondeu 8.0.0 em 01/12]; `127.0.0.1:8781/health` [D]. Wazuh API: [?]. |
| 3 | Dependências de rede | Loopback no host para Zabbix; NetBird para Wazuh; HTTPS de saída para sondas. |
| 4 | Comunicação entre containers | Não necessária se o Command Center rodar como serviço systemd no host (como o Escritório). |
| 5 | Portas ocupadas (documentadas) | 80, 443, SSH (porta [?]), 3000, 8090, 8091, 8765, 8781, 10051, 18080, ntfy [?], NetBird [?]. |
| 6 | Conflitos | **8782** é usada pelo atalho legado `--demo` do Escritório. A lista real precisa de `ss -ltnp` na VPS [?]. |
| 7 | Novos containers | Nenhum necessário. Recomendado: serviço systemd (ver plano de deploy). |
| 8 | Persistência | Fase 1–3: nenhuma (Zabbix é o armazenamento). Usuários: arquivo de configuração. Auditoria: journald. Incidentes (fase futura): SQLite em `/var/lib/velar-command-center`. |
| 9 | Backups | Incluir `/etc/velar-command-center/` e `/var/lib/velar-command-center/` no backup local já existente (requer alteração do script de backup — autorização). |
| 10 | Impacto estimado | [H] Node.js com 1 processo: 40–70 MiB RSS, CPU < 2% em regime; teto proposto `MemoryMax=128M`. Carga no Zabbix: ~10–15 chamadas API/min com cache. Disco: < 20 MiB de código. |

### 4.4 Capacidade [D]

Leitura de 02/12: 2 vCPU, 1.968 MiB de RAM, **~1.012 MiB disponíveis, sem swap**, 31,3 GiB livres na raiz. Esse é o principal limite de projeto: qualquer componente novo precisa caber em dezenas de MiB, e não em centenas.

## 5. Autenticação, logs, erros e deploy (estado atual)

- **Autenticação:** o site não tem área autenticada. O Escritório confia exclusivamente no isolamento de rede (loopback + túnel SSH + NetBird). O portal (repositório separado) usa Better Auth [D].
- **Logs:** Escritório escreve mensagens genéricas no stdout (journald), sem estrutura. Caddy grava log JSON filtrado [V em `Caddyfile.sprint01`].
- **Erros:** falhas de fonte viram estado `unknown`; falha global emite evento SSE `collection-error` [V].
- **Deploy do site:** workflow manual em `main`, entra no NetBird com chave de setup, executa helper root restrito por `sudoers`, publica em `/srv/velar-v2/` com backup e rollback por ID de execução [V].
- **Deploy do Escritório:** manual (cópia para `/opt/velar-escritorio/`, Node LTS conferido por SHA-256) [D]. Sem pipeline.

## 6. Dívidas técnicas

1. **Código do Escritório fora da `main` e fora de qualquer remoto** (só na branch local `chore/importa-trabalho-codex-20261211`). A versão em produção pode divergir [?]. Este é o primeiro item a resolver.
2. `vps-summary.py` lê tabelas internas do Zabbix (`problem`, `triggers`, `functions`, `hosts`) — acoplado ao esquema 8.0, ignora o modelo de permissões do Zabbix e precisa de `sudo docker exec`.
3. O modo remoto usa a chave SSH `velar-admin` (administrador com sudo) em um processo automático a cada minuto.
4. Referências quebradas na `main`: `infra/compose.zabbix-pilot.yml`, `compose.zabbix-*.yml` e `infra/zabbix-agent2/` são citados mas só existem em commits antigos (ex.: `a72ecac`) [V].
5. 15 arquivos mortos em `site/`; three.js r128 (2021) vendorizado.
6. Três paletas diferentes (site monocromático, Escritório petróleo/menta, `quadro/` azul) — sem tokens compartilhados.
7. Documentação muito extensa e datada por sessão; o estado atual fica espalhado.
8. Personagens de terceiros (`sonic.js`, `spider-man.js`) na UI do Escritório — risco de propriedade intelectual e incompatível com um produto profissional.

## 7. Oportunidades

- Reaproveitar o servidor, as regras de frescor/`unknown`, o SSE e a unidade systemd do Escritório.
- Trocar a leitura direta do banco pela API JSON-RPC (o token Bearer já está implementado em `sources.mjs`).
- Zabbix já coleta CPU, RAM, disco, systemd, estado/saúde Docker e frescor de backups para `VELAR VPS` [D] — a maior parte das fases 2 e 3 é consumo de dados já existentes.
- Wazuh já é monitorado indiretamente pelo item `velar.wazuh.snapshot` no Zabbix [D].

## 8. Desconhecidos que bloqueiam decisões

- Lista real de portas em escuta e uso atual de memória por serviço na VPS.
- Versão do Node.js em `/opt/velar-escritorio/runtime/node`.
- Se a cópia em `/opt/velar-escritorio` corresponde ao commit `485ab26`.
- Itens e chaves exatos configurados em `VELAR VPS` no Zabbix (nomes de chave para CPU/RAM/disco/Docker).
- Acesso à API do Wazuh a partir da VPS (exige nova regra NetBird) e existência de usuário de API somente leitura.
- Se `restic check` roda periodicamente e onde o resultado fica registrado.
- Porta do SSH e porta do ntfy.
