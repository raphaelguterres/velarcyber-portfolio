// Módulos ainda sem fonte conectada: mostram o plano, nunca números.

import { replace } from '../lib/dom.mjs';
import { panel, plannedModule } from '../components/ui.mjs';

export const PLANNED = {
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
