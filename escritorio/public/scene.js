import { avatarAt, makeRoute, moveAvatar, rendezvous, responseSpeed } from './avatar-motion.js';
import { drawSonic } from './sonic.js';
import { drawSpiderMan } from './spider-man.js';

export const stations = [
  { id: 'site', name: 'Disponibilidade', role: 'Sonda HTTPS', drawAvatar: drawSonic, x: 8, y: 8, color: '#79edc1',
    icon: 'M3 12h4l3-6 4 12 3-6h4' },
  { id: 'infra', name: 'Infraestrutura', role: 'Contêineres Docker', drawAvatar: drawSpiderMan, x: 137, y: 8, color: '#79beff',
    icon: 'M4 4h16v6H4zm0 10h16v6H4zm3-7h1m-1 10h1' },
  { id: 'backup', name: 'Backups', role: 'Cópias e recuperação', drawAvatar: drawSonic, x: 266, y: 8, color: '#c2a7ff',
    icon: 'M4 8h16v12H4zm-1-4h18v4H3zm7 8h4' },
  { id: 'alerts', name: 'Alertas', role: 'Detecção e resposta', drawAvatar: drawSpiderMan, x: 8, y: 126, color: '#f7aa77',
    icon: 'M5 16h14l-2-3V9a5 5 0 0 0-10 0v4zm5 4h4' },
  { id: 'apps', name: 'Aplicações', role: 'Controles de aplicação', drawAvatar: drawSonic, x: 137, y: 126, color: '#6edbdc',
    icon: 'M12 3 4 6v5c0 4 3 8 8 10 5-2 8-6 8-10V6zm-3 9 2 2 4-4' },
  { id: 'project', name: 'Roadmap', role: 'Fases e pendências', drawAvatar: drawSpiderMan, x: 266, y: 126, color: '#eac986',
    icon: 'M5 5h14v14H5zm3 4h8m-8 3h5m-5 3h7' },
];

const width = 920;
const height = 545;
const floorDepth = 230;
const alertColors = {
  sky: '#422632', floor: '#65342e', tile: '#422e32', edge: '#ff8b58', route: '#e76643', light: '#ffd58d',
};
const recoveryColors = {
  sky: '#163c38', floor: '#235448', tile: '#203f3e', edge: '#6de6ba', route: '#41b78f', light: '#b7ffdf',
};
export const sceneSize = { width, height };
export function project(x, y, z = 0) {
  return [357 + (x - y) * 1.45, 84 + (x + y) * .66 - z];
}

function createAvatarInk(ctx) {
  const paths = new Map();
  function path(d) {
    if (!paths.has(d)) paths.set(d, new Path2D(d));
    return paths.get(d);
  }
  function line(d, color, width = 1) {
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.stroke(path(d));
  }
  function shape(d, fill, stroke, width) {
    ctx.fillStyle = fill;
    ctx.fill(path(d));
    if (stroke) line(d, stroke, width);
  }
  function oval(x, y, rx, ry, fill, stroke, width = 1) {
    ctx.beginPath();
    ctx.ellipse(x, y, rx, ry, 0, 0, 2 * Math.PI);
    ctx.fillStyle = fill;
    ctx.fill();
    if (stroke) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = width;
      ctx.stroke();
    }
  }
  return { ctx, shape, line, oval };
}

