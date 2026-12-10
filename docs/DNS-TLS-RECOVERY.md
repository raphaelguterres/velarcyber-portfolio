# Recuperação de DNS, TLS e credenciais operacionais

**Revisão documental de 05/12/2026.** O ensaio de troca e rollback continua vinculado ao subdomínio de homologação. A home e o relatório responderam HTTP 200 na checagem pública de 05/12 às 03h32 de Brasília. A reconstrução em outra origem e a medição ponta a ponta permanecem no SEC-03. [Validação de recuperação](RECOVERY-VALIDATION.md)

## Ensaio isolado em 18/11/2026, 22:28:40 BRT

O Linux do ensaio anterior recebeu `dnsmasq-base` e `bind9-dnsutils` para testar a troca de origem. Dois servidores HTTPS sintéticos ficaram em endereços de loopback distintos, com a mesma porta e o mesmo nome `velar-cutover.test`. As chaves e a CA foram criadas para o ensaio. O cliente consultou o `dnsmasq` com `dig` e passou a resposta ao `curl --resolve`, preservando a URL, o SNI e a validação de certificado. Todos os pedidos usaram dados fictícios.

| Etapa | Evidência |
| --- | --- |
| Baseline | DNS apontou à origem inicial. A raiz e a rota de saúde retornaram HTTP 200 com o identificador esperado. |
| Identidade TLS | O cliente consultou um nome ausente no certificado e recusou a conexão com código `60`. |
| Troca | A resposta DNS passou à origem de recuperação. HTTPS, raiz e saúde passaram com HTTP 200 e a resposta identificou a nova origem. |
| Gatilho de reversão | A origem de recuperação respondeu HTTP 503 na saúde, confirmado por HTTPS. |
| Reversão | DNS voltou à origem inicial. A raiz e a saúde retornaram HTTP 200 com o identificador inicial. |
| Limpeza | O script encerrou os três processos e a checagem externa confirmou zero listeners de teste e zero diretórios temporários do ensaio. |

```bash
# Ubuntu de laboratório. Use um usuário sem privilégios para o ensaio.
sudo apt-get install --no-install-recommends dnsmasq-base bind9-dnsutils
bash scripts/recovery/rehearse_dns_tls_cutover.sh
```

