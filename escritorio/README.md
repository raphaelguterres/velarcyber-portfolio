# Escritório de operações VELAR

**Revisão documental de 05/12/2026.** Em 05/12, a partida automática do Zabbix devolveu a leitura do Escritório em 77 segundos. A [revisão de pendências](../docs/REVISAO-PENDENCIAS-ESCRITORIO.md) mantém os quatro itens do checklist.

Os caminhos de ferramentas exibidos sem link referem-se à cópia local usada nas verificações.

Painel privado de leitura para acompanhar o projeto de proteção. Os avatares representam estações de trabalho. A planta e a lista de estações abrem os detalhes e filtram a atividade. O estado do fluxo aparece no topo e a hora de cada leitura fica junto da respectiva fonte.

Amplie a planta com os controles de zoom e arraste para explorar. Com foco na planta, use `+`, `-`, as setas e `Home` para voltar à vista inteira. No detalhe, percorra as estações com as setas da interface ou use **Localizar no mapa** para posicionar a estação na planta. O histórico pode ser pesquisado por texto e filtrado por estado.

**Visão do turno** abre diretamente as estações com atenção, pendências ou sem dados. **Pausar histórico** congela a lista exibida e conta os eventos recebidos enquanto a planta e as leituras continuam atualizando. **Retomar histórico** volta à lista atual mantendo a busca e o filtro escolhidos.

Os avatares fazem rondas visuais e reagem aos eventos novos da própria estação. Os balões acompanham os avatares e mostram a atividade atual e a mudança conforme chega ao painel. A mensagem sob a planta resume a última reação e abre a estação correspondente. **Pausar avatares** e a preferência do sistema por movimento reduzido interrompem a caminhada e mantêm os avisos textuais disponíveis.

Quando a sonda HTTPS, o Docker ou uma leitura de backup indica uma nova falha, o avatar da área leva o aviso até Alertas. A planta destaca o trajeto, os dois avatares conversam e o visitante volta à estação. Se uma contagem do Zabbix aumenta, o avatar do plantão leva a gravidade e os totais anterior e atual. Como a coleta agregada omite a área de origem, esse aviso aparece em separado. A primeira leitura ao abrir o painel estabelece a referência para os próximos avisos.

Quando uma leitura confirma a recuperação, o caminho se inverte. Alertas segue a rota verde até a estação e mostra qual página voltou a responder, qual cópia voltou ao prazo ou como mudou a contagem de falhas no Docker. Uma queda na contagem do Zabbix leva o aviso até o plantão, com a gravidade e o saldo de alertas ainda abertos. Uma coleta indisponível suspende o aviso até a próxima confirmação. Se a falha reaparecer, a planta passa a mostrar a nova ocorrência.

## Executar

### Abrir o painel da VPS no Windows

Da raiz do projeto, execute `python .\escritorio\abrir_escritorio.py`. O comando abre o túnel SSH, confirma a leitura da VPS e abre a planta no navegador. Mantenha o terminal aberto durante a consulta. `Ctrl+C` encerra o túnel.

