# Command Center: próximos passos na VPS

Este guia lista o que falta para o Command Center ler dados reais e substituir o Escritório. **Nada aqui foi executado.** Os passos 1 e 2 são feitos por você no Zabbix. Os passos 3 a 6 alteram a VPS e precisam de autorização caso a caso. A base é o inventário privado de 12/12/2026.

Ordem recomendada: 1 → 2 → 3 → 4 (Escritório só sai depois que o Command Center estiver no ar) → 5 → 6.

## 1. Conta somente leitura no Zabbix (você, na interface do Zabbix)

1. **Usuários → Funções de usuário → Criar**
   - Nome: `VELAR Command Center (leitura)`
   - Tipo: **Usuário** (não Admin nem Super admin)
   - Acesso à interface: desmarque tudo
   - Acesso à API: **habilitado**, modo **Permitir lista**, com exatamente estes métodos:
     `host.get`, `item.get`, `problem.get`, `trigger.get` (o `apiinfo.version` não entra: o Zabbix o atende sem login e recusa o método na lista)
   - Ações: desmarque tudo
2. **Usuários → Grupos de usuários → Criar**
   - Nome: `velar-command-center`
   - Acesso à interface: **Desabilitado**
   - Permissões de host: **Leitura** no grupo de hosts que contém `VELAR VPS` e `VELAR public website`. Nada além disso.
3. **Usuários → Usuários → Criar**
   - Usuário: `svc-command-center`, grupo `velar-command-center`, função criada no item 1
   - Senha longa e aleatória, que você não precisa guardar: só o token será usado
4. **Usuários → Tokens de API → Criar**
   - Usuário: `svc-command-center`, nome `command-center-vps`
   - Defina **data de expiração** (sugestão: 90 dias) e anote a data para renovar
   - Copie o token uma única vez. **Não cole no chat, em issue nem em arquivo do repositório.**

**Atalho para os passos 1 e 2.** Em vez da interface, rode como root na VPS o script [`command-center/deploy/criar-conta-zabbix.py`](../../command-center/deploy/criar-conta-zabbix.py). Ele cria pela API local o grupo de hosts, a função, o grupo de usuários, o usuário e o token com validade de 90 dias. Grava o token direto no arquivo abaixo, sem mostrá-lo, e testa se o token vê só os 2 hosts e se `user.get` é recusado. Use `--renovar` para gerar um token novo.

## 2. Guardar o token na VPS (você, por SSH)

```bash
sudo install -d -m 0750 -o root -g root /etc/velar-command-center /etc/velar-command-center/credentials
sudo sh -c 'umask 077; cat > /etc/velar-command-center/credentials/zabbix-token'   # cole o token, Enter, Ctrl+D
sudo chmod 0400 /etc/velar-command-center/credentials/zabbix-token
```

A unidade systemd lê o arquivo via `LoadCredential=zabbix-token:/etc/velar-command-center/credentials/zabbix-token`. O serviço nunca recebe o token por variável de ambiente.

## 3. Instalar o Command Center (exige autorização)

- Porta: **8790**, livre no inventário (confirmar de novo com `ss -ltn` antes)
- Runtime: o Node v24 já presente em `/opt/velar-escritorio/runtime/node` pode ser copiado para `/opt/velar-command-center/runtime/`
- Arquivos: `command-center/` em `/opt/velar-command-center/app`, de dono `root` e somente leitura para o serviço
- Configuração: `deploy/config.example.json` com `hostIds` `["10821", "10818"]`, `environment: "production"`, `fixtures: false`
- Usuários: gerar os hashes com `node bin/hash-password.mjs` e gravar em `/etc/velar-command-center/users.json` (0400)
- Unidade: `deploy/velar-command-center.service` (`MemoryMax=128M`, `IPAddressAllow=localhost`)
- Acesso: túnel SSH pela rota NetBird (`ssh -L 8790:127.0.0.1:8790 velar`). Nada é publicado no Caddy.
- Aceite: `/healthz` e `/readyz` com 200, login, as telas Docker, Backup e Segurança mostrando a fonte `zabbix` (sem a faixa de dados de teste) e memória do processo abaixo de 128 MiB

## 4. Desligar o Escritório (exige autorização; só depois do passo 3)

O código já saiu do repositório no PR #40. Na VPS ele continua rodando (porta 8781, 77 MiB). Para retirar:

1. Copiar `/opt/velar-escritorio` para um arquivo `.tar.gz` em `/root/arquivo/` (a versão em produção difere do que foi versionado)
2. `systemctl disable --now velar-escritorio`
3. Conferir que a porta 8781 foi liberada e que o site e o Zabbix seguem normais
4. Remover a unidade e, após alguns dias sem necessidade, o diretório
5. No Zabbix: **revogar o token** `VELAR Office - problem.get - VELAR VPS` e desativar o usuário `velar-office-zabbix`
6. No seu PC: desativar o coletor que acessa a VPS com a chave do `velar-admin` a cada 60 s

Ganho esperado: cerca de 77 MiB de memória livre na VPS e o fim do acesso automático com uma chave que tem sudo.

## 5. Limpeza no Zabbix e no Docker (exige autorização)

- **Contêineres parados:** existem 5 com estado `exited` (`velar-caddy-previous-…`, `velar-proxy-before-logs-…`, `velar-institutional`, `velar-mobile-candidate`, `velar-site-production`). Parecem cópias de rollback antigas. Confirmar que nenhum é necessário e removê-los com `docker rm`. A descoberta do Zabbix deixa de listá-los depois do período de retenção do LLD.
- **Hosts de teste:** os 3 hosts desativados de novembro (`VELAR Notification Test …`, `VELAR backup exercise …`) podem ser excluídos.
- **Projeto fora da VELAR:** decidir se `fabrica-gamer-preview` e os itens `web.page.get` de fabricagamer.shop continuam no host `VELAR VPS`.

## 6. Verificação periódica da integridade do backup B2 (exige autorização)

Hoje o upload e a retenção rodam, mas não existe `restic check` agendado. Proposta:

- Unidade `velar-b2-check.service` usando **o mesmo arquivo de ambiente** de `velar-b2-upload.service` (confirmar com `systemctl cat velar-b2-upload.service`)
- Comando: `restic check --read-data-subset=5%` (lê uma amostra diferente a cada execução)
- Timer semanal, fora do horário do upload (o upload roda por volta das 04:10)
- Publicar o resultado no Zabbix como `velar.backup.b2.check_status` e `velar.backup.b2.check_last_success`, com trigger de falha ou de mais de 8 dias sem verificação. A tela de Backup do Command Center já reserva essa linha e mostra "não coletado" até o item existir.
