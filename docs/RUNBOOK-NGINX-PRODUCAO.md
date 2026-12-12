# Runbook: imagem do Nginx em produção

**Revisão de 12/12/2026.** O site estático da VELAR roda no container `velar-site-hardened`. Desde 12/12, ele usa a imagem própria `velar-nginx:1.30.9-patched`, construída na VPS a partir de [`infra/Dockerfile.nginx-patched`](../infra/Dockerfile.nginx-patched). O CI usa o mesmo Dockerfile no build, no Trivy e no teste HTTP.

## Estado atual

| Item | Valor |
|---|---|
| Container | `velar-site-hardened`, fora do Compose, `restart unless-stopped` |
| Imagem | `velar-nginx:1.30.9-patched` (base `nginx:1.30.9-alpine-slim` fixada por digest) |
| Versões | Nginx 1.30.9 e Alpine 3.24.4: busybox 1.37.0-r32, OpenSSL 3.5.10-r0, musl 1.2.6-r3, pcre2 10.49-r0, zlib 1.3.2-r1 |
| Porta | `127.0.0.1:8091` → `8080`. O Caddy faz proxy para essa porta |
| Volumes | `/srv/velar-v2` (site) e `/etc/velar-nginx/nginx.conf`, ambos somente leitura |
| Restrições | UID 101, sistema de arquivos somente leitura, `cap-drop ALL`, `no-new-privileges`, `/tmp` em tmpfs `noexec` de 16 MB, 128 MB de memória, 0,5 CPU, 80 processos |

**Linha estável.** O Nginx de produção acompanha a linha estável (minor par). O Dependabot propõe só patches do Nginx. O filtro do PR #45 por versão (`1.31.x`) não casou com tags com sufixo (`1.31.0-alpine-slim`), então a regra passou a ignorar saltos de minor e de major. A troca para a próxima linha estável (1.32) é manual. A tag `1.31.0` proposta por ele era de maio de 2026, anterior à 1.30.8, e trazia musl, pcre2 e zlib com 7 achados HIGH no Trivy.

## Troca de 12/12/2026

1. **Antes:** a produção usava a tag `nginx:alpine` sem digest, que entregava a mainline 1.31.8 e mudaria a cada novo pull.
2. **Build na VPS:** imagem construída a partir do Dockerfile do `main` (`a15e639`), com o rótulo `org.opencontainers.image.revision`.
3. **Teste do candidato:** o candidato subiu em `127.0.0.1:8092` com as mesmas restrições da produção.
   - O `nginx -t` passou.
   - As rotas `/`, `/protecao-vps.html`, `/v7-form.js`, `/home.css` e uma rota inexistente (404) responderam com o mesmo código e o mesmo corpo da produção.
   - Os cabeçalhos foram iguais, fora `Date` e `Server`.
4. **Troca:** o container antigo foi renomeado e parado, e o novo subiu com o mesmo nome e a mesma porta.
   - O primeiro HTTP 200 local veio em cerca de 0,6 s.
   - O teste pelo Caddy também respondeu 200.
5. **Verificação externa:** home, página de proteção da VPS e `v7-form.js` responderam HTTP 200 pela Cloudflare. As restrições do container foram conferidas no `docker inspect`, e o log não registrou erro.
6. **Reversão disponível:** o container anterior ficou parado como `velar-site-previous-20261212T170051Z`, com `restart no`.

## Procedimento para a próxima atualização

Rode na VPS com `sudo`. Troque a versão do Dockerfile por PR antes, com o CI verde (build, Trivy e gate).

```bash
# 1. Build a partir do Dockerfile do main
mkdir -p /tmp/velar-nginx-build
# copie infra/Dockerfile.nginx-patched para /tmp/velar-nginx-build/Dockerfile
docker build --label org.opencontainers.image.revision=<commit> -t velar-nginx:<versao>-patched /tmp/velar-nginx-build

# 2. Candidato em porta separada, com as mesmas restrições da produção
docker run -d --name velar-site-candidate --restart no --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true --tmpfs /tmp:rw,noexec,nosuid,size=16m,mode=1777 \
  --memory 128m --cpus 0.5 --pids-limit 80 --user 101:101 -p 127.0.0.1:8092:8080 \
  -v /srv/velar-v2:/usr/share/nginx/html:ro -v /etc/velar-nginx/nginx.conf:/etc/nginx/nginx.conf:ro \
  velar-nginx:<versao>-patched
docker exec velar-site-candidate nginx -t
# compare código, corpo e cabeçalhos entre 127.0.0.1:8091 e 127.0.0.1:8092
docker rm -f velar-site-candidate

# 3. Troca, guardando o container anterior
ts=$(date -u +%Y%m%dT%H%M%SZ)
docker rename velar-site-hardened velar-site-previous-$ts
docker stop velar-site-previous-$ts && docker update --restart no velar-site-previous-$ts
# suba velar-site-hardened com os mesmos parâmetros do passo 2, trocando a porta para 8091
# e o restart para unless-stopped
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8091/
curl -s -o /dev/null -w '%{http_code}\n' --resolve velarcyber.com:443:127.0.0.1 https://velarcyber.com/
```

**Reversão.** Se um dos dois testes não responder 200, rode:

```bash
docker rm -f velar-site-hardened
docker rename velar-site-previous-$ts velar-site-hardened
docker update --restart unless-stopped velar-site-hardened
docker start velar-site-hardened
```

Apague o container anterior somente depois de alguns dias sem incidente.

## Em aberto

- **Fora do Compose.** O container de produção foi criado com `docker run` e não tem os parâmetros versionados num Compose. Os parâmetros estão neste runbook.
- **Imagem fora do registro.** A imagem é construída na VPS e não vem de um registro privado com assinatura. O build é reproduzível a partir do Dockerfile fixado por digest, e as versões dos pacotes são conferidas no CI.
