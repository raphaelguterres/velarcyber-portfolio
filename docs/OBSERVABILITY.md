# Sprint 03 | Telemetria, detecção e resposta

**Revisão documental de 05/12/2026.** O Zabbix retomou automaticamente a coleta após o reboot autorizado de 05/12. O Grafana Cloud consulta os `429` do formulário em produção. O alerta SSH via Alloy foi validado com dados fictícios em 03/12 e a coleta contínua na VPS está pendente. A última evidência de 02/12 para a central Wazuh registrou `pending`. [Operação Zabbix](OPERATIONS.md#5-december-2026-automatic-startup-result) · [Piloto Grafana](../infra/grafana-telemetry-pilot/README.md) · [Central Wazuh](CONTINUOUS-MONITORING.md)

## Fluxo de eventos

- **Laboratório:** Caddy → arquivo JSON de acesso com permissão 0600 → leitura contínua no container. Nginx fica atrás do proxy.
- **Staging proposto:** Caddy → arquivo NDJSON persistente e restrito no host → Wazuh Agent → Manager → Indexer → Dashboard privado.
- **Sistema na VPS:** SSH, Docker e serviços do host ficam em uma trilha separada de journald. Primeiro confira os nomes das unidades no host. No Wazuh, use o coletor journald com filtros `_SYSTEMD_UNIT` para as unidades aprovadas.

O filtro remove o objeto `request` inteiro, os cabeçalhos de resposta e o
identificador de usuário do log de acesso. O evento conserva o relógio do
Caddy, status, duração e tamanho da resposta. O campo `http_status` distingue
o código HTTP do campo reservado `status` do Wazuh. Logs internos e de erros do
Caddy têm outro formato e podem conter metadados da requisição. Encaminhe ao
Wazuh apenas o arquivo de acesso dedicado.

## Acompanhar o laboratório no PC

No PowerShell, a partir da raiz do repositório:

```powershell
docker compose -p velar-watch --env-file NUL -f infra/compose.sprint01.yml up -d
docker compose -p velar-watch --env-file NUL -f infra/compose.sprint01.yml port proxy 8080
docker compose -p velar-watch --env-file NUL -f infra/compose.sprint01.yml exec proxy tail -n 5 -F /data/velar-access.jsonl
```

Abra a porta de loopback indicada no segundo comando e atualize a página para
ver um evento chegar no terminal. O arquivo do laboratório usa o tmpfs de
`/data` e os dados são descartados quando o container é recriado. A rotação
por tamanho e a retenção do Caddy foram definidas como referência. Meça o
volume do staging antes de definir limites persistentes no host.

O teste reproduzível em Linux/WSL é `bash infra/test-telemetry.sh`.
Ele cria um projeto Compose temporário, confirma HTTP 200, para apenas o
Nginx do teste e confirma HTTP 502 e a ausência de campos privados e
marcadores sintéticos no log. No GitHub Actions, a coleta termina e o Compose
é desligado antes de iniciar o Manager Wazuh 4.14.9 isolado. O
`wazuh-logtest` usa os registros coletados no mesmo job e verifica a regra
111300 no nível 0 para 200 e a regra 111301 no nível 7 para 502.

## Validação de ponta a ponta em staging

1. Após revisão, reaproveite apenas o bloco de logging sanitizado do Caddyfile do laboratório, ajustando o destino para o arquivo persistente. Se o Caddy estiver em container, monte somente o diretório dedicado de logs e mantenha escrita no UID do proxy. Valide com `caddy validate`.
2. Compare as IDs 111300 e 111301 com as regras personalizadas existentes no Manager. Instale o XML em `/var/ossec/etc/rules/` e valide com `wazuh-analysisd -t`. No Agent, mescle a entrada `localfile` do exemplo na configuração existente. Verifique permissão de leitura do agente no arquivo e após rotação.
3. Use um upstream isolado para produzir um 200 e um 502. Registre horário UTC de origem, horário de indexação e diferença entre eles. No Dashboard, filtre pela regra 111301 e pelo agente de staging. Confirme um alerta no 502 e ausência dele para o 200.
4. Confirme que a ingestão retoma depois da rotação, que o arquivo não vaza dados de requisição e que um evento relevante de serviço do host chega por journald. Se o painel ficar indisponível, consulte a origem local e compare os horários depois da recuperação.

O alerta 111301 indica resposta 5xx e inicia triagem de disponibilidade.
Confira a saúde do upstream, CPU e memória, mudança recente e alcance da
falha. Preserve o timestamp e o status de interesse. Só classifique como
incidente de segurança após correlacionar sinais relevantes. Para publicação,
use eventos sintéticos e resumos, sem logs operacionais ou endereços.

## Evidência em staging — 16/11/2026

- Caddy e upstream temporários na VPS, com publicação em loopback.
- HTTP 200 com o upstream saudável e HTTP 502 após parar o upstream de teste.
  O validador confirmou os campos esperados e a ausência dos marcadores
  sintéticos de query e cabeçalho.
- O Manager e o Indexer registraram um único alerta para o arquivo do teste,
  no agente 006, regra 111301, nível 7, com HTTP 502. O HTTP 200 não gerou alerta.
- O coletor temporário foi revertido e o agente voltou a `connected`. Os
  recursos de staging foram removidos. O site público respondeu HTTP 200.
- O arquivo ativo mudou de inode na rotação nativa do Caddy de staging
  com `roll_interval 35s`. Um HTTP 502 ficou no arquivo rotacionado e
  outro no novo arquivo ativo. O Nginx usado no ensaio retornava conteúdo
  sintético e apenas esse upstream foi interrompido.
- Os dois arquivos passaram na checagem de sanitização. O Manager e o
  Indexer registraram exatamente dois alertas da regra 111301, nível 7,
  com timestamps de origem correspondentes ao evento pré-rotação e ao
  pós-rotação. O segundo alerta apareceu no Indexer em uma consulta
  posterior. Isso confirma a retomada da coleta para o cenário ensaiado.
- O coletor temporário foi revertido ao concluir o ensaio de rotação,
  o Agent voltou a `connected` e os recursos temporários foram removidos.
  O site público respondeu HTTP 200.
- A VPS estava sincronizada por NTP. O Kali tinha NTP desativado e o
  Windows também apresentou desvio de cerca de 52 segundos em relação
  à sua fonte NTP consultada. A medição de latência depende da
  sincronização dos relógios. A ativação da coleta no Caddy de produção
  segue pendente de revisão.

## Validação do journald da VPS - 16/11/2026

O Wazuh Agent da VPS já coletava journald com o filtro
`_SYSTEMD_UNIT=ssh.service`. A validação aproveitou sessões SSH de
administração autorizadas, autenticadas por chave, com o Manager e o
Indexer do laboratório no Kali.

1. Selecionar no journald as mensagens de autenticação aceitas pelo
   serviço SSH e calcular o SHA-256 do texto de cada mensagem.
2. Comparar com o texto correspondente no Manager, filtrando pelo
   agente da VPS, origem `journald` e regra 5715.
3. Conferir no Indexer o mesmo ID de alerta do Manager e o mesmo hash.
   Registrar apenas contagem, ID da regra e nível como evidência.

Foram confirmadas cinco correspondências exatas nas três etapas.
O Wazuh registrou todas pela regra 5715, nível 3. O ensaio usou a
configuração existente e o escopo validado foi `ssh.service`.
O caminho até o Indexer depende da disponibilidade do laboratório no Kali.

- [Coleta filtrada de journald no Wazuh](https://documentation.wazuh.com/current/user-manual/reference/ossec-conf/localfile.html)


## Latência dos alertas em staging - 16/11/2026

Após habilitar NTP no Kali, a VPS e o Kali reportaram sincronização.
As últimas amostras de offset NTP observadas antes do ensaio foram
aproximadamente +0,13 ms na VPS e +1,09 ms no Kali.

O teste gerou cinco respostas HTTP 502, espaçadas em cerca de quatro
segundos, em uma instância temporária do Caddy acessível via loopback.
O Manager e o Indexer registraram cinco alertas da regra 111301, nível
7. As respostas HTTP 200 de controle ficaram no log de acesso e a
consulta encontrou somente os cinco alertas esperados. A checagem de
sanitização passou.

| Do timestamp do Caddy até | Mínimo | Mediana | Máximo |
| --- | ---: | ---: | ---: |
| Registro do alerta no Manager | 0,234 s | 0,290 s | 0,481 s |
| Primeira consulta que encontrou o alerta no Indexer | 3,061 s | 7,079 s | 11,097 s |

O observador executou no Kali, com consultas iniciadas aproximadamente
a cada segundo e janela máxima de 1,4 s entre o início da consulta
anterior e a resposta da seguinte. O tempo até a primeira resposta
que encontrou o alerta inclui a espera pela próxima consulta. Os
valores descrevem cinco amostras sintéticas em staging. A configuração
temporária do coletor foi revertida e os recursos do teste foram removidos.

- [OpenSearch e visibilidade dos documentos em busca](https://docs.opensearch.org/latest/api-reference/document-apis/index/#refresh-behavior)


- [Caddy access logging](https://caddyserver.com/docs/caddyfile/directives/log)
- [Wazuh logtest](https://documentation.wazuh.com/current/user-manual/reference/tools/wazuh-logtest.html)
