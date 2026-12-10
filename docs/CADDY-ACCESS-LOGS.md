# SEC-07 — Logs sanitizados do proxy para o portal privado

**Revisão documental de 05/12/2026.** O aceite de produção do SEC-07 permanece registrado abaixo. O alerta de autenticação SSH do Grafana validado em 03/12 usa eventos de laboratório e pertence a uma trilha separada. [Observabilidade](OBSERVABILITY.md)

Responsável: Raphael Guterres, VELAR. Registro em 16/11/2026 BRT.

## Problema e decisão

No início deste caso, o proxy corrigido respondia ao site público, mas não
produzia o arquivo de acesso permanente consumido pelo painel administrativo. O fluxo de laboratório
já demonstrou que o Caddy pode emitir status e tempo de resposta sem persistir
os campos da requisição. Preparei a mesma separação na VPS, com um diretório
dedicado e uma montagem somente leitura para o portal.

A sanitização cobre **o arquivo de acesso dedicado e suas rotações**. Logs de
runtime e erros internos do Caddy continuam privados no Docker e não são a
fonte dessa tela. Um HTTP 5xx é um sinal para triagem; isoladamente, não prova
ataque ou incidente de segurança.

## Contrato entre os serviços

| Controle | Configuração revisada |
| --- | --- |
| Diretório exclusivo no host | `/var/log/velar-security` |
| Arquivo ativo | `/var/log/velar-security/access.jsonl` |
| Identidade do escritor | Root no Caddy, preservando a identidade atual do proxy |
| Grupo de leitura | `velar-log-readers`, GID `20001` |
| Diretório | root:20001, modo `2750` (SGID) |
| Arquivo ativo | root:20001, modo `0640`; novos arquivos herdam o grupo |
| Arquivos rotacionados | Mesmo proprietário/grupo, sem acesso público ou escrita pelo grupo |
| Portal | Usuário sem root, grupo suplementar 20001, montagem do diretório com `readonly` |
| Variável do portal | `VELAR_ACCESS_LOG_PATH=/var/log/velar-security/access.jsonl` |
| Volume de certificados | Volumes existentes `/data` e `/config` preservados; não montados no portal |
| Docker socket | Não disponibilizado ao portal |

O diretório inteiro é montado no portal para que a abertura de `access.jsonl`
encontre o arquivo novo depois da rotação. Montar apenas o arquivo fixaria o
inode anterior. O endpoint administrativo lê somente a cauda do arquivo ativo,
com limite de registros; não expõe arquivos arbitrários ou logs de runtime.

Cada registro conserva `ts`, `http_status`, `duration` e `size`, além dos campos
básicos `logger`, `level` e `msg` da biblioteca do Caddy. O logger esperado é
`http.log.access.velar_access`. O validador recusa campos desconhecidos ou
mensagem diferente de `handled request`.

O filtro remove o objeto `request` completo, `resp_headers`, `user_id`,
`bytes_read`, `err_id` e `err_trace`. Assim, IP, URI/query, cabeçalhos, cookies e
Authorization não entram nesse arquivo. A tela devolve somente os quatro
campos numéricos/temporais já definidos pelo leitor do portal.

## Rotação e retenção

- Rotação por tamanho em **2 MiB**, com **3 arquivos anteriores** e arquivo ativo.
- Intervalo máximo configurado de **24 horas**, acionado pela próxima escrita.
- Retenção configurada de **72 horas**, com limpeza acionada pela criação de
  novo arquivo; não equivale a exclusão imediata em um período sem requisições.
- Rotacionados comprimidos pelo mecanismo padrão do Caddy. A soma de arquivos
  fica limitada pela política de quantidade/tamanho; o objetivo é aproximadamente
  8 MiB antes de compressão, sem contar metadados e uma eventual escrita limítrofe.

As opções do escritor exigem reinício para valer sobre o mesmo destino. Por isso,
o procedimento recria o proxy de maneira controlada e mantém o anterior para
rollback, em vez de presumir que um reload aplicaria toda a política de arquivo.

## Homologação executada

Ensaio `20261117T021106Z-5a5f8f1f`, concluído em **16/11/2026, 23:11 BRT**:

| Teste | Resultado observado |
| --- | --- |
| Imagem | A mesma imagem corrigida do proxy, ID `sha256:f50128ccc65c87b774a2686f0d8c790cc09cad50b2c50e9e37fe948fe0aa951b` |
| Configuração | Rotas reais adaptadas para listener TLS privado em loopback; certificados copiados para área de root |
| Saúde do site, API e TLS | Conteúdo, certificados e respostas esperadas preservados |
| Privacidade | Marcadores sintéticos em query, caminho, header, Cookie e Authorization ausentes no arquivo ativo e rotacionado |
| Eventos | 9 registros: 5 HTTP 200, 2 HTTP 404 e 2 HTTP 502 |
| Falha 502 | Rota adicionada somente ao listener privado aponta para upstream indisponível; um evento antes e outro depois da rotação |
| Rotação | Intervalo acelerado de 3 segundos; inode do arquivo ativo mudou |
| Leitor autorizado | Imagem real do portal, UID 1000 e grupo 20001: leitura antes e depois da rotação |
| Leitor sem grupo | Acesso negado |
| Escrita pelo leitor | Negada na montagem somente leitura |
| Limpeza | Container temporário, cópias de certificados e logs do ensaio removidos |
| Produção | Proxy e configuração pública permaneceram inalterados |