O [script](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/scripts/recovery/rehearse_dns_tls_cutover.sh) requer Bash, Python 3, OpenSSL e curl. Usa as portas locais 10553 para DNS e 18443 para HTTPS. O ensaio exercita mudança de registro e validação de nome TLS em uma única máquina. Propagação entre resolvedores públicos, roteamento do proxy Cloudflare, emissão pública e independência do host exigem uma rodada separada. A restauração da aplicação real continua registrada no [ensaio do B2](RECOVERY-VALIDATION.md#provisionamento-e-teste-sintético-no-ubuntu-limpo).

## Baseline público em modo de leitura

A zona respondeu com nameservers da Cloudflare. Cloudflare (`1.1.1.1`) e Google (`8.8.8.8`) retornaram dois registros A e dois AAAA cada. O site e `/api/lead/health` retornaram HTTP 200 por HTTPS com `ssl_verify_result=0`. Na checagem inicial, o painel redirecionou ao login. A revisão das políticas da zona segue aberta. [Revisão da borda](EDGE-REVIEW.md)

## Ensaio de recuperação em 23/11/2026

| Etapa | Resultado |
| --- | --- |
| Cópia de referência | O log do upload concluído às 04h13 BRT aponta o snapshot Restic `8bc5fdf3` para o backup de 03h27min03s BRT. A leitura direta do B2 confirmou o snapshot e os seis hashes do manifesto. |
| Ambiente alternativo | Ubuntu WSL dedicado no PC, fora da VPS, com Docker isolado. A imagem do portal disponível no laboratório tem a mesma revisão do código-fonte da VPS e um ID de imagem diferente. A paridade exata do artefato fica pendente. |
| Restauração B2 | O par anterior recebeu HTTP 401. O par de leitura fornecido para esta rodada passou na validação de escopo, abriu o Restic em modo de leitura e confirmou o snapshot `8bc5fdf3`. O ensaio restaurou e validou os bancos e os serviços em rede isolada. [Verificações](RECOVERY-VALIDATION.md#restauração-isolada-do-b2-em-23112026) |
| DNS/TLS local | A origem inicial e a de recuperação responderam HTTP 200 com marcadores distintos e TLS validado. O cliente rejeitou um hostname fora do certificado. Na falha simulada, a origem de recuperação retornou HTTP 503. O rollback confirmou o marcador inicial e HTTP 200. A checagem final confirmou a remoção dos listeners de teste. |
| DNS/TLS público | A troca e o rollback foram confirmados em um subdomínio de homologação. O cliente Windows observou o HTTP 503 simulado. [Evidência, limite da checagem automática e limpeza](#troca-pública-e-rollback-no-subdomínio-de-teste) |
| Produção | Duas verificações de leitura confirmaram HTTP 200 e TLS válido na raiz do site e em `/api/lead/health`. A rodada usou o laboratório existente e nenhuma contratação. |

**Retomada.** Validar o par de recuperação de longo prazo guardado no cofre. Partir da restauração isolada já validada para reconstruir a origem com as credenciais operacionais. Obter o artefato exato de release por uma via independente da VPS e usar a evidência de troca pública abaixo. Os tempos do laboratório medem a operação observada no ensaio. O tempo de recuperação e a perda de dados ponta a ponta seguem sem medição.

### Troca pública e rollback no subdomínio de teste

O ensaio usou `dr-c8bc162d.velarcyber.com` e um único CNAME com proxy na Cloudflare. O destino alternou entre dois túneis temporários. Cada túnel tinha seu próprio serviço HTTPS fictício no mesmo Ubuntu de laboratório, fora da VPS. O runner validou os certificados da origem local com a CA do laboratório. As sondagens públicas verificaram o certificado do subdomínio e o marcador de origem a partir da mesma estação, consultando os resolvedores Cloudflare e Google.

| Etapa | Evidência |
| --- | --- |
| Origem inicial | Raiz e saúde em HTTP 200 com o marcador A. Sondagens pelos dois resolvedores em 4,8 s após a criação do registro. |
| Troca | Raiz e saúde em HTTP 200 com o marcador B. Sondagens pelos dois resolvedores em 64,3 s a partir do início da troca. |
| Falha simulada | A saúde de B respondeu HTTP 503 com TLS válido e o marcador B no cliente Windows a partir de 16h31min27s BRT. O runner encerrou com erro porque não confirmou o 503 pelos dois resolvedores dentro de 35 s. |
| Rollback | O CNAME voltou a apontar para A. Raiz e saúde voltaram ao marcador A e HTTP 200 pelos dois resolvedores em 28,4 s a partir do início da reversão. O cliente Windows também observou A com HTTP 200 às 16h31min50s BRT. |
| Limpeza | A API confirmou a remoção do CNAME e dos dois túneis. Os dois servidores DNS autoritativos retornaram `NXDOMAIN` para o subdomínio de teste. |
| Produção | Os registros do domínio raiz e de `www` coincidiram antes e depois. A raiz do site e `/api/lead/health` responderam HTTP 200 com TLS válido antes e depois. A rodada usou o PC e a conta Cloudflare existentes. |

## Credenciais para uma recuperação de produção

| Dependência | Como recuperar e validar na origem de recuperação | Evidência atual |
| --- | --- | --- |
| Backblaze B2 e Restic | Abrir o repositório com a chave de leitura dedicada e a senha guardada fora da VPS. Conferir SHA-256 e ID do snapshot no ambiente isolado. | `c013cfa5` e `8bc5fdf3` restaurados em Ubuntu isolado. A chave de leitura usada no ensaio mais recente passou. O par de longo prazo aguarda validação. [Runbook B2](BACKUP-B2.md) |
| PostgreSQL do portal | Após a restauração, conferir privilégios de `velar_auth`, provisionar uma senha por canal protegido e atualizar `VELAR_AUTH_DATABASE_URL` na nova origem. Validar SCRAM, senha incorreta rejeitada e login de uma conta de teste. | Senha descartável e conexão do portal testadas em laboratório. Operacional pendente. |
| Sessão do portal | Provisionar `BETTER_AUTH_SECRET` e `BETTER_AUTH_URL` na nova origem. Se usar segredo novo, prever nova autenticação dos usuários. Validar login, página protegida e logout de teste. | Segredo descartável usado no laboratório. Operacional pendente. [Configuração do portal](https://github.com/raphaelguterres/velar-security-portal/blob/main/docs/portal-login.md) |
| Cloudflare e certificado | Confirmar acesso à zona pela conta autorizada. Provisionar ou emitir certificado válido para o hostname de teste na nova origem, pelo fluxo aprovado para a zona. Verificar HTTPS público e o TLS da origem com validação de nome e cadeia. | Acesso à zona e certificado público do subdomínio de teste validados. Certificado e configuração TLS da origem reconstruída seguem pendentes. |
| SSH e publicação | Usar o console de confiança para identificar a chave de host da nova origem. Provisionar acesso por chave e conta de deploy restrita. Depois validar o status do helper e o fingerprint no ambiente de recuperação. | Deploy e status comprovados na VPS atual. Nova origem pendente. [Runbook de deploy](../deploy/README.md) |

O `pg_dumpall --no-role-passwords` restaura papéis com senha nula. Registre somente o resultado das provas, a origem usada e o horário. Os valores das credenciais devem ficar no cofre aprovado ou na entrada protegida da nova origem. [PostgreSQL 17](https://www.postgresql.org/docs/17/app-pg-dumpall.html)

## Troca e reversão pelo Cloudflare

1. Com o operador autenticado, escolher um subdomínio exclusivo de homologação. Confirmar as políticas aplicáveis à zona e registrar o destino anterior, tipo de registro, status de proxy e configuração TLS. Manter o hostname público de produção fora da mudança.
2. Preparar a origem de recuperação em outro host. Usar conteúdo sintético no hostname público de teste, mantendo o portal e os bancos em rede privada. Em ambas as origens, usar um marcador distinto com `Cache-Control: no-store` para identificar quem atendeu cada pedido. Validar o TLS da origem para o hostname de ensaio. [Full (strict)](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full-strict/)
3. Confirmar o marcador inicial, a raiz e a saúde por dois clientes externos, com verificação TLS habilitada. Registrar horário, resolvedor, código HTTP, marcador e estado visto no painel. Depois trocar apenas o destino do subdomínio de teste e repetir. Registros com proxy retornam endereços da borda, então a resposta DNS pública sozinha é insuficiente para identificar a origem. [Status do proxy](https://developers.cloudflare.com/dns/proxy-status/)
4. Simular saúde HTTP 503 somente na origem de recuperação de homologação. Repor o destino anterior e comprovar retorno do marcador inicial e saúde HTTP 200. Registrar o tempo até a troca e a reversão serem observadas pelos dois clientes. Encerrar o ensaio e revalidar o domínio público de produção e o inventário de DNS de teste.
