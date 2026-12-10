# Release estática — continuidade e backup

**Revisão documental de 05/12/2026.** Às 03h32 de Brasília, a home e o relatório público retornaram HTTP 200 com os marcadores esperados. A última publicação descrita por este registro é o release de 17/11. [Demonstração e escopo](DEMONSTRACAO-DEFESA-VELAR.md)

**Data:** 17/11/2026 (BRT) · **Escopo:** site institucional em `/srv/velar-v2`.

## Mudança

A versão mobile e a seção de diagnóstico já presentes na VPS foram reconciliadas no repositório privado. A nova seção “Segurança protege. Recuperação mantém o negócio.” explica revisão preventiva, backup externo e teste de restauração. A copy informa que a reconstrução completa da VPS segue em andamento. O conteúdo público não inclui credenciais, logs, dados de clientes ou backups.

PRs [#12](https://github.com/raphaelguterres/velarcyber-website/pull/12) e [#13](https://github.com/raphaelguterres/velarcyber-website/pull/13) integrados. O segundo preservou exatamente os bytes da fonte na VPS após uma normalização de quebras de linha no transporte. Três workflows passaram no head de cada PR: Private site checks, Sprint 01 infrastructure checks e VELAR DevSecOps.

## Publicação e aceite

O helper de deploy do workflow ainda não estava instalado na VPS. A publicação foi manual, restrita a `index.html` e ao novo `continuity.css`, com verificação do hash anterior e cópia de rollback antes da troca atômica. Não houve reinício de Caddy, Nginx, Docker, portal ou banco.

| Arquivo | SHA-256 anterior | SHA-256 publicado |
| --- | --- | --- |
| `index.html` | `d26f0ef7d3f37fd5e049ccd19f087f468cc08a45d16ded13dac2796c51cb2c83` | `223b857ff835ad6bf6744f9cd3fec0c38554b05a740a1613878c68945de14396` |
| `continuity.css` | inexistente | `9c13101c6db2e936fd1f32cf023ed10ce1fd8fafbd83a6dd2879f3f902b6da81` |

O script retornou `STATIC_RELEASE_OK` depois de comparar os dois arquivos com as respostas do Nginx em loopback. A checagem externa a partir do PC retornou HTTP 200 para a página com query nova, CSS, relatório demonstrativo e `/api/lead/health`. O HTML público contém `id="continuidade"` e a referência ao CSS. Não foi enviado um lead real nem feito ensaio visual mobile nesta rodada.

**Rollback:** índice anterior em `/var/backups/velar/site-deploy/20261117-continuity/index.html` (diretório root-only). Se for necessário reverter, confirmar seu SHA-256, substituir o índice e remover apenas `continuity.css`; testar hash HTTP em loopback e HTTPS público. O backup local da release é distinto do Restic/B2. A instalação e a homologação do helper ocorreram depois, conforme o registro a seguir.

## Homologação posterior do GitHub Actions no mesmo dia

Após a publicação manual, o helper root-owned e a conta restrita foram instalados na VPS. O [run de status](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) passou. O [run de publicação](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) implantou os 36 arquivos estáticos da `main` como release `44138016819-1` e confirmou Nginx em loopback e HTTPS público pela Cloudflare. O helper reportou `READY` para essa release e existe manifest de rollback em `/var/backups/velar/site-deploy/44138016819-1/manifest.json`. De outro cliente, página, `continuity.css`, relatório de exemplo e `/api/lead/health` responderam HTTP 200. O rollback real da nova release não foi acionado, pois o site está saudável; seu fluxo foi testado de forma isolada. Em 18/11, o status confirmou a release ativa e a correspondência entre o baseline e a resposta do Nginx. O [ensaio posterior em Ubuntu limpo](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo) validou a reconstrução isolada a partir do B2.
