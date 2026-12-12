# VELAR Command Center

Central privada de operações da VELAR. Substitui o antigo Escritório de operações (removido do repositório), com o Zabbix como backend de monitoramento.
Arquitetura, segurança e roadmap: [`docs/command-center/`](../docs/command-center/).

**Estado:** Fase 1 (Foundation), cliente Zabbix da Fase 2 e as telas Docker & Serviços, Segurança e Backup (com os itens que o Zabbix já coleta) implementados e testados localmente. **Nada foi implantado na VPS.** Próximos passos: [`VELAR_PROXIMOS_PASSOS.md`](../docs/command-center/VELAR_PROXIMOS_PASSOS.md).

## Princípios

- Node.js ≥ 22, **zero dependências de runtime** (só módulos `node:*`), sem etapa de build.
- Bind exclusivo em loopback; acesso pela rota NetBird + túnel SSH.
- Autenticação própria (scrypt, sessão `HttpOnly; SameSite=Strict`, papéis `viewer` / `operator` / `admin`).
- O navegador nunca fala com o Zabbix. O token fica só no servidor, lido de arquivo de credencial (`LoadCredential`).
- Ausência de dado é `null` com motivo (`no_data`, `not_collected`, `stale`, `unsupported`), nunca zero.
- Falha da integração aparece como falha da integração, não da infraestrutura.

## Executar localmente

```powershell
cd command-center
node server.mjs --dev
```

Abra `http://127.0.0.1:8790`. O modo `--dev`:

- cria o usuário `dev-admin` com **senha aleatória exibida no terminal** (nada fica gravado);
- usa **dados de teste** marcados na interface com a faixa "DADOS DE TESTE" e `meta.source: "fixture"` na API;
- recusa qualquer configuração com fixtures em produção.

Para apontar o modo dev para um Zabbix real (por túnel), crie um JSON de configuração com `"environment": "development"`, `zabbix.url` e `zabbix.tokenFile`, e rode `CC_CONFIG=<arquivo> node server.mjs --dev --no-fixtures`.

## Testes

```powershell
cd command-center
node --test "tests/**/*.test.mjs"
```

Cobrem: scrypt, sessões, papéis, rate limit, redação de logs, validação de configuração, cliente Zabbix (lista de métodos, cache, single-flight, retry, breaker, limite de bytes, erro de autenticação), normalização e um servidor real em porta efêmera contra um Zabbix simulado (cabeçalhos, Host, CSRF, 401/403, força bruta, vazamento do token).

## Usuários em produção

```sh
printf '%s' 'senha-longa-do-operador' | node bin/hash-password.mjs operador viewer
```

Cole o objeto gerado na lista `users` de `/etc/velar-command-center/users.json` (root:velar-cc, modo `0640`). O servidor recusa arquivos legíveis por outros usuários.

## Estrutura

```text
server.mjs                     entrada (config, logger, Zabbix, HTTP)
lib/config.mjs                 configuração validada; token só por arquivo
lib/app.mjs                    rotas, autenticação, SSE, estáticos
lib/http/                      cabeçalhos, CSRF/Host, rate limit, respostas
lib/auth/                      senhas, sessões, papéis, usuários
lib/integrations/zabbix/       cliente JSON-RPC, normalização, fixtures
lib/domain/monitoring.mjs      overview, hosts, métricas, problemas
lib/observability/             logs JSON com redação, métricas internas
public/                        interface (ES modules, sem framework)
deploy/                        unidade systemd e configuração de exemplo
tests/                         unit/ e integration/
```

## API

| Rota | Papel |
| --- | --- |
| `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/session` | — |
| `GET /api/v1/overview`, `/api/v1/problems?severity_min=0..5`, `/api/v1/hosts`, `/api/v1/hosts/{id}/metrics` | viewer |
| `GET /api/v1/stream` (SSE, a cada 30 s quando muda) | viewer |
| `GET /api/v1/admin/integrations` | admin |
| `GET /healthz`, `GET /readyz` | — |

## Pendente (exige autorização)

Conta de serviço e token somente leitura no Zabbix, confirmação das chaves de item reais, porta livre na VPS, instalação da unidade systemd, pipeline de deploy, e as fontes das fases 3 a 5 (Docker detalhado, Wazuh, backup). Ver `docs/command-center/VELAR_IMPLEMENTATION_ROADMAP.md`.
