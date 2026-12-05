# VELAR-SEC-001 — Correção da dependência do proxy Caddy

**Revisão documental de 05/12/2026.** Este caso registra a correção de novembro. Os achados OpenSSL de dezembro e a correção do CI do Sprint 01 estão no [roadmap](ROADMAP.md#phase-06--application--supply-chain-security--pending).

| Campo | Registro |
| --- | --- |
| Responsável | Raphael Guterres — VELAR |
| Data | 16/11/2026, horário de Brasília |
| Origem | Trivy no GitHub Actions da Sprint 02 |
| Classificação | Gestão de vulnerabilidade; possível impacto de disponibilidade |
| Achado | CVE-2026-78661 / GO-2026-6860, HIGH reportado pelo scanner |
| Estado | **Remediação aplicada e verificada em produção às 22:14 BRT** |
| Mudança | `20261117T011148Z-bcd2d50b` |

## Identificação e decisão

Identifiquei `golang.org/x/net` v0.60.0 no Caddy usado pelo laboratório e
confirmei a mesma dependência no proxy público usando `caddy build-info`.
O advisory do Go descreve alocações quadráticas no parser HTML e aponta
v0.62.0 como correção. A presença da dependência foi comprovada; alcance do
parser pelas rotas públicas, exploração histórica e eventual impacto anterior
não foram determinados nesta análise. Não classifiquei o caso como invasão.

Mantive o gate bloqueado e separei um achado de segurança de uma falha de
execução da ferramenta. Ambos reprovam o pipeline. Como a release oficial
consultada era a 2.11.9, preparei uma build dessa versão com o override
`golang.org/x/net@v0.62.0`, mantendo builder e runtime fixados por digest.

A primeira candidata de laboratório encontrou uma incompatibilidade com
`cap_drop: ALL`: o binário tinha uma file capability de bind em porta baixa.
Removi essa capability e repeti o scan e os testes, preservando os controles
do laboratório. O proxy de produção mantém seu modelo anterior de root e host
networking; a mudança de arquitetura desse proxy exige um ensaio separado.

## Caminho até a aprovação

| Etapa | Evidência e decisão |
| --- | --- |
| Triagem inicial | Trivy identificou o achado HIGH corrigível; Nginx slim passou após resolver os achados em libxslt. |
| Laboratório Kali | Candidata com x/net v0.62.0 passou no filtro HIGH/CRITICAL com correção disponível e nos testes de Compose/HTTP. |
| HTTPS e rollback no Kali | Mesmo certificado de laboratório após troca; upstream indisponível gerou 502; retorno à imagem anterior recuperou 200. |
| Build no CI | Run 43992573304 construiu, escaneou, publicou como pacote privado, verificou a visibilidade e testou o digest publicado com hardening. |
| Transporte | Artifact privado baixado com autenticação; SHA-256 do arquivo conferido antes da importação. Nenhuma credencial GHCR foi enviada à VPS. |
| Homologação real | Cópias privadas dos certificados Let's Encrypt existentes; dois hostnames validados; site/API 200, rota ausente 404, falha 502 e rollback 200. |
| Gate final | No SHA 90fb559, Gitleaks, Semgrep, Trivy e configuração/deploy passaram. Os 19 testes do diretório deploy passaram; site e Compose também. |
| Produção | Candidata promovida às 22:14 BRT. Certificados/conteúdo preservados, origem e Cloudflare 200; acesso direto externo à origem 403. |

No primeiro ensaio de transporte, o helper recusou a diferença entre o ID
reportado pelo Docker do CI e o ID reportado pelo containerd da VPS. Conferi
os hashes da configuração, das sete camadas e do manifesto OCI exportado,
e comparei camadas e configuração depois da importação. A diferença era de
representação: o CI usava o digest da configuração e a VPS apresentava o
manifesto exportado. Não autorizei exceção baseada apenas na tag.

Um teste de rollback também falhou inicialmente no runner Linux porque a
fixture temporária não pertencia a root. Isolei essa pré-condição no teste de
ordenação e validei a suíte em Linux sem root. O gate só foi aprovado depois
da correção; nenhuma falha de teste foi ignorada.

## Identidade da imagem e procedência

| Objeto | SHA-256 |
| --- | --- |
| Arquivo transportado | `208642e8182b8eb353e831afe391698985c00940f7b11ebe5684bdd859cde5de` |
| Configuração OCI / ID do CI | `8ee7a1276a59103a90d14442fc7947677adaf952d9d0086d806f3663e471160c` |
| Manifesto exportado / ID em execução na VPS | `f50128ccc65c87b774a2686f0d8c790cc09cad50b2c50e9e37fe948fe0aa951b` |
| Manifesto do pacote privado GHCR | `3e4d00e6e1a764114247163b4079090ebc2d72b2fcbe40b98b20650fe0df046d` |

O Compose fixa `ghcr.io/raphaelguterres/velar-caddy-sec001` pelo digest GHCR
acima. O manifesto do registry usa representação de camadas diferente do
export; seu hash não foi recalculado a partir do tar. O vínculo entre digest
do registry, configuração e arquivo exportado vem da mesma execução autenticada
do CI. O helper verifica os hashes do export e a identidade importada.

## Mudança, recuperação e resultado

Antes de parar o proxy, preservei configuração, volumes de certificados e o
container anterior. O helper armou um processo independente pelo systemd para
recuperar o anterior após 180 segundos se a mudança não registrasse saúde.
Falhas normais acionam rollback imediato. A troca envolve breve recriação do
proxy; não foi apresentada como implantação sem interrupção.

Após a promoção, confirmei:

- Imagem em execução correspondente ao manifesto exportado validado e
  `golang.org/x/net` v0.62.0 no build-info.
- HTTPS da origem e do Cloudflare com resposta 200, conteúdo e certificados
  preservados; os dois hostnames foram validados em homologação e no listener real.
- Requisição HTTPS direta à origem a partir do PC com TLS validado: 403.
- Portal 200, PostgreSQL saudável e agente Wazuh conectado.
- Timer de recuperação cancelado; container anterior parado e snapshots
  privados preservados. Não foi necessário rollback em produção.

O [runbook](CADDY-CHANGE-RUNBOOK.md) contém os comandos de homologação e rollback.
A evidência detalhada permanece root-only na VPS; o Git registra apenas os
resultados sanitizados. O rollback ensaiado cobre imagem/configuração e
persistência dos certificados, sem sobrescrever automaticamente os volumes.

## Encerramento e riscos residuais

Encerrei a remediação desta dependência após aprovação do CI, homologação e
verificação do processo em produção. Isso não significa ausência de outras
vulnerabilidades: o Trivy aplicou o filtro HIGH/CRITICAL com correção disponível.
A imagem customizada precisa ser acompanhada e substituída por versão revisada
quando houver atualização adequada.

A renovação ACME futura, hardening adicional do proxy, access log permanente,
AOP/WAF, backup externo e independência do Wazuh continuam em trilhas próprias.
Os logs sanitizados deste ensaio não equivalem à instalação do painel de logs
em produção. A proteção obrigatória da main privada continua bloqueada pelo
plano GitHub; os PRs foram revisados e integrados respeitando os checks.

## Referências

- [PR #5 integrado](https://github.com/raphaelguterres/velarcyber-website/pull/5)
- [Build e transporte privado](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43992573304)
- [Gate aprovado no SHA 90fb559](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43993750632)
- [Advisory Go GO-2026-6860](https://pkg.go.dev/vuln/GO-2026-6860)
- [Dockerfile da candidata](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/infra/Dockerfile.caddy-patched)
- [Identidade de imagem no containerd](https://github.com/containerd/nerdctl/blob/main/docs/command-reference.md)
- [Dashboard de segurança](PENDENCIAS-SEGURANCA.md)
