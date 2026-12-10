# M4 · Custo e prova de remoção do bucket S3

**Revisão documental de 05/12/2026.** A última consulta registrada no período de 01 a 25/11 em UTC mostrou US$ 0,00 para Ohio. A trilha `main` mantém 5/6 critérios e o PR #13 registra 6/6 em rascunho. [Revisão técnica](M4-REVISAO-TECNICA.md)

**Data da revisão e do aceite** 24/11/2026 · **Estado** Procedimento aceito pelo proprietário

## Recurso e custo

O item escolhido é o bucket privado S3 Standard em **Ohio (`us-east-2`)**, destinado a até 100 MiB de artefatos fictícios. O identificador lógico no template é `BucketEvidencias`. O nome físico do bucket será a saída `BucketName` da stack quando o laboratório for provisionado. [Template revisado](https://github.com/raphaelguterres/cloud-security-detection-lab/blob/635e7e40b13012a4159c4ed1f19a1b4d820eed2b/infra/bucket-evidencias.json)

| Componente | Cenário de referência | Custo de tabela em USD |
| --- | --- | ---: |
| Armazenamento S3 Standard | 100 MiB por um mês, a US$ 0,023 por GiB-mês | 0,00224609 |
| Requisições de gravação ou listagem | 10 requisições da faixa 1, a US$ 0,005 por mil | 0,00005000 |
| Requisições de leitura | 10 requisições da faixa 2, a US$ 0,0004 por mil | 0,00000400 |
| **Total ilustrativo** | Armazenamento e requisições acima | **0,00230009** |

O catálogo de Ohio consultado foi publicado em 21/11/2026 às 17h29 UTC. A estimativa usa 100 ÷ 1.024 GiB, um mês inteiro e as quantidades ilustrativas da tabela. Ela exclui impostos e transferência. O custo desta revisão local foi **US$ 0 em cobranças**. A execução futura depende do [Free Plan ativo e do limite aprovado](M4-ESCOPO-NUVEM.md). [Catálogo regional do S3](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/us-east-2/index.json) · [Unidades de cobrança do S3](https://aws.amazon.com/s3/pricing/)

## Evidência necessária para encerrar o recurso

1. **Antes da remoção**, registre a revisão do template, a região, a stack e o nome físico do bucket retornado em `BucketName`. Guarde a evidência sanitizada e confirme que o bucket temporário está vazio.
2. **Depois da solicitação**, confirme `DELETE_COMPLETE` nos eventos da stack e do recurso `BucketEvidencias`. Um evento de solicitação, `DELETE_IN_PROGRESS`, `DELETE_FAILED` ou `DELETE_SKIPPED` não encerra a verificação.
3. **Confirme no S3** com uma identidade autorizada que o mesmo nome físico não consta do inventário. Um erro de acesso deixa a checagem pendente. Registre o horário da conferência.
4. **Confira o custo** no painel da conta após a atualização do faturamento. Compare saldo de créditos e cobranças com a linha de base, e registre o resultado. Remoção e custo são verificações distintas.

Essa sequência liga o recurso declarado ao recurso removido. CloudFormation pode concluir a exclusão de uma stack com recursos retidos, e o S3 exige que o bucket esteja vazio para excluí-lo. [Política de exclusão](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-attribute-deletionpolicy.html) · [Estados dos eventos da stack](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/view-stack-events.html) · [Remoção do bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/delete-bucket.html)

## Resultado da revisão

A conferência local encontrou um único recurso `AWS::S3::Bucket`, `DeletionPolicy: Delete` e a saída `BucketName` apontando para esse recurso. O SHA-256 do template revisado é `9f6e78034c596c7bac1b552c2d822622477ee18bd4c80f16f7546dac5ea21814`. A remoção efetiva será comprovada com os registros acima quando houver uma sessão provisionada.

## Aceite

- [x] <!-- office-step: M4-6-1 --> Em 24/11/2026, o proprietário aceitou o item de encerramento, a estimativa de custo e as evidências exigidas para confirmar a remoção como entrega deste passo do M4.
