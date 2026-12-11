import test from 'node:test';
import assert from 'node:assert/strict';
import { createIncidentTracker, currentVisit } from '../public/incidents.js';

const packet = (sequence, stations, streamId = 'office') => ({ streamId, sequence, stations });
const count = (label, value) => ({ label, count: value, status: value ? 'warning' : 'info' });
const reading = (status, items, aggregate = false) => ({ status, items, aggregate });
const page = (label, status) => ({ label, status, detail: status === 'ok' ? 'HTTP 200' : 'HTTP 503' });

test('falhas e recuperações do Docker e do plantão geram visitas em sequência', () => {
  const track = createIncidentTracker();
  const sequence = [['ok', 0], ['warning', 0], ['ok', 0], ['ok', 1], ['ok', 0]];
  const visits = sequence.flatMap(([health, alerts], index) => track(packet(index, {
    infra: reading(health, [{ label: 'Contêiner de teste', status: health, detail: health === 'ok' ? 'saudável' : 'falha' }]),
    alerts: reading(alerts ? 'warning' : 'ok', [count('Média', alerts)], true),
  })));
  assert.deepEqual(visits.map(v => [v.kind, v.area]), [
    ['warning', 'infra'], ['recovery', 'infra'], ['warning', 'project'], ['recovery', 'project'],
  ]);
  assert.match(visits[1].changes[0].text, /saudável/);
  assert.equal(visits[3].changes[0].text, 'Média · 1 → 0');
});

test('somente uma falha confirmada gera a visita após uma lacuna de telemetria', () => {
  const track = createIncidentTracker();
  const site = status => ({ site: reading(status, status === 'unknown' ? [] : [page('Início', status)]) });
  assert.deepEqual(track(packet(1, site('unknown'))), []);
  assert.deepEqual(track(packet(2, site('ok'))), []);
  assert.equal(track(packet(3, site('warning')))[0].kind, 'warning');
  assert.deepEqual(track(packet(4, site('unknown'))), []);
  const [resolved] = track(packet(5, site('ok')));
  assert.equal(resolved.kind, 'recovery');
  assert.match(resolved.changes[0].text, /Início · HTTP 200/);
  assert.deepEqual(track(packet(5, site('ok'))), []);
  assert.deepEqual(track(packet(6, site('ok'))), []);
  assert.equal(currentVisit(resolved, site('warning')), null);
  assert.equal(currentVisit(resolved, site('unknown')), null);
  assert.deepEqual(track(packet(1, site('warning'), 'restart')), []);
});

test('o saldo por gravidade distingue queda parcial, zero e aumento simultâneo', () => {
  const track = createIncidentTracker();
  const alerts = (high, medium) => ({
    alerts: reading('warning', [count('Média', medium), count('Alta', high)], true),
  });
  track(packet(1, alerts(4, 0)));
  const [opened, reduced] = track(packet(2, alerts(2, 1)));
  assert.equal(opened.kind, 'warning');
  assert.equal(reduced.kind, 'recovery');
  assert.equal(reduced.area, 'project');
  assert.equal(reduced.source, 'alerts');
  assert.equal(reduced.changes[0].text, 'Alta · 4 → 2');
  assert.equal(currentVisit(reduced, alerts(2, 1)), reduced);
  const [cleared] = track(packet(3, alerts(0, 1)));
  assert.equal(cleared.changes[0].text, 'Alta · 2 → 0');
  assert.equal(currentVisit(reduced, alerts(0, 1)), null);
});

test('quedas nos totais Docker e itens que saem da lista não viram recuperações', () => {
  const track = createIncidentTracker();
  const docker = total => ({
    infra: reading('ok', [{ label: 'Total de contêineres', count: total, status: 'info' }], true),
  });
  track(packet(1, docker(9)));
  assert.deepEqual(track(packet(2, docker(7))), []);
  const alerts = items => ({ alerts: reading(items.some(item => item.status === 'warning') ? 'warning' : 'ok', items) });
  track(packet(3, alerts([page('Alerta A', 'warning')])));
  assert.deepEqual(track(packet(4, alerts([]))), []);
  assert.deepEqual(track(packet(5, alerts([page('Alerta A', 'ok')]))), []);
});

test('uma recaída cancela apenas a parte desatualizada de uma recuperação agrupada', () => {
  const track = createIncidentTracker();
  const backups = (local, b2) => ({
    backup: reading([local, b2].includes('warning') ? 'warning' : 'ok', [
      { label: 'Local', status: local, detail: 'Cópia local' },
      { label: 'B2', status: b2, detail: 'Cópia externa' },
    ], true),
  });
  track(packet(1, backups('warning', 'warning')));
  const [visit] = track(packet(2, backups('ok', 'ok')));
  assert.equal(visit.changes.length, 2);
  assert.deepEqual(currentVisit(visit, backups('warning', 'ok')).changes.map(c => c.label), ['B2']);
});
