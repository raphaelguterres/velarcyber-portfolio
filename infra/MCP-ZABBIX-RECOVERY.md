# MCP de continuidade do Zabbix

**Revisão documental de 05/12/2026.** A checagem confirmou `20261205T062558Z`, capturado às 03h26 de Brasília, dentro do limite de 36 horas. O aceite do reteste independente continua aguardando o resultado original. [Evidência de operação](../docs/OPERATIONS.md#5-december-2026-automatic-startup-result)

O MCP `velar-zabbix-recovery` consulta a cobertura e a idade do último backup local finalizado e testa a recuperação de uma cópia retida. Ele devolve metadados e métricas, com o dump, a chave SSH e as credenciais restritos aos respectivos ambientes.

| Ferramenta | Resultado |
| --- | --- |
| `verificar_backup_zabbix` | Presença do banco no manifesto, idade em segundos e estado. A janela máxima é de 36 horas. |
| `restaurar_copia_retida_zabbix` | Verifica os hashes e restaura a cópia em PostgreSQL temporário com rede desabilitada, sem portas publicadas e com limite de recursos. Aceita um identificador `AAAAMMDDTHHMMSSZ` ou testa a cópia mais recente. |

A verificação de rotina confere o manifesto e o hash dos metadados. A restauração confere também o hash do dump e compara a versão do esquema e as contagens capturadas no mesmo snapshot PostgreSQL. O tempo medido cobre o ensaio isolado. A idade da cópia no início serve para avaliar a janela potencial de perda, sem estimar quantos dados foram perdidos numa falha real.

## Integração com a VPS

1. Instale `zabbix-agent2/zabbix-recovery.py` como `/usr/local/sbin/velar-zabbix-recovery`, com proprietário `root` e permissão `0755`.
2. Execute `zabbix-agent2/enable-zabbix-recovery.py` como `root`. O instalador valida o script e integra a captura antes de gerar `SHA256SUMS`. O fluxo de backup publica a pasta após verificar o manifesto. Se a captura do Zabbix falhar, os outros serviços continuam cobertos pelo backup e o estado do Zabbix fica `sem_cobertura`.
3. Atualize o coletor `backup-snapshot.py` em `/usr/local/lib/velar-zabbix/`. No host `VELAR VPS`, crie um item dependente de `velar.backup.snapshot` com JSONPath `$.zabbix.status`. Configure um trigger para estado diferente de `ok` ou ausência de dados por 20 minutos. Confira também o destino de notificações antes de considerar a entrega validada.
4. Depois do próximo backup, execute `verificar_backup_zabbix` e `restaurar_copia_retida_zabbix`. Confirme o recebimento do alerta numa condição de teste, e peça a outro operador autorizado para repetir a restauração pelo runbook.

A ação `VELAR Zabbix backup via ntfy` está vinculada exclusivamente ao gatilho do banco dedicado e publica problema e recuperação no canal privado existente. Em 23/11/2026, os dois avisos de um ensaio isolado chegaram ao ntfy às 23:02:03 e 23:02:05, no horário de São Paulo. O host, o gatilho e a ação do ensaio foram desativados. Falta confirmar a entrega no dispositivo do operador.

O backup de produção permanece em `/var/backups/velar`. A recuperação produz cópias transitórias e remove o contêiner e seu volume ao terminar. Para reverter a integração da captura, em uma janela com o serviço de backup inativo, restaure o script raiz salvo em `/usr/local/sbin/velar-backup-local.before-zabbix-recovery` e valide com `bash -n`. As cópias já retidas permanecem disponíveis.

Para reverter também a coleta, desabilite o trigger dedicado, restaure `/usr/local/lib/velar-zabbix/backup-snapshot.py.before-zabbix-recovery` no caminho do coletor e inicie novamente `velar-zabbix-backups.service`.

## Configuração local

Use o mesmo ambiente Python e as dependências do [MCP de operações](MCP-OPERACOES.md). Configure `VELAR_ZABBIX_SSH_HOST` e `VELAR_ZABBIX_SSH_IDENTITY` no ambiente local do servidor MCP. O usuário SSH padrão é `velar-admin`. O OpenSSH verifica a chave do host contra o `known_hosts`, e o servidor remoto executa apenas as ações fixas `status` e `restore` do helper instalado.

No Windows, inclua `--env "ProgramData=$env:ProgramData"` no registro do MCP para o OpenSSH ter acesso à configuração do sistema. Em clientes com timeout por ferramenta, reserve até 360 segundos para a restauração.

## Evidência de restauração retida

Em 25/11/2026, o MCP restaurou a cópia `20261125T062207Z` em PostgreSQL isolado em 22,82 s. O resultado confirma SHA-256, 230 tabelas públicas e as quatro contagens verificadas. A evidência desse ensaio está no PR #16 em rascunho. [Resultado em JSON](https://github.com/raphaelguterres/velarcyber-website/blob/6bd6ba63709aeee1b2f38ecd81de191ea9a1bca7/restore-zabbix-20261125.json) · [PR #16](https://github.com/raphaelguterres/velarcyber-website/pull/16)

## Reteste por outro operador

Em 26/11/2026, o responsável informou que outro operador autorizado executou o reteste. O aceite segue pendente da resposta original dessa execução e da referência interna do operador. Para esse aceite, recupere o resultado da execução já relatada.

1. Acesse a VPS com sua conta autorizada ou abra o MCP com seu próprio acesso. Chame `verificar_backup_zabbix` e anote o identificador retornado. Confirme que o estado é `ok`.
2. Chame `restaurar_copia_retida_zabbix` passando o identificador observado. Aguarde `restaurado` e confirme `sha256_confirmado`, a quantidade de tabelas públicas e as quatro contagens verificadas.
3. Guarde a resposta original de `restaurar_copia_retida_zabbix` no registro interno, junto com a data, a hora, o fuso e a referência de quem conduziu o ensaio.

O aceite do reteste independente usa estes campos da resposta original.

| Campo | Conferência |
| --- | --- |
| `snapshot` | Identificador da cópia que o operador selecionou para restaurar. |
| `status` e `ambiente` | `restaurado` e `postgres_isolado`. |
| `sha256_confirmado` | `true`. |
| `tabelas_publicas` e `contagens_conferidas` | Total de tabelas maior que zero e quatro contagens verificadas. |
| `duracao_segundos` e `idade_da_copia_no_inicio_segundos` | Registre os valores retornados pela restauração. |

Para enviar o resultado, compartilhe apenas os campos da tabela e a data do ensaio. Mantenha a referência do operador no registro interno. O `status: ok` da consulta de backup registra a cobertura e o frescor da cópia.

Em uma sessão SSH autorizada, os comandos equivalentes são:

```bash
sudo -n /usr/local/sbin/velar-zabbix-recovery status
sudo -n /usr/local/sbin/velar-zabbix-recovery restore AAAAMMDDTHHMMSSZ
```
