# VELAR Command Center — Roadmap de implementação

**Data:** 12/12/2026. Cada fase que altera a VPS começa somente após autorização.

## Estado em 12/12/2026 (branch `feat/command-center`)

| Fase | Estado |
| --- | --- |
| 1 — Foundation | **Implementada localmente** em `command-center/`: servidor, segurança HTTP, login scrypt, sessões, papéis, auditoria, layout, design system, 8 módulos (4 com dados, 4 em estado "não conectado"), `/healthz` e `/readyz`. TOTP ficou para a Fase 6. |
| 2 — Zabbix Integration | **Cliente implementado e testado contra Zabbix simulado** (lista de métodos, cache, single-flight, retry, breaker, limite de bytes, normalização). Falta: conta de serviço, token e confirmação das chaves reais na VPS. |
| 3 — Infrastructure | Parcial: overview, hosts, métricas atuais e alertas já consomem a API. Faltam séries históricas, Docker detalhado e systemd. |
| 4 a 6 | Não iniciadas. |

Testes: 50 (`node --test "tests/**/*.test.mjs"` em `command-center/`), mais o job `command-center-tests` no `devsecops.yml`. Nada foi implantado.

## 0. Arquitetura escolhida

**Evoluir o Escritório** para `command-center/`, mantendo a base que já funciona em produção:

- Backend Node.js LTS **sem dependências de runtime**, `node:http`, SSE, systemd endurecido, bind em loopback.
- Tipagem por **JSDoc + `// @ts-check`** verificada com `tsc --noEmit` no CI (TypeScript só como ferramenta de desenvolvimento; sem etapa de build e sem mudar a operação).
- Frontend em **ES modules nativos**, sem framework, com componentes pequenos (funções que criam DOM) e CSS com tokens. Racional: 8 telas de leitura de dados não justificam React/Next.js, bundler e `node_modules` no host com 1 GiB livre; o portal Next.js existente é outro produto com outra finalidade.
- Zabbix como armazenamento de métricas e eventos; sem banco próprio até a fase de incidentes.

Estrutura de módulos:

```text
command-center/
  server.mjs                 # composição: config, http, rotas
  lib/
    http/      router.mjs, security-headers.mjs, csrf.mjs, rate-limit.mjs, errors.mjs
    auth/      users.mjs (scrypt), sessions.mjs, roles.mjs
    integrations/
      zabbix/  client.mjs (JSON-RPC, cache, breaker), normalize.mjs, keys.mjs
      snapshots.mjs           # /run/velar-zabbix-*
      recovery.mjs            # estado de restore
      wazuh/   client.mjs     # fase 4
    domain/    overview.mjs, infra.mjs, containers.mjs, alerts.mjs, backup.mjs, security.mjs
    contracts/ types.d.ts     # tipos JSDoc dos contratos
    observability/ log.mjs (JSON + redação), metrics.mjs, health.mjs
  public/
    index.html, app.mjs, router.mjs
    styles/ tokens.css, base.css, components.css
    components/ kpi-tile.mjs, panel.mjs, data-table.mjs, chart.mjs, status.mjs, ...
    views/ overview.mjs, infrastructure.mjs, services.mjs, security.mjs, backup.mjs, alerts.mjs, incidents.mjs, admin.mjs
  tests/ unit/, integration/, fixtures/ (marcadas como teste)
  deploy/ velar-command-center.service, velar-cc-deploy.py
```

Atualização: **SSE** para estado geral e problemas (já é o padrão do Escritório, unidirecional, atravessa o túnel SSH sem configuração extra); **busca sob demanda** para séries históricas. WebSocket não é necessário (não há tráfego cliente→servidor contínuo).

---

## FASE 1 — Foundation

**Objetivo:** esqueleto seguro e navegável, sem dados reais ainda.

