# Revisão diferencial de segurança — PR #32

Skill: `differential-review` (Trail of Bits). Revisão feita em 2026-12-11.

## Resumo executivo

| Severidade | Quantidade |
|---|---|
| 🔴 Crítica | 0 |
| 🟠 Alta | 0 |
| 🟡 Média | 2 |
| 🟢 Baixa | 2 |

**Risco geral:** médio.
**Recomendação:** aprovar com condição: corrigir o achado M1 antes de ligar a coleta de sudo em produção.

**Números:**
- Arquivos analisados: 62 de 62. Código revisado linha a linha: os 9 arquivos de alto risco (abaixo). Documentação e imagens apenas triadas.
- Testes: suíte SIEM com 91 testes passando (11 pulados) no head `ea4d663`.
- Lacunas de teste: nenhum teste cobre registros de sudo forjados nem a disputa da cota diária entre fontes.
- Raio de impacto: baixo. O coletor é um processo isolado, disparado só pelo `velar-sentinel-vps.timer`; nenhum outro código o chama.
- Regressões de segurança: nenhuma. Nenhuma validação foi removida; a sanitização só ganhou casos.

## O que mudou

**Intervalo:** `88e4f70..ea4d663` (12 commits).

| Arquivo | Risco | Observação |
|---|---|---|
| `siem/collect_sentinel_vps.py` (+603, novo) | Alto | Roda como root a cada minuto, lê o journal e logs, autentica no Azure com certificado e envia ao Sentinel. |
| `siem/vps_sources.py` (+158, novo) | Alto | Classifica sudo, Fail2ban e erros HTTP do Caddy. |
| `siem/sanitize_ssh_journal.py` | Alto | Passa a aceitar registros de sudo. |
| `siem/prepare_sentinel_payload.py` | Médio | Lista de eventos permitidos ampliada; validação do par piloto. |
| `siem/velar-sentinel-vps.service` e `.timer` | Médio | Unidade systemd do coletor (root, com isolamento). |
| `infra/wazuh/sec06-azure/*` (5 arquivos novos) | Médio | Criação da central Wazuh no Azure, NetBird e sonda do Zabbix. |
| `infra/Dockerfile.caddy-patched` | Baixo | Corrige a CVE-2026-116591 (`klauspost/compress` 1.20.2). |
| Regras KQL/SPL, templates DCR, testes | Baixo | Sem execução privilegiada. |
| `docs/*`, imagens | Baixo | Documentação. |

## Achados

### M1 — Eventos de sudo podem ser forjados por qualquer usuário local 🟡 Média

**Onde:** `siem/sanitize_ssh_journal.py` (ramo `SYSLOG_IDENTIFIER == SUDO_IDENTIFIER`) e `siem/collect_sentinel_vps.py`, `journal_command()`. Introduzido em `77cd397`.

**Problema:** um registro é tratado como sudo quando o campo `SYSLOG_IDENTIFIER` vale `sudo`. Esse campo é escrito pelo próprio processo que gera o log; qualquer usuário sem privilégio define o valor que quiser. Os campos confiáveis, que o journald preenche e o processo não controla (`_UID`, `_COMM`, `_EXE`), não são pedidos ao `journalctl` nem conferidos. SSH e heartbeat não têm esse problema, porque usam `_SYSTEMD_UNIT`, que é confiável.

**Cenário de ataque:** alguém com qualquer acesso de shell na VPS, mesmo sem sudo, roda:

```sh
for i in $(seq 3000); do
  logger -t sudo 'pam_unix(sudo:auth): authentication failure; logname= uid=1000 euid=0 tty=/dev/pts/0 ruser=x rhost=  user=x'
done
```

1. Cada linha vira um `sudo_auth_failure` legítimo aos olhos do Sentinel: alertas falsos e ruído na triagem.
2. Os eventos falsos consomem a cota diária de sinais (`SIGNAL_EVENTS_PER_DAY = 2400`) e enchem a fila local (`MAX_OUTBOX = 2048`). Depois disso, eventos reais, inclusive `ssh_auth_success` e `sudo_command` verdadeiros, ficam presos ou são descartados até a virada do dia UTC. Quem forja ganha uma janela sem detecção.

**Explorabilidade:** exige acesso local, sem privilégio. É justamente o cenário em que a detecção de sudo deveria ajudar.

**Correção sugerida:** pedir `_UID` e `_COMM` em `--output-fields` e só aceitar sudo quando `_UID == "0"` e `_COMM == "sudo"`. O binário do sudo roda como root, e um usuário comum não consegue produzir `_UID=0`. Acrescentar um teste com um registro forjado (`_UID` diferente de 0) que precisa ser ignorado.

### M2 — Cota diária única, sem prioridade, permite afogar o sinal mais importante 🟡 Média

