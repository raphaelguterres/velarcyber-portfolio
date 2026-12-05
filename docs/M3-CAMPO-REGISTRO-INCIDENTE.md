# M3 · Identificador do alerta de origem

**Revisão documental de 05/12/2026.** O contrato do identificador integra o M3 concluído em laboratório. A revisão final conferiu origem preservada e tratamento de divergências. [Revisão técnica](M3-REVISAO-TECNICA.md)

**Data do registro** 24/11/2026 · **Estado** Campo aceito pelo proprietário

## Campo do registro de incidente

| Item | Definição |
| --- | --- |
| Nome | `alerta_origem_id` |
| Tipo | Texto obrigatório no cenário inicial do laboratório. |
| Origem do dado | Campo `alert_id` da fixture que forneceu o alerta sintético de falhas repetidas de autenticação. |
| Regra de preenchimento | Ao montar o registro do incidente, copie o valor de `alert_id` exatamente como recebido. O valor deve ser texto não vazio e sem espaços no início ou no fim. |
| Tratamento da ausência ou do valor inválido | Registre a falha de entrada e mantenha o alerta pendente de revisão antes de abrir o caso. A revisão deve conferir a fixture e o identificador original. |

O campo permite que o revisor encontre o alerta que originou o caso. O mesmo alerta conserva o mesmo identificador quando é reprocessado.

## Exemplo fictício

Alerta de entrada da fixture do laboratório:

```json
{
  "alert_id": "soar-lab-auth-001"
}
```

Recorte do registro de incidente esperado:

```json
{
  "alerta_origem_id": "soar-lab-auth-001"
}
```

Para revisar a evidência, compare o valor de `alert_id` na entrada com o valor de `alerta_origem_id` no registro. Neste exemplo, ambos são `soar-lab-auth-001`. O exemplo documenta o contrato de preenchimento para a futura implementação do modelo de caso. [Escopo do laboratório](https://github.com/raphaelguterres/incident-response-soar-lab/blob/ff11f9bb0704c67d3c6a365323f0145364e59f15/README.md)

## Aceite

- [x] <!-- office-step: M3-2-1 --> Em 24/11/2026, o proprietário aceitou neste chat o campo `alerta_origem_id`, sua origem, a regra de preenchimento e o exemplo fictício como evidência deste passo do M3.
