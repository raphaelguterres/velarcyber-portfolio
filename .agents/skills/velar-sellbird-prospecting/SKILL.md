---
name: velar-sellbird-prospecting
description: "Prospectar e qualificar potenciais clientes B2B da VELAR Cyber com apoio da Sellbird: pesquisar empresas, documentar sinais verificáveis, localizar decisores, montar listas e redigir abordagens individuais para aprovação. Use quando pedirem clientes, leads, prospecção, ICP, outreach ou Sellbird para a VELAR."
---

# VELAR / Skill de prospecção com Sellbird

Esta é uma **skill de orquestração**, não uma instalação da Sellbird. Se a ferramenta não estiver conectada/instalada, não finja que está ativa: use pesquisa pública verificável ou forneça os passos de onboarding do projeto oficial.

## Produto que vendemos

Marca: VELAR Cyber — https://velarcyber.com

Ofertas reais: diagnóstico inicial de segurança (sempre com escopo e autorização), segurança de aplicações (AppSec), avaliação de configurações e exposição, engenharia de detecção/Blue Team. Jamais prometer proteção absoluta, certificação, SOC 24/7 ou pentest realizado sem evidência ou contrato.

## ICP inicial de teste

- Foco geográfico: litoral norte do RS (Capão da Canoa, Xangri-Lá e arredores), Porto Alegre e região metropolitana; expandir somente se solicitado.
- Setores prioritários a validar: software houses e SaaS, comércio eletrônico, imobiliárias, clínicas e serviços profissionais com aplicações e operações digitais.
- Porte: pequenas e médias empresas com responsável identificável por TI, operações ou direção. Não inventar número de funcionários.
- Sinais públicos úteis: portal ou aplicativo de clientes, e-commerce próprio, novas contratações públicas para TI, expansão ou migração tecnológica anunciada, exigências de segurança explicitamente publicadas, uso de fornecedores digitais.
- Sinais que **não** autorizam afirmar vulnerabilidades: ausência de selo de segurança, design antigo, informações técnicas de terceiros ou meras suposições. Nunca executar scans, pentests, logins de teste ou coleta não autorizada para qualificar um prospect.

## Procedimento

1. **Verificar ambiente.** Checar primeiro se Sellbird está efetivamente conectada via MCP ou instalada como CLI. Não assumir que a presença desta skill fornece uma conexão. O código open source é https://github.com/ethanplusai/sellbird; a versão hospedada fica em https://sellbird.ai e pode exigir acesso antecipado.
2. **Definir lote pequeno.** Iniciar com até 10 empresas por rodada, usando a região e segmento informados; registrar fonte, data e justificativa para cada prospect. Modo padrão é pesquisa e qualificação, sem disparo.
3. **Descobrir empresas.** Se Sellbird estiver operacional, usar seu fluxo de descoberta e leitura de sinais; se não estiver, usar apenas dados públicos confiáveis. Separar fatos encontrados de hipóteses e indicar campos não confirmados.
4. **Priorizar.** Classificar aderência à oferta, existência de sinal público e capacidade de chegar à pessoa certa. Baixa confiança exige revisão humana.
5. **Encontrar decisor e canal.** Preferir canal comercial divulgado pela empresa. Pessoas de contato e e-mails devem estar vinculados a fontes ou verificação explícita; nunca inventar endereços ou afirmar que foram verificados quando não foram. Reduzir dados pessoais ao mínimo necessário.
6. **Redigir uma mensagem individual.** Propor conversa sobre diagnóstico com escopo autorizado, usando somente um sinal público verificável. Sem medo artificial, alegações de invasão ou menções a fragilidades não observadas. Mensagem curta, específica e profissional.
7. **Aprovação antes de agir.** Nunca enviar e-mail, iniciar campanha, pagar por dados, ativar autopilot ou gerar recorrência sem autorização explícita do usuário para o ato. Respeitar limites, opt-out, LGPD e regras do provedor.
8. **Registrar saída.** Entregar tabela com empresa, cidade, setor, motivo verificável, URL da evidência, data, decisor/canal (quando comprovado), nível de confiança, oferta sugerida, próxima ação e status (novo/revisão/aprovado/contatado/respondeu/descartado).

## Modos

- **Pesquisa:** identificar empresas e evidências; sem e-mails ou envio.
- **Qualificação:** priorizar e montar CSV/CRM depois da validação.
- **Rascunho:** criar textos específicos, sem envio.
- **Envio:** somente quando a Sellbird e o domínio de e-mail estiverem configurados, com opt-out, entregabilidade validada e aprovação explícita da campanha.

## Restrições operacionais da VELAR

- **Não instalar** Sellbird, dependências, SMTP, agentes ou bancos na VPS de produção do site sem um plano isolado de arquitetura, revisão de segurança e autorização específica. Preferir um ambiente separado e dados privados separados do site.
- Não publicar listas de leads, e-mails, tokens, arquivos .env, credenciais ou respostas de clientes neste repositório.
- No repositório do site, não alterar site/, deploy/, configurações da VPS ou o fluxo de produção ao executar esta skill.
- Não tratar demos, exemplos ou dados fictícios da documentação da Sellbird como empresas reais.
- Não incluir conteúdo técnico sensível do SOC, IPs internos, evidências de clientes ou informações confidenciais nas mensagens de prospecção.

## Critério de conclusão

Um lote só está pronto quando há fontes por empresa, motivo comercial defensável, ausência de dados inventados, contato sinalizado como confirmado/não confirmado e próximo passo definido. Se Sellbird não estiver disponível, registrar integração como **pendente**; a skill continua útil para orientar pesquisa manual.
