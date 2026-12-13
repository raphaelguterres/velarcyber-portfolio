# VELAR Cyber · segurança e operação de uma VPS em produção

Projeto individual de **Raphael Guterres**. O site institucional [velarcyber.com](https://velarcyber.com) roda numa VPS própria, e este repositório reúne o código, a infraestrutura e a documentação da defesa dessa VPS. Cada controle tem evidência datada: o que foi feito, como foi testado e o que o teste mostrou.

> **Repositório público.** O [velarcyber-portfolio](https://github.com/raphaelguterres/velarcyber-portfolio) é uma cópia do repositório privado de operação. Antes de publicar, o [script de publicação](scripts/publicar_portfolio.py) reescreve o histórico para tirar dados internos (endereços privados, nomes de servidor, mapa de acessos e inventário da VPS) e confere cada commit. Bancos, backups e dados de clientes não fazem parte do repositório, e o Gitleaks não encontrou segredos no histórico.

## O que este projeto demonstra

| Área | O que foi feito | Resultado medido |
|---|---|---|
| Detecção | Central Wazuh no Azure sem IP público, acessível só pela rede privada NetBird | Tentativa de SSH com usuário inexistente indexada como regra 5710 em cerca de 1,7 s · [estudo de caso](docs/CASE-CENTRAL-WAZUH-SEC06.md) |
| Continuidade | Partida automática do Zabbix pelo systemd, na ordem banco → servidor → painel | Monitoramento de volta 77 s após o reinício da VPS · [estudo de caso](docs/CASE-CONTINUIDADE-ZABBIX.md) |
| Hardening de container | Nginx com usuário sem privilégio, disco somente leitura, `cap-drop ALL` e limites de memória e CPU; imagem fixada por digest | Troca em produção com candidato testado e reversão pronta; primeiro HTTP 200 em cerca de 0,6 s · [runbook](docs/RUNBOOK-NGINX-PRODUCAO.md) |
| Backup e recuperação | Restic criptografado para o Backblaze B2 | Snapshot restaurado numa máquina isolada, com os seis hashes SHA-256 e os testes de banco, portal e site aprovados · [backup](docs/BACKUP-B2.md) |
| Publicação segura | Cópia pública gerada por script que reescreve o histórico, remove dados internos e confere cada commit antes do envio | 233 commits publicados sem nenhum padrão proibido em nenhuma versão; sincronização sempre em fast-forward · [estudo de caso](docs/CASE-PUBLICACAO-PORTFOLIO.md) |
| Cadeia de suprimentos | Semgrep, Gitleaks e Trivy antes do merge; o gate confere os pacotes de cada imagem pelos pins do Dockerfile | Versão antiga do Nginx proposta pelo Dependabot barrada no CI por musl, pcre2 e zlib vulneráveis · [runbook](docs/RUNBOOK-NGINX-PRODUCAO.md#estado-atual) |
| Acesso administrativo | SSH só por chave e só pela rede privada NetBird; nftables e Fail2ban na borda do host | [Arquitetura e fronteiras de rede](docs/ARCHITECTURE.md) |

## Estado atual e limitações

Das dez pendências de segurança do projeto, seis estão concluídas. A central Wazuh ainda está em aceite numa VM temporária, a recuperação completa ainda não tem RTO e RPO definidos, e a proteção de branch no repositório privado depende de um plano pago do GitHub. Cada uma tem o motivo e o próximo passo no [painel de pendências](docs/PENDENCIAS-SEGURANCA.md).

**Por onde começar:** o [estudo de caso do Wazuh](docs/CASE-CENTRAL-WAZUH-SEC06.md), a [arquitetura](docs/ARCHITECTURE.md) e o [runbook do Nginx](docs/RUNBOOK-NGINX-PRODUCAO.md).

---

## Arquitetura

![Arquitetura da VELAR com a borda Cloudflare, os serviços da VPS, a operação privada, os backups externos e o piloto Sentinel](docs/img/velar-arquitetura-vps-2026-12-09.png)

O tráfego público passa pela Cloudflare (DNS, proxy, HTTPS e WAF) até o Caddy na VPS, que entrega o site estático por um Nginx somente leitura. O formulário de contato vai para uma API Python que só escuta em loopback e grava num SQLite. O portal do cliente (Next.js e PostgreSQL) roda em containers separados e ainda é demonstração. A administração da VPS acontece só pela rede privada NetBird. Detalhes e fronteiras de rede: [arquitetura](docs/ARCHITECTURE.md).

## Stack

| Camada | Ferramentas |
|---|---|
| Borda | Cloudflare |
| Origem | Ubuntu 24.04, Caddy, Nginx endurecido, nftables, Fail2ban, containers com imagens fixadas por digest |
| Aplicação | Site estático, API Python com SQLite, portal Next.js com PostgreSQL |
| Disponibilidade | Zabbix, UptimeRobot e ntfy |
| Detecção | Wazuh; Microsoft Sentinel mantido como laboratório |
| Backup | Restic criptografado para o Backblaze B2 |
| CI | GitHub Actions com Semgrep, Gitleaks, Trivy e um gate que confere os pacotes de cada imagem |

O motivo de cada escolha está na [tabela da stack](docs/ROADMAP-PTBR.md#stack-e-por-que-cada-peça).

## Monitoramento e detecção

O Zabbix acompanha a saúde da VPS, os serviços e a idade dos backups, e o UptimeRobot vigia o site de fora. Desde 11/12/2026, o Wazuh é o dono dos eventos de segurança da VPS, numa central no Azure sem IP público. O Microsoft Sentinel ficou como laboratório: as regras de SSH foram validadas em dezembro e o coletor da VPS foi desligado. Registros: [execução da SEC-06](docs/CONTINUOUS-MONITORING.md#execução-em-11122026) · [laboratório do Sentinel](docs/SENTINEL-PRODUCAO.md) · [proposta de telemetria do formulário](docs/DECISAO-TELEMETRIA-GRAFANA.md).

## Documentação

- **Estudos de caso:** [central Wazuh fora do PC](docs/CASE-CENTRAL-WAZUH-SEC06.md), [recuperação automática do Zabbix](docs/CASE-CONTINUIDADE-ZABBIX.md) e [publicação do repositório sem vazar a operação](docs/CASE-PUBLICACAO-PORTFOLIO.md).
- **Segurança:** [controles](docs/SECURITY.md), [painel de pendências](docs/PENDENCIAS-SEGURANCA.md) e [estado dos controles](docs/SECURITY-STATUS.md).
- **Operação:** [operação, monitoramento e rollback](docs/OPERATIONS.md), [runbook do Nginx](docs/RUNBOOK-NGINX-PRODUCAO.md), [backup no B2](docs/BACKUP-B2.md), [metas de RTO e RPO](docs/RTO-RPO.md) e [aceite da recuperação do Zabbix](infra/MCP-ZABBIX-RECOVERY.md).
- **Revisões de segurança:** [revisão diferencial do PR #32](docs/revisoes/REVISAO-DIFERENCIAL-PR32.md), [análise sharp-edges do PR #32](docs/revisoes/SHARP-EDGES-PR32.md) e [cadeia de suprimentos do MCP](docs/revisoes/SUPPLY-CHAIN-MCP-OPERACOES-2026-12-11.md). Ferramentas usadas: [mapa das skills do Claude Code](docs/MAPA-SKILLS-CLAUDE-CODE.md).
- **Histórico e planos:** [changelog](CHANGELOG.md), [roadmap histórico](docs/ROADMAP-HISTORICO.md), [roadmap em português](docs/ROADMAP-PTBR.md) e [roadmap técnico em inglês](docs/ROADMAP.md).
- **Validações anteriores:** [pendências do Escritório](docs/REVISAO-PENDENCIAS-ESCRITORIO.md), [formulário em homologação](docs/M2-FLUXO-FORMULARIO-AVALIACAO.md) e [laboratório AWS](docs/M4-REVISAO-TECNICA.md).

## Estrutura do repositório

| Pasta | Conteúdo |
|---|---|
| `site/` | Site institucional (HTML, CSS, JavaScript e SVG) |
| `infra/` | Dockerfiles, configurações de exemplo, Wazuh no Azure, ensaio de recuperação e servidores MCP de operação |
| `deploy/` | Deploy do site com verificação e rollback |
| `scripts/` | Validadores de restauração e o script de publicação da cópia pública |
| `command-center/` | Painel privado de operação, que lê o Zabbix com uma conta de menor privilégio |
| `docs/` | Arquitetura, runbooks, estudos de caso e evidências datadas |

**Fora do repositório:** código do portal (repositório privado separado), bancos, backups, tokens, senhas, chaves SSH, logs brutos do SOC e dados de clientes.

## Rodar o site localmente

```bash
cd site
python3 -m http.server 8000 --bind 127.0.0.1
```

Abra `http://127.0.0.1:8000`. O formulário de contato precisa de uma API local configurada.

## Princípio de segurança

Toda mudança passa por revisão, validação de configuração, teste seguro contra a produção e plano de rollback. Segredos de produção e dados de clientes nunca entram no Git.
