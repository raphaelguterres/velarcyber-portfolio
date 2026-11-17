# VELAR · Dashboard de pendências de segurança

**Atualizado em 16/11/2026 (BRT)**

| Pendências abertas | Críticas · P0 | Altas · P1 | Planejadas · P2 |
| ---: | ---: | ---: | ---: |
| **10** | **3** | **5** | **2** |

**Foco atual.** Validar o Caddy corrigido por digest no CI da Sprint 02.
A candidata passou no Trivy e no ensaio de HTTPS e rollback no Kali.
O pipeline ainda examina a imagem oficial com o achado aberto.
[PR #5](https://github.com/raphaelguterres/velarcyber-website/pull/5) ·
[Caso VELAR-SEC-001](https://github.com/raphaelguterres/velarcyber-website/blob/ab21e3c9fa43010d8950201463c3a53dd130d077/docs/VELAR-SEC-001.md)

## Pendências e critérios de aceite

| ID | Prioridade | Frente | Pendência | Estado | Próximo passo e evidência de conclusão |
| --- | --- | --- | --- | --- | --- |
| SEC-01 | P0 | Sprint 02 | Caddy corrigido no CI | Em andamento · candidata validada no Kali | Disponibilizar a imagem corrigida por digest. Fixar a referência no Compose e obter aprovação do Trivy e do gate com o mesmo digest. [PR #5](https://github.com/raphaelguterres/velarcyber-website/pull/5) |
| SEC-02 | P0 | Sprint 01 | Atualizar o proxy público | Depende de SEC-01 e revisão | Homologar o certificado de origem, Cloudflare, upstream, logs e rollback com a configuração real. Após revisão, registrar o digest em execução e os checks de saúde em produção. [Caso VELAR-SEC-001](https://github.com/raphaelguterres/velarcyber-website/blob/ab21e3c9fa43010d8950201463c3a53dd130d077/docs/VELAR-SEC-001.md) |
| SEC-03 | P0 | Sprint 04 | Backup externo e recuperação | B2 pendente · timer inativo | Provisionar o bucket privado e a chave restrita. Validar envio Restic e restauração isolada de PostgreSQL e SQLite, medir RPO/RTO e só então ativar o timer. [Runbook B2](BACKUP-B2.md) |
| SEC-04 | P1 | Sprint 01 | Integrar a base de infraestrutura | Em revisão · CI aprovado | Revisar e integrar o PR de Compose, Nginx e Caddy. Confirmar a base dos PRs #5 e #6 após a integração. [PR #4](https://github.com/raphaelguterres/velarcyber-website/pull/4) |
| SEC-05 | P1 | Sprint 02 | Exigir o gate na branch principal | Bloqueio de plano documentado | Confirmar a elegibilidade do repositório privado. Com a regra aplicada, demonstrar que um PR com o gate reprovado não pode ser integrado pelo fluxo normal. [PR #5](https://github.com/raphaelguterres/velarcyber-website/pull/5) |
| SEC-06 | P1 | Sprint 03 | Detecção contínua no Wazuh | Fluxo validado · depende do Kali | Definir onde hospedar Manager, Indexer e Dashboard com acesso privado. Demonstrar ingestão e alerta com o Kali desligado. [PR #6](https://github.com/raphaelguterres/velarcyber-website/pull/6) |
| SEC-07 | P1 | Sprint 03 | Logs no painel administrativo | Validação de acesso pendente | Confirmar atualização dos logs sanitizados com sessão de admin e bloqueio para sessão comum e visitante. Registrar evidência sem dados de clientes. [PR #6](https://github.com/raphaelguterres/velarcyber-website/pull/6) |
| SEC-08 | P1 | Sprint 01 | Hardening do portal e isolamento do PostgreSQL | A verificar | Inventariar portas, redes, permissões e versões de imagem. Demonstrar que o banco só é acessível aos serviços autorizados. [Roadmap](ROADMAP.md) |
| SEC-09 | P2 | Sprint 05 | Threat model e segurança da aplicação | Planejada | Modelar os fluxos do site e do portal com STRIDE. Revisar controles OWASP e testar autenticação, autorização e rate limiting em homologação. Registrar riscos e correções. [Roadmap](ROADMAP.md) |
| SEC-10 | P2 | Sprint 05 | Revisar proteção na borda | Planejada | Revisar CSP, regras WAF e autenticação da origem. Validar os fluxos legítimos e registrar o procedimento de rollback. [Roadmap](ROADMAP.md) |

<details>
<summary>Evidências já registradas</summary>

- **Sprint 01.** O PR #4 passou nas checagens de baseline e stack local e segue aberto para revisão. [PR #4](https://github.com/raphaelguterres/velarcyber-website/pull/4)
- **Sprint 02.** Gitleaks, Semgrep e testes de configuração passaram. O Trivy e o gate reprovaram por causa da imagem oficial do Caddy. A candidata passou localmente com o filtro HIGH/CRITICAL para achados com correção disponível. [PR #5](https://github.com/raphaelguterres/velarcyber-website/pull/5)
- **Sprint 03.** Dois HTTP 502 chegaram ao Wazuh antes e depois da rotação do log do Caddy. Em outro ensaio, cinco alertas ficaram pesquisáveis no Indexer com mediana de 7,08 s. Cinco autenticações SSH autorizadas foram correlacionadas do journald ao Indexer. O CI de telemetria passou e o PR segue aberto. [PR #6](https://github.com/raphaelguterres/velarcyber-website/pull/6)
- **Sprint 04.** O runbook registra backup local e verificação de integridade. Em 16/11, o timer de upload externo estava desabilitado e inativo na VPS. [Runbook B2](BACKUP-B2.md)

</details>

Na próxima revisão, atualize os totais, registre a data e acrescente o
link da evidência de cada pendência concluída.