**Escopo:** pré-requisito de versionar o Escritório em `main`; estrutura `command-center/`; servidor com cabeçalhos de segurança herdados; login, sessão, papéis, auditoria; layout com sidebar, barra superior, tokens e componentes base; páginas vazias dos 8 módulos com estados de carregamento/vazio/erro; `/healthz`, `/readyz`.

**Arquivos:** `command-center/server.mjs`, `lib/http/*`, `lib/auth/*`, `lib/observability/*`, `public/index.html`, `public/styles/*`, `public/components/*`, `public/views/*` (estrutura), `tests/*`, `.github/workflows/devsecops.yml` (novo job).

**Dependências:** autorização para trazer `escritorio/` da branch local para `main` (PR); Node ≥ 22.

**Riscos:** escopo de UI crescer antes dos dados — mitigar com telas de esqueleto apenas.

**Critérios de aceite:** login/logout funcionando; rotas protegidas retornam 401/403 corretos; CSP sem `unsafe-*`; navegação por teclado em todas as páginas; contraste AA validado; nenhuma dependência de runtime em `package.json` (se existir, só `devDependencies`).

**Testes:** unitários de scrypt, sessão, papéis, CSRF, rate limit, redação de logs; integração de cabeçalhos/Host/Origin; checagem de tipos; Semgrep.

## FASE 2 — Zabbix Integration

**Objetivo:** camada de integração confiável e segura.

**Escopo:** `ZabbixClient` (lista de métodos, timeout, limite de bytes, cache TTL, single-flight, retry, breaker); normalização e contratos; conta de serviço somente leitura; `/api/v1/admin/integrations`; descoberta e registro das chaves reais de item.

**Arquivos:** `lib/integrations/zabbix/*`, `lib/contracts/types.d.ts`, `tests/integration/zabbix-*.test.mjs`, `tests/fixtures/zabbix/*`.

**Dependências:** **autorização** para criar papel/grupo/usuário/token no Zabbix; inventário de `item.get` do host `VELAR VPS` (somente leitura).

**Riscos:** chaves de item diferentes do template padrão; carga extra no Zabbix com 768 MiB de teto — limitada por cache e semáforo.

**Critérios de aceite:** método fora da lista recusado localmente e pelo Zabbix; com o Zabbix parado, o painel continua de pé e mostra "integração indisponível" com última leitura; nenhum valor ausente vira 0; ≤ 20 chamadas/min com uma tela aberta; token não aparece em logs, respostas nem HTML.

**Testes:** servidor Zabbix simulado cobrindo sucesso, erro JSON-RPC, timeout, resposta gigante, token inválido, breaker; teste de busca do token fictício em todas as saídas.

## FASE 3 — Infrastructure

**Objetivo:** Overview, Infrastructure, Docker & Services e Alerts (leitura) com dados reais.

**Escopo:** KPIs (estado geral, CPU, RAM, disco, uptime, disponibilidade, hosts, problemas, serviços indisponíveis, última atualização); séries com limites de trigger e intervalos 1 h–30 d; tabela de contêineres (estado/saúde via Zabbix; identificação da origem por campo); systemd; cenário HTTPS público; lista de problemas com filtros e duração.

**Arquivos:** `lib/domain/overview.mjs`, `infra.mjs`, `containers.mjs`, `alerts.mjs`, `public/views/*`, `public/components/chart.mjs`.

**Dependências:** fase 2. Para CPU/memória/restarts/portas **por contêiner**, o coletor atual não fornece esses campos [D: lê nomes, estados e saúde] — exige **autorização** para estender o coletor e criar itens no Zabbix; até lá, a UI mostra "não coletado".

**Riscos:** interpretar ausência como zero; gráficos pesados — limitar pontos.

**Critérios de aceite:** todo número exibido rastreável até um item Zabbix (tooltip com chave e `lastclock`); contagens de problemas iguais às do Escritório durante 7 dias; consumo do processo < 96 MiB.

**Testes:** unitários de normalização e de regras de frescor; integração com fixtures; Playwright em 1440/1024/375 px para estados carregando/vazio/erro/obsoleto.

