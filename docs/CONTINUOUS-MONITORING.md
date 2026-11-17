# VELAR — Monitoramento privado independente do PC

**Responsável:** Raphael Guterres. **SEC-06.** Revisão em 16/11/2026, 21:57 BRT.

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

O host permanente deve ter capacidade, atualização e backup próprios. Manager,
Indexer e Dashboard permanecem privados. A API administrativa, o Indexer e o
Dashboard não devem publicar portas para a internet. O transporte de eventos deve
ser permitido somente entre os hosts autorizados. A escolha entre rede privada
do provedor e VPN precisa considerar também o acesso do operador pelo celular.

## Plano executável após disponibilizar o host

| Etapa | Ação | Evidência esperada |
| --- | --- | --- |
| 1. Preparar | Inventariar SO, CPU, RAM, disco, NTP e rede privada; registrar versões e hashes | Capacidade e escuta de portas documentadas, sem segredos |
| 2. Implantar | Fixar versões compatíveis; proteger credenciais/certificados; configurar volumes, limites e backup | Configuração reproduzível e healthchecks locais |
| 3. Migrar | Exportar regras e configurações aprovadas; tratar chaves de agentes por canal protegido; validar Agent 006 | `connected`/Active e ACK recente no destino correto |
| 4. Ingerir | Gerar eventos sintéticos 200/502 e serviço autorizado; testar rotação e restart | Correspondência origem/Manager/Indexer, sem dados privados |
| 5. Alertar | Configurar canal com autenticação e testar entrega efetiva no celular | ID/horário de envio e confirmação de recebimento; nenhuma credencial na evidência |
| 6. Independência | Desligar o Kali/PC após confirmar destino novo; observar uma janela acordada | Ingestão e alerta continuam; sonda detecta atraso real e recuperação |
| 7. Recuperar | Parar apenas a central de teste, observar spool/sonda e restaurar | Falha visível fora da central; recuperação medida sem depender do Indexer |

Antes do passo 6, registrar a configuração anterior do Agent e o endpoint de
retorno. Em caso de falha, restaurar apenas essa configuração e confirmar ACK.
Não remover o Manager antigo nem seus dados até passar a janela de observação e
validar backup. Reinscrição de agente deve evitar dois agentes com a mesma chave
ativos simultaneamente.

## Sinais mínimos e limites operacionais

| Sinal | Regra inicial proposta | Estado nesta rodada |
| --- | --- | --- |
| Heartbeat da sonda | Alerta por `checked_at` vencido, com janela baseada no intervalo real | Validar implantação fora do PC |
| Conectividade do Agent | Perda de ACK/estado disconnected | Connected observado; continuidade pendente |
| Pipeline de eventos | Evento sintético periódico e idade do último resultado | Ensaio pontual já realizado; execução contínua pendente |
| Saúde pública | HTTPS válido, status esperado e conteúdo mínimo | GET público 200 confirmado |
| Indexer | Saúde local/privada, capacidade e idade de ingestão | Não expor credencial de consulta ou porta pública |
| Recursos | Memória/disco/filas e retenção | Definir limiares após medir volume |
| Backup | Idade da última cópia e último restore comprovado | Vincular à SEC-03 |

Esses limiares são propostas operacionais, não SLOs medidos. Um 5xx inicia triagem
de disponibilidade; só passa a incidente de segurança após correlação. O canal
de alerta deve funcionar quando o Indexer falhar e ter política de ruído e
recuperação para evitar alertas repetidos sem contexto.

## Aceite e bloqueio explícito

SEC-06 encerra quando a central e a sonda funcionarem fora do PC, com acesso
privado, evidência de ingestão/alerta durante desligamento do Kali e restauração
testada. Nesta revisão, faltam um host permanente com recursos adequados e sua
conectividade privada. A preparação documental está concluída; monitoramento
24×7 ainda não foi implementado.

Referências internas: [modelo de ameaças](THREAT-MODEL.md),
[runbook de backup](BACKUP-B2.md),
[evidências da Sprint 03](https://github.com/raphaelguterres/velarcyber-website/pull/6).
