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

## Triagem do Caddy

A triagem da CVE-2026-78661, as evidências e os critérios para
atualização em produção estão no [caso VELAR-SEC-001](VELAR-SEC-001.md).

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
