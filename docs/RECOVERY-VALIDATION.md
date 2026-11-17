# VELAR — Validação de recuperação (SEC-03)

**Responsável:** Raphael Guterres — VELAR  
**Ensaio:** 16/11/2026, 22:00 BRT (`2026-11-17T01:00:04Z`)  
**Estado:** restauração local comprovada; recuperação externa ainda bloqueada.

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

O [validador](../scripts/recovery/validate_local_restore.py) executa em Python 3,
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

## Limites e critérios de encerramento

A idade de 18 h 33 min é a janela de dados observada para a cópia usada. Não é
um RPO garantido. Os 7,331 s medem somente esta restauração pequena, sem teste de
login ou recuperação da VPS inteira; não representam o RTO do serviço.

O backup usa `pg_dumpall --no-role-passwords`. As credenciais dos papéis precisam
ser recuperadas por um processo separado e seguro para a aplicação voltar a se
autenticar. O teste verificou dados e estrutura, sem validar login da aplicação.
O arquivo de configuração/site passou pelo checksum, mas não foi implantado em
uma VPS nova neste ensaio.

Para encerrar SEC-03 ainda é necessário:

- Provisionar/configurar bucket **privado**, chave restrita e senha Restic, com
  cópia independente da senha fora da VPS. Segredos devem entrar pelo editor
  protegido da máquina, nunca por chat, GitHub ou argumentos de comando.
- Executar upload criptografado e recuperar o snapshot **do B2**, para destino
  isolado, conferindo hashes e a integridade dos dois bancos.
- Testar a aplicação com as credenciais restauradas e medir recuperação completa,
  incluindo arquivos, TLS, serviço e configuração.
- Ativar e observar o timer externo somente depois dessas evidências; definir
  retenção e repetir restaurações periodicamente.

Referência operacional: [Backblaze B2 + Restic](BACKUP-B2.md).
