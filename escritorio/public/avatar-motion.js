const speed = 0.043;
export const responseSpeed = 0.105;
export const incidentDuration = 18_000;

export function makeRoute(station, destination) {
  const { x, y } = station;
  const home = [x + 64, y + 61];
  const points = y < 117
    ? [home, [home[0], 117]]
    : [home, [home[0], y + 57], [x + 105, y + 57], [x + 105, 117]];
  const patrolEnd = points.length - 1;
  if (destination && station.id !== destination.id) {
    const north = destination.y < 117;
    const entryX = destination.x + (north ? 64 : 105);
    if (entryX !== points.at(-1)[0]) points.push([entryX, 117]);
    points.push([entryX, destination.y + (north ? 93 : 57)]);
  }
  let length = 0;
  const legs = points.slice(1).map(([endX, endY], index) => {
    const [startX, startY] = points[index];
    const dx = endX - startX;
    const dy = endY - startY;
    const distance = Math.hypot(dx, dy);
    const leg = { x: startX, y: startY, dx, dy, distance, offset: length };
    length += distance;
    return leg;
  });
  const lastPatrolLeg = legs[patrolEnd - 1];
  const patrolDistance = lastPatrolLeg.offset + lastPatrolLeg.distance;
  const host = destination && station.id === destination.id;
  const meetingDistance = host ? (y < 117 ? 9 : 22) : length;
  return { home, legs, length, patrolDistance, meetingDistance };
}

export function moveAvatar(route, now, from = 0, target = route.patrolDistance, stop = 650, pace = speed) {
  const out = Math.abs(target - from) / pace;
  const back = target / pace;
  return { route, start: now, from, target, out, stop, back, pace, end: now + out + stop + back };
}

// All paths from the same chair share the aisle until their first different turn.
// An interrupted walker on another branch retraces that branch to the junction.
function approach(route, position) {
  const previousRoute = position?.route || route;
  const distance = position?.distance ?? position ?? 0;
  let from = distance;
  if (previousRoute !== route) {
    let shared = 0;
    for (let index = 0; index < Math.min(route.legs.length, previousRoute.legs.length); index++) {
      const leg = route.legs[index];
      const old = previousRoute.legs[index];
      if (Math.sign(leg.dx) !== Math.sign(old.dx) || Math.sign(leg.dy) !== Math.sign(old.dy)) break;
      shared += Math.min(leg.distance, old.distance);
      if (leg.distance !== old.distance || shared >= distance) break;
    }
    from = Math.min(distance, shared);
  }
  const retrace = distance - from;
  return { route, previousRoute, distance, from, retrace, length: retrace + Math.abs(route.meetingDistance - from) };
}

export function rendezvous(guestRoute, hostRoute, now, until, guestPosition, hostPosition) {
  const available = Math.max(1, until - now);
  const guest = approach(guestRoute, guestPosition);
  const host = approach(hostRoute, hostPosition);
  const longestApproach = Math.max(guest.length, host.length);
  const longestReturn = Math.max(guestRoute.meetingDistance, hostRoute.meetingDistance);
  const pace = Math.max(responseSpeed, (longestApproach + longestReturn) / (available * .78));
  // If motion resumes near the end, keep the handoff visible at the desks instead of rushing across the map.
  if (pace > responseSpeed * 1.5) return null;
  const departAt = until - longestReturn / pace;
  function trip({ route, previousRoute, distance, from, retrace, length }) {
    const walk = moveAvatar(route, now + retrace / pace, from, route.meetingDistance, departAt - now - length / pace, pace);
    if (retrace > 0) walk.approach = moveAvatar(previousRoute, now, distance, from, 0, pace);
    return walk;
  }
  return { guest: trip(guest), host: trip(host),
    meetAt: now + longestApproach / pace, departAt };
}

export function avatarAt(homeRoute, walk, now) {
  if (walk?.approach && now < walk.start) return avatarAt(homeRoute, walk.approach, now);
  const route = walk?.route || homeRoute;
  if (!walk || now >= walk.end) {
    const [x, y] = route.home;
    return { x, y, distance: 0, seated: true, route };
  }
  const elapsed = Math.max(0, now - walk.start);
  const direction = elapsed < walk.out ? Math.sign(walk.target - walk.from)
    : elapsed < walk.out + walk.stop ? 0 : -1;
  let distance = walk.target;
  if (elapsed < walk.out) distance = walk.from + direction * elapsed * walk.pace;
  else if (direction < 0) distance = walk.target - (elapsed - walk.out - walk.stop) * walk.pace;
  distance = Math.max(0, Math.min(route.length, distance));
  const leg = route.legs.find(segment => distance <= segment.offset + segment.distance) || route.legs.at(-1);
  const ratio = (distance - leg.offset) / leg.distance;
  return {
    x: leg.x + leg.dx * ratio, y: leg.y + leg.dy * ratio, distance, route,
    dx: leg.dx / leg.distance * direction, dy: leg.dy / leg.distance * direction,
    stride: direction ? Math.sin(distance * .72) : 0, seated: false,
  };
}
