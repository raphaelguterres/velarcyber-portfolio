# M4 · Sinal de alteração de política do bucket no CloudTrail

**Revisão documental de 05/12/2026.** As três detecções foram validadas com eventos do CloudTrail do laboratório de Ohio. O marco publicado ainda tem 5/6 critérios. [Revisão técnica](M4-REVISAO-TECNICA.md)

**Data do registro** 24/11/2026 · **Estado** Sinal aceito pelo proprietário

## Fonte e critério

Use o **CloudTrail Event history** do projeto em **Ohio (`us-east-2`)**. A consulta ao histórico de eventos de gerenciamento não tem cobrança de CloudTrail. `PutBucketPolicy` é um evento de gerenciamento do S3. [Histórico do CloudTrail](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html) · [Eventos do S3 no CloudTrail](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html)

Para gerar o sinal **Política do bucket alterada**, exija estes campos do registro JSON:

| Campo | Valor esperado |
| --- | --- |
| `eventCategory` | `Management` |
| `eventSource` | `s3.amazonaws.com` |
| `eventName` | `PutBucketPolicy` |
| `awsRegion` | `us-east-2` |
| `requestParameters.bucketName` | Nome exato do bucket devolvido pela stack do laboratório. |
| `errorCode` | Ausente ou nulo. A regra trata somente alterações sem código de erro. |

O sinal encaminha a alteração para revisão. O operador compara o horário e a mudança com o plano aprovado e verifica a configuração efetiva do bucket. [Campos do registro CloudTrail](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-event-reference-record-contents.html)

## Exemplo fictício

```json
{
  "eventCategory": "Management",
  "eventSource": "s3.amazonaws.com",
  "eventName": "PutBucketPolicy",
  "awsRegion": "us-east-2",
  "eventTime": "2026-11-24T18:00:00Z",
  "requestParameters": {
    "bucketName": "example-velar-m4-ohio"
  }
}
```

## Validação local

| Entrada | Esperado |
| --- | --- |
| Exemplo acima, com o nome do bucket fictício configurado | Gera o sinal. |
| Mesmo evento com `errorCode: "AccessDenied"` | Fica fora do sinal de alteração. |
| Mesmo evento em outra região ou para outro bucket | Fica fora do sinal. |
| Evento de leitura `GetBucketPolicy` no bucket esperado | Fica fora do sinal. |

O teste local confirmou as cinco entradas, contando outra região e outro bucket separadamente. A execução teve **US$ 0 em cobranças**. A evidência cobre o critério documental e as entradas fictícias. Uma ocorrência real pode ser conferida futuramente no Event history pela região, nome do evento, bucket e ausência de erro, dentro do [escopo do Free Plan](M4-ESCOPO-NUVEM.md).

## Aceite

- [x] <!-- office-step: M4-5-1 --> Em 24/11/2026, o proprietário aceitou neste chat a fonte de auditoria, o sinal PutBucketPolicy, a entrada fictícia e os critérios de validação como evidência deste passo do M4.
