# SEC-02 — Homologação e troca controlada do Caddy

**Revisão documental de 05/12/2026.** A promoção descrita neste runbook é a do SEC-02. A integração do PR #21 em 02/12, horário de Brasília, atualizou o build e o scan do CI do Sprint 01. [CI e escopo](DEVSECOPS.md)

Responsável: Raphael Guterres, VELAR. Registro iniciado em 16/11/2026 BRT.
O caso de vulnerabilidade permanece em [VELAR-SEC-001](VELAR-SEC-001.md).

## Decisão operacional

Separei a correção da dependência de uma mudança de arquitetura. A troca proposta
mantém o host networking, os volumes, a configuração e as restrições existentes
do proxy. Ela não transforma o proxy em um container sem root. Esse hardening
exige um ensaio próprio para portas privilegiadas e renovação de certificados.

O inventário confirmou certificados públicos **Let's Encrypt via ACME** na origem.
Não há Cloudflare Origin CA nesta configuração. O Caddy aceita as redes do
Cloudflare e loopback e encaminha o site e a API de leads para portas locais.
O access log sanitizado foi acrescentado somente à homologação; sua ativação
permanente no proxy público é uma mudança separada.

## Ferramenta e limites

[`deploy/caddy_candidate.py`](https://github.com/raphaelguterres/velarcyber-website/blob/20de11f29c5763890246859ee1a078ecafc987bb/deploy/caddy_candidate.py) roda como root na VPS.
Ela não recebe token de registry. O operador transfere por SSH o arquivo Docker
exportado pelo CI privado, junto aos valores de checksum, image ID e digest
registrados pela mesma execução.

- O checksum SHA-256 protege o arquivo transferido. O identificador do CI
  identifica a configuração OCI. O digest GHCR identifica o manifesto no
  registry. O armazenamento containerd da VPS identifica a imagem importada
  pelo manifesto OCI do arquivo exportado, distinto do hash da configuração.
- A procedência do trio depende do download autenticado da execução revisada do
  CI. O script não consulta o GHCR nem substitui a revisão dessa evidência.
- O helper copia o arquivo para uma área de root, verifica novamente o hash,
  verifica o hash do blob de configuração, de cada camada descomprimida e do
  manifesto OCI que os referencia. Após importar, confere `RootFS.Layers` e a
  configuração runtime, Linux/amd64 e `golang.org/x/net` v0.62.0.
- O manifesto original do registry usa camadas comprimidas e não está no
  `docker save` recebido. Seu digest não é recalculado pelo helper. A associação
  entre esse digest, o hash da configuração e o arquivo continua baseada na
  exportação autenticada do CI. Nenhuma tag mutável substitui essa evidência.
- A homologação copia somente os certificados necessários para diretório 0700,
  com arquivos 0600. Não imprime chaves, configurações ou logs brutos.
- O listener de teste é `127.0.0.1` em porta efêmera. O container usa filesystem
  somente leitura, capabilities removidas e limites de memória/CPU/PIDs.
- A configuração real é adaptada para JSON. A homologação substitui o listener,
  desativa emissão/renovação ACME e carrega as cópias dos certificados existentes.
  As regras de encaminhamento e controle de origem permanecem as reais.
- O ensaio faz somente GET no site, no health check de leads e em uma rota
  inexistente. Não cadastra leads ou modifica dados de clientes.

## Critérios de aceite em homologação

1. Imagem anterior: TLS validado pela trust store do sistema e pelos nomes
   `velarcyber.com` e `www.velarcyber.com`; site HTTP 200, health da API 200 e
   rota inexistente 404.
2. Candidata: mesmo conteúdo do site, `nosniff` e mesmos certificados.
3. Falha sintética no upstream do listener de teste: HTTP 502 mantendo TLS.
4. Retorno à imagem e à configuração anteriores do ensaio: HTTP 200.
5. Log sanitizado contém 200/404/502, sem objeto da requisição, cabeçalhos,
   identidade ou marcadores sintéticos enviados na query e no header.
6. Produção permanece com o conteúdo e os certificados anteriores. O container
   temporário e as cópias dos certificados são removidos.

O ensaio gera um `stage-result.json` 0600 em `/var/lib/velar-caddy-change/`.
Uma execução `--baseline-only` testa a ferramenta com a imagem existente e
**não habilita promoção**.

## Execução com a candidata

Instale o helper como root, modo 0700, sem permissão de escrita para outros
usuários. Substitua os valores abaixo pela evidência autenticada do CI:

```bash
sudo /usr/local/sbin/velar-caddy-candidate stage \
  --archive /CAMINHO/PRIVADO/caddy-image.tar \
  --archive-sha256 SHA256_DO_ARQUIVO \
  --image-id sha256:IMAGE_ID_REVISADO \
  --registry-ref ghcr.io/raphaelguterres/velar-caddy-sec001@sha256:DIGEST_REVISADO
```

Depois de revisar o resultado e os checks do CI, use o ID gerado pelo ensaio:

```bash
sudo /usr/local/sbin/velar-caddy-candidate promote --change-id ID_DO_ENSAIO
```

A promoção recusa divergências na imagem, configuração ou conteúdo observados
na homologação. Faz uma cópia privada dos volumes e da configuração antes de
alterar o serviço. Preserva o container anterior parado e com nome próprio.
Um lock impede duas promoções simultâneas. Os estados são gravados por troca
atômica com `fsync`, para não deixar o processo de recuperação com JSON parcial.
Eventuais overrides de ambiente usam arquivo 0600, sem valores na linha de comando.

Antes de parar o proxy, agenda um processo independente do SSH pelo systemd.
Se a sessão for interrompida antes de registrar saúde, esse processo tenta
recuperar o container anterior em 180 segundos. Erros normais durante a troca
acionam a recuperação imediatamente. Há uma breve interrupção entre parar o
proxy anterior e iniciar a candidata; isto não é um deploy sem downtime.

A candidata deve responder no listener real 443 com TLS, site, health da API e
404 verificados. Também é feita uma consulta HTTPS pelo hostname público, via
Cloudflare. Somente então o resultado recebe o estado `healthy` e o timer de
recuperação é cancelado.

## Rollback e limitações

```bash
sudo /usr/local/sbin/velar-caddy-candidate rollback --change-id ID_DO_ENSAIO
```

O rollback confirma a identidade do container anterior e da candidata antes
de remover a candidata. Reativa o container anterior com seus volumes e
configuração originais e repete a verificação de saúde.

Os snapshots privados de volumes ficam disponíveis para recuperação manual;
o rollback automático não sobrescreve certificados ou outros arquivos de dados.
A candidata troca apenas uma dependência mantendo a versão do Caddy, mas uma
mudança futura de formato de armazenamento exige uma nova análise.

O timer depende de systemd e Docker saudáveis. Ele não cobre indisponibilidade
do host, perda de disco ou reinicialização durante a janela da troca. Preserve
acesso independente ao console da VPS. Um resultado HTTPS 200 pela borda não
comprova por si só configurações de WAF, Full(strict) ou Authenticated Origin Pulls.

## Evidência já obtida

Ensaio baseline `20261117T010424Z-c32bcf47`, 16/11/2026 22:04 BRT:

| Verificação | Resultado |
| --- | --- |
| Certificados reais e ambos os hostnames | Cadeia e hostname verificados; fingerprints preservados |
| Site, API de saúde e rota inexistente | 200, 200 e 404 |
| Upstream sintético indisponível | HTTPS 502 |
| Rollback no listener privado | HTTPS 200; conteúdo preservado |
| Eventos de acesso | 13 registros sanitizados |
| Produção e limpeza | Produção inalterada; container e cópias de certificados removidos |

O teste baseline valida o procedimento de ensaio. Isoladamente, não comprova
implantação da candidata em produção. A homologação e a promoção estão
registradas nas etapas seguintes.

### Candidata do CI homologada na VPS

Ensaio `20261117T011148Z-bcd2d50b`, 16/11/2026 22:11 BRT, usando a exportação
privada da [execução 43992573304](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43992573304).
Os mesmos seis critérios acima passaram com a candidata: certificados e conteúdo
preservados, site/API 200, rota inexistente 404, falha 502 e rollback 200,
13 registros sanitizados. O build-info confirmou a substituição por x/net v0.62.0.
A produção continuou usando a imagem anterior ao fim desse ensaio.

| Identificador | SHA-256 |
| --- | --- |
| Arquivo exportado pelo CI | `208642e8182b8eb353e831afe391698985c00940f7b11ebe5684bdd859cde5de` |
| Configuração OCI / ID no CI | `8ee7a1276a59103a90d14442fc7947677adaf952d9d0086d806f3663e471160c` |
| Manifesto OCI exportado / ID no containerd da VPS | `f50128ccc65c87b774a2686f0d8c790cc09cad50b2c50e9e37fe948fe0aa951b` |
| Manifesto no GHCR privado | `3e4d00e6e1a764114247163b4079090ebc2d72b2fcbe40b98b20650fe0df046d` |

A primeira tentativa bloqueou corretamente a divergência entre o ID apresentado
no CI e o ID do containerd. Analisei o formato do arquivo e acrescentei a
verificação dos hashes de configuração, sete camadas e manifesto exportado,
seguida da comparação das camadas e configuração importadas. A diferença de
representação foi explicada e verificada; não foi criada exceção por tag.

### Promoção concluída em produção

Após revisão do helper, do mapeamento de conteúdo e do ensaio, confirmei os checks
do commit `90fb5592a666a06d6fb34c5e740cd2be39ed38fc`: o
[gate DevSecOps 43993750632](https://github.com/raphaelguterres/velarcyber-website/actions/runs/43993750632)
e os checks de infraestrutura, site e ferramenta de deploy passaram. Executei
a promoção do mesmo change ID pelo terminal do PC, via SSH administrativo.

O helper registrou `healthy`, sem acionar o rollback. Na verificação realizada
em **16/11/2026, 22:14 BRT**, obtive:

| Controle após a troca | Evidência observada |
| --- | --- |
| Imagem executada no proxy | ID containerd `sha256:f50128ccc65c87b774a2686f0d8c790cc09cad50b2c50e9e37fe948fe0aa951b` |
| Dependência no binário em execução | Override efetivo `golang.org/x/net` v0.62.0 |
| TLS da origem para os dois hostnames | Cadeia, nome e fingerprints verificados; conteúdo do site preservado |
| Site / health da API / rota inexistente | 200 / 200 / 404 |
| Caminho público via Cloudflare | HTTPS 200 |
| Acesso direto à origem a partir do PC | HTTPS 403, com TLS verificado e SNI oficial |
| Portal privado | HTTP 200 em loopback |
| PostgreSQL | `healthy` |
| Wazuh Agent | `connected` |
| Guarda automática de recuperação | Timer cancelado; `inactive/dead`, unidade transitória descarregada |
| Recuperação preservada | Container anterior parado; snapshot privado root-only, diretório 0700 |

O container anterior foi mantido como
`velar-caddy-previous-20261117t011148z-bcd2d50b`. A configuração pública,
os volumes de certificados, o firewall e o acesso SSH permaneceram os mesmos.
O teste confirma a aplicação da correção e a saúde observada; não conclui uma
investigação retroativa de exploração nem a revisão completa da borda.

Os testes offline cobrem hash incorreto, promoção indevida de baseline, drift,
interrupção antes de renomear o proxy, recusa de remoção de container alheio e
desarme do processo de recuperação após sucesso. Também cobrem adulteração de
camada, configuração e manifesto, escrita atômica do estado e timeout sem segredo.
Os 15 testes específicos passaram no Linux sob usuário sem root; os 19 testes
do diretório `deploy` passaram no Windows. Rode:

```bash
python3 -B -m unittest discover -s deploy -p 'test_*.py'
```

Referências de formato: [identidade de imagem no containerd/nerdctl](https://github.com/containerd/nerdctl/blob/main/docs/command-reference.md)
e [fluxo de conteúdo OCI no containerd](https://containerd.io/docs/main/content-flow/).
