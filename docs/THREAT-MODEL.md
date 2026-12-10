# VELAR — Modelo de ameaças do site e portal

**Revisão documental de 05/12/2026.** As novas evidências incluem o ensaio de Object Lock em laboratório, a recuperação automática do Zabbix na VPS e a consulta de `429` no Grafana Cloud. A reconstrução integral, a central Wazuh independente e o mTLS da origem seguem abertos. [Estado de segurança](SECURITY-STATUS.md)

**Responsável:** Raphael Guterres, proprietário do sistema e responsável pela segurança.  
**Revisão:** 16/11/2026, 21:57 BRT. **Escopo:** SEC-09, com dependências em SEC-01/03/06/07/08/10.

## Decisão de segurança

Modelei os caminhos públicos e administrativos separadamente, porque uma falha no
formulário comercial não deve permitir acesso ao portal, ao banco ou aos eventos
de segurança. Esta revisão registra ameaças e controles observados; não declara
conformidade completa com o OWASP ASVS nem ausência de vulnerabilidades.

O código do portal revisado é o da branch de trabalho privada. A configuração da
VPS foi consultada por SSH somente para leitura. Não presumo que os controles da
branch já estejam implantados em produção. Os testes desta revisão na borda foram
GETs normais, sem carga, exploração ou submissão de dados ao formulário.

Base de código consultada: portal `cdc97fdc0189a1f07cd6b8254dee9b7c3dccc9f8` e
telemetria `0cb289be3059169855d8b474a6985f4ae01269c0`. As correções paralelas desta
rodada precisam vincular seus próprios commits e resultados antes do encerramento.

## Ativos e fronteiras de confiança

| Fluxo | Fronteira | Ativo e consequência de comprometimento |
| --- | --- | --- |
| Navegador → Cloudflare → Caddy → Nginx | Internet, provedor de borda e host | Integridade do conteúdo institucional e disponibilidade comercial |
| Navegador → `/api/lead` → serviço local | Entrada pública e persistência de leads | Dados de contato, integridade dos registros e uso abusivo do serviço |
| Administrador → SSH → portal em loopback | Chave do operador, host e sessão da aplicação | Sessões, achados de clientes e eventos administrativos |
| Portal → PostgreSQL | Aplicação e rede Docker interna | Separação entre clientes, autenticação e registros de segurança |
| Caddy/journald → Agent → Manager → Indexer | Host de origem, transporte e central | Completude, disponibilidade e minimização da telemetria |
| Backup local → Restic → destino externo | Produção, credencial de backup e recuperação | Recuperabilidade após perda ou comprometimento da VPS |
| Repositório → CI → imagem → implantação | Autor, automação, registry e servidor | Integridade da cadeia de atualização |

O portal e PostgreSQL estavam na rede `velar_backend` com `internal=true` e
somente esses dois containers. O portal publicava HTTP em loopback e o banco não
publicava portas no host. O site público devolveu 404 para as duas rotas
administrativas testadas. Esses controles reduzem exposição; não substituem
autorização no servidor nem isolamento por cliente.

## Análise STRIDE

