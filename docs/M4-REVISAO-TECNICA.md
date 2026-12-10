# Revisão técnica do M4 · Segurança em nuvem e IaC

**Revisão documental de 05/12/2026.** A fonte `main` da trilha mantém 5/6 critérios e o PR #13 continua aberto em rascunho com o registro de 6/6.

**Encerramento técnico** 25/11/2026 · **Conferência documental** 27/11/2026 · AWS Free Plan · Ohio (`us-east-2`) · limite de US$ 0 em cobranças.

Os seis passos documentais do escritório têm aceite. O PR #13 da trilha registra seis de seis critérios técnicos concluídos e segue em rascunho. O roadmap publicado em `main` ainda mostra cinco de seis critérios e o M4 em andamento. [Roadmap publicado](https://github.com/raphaelguterres/raphaelguterres/blob/main/roadmaps/PROGRESSO.md#m4--cloud-security-e-iac--110180-h-estimadas) · [Checklist em revisão](https://github.com/raphaelguterres/raphaelguterres/pull/13/files)

| Critério | Evidência verificada | O que falta |
| --- | --- | --- |
| Provedor, custo e escopo | AWS Free Plan em Ohio, recursos permitidos e limite de cobrança aceitos. [Escopo](M4-ESCOPO-NUVEM.md) | Concluído. |
| Repositório | README, template CloudFormation e evidências sanitizadas disponíveis no GitHub. [Commit inicial](https://github.com/raphaelguterres/cloud-security-detection-lab/commit/288a42b64fb2404f0ba23424847120a418b6b6ba) | Concluído. |
| IaC reproduzível e removível | Criação e remoção da stack e do mesmo bucket verificadas em Ohio. O S3 confirmou a ausência do bucket no inventário. [Aceite registrado](https://github.com/raphaelguterres/cloud-security-detection-lab/blob/1304d94037e90db1179bc4f40baabc078213973c/docs/VALIDACAO-IAC-OHIO.md#aceite) | Ciclo concluído. A checagem das proteções em execução ficou inconclusiva. |
| IAM de privilégio mínimo | A mesma sessão STS leu o objeto fictício com HTTP 200 e recebeu HTTP 403 AccessDenied na tentativa de escrita. O objeto permaneceu intacto. [Aceite registrado](https://github.com/raphaelguterres/cloud-security-detection-lab/blob/dd2ced0ebfb59da4a15867ec991c5682e52c2f01/docs/VALIDACAO-IAM-S3-OHIO.md#aceite) | Concluído. |
| Logs e três detecções | O detector identificou `PutBucketPublicAccessBlock`, `PutBucketPolicy` e `DeleteBucket` em eventos reais do mesmo bucket de teste em Ohio. Os quatro bloqueios ficaram ativos. [Resultado e reprodução](https://github.com/raphaelguterres/cloud-security-detection-lab/blob/635e7e40b13012a4159c4ed1f19a1b4d820eed2b/docs/VALIDACAO-CLOUDTRAIL-S3-OHIO.md) | Concluído. |
| Custos, arquitetura, operação e encerramento | Arquitetura, operação e remoção consolidadas por ensaio. Em 25/11, o Cost Explorer exibiu **US$ 0,00 para Ohio**, excluídos crédito e reembolso. [Relatório no PR #13](https://github.com/raphaelguterres/raphaelguterres/blob/459848e441a24e09ebff8415bd9799487ea7df66/roadmaps/M4-RELATORIO-ENCERRAMENTO.md) | Concluído. |

## Encerramento em 25/11

A nova leitura do Cost Explorer, por volta das 19h19 no horário de Brasília, mostrou a linha de Ohio com US$ 0,00 no recorte de 01 a 25/11 UTC. O período inclui os três ensaios. A consulta ao console foi gratuita e somente leitura. [Conferência registrada](https://github.com/raphaelguterres/raphaelguterres/blob/459848e441a24e09ebff8415bd9799487ea7df66/roadmaps/M4-RELATORIO-ENCERRAMENTO.md#faturamento-em-2511) · [Checklist atualizado no PR #13](https://github.com/raphaelguterres/raphaelguterres/pull/13/files)
