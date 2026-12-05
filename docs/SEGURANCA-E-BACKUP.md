# Por que segurança e backup precisam caminhar juntos

**Revisão documental de 05/12/2026.** Em 05/12, a VELAR verificou a partida automática do Zabbix em um reboot autorizado. O restore isolado de 25/11 e o aceite da reconstrução integral possuem evidências e critérios próprios. [Case Zabbix](CASE-CONTINUIDADE-ZABBIX.md) · [Validação SEC-03](RECOVERY-VALIDATION.md)

Uma aplicação sustenta atendimento, dados e decisões. Uma falha de acesso, configuração ou código pode interromper esse trabalho. Controles preventivos reduzem a chance e o alcance de um incidente; backups recuperáveis reduzem a perda de dados e ajudam a retomar a operação.

## Três perguntas para qualquer aplicação

| Pergunta | Controle | Evidência útil |
| --- | --- | --- |
| O que pode falhar ou ser explorado? | Revisão de acesso, código, dependências, configuração e exposição | Achados priorizados, correções e retestes |
| O que precisa sobreviver à perda do servidor? | Cópias automáticas, criptografadas, externas e com retenção | Snapshot recente, checksums, status do agendamento e alerta de falha |
| Conseguimos voltar a operar? | Restauração periódica em ambiente isolado | Arquivos íntegros, banco importado, aplicação iniciada e fluxo de login testado |

Ter um arquivo de backup não comprova recuperação. É necessário saber onde estão as chaves, se o dump importa, se a aplicação inicia e quais dependências ficam fora da cópia. RPO e RTO só podem ser afirmados após medições e ensaios no escopo correspondente.

## Evidência delimitada da VELAR — 17/11/2026

O backup local automático passou nos checksums e gerou a cópia `20261117T062916Z`. O timer enviou o snapshot `0b8c01a3` ao B2. A leitura integral do repositório e a restauração isolada dessa cópia passaram; os arquivos restaurados coincidiram com a cópia local, e o SQLite passou na verificação de integridade.

O dump PostgreSQL dessa cópia foi importado em um banco descartável. A imagem atual do portal iniciou numa rede interna sem porta publicada. Uma conta sintética validou login, página protegida, recusa de senha incorreta e logout. Os recursos de teste foram removidos; produção permaneceu ativa.

## Recuperação sem depender da VPS - 18/11/2026

Um Ubuntu limpo, com Docker provisionado do zero, restaurou os bancos, o site e a API de leads diretamente do snapshot B2 `c013cfa5`. O portal se conectou ao banco com uma senha recriada para seu papel restrito. Um lead fictício enviado por HTTPS de laboratório foi gravado numa cópia descartável do SQLite. Os 99,8 segundos do ensaio incluem a digitação das credenciais e começam com o guest já provisionado.

Ainda faltam a recuperação das credenciais operacionais de produção e a troca e reversão de DNS/TLS público em outra origem. O dump omite hashes de senha dos papéis. A chave de escrita do B2 pode afetar cópias remotas, pois Object Lock segue desativado.

Veja [registro do ensaio](RECOVERY-VALIDATION.md), [runbook B2](BACKUP-B2.md) e [roadmap PT-BR](ROADMAP-PTBR.md). Não publique dados de clientes, segredos ou o conteúdo dos backups como evidência.
