# M3 · Classificação de falhas repetidas de autenticação

**Revisão documental de 05/12/2026.** A regra integra o laboratório M3 concluído. O alerta SSH do Grafana foi ensaiado em outra trilha e tem evidência própria. [Revisão M3](M3-REVISAO-TECNICA.md) · [Piloto Grafana](../infra/grafana-telemetry-pilot/README.md#piloto-de-alerta-de-autenticação-ssh)

**Data do registro** 24/11/2026 · **Estado** Regra aceita pelo proprietário

## Regra revisada

Esta regra se aplica a alertas sintéticos do tipo `falhas_de_autenticacao`. Classifique o alerta como **Prioridade média — triagem humana** quando a fixture registrar **cinco ou mais falhas para a mesma conta e o mesmo host em uma janela de cinco minutos**. A própria fixture fornece a contagem agregada e a janela.

Com uma contagem válida abaixo de cinco, registre **Abaixo do limiar desta regra**. Se faltarem o identificador do alerta, o host, a conta, a contagem ou a janela, ou se a contagem for inválida ou a janela for diferente de cinco minutos, deixe o alerta **Pendente de revisão**. A primeira implementação deve usar uma contagem inteira e não negativa. [Contrato do identificador do alerta](M3-CAMPO-REGISTRO-INCIDENTE.md)

## Entrada fictícia e resultado esperado

```json
{
  "alert_id": "soar-lab-auth-001",
  "tipo": "falhas_de_autenticacao",
  "host": "host-lab-01",
  "conta": "conta-lab-01",
  "falhas": 6,
  "janela_segundos": 300
}
```

| Evidência | Resultado esperado |
| --- | --- |
| A entrada reúne seis falhas para uma conta e um host fictícios em 300 segundos. | **Prioridade média — triagem humana** |
| O mesmo cenário, alterando somente a contagem para quatro. | **Abaixo do limiar desta regra** |
| O mesmo cenário, omitindo a janela. | **Pendente de revisão** |

**Justificativa.** Seis falhas em cinco minutos ultrapassam o limiar definido para o ensaio e justificam que o operador examine o contexto. A classificação indica prioridade de triagem. A confirmação de um incidente depende da revisão humana. A resposta prevista no laboratório permanece em `dry-run`. [Escopo do laboratório](https://github.com/raphaelguterres/incident-response-soar-lab/blob/ff11f9bb0704c67d3c6a365323f0145364e59f15/README.md)

A evidência deste passo é o contrato da regra e dos resultados esperados para dados fictícios. A aplicação automática da regra pertence à implementação do laboratório.

## Aceite

- [x] <!-- office-step: M3-3-1 --> Em 24/11/2026, o proprietário aceitou neste chat a entrada fictícia, o limiar da regra, a classificação esperada e sua justificativa como evidência deste passo do M3.
