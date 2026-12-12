// Módulos ainda sem fonte conectada: mostram o plano, nunca números.

import { replace } from '../lib/dom.mjs';
import { panel, plannedModule } from '../components/ui.mjs';

export const PLANNED = {
  services: {
    title: 'Contêineres e serviços',
    phase: 'Fase 3 · Infrastructure',
    sources: ['Itens LLD de estado e saúde dos contêineres no Zabbix (coletor Docker existente)', 'Itens systemd do Agent 2'],
    requires: ['Conta de serviço do Zabbix (Fase 2)', 'Extensão autorizada do coletor para CPU, memória, reinicializações e portas'],
  },
  security: {
    title: 'Operações de segurança',
    phase: 'Fase 4 · Security Operations',
    sources: ['Estado do agente Wazuh (item velar.wazuh.snapshot no Zabbix)', 'API do Wazuh: alertas, SSH, FIM, sudo'],
    requires: ['Regra NetBird VPS → central Wazuh :55000', 'Usuário de API Wazuh somente leitura'],
  },
  backup: {
    title: 'Backup e recuperação',
    phase: 'Fase 5 · Backup & Recovery',
    sources: ['Snapshot de backups (SHA256SUMS e B2_UPLOAD_OK)', 'Helper velar-zabbix-recovery status', 'Histórico dos itens de idade no Zabbix'],
    requires: ['Registro legível do último teste de restauração', 'Inclusão do Command Center no backup'],
  },
  incidents: {
    title: 'Histórico de incidentes',
    phase: 'Fase 6 · Production Hardening',
    sources: ['event.get do Zabbix (problemas e recuperações)', 'Registro operacional próprio (SQLite)'],
    requires: ['Definição do fluxo de incidente', 'Papel operator e auditoria de alterações'],
  },
};

/** @param {keyof typeof PLANNED} id */
export function plannedView(id) {
  const spec = PLANNED[id];
  /** @param {HTMLElement} root */
  return async root => {
    replace(root, panel({ title: spec.title, source: 'Ainda não conectado' }, plannedModule(spec)));
  };
}
