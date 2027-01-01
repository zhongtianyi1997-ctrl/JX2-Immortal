import { readFileSync } from 'node:fs';
import { Problem, check, digest } from './store.js';
import { api } from './api.js';

const types = { html: 'text/html; charset=utf-8', js: 'text/javascript; charset=utf-8',
  css: 'text/css; charset=utf-8', webp: 'image/webp', svg: 'image/svg+xml' };
const files = ['index.html', 'style.css', 'app.js', 'game.js', 'lang.js', 'moon.webp', 'court.webp', 'seal.svg',
  'portal.html', 'portal.js', 'portal.css', 'guardian.webp'];
const portal = new Set(['/', '/register', '/login', '/account']);

export function createApp(store, origin) {
  const assets = new Map();
  const manifest = {};
  for (const name of files) {
    const path = '/' + name;
    const data = readFileSync(new URL('../public/' + name, import.meta.url));
    assets.set(path, { data, type: types[name.split('.').pop()] });
    manifest[path] = digest(data);
  }
  const version = digest(JSON.stringify(manifest)).slice(0, 12);
  const { arena, handle } = api(store, { origin, version });
  async function dispatch(request, ip = 'local') {
    const url = new URL(request.url);
    check(url.origin === origin, 'origin', 403);
    if (url.pathname.startsWith('/api/')) {
      const result = await handle(request, ip);
      return result instanceof Response ? result : Response.json(result);
    }
    check(request.method === 'GET' || request.method === 'HEAD', 'method', 405);
    if (url.pathname === '/manifest.json') return Response.json({ version, files: manifest });
    if (url.pathname === '/health') return Response.json({ ok: (await store.get('SELECT 1 as ok')).ok === 1 });
    const route = portal.has(url.pathname) ? '/portal.html' : url.pathname === '/play' ? '/index.html' : url.pathname;
    const asset = assets.get(route);
    check(asset, 'missing', 404);
    return new Response(asset.data, { headers: { 'Content-Type': asset.type } });
  }
  async function respond(request, ip) {
    let response;
    try { response = await dispatch(request, ip); }
    catch (err) {
      if (!(err instanceof Problem)) console.error('Unexpected request error', err.code || err.name);
      response = err instanceof Problem ? Response.json({ error: err.message }, { status: err.status })
        : Response.json({ error: 'internal' }, { status: 500 });
    }
    response.headers.set('Cache-Control', 'no-store');
    response.headers.set('Content-Security-Policy', "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; object-src 'none'");
    response.headers.set('X-Content-Type-Options', 'nosniff');
    response.headers.set('Referrer-Policy', 'no-referrer');
    return response;
  }
  return { respond, arena, version };
}
