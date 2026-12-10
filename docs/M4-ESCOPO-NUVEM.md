# M4 · Escopo do laboratório AWS de segurança em nuvem

**Revisão documental de 05/12/2026.** A rodada documentada em Ohio incluiu IaC, privilégio mínimo, CloudTrail e remoção de recursos. A trilha publicada mantém o M4 em andamento com 5/6 critérios. [Revisão técnica](M4-REVISAO-TECNICA.md)

**Data do registro** 24/11/2026 · **Estado** Escopo aceito pelo proprietário

## Provedor e ambiente

**AWS Free Plan**, em um projeto separado da produção e com recursos regionais restritos a **`us-east-2` (Ohio)**, a região atribuída ao projeto e aceita pelo proprietário. O objetivo é praticar infraestrutura como código (IaC), acesso de privilégio mínimo e detecção a partir de eventos de gerenciamento. O CloudTrail Event history disponibiliza até 90 dias de histórico de gerenciamento na região sem cobrança pela consulta. As evidências devem usar dados e objetos fictícios do próprio laboratório. [Histórico de eventos](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html) · [Regiões dos projetos AWS](https://docs.aws.amazon.com/accounts/latest/reference/create-project.html)

## Limite de custo

A autorização atual é de **US$ 0 em cobranças**, com uso somente enquanto o Free Plan estiver ativo e a operação for elegível. Antes de criar recursos, confira o tipo de plano, o saldo, a validade dos créditos e os serviços incluídos. Na checagem de 24/11/2026, o console mostrou **US$ 100 em créditos** e término previsto em **24/05/2027**, sujeito ao esgotamento dos créditos. Pause se a AWS pedir mudança de plano, se o serviço ficar indisponível ou se o saldo ou a validade não cobrirem o ensaio. [Regras do Free Plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html)

## Recursos permitidos

| Recurso | Limite e finalidade |
| --- | --- |
| CloudTrail Event history | Consulta e exportação dos eventos de gerenciamento do laboratório em `us-east-2`. |
| Amazon S3 | Até **um bucket privado S3 Standard**, com bloqueio de acesso público, para artefatos sintéticos. Limite operacional de **100 MiB** de objetos e limpeza ao fim do ensaio. Armazenamento e requisições entram no orçamento. |
| AWS IAM | Até **dois papéis**, um para provisionar e remover os recursos autorizados e outro para ler as evidências. Use permissões mínimas, sessões temporárias e confiança restrita à conta de laboratório. |
| Monitoramento de custo | Consulta ao saldo e à validade no console. Até um orçamento mensal com notificações, se disponível no Free Plan e sem cobrança. |
| IaC e análise de evidências | Plano e execução local. Estado do IaC em diretório privado e fora do Git. Exportações de eventos sanitizadas para o relatório. |

EC2, RDS, NAT Gateway, CloudTrail Lake, trilhas adicionais, eventos de dados e ingestão em CloudWatch Logs ficam fora do escopo inicial. Também ficam fora contas e ativos de produção, acessos públicos e recursos que ultrapassem a quantidade ou a região definida.

Ao encerrar o ensaio, confirme o inventário dos recursos temporários, remova o que foi criado para a sessão e registre a conferência final de recursos, créditos e custos.

## Verificação inicial do console

Em 24/11/2026, o console do projeto em Ohio mostrou **Free Plan ativo**, **US$ 100 em créditos**, **US$ 0,00 no mês** e término previsto para **24/05/2027**. O **CloudTrail Event history** em `us-east-2` abriu e retornou **0 eventos disponíveis** após retirar o filtro de somente leitura. A leitura é a linha de base do laboratório. Nesta etapa, foram consultados o console e o histórico existente. [Consulta ao histórico sem cobrança](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html)

## Aceite

- [x] <!-- office-step: M4-1-1 --> Em 24/11/2026, o proprietário aceitou neste chat AWS em conta isolada, a região us-east-1, o teto mensal de US$ 10, a parada preventiva em US$ 8 e a lista de recursos permitidos como escopo inicial do M4.
- [x] Em 24/11/2026, o proprietário aceitou neste chat a mudança para **Ohio (`us-east-2`)** e autorizou o uso do **Free Plan sem gerar cobranças**. Essa decisão passa a orientar a execução.
