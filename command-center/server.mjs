// Ponto de entrada do VELAR Command Center.
//   Produção:  CC_CONFIG=/etc/velar-command-center/config.json node server.mjs
//   Local:     node server.mjs --dev   (DADOS DE TESTE e usuário temporário)

import { createServer } from 'node:http';
import { randomBytes } from 'node:crypto';
import { loadConfig, readZabbixToken } from './lib/config.mjs';
import { createLogger } from './lib/observability/log.mjs';
import { createMetrics } from './lib/observability/metrics.mjs';
import { createUserStore, loadUsersFile } from './lib/auth/users.mjs';
import { hashPassword } from './lib/auth/passwords.mjs';
import { createZabbixClient } from './lib/integrations/zabbix/client.mjs';
import { createFixtureZabbix } from './lib/integrations/zabbix/fixture.mjs';
import { createApp } from './lib/app.mjs';

const config = loadConfig();
const logger = createLogger({ level: config.environment === 'development' ? 'debug' : 'info' });
const metrics = createMetrics();

let users;
if (config.usersFile) {
  users = createUserStore(loadUsersFile(config.usersFile));
} else {
  // Somente em --dev: um administrador temporário com senha aleatória, exibida uma vez no terminal.
  const password = randomBytes(12).toString('base64url');
  users = createUserStore(new Map([['dev-admin', {
    username: 'dev-admin', role: 'admin', password: await hashPassword(password), disabled: false,
  }]]));
  process.stderr.write(`\n  Usuário de desenvolvimento: dev-admin\n  Senha temporária: ${password}\n\n`);
}

const zabbix = config.fixtures
  ? createFixtureZabbix()
  : createZabbixClient({
    url: config.zabbix.url,
    token: readZabbixToken(config),
    timeoutMs: config.zabbix.timeoutMs,
    logger,
    metrics,
  });

const app = createApp({ config, users, logger, metrics, zabbix });
const server = createServer({ headersTimeout: 10_000, requestTimeout: 15_000 }, app.handle);
server.maxHeadersCount = 50;

server.listen(config.port, config.bind, () => {
  logger.info('server.start', {
    url: `http://${config.bind === '::1' ? '[::1]' : config.bind}:${config.port}`,
    environment: config.environment,
    fixtures: config.fixtures,
    zabbix_configured: zabbix.configured,
    users: users.count(),
  });
});

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    logger.info('server.stop', { signal });
    app.close();
    server.close(() => process.exit(0));
    setTimeout(() => process.exit(0), 3000).unref();
  });
}
