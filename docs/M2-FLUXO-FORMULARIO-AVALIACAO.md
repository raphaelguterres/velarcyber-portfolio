# M2 · Fluxo do formulário de avaliação da VELAR

**Revisão documental de 05/12/2026.** O Grafana acompanha `429` do formulário por consulta em leitura. A regra nativa de rate limiting em homologação e o aceite do PR #15 continuam pendentes. [Roadmap](ROADMAP-PTBR.md)

Os caminhos de ferramentas exibidos sem link referem-se à cópia local usada nas verificações.

**Ensaio** 24/11/2026 · **Estado** Entrega do dia aceita pelo proprietário · **Conferência documental** 27/11/2026

O fluxo escolhido começa no formulário **Solicitar avaliação** do site institucional. A revisão usou a cópia local da VELAR. A verificação executou o HTML e o JavaScript dessa cópia no Chromium, com dados fictícios e respostas da API interceptadas.

## Origem, destino e dados

```mermaid
flowchart LR
    V["Visitante no navegador"] -->|"Preenche a solicitação"| F["Formulário do site VELAR"]
    F -->|"POST /api/lead · JSON"| E["Entrada HTTPS do site"]
    E -.->|"Roteamento documentado"| A["API Python em loopback"]
    A -.->|"Persistência documentada"| D[("SQLite de solicitações")]
```

| Campo | Dado tratado |
| --- | --- |
| `name`, `company`, `email` | Nome, empresa e e-mail profissional para resposta ao pedido. |
| `service`, `context` | Serviço desejado e descrição opcional do objetivo. O formulário orienta a excluir informações confidenciais do contexto. |
| `consent` | Booleano que indica se o visitante marcou a autorização de uso dos dados para responder à solicitação. |
| `website` | Campo auxiliar oculto no formulário. Saiu vazio no envio normal verificado. |

