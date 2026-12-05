# VELAR — Monitoramento privado independente do PC

**Revisão documental de 05/12/2026.** Após a retirada do Kali do PC, a checagem de 02/12 encontrou o `wazuh-agent` ativo, com conexão `pending` e sem `last_ack`. SEC-06 segue aberto até comprovar entrega ao Manager, indexação e operação independente do PC. [Roadmap](ROADMAP-PTBR.md#pendências-do-escritório)

**Responsável:** Raphael Guterres. **SEC-06.** Inventário de 16/11/2026, 21h57 BRT. Atualização de 23/11/2026.

## Decisão baseada no inventário

O Agent da VPS estava `connected`, com listeners de transporte e cadastro em
loopback. O fluxo para Manager/Indexer continua associado ao laboratório Kali.
Os ensaios anteriores demonstraram ingestão, rotação e latência; não demonstraram
operação com o PC desligado. A central independente continua pendente.

Consultei os recursos da VPS sem modificar serviços:

| Recurso | Amostra observada |
| --- | ---: |
| RAM total | 1.967 MiB |
| RAM disponível | 1.279 MiB |
| Swap | 0 |
| Disco raiz | 48 GiB, aproximadamente 9,2 GiB utilizados |

O [quickstart oficial do Wazuh](https://documentation.wazuh.com/current/quickstart.html),
consultado nesta revisão, recomenda 4 vCPU, 8 GiB de RAM e 50 GB para uma central
com 1–25 agentes e 90 dias de dados indexados. Isso é referência de dimensionamento,
não uma garantia de retenção para o volume real da VELAR. A VPS do site tem cerca
de 2 GiB e já hospeda produção. Decidi não instalar a central completa nesse host.
Não foi contratado ou provisionado recurso pago.

## Retomada da central no Kali

Em 23/11/2026, o túnel SSH privado voltou quando a VM do Kali foi ligada. O Docker ficou indisponível porque o `containerd` encontrou a raiz ext4 em modo somente leitura. O contador de erros do ext4 estava em zero na checagem. A configuração de montagem existente foi reaplicada e o Docker iniciou. Os contêineres existentes do Manager, do Indexer e do Dashboard voltaram a operar.

A VPS registrou confirmação da central às **14h28min55s BRT**, e o Manager reportou o agente da VELAR como ativo. Uma nova autenticação SSH autorizada gerou um evento que foi localizado no Indexer pelo hash da mensagem de origem. A retomada foi comprovada nessa inicialização. A partida automática depois de outro boot do Kali segue por verificar.

## Cotação da segunda VPS

Preços públicos consultados em **23/11/2026**, em reais, para a central Wazuh autogerenciada. A segunda VPS foi adiada na mesma data. As cotações servem de referência para uma retomada.

| Plano | Recursos anunciados | Preço anunciado e condições |
| --- | --- | --- |
| [Meteor Cloud VPS Xeon 8 GB](https://meteorcloud.com.br/vps) | São Paulo, 4 vCPU, 8 GB de RAM e 128 GB NVMe | **R$ 72,44/mês**, mensal sem fidelidade. Incluir o backup próprio da central no orçamento. |
| [Hospede Aqui Cloud 8G](https://hospedeaqui.cloud/contratar/vps) | São Paulo, 8 vCPU, 8 GB de RAM e 160 GB de disco | **R$ 102,90/mês**, mensal sem fidelidade. O provedor anuncia renovação pelo mesmo valor no mesmo ciclo e backup diário no Linux mediante ativação. |
| [Hostinger KVM 4](https://www.hostinger.com/br/servidor-vps) | Opção de região no Brasil, 4 vCPU, 16 GB de RAM e 200 GB NVMe | **R$ 1.439,76 por 24 meses**, equivalente a R$ 59,99/mês. Renovação automática anunciada de **R$ 149,99/mês** por mais 24 meses, total de R$ 3.599,76. |

Antes da seleção, reconfirmar região, preço final, cobrança dos adicionais e procedimento de recuperação. Orçar backup independente da central e verificar sua restauração.

## Arquitetura proposta

```mermaid
flowchart TD
  V["VPS do site: Agent e spool local"] --> N["Transporte privado autenticado"]
  N --> M["Central permanente: Manager"]
  M --> I["Indexer em rede interna"]
  I --> D["Dashboard restrito à VPN"]
  A["Operador autenticado"] --> D
  S["Sonda fora do PC e da central"] --> V
  S --> M
  S --> C["Canal móvel independente"]
  M --> C
```

Para uma retomada, a opção avaliada é uma VPS dedicada à central com Ubuntu 24.04 LTS e os recursos de referência acima. O host terá capacidade, atualizações e backup próprios. Manager, Indexer e Dashboard terão acesso privado. A API administrativa, o Indexer e o
Dashboard não devem publicar portas para a internet. O transporte de eventos deve
ser permitido somente entre os hosts autorizados. A escolha entre rede privada
do provedor e VPN precisa considerar também o acesso do operador pelo celular.

## Plano executável após disponibilizar o host

| Etapa | Ação | Evidência esperada |
| --- | --- | --- |
| 1. Preparar | Inventariar SO, CPU, RAM, disco, NTP e rede privada; registrar versões e hashes | Capacidade e escuta de portas documentadas, sem segredos |
| 2. Implantar | Fixar versões compatíveis, sincronizar relógio, proteger credenciais e certificados e configurar volumes, início automático e backup | Configuração reproduzível e saúde confirmada após reinício do novo host |
| 3. Ensaiar | Ligar um agente de teste independente pela rede privada e gerar um evento benigno | Evento correlacionado na origem, no Manager e no Indexer |
| 4. Migrar | Preservar a configuração anterior e a chave do agente em cofre. Levar as regras e configurações aprovadas para a VELAR e trocar o destino do agente em janela controlada | Agente ativo no destino correto, ACK recente e novo evento indexado |
| 5. Alertar | Configurar a sonda independente e testar envio e recuperação pelo canal móvel | Horário de envio e confirmação de recebimento |
| 6. Verificar independência | Desligar o Kali e o PC após confirmar a central nova. Observar ingestão, sonda e alertas por 24 horas | Eventos e alertas chegam durante o período com o Kali e o PC desligados |
| 7. Recuperar | Ensaiar a indisponibilidade em ambiente de teste e restaurar uma cópia do backup da central | Alerta fora da central durante a falha e restauração verificada |

Antes da troca de destino, registrar a configuração anterior e manter o Kali disponível para rollback. Em caso de falha, restaurar a configuração anterior do agente, confirmar o ACK e verificar a ingestão no Kali. Preservar os dados da central antiga até concluir a janela de observação e a restauração de teste. Usar uma identidade própria para o agente de teste.

## Sinais mínimos e limites operacionais

| Sinal | Regra inicial proposta | Estado nesta rodada |
| --- | --- | --- |
| Heartbeat da sonda | Alerta por `checked_at` vencido, com janela baseada no intervalo real | Validar implantação fora do PC |
| Conectividade do Agent | Perda de ACK ou estado `disconnected` | Retomada validada em 23/11. Operação independente pendente. |
| Pipeline de eventos | Evento sintético periódico e idade do último resultado | Evento novo confirmado no Indexer do Kali em 23/11. Execução contínua pendente. |
| Saúde pública | HTTPS válido, status esperado e conteúdo mínimo | Site e saúde da API em HTTP 200 na revisão de 23/11. O operador confirmou os e-mails DOWN e UP do UptimeRobot no celular no ensaio isolado de 19/11. |
| Indexer | Saúde local/privada, capacidade e idade de ingestão | Não expor credencial de consulta ou porta pública |
| Recursos | Memória/disco/filas e retenção | Definir limiares após medir volume |
| Backup | Idade da última cópia e último restore comprovado | Vincular à SEC-03 |

Esses limiares são propostas operacionais, não SLOs medidos. Um 5xx inicia triagem
de disponibilidade; só passa a incidente de segurança após correlação. O canal
de alerta deve funcionar quando o Indexer falhar e ter política de ruído e
recuperação para evitar alertas repetidos sem contexto.

O Zabbix recebeu métricas e recência do backup. O teste controlado entregou ao tópico ntfy. Faltam a confirmação de problema e recuperação no celular, o restore do banco e da configuração do Zabbix e a partida após reboot. [Pendências do Zabbix](ROADMAP-PTBR.md#próximas-pendências-operacionais)

## Aceite e bloqueio explícito

SEC-06 encerra quando a central e a sonda funcionarem fora do PC, com acesso privado, ingestão e alertas comprovados com Kali e PC desligados e restauração do backup da central testada. A operação foi retomada no Kali em 23/11. A implantação independente foi adiada até se tornar necessária.

Referências internas: [modelo de ameaças](THREAT-MODEL.md),
[runbook de backup](BACKUP-B2.md),
[evidências da Sprint 03](https://github.com/raphaelguterres/velarcyber-website/pull/6).
