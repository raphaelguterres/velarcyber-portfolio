# VELAR — Validação de recuperação (SEC-03)

**Revisão documental de 05/12/2026.** O ensaio de Object Lock de 02/12 recuperou cinco objetos protegidos por ID de versão no bucket de laboratório. Em 05/12, o MCP confirmou um backup recente com o banco do Zabbix. O SEC-03 segue parcial até o ensaio com o par B2 de longo prazo, o artefato exato do portal e a medição de RTO e RPO em outra origem. [B2](BACKUP-B2.md#object-lock-compatibility) · [Estado de aceite](SECURITY-STATUS.md)

**Responsável:** Raphael Guterres — VELAR  
**Ensaio:** 16/11/2026, 22:00 BRT (`2026-11-17T01:00:04Z`)  
**Estado em 16/11:** restauração local comprovada; recuperação externa ainda bloqueada naquele ensaio. **Atualização em 17/11:** upload B2, restauração externa isolada e primeiro ciclo automático comprovados; login sintético do portal sobre dump restaurado comprovado; reconstrução completa da VPS pendente.

## Decisão como responsável pelo sistema

Confirmei a existência e a integridade da última cópia local antes de executar
qualquer restauração. O preflight mostrou que a configuração do Backblaze B2 e
a senha do repositório Restic ainda não estavam disponíveis. Mantive o timer de
envio externo desabilitado. Um teste local bem-sucedido não cobre a perda da VPS.

Restaurei os dois bancos em recursos temporários separados da aplicação. Não
sobrescrevi volumes de produção, não publiquei portas e não enviei dados para
serviços externos. Registrei somente resultados agregados, sem nomes de usuários,
valores de clientes, conteúdo SQL ou credenciais.

## Evidência observada

| Verificação | Resultado |
| --- | --- |
| Snapshot usado | `20261116T062656Z` |
| SHA-256 do conjunto de arquivos do snapshot | Aprovado |
| Idade do snapshot no início do ensaio | 66.788,456 s, aproximadamente 18 h 33 min |
| Importação PostgreSQL com `ON_ERROR_STOP=1` | Aprovada |
| Tabelas da aplicação | 13 restauradas; 13 declarações `CREATE TABLE` no dump |
| Linhas da aplicação, todos os schemas agregados | 59 restauradas; 59 linhas nos blocos `COPY` do dump |
| SQLite restaurado em cópia temporária | `PRAGMA integrity_check`: `ok`; uma tabela, zero registros |
| Tempo do ensaio de restauração | 7,331 s, incluindo preparação do container e consultas de validação |
| Recursos temporários | Container, tmpfs, senha efêmera e cópia SQLite removidos |
| PostgreSQL de produção após o teste | `healthy` |
| Site institucional após o teste | HTTP `200` |
| Timer do backup local após o teste | Ativo |
| B2 / Restic externo | Configuração ausente, senha ausente, timer desabilitado |

Usei a imagem PostgreSQL já existente na VPS, identificada pelo ID imutável local
`sha256:ff87138949ad9a46f32ff23bd6852b52ce024a13dffe9b4087be98292cdd3b4f`.
Esse ID identifica o conteúdo local; não é apresentado como digest de registry.
O ensaio não fez download de uma imagem nova.

## Isolamento e método reproduzível

O [validador](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/scripts/recovery/validate_local_restore.py) executa em Python 3,
com privilégios para ler o backup e criar um container descartável. Ele:

1. Aceita apenas snapshot com data, diretamente sob `/var/backups/velar`;
   recusa referências mutáveis de imagem e caminhos inesperados no manifesto.
2. Confere os hashes do snapshot e abre uma cópia temporária do SQLite em modo
   somente leitura para verificar integridade e contagens.
3. Cria PostgreSQL sem rede (`--network=none`), sem publicação de portas, usuário
   `999:999`, raiz somente leitura, todas as capabilities removidas e
   `no-new-privileges`. Dados ficam em tmpfs, com limite de 256 MiB de memória,
   0,5 CPU e 96 PIDs.
4. Aguarda o servidor definitivo, importa o dump com erros SQL fatais e compara
   contagens de tabelas e linhas em todos os schemas da aplicação. O banco vivo
   não é consultado para obter valores de clientes.
5. Remove os recursos que criou e emite JSON agregado. Saídas SQL e erros brutos
   das ferramentas são suprimidos para evitar vazamento de dados no relatório.

Exemplo na VPS, após copiar somente o script revisado:

```bash
sudo python3 validate_local_restore.py \
  --snapshot /var/backups/velar/20261116T062656Z \
  --image sha256:ff87138949ad9a46f32ff23bd6852b52ce024a13dffe9b4087be98292cdd3b4f
```

Na primeira execução, o teste de prontidão coincidiu com o servidor temporário
de inicialização do PostgreSQL. Ajustei a espera para confirmar o processo
definitivo. A validação também passou a abranger os schemas da aplicação além
de `public`. Repeti o ensaio completo com comparação do total de linhas do dump;
o resultado final está registrado na tabela acima.

## Atualização: ensaio externo B2 em 17/11/2026 (BRT)

O bloqueio B2 descrito acima era o estado do ensaio local de 16/11 e foi
resolvido na madrugada de 17/11. O bucket privado foi criado com chave
restrita, o repositório Restic inicializado e o upload manual do snapshot
`20261116T062656Z` concluído (`B2_UPLOAD_OK`; ID `bb6ad767`). A senha Restic
foi guardada fora da VPS pelo responsável; nenhum segredo está neste registro.

`restic check --read-data` leu 14/14 packs sem erros. O restore do B2 para
pasta isolada trouxe 11 arquivos/diretórios (218,428 MiB) e a comparação
recursiva com o snapshot local retornou `RESTORE_MATCH_OK`. O manifesto SHA-256,
o tar, `PRAGMA integrity_check` do SQLite, a integridade gzip do dump SQL e a
importação PostgreSQL 17 em container temporário sem rede com
`ON_ERROR_STOP=1` passaram. O teste não importou dados no banco vivo.

O preflight passou a comparar a pasta local mais recente com os caminhos de
snapshots remotos e mostrou `remote_upload=latest_snapshot_verified`. O timer
diário foi ativado para cerca de 04:16 BRT após o backup local de 03:29;
a primeira execução automática ainda não havia ocorrido no momento daquele ensaio.
A política Restic (7 últimos, 14 diários, 4 semanais, 3 mensais; agrupamento
por host e tags) passou em dry-run e num primeiro serviço manual, seguido de
`restic check` sem erros. O timer de retenção semanal está ativo para domingo
às 06:00 BRT. O bucket foi configurado para manter versões anteriores de
objetos por 30 dias; Object Lock está desativado.

## Primeiro ciclo automático local → B2 — 17/11/2026

Os logs fornecidos pelo operador mostram `velar-backup-local.service` iniciado
às 03:29:16 BRT e concluído às 03:29:32. O backup
`20261117T062916Z` (~219M) passou nos seis checksums registrados. O serviço de
envio iniciou às 04:16:16, salvou o snapshot remoto `0b8c01a3` para essa pasta
às 04:16:34 e registrou `B2_UPLOAD_OK` antes de terminar às 04:16:37.
O preflight posterior retornou `latest_backup=20261117T062916Z`,
`checksum_integrity=ok` e `remote_upload=latest_snapshot_verified`.
Este ciclo comprova execução agendada e presença do snapshot correspondente.
Depois, uma segunda verificação no PC autorizado executou `restic check --read-data`
com saída reduzida e restaurou `0b8c01a3` em `/var/tmp` isolado. O processo
terminou com exit code 0: 11 arquivos/diretórios (218,435 MiB), `diff -qr`
com a cópia local sem diferenças, manifesto SHA-256 válido, `gzip -t` do dump
e `PRAGMA integrity_check=ok` do SQLite. O diretório temporário foi removido
pelo trap. Esse segundo ensaio não importou o dump PostgreSQL nem iniciou o
portal; a importação isolada documentada acima foi do snapshot anterior.

## Ensaio funcional isolado — 17/11/2026

O dump `postgres-all.sql.gz` do ciclo automático `20261117T062916Z` foi
importado com `ON_ERROR_STOP=1` em PostgreSQL 17 descartável. Uma conta e
credenciais **sintéticas** foram criadas somente nesse banco restaurado. A
imagem atual do portal iniciou em rede Docker `--internal`, sem portas
publicadas, com raiz somente leitura, tmpfs, capabilities removidas e limites
de memória/PIDs. Os dois containers usaram nomes exclusivos e não tocaram na
rede, banco ou volumes da produção.

A partir do próprio container, o teste HTTP confirmou redirecionamento de
visitante, login (204), página protegida (200) com o cliente sintético, recusa
de senha errada (401), logout (204) e sessão revogada. A segunda execução
terminou com `FUNCTIONAL_RESTORE_LOGIN_OK` e exit code 0. A primeira havia
passado nas mesmas asserções, mas o invocador PowerShell acrescentou um
caractere ao delimitador final e retornou exit code 1; foi corrigido e
reexecutado. Containers, rede e diretório temporário foram removidos; portal
e PostgreSQL de produção permaneceram ativos, com o banco healthy.

O dump usado é o backup local cujos bytes foram comparados à restauração B2
do mesmo snapshot `0b8c01a3`. O ensaio usa novas credenciais sintéticas,
portanto não comprova recuperação das senhas reais dos papéis nem reconstrução
de uma VPS, DNS, TLS e serviços auxiliares. Nenhum dado do banco ou segredo
foi incluído neste registro.

## Limites e critérios de encerramento

### Recuperação de bancos diretamente do B2 em 18/11/2026

O backup `20261118T062216Z` concluiu às 03:22:32 BRT. O envio marcou `B2_UPLOAD_OK` às 04:13:00 BRT com o snapshot `c013cfa5`. A consulta de metadados a partir da VPS confirmou que o snapshot contém o dump PostgreSQL, a base SQLite e o manifesto SHA-256. O preflight encontrou o snapshot correspondente e aprovou os checksums locais.

No Windows, o [validador de recuperação direta](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/scripts/recovery/validate_b2_workstation_restore.py) foi ensaiado com um repositório Restic local, dados sintéticos e as migrações do portal. A extração trouxe somente os três arquivos selecionados, conferiu os hashes e rejeitou um dump alterado. O portal retornou HTTP 200 e redirecionou visitante sem sessão, com PostgreSQL restaurado, SQLite íntegro e zero portas publicadas. Os recursos temporários do ensaio foram removidos.

Na primeira tentativa com o diagnóstico, a consulta ao B2 recebeu HTTP 401 antes da etapa de senha Restic. Com um novo par de leitura, o ensaio do snapshot real `c013cfa5` terminou em **18/11/2026 às 20:31:23 BRT**, com `B2_DATABASE_RESTORE_OK`, `OFFHOST_RESTORE_OK` e código `0`. O PC obteve o dump PostgreSQL, o banco SQLite e o manifesto diretamente do B2. O validador conferiu SHA-256 e integridade, importou o dump no PostgreSQL temporário e confirmou HTTP 200 e redirecionamento de visitante sem sessão no portal isolado. A checagem após o teste encontrou zero containers, redes Docker e diretórios temporários do ensaio.

O ensaio confirmou acesso ao snapshot e restauração dos dois bancos sem depender da VPS. [Procedimento do ensaio direto](BACKUP-B2.md#database-recovery-drill-directly-from-b2-on-windows)

### Reconstrução isolada do site e leads em 18/11/2026

O ensaio ampliado do mesmo snapshot `c013cfa5` terminou às **20:44:17 BRT** e retornou código `0` com `B2_DATABASE_RESTORE_OK`, `B2_PUBLIC_COMPONENTS_RESTORE_OK`, `OFFHOST_RESTORE_OK` e `SITE_RESTORE_OK`. O validador transmitiu o arquivo `files.tar.gz` do B2, conferiu SHA-256 e extraiu o site e o código da API de leads. As credenciais e chaves privadas do arquivo ficaram fora do diretório temporário.

O cliente verificou o nome `velar-recovery.test` e a cadeia do certificado de laboratório do Caddy. O Nginx serviu o índice com SHA-256 igual ao do site extraído. A API de leads retornou HTTP 200 no health e gravou um envio fictício via HTTPS na cópia descartável do SQLite. Na sequência da validação dos bancos, o portal também retornou HTTP 200 e redirecionou visitante sem sessão. Nenhum serviço do ensaio publicou porta no host. A checagem final confirmou zero containers, redes Docker e diretórios temporários do ensaio.

O ensaio acima usou imagens já presentes no PC, credenciais sintéticas do portal e uma autoridade certificadora de laboratório. O provisionamento em Ubuntu limpo está registrado abaixo. [Procedimento do site](BACKUP-B2.md#website-lead-service-and-local-https)

### Provisionamento e teste sintético no Ubuntu limpo

Importei a imagem Ubuntu 24.04.5 LTS após conferir o SHA-256 publicado. O Docker instalado no guest `velar-recovery-lab` retornou versão 29.1.3, diretório `/var/lib/velar-recovery-docker` e zero imagens antes do provisionamento. Carreguei o portal a partir do arquivo da release com SHA-256 e revisão conferidos e baixei PostgreSQL, Nginx, Caddy e Python pelas referências fixas. O guest usa Restic 0.16.4.

O teste com dados sintéticos e as onze migrações do portal passou com `CLEAN_LINUX_SYNTHETIC_RESTORE_OK`. O PostgreSQL restaurado aceitou a senha recriada para `velar_auth` via SCRAM e rejeitou senha incorreta. O portal respondeu HTTP 200 e redirecionou o visitante sem sessão. O site respondeu por HTTPS de laboratório e a API persistiu um lead fictício. [Procedimento do guest](BACKUP-B2.md#clean-ubuntu-wsl-rehearsal)

Na primeira execução com `c013cfa5` no guest, o ensaio terminou às 21:35:14 BRT com falha na checagem HTTPS. A cópia do SQLite no backup tem modo `0600`. Reproduzi a recusa de leitura desse modo com o UID Linux do serviço. O validador passou a entregar uma cópia descartável legível somente por esse UID, montada como somente leitura no container. A API copia esses bytes para tmpfs antes de iniciar. Um novo teste completo com SQLite de modo `0600` passou e confirmou que o arquivo restaurado manteve seu modo original.

Na repetição com o snapshot real `c013cfa5`, o guest concluiu às **21:39:09 BRT de 18/11**, com código `0`, `OFFHOST_RESTORE_OK` e `SITE_RESTORE_OK`. O resultado cobre a validação SHA-256 do snapshot, a importação de PostgreSQL, integridade do SQLite, senha recriada para `velar_auth` via SCRAM, rejeição de senha incorreta, portal HTTP 200, site por HTTPS de laboratório e lead fictício gravado em tmpfs. A checagem posterior encontrou zero containers, redes e diretórios temporários do ensaio. A execução durou 99,8 segundos incluindo a entrada das credenciais de backup. Esse tempo mede o ensaio com o guest já provisionado. Ainda faltam uma origem pública separada, a recuperação de credenciais operacionais de produção e a validação da troca e reversão de DNS/TLS público.

### Ensaio de troca e reversão de DNS/TLS em laboratório

Em 18/11, dois servidores sintéticos no mesmo guest responderam para um único hostname de teste. A troca do registro DNS levou à origem de recuperação por TLS validado. Uma falha HTTP 503 na saúde acionou a reversão e a origem inicial voltou a responder HTTP 200. O ensaio descartou os processos e a CA temporária. [Evidência, script e critérios para a origem pública](DNS-TLS-RECOVERY.md)

### Restauração isolada do B2 em 23/11/2026

O Ubuntu WSL dedicado, em outro host, abriu o Restic diretamente no B2. O Backblaze aceitou o par fornecido para o ensaio. O validador verificou acesso de somente leitura ao bucket de backup e ao prefixo `velar-production/`. A restauração usou `--no-lock` e confirmou o vínculo entre o snapshot `8bc5fdf3` e a cópia `20261123T062703Z`. A validação do par de longo prazo que recebeu HTTP 401 segue pendente.

| Verificação | Evidência |
| --- | --- |
| Integridade | Os SHA-256 do dump PostgreSQL, da base SQLite, do arquivo de serviços e dos três arquivos adicionais corresponderam ao manifesto. O teste verificou o arquivo de serviços completo em fluxo e preparou 37 arquivos permitidos para executar o site e a API. |
| PostgreSQL e portal | A importação em PostgreSQL 17 validou 12 tabelas. O papel restrito do portal autenticou por SCRAM com a senha de laboratório e rejeitou senha incorreta. A página do portal respondeu HTTP 200 e a rota protegida redirecionou o visitante sem sessão. |
| SQLite | `PRAGMA integrity_check` retornou `ok` na base restaurada. |
| Site e leads | O site serviu o índice restaurado com o hash esperado por HTTPS com cadeia e hostname verificados. A saúde da API respondeu HTTP 200 e um lead fictício foi gravado na cópia descartável do SQLite. |
| Recursos e tempo | A rodada terminou com código 0 após 71,03 s desde a consulta ao snapshot, no Ubuntu já provisionado. A checagem confirmou zero contêineres, redes e diretórios temporários do ensaio. |

A cópia de trabalho do laboratório precisava de `infra/nginx.conf.example` e de ajustar a leitura dos arquivos montados pelo Nginx, Caddy e API, que rodam como UID 101. Com a máscara `077` do terminal, um teste fictício reproduziu a saída do Caddy e o erro Docker 125 na criação da API. O ajuste local preservou a pasta externa do snapshot restrita ao root e liberou somente os caminhos montados para o UID do contêiner. O teste fictício passou com a mesma máscara. A reconstrução da VPS segue pendente com artefato exato, credenciais operacionais e medição ponta a ponta.

### Ensaio em outro host: PC autorizado - 17/11/2026

Os arquivos `postgres-all.sql.gz` e `leads.sqlite3` do snapshot `20261117T062916Z` foram copiados da VPS ao PC autorizado. Os SHA-256 no PC corresponderam aos arquivos de origem; o mesmo snapshot já havia sido comparado byte a byte com a restauração B2. No Docker Desktop do PC, o [validador reproduzível](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/scripts/recovery/validate_workstation_restore.py) iniciou PostgreSQL 17 em tmpfs, importou o dump com `ON_ERROR_STOP=1`, iniciou a imagem local `velar-portal:release-56238b6` com credenciais sintéticas e rede Docker interna, e conferiu HTTP 200 da página de login e redirecionamento do visitante sem sessão. O SQLite passou `PRAGMA integrity_check=ok`. A saída final foi `OFFHOST_RESTORE_OK tables=12 sqlite_tables=2 sqlite_integrity=ok portal_http=200 guest_redirect=ok host_ports=0`; a contagem SQLite inclui objetos internos e não representa registros de clientes. Nenhuma porta foi publicada no host, e containers, rede e segredo sintético foram removidos pelo validador. A execução reproduzida pela versão registrada do script terminou com exit code 0 em 6,08 s. Esse intervalo mede apenas o ensaio parcial e não é RTO.

A primeira tentativa do validador falhou porque o bootstrap PostgreSQL usou `postgres`, papel também presente no dump. O bootstrap foi isolado com papel e banco próprios; a importação foi repetida e passou sem ignorar erros SQL. Esse teste demonstra que o banco e o portal podem iniciar em outra máquina a partir da cópia, mas ainda dependeu da VPS para transferir os arquivos. Não testou acesso independente ao B2/senha Restic após perda da VPS, login com credenciais operacionais, serviço de leads, certificados, DNS/TLS ou tráfego real. A reconstrução completa continua aberta.

Para repetir no Windows com Docker Desktop (`desktop-linux`), coloque apenas os dois arquivos citados em diretório temporário privado, confira SHA-256 com o manifesto de origem e execute `python scripts/recovery/validate_workstation_restore.py --backup-dir CAMINHO_PRIVADO`. O programa recusa outros contextos Docker, não publica portas, não imprime o dump e remove os recursos que criar. Remova as cópias locais dos bancos depois de registrar o resultado.

A idade de 18 h 33 min é a janela de dados observada para a cópia usada. Não é
um RPO garantido. Os 7,331 s medem somente esta restauração pequena, sem teste de
login ou recuperação da VPS inteira; não representam o RTO do serviço.

O backup usa `pg_dumpall --no-role-passwords`. O ensaio funcional posterior
validou login com credenciais sintéticas, mas as credenciais operacionais dos
papéis ainda precisam ser recuperadas por um processo separado e seguro.
O arquivo de configuração/site passou pelo checksum, mas não foi implantado em
uma VPS nova neste ensaio.

Para encerrar SEC-03 ainda é necessário:

- Validar o par B2 de recuperação de longo prazo e disponibilizar o artefato
  exato do portal fora da VPS.
- Recuperar credenciais operacionais por processo seguro, reconstruir os serviços
  em outra origem e medir o tempo e a perda de dados ponta a ponta. O
  [ensaio público de DNS/TLS](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste) comprovou a troca e o rollback de homologação.
- Repetir periodicamente a restauração isolada e monitorar falhas dos timers.
  A chave de escrita ainda pode apagar backups, pois Object Lock está desativado.

Referência operacional: [Backblaze B2 + Restic](BACKUP-B2.md).
