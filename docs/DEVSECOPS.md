# Sprint 02 DevSecOps

`VELAR DevSecOps gate` runs on every pull request. It requires each of the
four checks below to succeed. The workflow uses a hosted runner with a
read-only repository token and no production credentials.

| Check | Coverage and failure policy |
| --- | --- |
| Gitleaks | Scans the commits introduced by the PR and the checked-out tree. Findings fail the job and values are redacted. A generated synthetic credential checks that detection works before either scan. |
| Semgrep CE | Scans first-party JavaScript in `site/` and Python in `deploy/` against the repository's local rules for dynamic code evaluation and shell invocation. Findings and scanner errors fail the job. |
| Trivy | Scans the exact image digests resolved from `infra/compose.sprint01.yml`. A HIGH or CRITICAL finding with an available fix, an unpinned image, or a scanner error fails the job. |
| Configuration and deployment tests | Runs the deployment regression suite and validates Compose, Nginx, Caddy, the loopback listener and HTTP responses. |

Review image upgrades by changing the tag and digest together, then rerun the
checks. The image gate currently covers fixable findings in selected severity
levels. The Semgrep rules cover the constructs listed above. Revisit their
coverage as the application grows.

## Triagem do Caddy — 16/11/2026

O job do Trivy baixou a base de vulnerabilidades e examinou os dois digests
do laboratório. O Nginx Alpine slim passou no filtro. No Caddy 2.11.9,
o Trivy encontrou CVE-2026-78661 (HIGH) em `golang.org/x/net` v0.60.0.
O advisory do Go registra a correção em v0.62.0. Na data da triagem, a
release oficial mais recente do Caddy era v2.11.9. Na VPS, `caddy build-info`
confirmou a mesma versão da dependência no proxy público. A verificação
foi somente leitura. A presença da dependência no binário indica a
necessidade de avaliar e atualizar a imagem.

O Trivy agora usa o código de saída 42 para resultados bloqueantes. O
workflow diferencia o achado de segurança de uma falha de execução. Ambos
mantêm o job e o gate em falha. A validação local cobriu sucesso, achado,
erro do scanner e referência sem digest.

### Build de homologação

`infra/Dockerfile.caddy-patched` fixa os digests das imagens de build e
runtime do Caddy e recompila o binário com `golang.org/x/net` v0.62.0.
As imagens do Compose seguem fixadas pelos digests que o gate inspeciona.
Para reproduzir o ensaio em Linux com Docker e Trivy v0.76.2:

```bash
docker build -f infra/Dockerfile.caddy-patched -t velar-caddy:patch-lab infra
docker run --rm --network none velar-caddy:patch-lab caddy build-info
trivy image --image-src docker --scanners vuln --severity HIGH,CRITICAL \
  --ignore-unfixed --exit-code 42 velar-caddy:patch-lab
```

Na primeira build, o binário copiado ficou com `cap_net_bind_service`
efetiva e falhou ao rodar com `cap_drop: ALL`. O Dockerfile remove a
capability do arquivo. O proxy do laboratório escuta em 8080 e o
Compose mantém o usuário sem root, a raiz somente leitura e todas as
capabilities desabilitadas.

Na build final no Kali, `caddy build-info` confirmou o módulo efetivo
v0.62.0. O Trivy registrou zero achados HIGH/CRITICAL com correção
disponível nos componentes Alpine e Go. O `test-sprint01.sh` passou
com a candidata em uma cópia temporária do Compose e confirmou a
configuração dos proxies, o bind em loopback, os cabeçalhos e as
respostas HTTP esperadas. A imagem foi construída e testada localmente.

Para trocar a imagem no Compose, use um digest de uma release oficial
corrigida ou de uma build revisada em registry privado. Rode o Trivy e o
teste do laboratório com a mesma candidata antes de aprovar a troca.
O patch do proxy público requer validação em homologação e um plano de
volta para o digest anterior.

- [Execução original do Trivy](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43964361933/job/133639762791)
- [Advisory do Go GO-2026-6860](https://pkg.go.dev/vuln/GO-2026-6860)
- [Release oficial Caddy v2.11.9](https://github.com/caddyserver/caddy/releases/tag/v2.11.9)


## GitHub merge enforcement

The private personal repository can run Actions, but GitHub currently rejects
branch protection and ruleset configuration with HTTP 403. Review the four
checks and the gate before merging. A failing check reports failure on the PR.
GitHub-side enforcement requires GitHub Pro for a personal private repository
or an eligible organization plan. Once available and after the gate workflow is
on `main`, configure the branch rule to require a pull request and the
`VELAR DevSecOps gate` check from GitHub Actions. Review bypass settings so the
policy applies to the intended maintainers.

GitHub CodeQL on private repositories requires an eligible organization with
GitHub Code Security enabled. Semgrep CE supplies the current SAST job and
runs with checked-in rules, metrics disabled and no Semgrep account.

- [GitHub code scanning eligibility](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning)
- [GitHub protected branch eligibility](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
