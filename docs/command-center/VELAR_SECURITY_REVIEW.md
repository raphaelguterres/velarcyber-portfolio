# VELAR Command Center — Revisão de segurança

**Data:** 12/12/2026. Escopo: código do repositório, código do Escritório (branch local `chore/importa-trabalho-codex-20261211`) e a arquitetura proposta. Não é pentest. Nenhuma configuração de produção foi inspecionada diretamente.

## 1. Modelo de ameaças resumido

| Ativo | Por que importa |
| --- | --- |
| Token da API do Zabbix | Permite ler (ou, se mal escopado, alterar) toda a monitoração. |
| Chave SSH usada pelo coletor remoto | Hoje é a do `velar-admin` (sudo); comprometê-la equivale a comprometer a VPS. |
| Dados agregados do painel | Revelam topologia, portas, falhas e janelas de backup — úteis para reconhecimento. |
| Ações operacionais futuras (ack, silenciar) | Podem esconder um incidente real. |

| Ator | Vetor plausível |
| --- | --- |
| Processo local não privilegiado na VPS | Acessa `127.0.0.1:<porta>` sem autenticação. |
| Site malicioso aberto pelo operador | DNS rebinding / CSRF contra `127.0.0.1` do túnel. |
| Estação do operador comprometida | Rouba chave SSH, token, cookie de sessão. |
| Cadeia de suprimentos | Dependência npm comprometida executando no host da VPS. |

## 2. Achados no código e na configuração atuais

| ID | Severidade | Achado | Evidência | Recomendação |
| --- | --- | --- | --- | --- |
| S-01 | **Alta** | O coletor remoto do Escritório usa a chave do `velar-admin` (sudo completo) em execução automática a cada 60 s a partir da estação Windows. | `vps-source.mjs` (usuário padrão `velar-admin`), `vps-summary.py` usa `sudo -n docker exec` | No Command Center, rodar o backend **na VPS** e eliminar o SSH periódico. Se for mantido algum SSH automático, usar conta dedicada com `authorized_keys` `restrict,command="…"`. |
| S-02 | **Alta** | Leitura direta do PostgreSQL do Zabbix via `docker exec` com sudo: contorna permissões do Zabbix e exige privilégio equivalente a root (grupo Docker). | `vps-summary.py` `alert_counts()` | Substituir por API JSON-RPC com conta de serviço somente leitura. |
| S-03 | Média | Nenhuma autenticação na aplicação; qualquer processo/usuário local na VPS e qualquer pessoa com o túnel acessa o painel. | `server.mjs` | Autenticação própria (sessão + papéis) mantendo loopback e NetBird como primeira barreira. |
| S-04 | Média | Código do Escritório não versionado em remoto; produção pode divergir do que foi revisado. | branch local apenas | Versionar em `main` via PR antes de evoluir. Registrar hash do que está em `/opt`. |
| S-05 | Média | Ponte `POST /api/daily/start` executa a CLI local do Codex. Proteção por `Origin` está correta, mas a funcionalidade não pertence a um painel de produção. | `server.mjs`, `chat-start.mjs` | Não portar para o Command Center. |
| S-06 | Baixa | Personagens de terceiros (`sonic.js`, `spider-man.js`). Risco jurídico/de marca, não técnico. | `public/` | Remover do produto. |
| S-07 | Baixa | `fetch` do `problem.get` lê `response.json()` sem limite de tamanho. Mitigado por `limit: 100` e endpoint confiável. | `sources.mjs` | Limitar bytes lidos no novo cliente. |
| S-08 | Info (positivo) | Validação de `Host`, bloqueio de `cross-site`, CSP `default-src 'none'`, `no-store`, `redirect: 'error'` no Zabbix, timeouts, limite de clientes SSE, `DynamicUser` + `ProtectSystem=strict`. | `server.mjs`, unidade systemd | Manter todos no Command Center. |
| S-09 | Info | Site publica 15 arquivos não usados e three.js r128. Não é vulnerabilidade comprovada; aumenta superfície. | `site/` | Limpeza em PR separado do site. |

## 3. Requisitos de segurança do Command Center

### 3.1 Rede e exposição
- Bind exclusivo em `127.0.0.1`. **Nunca** rota no Caddy público nem registro no Cloudflare.
- Acesso: NetBird → SSH com encaminhamento local (fluxo atual). Alternativa futura: Caddy escutando **apenas** no IP NetBird, com TLS interno — exige autorização e mudança de firewall.
- Validação de `Host` contra lista fixa (protege contra DNS rebinding).

### 3.2 Autenticação e sessão
- Usuários em `/etc/velar-command-center/users.json` (root:velar-cc, `0640`), hash **scrypt** (`node:crypto`, sem dependência) com parâmetros N=2^15, r=8, p=1.
- Sessão: ID aleatório de 256 bits, armazenada em memória no servidor; cookie `__Host-vcc` com `HttpOnly; SameSite=Strict; Path=/` (+ `Secure`; navegadores tratam `http://127.0.0.1` como contexto seguro). Expiração ociosa 30 min, absoluta 8 h.
- Rate limit no login: 5 tentativas/10 min por usuário e por IP de origem, com atraso progressivo.
- TOTP (RFC 6238, implementável com `node:crypto`) na fase 6.
- Papéis: `viewer` (leitura), `operator` (leitura + reconhecimento de alertas), `admin` (página de administração). Autorização verificada no servidor em cada rota.

