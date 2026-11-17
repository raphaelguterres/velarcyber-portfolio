# VELAR-SEC-001 · Vulnerabilidade na dependência do proxy Caddy

| Campo | Registro |
| --- | --- |
| Data da análise | 16/11/2026 |
| Responsável pelo sistema | Raphael Guterres · VELAR |
| Origem | Trivy no GitHub Actions, PR #5 da Sprint 02 |
| Serviço sob avaliação | Proxy reverso do site público |
| Classificação | Gestão de vulnerabilidade · possível impacto de disponibilidade |
| Severidade reportada pelo scanner | HIGH · CVE-2026-78661 |
| Estado | Aberto · correção validada em laboratório |

## Como identifiquei o risco

Durante a revisão do PR #5, o Trivy encontrou `golang.org/x/net` v0.60.0
no binário do Caddy 2.11.9 usado pelo Compose de laboratório. A varredura
do Nginx passou pelo filtro do pipeline. O advisory GO-2026-6860 aponta
`golang.org/x/net/html` como o pacote afetado e v0.62.0 como a versão
corrigida.

Usei `caddy build-info` em uma checagem somente leitura na VPS. O proxy
público também reportou v0.60.0. Uma consulta ao site retornou HTTP 200
naquele momento. A análise estabeleceu a presença da dependência em
produção. A possibilidade de alcançar o parser afetado a partir das
rotas públicas, sinais de exploração e eventual impacto histórico
permanecem sem avaliação neste registro.

## Decisões e justificativas

- **Mantive o gate bloqueado.** A análise do Trivy executou e encontrou
  uma vulnerabilidade com correção disponível. O workflow passou a
  diferenciar achados de falhas de execução. Ambos reprovam o job.
  O próprio GitHub ainda permite o merge sem essa checagem obrigatória
  neste repositório. A revisão manual precisa respeitar o resultado.
- **Validei a correção no Kali.** A última release oficial verificada
  na data era v2.11.9. Usei um build e um runtime fixados por digest e
  apliquei v0.62.0 à dependência. A candidata ficou no Kali sob a tag
  local `velar-caddy:patch-lab`.
- **Mantive as restrições do container.** A primeira candidata falhou
  com `cap_drop: ALL` porque o binário tinha a capability efetiva
  `cap_net_bind_service`. O proxy do laboratório usa a porta 8080.
  Removi a capability do binário e repeti os testes com usuário sem
  root, sistema de arquivos somente leitura e capabilities desabilitadas.
- **Deixei a troca do proxy pendente de revisão.** O ensaio exercitou a
  configuração HTTP de laboratório. A configuração real de TLS, o
  armazenamento de certificados e o procedimento de rollback do proxy
  público ainda precisam de homologação.

## Evidências

| Verificação | Resultado |
| --- | --- |
| Trivy na imagem oficial do Compose | Um achado HIGH com correção disponível, CVE-2026-78661 |
| `caddy build-info` na candidata | Override efetivo para `golang.org/x/net` v0.62.0 |
| Trivy v0.76.2 na candidata | Zero achados HIGH/CRITICAL com correção disponível, nos componentes Alpine e Go |
| `infra/test-sprint01.sh` com a candidata | Configuração de Caddy e Nginx, bind em loopback, cabeçalhos e respostas HTTP passaram |
| Reexecução do CI no commit `47568e9` | Gitleaks, Semgrep e testes de configuração passaram. Trivy identificou o achado na imagem oficial e o gate reprovou |

O resultado do scanner registra o filtro e a base usados no ensaio.
O ID local da imagem testada foi
`sha256:1ad1904e06a718456587d6608819f3bb1f5e043a21108ba943f390ef9e093f8e`.

## Ensaio de HTTPS e rollback no Kali

Recriei o proxy em loopback com um Nginx sintético, uma CA interna
de laboratório e volumes dedicados para `/data` e `/config`.
Executei a imagem oficial fixada por digest e a candidata local
registrada acima, ambas sem root, com raiz somente leitura e
`cap_drop: ALL`.

| Etapa | Resultado com o certificado verificado |
| --- | --- |
| Imagem oficial e configuração saudável | HTTP 200, conteúdo esperado e cabeçalho `X-Content-Type-Options: nosniff` |
| Atualização para a candidata com os mesmos volumes | HTTP 200, mesmo certificado |
| Candidata com destino de upstream indisponível | HTTP 502, mesmo certificado |
| Retorno à imagem oficial e à configuração saudável | HTTP 200, mesmo certificado |

Verifiquei o nome do host e a cadeia TLS com a CA do laboratório,
sem desabilitar a validação. Comparei o SHA-256 do certificado
apresentado nas quatro etapas. O arquivo de acesso persistiu com três
respostas 200 e uma 502. A checagem de sanitização confirmou a remoção
dos campos privados e dos marcadores sintéticos. Os containers,
a rede e os volumes do ensaio foram removidos. A consulta ao site
público retornou HTTP 200.

O ensaio confirmou a persistência do certificado e a recuperação do
upstream no Kali. A homologação com a configuração real do proxy
público, o certificado de origem e a integração com Cloudflare
continua pendente. O CI ainda verifica a imagem oficial atual.
Falta disponibilizar a versão corrigida por digest para o pipeline.

## Critérios para encerrar

1. Selecionar uma release oficial corrigida ou uma imagem revisada em
   registry privado. Fixar o digest publicado no Compose e executar
   Trivy e os testes com esse mesmo digest no CI.
2. Em homologação, reproduzir a configuração do proxy público com
   armazenamento persistente de certificados. Confirmar o funcionamento
   de HTTPS, o encaminhamento ao upstream, os cabeçalhos e os logs.
3. Registrar o digest atual e preservar a configuração e o
   armazenamento de certificados. Validar a volta para a versão
   anterior caso falhem TLS, o upstream ou os checks de saúde.
4. Após revisão, atualizar o proxy público. Confirmar a dependência
   corrigida no container em execução, repetir os checks de saúde e
   registrar o digest aplicado e o resultado no caso.

## Referências

- [PR #5 · DevSecOps](https://github.com/raphaelguterres/velarcyber-website/pull/5)
- [GitHub Actions · execução original](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43964361933/job/133639762791)
- [GitHub Actions · reexecução com diagnóstico explícito](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43983585487/job/133705938875)
- [Go · GO-2026-6860](https://pkg.go.dev/vuln/GO-2026-6860)
- [Caddy · release v2.11.9](https://github.com/caddyserver/caddy/releases/tag/v2.11.9)
- [Dockerfile da candidata](../infra/Dockerfile.caddy-patched)
- [Instruções para reprodução](DEVSECOPS.md#build-de-homologação)