| ID | Categoria | Cenário concreto | Controle observado | Risco residual / decisão | Aceite verificável |
| --- | --- | --- | --- | --- | --- |
| TM-01 | Falsificação de identidade | Uso de senha, sessão ou chave roubada para acessar achados e logs | SSH por chave; root, senha e autenticação interativa desativados. Portal consulta sessão e vínculo ativo; cadastro público desativado | MFA e recuperação segura do portal continuam pendentes. Chaves e sessões precisam de revogação operacional | Sessão revogada e vínculo removido deixam de acessar dados; MFA antes de dados reais |
| TM-02 | Adulteração | Trocar um identificador de cliente/achado para ler ou modificar outro cliente | Consultas parametrizadas e funções do schema `portal_auth`; migrações de isolamento/RLS documentadas | Cada nova rota precisa manter a autorização; não basta confiar em filtro visual | Duas contas fictícias distintas não acessam o mesmo achado por ID; teste SQL/HTTP repetível |
| TM-03 | Repúdio | Alteração administrativa ou login sem trilha suficiente para investigação | SSH via journald já correlacionado com Wazuh; testes anteriores registrados no diário | Log sanitizado HTTP não identifica operador nem prova alterações. A auditoria de ações do portal é um fluxo próprio a implementar | Evento de ação contém ID interno de operador, ação, alvo opaco, resultado e horário; sem senha/token/conteúdo de cliente |
| TM-04 | Divulgação de informação | Usuário comum acessa logs ou dados privados aparecem em query/header | API de eventos verifica sessão e allowlist de IDs no servidor, mais vínculo ativo; serializa somente horário/status/duração/tamanho; `private, no-store` | A fonte deve continuar sanitizada após rotação. Administrador do host ainda pode ler dados locais | Visitante 401, cliente 403, admin 200; marcadores sintéticos ausentes; logout encerra acesso |
| TM-05 | Negação de serviço | Login/formulário abusivo, grandes corpos, dependência vulnerável ou consumo excessivo de memória | Auth restringe origem, JSON e corpo de 8 KiB; limites em memória; leitor de logs limita a 64 KiB/100 eventos; Nginx sem root/read-only | IP confiável e limite após reinício/múltiplas instâncias precisam de ensaio. Proxy tem achado de dependência em tratamento | Teste de 429 e recuperação em staging; segredo não exposto; imagem corrigida aprovada no CI; limites medidos sem estressar produção |
| TM-06 | Elevação de privilégio | Comprometer portal e alcançar banco, Docker ou host | Portal `user=node`; banco sem porta publicada; rede interna com membros conhecidos | Portal ainda não é read-only na VPS; Caddy usa rede host e usuário padrão. Acesso ao daemon Docker equivale a privilégio elevado | Manifestos reproduzem hardening; usuário/app sem acesso ao socket Docker; dump/restore e saúde passam após mudanças |
| TM-07 | Falsificação / adulteração | Cabeçalho de IP enviado pelo cliente contorna limite ou altera atribuição | Caddy usa o IP remoto para aceitar Cloudflare e encaminha `Cf-Connecting-Ip` ao serviço de leads | Cabeçalho só é confiável quando o emissor é autenticado. Loopback é uma exceção administrativa local; WAF/AOP não foram confirmados no painel | Proxy substitui cabeçalhos não confiáveis; cliente não escolhe a identidade usada pelo limitador; validação em staging |
| TM-08 | Negação / repúdio | PC desligado interrompe central Wazuh; falta de eventos parece ausência de problemas | Agent estava connected e túnel em loopback; ensaios de rotação/latência já documentados | Central ainda depende do Kali. Não declarar cobertura 24×7 | Teste com PC/Kali desligados confirma ingestão, alerta móvel e aviso de atraso do heartbeat |
| TM-09 | Adulteração / destruição | Credencial comprometida apaga dados e cópias na mesma VPS | Backup local e restauração anterior documentados | Destino externo e recuperação independente ainda em execução na frente SEC-03 | Restauração isolada de cópia externa; hashes e consistência; senha Restic recuperável fora do host |
| TM-10 | Adulteração da cadeia | Imagem vulnerável ou mudança sem gate é implantada | Trivy, Semgrep, Gitleaks e testes em PR; caso VELAR-SEC-001 aberto | Branch protection depende do plano; aprovação manual é um controle compensatório, não bloqueio técnico | Digest aprovado é o digest executado; evidência CI e rollback; regra de branch quando elegível |

## Revisão OWASP e matriz de execução

Usei o [OWASP ASVS 5.0.0](https://asvs.owasp.org/) como catálogo de áreas de
controle. Não atribuí IDs específicos sem verificar o texto de cada requisito.

| Área | Evidência disponível | Execução que ainda precisa ficar vinculada ao release |
| --- | --- | --- |
| Autenticação e sessão | `src/server/auth.ts`; rotas de login/logout; documentação do portal | Senha inválida, origem ausente/estranha, sessão revogada, vínculo inativo, cookies sobre HTTPS |
| Autorização | `src/server/security-admin.ts`; funções SQL e migrações 002/004 | Matriz visitante/cliente/admin e dois clientes distintos; execução no ambiente a publicar |
| Entrada e injeção | Corpo JSON limitado; SQL parametrizado; saída de eventos com tipos validados | Corpos particionados acima do limite, tipos inválidos e ID de outro cliente |
| Navegador | CSP com nonce no portal e CSP restritiva no site; no-store nas rotas sensíveis | Navegação/login e formulário legítimo após qualquer ajuste de CSP; nonces diferentes por resposta |
| Disponibilidade | Limites do leitor de logs e containers; regra 111301 em staging | Rate limiting e recuperação após janela, rotação, reinício e falta da fonte de eventos |
| Operação | CI, restore, regras Wazuh e caso de vulnerabilidade | Gate por digest, backup externo, alerta independente e teste documentado de rollback |

## Fontes e vínculo das evidências

- [Microsoft — categorias STRIDE](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats), consultado em 16/11/2026.
- [Revisão da borda nesta rodada](EDGE-REVIEW.md).
- [Plano da central contínua](CONTINUOUS-MONITORING.md).
- [Portal privado — implementação e testes](https://github.com/raphaelguterres/velar-security-portal/pull/1).
- [Telemetria e ensaios de detecção](https://github.com/raphaelguterres/velarcyber-website/pull/6).

**Estado:** modelo inicial concluído; testes e correções não executados nesta
revisão permanecem abertos. A execução da frente do portal deve acrescentar seus
resultados sem transformar a leitura de código em evidência de produção.
