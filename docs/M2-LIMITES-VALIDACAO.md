# M2 · Limites da validação do formulário VELAR

**Revisão documental de 05/12/2026.** O teto e os critérios deste roteiro seguem vinculados ao ensaio isolado. O monitoramento atual da produção consulta métricas do formulário no Grafana Cloud. [Decisão de telemetria](DECISAO-TELEMETRIA-GRAFANA.md)

**Data do registro** 24/11/2026 · **Estado** Escopo aceito pelo proprietário

## Ambiente e escopo

O ambiente escolhido é a **homologação própria e isolada do formulário de avaliação da VELAR**, em `127.0.0.1`. Use a cópia local do site, o Caddy local, quando fizer parte do ensaio, e a cópia da API Python com uma base SQLite vazia e descartável. Use somente dados fictícios no domínio reservado `example.test`. A porta pode ser efêmera e deve ser anotada antes de iniciar.

O escopo cobre a leitura de saúde do serviço local, o carregamento dos arquivos necessários ao formulário e a verificação funcional de `POST /api/lead` com entradas sintéticas. Produção, portal de clientes, bordas públicas, túneis, serviços de terceiros e bases reais ficam fora do escopo deste registro. [Evidência anterior da API em loopback](M2-FLUXO-FORMULARIO-AVALIACAO.md#teste-http-em-homologação-isolada) · [Evidência anterior com Caddy local](M2-FLUXO-FORMULARIO-AVALIACAO.md#teste-de-integração-pelo-caddy-em-homologação)

## Limite de requisições

Cada sessão pode emitir **até 12 requisições no total**, com **no máximo uma por segundo e uma em andamento**. Conte todas as chamadas HTTP do ensaio, inclusive as de saúde, os recursos do formulário e as que terminarem em erro. Use uma origem local previamente conferida, mantenha retentativas automáticas e seguimento de redirecionamentos desativados e encerre a sessão ao atingir o teto. O teto é um orçamento da validação, separado do limite que a API aplica aos envios.

## Quando interromper para revisão

Interrompa a sessão no primeiro destes sinais e registre o motivo antes de qualquer nova chamada.

| Sinal | Ação |
| --- | --- |
| Teto de 12 chamadas atingido ou casos previstos concluídos | Encerre a sessão e consolide a evidência. |
| `429`, `5xx`, timeout ou outro resultado fora do esperado | Pare e registre horário, método, rota, status e contagem de chamadas. |
| Destino fora do loopback, redirecionamento inesperado, dado real ou dúvida sobre a base | Pare e confira o isolamento e o escopo com o proprietário. |
| Contagem de registros diverge do resultado esperado ou aparece efeito fora da base descartável | Pare e registre as contagens antes e depois para revisão. |

Ao interromper por desvio, retome somente após revisar a causa, confirmar novamente o ambiente e combinar uma nova sessão com o proprietário. A evidência do ensaio deve registrar revisão da aplicação, endereço local, total de chamadas, status observados, contagens no SQLite e motivo de encerramento, com dados sanitizados.

Este passo documenta o escopo e usa como referência os ensaios anteriores já registrados. Sua execução nesta conversa consistiu em revisar a evidência existente e preparar os limites para aceite.

## Aceite

- [x] <!-- office-step: M2-3-1 --> Em 24/11/2026, o proprietário confirmou neste chat a homologação em loopback como ambiente autorizado para este escopo e aceitou o teto de requisições e as condições de parada para revisão.
