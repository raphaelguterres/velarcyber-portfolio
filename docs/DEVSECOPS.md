# Sprint 02 DevSecOps

**Documentation reviewed 5 December 2026.** PR #21 merged into `main` on 2 December Brasília time (`20de11f`). The Sprint 01 CI builds both images from digest-pinned bases and reuses the same images for the Trivy and HTTP checks. PR #19 passed the DevSecOps gate on its current head and remains open for review. SEC-05 still tracks mandatory enforcement. [PR #21](https://github.com/raphaelguterres/velarcyber-website/pull/21) · [PR #19 gate](https://github.com/raphaelguterres/velarcyber-website/actions/runs/47019168974)

`VELAR DevSecOps gate` runs on every pull request. It requires each of the
four checks below to succeed. The workflow uses a hosted runner with a
read-only repository token, private package read permission and no production credentials.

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

## Triagem do Caddy

A triagem da CVE-2026-78661, as evidências e os critérios para
atualização em produção estão no [caso VELAR-SEC-001](VELAR-SEC-001.md).

### Build de homologação

`infra/Dockerfile.caddy-patched` fixa os digests das imagens de build e
runtime do Caddy e recompila o binário com `golang.org/x/net` v0.62.0 e
`github.com/klauspost/compress` v1.20.2 (CVE-2026-116591, negação de serviço
por entrada zstd forjada, reportada pelo Trivy em 11/12/2026).
As imagens do Compose seguem fixadas pelos digests que o gate inspeciona.
Para reproduzir o ensaio em Linux com Docker e Trivy v0.76.2:

```bash
docker build -f infra/Dockerfile.caddy-patched -t velar-caddy:patch-lab infra
docker run --rm --network none velar-caddy:patch-lab caddy build-info
trivy image --image-src docker --scanners vuln --severity HIGH,CRITICAL \
  --ignore-unfixed --exit-code 42 velar-caddy:patch-lab
```

## Imagem privada aprovada por digest

A [execução 43992573304](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43992573304)
construiu a candidata a partir do commit `04c01fdd`, executou Trivy antes e depois
da publicação e testou o digest com Compose, configurações, headers e HTTP.
O pacote foi confirmado como `private` pela API. O filtro continua sendo
HIGH/CRITICAL com correção disponível; não é uma declaração de ausência de todo risco.

```text
ghcr.io/raphaelguterres/velar-caddy-sec001@sha256:3e4d00e6e1a764114247163b4079090ebc2d72b2fcbe40b98b20650fe0df046d
```

Os consumidores usam `packages: read` e login com o token temporário do job.
A publicação futura é manual, restrita ao dono na `main` privada e com
`packages: write` somente no job de build. Depois da integração do workflow:

```bash
gh workflow run caddy-candidate.yml --ref main
```

O workflow não atualiza produção nem altera o digest do Compose automaticamente.
O novo digest exige revisão e os mesmos checks. O arquivo de transporte fica
em artifact privado por sete dias, com hash e image ID. A VPS recebe somente
o arquivo validado por SSH, sem credencial GHCR. Consulte o
[runbook de homologação e rollback](CADDY-CHANGE-RUNBOOK.md).

## GitHub merge enforcement

Em 16/11/2026, a API de proteção de `main` foi consultada novamente e retornou
HTTP 403, exigindo plano elegível. O repositório permaneceu privado. O PR #4
foi revisado e integrado após aprovação dos dois checks; #5 e #6 passaram a
usar `main` como base. Isso não habilitou enforcement automático.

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
