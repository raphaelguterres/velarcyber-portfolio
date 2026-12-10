# VELAR Cyber · Recuperação automática do Zabbix

**Revisão documental de 05/12/2026.**

Em um reinício anterior da VPS da VELAR, precisei subir manualmente os componentes do Zabbix. O site podia voltar enquanto o monitoramento ainda estava parado. Automatizei essa recuperação e medi quanto tempo levou para o Escritório voltar a mostrar dados reais do servidor.

## O que implementei

Uma unidade do systemd executa a partida assim que o Docker está pronto. Ela inicia os contêineres existentes na ordem **PostgreSQL → Zabbix Server → frontend** e verifica a saúde do banco e do frontend. O Docker Compose reaproveita os contêineres e o volume que já existem.

## Como validei em produção

1. Antes do reinício autorizado de 5 de dezembro de 2026, confirmei o console da StayCloud, a validade do backup do Zabbix e o acesso ao site. Registrei os contêineres, o volume e o estado da coleta.
2. Executei um reinício normal da VPS. Confirmei o novo boot e que a unidade iniciou os três componentes sozinha, na ordem esperada. O banco manteve o mesmo volume, esquema e host monitorado.
3. Verifiquei a API do Zabbix, uma leitura nova no Escritório, uma amostra nova de memória do Agent 2 e a disponibilidade pública do site e do relatório.

## Resultados

| Verificação | Resultado observado |
| --- | --- |
| Partida automática concluída | **Cerca de 40 s** após o boot |
| Leitura nova do Zabbix no Escritório | **77 s** após o boot |
| Nova amostra de memória do Agent 2 | **90 s** após o boot |
| Site e relatório público | HTTP 200 no primeiro retorno observado, **32 s** após a primeira resposta HTTP 521 |

Os três primeiros tempos usam o relógio da VPS. O intervalo do site foi medido entre duas amostras externas.

O teste confirma a recuperação automática do monitoramento após um reinício controlado. A observação por sete dias segue em aberto.

- **Restauração executada pela VELAR · concluída.** A cópia de 25/11 foi restaurada em PostgreSQL isolado em 22,82 s. O SHA-256, 230 tabelas públicas e quatro contagens foram conferidos. [Resultado da restauração](https://github.com/raphaelguterres/velarcyber-website/blob/6bd6ba63709aeee1b2f38ecd81de191ea9a1bca7/restore-zabbix-20261125.json)
- **Aceite por outro operador · em aberto.** A validação independente aguarda o resultado original do outro operador. [Acompanhamento do aceite](https://github.com/raphaelguterres/velarcyber-website/pull/16)

[Roteiro e evidências da manutenção](OPERATIONS.md#5-december-2026-automatic-startup-result) · [Script de partida](https://github.com/raphaelguterres/velarcyber-website/blob/a72ecac66310bf39c50568e409eeacf73ff714a6/infra/zabbix-agent2/start-pilot.sh) · [Unidade systemd](https://github.com/raphaelguterres/velarcyber-website/blob/a72ecac66310bf39c50568e409eeacf73ff714a6/infra/zabbix-agent2/velar-zabbix-startup.service)