### 3.3 CSRF, XSS, SSRF
- CSRF: `SameSite=Strict` + verificação de `Origin`/`Sec-Fetch-Site` (já existe) + token sincronizado nas mutações.
- XSS: CSP atual mantida (`script-src 'self'`, sem inline). Renderização via `textContent`/criação de nós; proibido `innerHTML` com dados de fontes (nomes de host e de trigger vêm do Zabbix e podem conter HTML).
- SSRF: URLs de destino (Zabbix, Wazuh) apenas de configuração; nenhum parâmetro do cliente compõe URL. `redirect: 'error'`.

### 3.4 Validação e limites
- Todos os parâmetros de consulta por lista de permissão: `hostid` numérico existente no cache, `range ∈ {1h,6h,24h,7d,30d}`, `severity ∈ 0..5`, paginação limitada.
- Corpo de requisição ≤ 4 KiB; resposta do Zabbix ≤ 2 MiB lida com limite; timeout 5 s por chamada.
- Rate limit global por sessão na API (ex.: 60 req/min).

### 3.5 Segredos
- Token Zabbix e credenciais Wazuh em `/etc/velar-command-center/secrets.env` (`0600`, root), carregados via `LoadCredential=` do systemd (não ficam no ambiente do processo nem em `/proc/<pid>/environ`).
- Nunca enviados ao navegador; logs passam por redator que remove `Authorization`, `auth`, `token`, `password`.

### 3.6 Conta de serviço Zabbix (mínimo privilégio)
- Usuário `svc-command-center`, sem acesso ao frontend (grupo com `GUI access: Disabled`), papel de usuário com **API restrita a lista de métodos**: `apiinfo.version`, `host.get`, `hostgroup.get`, `item.get`, `history.get`, `trend.get`, `trigger.get`, `problem.get`, `event.get`, `httptest.get`.
- Permissão **somente leitura** no grupo de hosts de produção.
- Token com data de expiração (90 dias) e rotação registrada.
- `event.acknowledge` só em uma **segunda** conta (`svc-command-center-ack`), habilitada apenas quando o reconhecimento for autorizado.
- O token atual do Escritório (`problem.get`, host `VELAR VPS`) continua isolado e é revogado quando o Escritório for aposentado.

### 3.7 Auditoria
- Evento JSON por linha no journald: login (sucesso/falha), logout, mudança de papel, reconhecimento, acesso negado, erro de integração. Campos: `ts`, `user`, `action`, `target`, `result`, `request_id`. Nunca corpo de requisição nem segredos.

### 3.8 Cadeia de suprimentos
- Objetivo: **zero dependências de runtime** no backend (como hoje). Ferramentas de desenvolvimento (TypeScript para checagem, ESLint) ficam fora do artefato de produção.
- Se uma biblioteca de gráficos for necessária (ex.: uPlot), vendorizar com versão e SHA-256 registrados, como já é feito com GSAP.
- Manter Gitleaks, Semgrep e Trivy do workflow `devsecops.yml`; incluir o diretório do Command Center no escopo do Semgrep.

## 4. Riscos arquiteturais

| Risco | Severidade | Tratamento |
| --- | --- | --- |
| Command Center na mesma VPS que monitora: em queda total da VPS ele também cai. | Alta (inerente) | Exibir "última leitura" e não "tudo ok"; manter UptimeRobot e ntfy como canal independente. Documentar o limite na própria UI. |
| VPS sem swap e com ~1 GiB livre: OOM pode matar serviços de produção. | Alta | `MemoryMax=128M`, `MemoryHigh=96M`, `CPUQuota=25%`, `OOMScoreAdjust=500` (sacrificar o painel antes do site). |
| Central Wazuh temporária (Azure for Students). | Média | Tratar a fonte como opcional e com estado próprio de indisponibilidade. |
| Reconhecimento de alerta indevido esconde incidente. | Média | Papel `operator`, confirmação explícita, mensagem obrigatória, auditoria e exibição do ack na UI. |

## 5. Testes de segurança previstos

- Unitários: validação de parâmetros, redação de segredos nos logs, verificação de papéis por rota, expiração de sessão, comparação em tempo constante.
- Integração (servidor real em porta efêmera): `Host` inválido → 403; `Origin` cruzado → 403; rota sem sessão → 401; `viewer` em rota de admin → 403; brute force → 429; resposta nunca contém o token (busca do valor fictício de teste no corpo/headers).
- Estáticos: Semgrep (regras JS/TS + regra customizada proibindo `innerHTML` em `command-center/public`), Gitleaks, `npm audit` só se houver dependências de desenvolvimento.
- Nenhum teste foi declarado aprovado neste documento além dos 15 testes existentes do Escritório, executados nesta auditoria.
