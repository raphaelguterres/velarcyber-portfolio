# Controle de segurança

**Revisão documental de 05/12/2026.**

## Evidências e aceites

O estado abaixo usa evidências datadas de operação, ensaios isolados e a conferência dos PRs no GitHub em 05/12. A linha de base e os resultados locais de 17/11 estão registrados nas seções seguintes.

| Controle | Evidência verificada | Aceite pendente |
| --- | --- | --- |
| Backup externo e recuperação (SEC-03) | Em 23/11, o snapshot B2 `8bc5fdf3` passou em seis verificações SHA-256 e nos testes de PostgreSQL, SQLite, portal, site e API em Ubuntu isolado. A troca e o rollback públicos de DNS/TLS passaram no subdomínio de teste. Em 02/12, o ensaio de Object Lock passou no bucket de laboratório, com recuperação por ID de versão de cinco objetos protegidos. [Restauração isolada](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) · [Ensaio Object Lock](BACKUP-B2.md#object-lock-compatibility) | Validar o par B2 de longo prazo, disponibilizar o artefato exato do portal e medir a reconstrução completa em outra origem com as credenciais operacionais. [SEC-03](https://github.com/raphaelguterres/velarcyber-website/blob/main/docs/PENDENCIAS-SEGURANCA.md) |
| Zabbix e alertas | Em 25/11, o restore isolado de `20261125T062207Z` confirmou SHA-256, 230 tabelas públicas e quatro contagens. Os pares de problema e recuperação de HTTPS e backup foram registrados no tópico privado do ntfy. Em 30/11, o token do Escritório foi validado no Zabbix monitorado, limitado a `problem.get` e ao `VELAR VPS`. Em 01/12, a auditoria confirmou a partida manual após reboot e uma nova amostra do Agent 2. [JSON do restore](https://github.com/raphaelguterres/velarcyber-website/blob/6bd6ba63709aeee1b2f38ecd81de191ea9a1bca7/restore-zabbix-20261125.json) · [Manutenção de 01/12](OPERATIONS.md#1-december-2026-maintenance-result). Em 05/12, o reboot autorizado confirmou a partida automática, com leitura nova em 77 s e amostra em 90 s. O backup recorrente do dia passou na checagem de frescor. [Manutenção de 05/12](OPERATIONS.md#5-december-2026-automatic-startup-result) | Obter o resultado original e a referência interna do reteste independente e confirmar os dois pares de avisos no celular e concluir a observação de sete dias. [Reteste independente](../infra/MCP-ZABBIX-RECOVERY.md#reteste-por-outro-operador) · [Evidências de alertas](REVISAO-PENDENCIAS-ESCRITORIO.md#detecção-e-recuperação) |
| Formulário e borda | Em homologação isolada, o Worker retornou `429` para o envio acima do limite, sem chamada à API nem gravação no SQLite. A rodada registrou um `201` e uma nova linha após a janela. Em 24/11, a consulta em leitura à zona de produção registrou WAF gerenciado ativo e zero regras de rate limiting na borda. [Reteste do Worker](M2-FLUXO-FORMULARIO-AVALIACAO.md#diagnóstico-do-1101-e-reteste-com-prontidão) · [Leitura da zona](M2-FLUXO-FORMULARIO-AVALIACAO.md#revisão-em-leitura-da-borda-de-produção) | Validar a regra nativa em zona separada e a autenticação mTLS da origem. A correção da confirmação de gravação segue em revisão no PR #15. [Revisão de borda](REVISAO-PENDENCIAS-ESCRITORIO.md#revisão-de-borda-e-csp) · [PR #15](https://github.com/raphaelguterres/velarcyber-website/pull/15) |
| Portal e IP confiável | O candidato de 25/11 aplicou contadores separados no login atrás de Caddy, com PostgreSQL descartável e acesso direto ao backend bloqueado em homologação local. [Evidência isolada](REVISAO-PENDENCIAS-ESCRITORIO.md#limite-de-autenticação) | Validar a cadeia de proxies do ambiente alvo antes de habilitar a confiança no cabeçalho. |
| CI e imagem do site | O PR #21 atualizou Caddy e Nginx no CI do Sprint 01 e foi integrado à `main` em 02/12, horário de Brasília. O gate DevSecOps passou no head atual do PR #19. [PR #21](https://github.com/raphaelguterres/velarcyber-website/pull/21) · [Gate do PR #19](https://github.com/raphaelguterres/velarcyber-website/actions/runs/47019168974) | Revisar os PRs de documentação e de restore ainda abertos. A exigência do gate na branch principal segue em aberto no [SEC-05](PENDENCIAS-SEGURANCA.md). |

O [roadmap](ROADMAP.md) reúne as fases e os aceites. A [revisão do Escritório](REVISAO-PENDENCIAS-ESCRITORIO.md) detalha as evidências e os bloqueios operacionais.

## Escopo e evidência de 17/11/2026

Revisada a copia local do projeto. Ela nao contem `.git`; historico,
branch protections e execucoes remotas de Actions nao foram verificados.
Os registros de producao sao de 12/11/2026. Ausencia de nova evidencia
nao significa que o controle deixou de funcionar.

## Nove pendencias da lista original

| Item | Status confirmado nesta revisao | Para encerrar |
|---|---|---|
| 1. Backup externo B2/Restic | Em 19/11/2026, a restauração isolada passou. A simulação da retenção preservou os quatro snapshots, e o operador confirmou acesso no cofre externo à senha Restic e à credencial B2. A captura do painel da Backblaze mostrou `Object Lock: Disabled`. | Verificações registradas no [guia de recuperação](BACKUP-B2.md#retention-and-independent-access-verified-on-2026-11-19). |
| 2. Authenticated Origin Pulls | Pendente de verificacao | Configuracao Cloudflare e origem; requisicao com certificado aceito e sem certificado rejeitado |
| 3. Independencia do SOC | Pendente de verificacao | Coleta e alerta funcionando com PC/laboratorio desligado |
| 4. IP real no Better Auth | Pendente; fonte do portal fora deste projeto | Proxies confiaveis definidos; IP real confirmado e cabecalho forjado incapaz de burlar limite |
| 5. Docker/Caddy/PostgreSQL | Parcial no codigo | Caddy/Nginx do lab usam usuario 101, read-only, cap-drop ALL e limites; testar containers e TLS persistente em homologacao; validar PostgreSQL e manifestos reais |
| 6. Notificações externas | Queda e recuperação do UptimeRobot confirmadas por e-mail no dispositivo do operador. Alerta e recuperação de backup do Zabbix confirmados no tópico privado do ntfy. | Confirmar as notificações do ntfy no dispositivo do operador. |
| 7. Reboot e recuperacao | Restore PostgreSQL historico de 13 tabelas; recuperacao completa pendente | Console independente, janela de manutencao, reboot e recuperacao ponta a ponta com evidencias |
| 8. WAF/DNSSEC/Full(strict) | Pendente de verificacao | Estado atual no painel/API e testes dos controles |
| 9. Supply chain | Parcial no codigo | Digests no lab e workflows existentes; checkout agora fixado; falta executar CI remoto, verificar imagens/dependencias e exigir checks na branch |

## Salvaguardas registradas em 12/11

| Controle | Evidencia disponivel | Situacao atual |
|---|---|---|
| Cloudflare 200 / origem direta 403 | Registro em SECURITY.md | Revalidar externamente com origem autorizada |
| TLS e restricao de origem no Caddy | Registro historico | Revalidar configuracao ativa |
| SSH por chave; root/senha desabilitados | Registro historico | Revalidar sshd efetivo e acesso administrativo |
| nftables persistente e rollback | Registro historico; reboot nao testado | Revalidar regras, unidade e persistencia apos reboot |
| Fail2ban 5 tentativas/10 min, ban 60 min | Registro historico | Revalidar jail e teste controlado |
| Nginx nao-root/read-only/capabilities | Registro historico + manifesto local | Manifesto presente; runtime nao testado hoje |
| Limites PID Caddy/portal | Registro historico | Revalidar runtime e persistencia em Compose |
| Banco interno e portas loopback | Registro historico | Revalidar binds, redes Docker e exposicao externa |
| Backups locais PostgreSQL/SQLite/site e hashes | Registro historico | Revalidar recencia e integridade |
| Restore PostgreSQL de 13 tabelas | Registro historico | Repetir com backup recente em ambiente isolado |
| Monitor de 12 checks e dashboard privado | Registro historico | Revalidar saude e entrega de alertas |
| Zabbix para monitoramento de infraestrutura | O banco dedicado entrou no backup recorrente em 23/11/2026. Uma cópia local retida foi restaurada em ambiente isolado e o Restic listou o arquivo e seus metadados no B2. Em 26/11, o responsável informou que outro operador autorizado executou a restauração. | Confirmar o recebimento do ntfy no dispositivo e obter o resultado original para aceitar o reteste independente. [Roadmap](ROADMAP.md#phase-04--monitoring-and-detection--in-progress) · [Critérios de aceite](../infra/MCP-ZABBIX-RECOVERY.md#reteste-por-outro-operador) |
| Checagem HTTPS externa pelo UptimeRobot | Em 19/11/2026, o monitor de produção estava ativo, com checagens a cada cinco minutos. O operador confirmou por e-mail a recuperação do primeiro teste e a queda do reteste no celular. | Monitor de teste pausado após a validação. Evidências no [roadmap](ROADMAP.md#phase-04--monitoring-and-detection--in-progress). |

## Correcoes locais realizadas

- Checkout do workflow `site-security.yml` fixado ao mesmo SHA ja usado nos outros workflows; credenciais de checkout nao persistidas.
- Guard reutilizavel em `infra/check_repository.py`: passou a verificar `.env`, dumps e conteudo independentemente da extensao e do antigo limite de 200 KB. A saida mostra apenas caminhos.
- Workflow basico agora executa os testes existentes de publicacao e rollback.
- Workflow de infraestrutura habilitado tambem em push da main e execucao manual.
- Referencia desatualizada de digest no README da infraestrutura removida; manifesto continua sendo a referencia.
- Baseline historico separado da verificacao atual. Nenhuma pendencia operacional encerrada sem evidencia.

## Resultados locais

- `python infra/check_repository.py`: passou, sem padroes detectados. Heuristica limitada; nao comprova ausencia de todos os segredos ou dados pessoais, nem examina historico Git.
- `python -m unittest discover -s deploy -p 'test_*.py'`: 4 testes passaram, incluindo publicacao e rollback em ambiente temporario.
- Docker: daemon Linux indisponivel. Lab de containers, disponibilidade dos digests e TLS **nao testados**.
- Acesso administrativo a VPS/Cloudflare: nao estabelecido nesta revisao.

## Ordem de conclusão registrada em 17/11/2026

1. Revalidar estado atual via acesso administrativo autorizado e painel Cloudflare.
2. Concluir B2 e restauracao isolada; configurar entrega externa e independencia do SOC.
3. Homologar AOP e IP real; persistir hardening nos manifestos reais.
4. Executar scans de imagens/dependencias e configurar checks obrigatorios no GitHub.
5. Com console e rollback verificados, realizar reboot e ensaio de recuperacao.

Nao publicar logs brutos, credenciais, IPs privados ou identificadores de clientes como evidencia.
