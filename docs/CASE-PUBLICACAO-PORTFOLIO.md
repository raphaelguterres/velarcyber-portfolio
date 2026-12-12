# VELAR Cyber · Publicar um repositório de operação sem vazar a operação

**Revisão documental de 12/12/2026.**

O repositório da VELAR nasceu privado. Ele guarda o código do site e a documentação da defesa da VPS de produção, com evidências reais: prints, logs resumidos, nomes de máquinas e endereços da rede privada. Para mostrar o projeto em processos seletivos, eu precisava de uma versão pública. O problema é que tornar o repositório público expõe também **todas as versões antigas** de cada arquivo, e não só o estado atual.

## O que a auditoria encontrou

Antes de abrir qualquer coisa, auditei o histórico inteiro, não só a versão atual dos arquivos.

| Verificação | Resultado |
|---|---|
| Gitleaks em 318 commits e 49 refs de pull request | Nenhum segredo. Só um falso positivo conhecido, num commit que estava apenas numa tag de arquivo |
| IP público da VPS | Ausente da árvore, do histórico, de 21 logs de deploy e dos textos dos PRs |
| E-mail pessoal | Presente como autor em 210 commits |
| Dados internos em documentação | Nome do bucket de backup, IPs da rede privada NetBird, endereço privado no Azure, nome da stack do Grafana Cloud |
| Mapa de acessos | Um documento listando como se chega a cada serviço |
| Print do Wazuh | Hostname do servidor e três IPs da rede privada visíveis, incluindo o do meu PC |

Nenhum item era uma credencial, mas juntos eles formam um **mapa de alvos**: quais máquinas existem, como se falam e por onde se administra.

## Por que um repositório novo

Corrigir os arquivos no `main` não resolve, porque as versões antigas continuam no histórico. Reescrever o histórico do repositório privado também não basta: o GitHub mantém os refs de pull requests fechados (`refs/pull/N/head`), que não podem ser apagados e continuam apontando para os commits antigos.

Por isso a versão pública é **outro repositório**, o [velarcyber-portfolio](https://github.com/raphaelguterres/velarcyber-portfolio), gerado a partir do privado com o histórico já limpo. O privado continua sendo a fonte de verdade da operação.

## Como a cópia é gerada

O [`scripts/publicar_portfolio.py`](../scripts/publicar_portfolio.py) clona uma branch do privado numa pasta temporária e reescreve o histórico com o `git-filter-repo`:

1. **Identidade:** o e-mail pessoal vira o endereço `noreply` do GitHub, como autor e como committer.
2. **Textos:** valores internos são trocados por descrições (`<ip-netbird>`, `<servidor>`) em todas as versões de todos os arquivos e nas mensagens de commit.
3. **Arquivos inteiros:** o mapa de acessos e o inventário da VPS saem de todos os commits.
4. **Imagens:** as versões antigas do print do Wazuh são trocadas pela versão com tarja.

As regras ficam numa pasta `privado/`, fora do Git. Publicar a lista do que foi removido entregaria exatamente o que se quis esconder.

Antes de qualquer envio, o script confere a cópia e recusa seguir se encontrar:
- uma identidade fora da lista permitida;
- um padrão proibido em qualquer versão de qualquer arquivo ou em qualquer mensagem;
- um caminho removido que reapareceu;
- um dos blobs originais do print.

O resultado também passa no Gitleaks.

## Sincronizar sem reescrever o público

O `git-filter-repo` é determinístico: a mesma base gera os mesmos commits. Cada nova sincronização produz uma continuação exata do que já foi publicado, e o envio ao público é um **fast-forward**, sem force push.

Isso permitiu proteger a `main` do repositório público. Quem não é administrador precisa abrir pull request e resolver as conversas, e ninguém pode forçar push nem apagar a branch. O envio da sincronização entra pela permissão de administrador, e o GitHub registra o desvio da regra a cada envio.

## O que deu errado no caminho

- **Conteúdo novo sem auditoria.** Na primeira sincronização depois da publicação, outra sessão de trabalho tinha mesclado o Command Center, que incluía um inventário de reconhecimento da VPS de produção: portas, serviços em escuta e detalhes das contas do Zabbix. O script não teria barrado esse arquivo, porque ele não continha nenhum dos padrões conhecidos. Ele só ficou de fora porque revisei o conteúdo novo antes de enviar. A lista de arquivos removidos passou a ser configurável em `privado/`, e a revisão do que entrou desde a última publicação virou parte de cada sincronização.
- **A tarja curta.** A primeira versão da tarja no print do Wazuh deixou dois dígitos de um IP visíveis. A imagem foi refeita e conferida de novo antes da publicação.
- **Robôs no espelho.** Com o Actions ligado no público, os workflows falhavam por depender de recursos do privado, e o Dependabot abria PRs que nunca seriam mesclados lá. O Actions foi desligado no público. Um desses PRs, porém, revelou que o filtro de versões do Nginx no privado não funcionava com tags com sufixo, e a regra foi corrigida.

## Resultado

| Item | Valor |
|---|---|
| Commits publicados | 233 em 12/12/2026, todos com o endereço `noreply` |
| Padrões proibidos em qualquer versão | 0 |
| Gitleaks no histórico público | Sem vazamentos |
| Envios ao público depois da primeira publicação | Todos fast-forward |

## O que eu faria diferente

- Separar desde o início a documentação de operação (com nomes e endereços reais) da documentação de portfólio.
- Configurar o e-mail `noreply` antes do primeiro commit.
- Tratar a revisão do conteúdo novo como passo obrigatório do script, e não como hábito do operador.
