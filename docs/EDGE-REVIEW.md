# VELAR — Revisão da borda e autenticação da origem

**Revisão documental de 05/12/2026.** Às 03h32 de Brasília, a home e o relatório público responderam HTTP 200. O mTLS da origem e a regra nativa de rate limiting em zona separada continuam pendentes. O Grafana consulta os `429` do formulário em modo de leitura. [Controle de segurança](SECURITY-STATUS.md) · [Roadmap](ROADMAP-PTBR.md)

**Responsável:** Raphael Guterres. **SEC-10.** 16/11/2026, 21:57 BRT
(17/11/2026, 00:57 UTC). Revisão somente leitura, com GETs normais e inspeção do
Caddyfile em execução. Não houve alteração de DNS, WAF, TLS, firewall ou rotas.

## Ponto de controle em 23/11/2026

O ensaio de homologação usou acesso autenticado à zona para trocar e reverter o DNS de um subdomínio descartável. A checagem desta revisão confirmou HTTP 200 com TLS válido na raiz do site e na rota de saúde da API. A revisão ainda precisa conferir Full (strict), regras WAF, DNSSEC e Authenticated Origin Pulls. [Ensaio público](DNS-TLS-RECOVERY.md#troca-pública-e-rollback-no-subdomínio-de-teste)

## Resultado observado

| Verificação | Resultado | Limite da evidência |
| --- | --- | --- |
| `https://velarcyber.com/` | 200 via Cloudflare | Uma consulta a partir do PC, sem teste de carga |
| `http://velarcyber.com/` | 308 para HTTPS | Redirecionamento não equivale a HSTS |
| HTTPS direto à origem, com hostname/SNI oficial | 403; certificado validado pelo cliente, sem `-k` | Confirma recusa da requisição deste ponto de rede |
| HTTP direto à origem | 308 para o hostname HTTPS | A recusa efetiva observada é no HTTPS; não documentar 403 em todas as portas |
| `/api/lead/health` via Cloudflare | 200, JSON e `Cache-Control: no-store` | Confirma saúde HTTP; nenhum lead foi criado |
| `/portal/seguranca/logs` público | 404 | Portal não está roteado pelo proxy público observado |
| `/api/admin/security-events` público | 404 | Não é evidência do controle de perfil interno do portal |
| HSTS na resposta HTTPS | Ausente | Mudança pendente de teste dos hostnames e política de duração |
| AOP no Caddyfile | Sem configuração `client_auth` | Não há exigência de certificado de cliente na configuração lida |
| WAF, modo Full(strict), DNSSEC | Não verificados no painel/API da Cloudflare | Headers e sucesso TLS não comprovam essas opções da conta |

Em seguida, conferi a sessão do Brave no PC. `dash.cloudflare.com` redirecionou
para `/login` e exibiu **Sign in to Cloudflare**. Não havia sessão autenticada
disponível para consultar a zona. Não iniciei login nem alterei configurações.
Assim, o bloqueio de verificação da conta está confirmado pela interface, não
apenas presumido pela ausência de um conector.

O painel Backblaze também exibiu **Welcome Back / Sign In**, com o campo de e-mail
vazio. Não foi possível listar buckets ou confirmar conta/configuração B2 por essa
sessão. Nenhuma credencial foi solicitada, preenchida ou copiada. As duas páginas
ficaram abertas para o operador autenticar diretamente, quando retomar essas
dependências.

O Caddyfile atual usa hostnames e TLS automático, sem caminho explícito para
certificado Origin CA. Por isso, a próxima homologação deve preservar e verificar
o certificado realmente servido e seus volumes; não deve presumir o tipo do
certificado a partir de documentos anteriores.

### Repetir a leitura

No PC autorizado, estes comandos fazem GET e descartam o corpo. Para a origem,
defina `VELAR_ORIGIN_IP` localmente com o endereço do inventário privado. Não use
`-k`, porque isso retiraria a verificação TLS da evidência.

```powershell
curl.exe --silent --show-error --max-time 20 --dump-header - --output NUL https://velarcyber.com/
curl.exe --silent --show-error --max-time 20 --dump-header - --output NUL https://velarcyber.com/api/lead/health
curl.exe --silent --show-error --max-time 20 --dump-header - --output NUL --resolve "velarcyber.com:443:$env:VELAR_ORIGIN_IP" https://velarcyber.com/
```

Registre só código HTTP, headers de política e horário. Não versione a saída
inteira, pois ela contém identificadores de rastreamento da borda.

## CSP e navegação

A resposta pública aplicou:

```text
default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:;
font-src 'self'; connect-src 'self'; media-src 'none'; object-src 'none';
base-uri 'none'; form-action 'none'; frame-ancestors 'none';
upgrade-insecure-requests
```

Também foram observados `nosniff`, `X-Frame-Options: DENY`, política de referência
`strict-origin-when-cross-origin`, COOP/CORP `same-origin` e restrição de câmera,
microfone, localização, pagamento e USB. Não há `unsafe-inline` ou `unsafe-eval`
na política capturada. `connect-src 'self'` permite fetch de mesma origem;
`form-action 'none'` bloqueia submissão HTML nativa. O fluxo comercial precisa
continuar testado no navegador a cada alteração, inclusive falha de JavaScript.
Esta rodada não submeteu formulário real e não declara o fluxo comercial validado.

## Controle da origem

O proxy aceita endereços da Cloudflare e loopback por `remote_ip`. Para o serviço
de leads, encaminha `Cf-Connecting-Ip` como `X-Forwarded-For`. Registrei a exceção
de loopback como parte da confiança no administrador local. Não configurei
confiança em um cabeçalho que qualquer cliente externo possa escolher.

Authenticated Origin Pulls acrescenta autenticação mTLS do cliente da origem.
A modalidade global comprova origem na rede Cloudflare, mas usa certificado
compartilhado; certificados por zona/hostname permitem identificar a configuração
específica da conta. O [guia oficial](https://developers.cloudflare.com/ssl/origin-configuration/authenticated-origin-pull/)
foi consultado para orientar a próxima mudança. AOP não foi ativado nesta revisão.

## Mudança preparada para homologação

1. Exportar estado não secreto de SSL/TLS, WAF, DNSSEC e AOP pelo painel/API da
   conta. Manter chaves privadas e tokens fora do repositório.
2. Preservar Caddyfile, digest e volumes de certificados. Validar a configuração
   em uma instância isolada com o mesmo tipo de TLS antes da troca do proxy.
3. Escolher a modalidade AOP e preparar a cadeia de confiança na origem. Testar
   emissão do certificado de cliente pela Cloudflare antes de tornar sua
   apresentação obrigatória. A ordem deve evitar indisponibilidade.
4. Confirmar site, arquivos estáticos e saúde do formulário pelo caminho legítimo;
   confirmar recusa de HTTPS direto sem certificado autorizado. Validar os dois
   hostnames e renovação do certificado do servidor.
5. Introduzir HSTS primeiro com duração curta e somente após validar os hostnames.
   Não habilitar `includeSubDomains` ou preload sem inventário e ensaio específico.
   O rollback de HSTS não remove imediatamente a política já armazenada no cliente.
6. Aplicar regras WAF em modo de observação quando suportado e validar falsos
   positivos com tráfego sintético. Registrar IDs e condições, sem tokens ou logs
   de clientes. Não converter 403 de origem em prova de eficácia do WAF.

### Rollback

Manter sessão SSH e console de recuperação disponíveis. Se a exigência de mTLS
quebrar o caminho legítimo, restaurar na origem a configuração anterior validada
(mantendo a allowlist de IPs) antes de desabilitar o envio de certificado pela
Cloudflare. Revalidar Caddy, HTTPS 200, formulário/saúde e bloqueio direto 403.
O rollback deve considerar a modalidade usada; consultar o
[procedimento oficial por hostname](https://developers.cloudflare.com/ssl/origin-configuration/authenticated-origin-pull/set-up/rollback/).
Uma mudança de header ou WAF deve reverter apenas a regra correspondente.

## Critério para encerrar SEC-10

Estado da conta confirmado; CSP e formulário legítimo testados; autenticação da
origem validada no caminho Cloudflare; tentativa direta recusada; WAF e TLS
documentados; rollback ensaiado. **SEC-10 segue em andamento:** a revisão da
configuração e os testes GET passaram, mas as configurações da conta e o ensaio
de AOP dependem de acesso autenticado à Cloudflare.

Os resultados são resumidos. Não foram versionados IP da origem, cabeçalhos de
rastreamento, cookies, conteúdo de lead ou certificados privados.
