# Supply Chain Risk Report — `infra`

**Scanned:** `C:\workspace\velarcyber-lockfile\infra`  
**Manifests read:** `requirements-mcp-operacoes.lock.txt`, `requirements-mcp-operacoes.txt`  
**Scanned at:** 2026-12-12T01:36:00+00:00  
**Direct dependencies:** 30 (PyPI 30)

## Summary

- **No known advisory affects any of the 30 direct dependencies**, checked at the versions this project resolves.
- Transitive dependencies were **not examined**: no lockfile resolves the transitive tree (package-lock.json, uv.lock, or a go 1.17+ go.mod).
- 2 of 30 dependencies carry at least one finding, 2 of which reach production.
- Weakest coverage: **Install-time script execution**, established for 0 of 30; the Coverage section lists every criterion.

## Production dependencies

30 dependencies are declared as runtime dependencies and ship in the built artifact. Advisory status is given for every one, clean or not.

| Dependency | Version | Advisories | Other findings |
|---|---|---|---|
| `annotated-types` | 0.8.0 | none known | — |
| `anyio` | 4.16.0 | none known | — |
| `attrs` | 26.1.0 | none known | — |
| `certifi` | 2026.11.20 | none known | — |
| `cffi` | 2.1.1 | none known | — |
| `click` | 8.5.1 | none known | — |
| `cryptography` | 51.0.1 | none known | — |
| `h11` | 0.16.0 | none known | — |
| `httpcore` | 1.0.9 | none known | — |
| `httpx` | 0.29.0 | none known | — |
| `httpx-sse` | 0.4.3 | none known | — |
| `idna` | 3.22 | none known | — |
| `jsonschema` | 4.26.0 | none known | — |
| `jsonschema-specifications` | 2025.9.1 | none known | — |
| `mcp` | 1.30.0 | none known | — |
| `pycparser` | 3.12 | none known | — |
| `pydantic` | 2.14.4 | none known | — |
| `pydantic-core` | 2.50.5 | none known | — |
| `pydantic-settings` | 2.16.4 | none known | — |
| `pyjwt` | 2.15.1 | none known | — |
| `python-dotenv` | 1.2.4 | none known | — |
| `python-multipart` | 0.0.34 | none known | — |
| `pywin32` | 312 | none known | — |
| `referencing` | 0.37.0 | none known | — |
| `rpds-py` | 2026.9.1 | none known | — |
| `sse-starlette` | 3.7.1 | none known | — |
| `starlette` | 1.10.0 | none known | — |
| `typing-extensions` | 4.16.0 | none known | — |
| `typing-inspection` | 0.4.5 | none known | — |
| `uvicorn` | 0.56.0 | none known | — |

## Findings

No dependency was flagged on these criteria.

## Upstream repository and CI hygiene — OpenSSF Scorecard

These criteria describe each dependency's own repository, not the audited
project. Remediation, where any exists, is upstream.

### Reaches production

| Dependency | Version | Weekly downloads | Findings |
|---|---|---|---|
| `cffi` | 2.1.1 | — | Binary-Artifacts scores 9/10 (below 10) |
| `pywin32` | 312 | — | Binary-Artifacts scores 8/10 (below 10) |

## Transitive advisories

Not examined: no lockfile resolves the transitive tree (package-lock.json, uv.lock, or a go 1.17+ go.mod). Commit a lockfile to close this gap.

## Informational

Measured, not flagged.

- **CI token permissions**: median 0/10 across 20 scored dependencies; 11 score below 6. Not flagged — this measures whether CI workflows declare least-privilege tokens, which tracks project maturity rather than the likelihood of malicious code being published.
- **Changes reviewed by a second person**: median 5/10 across 19 scored dependencies; 11 score below 6. Not flagged — this measures the share of recent commits reviewed by a second person, which is low for most small single-maintainer projects and largely restates publisher concentration.
- **Publish provenance**: not determinable for any dependency in this project.
- **Security policy published**: 21 of 30 publish a security policy.
  Without: `annotated-types`, `cffi`, `cryptography`, `h11`, `httpcore`, `httpx`, `httpx-sse`, `pywin32`, `sse-starlette`
- **Download volume**: not determinable for any dependency in this project.

## Coverage

What was and was not measured, per criterion.

