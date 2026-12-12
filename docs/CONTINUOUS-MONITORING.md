# VELAR — Monitoramento privado independente do PC

**Decisão em 11/12/2026.** O Wazuh é o responsável ao vivo pelos eventos de segurança e detecções da VPS. O Microsoft Sentinel fica restrito ao laboratório. [Registro do laboratório Sentinel](SENTINEL-PRODUCAO.md)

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

## Central temporária no Azure para o aceite do SEC-06

**Plano de 11/12/2026.** A central permanente fica adiada por custo e a VPS do site não comporta Manager, Indexer e Dashboard. Para comprovar o critério do SEC-06 sem depender do PC, a central sobe por tempo limitado em uma VM do Azure for Students, é testada e depois desligada. A operação contínua 24×7 fica registrada como [risco aceito](PENDENCIAS-SEGURANCA.md#risco-aceito-do-sec-06). A central foi criada no mesmo dia. O andamento está em [execução em 11/12](#execução-em-11122026).

**Desenho**

- **Host:** uma VM Ubuntu 24.04 LTS com 4 vCPU, 8 GiB de RAM e disco de 64 GB, na mesma assinatura do laboratório e em um grupo de recursos próprio (`rg-velar-wazuh-sec06`), separado do `rg-velar-sentinel-lab`. A instalação all-in-one segue o [quickstart do Wazuh](https://documentation.wazuh.com/current/quickstart.html), com versão fixada e compatível com o agente da VPS.
- **Rede:** sem IP público de entrada. O grupo de segurança nega todo tráfego de entrada vindo da internet. A VM entra no NetBird como peer próprio, e o agente da VPS e o operador chegam à central só por esse caminho. Portas 1514 e 1515 liberadas apenas para o peer da VPS e 443 do Dashboard apenas para o operador.
- **Agente da VPS:** antes da troca, salvar o `ossec.conf` atual e a chave do agente no cofre. Apontar o Manager para o endereço NetBird da central e cadastrar o agente com identidade nova.
- **Sonda independente:** o Zabbix da VPS lê o estado do agente (`/var/ossec/var/run/wazuh-agentd.state`) e alerta pelo ntfy quando o estado sai de `connected` ou o `last_ack` fica velho. A sonda fica fora do PC e da central.

**Custo**

Antes de criar a VM, conferir o saldo do crédito do Azure for Students, o preço por hora do tamanho escolhido na região de destino na [calculadora do Azure](https://azure.microsoft.com/pt-br/pricing/calculator/) e o custo do disco. Registrar o valor aprovado para a janela. Criar um orçamento com alerta no grupo de recursos. Fora das etapas de teste, a VM fica desalocada. O disco continua cobrado enquanto existir. [Orçamentos do Azure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)

**Execução**

| Etapa | Ação | Evidência para o aceite |
| --- | --- | --- |
| 1. Aprovar | Confirmar saldo, preço por hora, duração máxima da janela e orçamento | Valor aprovado e data de início registrados |
| 2. Implantar | Criar a VM sem IP público, instalar o Wazuh all-in-one, ingressar no NetBird e guardar as credenciais iniciais no cofre | Versões, hashes, portas em escuta e saúde do Manager, do Indexer e do Dashboard |
| 3. Conectar | Trocar o destino do agente da VPS em janela controlada | Agente `active` no Manager e `last_ack` recente na VPS |
| 4. Ingerir | Gerar uma autenticação SSH autorizada pelo NetBird | Mesmo evento na VPS, no Manager e no Indexer, com a latência medida |
| 5. Alertar | Parar o agente de propósito e depois religar | Alerta da sonda no celular durante a parada e recuperação registrada |
| 6. Independência | Desligar o PC e manter a central por 24 horas | Eventos indexados e ausência de alertas falsos durante o período |
| 7. Recuperar | Fazer backup da configuração da central (regras, decoders, `ossec.conf`, certificados e chaves de agentes) fora da VM. Recriar a central em outra VM a partir dessa cópia | Agente reconectado sem novo cadastro e um evento novo indexado na central restaurada |
| 8. Encerrar | Exportar as evidências, guardar a configuração no cofre, apagar o grupo de recursos e devolver o agente ao estado anterior | Grupo de recursos removido, custo final registrado e alerta da sonda ajustado ao estado `pending` conhecido |

### Execução em 11/12/2026

Horários em UTC. Brasília é UTC−3. Scripts em [`infra/wazuh/sec06-azure/`](../infra/wazuh/sec06-azure/).

| Etapa | Estado | Registro |
| --- | --- | --- |
| 1. Aprovar | Feito | Assinatura Azure for Students. Orçamento `velar-sec06-teto` de US$ 15 no grupo `rg-velar-wazuh-sec06`. Brazil South recusou B4als_v2, B4as_v2, B4ls_v2 e F4s_v2 por falta de capacidade (`SkuNotAvailable`). A VM foi para Chile Central, permitida pela política da assinatura e mais barata, em `Standard_B4ls_v2` (4 vCPU, 8 GiB), cerca de R$ 1,21 por hora. |
| 2. Implantar | Feito | `vm-velar-wazuh-sec06` sem IP público, só com IP privado na VNet dedicada, NSG sem regra de entrada da internet. Wazuh all-in-one 4.14.11 com Manager, Indexer e Dashboard ativos. Credenciais iniciais só na VM. NetBird 0.85.0 com IP da rede privada NetBird |
| 2a. ACL privada | Feito | Grupo NetBird `wazuh-central` só com a VM. Política "VELAR Wazuh painel": `velar-admin` → central, TCP 443, um sentido. Política "VELAR Wazuh agente": `velar-vps` → central, TCP 1514 e 1515, um sentido. Do PC do operador, 443 abriu e 1514 e 22 ficaram fechadas. A política Default segue desativada. |
| 3. Conectar | Feito | `ossec.conf` e `client.keys` salvos em `/root/sec06-backup` (600). Agente da VPS 4.14.9 apontado para o IP NetBird da central, porque o DNS do NetBird não resolve na VPS. Às 22:27:02 o `authd` cadastrou `velar-vps-ssh` como ID 001, `Active`. A VPS registrou `connected`. |
| 4. Ingerir | Feito | Login SSH com usuário inexistente na VPS às 22:28:50. A central indexou um único alerta, regra 5710 nível 5 ("Attempt to login using a non-existent user"), às 22:28:51.684, com latência de cerca de 1,7 s. |
| 5. Alertar | Feito (até o ntfy) | A sonda roda na VPS: um timer de root lê `wazuh-agentd.state` e o serviço a cada minuto, e o Zabbix Agent 2 lê o snapshot. No Zabbix foram criados o item `velar.wazuh.snapshot`, três itens dependentes, o gatilho "Agente Wazuh da VPS sem conexao com a central" (alta) e a ação "VELAR agente Wazuh via ntfy". Agente parado às 22:47:53: o problema abriu às 22:48:32 e o ntfy aceitou o "QUEDA" às 22:48:35, 42 s depois da parada. Agente religado às 22:50:58: a recuperação fechou às 22:52:32 e o "RECUPERADO" saiu às 22:52:35, 97 s depois. Os dois envios constam como entregues na primeira tentativa no registro de alertas do Zabbix. A leitura do tópico exige login e não foi usada como evidência. O ntfy escuta só em `127.0.0.1` na VPS, então a entrega no celular virou tarefa separada. |
| 5a. Ajuste do gatilho | Feito em 12/12 | Em 12/12 o agente perdeu a conexão três vezes, por 20 a 40 s, com `Transport endpoint is not connected` no caminho do NetBird (03:41, 06:44 e 17:06 UTC). Cada queda gerou um par QUEDA e RECUPERADO. O gatilho passou a exigir nenhuma leitura `connected` em 3 min (`count(...,3m,"eq","connected")=0`). Serviço parado continua alertando na hora. A causa das oscilações do NetBird segue em aberto. [Script da sonda](../infra/wazuh/sec06-azure/zabbix-sonda-wazuh.py) |
| 6 a 8 | Pendente | 24 horas com o PC desligado, recriação da central a partir do backup e encerramento. A cota de 6 vCPU da assinatura obriga a apagar a primeira VM antes de criar a segunda. |

**Pendência menor.** O agente da VPS ainda lê `/var/log/wazuh-lab/events.log`, que não existe mais. O `logcollector` registra o erro sem efeito na conexão.

**Reversão.** Em qualquer etapa, restaurar o `ossec.conf` salvo na VPS e apagar o grupo de recursos. O site e o portal não dependem da central, então a reversão não exige janela de manutenção.

**Limite do aceite.** O resultado comprova que a coleta, os alertas e a recuperação funcionam fora do PC. Não comprova operação 24×7. Depois do encerramento, a VPS volta a ter só o agente local e as defesas listadas no risco aceito.

## Aceite e bloqueio explícito

SEC-06 encerra quando a central e a sonda funcionarem fora do PC, com acesso privado, ingestão e alertas comprovados com Kali e PC desligados e restauração do backup da central testada. A operação foi retomada no Kali em 23/11. A partir de 11/12, o caminho do aceite é a [central temporária no Azure](#central-temporária-no-azure-para-o-aceite-do-sec-06). A operação contínua 24×7 fica como risco aceito até um gatilho de revisão.

Referências internas: [modelo de ameaças](THREAT-MODEL.md),
[runbook de backup](BACKUP-B2.md),
[evidências da Sprint 03](https://github.com/raphaelguterres/velarcyber-website/pull/6).
