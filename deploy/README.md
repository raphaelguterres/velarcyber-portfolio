# VELAR — deploy manual do site via GitHub Actions

**Status:** deploy estático manual via GitHub Actions homologado em 17/11/2026. O helper root-owned, a conta restrita `velar-deploy`, a chave exclusiva e os quatro secrets do environment `production` estão configurados. O [status](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44134738160) e o [publish](https://github.com/raphaelguterres/velarcyber-website/actions/runs/44138016819) passaram. Release ativa: `44138016819-1`, com manifest de rollback. A publicação inicial do conteúdo de continuidade foi manual; veja o [registro](../docs/STATIC-RELEASE-20261117.md). Nenhum push neste repositório ativa deploy automaticamente.

## Escopo e proteção

- Atualiza somente os arquivos estáticos de site/ em /srv/velar-v2/.
- Não configura nem reinicia Caddy, Nginx, Docker, firewall, lead API/SQLite, portal ou PostgreSQL.
- Exige Nginx servindo /srv/velar-v2 em 127.0.0.1:8091 (validação por hash HTTP).
- Exige um baseline inicial aprovado da index.html de produção. Divergências bloqueiam o deploy.
- Faz cópias locais dos arquivos afetados em /var/backups/velar/site-deploy/. Isto não substitui backup externo.
- Só publica por execução manual em main, depois das validações e das regras do environment production.

## Estado verificado em 17/11/2026

- Checkout privado limpo da `main` criado no PC; 27 testes do helper passaram. O hash SHA-256 do blob `site/index.html` foi `223b857ff835ad6bf6744f9cd3fec0c38554b05a740a1613878c68945de14396`, igual ao arquivo na VPS. O checkout Windows converte quebras de linha; para esta comparação foi lido o blob Git, não o arquivo do working tree.
- O helper revisado tem SHA-256 `51d9726c842b6f83fa6949c60627ae7e06a56ac83fe5ed63205abc2c35dba7ec` e foi instalado root:root, modo 0755. Baseline root-only em `/etc/velar-deploy/initial-index.sha256`, modo 0600. O teste status passou sem modificar o site.
- A conta `velar-deploy` tem senha bloqueada, `authorized_keys` com `restrict`, staging privado e sudo limitado ao helper. O environment `production` restringe a branch a `main`; os quatro secrets foram configurados sem inclusão no repositório. O run `44134738160` validou `status` pela Actions e o run `44138016819` publicou os 36 arquivos estáticos com HTTP local e HTTPS público aprovados. Os quatro arquivos temporários usados para provisionar a chave e o host conhecido foram removidos do PC.

## 1. Verificação inicial obrigatória

No console autorizado da VPS, confirme o bind mount do Nginx e compare o conteúdo atual de /srv/velar-v2/ com o snapshot da branch main do GitHub.

Para verificar a index.html:

~~~bash
# Na VPS
sha256sum /srv/velar-v2/index.html
# Em um clone confiável da repo, na branch main aprovada
git show main:site/index.html | sha256sum
~~~

**Se os hashes não coincidirem, investigue o drift ANTES de aprovar o baseline.**
Confirme espaço em disco, acesso administrativo independente, backup e restauração. Não abra SSH para toda a Internet só para habilitar Actions.

## 2. Configuração única do helper na VPS

Após conferir que o usuário não existe, execute no console da VPS:

~~~bash
sudo adduser --disabled-password --gecos "" velar-deploy
sudo install -d -o root -g velar-deploy -m 0750 /var/lib/velar-deploy
sudo install -d -o velar-deploy -g velar-deploy -m 0700 /var/lib/velar-deploy/incoming
sudo install -d -o root -g root -m 0700 /etc/velar-deploy
sudo install -d -o root -g root -m 0700 /var/backups/velar/site-deploy
~~~

A partir de uma cópia local da branch já revisada, instale o helper imutável para o usuário de deploy:

~~~bash
sudo install -o root -g root -m 0755 deploy/velar_site_deploy.py /usr/local/sbin/velar-site-deploy
sudo visudo -f /etc/sudoers.d/velar-deploy
~~~

Conteúdo exato da regra de sudoers:

~~~text
velar-deploy ALL=(root) NOPASSWD: /usr/local/sbin/velar-site-deploy
~~~

O helper, de propriedade do root, aceita somente status, publish e rollback com identificadores validados. Não conceda acesso genérico a Docker, sudo, Caddy nem diretórios de outros serviços.

Depois de CONFERIR que o índice de produção coincide com a main revisada, aprove o baseline e teste, sem modificar o site:

~~~bash
sha256sum /srv/velar-v2/index.html | awk '{print $1}' | sudo tee /etc/velar-deploy/initial-index.sha256 >/dev/null
sudo chmod 0600 /etc/velar-deploy/initial-index.sha256
sudo /usr/local/sbin/velar-site-deploy status
~~~

## 3. Chave SSH separada da conta de administração

Em um dispositivo confiável, crie um par de chaves ed25519 dedicado ao deploy. Guarde a chave privada fora do chat, sob proteção de acesso; envie-a apenas para o secret do GitHub. Instale a chave pública na conta velar-deploy, em /home/velar-deploy/.ssh/authorized_keys, usando o prefixo OpenSSH restrict. Diretório .ssh: modo 0700; authorized_keys: modo 0600; ambos de propriedade de velar-deploy.

Pegue a **chave pública do HOST SSH** diretamente no console de confiança da VPS, por exemplo em /etc/ssh/ssh_host_ed25519_key.pub. Monte a linha conhecida pelo GitHub como HOST ssh-ed25519 AAAA... (ou [HOST]:PORT ssh-ed25519 AAAA... na porta personalizada). Não confie cegamente em ssh-keyscan remoto.

Runner do GitHub precisa chegar à porta SSH por rota autorizada. Se a firewall restringe IPs, implemente rota privada ou conexão autenticada adequada antes de publicar, sem alargar as regras indiscriminadamente.

## 4. GitHub (sem fornecer segredos no chat)

Em Settings > Environments, crie production. Configure as proteções e a restrição de deploy à branch main suportadas pelo seu plano. Atenção: quem trabalha sozinho deve evitar uma regra de aprovação que não possa cumprir.

Em production > Environment secrets:

| Secret | Valor |
|---|---|
| VELAR_DEPLOY_HOST | Host/IP autorizados para deploy |
| VELAR_DEPLOY_USER | velar-deploy |
| VELAR_DEPLOY_SSH_KEY | Chave privada exclusiva de deploy |
| VELAR_DEPLOY_KNOWN_HOSTS | Linha conhecida do host, conferida diretamente na VPS |

Variável opcional do environment: VELAR_DEPLOY_PORT (padrão 22).

Não salve chaves privadas, senha, tokens, arquivos .env ou dados de clientes no GitHub source nem no chat.

## 5. Sequência de execução

Para uma nova alteração aprovada na main, abra Actions > VELAR / VPS static release > Run workflow. A primeira execução `status` e a publicação controlada já passaram em 17/11/2026.

1. Selecione status para confirmar acesso, baseline e a resposta HTTP interna da VPS.
2. Homologue o PR de design V8 no ambiente isolado e, após aprovação, incorpore-o à main.
3. Selecione publish. O runner empacota site/, verifica a identidade SSH, envia arquivos a um staging privado e pede ao helper a publicação dos estáticos com backup e verificação por HTTP. A index.html é trocada por último.
4. Confirme HTTPS via Cloudflare a partir de cliente autorizado, assets, 3D, mobile, navegação, serviços e formulário sem dados sensíveis.
5. Se necessário, use rollback e o ID numérico RUN_ID-ATTEMPT mostrado no job publish. Só a release ativa pode ser revertida.

O HTTP público checado a partir da Actions é informativo, porque o WAF pode bloquear GitHub runners. A publicação não é acionada por push/PR. O workflow manual só fica disponível quando seu arquivo está na branch padrão.

## 6. GO / NO-GO

- [x] Diretório em uso e snapshot de produção conferidos, sem drift do índice
- [x] Acesso SSH restrito, helper root-owned e sudoers mínimo testados
- [x] Environment production configurado, secrets fora do código
- [x] CI de segurança e 27 testes do helper aprovados; rollback explícito ensaiado em ambiente isolado
- [x] Execução status da Actions concluída
- [ ] V8 testada na homologação real (mobile, WebGL, formulário)
- [x] Backup local/B2 e acesso administrativo independente confirmados; reconstrução integral em outro host permanece pendente
- [x] Publicação e validação HTTP seguras; manifest e ID de rollback conhecidos (`44138016819-1`)

**Se algum gate falhar, manter a produção atual intacta.**
