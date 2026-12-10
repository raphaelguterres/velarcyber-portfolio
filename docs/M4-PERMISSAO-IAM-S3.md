# M4 · Privilégio mínimo para leitura de evidência no S3

**Revisão documental de 05/12/2026.** O ensaio de Ohio confirmou leitura e recusa de sobrescrita pela mesma sessão autorizada. O aceite histórico está vinculado à [revisão técnica](M4-REVISAO-TECNICA.md).

**Data da revisão** 24/11/2026 · **Estado** Permissão aceita pelo proprietário

## Função e permissão

O **papel de leitura de evidências** deve conseguir ler um objeto fictício conhecido, `evidencias/ensaio.json`, no bucket privado do laboratório em Ohio. A única permissão proposta neste recorte é **`s3:GetObject`** no ARN exato desse objeto. A chave do objeto é fornecida ao revisor pelo operador, então a leitura dispensa permissão para listar o bucket. O desenho usa SSE-S3, e o ensaio usa a versão atual do objeto. [Desenho do bucket](M4-DESENHO-BUCKET-S3.md) · [Permissões de operações do S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-with-s3-policy-actions.html#object-operations-and-permissions)

O nome abaixo é fictício. Em um ensaio na AWS, o ARN deve ser derivado da saída `BucketName` da stack do laboratório, mantendo a chave exata do objeto.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "LerEvidenciaDesignada",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::example-velar-m4-ohio/evidencias/ensaio.json"
    }
  ]
}
```

## Resultado esperado e verificação

| Operação com o papel de leitura | Resultado esperado deste recorte |
| --- | --- |
| Ler o objeto fictício designado, previamente criado pelo operador | Permitido por `s3:GetObject`. |
| Tentar gravar no mesmo objeto | Negado por falta de `s3:PutObject`. No ensaio em conta, registre `AccessDenied` e confira com o papel de provisionamento que o objeto original permaneceu intacto. |
| Ler outro objeto existente no mesmo bucket | Negado. O ARN fica fora da permissão. |
| Listar os objetos do bucket | Negado por falta de `s3:ListBucket`. |

Na conferência estática local, a única correspondência de ação e ARN foi a leitura designada. Os outros três casos ficaram sem autorização na política proposta. Na AWS, o resultado efetivo também depende das demais políticas do papel, da sessão e do bucket. O ensaio futuro deve verificar essas políticas e usar uma sessão do papel de leitura, com um objeto conhecido para o teste positivo. [Negação implícita no IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic_AccessPolicyLanguage_Interplay.html)

A entrega desta etapa é a revisão da política e da matriz de resultados esperados, realizada localmente com **US$ 0 em cobranças**. O teste de permissão efetiva depende do bucket e do papel de leitura no projeto do laboratório.

## Aceite

- [x] <!-- office-step: M4-4-1 --> Em 24/11/2026, o proprietário aceitou neste chat a função de leitura, a permissão mínima e os resultados negativos esperados como evidência deste passo do M4.
