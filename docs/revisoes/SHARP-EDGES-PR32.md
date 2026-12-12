# Análise sharp-edges — PR #32

Skill: `sharp-edges` (Trail of Bits). Feita em 2026-12-11, sobre o head `928e753`, que já inclui as correções M1 e M2 da [revisão diferencial](REVISAO-DIFERENCIAL-PR32.md).

A pergunta aqui é diferente da revisão diferencial: não "há um bug?", e sim "o caminho mais fácil de usar ou configurar isto leva a algo inseguro?".

## Resumo

| Severidade | Quantidade |
|---|---|
| Crítica | 0 |
| Alta | 0 |
| Média | 1 |
| Baixa | 3 |

O coletor do Sentinel e os scripts de exportação são bem resistentes a uso errado. A configuração recusa campos a mais e valores vazios, os arquivos sensíveis precisam ser só do root, o modo de teste (`--mock-api`) só aceita loopback e homologação, e o envio real para o piloto exige uma janela de aprovação com destino fixo. As arestas que sobraram estão em scripts de instalação e em fontes que somem sem aviso.

## Achados

### S1 — A rede da central Wazuh fica privada por um detalhe de aspas do PowerShell 🟡 Média

**Onde:** `infra/wazuh/sec06-azure/criar-central.ps1`.

**Categoria:** degrau de configuração (configuration cliff) e falha silenciosa.

A ausência de IP público e de regra de entrada depende de passar `--public-ip-address '""'` e `--nsg '""'` ao `az`. Testei no PowerShell 5.1 desta máquina: o `.cmd` recebe `""`, que o `az` trata como vazio, e foi assim que a VM saiu sem IP público (registrado em `docs/CONTINUOUS-MONITORING.md`). Mas:

- No PowerShell 7.3 ou mais novo, a passagem de argumentos para programas nativos mudou, e o mesmo texto pode chegar ao `az` como dois caracteres de aspas, não como vazio. Não consegui testar, porque o `pwsh` não está instalado aqui.
- Se o `az` receber o argumento como ausente, o padrão dele é criar IP público e um NSG com a porta 22 aberta para a internet.
- O script usa `$ErrorActionPreference = 'Continue'` e não confere o resultado: imprime `ipPublico` na tela, mas segue em frente se ele vier preenchido.

**Adversário:** o desenvolvedor apressado, que roda o mesmo script em outro PowerShell ou copia a linha para outro script.

**Correção sugerida:** depois do `az vm create`, consultar `publicIps` e as regras de entrada do NSG e abortar (ou remover a VM) se algum existir. Assim a garantia vira verificação, não convenção de aspas.

### S2 — Fonte de log ausente some sem aviso 🟢 Baixa

**Onde:** `siem/collect_sentinel_vps.py`, `collect_file()`, e `siem/vps_sources.py`, `read_new_lines()`.

**Categoria:** falha silenciosa.

Quando `/var/log/fail2ban.log` ou `/var/log/velar-security/access.jsonl` não existem, `read_new_lines` devolve `None` e o coletor só retorna, sem marcar `source_error`. Os caminhos são fixos no código. Se o Fail2ban passar a escrever no journal, o que algumas versões novas fazem por padrão, ou se o log do Caddy mudar de lugar, a detecção daquela fonte para e a rodada continua "verde".

**Correção sugerida:** marcar uma métrica própria (por exemplo `source_missing`) quando a fonte nunca existiu ou desapareceu, e fazer a rodada sair com código diferente de zero, como já acontece com `source_error`.

### S3 — A chave do EventId aceita valores fracos óbvios 🟢 Baixa

**Onde:** `siem/sanitize_ssh_journal.py`, `read_key()`.

**Categoria:** padrão perigoso.

A função exige 64 caracteres hexadecimais, mas aceita qualquer valor: `000…0`, que é o usado nos testes (`bytes(32)`), ou uma sequência repetida copiada de um exemplo. Com uma chave conhecida, os IDs `j1_…` deixam de ser opacos para quem também conheça o identificador da máquina e o cursor.

**Correção sugerida:** recusar chaves com todos os bytes iguais. O README pode trazer o comando de geração (`openssl rand -hex 32`), para que o caminho mais curto seja o seguro.

### S4 — A sonda do Zabbix lê a senha do primeiro arquivo achado em qualquer `/home` 🟢 Baixa

**Onde:** `infra/wazuh/sec06-azure/zabbix-sonda-wazuh.py`.

**Categoria:** degrau de configuração.

O script roda como root e, se o arquivo da senha não estiver em `/root`, usa o primeiro `/home/*/.local/share/velar-zabbix-pilot/.panel-password` que encontrar, sem conferir dono nem permissão. Um usuário local pode plantar esse arquivo. O efeito prático é pequeno: o nome de usuário é digitado pelo operador, então uma senha plantada só faz o login falhar. Mesmo assim, o script confia num arquivo que qualquer usuário controla.

**Correção sugerida:** aceitar só arquivos com dono e permissão esperados (dono do próprio home e modo 600), ou sempre pedir a senha quando não houver arquivo em `/root`.

## Correções aplicadas

- **S1:** `criar-central.ps1` confere, depois de criar a VM, que não há IP público, NSG na NIC nem regra de entrada liberada no NSG da sub-rede. Se algum existir, o script para com erro e mostra o comando para apagar a VM. Sintaxe conferida no PowerShell 5.1; o caminho do PowerShell 7 continua sem teste.
- **S2:** fonte de log ausente marca `source_missing` e a rodada sai com código diferente de zero, sem parar as outras fontes. Há teste.
- **S3:** `read_key` recusa chaves com todos os bytes iguais e indica `openssl rand -hex 32`. Há teste. Dois testes antigos usavam chaves assim e passaram a usar chaves sem repetição.
- **S4:** ficou como recomendação.
- Suíte SIEM: 97 testes passando (11 pulados).

## Pontos verificados sem aresta

| Ponto de escolha | Casos de borda testados | Resultado |
|---|---|---|
| `load_config` do coletor | Campo a mais ou faltando, valor vazio, UUID zerado, caminho relativo, arquivo com permissão de grupo | Todos recusados. |
| Destino do envio | `http`, host diferente de 127.0.0.1 sem `--mock-api`, endpoint fora da DCR aprovada | Recusados. `--mock-api` só aceita loopback com porta e só homologação. |
| Envio real ao piloto | Sem arquivo de aprovação, fora da janela, aprovação alterada durante o envio | Recusado. A janela é conferida de novo antes de cada tentativa. |
| `--synthetic-event-id` | Fora de homologação ou sem mock | Recusado. |
| `--pilot-pair` | Ambiente diferente de `vps-pilot`, sem `--stable-event-id`, lote diferente de um login e um heartbeat, IDs repetidos | Recusado. |
| Regras agendadas do Sentinel | Valor padrão de `enabled` | Saem desabilitadas (`enabled: False`). |
| Cotas | `PRIORITY_RESERVE` maior que a cota de sinais | O restante fica em zero (`max(0, …)`), sem cota negativa. |
| Unidade systemd | Execuções sobrepostas | O lock `LOCK_NB` recusa a segunda rodada e ela sai com erro. |

## Limites

- Fiz a análise eu mesmo, sem o agente `sharp-edges-analyzer`.
- O comportamento de S1 no PowerShell 7 não foi testado.
- Não olhei a documentação (`docs/*`) nem as regras KQL além do valor padrão de `enabled`.
