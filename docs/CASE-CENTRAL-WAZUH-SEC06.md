# VELAR Cyber · Central Wazuh fora do PC (SEC-06)

**Revisão documental de 12/12/2026.**

A detecção da VPS da VELAR dependia de um Wazuh Manager rodando no meu PC. Se o PC desligasse, o agente da VPS ficava sem destino e os alertas paravam sem aviso. Montei uma central temporária no Azure, sem exposição à internet, e medi se uma tentativa de login controlada na VPS virava alerta no painel.

## Decisões de arquitetura

| Decisão | Motivo |
| --- | --- |
| VM **sem IP público** e NSG sem regra de entrada da internet | O painel e as portas do agente não ficam visíveis para varreduras. O script de criação falha se encontrar IP público ou regra de entrada. |
| Acesso só pelo **NetBird**, com ACL de um sentido | `velar-admin` → central na TCP 443 (painel). `velar-vps` → central nas TCP 1514/1515 (agente). Do PC, a 443 abre e a 22 e a 1514 ficam fechadas. |
| Orçamento de **US$ 15** no grupo de recursos | Assinatura Azure for Students. A VM `Standard_B4ls_v2` custa cerca de R$ 1,21 por hora. |
| Região **Chile Central** | Brazil South recusou quatro tamanhos por falta de capacidade (`SkuNotAvailable`). |
| Backup de `ossec.conf` e `client.keys` antes da troca | A reversão é restaurar o arquivo na VPS e apagar o grupo de recursos, sem janela de manutenção. |

## Como validei

1. Implantei o Wazuh 4.14.11 all-in-one (Manager, Indexer e Dashboard) e apontei o agente da VPS para o IP NetBird da central. O `authd` cadastrou `velar-vps-ssh` como agente 001.
2. Em 11/12, fiz um login SSH com usuário inexistente na VPS. A central indexou a regra **5710** ("Attempt to login using a non-existent user").
3. Em 12/12, criei um usuário administrador próprio, troquei a senha do `admin` com a ferramenta oficial `wazuh-passwords-tool.sh` (que também atualiza o Filebeat) e repeti o teste para provar que a ingestão continuava.

![Alerta 5710 do agente velar-vps-ssh indexado na central Wazuh do Azure em 12/12/2026](img/sec06-wazuh-alerta-5710-2026-12-12.jpg)

*O hostname do servidor e os IPs da rede privada NetBird foram ocultados no print.*

## Resultados

| Verificação | Resultado observado |
| --- | --- |
| Latência do evento SSH até o alerta indexado (11/12) | **~1,7 s** |
| Mesma medição após a troca da senha do `admin` (12/12) | **~2,4 s** (sshd 02:46:22, indexado 02:46:24.386 UTC) |
| Agente da VPS após reinício do Manager | `active`, sem novo cadastro |
| Filebeat após a rotação | `talk to server... OK` |
| Queda do agente | Gatilho do Zabbix "Agente Wazuh da VPS sem conexao com a central" criado na VPS, fora do PC e da central. Agente parado e religado em 11/12; a entrega pelo ntfy ainda não foi conferida |

## Revisões de segurança

O PR da central passou por revisões com as skills da Trail of Bits. A revisão diferencial encontrou um `sudo` forjável pelo `SYSLOG_IDENTIFIER` no coletor. A análise sharp-edges encontrou três pontos de configuração arriscada. Todos foram corrigidos com testes que falhavam antes da correção.

- [Revisão diferencial do PR #32](revisoes/REVISAO-DIFERENCIAL-PR32.md)
- [Análise sharp-edges do PR #32](revisoes/SHARP-EDGES-PR32.md)

## Limite do aceite

O resultado comprova coleta, alerta e recuperação fora do PC. Não comprova operação 24×7. Seguem em aberto as 24 horas com o PC desligado, a recriação da central a partir do backup e a entrega do alerta do Zabbix no celular pelo ntfy.

[Plano e registro da execução](CONTINUOUS-MONITORING.md) · [Scripts da central](../infra/wazuh/sec06-azure/)
