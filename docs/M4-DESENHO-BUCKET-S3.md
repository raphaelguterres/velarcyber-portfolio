# M4 · Revisão do bucket de evidências em Ohio

**Revisão documental de 05/12/2026.** O desenho foi validado no laboratório de Ohio. O registro de operação confirma a remoção dos recursos temporários. [Revisão técnica](M4-REVISAO-TECNICA.md)

**Data da revisão** 24/11/2026 · **Estado** Desenho aceito pelo proprietário

| Item | Decisão de desenho |
| --- | --- |
| Recurso | Um bucket S3 geral para até **100 MiB** de arquivos fictícios, com objetos em S3 Standard. O limite de volume é operacional. Antes de carregar objetos, some o tamanho dos arquivos do ensaio. |
| Proteções | Quatro bloqueios de acesso público ligados, propriedade dos objetos forçada ao dono do bucket, ACLs desativadas e criptografia padrão SSE-S3. |
| Dependências | Projeto AWS em Ohio (`us-east-2`) com Free Plan ativo, conta e região verificadas e identidade de provisionamento limitada ao laboratório, com permissão de remover o recurso. A leitura fica com o papel de evidências. O template precisa ser aplicado por uma stack na região aprovada. |
| Ciclo de vida | A stack cria um bucket com nome gerado, o devolve em `BucketName` e tem política de remoção `Delete`. O histórico do CloudTrail pode ser consultado diretamente. O bucket serve para artefatos do ensaio. |

Escolhi **CloudFormation** para representar o bucket em um arquivo JSON que pode ser revisado localmente. O template contém um único recurso AWS. [Template do bucket](https://github.com/raphaelguterres/cloud-security-detection-lab/blob/635e7e40b13012a4159c4ed1f19a1b4d820eed2b/infra/bucket-evidencias.json) · [Referência do recurso S3](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-s3-bucket.html) · [Bloqueio de acesso público](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)

## Remoção prevista

1. Confirme que a stack, a região de Ohio e o bucket de saída pertencem à sessão do laboratório. Guarde localmente a evidência sanitizada necessária.
2. Confira o inventário e esvazie apenas o bucket temporário do ensaio. Se houver versões, marcadores de exclusão ou uploads multipart incompletos, inclua-os na checagem de limpeza.
3. Remova a stack e espere o encerramento da exclusão. Confira no S3 que o bucket saiu do inventário. Se a remoção falhar, revise o motivo e o conteúdo restante antes de tentar novamente. [Requisitos de remoção do S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/delete-bucket.html)

## Resultado da revisão

O template foi lido localmente como JSON e comparado com a documentação do recurso S3. A conferência verificou o único bucket, os quatro bloqueios públicos, a propriedade dos objetos, a criptografia e a política de remoção. A revisão local teve **US$ 0 em cobranças**. O provisionamento e a remoção em uma conta AWS são verificações do ensaio futuro, condicionado ao [Free Plan e ao escopo atual](M4-ESCOPO-NUVEM.md).

## Aceite

- [x] <!-- office-step: M4-3-1 --> Em 24/11/2026, o proprietário aceitou neste chat o desenho do bucket S3 privado em Ohio, as dependências e o procedimento previsto de remoção.