A configuração de produção conserva o intervalo de 24 horas; o ensaio
acelera somente a rotação e acrescenta a rota sintética 502 à configuração
privada. A rota sintética não existe no Caddyfile de produção preparado.

O ensaio final `20261117T021334Z-e6c5e3d7`, às 23:13 BRT, repetiu esses resultados
com a checagem reforçada das permissões de todos os arquivos rotacionados. Esse
foi o ID selecionado para a aplicação. Os 27 testes de regressão passaram no
Windows e os 23 testes dos helpers passaram no Linux sob usuário sem root.

## Aplicação confirmada em produção

Após revisão, confirmei o gate do commit
`7624e12b8758a5ae6d1752810309a3d862bc0389`: [DevSecOps 44002087880](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44002087880),
checagem do site e testes da ferramenta de deploy passaram. Apliquei o change
ID acima pelo terminal do PC, com recuperação independente armada. O helper
registrou `healthy` e desarmou o timer, sem precisar reverter.

Verificação de **16/11/2026, 23:21 BRT**:

| Controle | Resultado |
| --- | --- |
| Proxy | Mesma imagem corrigida `sha256:f50128ccc65c87b774a2686f0d8c790cc09cad50b2c50e9e37fe948fe0aa951b`, em execução |
| TLS, certificados e conteúdo | Preservados para os dois hostnames |
| Caminho público via Cloudflare | HTTPS 200 |
| Acesso direto à origem pelo PC | HTTPS 403, com certificado validado |
| Arquivo dedicado | JSONL sanitizado, root:20001, modo 0640 |
| Diretório | root:20001, modo 2750 |
| Amostra verificada | 7 eventos: 5 HTTP 200, 1 HTTP 404 e 1 HTTP 403; somente os campos permitidos |
| Leitor da imagem do portal | Leitura com grupo 20001; escrita negada em RO; leitura sem grupo negada |
| Portal existente | HTTP 200; não foi substituído por este procedimento |
| PostgreSQL / Wazuh | `healthy` / `connected` |
| Recuperação | Timer cancelado; container anterior parado e preservado |

O [PR #9](https://github.com/raphaelguterres/velarcyber-website/pull/9) foi integrado
com comparação do SHA revisado, no merge `d50c5c2592a6ccf50872db8c5f97215d5f55fa8a`.
O container anterior permanece como
`velar-proxy-before-logs-20261117t021334z-e6c5e3d7`.

A emissão permanente e a permissão de leitura foram verificadas. A atualização
do portal e a prova HTTP de acesso administrativo ao novo arquivo são uma
etapa coordenada separadamente; este registro não as declara concluídas.

## Procedimento de mudança

O helper [`deploy/caddy_access_logs.py`](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/deploy/caddy_access_logs.py) reutiliza
as funções verificadas de [`caddy_candidate.py`](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/deploy/caddy_candidate.py).
Os dois devem ser instalados juntos em diretório de root, sem escrita para
grupo ou outros usuários. Nenhum token de registry é necessário.

```bash
sudo python3 /usr/local/lib/velar-access-logs/caddy_access_logs.py stage
```

O ensaio grava apenas evidências sanitizadas e um Caddyfile candidato na área
privada `/var/lib/velar-access-logs/`. Não cria grupo nem diretório de logs em
produção. A aplicação exige revisão do resultado e coordenação com o rollout
do portal:

```bash
sudo python3 /usr/local/lib/velar-access-logs/caddy_access_logs.py apply \
  --change-id ID_DO_ENSAIO_REVISADO
```

Antes da troca, o helper recusa drift de container, imagem e configuração. Ele
cria o grupo/diretório dedicado, preserva o Caddyfile original e monta a nova
configuração em `Caddyfile.access-logs`. A imagem permanece a mesma. Os volumes
de certificados não são copiados para o portal nem excluídos.

O procedimento compartilha o lock com a ferramenta de atualização de imagem,
arma recuperação independente pelo systemd em 180 segundos e mantém o container
anterior parado com outro nome. Falhas normais de startup, TLS, conteúdo,
privacidade ou saúde acionam rollback imediatamente. Há uma breve interrupção
enquanto o container é substituído; isto não é uma troca sem downtime.

Após sucesso, confirmar HTTPS público, recusa de acesso direto à origem,
arquivo `0640`, grupo, leitura administrativa e bloqueio para visitante/cliente.
O portal deve ser verificado também depois de um novo registro do proxy.

## Recuperação

```bash
sudo python3 /usr/local/lib/velar-access-logs/caddy_access_logs.py rollback \
  --change-id ID_DO_ENSAIO_REVISADO
```

O rollback confere a identidade do container anterior e a label da mudança
antes de remover o substituto. Volta ao Caddyfile original e confirma saúde.
O diretório de logs permanece privado para investigação; não é apagado
automaticamente. O rollback do portal é coordenado separadamente pelo seu
procedimento de release.

Depois dessa mudança, o helper anterior de atualização de imagem recusará a
nova topologia (novo Caddyfile e quarto mount) até uma revisão explícita.
Esse bloqueio evita recriar o proxy sem preservar os logs. Não contorne a
validação removendo o mount ou alterando os checks sem novo ensaio.

A coleta desse arquivo pelo Wazuh pode ser adicionada posteriormente pelo
coletor `localfile`, após validar permissões e rotação. Esta mudança não altera
a configuração do agente nem torna o Wazuh independente do Kali.

Referência: [Caddy — access logging, filtros e rotação](https://caddyserver.com/docs/caddyfile/directives/log).
