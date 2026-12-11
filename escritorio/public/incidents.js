function readable(item) {
  return item && item.status !== 'unknown';
}

const monitored = ['infra', 'site', 'backup', 'alerts'];

// Keep the last confirmed value through gaps in collection. A missing item in a
// readable list is removed from the baseline, never interpreted as a recovery.
export function createIncidentTracker() {
  let previous = { stations: {} };
  return current => {
    const same = previous.streamId === current.streamId;
    if (same && current.sequence <= previous.sequence) return [];
    const visits = identifyIncidents(previous, current);
    const stations = {};
    for (const area of monitored) {
      const reading = current.stations[area];
      const old = same && previous.stations[area];
      if (!reading) continue;
      if (!readable(reading) && !reading.items.length) {
        stations[area] = old || reading;
      } else if (old && !!old.aggregate === !!reading.aggregate) {
        const prior = new Map(old.items.map(item => [item.label, item]));
        stations[area] = { ...reading, items: reading.items.map(item =>
          readable(item) ? item : prior.get(item.label) || item) };
      } else {
        stations[area] = reading;
      }
    }
    previous = { streamId: current.streamId, sequence: current.sequence, stations };
    return visits;
  };
}

export function identifyIncidents(previous, current) {
  if (!previous.streamId || previous.streamId !== current.streamId || current.sequence <= previous.sequence) return [];
  const incidents = [];
  for (const area of monitored) {
    const before = previous.stations[area];
    const after = current.stations[area];
    if (!before || !after || !!before.aggregate !== !!after.aggregate) continue;
    const prior = new Map(before.items.map(item => [item.label, item]));
    const groups = { warning: [], recovery: [] };
    // The aggregate collector orders severity from lowest to highest.
    const items = area === 'alerts' && after.aggregate ? [...after.items].reverse() : after.items;
    for (const item of items) {
      if (!readable(item)) continue;
      const old = prior.get(item.label);
      let kind, text;
      if (Number.isSafeInteger(item.count)) {
        if (!readable(old) || !Number.isSafeInteger(old.count) || item.count === old.count) continue;
        if (item.count > old.count && item.status === 'warning') kind = 'warning';
        else if (item.count < old.count && old.status === 'warning') kind = 'recovery';
        else continue;
        const label = area === 'infra' ? 'Docker com falha' : item.label;
        text = `${label} · ${old.count} → ${item.count}`;
      } else {
        const newAlert = area === 'alerts' && !old && readable(before);
        if (item.status === 'warning' && (newAlert || readable(old) && old.status !== 'warning')) kind = 'warning';
        else if (old?.status === 'warning' && item.status === 'ok') kind = 'recovery';
        else continue;
        const label = area === 'alerts' ? (kind === 'recovery' ? 'Alerta recuperado' : 'Alerta aberto') : item.label;
        text = `${label} · ${item.detail}`;
      }
      groups[kind].push({ label: item.label, text, status: item.status, count: item.count });
    }
    for (const [kind, changes] of Object.entries(groups)) {
      if (changes.length) incidents.push({
        id: `${current.streamId}:${current.sequence}:${area}:${kind}`, kind,
        area: area === 'alerts' ? 'project' : area, source: area, changes,
      });
    }
  }
  return incidents;
}

export function currentVisit(visit, stations) {
  const items = stations[visit.source]?.items || [];
  const changes = visit.changes.filter(change => items.some(item =>
    item.label === change.label && item.status === change.status && item.count === change.count));
  if (!changes.length) return null;
  return changes.length === visit.changes.length ? visit : { ...visit, changes };
}
