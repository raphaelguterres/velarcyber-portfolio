# M3 · Métrica de duplicatas ignoradas no laboratório

**Revisão documental de 05/12/2026.** A métrica pertence ao laboratório. O aceite final conferiu a prevenção de encaminhamento duplicado e a trilha de auditoria. [Revisão técnica](M3-REVISAO-TECNICA.md)

**Data do registro** 24/11/2026 · **Estado** Evidência aceita pelo proprietário

| Item | Registro |
| --- | --- |
| Métrica | Número de entregas idênticas registradas na auditoria como `duplicata_ignorada`. |
| Valor observado | **1 duplicata ignorada em 1 duplicata recebida**. A entrada foi entregue duas vezes. O ensaio terminou com um caso, uma aprovação fictícia e um encaminhamento em `dry-run`. |
| Fonte | Saída do ensaio local em Python, preservada abaixo. O ensaio leu o JSON da regra de classificação, entregou duas cópias idênticas e comparou a auditoria e as contagens após cada entrega. |
| Período | Uma execução em **24/11/2026 às 15h46min45s**, horário de São Paulo, delimitada pela primeira e pela segunda entrega no ensaio. |
| Limitação | Amostra de uma duplicata sequencial para um único alerta, com estado em memória e aprovação fictícia. A medição cobre o ensaio isolado da regra de duplicação. Concorrência, reinício, persistência e telemetria de produção ficam fora desse resultado. |

[Entrada usada no ensaio](M3-REGRA-CLASSIFICACAO-ALERTAS.md#entrada-fictícia-e-resultado-esperado) · [Cenário e auditoria esperada](M3-FALHA-DUPLICACAO-ALERTA.md#resultado-esperado-na-auditoria)

## Saída observada

```json
{
  "inicio": "2026-11-24T15:46:45.349223-03:00",
  "fim": "2026-11-24T15:46:45.349223-03:00",
  "recebimentos": 2,
  "antes": {
    "casos": 1,
    "aprovações": 1,
    "encaminhamentos": 1,
    "duplicatas_ignoradas": 0
  },
  "depois": {
    "casos": 1,
    "aprovações": 1,
    "encaminhamentos": 1,
    "duplicatas_ignoradas": 1
  },
  "auditoria": [
    {
      "entrega": 1,
      "evento": "alerta_processado",
      "alerta_origem_id": "soar-lab-auth-001",
      "caso_id": "caso-lab-001"
    },
    {
      "entrega": 1,
      "evento": "aprovação_fictícia",
      "alerta_origem_id": "soar-lab-auth-001",
      "caso_id": "caso-lab-001"
    },
    {
      "entrega": 1,
      "evento": "encaminhamento_dry_run",
      "alerta_origem_id": "soar-lab-auth-001",
      "caso_id": "caso-lab-001"
    },
    {
      "entrega": 2,
      "evento": "duplicata_ignorada",
      "alerta_origem_id": "soar-lab-auth-001",
      "caso_id": "caso-lab-001"
    }
  ]
}
```

Para revisar o valor, conte as ocorrências de `duplicata_ignorada` na auditoria e confira que ela está vinculada ao mesmo caso da primeira entrega. Entre os estados `antes` e `depois`, somente a contagem de duplicatas passa de zero para um.

## Aceite

- [x] <!-- office-step: M3-6-1 --> Em 24/11/2026, o proprietário aceitou neste chat o valor observado, sua fonte, o período e os limites da medida como evidência deste passo do M3.
