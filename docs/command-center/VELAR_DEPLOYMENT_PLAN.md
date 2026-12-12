# VELAR Command Center — Plano de deploy

**Data:** 12/12/2026. Plano; nenhuma etapa executada. Tudo que altera a VPS exige autorização explícita.

## 1. Decisão de empacotamento

| Opção | Prós | Contras | Decisão |
| --- | --- | --- | --- |
| **Serviço systemd + Node LTS (como o Escritório)** | Padrão já operado na VPS; ~50 MiB; acessa `127.0.0.1:18080` e `/run/velar-zabbix-*` sem rede Docker; sandbox systemd (`DynamicUser`, `ProtectSystem=strict`); sem socket Docker | Runtime Node gerenciado manualmente | **Recomendada** |
| Contêiner Docker | Imagem imutável, pinada por digest, alinhada ao Compose | Precisa de `network_mode: host` ou expor o Zabbix a uma rede Docker; montar `/run/velar-zabbix-*`; +RAM do overhead; mais um contêiner no host com 1 GiB livre | Alternativa se o operador preferir uniformidade Docker |

Não usar Vercel nem qualquer hospedagem externa (o painel é privado e precisa de loopback com o Zabbix).

## 2. Layout na VPS

```text
/opt/velar-command-center/
  releases/<git-sha>/           # código imutável (root:root 0755)
  current -> releases/<git-sha> # symlink trocado atomicamente
  runtime/node                  # Node LTS conferido por SHA-256 (reutilizar o do Escritório se a versão servir)
/etc/velar-command-center/
  config.json                   # URLs, porta, host ids (sem segredos) 0644
  users.json                    # hashes scrypt 0640 root:velar-cc
  credentials/zabbix-token      # 0600 root, via LoadCredential
/var/lib/velar-command-center/  # StateDirectory (fase de incidentes)
```

Unidade proposta:

```ini
[Unit]
Description=VELAR Command Center
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
DynamicUser=yes
SupplementaryGroups=zabbix
WorkingDirectory=/opt/velar-command-center/current
ExecStart=/opt/velar-command-center/runtime/node /opt/velar-command-center/current/server.mjs
Environment=CC_CONFIG=/etc/velar-command-center/config.json
LoadCredential=zabbix-token:/etc/velar-command-center/credentials/zabbix-token
StateDirectory=velar-command-center
Restart=on-failure
RestartSec=5s
MemoryHigh=96M
MemoryMax=128M
CPUQuota=25%
OOMScoreAdjust=500
TasksMax=64
NoNewPrivileges=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectSystem=strict
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
RestrictNamespaces=yes
RestrictSUIDSGID=yes
LockPersonality=yes
SystemCallArchitectures=native
CapabilityBoundingSet=
IPAddressDeny=any
IPAddressAllow=localhost
UMask=0077

[Install]
WantedBy=multi-user.target
```

`IPAddressAllow=localhost` restringe a rede ao loopback. Se a sonda HTTPS pública ou a central Wazuh forem usadas pelo próprio serviço, acrescentar somente os destinos necessários.

## 3. Porta

- **Não assumir.** 8781 (Escritório) e 8782 (atalho legado) estão ocupadas [D].
- Antes de escolher, executar na VPS (somente leitura): `ss -ltnpH` e registrar o resultado.
- Candidata: `127.0.0.1:8790`, a confirmar.

## 4. Pipeline

1. **Desenvolvimento local (Windows):** `node command-center/server.mjs --dev` com fontes simuladas **identificadas como simuladas** (`meta.source: "fixture"` e faixa "DADOS DE TESTE" na UI). Fixtures nunca entram no artefato de produção.
2. **Testes (CI, `devsecops.yml`):** `node --test`, checagem de tipos (`tsc --noEmit` sobre JSDoc), ESLint, Semgrep, Gitleaks, teste de integração subindo o servidor em porta efêmera contra um Zabbix simulado; Playwright opcional para fluxos críticos.
3. **Build:** não há bundler. Artefato = `tar` do diretório com `SHA256SUMS`, gerado pelo workflow e anexado ao run.
4. **Backup antes de publicar:** copiar `/etc/velar-command-center/` e registrar o `current` atual; conferir o backup diário (`verificar_backup_zabbix` + snapshot de backups) dentro de 36 h.
5. **Publicação controlada:** workflow manual (mesmo padrão de `velar-vps-deploy.yml`: `workflow_dispatch` em `main`, environment `production`, NetBird efêmero, conta `velar-deploy`). Novo helper root `velar-cc-deploy` com ações fixas `status | publish <sha> | rollback <sha>`, autorizado em `sudoers` só para esse helper. O helper descompacta em `releases/<sha>`, confere hashes, troca o symlink e executa `systemctl restart velar-command-center`.
6. **Health check:** `curl -fsS http://127.0.0.1:<porta>/healthz` e `/readyz` até 30 s.
7. **Verificação dos serviços preservados:** home e relatório HTTP 200 (MCP `velar-operacoes`), `sudo docker ps` com os mesmos contêineres e IDs do baseline (Caddy, Nginx, portal, PostgreSQL, Zabbix, ntfy), `systemctl is-active docker zabbix-agent2 velar-escritorio wazuh-agent fail2ban velar-firewall`, `free -m` comparado ao baseline, Zabbix sem nova trigger.
8. **Rollback:** `velar-cc-deploy rollback <sha anterior>` (troca de symlink + restart, < 10 s). Rollback total: `systemctl disable --now velar-command-center` — nenhum outro serviço depende dele.
9. **Validação pós-deploy:** login, overview com dados reais e `observed_at` recente, comparação das contagens de problemas com o Escritório, auditoria registrando o login, memória do processo < 96 MiB após 24 h.

## 5. O que este deploy não toca

Site estático, Caddy, Nginx, API de leads, portal, PostgreSQL do portal, Compose do Zabbix, Agent 2 e coletores, Wazuh, Restic/B2, nftables, Fail2ban, NetBird, Cloudflare. O Escritório continua ativo em paralelo até o aceite.

## 6. Alterações que exigirão autorização (fora do deploy de código)

| Alteração | Onde | Fase |
| --- | --- | --- |
| Conta de serviço e token somente leitura | Zabbix | 2 |
| Novo helper root + regra `sudoers` para `velar-deploy` | VPS | 1/6 |
| Nova unidade systemd e diretórios | VPS | 1 |
| Incluir `/etc` e `/var/lib` do Command Center no backup local | script de backup | 5 |
| Coletor Docker com CPU/memória/restarts/portas | `/usr/local/lib/velar-zabbix/` + itens Zabbix | 3 |
| Regra NetBird VPS → central Wazuh :55000 e usuário de API somente leitura | NetBird + Wazuh | 4 |
| Conta `svc-command-center-ack` com `event.acknowledge` | Zabbix | 6 |
| Aposentar o Escritório e revogar seu token | VPS + Zabbix | 6 |
