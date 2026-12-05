# VELAR Cyber | Diário de engenharia de segurança

**Revisão documental de 05/12/2026.** Em 02/12, horário de Brasília, o PR #21 foi integrado à `main` para corrigir as imagens do CI do Sprint 01. Em 05/12, o reboot autorizado confirmou a recuperação automática do Zabbix, com uma leitura nova no Escritório em 77 s após o boot. [CI](DEVSECOPS.md) · [Case de continuidade](CASE-CONTINUIDADE-ZABBIX.md)

Este diário registra decisões, testes e pendências por etapa. O site é público.
O repositório de trabalho e os links de PR e CI são privados. A seção «Caso para
portfólio» pode ser compartilhada como texto independente.

| Marco | Decisão e controle | Validação e resultado | Evidência |
| --- | --- | --- | --- |
| 01 · 16/11/2026 | Separar o laboratório da VPS. Caddy e Nginx em Compose, sem root, com filesystem somente leitura e imagens fixadas por digest. | A validação de configuração e o smoke test HTTP passaram no CI. | [PR 4](https://github.com/raphaelguterres/velarcyber-website/pull/4) · [CI](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43962531481) |
| 02 · 16/11/2026 | Verificar segredos, código próprio, imagens e configuração a cada PR. | Gitleaks, Semgrep e testes passaram. Nginx slim eliminou três achados em libxslt. O CVE do Caddy do laboratório manteve o gate vermelho. | [PR 5](https://github.com/raphaelguterres/velarcyber-website/pull/5) · [CI](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43964361933) |
| 03 · 16/11/2026 | Isolar a telemetria de acesso do proxy e criar uma regra Wazuh para HTTP 5xx. | No Docker local, uma falha controlada de upstream gerou HTTP 502 após um HTTP 200. Os eventos JSON passaram no teste de privacidade. No Manager isolado, o Wazuh classificou 200 no nível 0 e 502 no nível 7. A coleta contínua e a indexação central na VPS ainda precisam de validação. | [PR 6](https://github.com/raphaelguterres/velarcyber-website/pull/6) · [Runbook](OBSERVABILITY.md) |
| 04 — 17/11/2026 | Avaliar a exposição da VPS à SSHole (CVE-2026-123158). | O pacote OpenSSH do Ubuntu 24.04 está fora do escopo da CVE. A checagem no host confirmou glibc e PAM. Em uma conexão do PC autorizado, o servidor ofereceu apenas autenticação por chave e o acesso administrativo funcionou. | [Registro técnico](SSHOLE-CVE-2026-123158.md) |

## Evolução de produção e recuperação

| Data | O que mudou | Evidência |
| --- | --- | --- |
| 16/11 | Caddy corrigido promovido após ensaio de TLS e rollback. O portal privado passou no aceite do painel administrativo com logs sanitizados. | [Caso Caddy](VELAR-SEC-001.md) · [Aceite do portal](https://github.com/raphaelguterres/velar-security-portal/blob/main/docs/PRODUCTION-SECURITY-LOGS.md) |
| 17/11 | Primeiro envio agendado para B2, teste funcional do portal sobre o banco restaurado e homologação do deploy estático manual no GitHub Actions. | [Recuperação](RECOVERY-VALIDATION.md) · [Release](STATIC-RELEASE-20261117.md) |
| 18/11 | Restauração direta do B2 no PC e em Ubuntu limpo, com validação de hashes, papel restrito do portal, HTTPS de laboratório e lead fictício. | [Registro do Ubuntu limpo](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo) |

[Histórico técnico consolidado](../CHANGELOG.md)

## Caso para portfólio

Modelei e validei a infraestrutura de um site institucional com proxy reverso,
servidor web estático e um pipeline de segurança por PR. Em laboratório,
reproduzi uma indisponibilidade entre o proxy e o servidor web. O proxy
registrou HTTP 502 com dados suficientes para triagem e sem URL, cabeçalhos ou
IP do visitante no log de acesso destinado ao monitoramento. As checagens de
imagens do pipeline também identificaram um risco de dependência e mantiveram
o PR com check reprovado enquanto o achado seguia aberto.

Também ensaiei a recuperação em um Ubuntu preparado do zero. Restaurei os bancos e os arquivos do site a partir de um backup externo criptografado, recriei a senha do papel restrito do portal e confirmei que uma senha incorreta era recusada. Por HTTPS de laboratório, a API recebeu um envio fictício e gravou o registro numa cópia descartável. O próximo teste de continuidade é validar a troca e a reversão de DNS/TLS público em outra origem.

Site institucional: [velarcyber.com](https://velarcyber.com).