**Onde:** `siem/collect_sentinel_vps.py`, `select_batch()` e `enqueue()`. A cota compartilhada já existia só para SSH (700 por dia); o PR a amplia para sudo, Fail2ban e HTTP (2400).

**Problema:** todos os eventos que não são heartbeat dividem a mesma cota e a mesma fila, em ordem de chegada. Só o HTTP tem teto próprio (1200 por dia). Um `ssh_auth_success`, o sinal mais forte de comprometimento, espera atrás de qualquer volume de ruído.

**Cenário de ataque, sem acesso local:** um atacante remoto gera 1200 respostas 4xx no site (basta pedir páginas que não existem) e esgota a parte HTTP. Se a porta SSH estiver aberta para a internet, tentativas de senha de robôs ou do próprio atacante completam o restante das 2400. A partir daí, um login bem-sucedido no mesmo dia não chega ao Sentinel a tempo, ou é descartado quando a fila enche.

**Explorabilidade:** depende de a porta SSH estar exposta na internet. Se o SSH só aceitar conexões pelo NetBird, o volume remoto fica limitado ao HTTP, que tem teto, e o risco cai para baixo.

**Correção sugerida:** dar prioridade na seleção do lote a `ssh_auth_success`, `sudo_command` e `sudo_denied`. Outra saída é reservar uma parte da cota para eles, como já é feito com o HTTP. Incluir um teste em que a cota é esgotada por `http_4xx` e `ssh_auth_failure` e um `ssh_auth_success` posterior ainda é enviado.

### B1 — Coletor roda como root 🟢 Baixa

**Onde:** `siem/velar-sentinel-vps.service`.

O serviço não define `User=`, então roda como root, mas já tem bom isolamento: `NoNewPrivileges`, `CapabilityBoundingSet=` vazio, `ProtectSystem=strict` e `UMask=0077`. Ele precisa ler o journal, o `fail2ban.log`, o log do Caddy e a chave privada. Um usuário dedicado nos grupos `systemd-journal` e `adm`, dono da chave e do estado, reduziria o estrago se um parser tivesse falha. É um reforço, não um bug.

### B2 — Instaladores baixados sem conferir o hash 🟢 Baixa

**Onde:** `infra/wazuh/sec06-azure/instalar-wazuh.sh` e `entrar-netbird.ps1`.

O `instalar-wazuh.sh` imprime o sha256 do instalador mas não o compara com um valor esperado antes de rodar como root. O `entrar-netbird.ps1` usa `curl … | sh`. O workflow de deploy já mostra o padrão certo: versão fixa e `sha256sum --check`. O risco é menor porque é uma central temporária de laboratório.

## Pontos positivos verificados

- A sanitização é estrita: só a classe do evento e o horário saem da VPS. Usuário, comando, IP, caminho e campos da requisição ficam locais. Cada evento usa expressão regular completa (`fullmatch`), e o envio passa por uma lista de campos permitidos.
- Os EventIds são HMAC-SHA256 com chave local, então não dá para deduzir o cursor do journal a partir deles.
- A autenticação no Azure usa certificado com JWT assinado, não segredo em texto. O token é validado e só aparece no cabeçalho de transporte (há teste para isso).
- O caminho do journal tem limites de tamanho por linha, por rodada e por resposta. Cursores são conferidos, e a fila não reenvia em caso de entrega ambígua.
- Os logs de arquivo seguem rotação e truncamento pelo inode, ignoram linhas grandes demais e começam do fim na primeira leitura.
- A sonda do Zabbix lê só o estado do agente, nunca chaves, e grava em `/run` com permissão 0640 para o grupo `zabbix`.
- A central Wazuh não tem IP público, e a regra de rede do Azure não aceita entrada da internet.

## Correções aplicadas

- **M1:** `sanitize_ssh_journal.py` só aceita sudo com `_UID=0` e `_COMM=sudo`, e o coletor pede esses campos ao `journalctl`. Há teste com quatro combinações forjadas, que precisam ser ignoradas.
- **M2:** `collect_sentinel_vps.py` envia `ssh_auth_success` e os eventos de sudo antes do ruído. Esses eventos têm uma reserva de 400 da cota diária que o ruído não gasta e podem tirar ruído de uma fila cheia. Há testes para a ordem, a reserva e a fila cheia.
- A suíte SIEM passou com 95 testes (11 pulados). B1 e B2 ficaram como recomendação.

## Limites da revisão

- A modelagem de ataque foi feita por mim, sem o agente `adversarial-modeler`.
- Não testei os cenários M1 e M2 na VPS; a análise é pelo código. A exposição da porta SSH para a internet não pôde ser verificada pelo repositório.
- A documentação (`docs/*`, cerca de 600 linhas) foi triada, não revisada linha a linha.
- **Confiança:** alta para M1, que é um padrão conhecido do journald; média para M2, que depende da exposição do SSH.
