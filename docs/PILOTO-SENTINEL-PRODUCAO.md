# Microsoft Sentinel · Plano do piloto de produção

**Decisão em 11/12/2026.** O Microsoft Sentinel fica restrito ao laboratório educacional (`law-velar-sentinel-lab`, Azure for Students) e não assume a detecção de segurança em produção. O Wazuh é o responsável ao vivo pelos eventos de segurança e detecções da VPS. O Zabbix segue com disponibilidade, saúde da VPS e backups. A central Wazuh independente do PC continua em aberto no SEC-06. O plano abaixo fica arquivado como referência caso a decisão seja revista. [Plano da central Wazuh](CONTINUOUS-MONITORING.md) Em 11/12 às 17h04 de Brasília, o `velar-sentinel-vps.timer` foi desabilitado e parado na VPS. A checagem seguinte retornou `disabled` e `inactive` para o timer, e `active` para `docker`, `fail2ban` e `wazuh-agent`. [Registro do desligamento](SENTINEL-PRODUCAO.md)

**Decisão em 08/12/2026.** O piloto está planejado e o envio fica condicionado à confirmação de uma assinatura comercial autorizada da VELAR, do workspace dedicado e do custo efetivo. A consulta somente leitura encontrou um diretório, uma assinatura habilitada (`Azure for Students`) e um workspace de Log Analytics (`law-velar-sentinel-lab`, Brazil South). Esse workspace está reservado ao laboratório educacional. A conta consultada não mostrou uma assinatura comercial nem um workspace de produção aprovado. Nenhum recurso de produção foi criado e nenhum log da VPS foi enviado. [Oferta Azure for Students](https://azure.microsoft.com/en-us/free/students/) · [Evidência da rajada no laboratório](SESSAO-2026-12-08.md#rajada-sintética-persistida-no-sentinel)

## A VELAR e os sites sob sua operação

A VELAR é a operadora da infraestrutura e da segurança dos sites que administra. Seu site institucional também é um serviço público, com domínio e configuração próprios. O Fábrica Gamer mantém sua identidade e seu domínio oficial, dentro da operação que a VELAR administra.

```mermaid
flowchart TD
    E["Proteção de borda por domínio · HTTPS e controles da borda configurada"]
    A["Administração privada · NetBird e firewall da VPS"]
    M["Monitoramento · Zabbix e Wazuh"]
    E --> V["VELAR · Gestão da infraestrutura, acessos, deploy e incidentes"]
    A --> V
    M --> V
    V --> I["Site institucional · velarcyber.com"]
    V --> F["Site administrado · fabricagamer.shop"]
    V --> O["Outros sites administrados pela VELAR"]
```

O Caddy encaminha cada domínio a seu serviço na VPS. Cada site deve ter seu próprio escopo de publicação, backup e acesso. O Zabbix acompanha a disponibilidade por serviço. O Wazuh cobre os eventos de segurança da VPS compartilhada. O Sentinel permanece no laboratório. Dados dos visitantes, conversas comerciais e conteúdo dos sites ficam fora desse fluxo. O desenho representa a responsabilidade operacional. A titularidade de cada domínio e os direitos sobre o conteúdo seguem o registro e o contrato correspondente.

## Assinatura comercial da VELAR

- **Direto com a Microsoft.** Use uma conta corporativa que a VELAR controle, selecione Brasil no cadastro de cobrança e confira razão social, documento fiscal solicitado, endereço e forma de pagamento antes de confirmar. Escolha pagamento conforme o uso, sem compromisso de consumo para este piloto. Se a VELAR já tiver um Contrato de Cliente da Microsoft, o responsável pelo faturamento pode criar uma assinatura vinculada ao perfil e à seção de fatura apropriados no portal. [Opções de aquisição do Azure](https://azure.microsoft.com/pt-br/pricing/purchase-options/) · [Criar assinatura no Contrato de Cliente da Microsoft](https://learn.microsoft.com/pt-br/azure/cost-management-billing/manage/create-subscription)
- **Por parceiro CSP.** Se a VELAR preferir faturamento pelo parceiro, peça uma cotação escrita para Azure por consumo em Brazil South. Confirme moeda, impostos, prazo, valor mínimo mensal, eventuais taxas e se a VELAR mantém controle do tenant e do workspace. [Plano Azure via parceiro](https://learn.microsoft.com/pt-br/partner-center/purchase-azure-plan)

Antes de aceitar o contrato ou registrar a forma de pagamento, confira o preço efetivo e autorize o custo do piloto. O ambiente educacional continua dedicado ao laboratório. O caminho direto ou via parceiro permite confirmar as condições com a entidade responsável pela cobrança.

## Preparação técnica e trava de envio

O [pacote do piloto](../infra/grafana-telemetry-pilot/siem) contém o sanitizador, o exportador, o esquema da tabela Analytics, o [modelo da DCR dedicada da VPS](../infra/grafana-telemetry-pilot/siem/sentinel-dcr-vps-pilot.template.json) e as consultas agendadas. A DCR proposta aceita apenas o fluxo `vps-pilot` e IDs opacos no formato `j1_`. O renderizador cria regras desativadas, sem geração de incidentes, para a rajada e a perda de heartbeat. Depois da confirmação da conta e do custo, preencha o modelo da DCR com a região e o workspace comerciais e valide as regras com dados sintéticos no destino aprovado.

```sh
python3 infra/grafana-telemetry-pilot/siem/render_sentinel_scheduled_rule.py --rule burst --environment vps-pilot
python3 infra/grafana-telemetry-pilot/siem/render_sentinel_scheduled_rule.py --rule collector-gap --environment vps-pilot
python3 -B -m unittest discover -s infra/grafana-telemetry-pilot/siem
```

A publicação do pacote no GitHub deixa o exportador disponível para o piloto. A coleta comercial depende do aceite neste roteiro. [Evidência do piloto educacional na VPS](SENTINEL-PRODUCAO.md#coleta-contínua-da-vps) Após a aprovação, o operador cria um arquivo local de autorização protegido, fora do Git, com apenas os quatro campos abaixo. Os valores mostrados são marcadores inválidos para impedir o uso acidental.

```json
{
  "endpoint": "<endpoint HTTPS da DCR autorizada>",
  "rule_id": "<ID imutável da DCR autorizada>",
  "starts_at": "<início UTC após aprovação de custo>",
  "ends_at": "<fim UTC, até 14 dias depois>"
}
```

Passe o arquivo ao exportador com `--pilot-approval-file`, juntamente com `--environment vps-pilot --stable-event-id --daily-event-limit 2000`, o endpoint, o ID, o token temporário e as demais opções indicadas em `--help`. Use um banco SQLite em diretório persistente, exclusivo e compartilhado por todas as execuções do piloto. O exportador confere o destino aprovado e a janela antes da primeira conexão e antes de cada POST. Limita a **2.000 registros por dia UTC** e **28.000 no piloto inteiro**, contando tentativas e reenvios. O limite de bytes do exportador mede o tamanho enviado. A fatura depende de `_BilledSize`, medido no Azure. Um arquivo revogado, um destino diferente ou uma janela expirada bloqueiam novos envios.

Depois da aprovação, teste um lote sintético, depois a amostra real sanitizada em janela acordada. Antes de agendar o serviço contínuo, configure a obtenção do token de curta duração, o heartbeat, o avanço de cursor e o tratamento de alertas de quota pelo Zabbix. Esses itens dependem da identidade comercial, do destino aprovado e da validação na VPS. A responsável pela operação pode parar o exportador e revogar o arquivo de autorização para interromper os envios.

## Volume medido na origem

A VPS contou localmente, nas unidades `ssh.service` e `sshd.service`, as mensagens `Accepted` e `Failed` dos métodos que o sanitizador reconhece. A consulta retornou somente contagens. O volume abaixo exclui outras mensagens de SSH, incluindo eventos que o filtro não exportaria.

| Janela em UTC | Sucessos | Falhas | Observação |
| --- | ---: | ---: | --- |
| 01/12 a 07/12, sete dias completos | 101 | 0 | 14,4 por dia em média e pico de 48 em um dia. |
| 08/11 a 07/12, janela consultada | 3.587 | 58 | Primeiro registro SSH disponível em 11/11. São 27 dias de calendário cobertos, cerca de 135 eventos por dia nessas datas, com pico de 1.351. |
| Após o fechamento do SSH público em 08/12, cerca de 1h22 de amostra | 9 | 0 | Amostra curta para verificar o filtro; não serve de base mensal. |

No laboratório, a regra agendada contou três falhas distintas em quatro linhas sintéticas persistidas. Essa evidência valida deduplicação e disparo naquele ambiente. O piloto medirá separadamente os bytes faturáveis do fluxo real.

## Custo estimado

O catálogo público consultado em 08/12 retornou **R$ 50,4816 por GB** para `Sentinel / Pay-as-you-go Analysis` em Brazil South. O modelo usa o medidor combinado do plano Analytics simplificado, 31 dias, um heartbeat por minuto (1.440 por dia), **1.024 bytes faturáveis por registro como margem de planejamento** e 1 GB decimal. O heartbeat sintético do laboratório mediu 132 bytes faturáveis. O volume de produção pode variar. A base de **R$ 45,15/mês** da VPS vem do registro operacional de dezembro e deve ser conferida na fatura. [Catálogo público em BRL](https://prices.azure.com/api/retail/prices?currencyCode=BRL&%24filter=armRegionName%20eq%20%27brazilsouth%27%20and%20meterName%20eq%20%27Pay-as-you-go%20Analysis%27) · [Medidores e dimensão faturável do Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/billing)

| Cenário de 31 dias | GB estimados | Azure, ingestão e análise | Total com a VPS |
| --- | ---: | ---: | ---: |
| Média dos sete dias + heartbeat | 0,0462 | R$ 2,33 | R$ 47,48 |
| Média dos 27 dias cobertos + heartbeat | 0,0500 | R$ 2,52 | R$ 47,67 |
| Maior dia observado repetido diariamente + heartbeat | 0,0886 | R$ 4,47 | R$ 49,62 |
| Limite proposto de 2.000 registros/dia, incluindo heartbeat e tentativas de envio | 0,0635 | R$ 3,20 | R$ 48,35 |

No piloto de 14 dias, a projeção proporcional é de **R$ 1,05** para a média recente e **R$ 1,45** no limite proposto. São estimativas de consumo, sem impostos, eventual câmbio da fatura, retenção adicional ou cobranças de outros recursos. O cálculo não usa avaliação gratuita. O teto combinado registrado é **R$ 50/mês**, com **R$ 4,85** de margem para Azure pela referência atual da VPS.

O limite de 2.000 registros/dia já está implementado no exportador do piloto e conta reenvios. Na ativação, configure o alerta de bloqueio pelo Zabbix, preserve o banco de quota após reinício e reserve capacidade para o heartbeat e as falhas de autenticação. Ajuste o limite com o tamanho faturável observado. Configure alertas de orçamento e considere um limite diário do workspace como proteção complementar. Orçamento é notificação, e o limite diário do Azure pode exceder o volume configurado. [Orçamentos do Azure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets) · [Limite diário do Log Analytics](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/daily-cap)

## Liberação e execução

1. **Confirmar conta e custo.** Identificar a assinatura que a VELAR autoriza para cobrança, o responsável pelo aceite e o preço efetivo em Brazil South, incluindo impostos e retenção. Aprovar a projeção dentro do teto antes de construir o ambiente. Selecionar o plano Analytics por consumo e a retenção mínima que atenda à política da VELAR dentro da franquia aplicável.
2. **Preparar um workspace dedicado.** Criar tabela, DCR direta e identidade exclusivas do piloto comercial. Conceder à identidade de ingestão apenas `Monitoring Metrics Publisher` na DCR. A transformação e as regras devem filtrar `Environment = vps-pilot`, com testes separados do filtro `homologation` do laboratório. Permitir horário UTC, `Job`, `Environment`, `Event` e `EventId` opaco. IP, usuário, texto bruto, cursor e chave HMAC ficam na VPS. [Ingestão via DCR](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview)
3. **Validar antes de coletar continuamente.** Depois da autorização, testar primeiro com dados sintéticos no destino comercial. Conferir esquema, identidade, limitação de envio e desligamento. Em janela acordada, enviar um evento real de login autorizado e um heartbeat sanitizado. Conferir `_BilledSize`, atraso, campos, deduplicação e ausência de dados brutos. Recalcular o custo com as amostras e registrar a decisão antes de iniciar os 14 dias. A rajada e a perda de sinal podem ser simuladas com dados sintéticos.
4. **Acompanhar e encerrar.** Conferir diariamente volume, erros, projeção e recebimento de heartbeats. Pausar o exportador se a projeção combinada ultrapassar R$ 50, se houver dado fora do esquema ou se o destino mudar. Para desfazer o piloto, parar o exportador, desativar as regras dedicadas, revogar a permissão da DCR e confirmar que a ingestão cessou. O Zabbix segue como fonte de disponibilidade da VPS.
