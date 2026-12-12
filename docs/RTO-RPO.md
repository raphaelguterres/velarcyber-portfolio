# VELAR · Metas de recuperação (RTO e RPO) da VPS

**Revisão documental de 12/12/2026.** Este documento define quanto tempo a VELAR aceita ficar fora do ar (RTO) e quantos dados aceita perder (RPO) se a VPS de produção for perdida. Ele também descreve como essas metas são medidas. As metas abaixo são **propostas**: o ensaio de reconstrução ainda não foi feito, e os números medidos entram na seção [Resultados](#resultados) depois dele. Faz parte do critério SEC-03 do [painel de pendências](PENDENCIAS-SEGURANCA.md).

## Definições

- **RPO (Recovery Point Objective):** a maior janela de dados que pode se perder. É a distância entre o último backup aproveitável e o momento da perda.
- **RTO (Recovery Time Objective):** o tempo entre a decisão de reconstruir e o serviço respondendo de novo para o público.

## O que existe hoje

| Item | Estado | Evidência |
|---|---|---|
| Backup local diário | Snapshot em `/var/backups/velar/<data>` com o dump do PostgreSQL, o SQLite do formulário, o pacote dos serviços e um manifesto `SHA256SUMS` | [Validação de recuperação](RECOVERY-VALIDATION.md) |
| Cópia externa | Restic 0.16.4 envia o snapshot para o Backblaze B2 todo dia, por volta das 04:10. O Zabbix alerta se o último envio passar de 36 h | [Backup no B2](BACKUP-B2.md) |
| Retenção | 7 últimos, 14 diários, 4 semanais e 3 mensais. A limpeza roda aos domingos | [Backup no B2](BACKUP-B2.md#retention-and-independent-access-verified-on-2026-11-19) |
| Restauração isolada | Em 23/11, o snapshot `8bc5fdf3` foi restaurado a partir do B2 numa máquina isolada: seis hashes SHA-256, PostgreSQL, SQLite, portal, site e API aprovados. Num ensaio local anterior, em 16/11, a restauração dos dois bancos levou 7,3 s | [Restauração isolada](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) |
| Troca de DNS e TLS | Num subdomínio de teste, a troca de origem levou 64,3 s e o rollback, 28,4 s | [DNS e TLS](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste) |
| Reconstrução completa em outra máquina | **Nunca medida.** É o que falta para o RTO | Este documento |

## Metas propostas

| Serviço | RPO | RTO | Justificativa |
|---|---|---|---|
| Site institucional | 24 h | **4 h** | O conteúdo é estático e também está no Git. A perda real de dados é zero, e o limite de tempo é a reconstrução da origem e a troca de DNS. |
| Formulário de contato (API e SQLite) | **24 h** | **4 h** | Um envio feito depois do último backup se perde. Com o volume atual de envios, um dia de perda é aceitável, e o cliente ainda tem o e-mail de contato. |
| Portal do cliente (Next.js e PostgreSQL) | **24 h** | **8 h** | O portal ainda é demonstração e não atende cliente pagante. Ele depende do artefato exato da versão em produção, que hoje só existe na VPS. |
| Monitoramento (Zabbix) | 24 h | **8 h** | O histórico de métricas pode voltar depois; nesse intervalo, o UptimeRobot continua vigiando o site por fora. |

O RPO de 24 h vem do intervalo do backup diário. Para reduzi-lo, o backup do SQLite e do PostgreSQL precisaria rodar mais vezes por dia. Essa troca só vale a pena quando houver cliente cujo serviço dependa desses dados; até lá, o RPO fica em 24 h e o risco está aceito.

## Como medir

O ensaio reconstrói os serviços numa VM descartável no Azure, sem IP público, a partir do B2. O cronômetro começa quando a VM começa a ser criada, como se a VPS tivesse acabado de ser perdida. Os scripts estão em [`infra/recovery-drill/`](../infra/recovery-drill/README.md).

| Fase | Começa | Termina | Script |
|---|---|---|---|
| 1. Máquina nova | Criação da VM | VM ligada e conferida sem IP público | `criar-vm-ensaio.ps1` |
| 2. Ferramentas | Instalação | Docker, Restic e imagens fixadas por digest prontos | `preparar-vm.sh` |
| 3. Acesso | Setup key do NetBird | SSH do operador aberto | `entrar-netbird-ensaio.ps1` |
| 4. Dados | Senhas do B2 e do Restic digitadas | Bancos restaurados e hashes conferidos | `ensaio.sh` |
| 5. Serviços | Bancos restaurados | Portal, site e API respondendo na VM | `ensaio.sh` |
| 6. Público | Troca de DNS | Site respondendo pela Cloudflare | Medido à parte em [DNS e TLS](DNS-TLS-RECOVERY.md) |

**RTO medido** = soma das fases 1 a 5, mais a fase 6 do ensaio de DNS e TLS.

**RPO medido** sai de duas leituras do repositório no B2, feitas pelo `ensaio.sh`:

- a idade do snapshot restaurado no momento do ensaio;
- o maior intervalo entre dois snapshots seguidos nos últimos 14 dias, que é o pior caso real.

A mesma leitura confere se as cópias semanais e mensais da política de retenção existem de fato no B2.

## Limites do ensaio

- **Credenciais.** O operador digita na VM a senha do Restic e a chave de leitura do B2. Os valores não passam pelo chat, pelo Git nem por argumentos de linha de comando.
- **Dados reais.** A VM recebe dados de produção. Ela fica sem IP público, é apagada no fim do ensaio, e o disco é apagado junto com ela.
- **Portal.** O ensaio exige a imagem exata do portal fora da VPS. Enquanto ela não estiver publicada num registro privado com digest, a fase 5 não passa e o RTO do portal fica sem medição.
- **Público.** A VM não recebe tráfego real. A troca de DNS é a do ensaio no subdomínio de teste, e não uma troca em produção.

## Resultados

Ainda não executado. Esta seção recebe a data, o snapshot usado, o tempo de cada fase e o RPO observado.