export function createScene(canvas, placeBubble) {
  const context = canvas.getContext('2d');
  if (!context) return () => {};
  let output = { readings: {}, active: null, hot: null, reactions: new Map(), zoom: 1, motion: true };
  const alertDesk = stations.find(station => station.id === 'alerts');
  const routes = new Map(stations.map(station => [station.id, makeRoute(station, station)]));
  const walks = new Map();
  const facing = new Map();
  const ink = createAvatarInk(context);
  const handled = new Map();
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let motionEnabled = !reduced.matches;
  let pausedArea = null;
  let patrolIndex = 0;
  let encounter;

  function returnToDesk(id, now) {
    const current = avatarAt(routes.get(id), walks.get(id), now);
    if (current.distance > 0) walks.set(id, moveAvatar(current.route, now, current.distance, 0, 0, responseSpeed));
    else walks.delete(id);
  }

  function syncMotion(now) {
    const enabled = output.motion && !reduced.matches;
    if (enabled === motionEnabled) return;
    motionEnabled = enabled;
    pausedArea = enabled ? null : encounter?.area;
    for (const id of walks.keys()) {
      if (enabled) returnToDesk(id, now);
      else {
        const p = avatarAt(routes.get(id), walks.get(id), now);
        if (p.seated) walks.delete(id);
        else walks.set(id, moveAvatar(p.route, now, p.distance, p.distance, Infinity));
      }
    }
  }

  function updateEncounter(incident, now) {
    if (!incident || incident.until <= now) {
      if (encounter && motionEnabled) {
        returnToDesk(encounter.area, now);
        returnToDesk('alerts', now);
      }
      encounter = null;
      return;
    }
    const area = incident.area === 'alerts' ? 'project' : incident.area;
    const areaDesk = stations.find(station => station.id === area);
    if (!areaDesk) return;
    if (encounter?.id === incident.id && encounter.motionEnabled === motionEnabled) return;
    if (encounter && encounter.area !== area && motionEnabled) returnToDesk(encounter.area, now);
    const recovery = incident.kind === 'recovery';
    const guest = recovery ? alertDesk : areaDesk;
    const host = recovery ? areaDesk : alertDesk;
    const guestRoute = makeRoute(guest, host);
    const hostRoute = routes.get(host.id);
    const trip = motionEnabled && rendezvous(guestRoute, hostRoute, now, incident.until,
      avatarAt(guestRoute, walks.get(guest.id), now), avatarAt(hostRoute, walks.get(host.id), now));
    const pausedMeeting = !motionEnabled && encounter?.id === incident.id && now >= encounter.meetAt && now < encounter.departAt;
    encounter = { id: incident.id, until: incident.until, area, recovery, motionEnabled, pausedMeeting, walking: Boolean(trip), meetAt: trip?.meetAt,
      departAt: trip?.departAt, path: [guestRoute.home, ...guestRoute.legs.map(leg => [leg.x + leg.dx, leg.y + leg.dy])] };
    if (trip) {
      walks.set(guest.id, trip.guest);
      walks.set(host.id, trip.host);
    } else if (motionEnabled) {
      returnToDesk(guest.id, now);
      returnToDesk(host.id, now);
    }
  }

  function polygon(points, fill, stroke) {
    context.beginPath();
    points.forEach(([x, y], index) => index ? context.lineTo(x, y) : context.moveTo(x, y));
    context.closePath();
    if (fill) {
      context.fillStyle = fill;
      context.fill();
    }
    if (stroke) {
      context.strokeStyle = stroke;
      context.stroke();
    }
  }

  function poly(coords, fill, stroke) {
    polygon(coords.map(([x, y, z]) => project(x, y, z)), fill, stroke);
  }

  function line(coords, color, thickness = 1) {
    context.beginPath();
    coords.forEach(([x, y, z], index) => {
      const position = project(x, y, z);
      if (index) context.lineTo(...position);
      else context.moveTo(...position);
    });
    context.strokeStyle = color;
    context.lineWidth = thickness;
    context.stroke();
    context.lineWidth = 1;
  }

  function box(x, y, w, d, z, h, [top, left, right], edge) {
    const a = [x, y, z + h], b = [x + w, y, z + h], c = [x + w, y + d, z + h], e = [x, y + d, z + h];
    poly([e, c, [x + w, y + d, z], [x, y + d, z]], left, edge);
    poly([b, c, [x + w, y + d, z], [x + w, y, z]], right, edge);
    poly([a, b, c, e], top, edge);
  }

  function tile(x, y, w, d, fill, stroke) {
    poly([[x, y], [x + w, y], [x + w, y + d], [x, y + d]], fill, stroke);
  }

  function rack(x, y, accent, type) {
    const h = type === 'backup' ? 45 : 56;
    box(x, y, 17, 17, 0, h, ['#49606d', '#243845', '#13232e'], '#5f768173');
    for (let level = 8; level < h - 6; level += 9) {
      poly([[x + 2, y + 17, level], [x + 15, y + 17, level],
        [x + 15, y + 17, level + 6], [x + 2, y + 17, level + 6]], '#101d26', '#506776');
      line([[x + 4, y + 17.5, level + 3], [x + 6.5, y + 17.5, level + 3]], accent, 1.2);
    }
  }

  function plant(x, y) {
    box(x, y, 9, 9, 0, 8, ['#637476', '#415359', '#2b383f']);
    for (let offset = 0; offset < 5; offset++) {
      const bx = x + 4.5, by = y + 4.5;
      const dx = [-8, -5, 0, 4, 9][offset], dy = [2, -5, 1, 7, 4][offset];
      line([[bx, by, 8], [bx + dx, by + dy, 16 + offset % 3 * 4]], ['#5ca18a', '#7bbba0'][offset % 2], 2);
    }
  }

  function display(x, y, w, bottom, h, accent, chart) {
    box(x, y + 2, 5, 5, bottom - 4, 4, ['#536773', '#273d4b', '#20333f']);
    box(x, y, w, 2.5, bottom, h, ['#476474', '#14242e', '#263a46'], '#5d7b8a');
    poly([[x + 1, y + 2.6, bottom + 1], [x + w - 1, y + 2.6, bottom + 1],
      [x + w - 1, y + 2.6, bottom + h - 1], [x + 1, y + 2.6, bottom + h - 1]], '#183843');
    if (chart) {
      line([.10, .27, .42, .56, .7, .89].map((value, index) =>
        [x + w * value, y + 2.8, bottom + h * [.34, .52, .44, .69, .53, .75][index]]), accent, 1.15);
    } else {
      for (let row = 0; row < 3; row++) {
        line([[x + w * .14, y + 2.8, bottom + h * (.68 - row * .18)],
          [x + w * (.72 - row * .1), y + 2.8, bottom + h * (.68 - row * .18)]], accent, .85);
      }
    }
  }

  function desk(x, y, accent, secondary) {
    const top = ['#687c86', '#334956', '#293b46'];
    box(x + 1, y + 1, 2, 17, 0, 16, top);
    box(x + 40, y + 1, 2, 17, 0, 16, top);
    box(x, y, 43, 19, 16, 3, top, '#78909a60');
    display(x + 4, y + 3, 16, 24, 12, accent, true);
    display(x + 23, y + 3, 15, 23, 11, secondary ? accent : '#bfdbde', false);
    box(x + 16, y + 11, 12, 4, 19, 1, ['#293943', '#192b35', '#182831']);
    for (let row = 0; row < 2; row++) {
      line([[x + 17, y + 12 + row, 20.2], [x + 26, y + 12 + row, 20.2]], '#8fadb9', .65);
    }
    box(x + 32, y + 12, 2, 2, 19, 3, ['#e9d4b8', '#ad8b69', '#816b59']);
  }

  function chair(x, y, occupied) {
    box(x - 5, y - 5, 11, 11, 0, 2, ['#263742', '#1a2a36', '#15232a']);
    box(x - 6, y - 4, 13, 11, 8, 4, ['#394b59', '#2a3b48', '#273541']);
    if (!occupied) chairBack(x, y);
  }

  function chairBack(x, y) {
    box(x - 6, y + 4, 13, 3, 9, 11, ['#5a6a7b', '#38495a', '#283c4b']);
  }

  function avatar({ id, drawAvatar }, { x, y, seated, stride = 0, dx = 0, dy = 0 }, lift, partnerOnRight) {
    const [screenX, screenY] = project(x, y);
    const greeting = partnerOnRight !== null;
    let direction = seated ? 1 : Math.sign(dx - dy) || facing.get(id) || 1;
    if (greeting) direction = partnerOnRight ? 1 : -1;
    facing.set(id, direction);
    ink.oval(screenX, screenY + 2, 12, 4.5, '#090f18a0');
    context.save();
    context.translate(screenX, screenY - lift);
    context.scale(direction, 1);
    context.lineJoin = 'round';
    context.lineCap = 'round';
    drawAvatar(ink, { seated, stride, greeting });
    context.restore();
    if (seated) chairBack(x, y);
  }

  function paint(timestamp) {
    const { readings, active, hot, zoom } = output;
    const dispatch = encounter && timestamp < encounter.until ? encounter : null;
    const colors = dispatch?.recovery ? recoveryColors : alertColors;
    const phase = !dispatch?.walking ? null : timestamp < dispatch.meetAt ? 'going'
      : timestamp < dispatch.departAt ? 'meeting' : 'returning';
    const meeting = phase === 'meeting' || dispatch?.pausedMeeting;
    const fit = canvas.clientWidth || width;
    const scale = Math.max(1, Math.min(3, fit * window.devicePixelRatio * zoom / width));
    const pixels = Math.round(width * scale);
    const rows = Math.round(height * scale);
    if (canvas.width !== pixels || canvas.height !== rows) {
      canvas.width = pixels;
      canvas.height = rows;
    }
    context.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
    const backdrop = context.createRadialGradient(463, 247, 70, 463, 247, 500);
    backdrop.addColorStop(0, dispatch ? colors.sky : '#1d303b');
    backdrop.addColorStop(1, dispatch ? '#141822' : '#0e1920');
    context.fillStyle = backdrop;
    context.fillRect(0, 0, width, height);
    for (let x = 12; x < width; x += 20) {
      for (let y = 13; y < height; y += 20) {
        context.fillStyle = '#88b3c423';
        context.fillRect(x, y, 1.15, 1.15);
      }
    }

    context.save();
    context.shadowColor = '#05080baf';
    context.shadowBlur = 31;
    context.shadowOffsetY = 16;
    box(0, 0, 385, floorDepth, -17, 16, ['#2d414d', '#192833', '#172630'], '#4a6272');
    context.restore();
    for (let x = 0; x < 385; x += 11) line([[x, 0], [x, floorDepth]], '#6f96a326');
    for (let y = 0; y < floorDepth; y += 11) line([[0, y], [385, y]], '#6f96a326');
    for (let x = 12; x < 370; x += 18) line([[x, 117], [x + 7, 117]], '#92aaaf85', 1.5);
    for (const station of stations) {
      const { x, y, color, id } = station;
      const selected = id === active || id === hot;
      const responding = dispatch && (id === dispatch.area || id === 'alerts');
      tile(x, y, 111, 96, responding ? colors.floor : selected ? '#35505a' : '#293e4c',
        responding ? colors.edge : selected ? color : '#65818e');
      tile(x + 5, y + 5, 101, 86, responding ? colors.tile : '#253643', responding ? `${colors.edge}7a` : `${color}3d`);
      for (let column = 9; column < 106; column += 12) line([[x + column, y + 5], [x + column, y + 91]], '#7da0a31c');
      for (let row = 12; row < 91; row += 12) line([[x + 5, y + row], [x + 106, y + row]], '#7da0a31c');
      line([[x + 9, y + 80], [x + 9, y + 87], [x + 20, y + 87]], color, 1.6);
      line([[x + 91, y + 87], [x + 102, y + 87], [x + 102, y + 80]], color, 1.6);
      if (responding) {
        for (let stripe = 0; stripe < 4; stripe++) {
          const sx = x + 9 + stripe * 6;
          line([[sx, y + 92], [sx + 4, y + 86]], colors.light, 2.1);
        }
      }
    }

    const objects = [];
    if (dispatch) {
      line(dispatch.path, '#181f25', 7);
      line(dispatch.path, colors.route, 3.5);
      context.setLineDash(dispatch.recovery ? [2, 8] : [7, 11]);
      line(dispatch.path, colors.light, 1.6);
      context.setLineDash([]);
    }
    const positions = new Map(stations.map(({ id }) => [id, avatarAt(routes.get(id), walks.get(id), timestamp)]));
    stations.forEach((station, index) => {
      const { x, y, color, id } = station;
      const add = (dx, dy, draw) => objects.push([x + dx + y + dy, draw]);
      const status = readings[id]?.status;
      const screen = status === 'warning' ? '#ffab74' : color;
      add(40, 9, () => {
        box(x + 6, y + 5, 86, 3, 0, 19, ['#58717e', '#354b59', '#2a3b49'], '#6f899884');
        line([[x + 10, y + 8.2, 17], [x + 86, y + 8.2, 17]], `${color}8c`, 1.2);
      });
      if (id === 'infra' || id === 'backup') {
        add(17, 17, () => rack(x + 9, y + 14, screen, id));
        add(26, 22, () => rack(x + 25, y + 16, screen, id));
      } else {
        add(22, 22, () => display(x + 12, y + 14, 24, 24, 17, screen, id !== 'project'));
        add(14, 56, () => plant(x + 11, y + 52));
      }
      add(63, 42, () => desk(x + 42, y + 28, screen, index % 2 === 0));
      add(88, 27, () => plant(x + 86, y + 20));
      const route = routes.get(id);
      const position = positions.get(id);
      const participant = dispatch && (id === dispatch.area || id === 'alerts');
      const pausedPair = pausedArea && (id === pausedArea || id === 'alerts');
      let partnerOnRight = null;
      if (participant || pausedPair) {
        const [px, py] = project(position.x, position.y);
        const partner = positions.get(id === 'alerts' ? (pausedPair ? pausedArea : dispatch.area) : 'alerts');
        const [otherX, otherY] = project(partner.x, partner.y);
        if ((participant && meeting) || (Math.abs(otherX - px) < 105 && Math.abs(otherY - py) < 46)) {
          partnerOnRight = otherX === px ? id === 'alerts' : otherX > px;
        }
      }
      if (participant) {
        const [px, py] = project(position.x, position.y);
        context.beginPath();
        context.ellipse(px, py, 17, 7, 0, 0, Math.PI * 2);
        context.strokeStyle = colors.edge;
        context.lineWidth = 2;
        context.stroke();
        context.lineWidth = 1;
      }
      add(64, 60, () => chair(...route.home, position.seated));
      const lift = position.seated ? 0 : Math.abs(position.stride) * 1.2;
      objects.push([position.x + position.y, () => avatar(station, position, lift, meeting ? partnerOnRight : null)]);
      const [sx, sy] = project(position.x, position.y, 47 + lift);
      placeBubble(id, sx / width, sy / height, motionEnabled && !position.seated, timestamp, participant ? phase : null, partnerOnRight);
      if (index % 2 === 0) add(97, 70, () => {
        box(x + 89, y + 61, 12, 12, 0, 8, ['#66808a', '#425d6a', '#2c4250']);
        line([[x + 91, y + 73.2, 5], [x + 98, y + 73.2, 5]], color);
      });
    });
    objects.sort(([a], [b]) => a - b).forEach(([, draw]) => draw());
    if (meeting) {
      const a = positions.get('alerts');
      const b = positions.get(dispatch.area);
      const [cx, cy] = project((a.x + b.x) / 2, (a.y + b.y) / 2, 25);
      if (dispatch.recovery) {
        context.beginPath();
        context.arc(cx, cy, 7.5, 0, 2 * Math.PI);
        context.fillStyle = '#153a32';
        context.fill();
        context.strokeStyle = colors.edge;
        context.stroke();
        context.beginPath();
        context.moveTo(cx - 4, cy);
        context.lineTo(cx - 1, cy + 3);
        context.lineTo(cx + 4, cy - 3);
        context.strokeStyle = colors.light;
        context.lineWidth = 2;
        context.stroke();
        context.lineWidth = 1;
      } else {
        polygon([[cx, cy - 5], [cx + 6, cy], [cx, cy + 5], [cx - 6, cy]], '#ffbc61', '#fff2be');
      }
    }
  }

  let frame;
  let patrolTimer;
  let visible = false;
  let lastPaint = -Infinity;
  function hasViewport() {
    return !document.hidden && canvas.clientWidth > 0 && canvas.clientHeight > 0;
  }

  function draw(timestamp) {
    frame = undefined;
    if (!visible || !hasViewport()) return;
    const animating = output.motion && !reduced.matches && [...walks.values()].some(walk => walk.end > timestamp);
    if (!animating || timestamp - lastPaint >= 30) {
      paint(timestamp);
      lastPaint = timestamp;
    }
    if (animating) requestPaint();
  }
  function requestPaint() {
    if (visible && frame === undefined) frame = requestAnimationFrame(draw);
  }

  function schedulePatrol(delay = 2200) {
    if (!visible || !motionEnabled || !Object.keys(output.readings).length) {
      clearTimeout(patrolTimer);
      patrolTimer = undefined;
    } else if (patrolTimer === undefined) {
      patrolTimer = setTimeout(patrol, delay);
    }
  }
  function patrol() {
    patrolTimer = undefined;
    if (!hasViewport()) return;
    schedulePatrol(12_000);
    const now = performance.now();
    if (!motionEnabled || encounter?.until > now || !Object.keys(output.readings).length
      || [...walks.values()].some(walk => walk.end > now)) return;
    const order = [0, 3, 1, 4, 2, 5];
    const { id } = stations[order[patrolIndex++ % order.length]];
    walks.set(id, moveAvatar(routes.get(id), now));
    requestPaint();
  }

  function syncViewport() {
    visible = hasViewport();
    schedulePatrol();
    if (visible) {
      lastPaint = -Infinity;
      requestPaint();
    } else if (frame !== undefined) {
      cancelAnimationFrame(frame);
      frame = undefined;
    }
  }
  new ResizeObserver(syncViewport).observe(canvas);
  document.addEventListener('visibilitychange', syncViewport);
  syncViewport();
  reduced.addEventListener('change', () => {
    const now = performance.now();
    syncMotion(now);
    updateEncounter(output.incident, now);
    schedulePatrol();
    requestPaint();
  });

  return (readings, active, hot, reactions, zoom, motion, incident = null) => {
    const now = performance.now();
    output = { readings, active, hot, reactions, zoom, motion, incident };
    syncMotion(now);
    schedulePatrol();
    updateEncounter(incident, now);
    for (const [id, reaction] of reactions) {
      if (handled.get(id) === reaction.id) continue;
      handled.set(id, reaction.id);
      if (encounter && (id === encounter.area || id === 'alerts')) continue;
      if (motion && !reduced.matches && now - reaction.at < 9500) {
        const route = routes.get(id);
        const current = avatarAt(route, walks.get(id), now);
        walks.set(id, moveAvatar(current.route, now, current.distance, route.patrolDistance * (reaction.status === 'warning' ? 1 : .76)));
      }
    }
    requestPaint();
  };
}
