// Cabeçalhos e verificações de origem aplicados a todas as respostas.

export const CSP = [
  "default-src 'none'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self'",
  "font-src 'self'",
  "connect-src 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
  "base-uri 'none'",
].join('; ');

/** @param {import('node:http').ServerResponse} response */
export function applySecurityHeaders(response) {
  response.setHeader('Content-Security-Policy', CSP);
  response.setHeader('X-Content-Type-Options', 'nosniff');
  response.setHeader('Referrer-Policy', 'no-referrer');
  response.setHeader('X-Frame-Options', 'DENY');
  response.setHeader('Cross-Origin-Opener-Policy', 'same-origin');
  response.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
  response.setHeader('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), usb=(), payment=()');
  response.setHeader('Cache-Control', 'no-store');
}

/**
 * Hosts aceitos: somente loopback na porta configurada (bloqueia DNS rebinding).
 * @param {number} port
 */
export function allowedHosts(port) {
  return new Set([`127.0.0.1:${port}`, `localhost:${port}`, `[::1]:${port}`]);
}

/**
 * @param {import('node:http').IncomingMessage} request
 * @param {Set<string>} hosts
 */
export function hostAllowed(request, hosts) {
  return typeof request.headers.host === 'string' && hosts.has(request.headers.host.toLowerCase());
}

/**
 * Recusa navegação/requisição vinda de outro site.
 * @param {import('node:http').IncomingMessage} request
 */
export function crossSite(request) {
  return request.headers['sec-fetch-site'] === 'cross-site';
}

/**
 * Para métodos que alteram estado: exige Origin igual ao host e Sec-Fetch-Site same-origin quando presente.
 * @param {import('node:http').IncomingMessage} request
 */
export function sameOrigin(request) {
  const origin = request.headers.origin;
  const host = request.headers.host;
  if (typeof origin !== 'string' || typeof host !== 'string') return false;
  if (origin !== `http://${host}` && origin !== `https://${host}`) return false;
  const site = request.headers['sec-fetch-site'];
  return site === undefined || site === 'same-origin';
}
