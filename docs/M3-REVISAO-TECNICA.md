# M3 · Revisão técnica do laboratório de resposta e SOAR

**Revisão documental de 05/12/2026.** A fonte publicada da trilha mantém o M3 concluído em laboratório. A revisão final abaixo passou em dez testes com dados sintéticos.

**Data da revisão** 24/11/2026 · **Resultado** Critérios técnicos verificados no laboratório

## Revalidação e fechamento técnico

A revisão `9a52ba9` encerrou as pendências identificadas abaixo. Os **10 testes passaram** no pacote publicado usando `python -B -m unittest discover -v`. O SHA em `main` foi comparado com o commit do pacote testado. [Correção e testes no GitHub](https://github.com/raphaelguterres/incident-response-soar-lab/commit/9a52ba9905ab7a17b2a18bf4ef5932b2559dc7a3)

| Pendência | Resultado observado |
| --- | --- |
| Normalização e rastreabilidade | `fixtures/alerta-bruto.json` produz os mesmos campos da fixture canônica. O ID `soar-lab-auth-001` foi preservado e a janela foi convertida de cinco minutos para 300 segundos. O primeiro evento de auditoria registra `sensor-lab-auth` e `soar-lab.auth.v1`. A reentrega canônica reutilizou o caso, e uma contagem bruta inválida foi rejeitada. |
| Divergência após encaminhamento | A mudança na contagem de falhas para o mesmo ID deixou o caso em `pendente_revisao` e acrescentou um evento de divergência. A aprovação e o encaminhamento originais permaneceram no histórico. O teste confirmou um único encaminhamento mesmo após tentativa de reaplicar a decisão e nova entrega idêntica. |
| Relatório do laboratório | A demonstração local com duas entregas idênticas registrou **um alerta normalizado, um caso, uma revisão fictícia, um encaminhamento em dry-run e uma duplicata ignorada**. A suíte também cobriu recusa, rollback de falha de auditoria e deduplicação após reabertura do SQLite. |

O ensaio ocorreu em 24/11/2026, com fixtures sintéticas, processamento sequencial e SQLite local. A evidência cobre o único formato bruto documentado, as transições de caso e a falha de auditoria exercitadas. Métricas de concorrência, escala e produção ficam fora da amostra. [Métrica isolada aceita](M3-METRICA-DUPLICACAO.md)

## Revisão inicial

Revisei a versão `c43b8b8` publicada em `main`. Em uma cópia local do commit, os sete testes passaram com os dados fictícios incluídos no repositório. A revisão também comparou o comportamento observado com o [cenário de duplicação aceito](M3-FALHA-DUPLICACAO-ALERTA.md#decisão-esperada). [Commit auditado](https://github.com/raphaelguterres/incident-response-soar-lab/commit/c43b8b8b358e6416ddee09fbc8cb67bcf51970a1)

| Critério da trilha | Resultado e evidência |
| --- | --- |
| Repositório dedicado | Confirmado. O GitHub mostrou a branch `main` no repositório privado. |
| Modelo de caso, normalização e enriquecimento | Parcial. O caso mantém o identificador de origem e a referência à fixture de contexto. A entrada do ensaio já vem no formato consumido pelo classificador. Falta mapear uma fixture bruta para os campos canônicos e verificar o resultado. |
| Triagem determinística | Confirmado na fixture. Os testes cobrem o limiar, a janela ausente, a decisão e a fonte do contexto. |
| Dry-run e aprovação humana | Confirmado no protótipo local. Os testes verificam aprovação, recusa e ausência de encaminhamento antes da decisão. |
| Falhas, duplicação, rollback e auditoria | Parcial. Os testes publicados passaram para duplicata idêntica, rollback, reabertura da base e divergência antes da aprovação. A revisão adicional confirmou que uma divergência após a conclusão gera auditoria, mas o estado do caso continua indicando encaminhamento concluído. |
| Relatório final do laboratório | A métrica isolada foi aceita. O relatório de encerramento ainda precisa incorporar os resultados da normalização e da regressão de divergência após a conclusão. |

## Pendências identificadas na revisão inicial

1. Documentar e implementar a conversão de uma fixture bruta para o esquema que a triagem consome. Registrar a origem, a versão do mapeamento e um teste que preserve o identificador e os dados usados na decisão.
2. Sinalizar no registro do caso a revisão humana pendente quando uma entrega com o mesmo identificador vier com conteúdo diferente após o primeiro encaminhamento. Preservar a aprovação e o encaminhamento históricos. Validar que o novo alerta fica pendente, com um evento de auditoria e sem outro encaminhamento.
3. Reexecutar a suíte e consolidar no relatório do laboratório o commit ensaiado, os novos resultados e os limites da amostra. [Métrica já aceita](M3-METRICA-DUPLICACAO.md)

**Observação verificável da segunda pendência.** A revisão adicional manteve um caso e um encaminhamento. O último evento foi `divergencia_pendente_revisao`, enquanto o estado do caso permaneceu `encaminhamento_simulado`. O estado exibido ao revisor precisa refletir que existe uma nova entrada pendente.
