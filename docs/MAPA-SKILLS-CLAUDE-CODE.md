# Mapa de skills do Claude Code — Velar Cyber

Referência rápida das skills e plugins instalados no Claude Code deste projeto: o que cada uma faz, quando usar e em que ordem encaixam num trabalho de segurança. Serve de mapa mental para não perder a estrutura.

Atualizado em 2026-12-11.

## Mapa mental

```mermaid
mindmap
  root((Claude Code<br/>Velar Cyber))
    Processo · superpowers
      brainstorming
      writing-plans
      executing-plans
      test-driven-development
      systematic-debugging
      verification-before-completion
      requesting-code-review
      receiving-code-review
      finishing-a-development-branch
      using-git-worktrees
    Segurança · Trail of Bits
      Entender
        audit-context-building
        sharp-edges
      Encontrar
        static-analysis semgrep
        static-analysis codeql
        insecure-defaults
        supply-chain-risk-auditor
        agentic-actions-auditor
        differential-review
      Confirmar
        fp-check
        variant-analysis
      Prevenir
        semgrep-rule-creator
      Reportar
        cvss-scoring
        sarif-parsing
    Qualidade · nativas
      code-review
      security-review
      simplify
    Python
      modern-python
    Plataforma · Vercel
      deploy
      env
      status
      vercel-firewall
    MCPs do projeto
      velar-operacoes
      velar-zabbix-recovery
```

## Fluxo de uma auditoria

A ordem importa mais do que a ferramenta. Um auditor sênior entende o código primeiro, procura depois, confirma antes de reportar e transforma cada achado numa regra que impede a volta do bug.

```mermaid
flowchart LR
  A[1. Entender<br/>audit-context-building<br/>sharp-edges] --> B[2. Encontrar<br/>semgrep · insecure-defaults<br/>supply-chain · diff-review]
  B --> C[3. Confirmar<br/>fp-check]
  C --> D[4. Expandir<br/>variant-analysis]
  D --> E[5. Corrigir<br/>TDD + verification]
  E --> F[6. Prevenir<br/>semgrep-rule-creator<br/>regra no CI]
  F --> G[7. Reportar<br/>cvss-scoring<br/>sarif-parsing]
```

## Trail of Bits (segurança)

Marketplace: `trailofbits` (`https://github.com/trailofbits/skills.git`). Instaladas no escopo de usuário.

| Etapa | Skill | O que faz | Onde usar na Velar |
|---|---|---|---|
| Entender | `audit-context-building` | Lê o código função por função e registra o que cada uma assume, garante e de que depende. | Antes de auditar os MCPs de `infra/` e os scripts de `deploy/`. |
| Entender | `sharp-edges` | Aponta APIs e configurações fáceis de usar errado. | Ferramentas MCP destrutivas, como a restauração do Zabbix. |
| Encontrar | `static-analysis:semgrep` | Scan Semgrep com regras escolhidas pelas linguagens do repositório; saída em SARIF. | Rodar local antes do push; o CI já roda o Semgrep em `devsecops.yml`. |
| Encontrar | `static-analysis:codeql` | Análise de fluxo de dados (taint) entre funções. | Python e JS, quando um bug depender de várias chamadas. Exige o CodeQL instalado. |
| Encontrar | `insecure-defaults` | Senhas padrão, segredos de reserva, configurações que liberam quando falham, crypto fraca, debug exposto. | `compose.*.yml`, `Caddyfile`, `nginx.conf`, Wazuh, Grafana. |
| Encontrar | `supply-chain-risk-auditor` | Avisos de segurança por versão, pacotes abandonados, scripts de instalação. | `requirements-*.txt`, imagens base dos Dockerfiles. Complementa o Trivy. |
| Encontrar | `agentic-actions-auditor` | Injeção de prompt em workflows do GitHub Actions que chamam agentes de IA. | Só quando algum workflow usar Claude Code Action, Codex ou similar. |
| Encontrar | `differential-review` | Revisão de segurança de um diff, com raio de impacto e cobertura de testes. | Toda branch antes do merge. |
| Confirmar | `fp-check` | Prova se um achado é real ou falso positivo, com evidência. | Depois de qualquer scan, antes de virar pendência. |
| Expandir | `variant-analysis` | Procura o mesmo bug em outros lugares do código. | Logo após confirmar um achado. |
| Prevenir | `semgrep-rule-creator` | Cria regra Semgrep própria, com testes primeiro. | Acrescentar em `.github/semgrep.yml`. |
| Reportar | `cvss-scoring` | Gera o vetor CVSS v4.0 a partir da descrição do achado. | Relatórios a clientes e priorização do backlog. |
| Reportar | `static-analysis:sarif-parsing` | Junta, filtra e remove duplicados de resultados SARIF. | Consolidar Semgrep, CodeQL e outros scanners. |
| Python | `modern-python` | Padroniza projetos com uv, ruff e ty. | Scripts e MCPs Python de `infra/`. |

