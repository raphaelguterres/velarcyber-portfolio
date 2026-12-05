# M2 · Ciclo de correção do formulário de avaliação

**Revisão documental de 05/12/2026.** A rodada VELAR do M2 foi aceita. O PR #15 segue em rascunho para a confirmação de gravação do formulário. [Estado do formulário](M2-FLUXO-FORMULARIO-AVALIACAO.md)

Os caminhos de ferramentas exibidos sem link referem-se à cópia local usada nas verificações.

**Data do registro** 24/11/2026 · **Estado** Ciclo de correção e evidência de regressão aceitos pelo proprietário

O ciclo revisado é o do Worker temporário usado na homologação do formulário de avaliação da VELAR. A evidência reúne os resultados observados no ensaio de 24/11 e usa somente status HTTP e contagens agregadas.

| Etapa | Registro |
| --- | --- |
| Achado | Uma rodada de homologação terminou com erro `500/1101` no Worker. O diagnóstico isolado confirmou que o caminho anterior de auditoria usava um modo de redirecionamento rejeitado pelo runtime, produzindo `TypeError`. A pilha da ocorrência original ficou indisponível. |
| Correção | O Worker passou a tratar redirecionamentos manualmente, a recusar redirecionamentos da API e a registrar exceções da auditoria em segundo plano. O executor acrescentou uma checagem de prontidão que exige seis respostas consecutivas confirmadas na origem antes de enviar os dados fictícios. |
| Regressão observada | A rodada final passou pela checagem de prontidão. Dois envios fictícios retornaram `201` e criaram duas linhas. O envio limitado retornou `429`, com a API e o SQLite ainda em dois registros de chamada e duas linhas, respectivamente. Após a janela do ensaio, o próximo envio retornou `201` e elevou ambas as contagens para três. A verificação de integridade do SQLite retornou `ok`. |

O reteste confirmou que o envio válido voltou a chegar à API e que o limite continuou impedindo a gravação do envio recusado. A evidência se refere ao Worker temporário e à base descartável usados em homologação. [Diagnóstico e resultados do reteste](M2-FLUXO-FORMULARIO-AVALIACAO.md#diagnóstico-do-1101-e-reteste-com-prontidão) · Worker corrigido (`infra/cloudflare-lead-staging/worker.mjs`) · Checagem de prontidão no executor (`infra/cloudflare-lead-staging/retest.py`)

## Conferência da evidência de regressão

**Comportamento protegido.** Depois da correção da auditoria e do tratamento de redirecionamentos, o Worker de homologação deve encaminhar envios válidos à API, interromper no Worker o envio que excede o limite e aceitar um novo envio quando a janela termina. A requisição recusada deve continuar ausente do registro de chamadas da API e do SQLite após a retomada.

**Como o reteste distingue o bloqueio da gravação.** O executor exige respostas consecutivas de prontidão confirmadas na origem antes de enviar dados fictícios. No bloqueio, verifica o `429` identificado como resposta do Worker e compara as chamadas da API e as linhas do SQLite imediatamente antes e depois. Após a retomada, confere que apenas o novo envio acrescentou uma chamada e uma linha e que o envio recusado continua ausente. Verificações do executor (`infra/cloudflare-lead-staging/retest.py`)

| Caso | Resposta observada em 24/11/2026 | Chamadas à API | Linhas no SQLite |
| --- | --- | ---: | ---: |
| Envios aceitos | Dois `201` | 2 | 2 |
| Envio recusado no Worker | `429 worker_rate_limited` | 2 | 2 |
| Novo envio após a janela do ensaio | `201` | 3 | 3 |

A auditoria registrou a chegada do envio recusado ao Worker. A API e o SQLite continuaram sem esse envio, e a verificação de integridade do SQLite retornou `ok`. A conferência cruza o executor atual com o resultado registrado no ensaio anterior de homologação. [Resultado observado](M2-FLUXO-FORMULARIO-AVALIACAO.md#diagnóstico-do-1101-e-reteste-com-prontidão)

## Aceite

- [x] <!-- office-step: M2-4-1 --> Em 24/11/2026, o proprietário aceitou neste chat o vínculo entre o achado no Worker de homologação, a correção e os resultados de regressão como evidência deste passo do M2.
- [x] <!-- office-step: M2-4-2 --> Em 24/11/2026, o proprietário aceitou neste chat a conferência do comportamento protegido e do resultado de regressão do Worker em homologação como evidência deste passo do M2.
