# Carga horária de trabalho executado

Registro das horas de trabalho no projeto VELAR, com o que foi entregue em cada bloco.

**Como as horas são medidas.** Os blocos saem dos horários das mensagens das sessões
de trabalho com o Claude Code e batem com os horários dos commits. Conta como trabalho
todo tempo com alguém mexendo no projeto ou com algum projeto rodando (sessão do
Claude Code, deploy, CI, varredura). Só sai da conta a pausa de mais de 30 minutos
sem nenhuma das duas coisas. Os horários são de Brasília (UTC−3), pelo
relógio do PC, que estava cerca de 2 minutos atrasado.

## Resumo

| Data | Blocos | Horas |
|---|---|---|
| 11/12/2026 | 3 | 5h15 |
| 12/12/2026 (madrugada) | 1 | 1h45 |
| 12/12/2026 (tarde e noite) | 2 | 7h03 |
| **Total fechado** | | **14h03** |

## 11/12/2026: 5h15

| Início | Fim | Duração | Trabalho |
|---|---|---|---|
| 16:23 | 17:48 | 1h25 | App do Escritório importado; Sentinel captura sudo, Fail2ban e erros HTTP com rodada de 1 minuto; limpeza de arquivos do Alloy, demos e prints |
| 18:43 | 19:53 | 1h10 | Central Wazuh no Azure (SEC-06): agente da VPS apontado para a central pelo NetBird, teste de alerta SSH, sonda do Zabbix vigiando o Wazuh, verificação do ntfy |
| 21:16 | 23:56 | 2h40 | Skills da Trail of Bits instaladas; revisão diferencial e análise sharp-edges do PR #32; documentação da central Wazuh no Azure (SEC-06); correção da CVE do Caddy (PR #36); mapa das skills (#33); deploy exige NetBird (#34); correções M1/M2 e S1–S3 do Sentinel; lockfile com hashes do MCP (#35); merge de #32 a #37; usuário pessoal no Wazuh e rotação da senha admin com ingestão verificada; estudo de caso SEC-06 com print; Dependabot e varredura semanal (#38) |

## 12/12/2026 (madrugada): 1h45

| Início | Fim | Duração | Trabalho |
|---|---|---|---|
| 02:27 | 04:12 | 1h45 | Command Center: auditoria, plano, cliente Zabbix e telas de Docker, segurança e backup; 22 arquivos sem uso removidos do site (#41); formulário só confirma envio com HTTP 201 e `ok: true`, com testes no CI (#42); scripts e evidência do Zabbix resgatados (#43); página de portfólio da proteção da VPS; limpeza do repositório: 59 branches remotas reduzidas a 8, 9 arquivadas como tags, 10 PRs antigos fechados |

## 12/12/2026 (tarde e noite): 7h03

| Início | Fim | Duração | Trabalho |
|---|---|---|---|
| 12:47 | 18:07 | 5h20 | Merge do #42 (correção do formulário); início deste registro; deploy do site no ar (run 48994062218) com o `v7-form.js` novo conferido por hash; merge do #43 (resgate do Zabbix), #41 (limpeza do site) e #38 (Dependabot e varredura semanal), com o CI do main verde; pasta principal organizada: documentação do Wazuh e MCP do Zabbix levados para o PR #48 e checkout de volta ao main; merge do #48 com MCP do Zabbix testado (backup de 9,6 h, dentro do limite de 36 h); merge do #47 (Actions), #46 (Caddy) e #44 (página de proteção da VPS) com deploy conferido por hash; #45 corrigido e mesclado: a 1.31.0 era mainline antiga (maio/2026) com 7 HIGH no Trivy; troca para nginx 1.30.9 estável, Dependabot ignorando a mainline e gate conferindo os pacotes de cada imagem pelos pins do próprio Dockerfile; Nginx de produção trocado de `nginx:alpine` (mainline 1.31.8, sem digest) para a imagem própria `velar-nginx:1.30.9-patched`, com candidato testado na porta 8092, troca com reversão automática (~0,6 s) e container anterior guardado; mapa do escopo por área de competência; runbook do Nginx de produção mesclado (#49); auditoria de visibilidade do repositório (segredos em 318 commits, 49 PRs, 21 logs de deploy e textos de PR; dados pessoais; infraestrutura; prints) e PR #50 de preparação para ficar público; e-mail do Git trocado pelo noreply; histórico reescrito sem e-mail pessoal, bucket, IPs internos, stack do Grafana e ACESSOS.md, verificado e publicado no repositório público velarcyber-portfolio (204 commits), com script de sincronização; merge do #50 e sincronização a partir do main (215 commits), com o inventário de reconhecimento da VPS fora da cópia pública; PR #51 mesclado com os 7 links do Escritório corrigidos; público sincronizado (218 commits, 0 links quebrados); merge do #39 e #40 (Command Center) com o `restic check` semanal do B2 alertando no Zabbix e no Command Center; etapa 5 do SEC-06 registrada, com tolerância de 3 min no gatilho do agente, e merge do #52 |
| 18:07 | 19:04 | 0h57 | Commit do merge do #52 (outra sessão) conferido no repositório público; proteção da branch `main` do velarcyber-portfolio ligada (PR obrigatório, sem force push nem exclusão, push direto do administrador preservado e testado na sincronização); Dependabot do Nginx só com patches (PR #53, o filtro por versão não casava com tags com sufixo); no público, Actions desligado e PR #1 da mainline fechado; público sincronizado (222 commits); abertura do README para recrutadores, com resultados medidos e limitações (PR #57); público sincronizado (226 commits); merge do #55 (checkout v7.0.1 e setup-node v7.2.0, SHAs conferidos nas tags oficiais), público sincronizado (228 commits) e PR #2 do público fechado |
| 19:44 | 20:30 | 0h46 | Conferência da VM do Wazuh antes de desligar: a janela de 24 h da etapa 6 da SEC-06 estava em curso (até 13/12 por volta das 18:15), então a VM ficou ligada; PR #59 deste registro (squash, sem o e-mail pessoal); limpeza de 7 worktrees antigas, com a branch do roadmap guardada em tag; SEC-03: metas de RTO e RPO e scripts do ensaio numa VM descartável do Azure (PR #60); SEC-05: proteção do repositório público registrada no painel |

A pausa de 19:04 a 19:44 ficou fora da conta, sem atividade em nenhuma sessão. A janela de 24 h do teste do Wazuh também não conta como trabalho: a central só fica ligada esperando eventos, sem ninguém operando.