O navegador envia o JSON para a mesma origem do site e o código usa `credentials: "omit"`. A primeira fronteira vai do navegador público à entrada HTTPS. A arquitetura registra Cloudflare e Caddy nessa borda, com encaminhamento à API Python em loopback e armazenamento em SQLite. Os trechos tracejados correspondem à arquitetura documentada. [Formulário](../site/index.html#contato) · [Envio no navegador](../site/v7-form.js) · [Arquitetura](ARCHITECTURE.md) · [Aviso de privacidade](../site/privacidade.html)

## Fronteira de confiança do formulário

A fronteira escolhida fica na entrada de `POST /api/lead`. O JSON sai do navegador do visitante, cruza a entrada HTTPS do site e é encaminhado pelo Caddy à API Python em loopback. A API decide se aceita a solicitação antes de gravar no SQLite.

| Onde | Quem pode enviar e o que é verificado |
| --- | --- |
| Navegador | Qualquer visitante do site pode usar o formulário público. A interface não solicita login. O HTML exige campos obrigatórios e a caixa de autorização para uso dos dados na resposta à solicitação. O script consulta `reportValidity()` antes de montar o JSON e envia `consent` como booleano, com `credentials: "omit"`. |
| Entrada HTTPS e Caddy | A configuração de produção já inspecionada verifica a origem da conexão na borda e encaminha a identidade de rede para o limitador. Essa informação serve ao controle de volume. |
| API Python | A API verifica o consentimento recebido antes da gravação, junto às validações da solicitação. O consentimento autoriza o uso dos dados informados para responder ao pedido. O e-mail é autodeclarado e serve como dado de contato. |

**Evidência da interface em 24/11/2026.** No Chromium, com o HTML e o JavaScript atuais, o formulário preenchido ficou em zero requisições com a caixa desmarcada. Após marcar a autorização, houve um único `POST` interceptado com `consent: true` e sem cookie. O ensaio usou dados fictícios e nenhuma chamada à produção. [HTML do formulário](../site/index.html#contato) · [JavaScript do envio](../site/v7-form.js)

**Evidência da fronteira no servidor.** No ensaio de homologação já registrado, a cópia da API respondeu `422 validation_failed` ao envio sem consentimento e a base descartável ficou em zero linhas. Uma solicitação válida retornou `201` e gerou uma linha. O ensaio através do Caddy em homologação registrou o mesmo comportamento. [Teste direto da API](#teste-http-em-homologação-isolada) · [Teste através do Caddy](#teste-de-integração-pelo-caddy-em-homologação)

## Controles e resultado verificável

| Verificação | Resultado local |
| --- | --- |
| Consentimento e validade no navegador | O HTML exige consentimento e campos obrigatórios, define tipo de e-mail e limites de tamanho. Com os demais campos válidos e o consentimento desmarcado, o clique foi bloqueado antes de gerar a requisição. |
| Envio normal e resposta `201` interceptada | Um `POST /api/lead` com `Content-Type: application/json` continha os sete campos da tabela. A interface mostrou “Pedido recebido” e limpou o formulário. |
| Resposta `429` interceptada | A interface mostrou o aviso de excesso de envios, preservou os dados preenchidos e reabilitou o botão. A seção abaixo registra a regra observada no backend. |
| Separação da API e da base | A documentação situa a API em loopback e o SQLite fora dos arquivos públicos. A seção abaixo registra a inspeção da configuração instalada e do caminho de gravação. |

Para repetir a verificação local, carregue o HTML e o JavaScript abaixo em Chromium com Playwright, intercepte a rota `/api/lead` antes de abrir a página e responda localmente com `201` e `429`. Preencha os campos obrigatórios com dados de teste de domínio `example.test`. Compare a ausência de envio sem consentimento, os campos do JSON após marcar a autorização e os estados da interface com a tabela. A execução desta entrega registrou **zero envios à API de produção**.

| Arquivo revisado | SHA-256 |
| --- | --- |
| [site/index.html](../site/index.html) | `6ab712fb145990d6578e4a4a4332885fb5dbac692ce4594dbfd766901d893494` |
| [site/v7-form.js](../site/v7-form.js) | `09b997781851691642f990120b2533cf7f649acaf9fe33652bf4ab3648464c68` |

## Controles inspecionados na VPS em 24/11/2026

Em uma consulta por SSH, o serviço `velar-leads-preview` estava ativo, com conta própria, `NoNewPrivileges=yes`, `ProtectHome=yes` e `ProtectSystem=strict`. O listener da API estava em loopback. A inspeção do Caddy, do código instalado e do estado do serviço consistiu em leitura. A evidência da gravação vem do código, sem abertura da base ou envio de solicitação.

| Fronteira | Dado e destino | Controle existente |
| --- | --- | --- |
| Borda → Caddy → API | Corpo JSON da solicitação e identidade de rede usada para limitar envios. A rota chega ao processo Python em loopback. | A configuração inspecionada contém verificação da origem da conexão e instrui o Caddy a preencher `X-Forwarded-For` com a identidade encaminhada pela Cloudflare. O backend usa esse valor no limitador. |
| API → SQLite | Nome, empresa, e-mail profissional, serviço, contexto opcional e data de criação. | O código checa rota, tamanho do corpo e tipo JSON, trata o campo auxiliar e verifica consentimento antes da gravação. A inserção no SQLite usa parâmetros. O `INSERT` lista os cinco campos comerciais e o horário de criação. |
| API → navegador | Resultado HTTP usado para atualizar o estado da interface. | O backend contém um caminho de resposta `429`. O teste anterior do Chromium validou como a interface trata essa resposta interceptada. |

## Hipóteses STRIDE para esta entrada

| Categoria | O que pode dar errado | Evidência a buscar em homologação |
| --- | --- | --- |
| Falsificação de identidade | Uma solicitação atribui a outra pessoa o e-mail de contato, que é autodeclarado. | Confirmar que o tratamento comercial considera o e-mail informado como dado de contato e verifica a identidade quando necessário. |
| Adulteração | Dados incompletos ou fora do contrato chegam à API e comprometem a integridade dos registros. | Confirmar que entradas inválidas não geram registros usando uma base descartável e dados fictícios. |
| Repúdio | Uma solicitação é contestada e o horário de criação é insuficiente para explicar a autorização de uso. | Verificar qual evidência de consentimento fica disponível e qual prazo de retenção é aplicado na prática. |
| Divulgação de informação | O contexto opcional pode conter dados confidenciais, que passam a exigir proteção também em cópias e logs. | Confirmar a minimização de dados e usar somente marcadores fictícios para verificar o que aparece nos logs. |
| Negação de serviço | Envios repetidos podem degradar o atendimento. O limite depende de uma identidade de rede confiável. | Confirmar em homologação o limite, a resposta `429`, a recuperação e a identidade usada pelo proxy e pelo serviço. |
| Elevação de privilégio | A conta da API pode ganhar acesso indevido a arquivos ou serviços fora do fluxo de solicitações. | Revisar as permissões efetivas da conta de serviço sobre os dados e os componentes vizinhos. |

A análise usa o diagrama de fluxo e as fronteiras de confiança da abordagem STRIDE. [Referência do Microsoft SDL](https://www.microsoft.com/en-us/securityengineering/sdl/threatmodeling)

## Revisão de risco de envios repetidos

**Ativo em escopo** — API do formulário de avaliação (`POST /api/lead`) e a fila comercial armazenada no SQLite.

**Risco** — Uma sequência de solicitações repetidas pode ocupar a fila comercial com registros em excesso e atrasar a triagem dos pedidos legítimos. O risco foi registrado como **negação de serviço** na [análise STRIDE](#hipóteses-stride-para-esta-entrada).

**Controle existente** — A API aplica um limite de envios por identidade de rede antes de gravar no SQLite. Na configuração inspecionada em 24/11, o Caddy fornecia a identidade de rede usada pela API. Quando o limite é atingido, a API retorna `429 rate_limited` e a interface orienta a tentar novamente mais tarde. [Inspeção do proxy e da API](#controles-inspecionados-na-vps-em-24112026) · [Tratamento no navegador](../site/v7-form.js)

**Evidência revisada** — Na base descartável de homologação, cinco solicitações válidas receberam `201` e geraram cinco linhas. A solicitação seguinte na mesma janela recebeu `429 rate_limited` e a contagem ficou em cinco. Pelo Caddy de homologação, após a janela expirar no relógio do ensaio, uma nova solicitação recebeu `201` e gerou uma linha. Isso comprova o bloqueio da gravação e a retomada do recebimento na revisão ensaiada. [Teste direto da API](#teste-http-em-homologação-isolada) · [Teste através do Caddy](#teste-de-integração-pelo-caddy-em-homologação)

**Risco residual** — As requisições ainda chegam à API para que o limite seja aplicado. A leitura da zona de produção em 24/11 registrou zero regras de limite na borda. O ensaio com Worker temporário documenta uma proteção de homologação. Esta revisão usa os registros existentes de inspeção e homologação. [Leitura da zona de produção](#revisão-em-leitura-da-borda-de-produção) · [Ensaio com Worker](#teste-integrado-do-worker-com-a-api-e-o-sqlite)

## Teste HTTP em homologação isolada

Em 24/11/2026 às 13h20, horário de São Paulo, executamos o manipulador Python da cópia local `velar-leads-api.py` em uma porta efêmera de `127.0.0.1`. O caminho `VELAR_LEADS_DB` apontou para um SQLite descartável. Os pedidos foram HTTP reais ao backend de homologação, com dados fictícios de `example.test`. O código revisado é identificado pelo SHA-256 `0ae7e0d6f14d9a689e7fc23eb3b1d91d6c3be011c148a89ca09ba977ac8c600f`.

| Caso observado | Resposta HTTP | Linhas no SQLite |
| --- | --- | --- |
| Verificação de saúde | `200` | Base vazia, 0 linhas. |
| Solicitação sem consentimento | `422`, `validation_failed` | 0 antes e depois. |
| Cinco solicitações válidas | Cinco respostas `201` | Uma nova linha por envio, com os campos enviados e estado `new`. |
| Sexta solicitação válida, na mesma janela | `429`, `rate_limited` | 5 antes e 5 depois. O registro da sexta solicitação estava ausente. |

O SQLite retornou `ok` no `PRAGMA integrity_check`, e a base temporária foi removida após o teste. O ensaio ficou no loopback do computador.

## Teste de integração pelo Caddy em homologação

Em 24/11/2026 às 13h24, horário de São Paulo, adicionamos um proxy Caddy `v2.11.9` em loopback ao mesmo backend local, com uma nova base SQLite descartável. O Caddy serviu a página e o JavaScript em uma origem local e encaminhou `/api/lead` à API Python. Conferimos o SHA-512 do pacote oficial antes de executá-lo. [Release do Caddy](https://github.com/caddyserver/caddy/releases/tag/v2.11.9)

| Verificação | Resultado |
| --- | --- |
| Página, JavaScript e saúde da API | `200` nos três recursos através do proxy. |
| Solicitação sem consentimento | `422` e 0 linhas na base. |
| Cinco solicitações válidas pela mesma origem | Cinco respostas `201` e 5 linhas na base. |
| Sexta solicitação dentro da janela | `429 rate_limited`, com 5 linhas antes e depois. |
| Primeira solicitação após expirar a janela no relógio do ensaio | `201` e 6 linhas. O relógio monotônico do backend foi avançado na homologação e a requisição continuou sendo HTTP real. |
| Identidade recebida pela API | O backend observou `X-Forwarded-For` preenchido pelo Caddy com a origem loopback nas oito solicitações. |

O `PRAGMA integrity_check` retornou `ok`, e os processos e arquivos temporários foram removidos. A coleta valida o encaminhamento e o limite no Caddy de homologação.

## Teste pela borda Cloudflare em homologação

Em 24/11/2026 às 13h29, horário de São Paulo, usamos um Cloudflare Quick Tunnel temporário para alcançar o Caddy em loopback. O túnel foi aberto com `cloudflared 2026.11.2`, com SHA-256 do executável confirmado. A rota expôs somente a API de teste protegida por uma credencial temporária e encaminhou as solicitações à mesma cópia local de `velar-leads-api.py`, com uma base SQLite nova e dados fictícios de `example.test`. O ensaio resolveu o hostname temporário por DNS público e validou o certificado HTTPS para esse nome. [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) · [Cabeçalhos do Cloudflare](https://developers.cloudflare.com/fundamentals/reference/http-headers/)

| Verificação pela borda | Resposta | SQLite |
| --- | --- | --- |
| Saúde da API com a credencial do ensaio | `200` | 0 linhas. |
| Consulta à saúde sem a credencial | `403` | 0 linhas. |
| Solicitação sem consentimento | `422` | 0 linhas. |
| Cinco solicitações válidas na mesma janela | Cinco respostas `201` | 5 linhas. |
| Sexta solicitação válida | `429 rate_limited` | 5 antes e 5 depois. A sexta solicitação não foi gravada. |
| Novo envio após simular o fim da janela no relógio do backend | `201` | 6 linhas. |

As respostas HTTP continham `CF-Ray`. A API recebeu, nas oito submissões do ensaio, o mesmo endereço atribuído pelo Cloudflare em `CF-Connecting-IP` e encaminhado pelo Caddy em `X-Forwarded-For`. A credencial de teste foi removida no proxy antes da API. O SQLite passou no `PRAGMA integrity_check`. O túnel foi encerrado, e os processos e arquivos temporários foram removidos. A validação cobre o caminho pela borda temporária. A paridade com a revisão implantada e as políticas específicas da zona de produção permanecem fora deste ensaio.

## Revisão em leitura da borda de produção

Em 24/11/2026, consultei a zona `velarcyber.com` (plano Free) no painel autenticado do Cloudflare. Em **Security → Security rules**, a busca estava vazia e os filtros incluíam todos os tipos e estados. O escopo foi a configuração visível da zona para `POST /api/lead`.

| Controle | O que o painel confirmou |
| --- | --- |
| WAF gerenciado | Em **Security settings → Web application exploits**, o **Cloudflare Free Managed Ruleset** aparecia como **Always active**. A lista da zona exibia **No Managed rules created** para regras gerenciadas adicionadas. |
| Regras personalizadas e exceções | **Custom rules** mostrava **0/5**. Nenhuma regra personalizada ou exceção de WAF com ação **Skip** para o formulário apareceu na lista da zona consultada. |
| Rate limiting | **Rate limiting rules** mostrava **0/1**. A zona não tinha regra de rate limiting criada para `POST /api/lead`. O `429 rate_limited` registrado em homologação veio do backend. |

A revisão foi feita em leitura, sem alterações no Cloudflare e sem `POST` ao formulário de produção. Ela confirma a configuração visível no painel. O comportamento do limite e do WAF sob tráfego de produção não foi testado. [Regras gerenciadas do Cloudflare](https://developers.cloudflare.com/waf/managed-rules/) · [Opções de Skip](https://developers.cloudflare.com/waf/custom-rules/skip/options/)

## Regra nativa de rate limiting em homologação

Em 24/11/2026, a regra foi especificada para uma zona isolada de homologação. O filtro nativo por método HTTP está disponível nos planos Business e Enterprise. A implantação depende de uma zona elegível com hostname proxied e origem isolada. [Disponibilidade por plano](https://developers.cloudflare.com/waf/rate-limiting-rules/#availability)

Em 02/12, a lista autenticada da conta mostrava apenas `velarcyber.com`, a zona de produção ativa no plano Free. A regra nativa segue aguardando uma zona de homologação compatível.

**Nome:** `staging-post-api-lead`. Substitua `lead-staging.example.test` pelo hostname da zona de homologação.

```text
(http.host eq "lead-staging.example.test" and
 http.request.method eq "POST" and
 http.request.uri.path eq "/api/lead")
```

Para o ensaio, conte até **5 requisições por IP em 10 segundos** com a mesma expressão de correspondência. Aplique **Block** por **10 segundos** com a resposta padrão `429`. Esses valores foram escolhidos para o ensaio. [Parâmetros do Cloudflare](https://developers.cloudflare.com/waf/rate-limiting-rules/parameters/) · [Criação no painel](https://developers.cloudflare.com/waf/rate-limiting-rules/create-zone-dashboard/)

### Critérios de aceite do ensaio na borda

- [ ] Em uma origem isolada, use dados de `example.test`, SQLite descartável e registros de recebimento na origem. Confirme que há envios aceitos e que o limiar da origem no ensaio permite distinguir o bloqueio da borda.
- [ ] Correlacione um `429` com a ação **Block** da regra em **Security Events**. Confirme que a solicitação correspondente não chegou à origem e não gerou linha no SQLite. Registre a contagem observada, pois a atualização do contador na borda pode atrasar. [Cálculo da taxa no Cloudflare](https://developers.cloudflare.com/waf/rate-limiting-rules/request-rate/)
- [ ] Durante a mitigação, confirme que `GET /api/lead` e `POST` a uma rota de controle chegam à origem. Após o fim da mitigação, confirme que um novo `POST /api/lead` é aceito e grava uma linha.

Em 24/11/2026, a captura de **Domains** fornecida pelo operador mostrou `Showing 1–1 of 1` e apenas `velarcyber.com`, a zona de produção, com status **Active**. O plano não estava visível na captura. A revisão anterior do painel identificou essa zona como Free. A conta exibida não tinha uma zona de homologação separada. Nenhuma regra foi ativada e nenhum envio de teste foi feito nesta etapa. O Quick Tunnel encaminhou o `429` emitido pelo backend. A validação da regra nativa da zona continua pendente. O Worker temporário emitiu seu próprio `429` nos ensaios descritos a seguir.

## Teste do 429 no Cloudflare Worker

Em 24/11/2026, o Wrangler 4.168.0 publicou um Worker em `workers.dev` numa conta temporária do Cloudflare, sem contratar Business e sem vincular `velarcyber.com`. A fixture usou `lead-fixture@example.test` e não encaminhou tráfego nem gravou dados. O Worker chamou o binding **Rate Limiting** apenas para o método `POST` e o caminho exato `/api/lead`, com 2 requisições em 10 segundos por IP. [Binding Rate Limiting](https://developers.cloudflare.com/workers/runtime-apis/bindings/rate-limit/) · [Contas temporárias](https://developers.cloudflare.com/workers/platform/claim-deployments/)

| Solicitação | Resultado observado |
| --- | --- |
| Quatro `POST /api/lead` na mesma janela | `201`, `201`, `201`, `429 worker_rate_limited`. |
| `GET /api/lead` logo após o bloqueio | `200 outside_limit_scope`. |
| `POST /api/control` logo após o bloqueio | `200 outside_limit_scope`. |
| `POST /api/lead` após esperar 12 segundos | `201 fixture_accepted`. |

Todas as respostas mostraram `CF-Ray` com sufixo `GRU` e o marcador `X-Velar-Staging: lead-worker`. Como a fixture respondeu diretamente, a origem do `429` foi o Worker. A terceira resposta `201` é compatível com a atualização assíncrona do contador por localidade documentada pelo Cloudflare. A conta não foi reivindicada e tem expiração automática em uma hora.

## Teste integrado do Worker com a API e o SQLite

Em 24/11/2026, um Worker em uma conta temporária do Cloudflare encaminhou os `POST /api/lead` aceitos por um Quick Tunnel autenticado até a cópia da API Python em loopback. A cópia tinha o mesmo SHA-256 do ensaio local e manteve o próprio limite de cinco envios por hora. O Worker usou um limite de uma requisição por IP em dez segundos, escolhido para o ensaio. A API usou um SQLite descartável e registrou os IDs recebidos. Cada envio tinha um ID e um e-mail exclusivo de `example.test`. [Binding Rate Limiting](https://developers.cloudflare.com/workers/runtime-apis/bindings/rate-limit/) · [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

| Caso | Resposta | Recebidas pela API | Linhas no SQLite |
| --- | --- | ---: | ---: |
| Antes dos envios | Base vazia | 0 | 0 |
| `case-03` | `201` da API | 1 | 1 |
| `case-06` | `201` da API | 2 | 2 |
| `case-07` | `429 worker_rate_limited`, com marcador do Worker | 2 | 2 |
| `case-99`, enviado após 12 segundos | `201` da API | 3 | 3 |

A comparação antes e depois do `429` confirmou que `case-07` ficou ausente do registro de chamadas da API e que `case-07@example.test` ficou ausente do SQLite, inclusive após a recuperação. As respostas da tabela incluíram `CF-Ray` com sufixo `GRU`. A rodada também teve quatro `404` intermitentes sem marcador do Worker. As contagens ficaram iguais nesses casos, e as respostas ficaram fora da evidência de bloqueio. Dois envios passaram antes do `429`, comportamento compatível com o contador aproximado do Cloudflare.

O `PRAGMA integrity_check` retornou `ok`. A API e o túnel foram encerrados e o SQLite foi removido. Nenhuma rota, banco ou requisição de produção foi usado. O teste da regra nativa do WAF continua pendente.

## Reteste e diagnóstico dos 404

Em 24/11/2026, publicamos um Worker em uma conta temporária em `workers.dev` e usamos um Quick Tunnel autenticado para a mesma revisão da API Python em loopback. Cada chamada recebeu um ID fictício. O Worker registrou os IDs que entraram em seu código por uma rota de auditoria separada. As chegadas ao `POST /api/lead` e as linhas do SQLite foram medidas separadamente. O limite de teste do Worker foi de uma requisição por IP em dez segundos, com contador aproximado.

O `404` foi reproduzido em duas publicações. Na rodada concluída, apareceu na primeira checagem de disponibilidade e em uma nova conexão logo após uma checagem bem-sucedida. As duas respostas tinham `Server: cloudflare`, corpo em texto plano `error code: 1042` e `CF-Ray` no ponto de presença GRU. Os dois IDs estavam ausentes da auditoria do Worker e do registro da API. O `404` intencional de controle retornou JSON `outside_scope`, o marcador do Worker e um ID presente na auditoria. Depois da janela de teste, quatro novas conexões receberam `200` na checagem de disponibilidade.

O Cloudflare documenta `1042` para uma URL `workers.dev` sem Worker disponível para atendê-la. Como as chamadas vieram diretamente do cliente de teste, a evidência localiza os `404` reproduzidos no roteamento do Cloudflare antes da execução do Worker. A sequência é compatível com disponibilidade intermitente da rota recém-publicada. A causa interna da intermitência e os códigos das respostas históricas não foram confirmados. [Códigos de erro do Cloudflare Workers](https://developers.cloudflare.com/workers/observability/errors/)

| Caso | Resposta | Chamadas recebidas no POST da API | Linhas no SQLite |
| --- | --- | ---: | ---: |
| `lead-1` e `lead-2` | Dois `201` da API | 2 | 2 |
| `lead-3` | `429 worker_rate_limited` na borda | 2 | 2 |
| `recovery-0`, após 12 segundos | `201` da API | 3 | 3 |

O ID `lead-3` apareceu na auditoria de entrada do Worker. Ficou ausente do registro de chamadas ao `POST /api/lead` e do SQLite, inclusive após a recuperação. Um `500/1101` na primeira rodada impediu concluir aquela execução e não reapareceu na rodada final. O `PRAGMA integrity_check` retornou `ok`. O túnel e a API foram encerrados, a base descartável foi removida e a produção não foi acessada nem alterada.

## Diagnóstico do 1101 e reteste com prontidão

Em 24/11/2026, a variante de diagnóstico repetiu a chamada de auditoria do Worker antigo com `redirect: "error"`. O runtime da borda lançou um `TypeError` na auditoria. A versão final confirmou o motivo com a assinatura sanitizada `exception_audit_invalid_redirect_value`. A API recebeu zero chamadas e o SQLite ficou vazio. O código do runtime `workerd` aceita `follow` e `manual` para essa opção e lança `TypeError` ao receber `error`. Isso reproduz o defeito do caminho antigo que explica o `1101`. A pilha da ocorrência histórica não foi capturada. [Códigos de erro do Workers](https://developers.cloudflare.com/workers/observability/errors/) · [Validação no código do workerd](https://github.com/cloudflare/workerd/blob/main/src/workerd/api/http.c%2B%2B)

O fluxo corrigido usa `redirect: "manual"` na auditoria e no encaminhamento à API, rejeita redirecionamentos da API e registra exceções de auditoria sem propagar falhas da tarefa em segundo plano. O executor (`infra/cloudflare-lead-staging/retest.py`) exige seis respostas consecutivas `200 ready` em conexões HTTPS novas, com intervalo de dois segundos e confirmação da auditoria na origem. Qualquer falha zera a sequência. A rodada inicial do diagnóstico encontrou dois `404/1042` e um `500/1104` durante a prontidão. A rodada final encontrou três `404/1042`, seguidos de seis respostas válidas antes do primeiro `POST /api/lead`.

| Caso em homologação | Resposta | Chamadas no POST da API | Linhas no SQLite |
| --- | --- | ---: | ---: |
| Auditoria com a opção antiga | `502` diagnóstico, etapa de auditoria | 0 | 0 |
| Dois envios fictícios aceitos | Dois `201` | 2 | 2 |
| Envio bloqueado na borda | `429 worker_rate_limited` | 2 | 2 |
| Novo envio após 12 segundos | `201` | 3 | 3 |

O ID bloqueado constou da auditoria do Worker e ficou fora do registro do POST da API e do SQLite. A verificação de integridade retornou `ok`. O túnel e a API foram encerrados e o SQLite foi removido. A produção não foi acessada nem alterada. [Registro público sanitizado do reteste](https://github.com/raphaelguterres/cloudflare-429-edge-lab/blob/0dc62ad9144971a9da30d4b246514fb74dfcbf0e/docs/evidencias.md#registro-sanitizado-da-rodada-final)

Para repetir no Windows, use Python, Node com `npx.cmd`, a cópia da API com o hash verificado e o [cloudflared 2026.11.2 Windows amd64](https://github.com/cloudflare/cloudflared/releases/tag/2026.11.2). O executor usa exclusivamente uma conta temporária não reivindicada e credenciais aleatórias para o Worker e a origem. Inclua `--diagnose-legacy` para repetir uma vez a chamada com a opção antiga.

```powershell
python infra/cloudflare-lead-staging/retest.py --api-source ../velar-leads-api.py --cloudflared C:/caminho/cloudflared.exe
```

## Confirmação de gravação no navegador

Em 25/11/2026, um segundo ciclo em homologação reproduziu uma confirmação indevida diante de um HTTP `200` inesperado. A correção preserva os campos até receber HTTP `201` com `ok: true` no JSON. Os cinco testes de regressão passaram. No ensaio do Edge em loopback, o HTTP `201` válido veio da API Python local e gerou uma linha no SQLite descartável. As respostas inesperadas usadas nesse ensaio foram simuladas. Na conferência de 27/11, a correção seguia no PR #15 em rascunho. [Correção e evidências no PR #15](https://github.com/raphaelguterres/velarcyber-website/pull/15)

## Aceite

- [x] <!-- office-step: M2-1-1 --> Em 24/11/2026, o proprietário confirmou neste chat o formulário de avaliação como a entrada escolhida e aceitou o mapa e a evidência local como entrega do dia.
- [x] <!-- office-step: M2-1-2 --> Em 24/11/2026, o proprietário aceitou neste chat a fronteira entre o visitante público e a API como evidência do segundo passo, incluindo quem pode enviar, a autorização exigida e onde ela é verificada.
- [x] <!-- office-step: M2-1-3 --> Em 24/11/2026, o proprietário aceitou neste chat a revisão do risco de envios repetidos, o limite aplicado pela API e a evidência de bloqueio de gravação e recuperação em homologação como entrega do terceiro passo.

A inspeção complementar documenta os controles observados na época. A gravação e o limite foram confirmados em homologação diretamente na API, através do Caddy e pela borda temporária do Cloudflare. Na conferência de 05/12/2026, o roadmap publicado em `main` continuava com o M2 em andamento. O PR #13 da trilha registra os cinco critérios técnicos concluídos, com os dois ciclos de correção e a revisão do runbook, e segue em rascunho. [Roadmap publicado](https://github.com/raphaelguterres/raphaelguterres/blob/main/roadmaps/PROGRESSO.md#m2--appsec-e-devsecops--65110-h-estimadas) · [Roadmap em revisão](https://github.com/raphaelguterres/raphaelguterres/blob/459848e441a24e09ebff8415bd9799487ea7df66/roadmaps/PROGRESSO.md#m2--appsec-e-devsecops--65110-h-estimadas)
