# VELAR Sales / Sellbird

**Revisão documental de 05/12/2026.** O material versionado descreve um piloto de pesquisa. A conexão da Sellbird e o uso de uma caixa de envio continuam como etapas abertas neste workspace.

Esta pasta documenta a futura integração de prospecção B2B. **Não há uma instância Sellbird conectada, nem disparos configurados.** O arquivo em `.agents/skills/velar-sellbird-prospecting/SKILL.md` é uma skill de trabalho para agentes Codex dentro deste repositório privado; não é a aplicação Sellbird.

## Tecnologia verificada

- Código open source original: https://github.com/ethanplusai/sellbird
- Versão hospedada: https://sellbird.ai (acesso antecipado; integração MCP apenas após habilitação da conta)
- Sellbird permite descoberta, pesquisa de sinais comerciais, busca de decisores, verificação de contatos, redação e outreach; a operação comercial deve passar por autorização.
- A versão self-hosted exige ambiente Python >=3.11, ferramentas configuradas para redação (Claude Code ou Codex), dados próprios e mailbox para envio. A licença do projeto é AGPL-3.0: revisar impactos de implantação antes de uso comercial.

## Integração recomendada

**Fase 1 — pesquisa sem envios.** Validar oferta e ICP e buscar lote piloto de até 10 empresas do RS; exportar lista com fontes públicas, sem gerar ou inferir contatos privados. Não há custos com ferramentas a aprovar nesta fase sem consentimento específico.

**Fase 2 — instalação isolada.** Escolher entre uma conta hospedada habilitada (MCP OAuth, caso disponível) ou uma instalação self-hosted isolada. Não rodar Sellbird na VPS de produção da VELAR enquanto ela hospeda website, leads e portal de clientes. Revisar versões, licença AGPL, dependências, tratamento de dados, limites de rede, RBAC, backups e retenção.

**Fase 3 — treino e qualificação.** Com Sellbird realmente instalada e autenticada, consultar a documentação do release instalado antes de executar comandos. O fluxo público documentado (sujeito à versão) é:

~~~bash
sellbird train https://velarcyber.com
sellbird signals --confirm free
sellbird discover
sellbird export
~~~

Não executar `sellbird run` nem vincular envio de e-mail até revisar privacidade, mailbox e políticas de contato.

**Fase 4 — campanhas opcionais.** Usar domínio/caixa de envio sob controle da VELAR, revisão de conteúdo, identificação comercial, opt-out, monitoramento de reputação, limite de volume e autorização explícita antes de enviar. Não ativar autopilot.

## Piloto VELAR

Região inicial: Capão da Canoa, Xangri-Lá, Porto Alegre e entorno. Primeiro lote: software houses, e-commerces e empresas de serviços digitais com razão objetiva para conversar sobre AppSec, avaliação de exposição ou detecção. Sem scans, testes não autorizados, coleta de senhas ou alegação de vulnerabilidade.

Modelo de campos a produzir:

| Empresa | Região | Setor | Sinal verificável + URL | Evidência em | Responsável/canal verificado? | Oferta | Status |
|---|---|---|---|---|---|---|---|
| A preencher após pesquisa | - | - | - | - | - | - | Novo |

Os dados de prospects e contatos não devem ser commitados nesta pasta. Armazenar resultados apenas em área privada com proteção adequada, política de retenção e acesso restrito.

## Critérios de ativação

- [x] Skill de prospecção adicionada ao repo privado, em branch de revisão
- [ ] Escolha de Sellbird hosted (conta liberada) ou self-hosted em ambiente isolado
- [ ] Revisão de segurança/privacidade/AGPL e dependências
- [ ] Sellbird conectada e testada (descoberta apenas)
- [ ] Primeiros 10 leads com evidências e revisão
- [ ] Aprovação específica de qualquer campanha de envio

**Independência de produção:** nenhum arquivo desta pasta participa do deploy `site/` via GitHub Actions; não misturar automação comercial com segredos, backups e dados do servidor web.