O arquivo local `escritorio/.env.escritorio.local` configura `SSH_HOST`, `SSH_USER` e `SSH_IDENTITY` (caminho da chave SSH autorizada). Ele fica fora do Git. O endereço local do atalho é [127.0.0.1:8781](http://127.0.0.1:8781). Para conferir a conexão e encerrar o túnel sem abrir o navegador, use `--verificar`.

Se a porta local `8781` estiver ocupada, encerre apenas a instância local ou o túnel que já estiver usando essa porta. Para manter os dois acessos, use a [alternativa IPv6](#alternativa-ipv6-para-a-porta-8781). Se o navegador falhar na abertura automática, mantenha o terminal aberto e acesse o endereço que ele exibir.

### Executar a instância local

Use Node.js 22 ou superior. A partir da raiz do projeto:

```sh
node escritorio/server.mjs
```

Acesse [o escritório privado](http://127.0.0.1:8781). Instalações com o antigo atalho `--demo` na porta 8782 redirecionam para esse mesmo painel. Em **Alertas**, o gráfico exibe o total aberto por gravidade conforme a coleta.

## Roadmap do escritório

Na conferência de 05/12/2026, a fonte padrão de **Prioridades do dia** registra **3 de 5 marcos concluídos** em `main` (M0, M1 e M3). O M2 está em andamento após a rodada VELAR e o M4 registra **5 de 6 critérios**. As três detecções do CloudTrail em Ohio já tinham evidência. O PR #13 da trilha, em rascunho, reúne o fechamento do M2 (5/5) e M4 (6/6) e registra 5/5 marcos na branch. O painel usa `main` por padrão ou a fonte indicada por `OFFICE_PLENO_PROGRESS_PATH`. [Trilha publicada](https://github.com/raphaelguterres/raphaelguterres/blob/main/roadmaps/PROGRESSO.md) · [PR #13 da trilha](https://github.com/raphaelguterres/raphaelguterres/pull/13)

A estação **Roadmap** lê o checklist de operações da VELAR. O recorte do Escritório ficou com **quatro pendências** em 02/12 após o ensaio de Object Lock no B2. A partida manual do Zabbix na VPS foi confirmada em 01/12 e a partida automática foi validada em 05/12. [Resultado do reboot](../docs/OPERATIONS.md#5-december-2026-automatic-startup-result) [Roadmap em português](../docs/ROADMAP-PTBR.md#pendências-do-escritório) · [Pendências e evidências](../docs/REVISAO-PENDENCIAS-ESCRITORIO.md)

## Prioridades do dia

Na navegação, **Prioridades do dia** abre a trilha para pleno em uma vista própria. O painel mostra a área responsável, o primeiro item aberto do marco atual que ainda tem passos pendentes e a evidência esperada. Para acompanhar os avatares, as leituras e os alertas, selecione **Escritório**. O link da área dentro da tarefa abre a estação correspondente.

O painel relembra os passos pendentes na virada do dia em São Paulo, consulta o roadmap pela API do GitHub a cada 90 segundos e relê os aceites locais a cada atualização. Quando todos os passos do marco em foco têm aceite, o painel mostra o primeiro critério técnico ainda aberto no roadmap. Para registrar um aceite de passo, use uma caixa marcada em **Aceite** no documento `docs/Mx-NOME.md` e inclua o identificador do passo no comentário HTML, como em [M2 · Fluxo do formulário de avaliação](../docs/M2-FLUXO-FORMULARIO-AVALIACAO.md#aceite). O lembrete lê as mesmas fontes. A conclusão do marco segue o roadmap da trilha.

Em [Prioridades do dia](http://127.0.0.1:8781/#daily), a data segue o horário de São Paulo. Os cinco marcos vão de M0 a M4. O avanço depende das entregas registradas no [acompanhamento profissional](https://github.com/raphaelguterres/raphaelguterres/blob/main/roadmaps/PROGRESSO.md). Para M1, o painel também considera o [aceite de 17/17 do proprietário do laboratório](https://github.com/raphaelguterres/threat-hunting-detection-lab/blob/59eeef6/docs/m1-final-review-20261110.md). Se o documento estiver indisponível, o painel informa o estado da leitura.

O comando abaixo consulta o mesmo plano quando a página está fechada. A saída inclui a data, o estado da fonte, o progresso e a ação do dia. O lembrete agendado no Codex usa esse comando.

```sh
node escritorio/lembrete.mjs
```

**Iniciar tarefa neste chat** envia a pendência do roadmap, o passo do dia e a evidência esperada à fila da conversa vinculada. **Abrir este chat** leva à conversa. A CLI tenta retomar o processamento ao enfileirar. Se o Codex estiver ocupado, a tarefa aguarda sua vez. O recibo do envio permanece entre reinícios do escritório e evita repetir a mesma tarefa daquele dia.

O vínculo é local ao computador do Codex e ao usuário que executa o escritório. Para vinculá-lo a uma conversa no Windows, execute os comandos abaixo pela conversa de destino e reinicie o processo do escritório. A configuração e os recibos ficam no diretório de dados do usuário. O host que executa somente a coleta pode continuar exibindo os lembretes.

```powershell
$env:OFFICE_CODEX_BIN = (Get-Command codex.exe).Source
node escritorio/chat-start.mjs --bind
```

Uma integração administrada também pode definir `OFFICE_CODEX_THREAD_ID` e `OFFICE_CODEX_BIN` diretamente no processo local. A CLI deve oferecer `codex queue --thread … --message … --resume`.

## Fontes

| Estação | Fonte e frequência |
| --- | --- |
| Disponibilidade | Sonda do próprio host para a home e o relatório público. Verifica HTTP e o título esperado a cada minuto. |
| Infraestrutura | Snapshot existente do coletor Docker. Recebe a cadência de 1 minuto do coletor e rejeita amostras com mais de 3 minutos. |
| Backups | Snapshot existente do coletor local, B2 e cobertura do Zabbix. Recebe a cadência de 5 minutos do coletor e rejeita amostras com mais de 20 minutos. |
| Alertas | Consulta opcional `problem.get` do Zabbix a cada minuto. Exibe até 100 problemas do host configurado, incluindo os recuperados dentro da janela definida no Zabbix. |
| Aplicações | Validações registradas na fase 06 do roadmap. |
| Roadmap | Itens das fases 01 a 06. Uma caixa marcada indica conclusão no documento, caixa vazia indica pendência e itens sem caixa são exibidos como documentados. |

As evidências datadas da seção **Evidências do escritório** do roadmap aparecem abaixo do estado atual das estações correspondentes. Para registrar uma evidência, use uma linha no formato `- <!-- office:backup AAAA-MM-DD --> Descrição da verificação.` com o código da estação (`site`, `infra`, `backup`, `alerts`, `apps` ou `project`). O indicador **Painel conectado** acompanha a conexão com o servidor do escritório. Cada estação informa a disponibilidade e o horário da sua própria fonte.

O servidor lê as fontes locais e envia um quadro por Server-Sent Events a cada cinco segundos, além do tempo da consulta de rede quando ela ocorre. A atividade guarda até 160 registros em memória durante a execução do serviço. As leituras e alertas retornados pelo Zabbix voltam a aparecer depois de um reinício conforme a disponibilidade na fonte. A sonda HTTPS retrata a rede do host do escritório. UptimeRobot, ntfy, Wazuh e o portal são cobertos apenas pelo que o roadmap documenta.

## Leitura agregada de uma VPS

Para executar o escritório em outra máquina, configure `OFFICE_SSH_HOST`, `OFFICE_SSH_IDENTITY` (caminho da chave existente) e opcionalmente `OFFICE_SSH_USER` (padrão `velar-admin`) no ambiente do processo. O OpenSSH usa a entrada existente em `known_hosts`. No Windows, `ProgramData` deve estar disponível no ambiente do processo.

A cada minuto o escritório envia o coletor `vps-summary.py` pela entrada padrão do SSH. Na VPS, ele lê os coletores existentes e conta os problemas abertos de triggers ativos dos dois hosts de produção (`VELAR VPS` e `VELAR public website`) em uma transação PostgreSQL de leitura com timeout. As seis contagens incluem alertas abertos reconhecidos ou suprimidos. O retorno contém somente os totais Docker, as datas dos últimos backups, as contagens por gravidade e os horários das coletas.

O modo SSH substitui as três fontes locais correspondentes. Uma coleta de Docker, alertas ou cobertura do Zabbix vence após três minutos. A coleta das datas de backup local e B2 vence após vinte minutos. A data de sucesso de cada backup é avaliada separadamente com limite de 36 horas.

Variáveis do processo:

| Variável | Uso |
| --- | --- |
| `OFFICE_PORT` | Porta loopback. O painel usa 8781 por padrão. O atalho antigo usa 8782. |
| `OFFICE_PRIMARY_PORT` | Porta de destino do atalho antigo. Padrão 8781. |
| `OFFICE_ROADMAP` | Caminho alternativo do Markdown. Padrão `docs/ROADMAP.md` na instalação. |
| `OFFICE_PLENO_PROGRESS_PATH` | Cópia local sincronizada de `roadmaps/PROGRESSO.md` da trilha profissional para leitura no host privado. |
| `OFFICE_PLENO_LAB_PATH` | Caminho opcional para o README do laboratório com o registro de aceite de M1. |
| `OFFICE_PLENO_EVIDENCE_DIR` | Diretório dos documentos de aceite por passo. Padrão `docs/` na instalação. |
| `OFFICE_DOCKER` | Padrão `/run/velar-zabbix-docker/snapshot.json`. |
| `OFFICE_BACKUP` | Padrão `/run/velar-zabbix-backups/snapshot.json`. |
| `OFFICE_ZABBIX_URL` | URL da API, por exemplo `http://127.0.0.1:18080/api_jsonrpc.php` no host do Zabbix. |
| `OFFICE_ZABBIX_TOKEN` | Token de uma conta de leitura restrita ao host monitorado, com permissão para `problem.get`. |
| `OFFICE_ZABBIX_HOST_ID` | ID numérico do host, para limitar a consulta. |

## Instalar em um host privado

1. Copie `escritorio/`, `docs/ROADMAP.md` e os documentos de aceite `docs/Mx-*.md` para `/opt/velar-escritorio/`, preservando as duas subpastas. Use arquivos controlados pelo administrador. Atualize o roadmap e os documentos de aceite junto do fluxo de publicação interno ou aponte `OFFICE_ROADMAP` e `OFFICE_PLENO_EVIDENCE_DIR` para os arquivos já mantidos no host.
2. No host que já possui os coletores, instale `velar-escritorio.service` em `/etc/systemd/system/`. A unidade executa com usuário dinâmico e lê os snapshots pelo grupo `zabbix`. Para um host sem os coletores, remova a linha `SupplementaryGroups=zabbix` antes de instalar a unidade.
3. Se for conectar a API do Zabbix, mantenha as três variáveis em `/etc/velar-escritorio.env`, propriedade do administrador e modo `0600`. Restrinja a conta de leitura ao host de infraestrutura da VELAR.
4. Inicie com `sudo systemctl daemon-reload` e `sudo systemctl enable --now velar-escritorio`. Confira `curl -fsS http://127.0.0.1:8781/health` no host e confira as fontes no painel. O endpoint de saúde confirma o processo HTTP.
5. Do computador autorizado, abra o túnel abaixo e entre em [127.0.0.1:8781](http://127.0.0.1:8781). Use a mesma porta dos dois lados. O listener aceita apenas loopback.

```sh
ssh -N -L 127.0.0.1:8781:127.0.0.1:8781 operador@host-privado
```

### Alternativa IPv6 para a porta 8781

Se outra instância usa `127.0.0.1:8781` no computador, abra o túnel em `::1` e acesse [localhost:8781](http://localhost:8781/).

```sh
ssh -N -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -i "CAMINHO_DA_CHAVE" -L '[::1]:8781:127.0.0.1:8781' operador@host-privado
```

Na VPS da VELAR, o serviço usa o binário Node.js LTS em `/opt/velar-escritorio/runtime/node`, instalado após conferir o SHA-256 oficial. O drop-in `10-node-runtime.conf` ajusta o caminho do executável nessa VPS.

Para retirar o serviço, use `sudo systemctl disable --now velar-escritorio`. O diretório do escritório fica fora de `site/`, que é a origem da publicação institucional.