| Criterion | Tier | Assessed | Flagged | Not assessable |
|---|---|---|---|---|
| Known advisories | A | 30/30 | 0 | 0 |
| Deprecated or yanked | A | 30/30 | 0 | 0 |
| Repository archived | A | 30/30 | 0 | 0 |
| Maintenance activity | A | 30/30 | 0 | 0 |
| Publisher concentration | B | 0/30 | 0 | 30 |
| Install-time script execution | B | 0/30 | 0 | 30 |
| Dangerous CI workflow | scorecard | 20/30 | 0 | 10 |
| CI token permissions | scorecard | 20/30 | 0 | 10 |
| Checked-in binaries | scorecard | 20/30 | 2 | 10 |
| Changes reviewed by a second person | scorecard | 19/30 | 0 | 11 |
| Publish provenance | info | 0/30 | 0 | 30 |
| Security policy published | info | 30/30 | 0 | 0 |
| Download volume | info | 0/30 | 0 | 30 |

## Not assessable

**Checked-in binaries**

- 10 dependencies — OpenSSF Scorecard has no report for this repository: `certifi`, `click`, `httpx-sse`, `mcp`, `pydantic-settings`, `python-multipart` and 4 more

**Changes reviewed by a second person**

- 10 dependencies — OpenSSF Scorecard has no report for this repository: `certifi`, `click`, `httpx-sse`, `mcp`, `pydantic-settings`, `python-multipart` and 4 more
- 1 dependency — Scorecard could not evaluate Code-Review (score -1): `referencing`

**Dangerous CI workflow**

- 10 dependencies — OpenSSF Scorecard has no report for this repository: `certifi`, `click`, `httpx-sse`, `mcp`, `pydantic-settings`, `python-multipart` and 4 more

**Download volume**

- 30 dependencies — PyPI's download counters are disabled and return -1: `annotated-types`, `anyio`, `attrs`, `certifi`, `cffi`, `click` and 24 more

**Install-time script execution**

- 30 dependencies — install-time execution depends on whether a wheel or an sdist is installed, which this collector does not determine: `annotated-types`, `anyio`, `attrs`, `certifi`, `cffi`, `click` and 24 more

**Publish provenance**

- 30 dependencies — PyPI publish attestations are not read by this collector: `annotated-types`, `anyio`, `attrs`, `certifi`, `cffi`, `click` and 24 more

**Publisher concentration**

- 30 dependencies — PyPI publishes no upload ACL, so who can publish this package is not observable: `annotated-types`, `anyio`, `attrs`, `certifi`, `cffi`, `click` and 24 more

**CI token permissions**

- 10 dependencies — OpenSSF Scorecard has no report for this repository: `certifi`, `click`, `httpx-sse`, `mcp`, `pydantic-settings`, `python-multipart` and 4 more

## Method and caveats

- cache directory ownership was not verified: os.getuid is POSIX-only, so a cache at C:\Users\rapha\AppData\Local\Temp\supply-chain-risk-auditor-cache owned by another user would not be detected on this platform. Keep the cache under your own user profile, or pass --cache with a private path.
- Repository-level criteria (archived, maintenance activity, security policy, and the Scorecard checks) describe the source repository rather than the package. 30 dependencies resolve to 29 distinct repositories, so one repository can appear as several findings. Shared: github.com/pydantic/pydantic
- Optional tooling detected: npm, pip-audit. Not installed, so not used: bundler-audit, cargo-audit, osv-scanner.
- pip-audit agreed with OSV on all 30 Python dependencies at their resolved versions.
- Direct dependencies only. Advisories attach to the package that ships the affected code, so an umbrella package can look clean while its components are not — rails 5.0.0 reports 0 advisories where actionpack 5.0.0 reports 10. Transitive dependencies were not examined: no lockfile resolves the transitive tree (package-lock.json, uv.lock, or a go 1.17+ go.mod).
- HTTP sources: 92 fetched, 50 served from cache (oldest 0.0h old), 0 refetched as stale, 0 unavailable offline, 0 errors.

## Análise complementar (julgamento, não medição)

- A primeira rodada, sem lockfile, mediu `mcp` 2.3.0, versão fora do intervalo `<2` declarado. Esta rodada mede as versões fixadas em `infra/requirements-mcp-operacoes.lock.txt`, incluindo `mcp` 1.30.0.
- O lockfile é um arquivo de requisitos com versões exatas e hashes. Por isso o coletor trata os 30 pacotes como diretos, e a linha "transitive dependencies were not examined" não se aplica: as dependências indiretas do `mcp` e do `httpx` estão entre os 30 avaliados.
- Os dois achados do Scorecard (`cffi` 9/10 e `pywin32` 8/10 em Binary-Artifacts) descrevem binários versionados nos repositórios desses projetos. A correção, se houver, é no projeto de origem; nenhuma ação é necessária aqui.
- A instalação com `pip install --require-hashes -r infra/requirements-mcp-operacoes.lock.txt` recusa qualquer pacote cujo hash difira do registrado.