## Superpowers (processo de engenharia)

| Skill | Quando usar |
|---|---|
| `brainstorming` | Antes de criar qualquer coisa nova: feature, documento, plano. |
| `writing-plans` | Quando há requisitos para uma tarefa de vários passos. |
| `executing-plans` / `subagent-driven-development` | Executar o plano, sozinho ou com subagentes. |
| `test-driven-development` | Antes de escrever código de feature ou correção. |
| `systematic-debugging` | Diante de qualquer bug ou teste falhando, antes de propor correção. |
| `verification-before-completion` | Antes de dizer que algo está pronto: evidência antes de afirmação. |
| `requesting-code-review` / `receiving-code-review` | Pedir revisão e avaliar comentários com rigor técnico. |
| `using-git-worktrees` | Isolar trabalho sem bagunçar a branch atual. |
| `finishing-a-development-branch` | Decidir como integrar quando tudo passou. |

## Nativas do Claude Code

| Skill | Para quê |
|---|---|
| `/code-review` | Bugs de correção no diff atual ou num PR. |
| `/security-review` | Revisão de segurança das mudanças pendentes. |
| `/simplify` | Limpeza e simplificação do código alterado. |

## Plataforma e MCPs

- **Vercel:** `deploy`, `env`, `status`, `vercel-firewall`, `vercel-cli` e outras, para o deploy do site.
- **MCPs do projeto:** `velar-operacoes` (pendências do roadmap, disponibilidade do site) e `velar-zabbix-recovery` (verificação e restauração de backup do Zabbix). Documentados em `infra/MCP-OPERACOES.md` e `infra/MCP-ZABBIX-RECOVERY.md`.

## Ferramentas necessárias

| Ferramenta | Versão | Como instalar | Usada por |
|---|---|---|---|
| uv | 0.13.14 | `winget install --id astral-sh.uv -e` | `modern-python`, instalação do Semgrep |
| Semgrep | 1.189.0 | `uv tool install semgrep` | `semgrep`, `semgrep-rule-creator`, `variant-analysis` |
| CodeQL | não instalado | CLI do GitHub CodeQL | `static-analysis:codeql` |

O CI fixa o Semgrep em 1.185.0 (`.github/workflows/devsecops.yml`). Manter a versão local alinhada evita resultados diferentes entre a máquina e o pipeline.

## Reinstalar em outra máquina

```powershell
claude plugin marketplace add https://github.com/trailofbits/skills.git
```

```powershell
'static-analysis','differential-review','insecure-defaults','sharp-edges','supply-chain-risk-auditor','agentic-actions-auditor','fp-check','variant-analysis','audit-context-building','semgrep-rule-creator','cvss-scoring','modern-python' | ForEach-Object { claude plugin install "$_@trailofbits" --scope user }
```

```powershell
winget install --id astral-sh.uv -e
```

```powershell
uv tool install semgrep
```

Depois de instalar, abra uma sessão nova do Claude Code para as skills carregarem.

## Lições para o caminho de sênior

1. **Contexto antes de caça.** Achar bug em código que você não entende gera falso positivo e relatório fraco.
2. **Todo achado precisa de prova.** `fp-check` antes de reportar; um relatório sem falso positivo vale mais que um relatório longo.
3. **Um bug raramente está sozinho.** Depois de confirmar um, procure as variantes.
4. **Corrigir não basta; impeça a volta.** Cada classe de bug vira uma regra Semgrep no CI.
5. **Severidade com método.** CVSS dá uma linguagem comum com cliente e time; "parece grave" não dá.
6. **Revise o diff, não só o repositório.** A maioria das vulnerabilidades entra por mudanças pequenas.