## FASE 4 — Security Operations

**Objetivo:** visão de segurança sem confundir evento informativo com incidente.

**Escopo:** estado do agente Wazuh (já no Zabbix via `velar.wazuh.snapshot`); com autorização, cliente da API Wazuh somente leitura: alertas por nível, falhas de autenticação SSH, FIM (syscheck), sudo/atividade administrativa, regras Caddy personalizadas; classificação explícita: *evento* → *alerta* → *incidente confirmado* (este só por ação humana).

**Arquivos:** `lib/integrations/wazuh/*`, `lib/domain/security.mjs`, `public/views/security.mjs`.

**Dependências:** **autorização** para regra NetBird VPS → central :55000 e usuário de API somente leitura no Wazuh; central é temporária (Azure for Students).

**Riscos:** central indisponível ou desligada ao fim do período Azure; volume de eventos; dados sensíveis (IPs, usuários) — exibir agregados e mascarar por padrão.

**Critérios de aceite:** central fora → "fonte indisponível", não "sem ameaças"; nenhum IP/usuário bruto em logs do Command Center; contagens conferidas com o dashboard do Wazuh.

**Testes:** fixtures de alertas Wazuh, mascaramento, indisponibilidade, paginação.

## FASE 5 — Backup & Recovery

**Objetivo:** saúde de backup baseada em evidência, não em existência de snapshot.

**Escopo:** local, B2 e banco Zabbix (snapshot de backups: `SHA256SUMS` + `B2_UPLOAD_OK`, regra de 36 h); estado do helper `velar-zabbix-recovery status`; histórico por `history.get` dos itens de idade; último teste de restauração (requer que o helper ou o MCP grave o resultado em arquivo legível); `restic check` se existir agendado [?].

**Arquivos:** `lib/integrations/snapshots.mjs`, `recovery.mjs`, `lib/domain/backup.mjs`, `public/views/backup.mjs`.

**Dependências:** **autorização** para registrar resultados de restauração em `/run` ou `/var/lib` e para incluir o Command Center no backup.

**Critérios de aceite:** estado "saudável" exige execução bem-sucedida + verificação de integridade + idade ≤ 36 h; restauração mais antiga que 30 dias aparece como atenção.

**Testes:** combinações de snapshot ausente, vencido, `sem_cobertura`, upload falho com arquivo local ok.

## FASE 6 — Production Hardening

**Objetivo:** pronto para uso diário e para aposentar o Escritório.

**Escopo:** TOTP; reconhecimento de problemas (conta Zabbix separada, papel `operator`, confirmação e mensagem); histórico de incidentes (SQLite `node:sqlite` se a versão do Node em produção suportar de forma estável, senão JSONL append-only); métricas internas; pipeline de deploy com helper e rollback; testes de carga leves; revisão de segurança diferencial; aposentar Escritório e revogar token antigo.

**Arquivos:** `lib/auth/totp.mjs`, `lib/domain/incidents.mjs`, `deploy/*`, `.github/workflows/command-center-deploy.yml`.

**Riscos:** ação de ack mal usada; migração do Escritório deixando lacunas.

**Critérios de aceite:** deploy e rollback ensaiados; 7 dias de operação com memória estável; nenhuma regressão no site/portal/Zabbix; checklist de segurança fechado.

**Testes:** e2e Playwright de login→overview→ack (em ambiente de teste); teste de rollback; `node --test` completo; Semgrep/Gitleaks/Trivy verdes.

---

## Primeira entrega recomendada

**PR 0 (documentação + versionamento):** trazer o código do Escritório para `main` exatamente como está em `485ab26` (sem os personagens de terceiros, que ficam só no Escritório até sua aposentadoria, ou removidos se o proprietário preferir), mais estes seis documentos. Em seguida, **PR 1 — Foundation** com o esqueleto, autenticação e design system, rodando localmente com fixtures claramente marcadas.
