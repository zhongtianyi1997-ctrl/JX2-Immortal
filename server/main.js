import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { isIP } from 'node:net';
import { writeFileSync, rmSync } from 'node:fs';
import { openStore } from './store.js';
import { createApp } from './app.js';
import { checkPublic, connectQuick, probeGame } from './quick.js';

process.umask(0o077);
const port = Number(process.env.PORT || 3000);
const quick = process.env.IMMORTAL_PUBLIC_TEST === '1';
const local = 'http://127.0.0.1:' + port;
const render = process.env.RENDER === 'true';
const host = render ? '0.0.0.0' : process.env.HOST || '127.0.0.1';
const configuredOrigin = process.env.PUBLIC_ORIGIN || (render && process.env.RENDER_EXTERNAL_URL) || local;
if (render && !process.env.DATABASE_URL) throw Error('Render requires a persistent PostgreSQL database.');
const url = new URL(configuredOrigin);
if (url.origin !== configuredOrigin || (url.protocol !== 'https:' && !(host === '127.0.0.1' && configuredOrigin === local))) {
  throw new Error('Set PUBLIC_ORIGIN to the exact HTTPS origin without a trailing slash.');
}
if (quick && (host !== '127.0.0.1' || configuredOrigin !== local)) throw Error('Public test requires a loopback server.');
const preview = process.env.CODESPACES === 'true' && process.env.CODESPACE_PREVIEW === '1' &&
  host === '127.0.0.1' && url.protocol === 'https:';
const hosts = new Set([url.host]);
if (preview) {
  hosts.add('127.0.0.1:' + port);
  hosts.add('localhost:' + port);
}

async function database() {
  if (!process.env.DATABASE_URL) return openStore();
  const { postgres, setupOwner } = await import('./hosted/postgres.js');
  try {
    const db = await postgres(process.env.DATABASE_URL);
    await setupOwner(db, process.env.OWNER_NAME || 'ImmortalGM', process.env.OWNER_PASSWORD);
    return db;
  } catch (err) {
    // Do not expose connection strings or credentials in logs.
    console.error('Cannot prepare the hosted database or owner. Check DATABASE_URL, OWNER_NAME and OWNER_PASSWORD.',err.code || err.name);
    process.exit(1);
  }
}
const store = await database();
let origin, app, clock, tunnel, closing = false;
let status;
function progress(fields) {
  if (!status) return;
  Object.assign(status, fields, {updated:new Date().toISOString()});
  try {
    writeFileSync('data/public-status.json',JSON.stringify(status,null,2)+'\n',{mode:0o600});
  } catch { console.warn('Cannot save the launch status.'); }
}
function start(address) {
  origin = address;
  app = createApp(store, origin);
  clock = setInterval(() => app.arena.step(), 50);
}
if (!quick) start(configuredOrigin);

const server = createServer({ requestTimeout: 15000, headersTimeout: 10000 }, async (req, res) => {
  try {
    const path = req.url;
    if (!app) return res.writeHead(503).end();
    if (!hosts.has(req.headers.host) || !path.startsWith('/') || path.startsWith('//')) {
      return res.writeHead(400).end();
    }
    let size = 0;
    const chunks = [];
    for await (const chunk of req) {
      size += chunk.length;
      if (size > 8192) return res.writeHead(413,{Connection:'close'}).end();
      chunks.push(chunk);
    }
    const request = new Request(origin + path, { method:req.method, headers:req.headers,
      body: size ? Buffer.concat(chunks) : undefined });
    const forwarded = quick ? req.headers['cf-connecting-ip'] :
      render ? req.headers['x-forwarded-for']?.split(',').at(-1)?.trim() :
      process.env.TRUST_PROXY === '1' ? req.headers['x-real-ip'] : undefined;
    const ip = forwarded && isIP(forwarded) ? forwarded : req.socket.remoteAddress;
    const response = await app.respond(request,ip);
    res.writeHead(response.status,Object.fromEntries(response.headers));
    res.end(Buffer.from(await response.arrayBuffer()));
  } catch {
    if (!res.headersSent) res.writeHead(400);
    res.end();
  }
});

function openBrowser(address) {
  if (process.env.OPEN_BROWSER !== '1') return;
  const launch = process.platform === 'darwin' ? 'open' : process.platform === 'win32' ? 'explorer.exe' : 'xdg-open';
  const browser = spawn(launch,[address],{stdio:'ignore'});
  browser.on('error', () => console.log('Open ' + address + ' in your browser.'));
  browser.unref();
}
function shutdown(reason) {
  if (closing) return;
  closing = true;
  progress({state:reason?'failed':'stopped',url:null});
  if (reason) {
    console.error(reason);
    process.exitCode = 1;
  }
  tunnel?.();
  if (quick && tunnel) {
    try { rmSync('data/public-url.txt',{force:true}); } catch {}
  }
  clearInterval(clock);
  server.close(async () => {
    await app?.arena.flush();
    await store.db.close();
  });
}
server.on('error',err => shutdown(err.code === 'EADDRINUSE'
  ? 'Port in use. Stop any other JX2 Immortal instance with Ctrl+C and try again.'
  : 'Cannot listen on ' + host + ':' + port + ' (' + err.code + '). Check network permissions.'));
server.listen(port,host,async () => {
  if (!quick) {
    console.log('JX2 Immortal • ' + origin);
    if (origin===local) openBrowser(origin);
    return;
  }
  // Start the tunnel only after binding our own server. Never forward an occupied port.
  try {
    rmSync('data/public-url.txt',{force:true});
    status = {};
    progress({state:'connecting'});
    tunnel = await connectQuick(port, async (address,signal)=>{
      if (closing) return;
      hosts.add(new URL(address).host);
      start(address);
      progress({state:'checking',url:address,version:app.version});
      console.log('Checking game, database and registration…\nPending verification: ' + address);
      const localResult = await probeGame(local,app.version,signal);
      if (closing) return;
      progress({local:localResult});
      if (localResult!=='ok') return shutdown('Local game check failed: ' + localResult);
      console.log('Local game OK. Waiting up to 3 minutes for Cloudflare…');
      const reachable = await checkPublic(address,app.version,signal,result=>{
        if (result!==status.external) console.log('Public check: ' + result + ' (retrying)');
        progress({external:result});
      });
      if (closing) return;
      if (!reachable) return shutdown('Public check failed: ' + status.external + '. Tunnel: ' + (status.tunnel || 'pending'));
      progress({state:'ready',external:'ok'});
      console.log('\nJX2 Immortal • Public test ready\n' + address + '\n' +
        'Register: ' + address + '/register\nPlay: ' + address + '/play\nKeep this window open. Ctrl+C to stop.');
      try {
        writeFileSync('data/public-url.txt',address+'\n',{ mode:0o600 });
      } catch { console.warn('Could not save the current public link. Copy it from this window.'); }
      openBrowser(address);
    },shutdown,event=>{
      if (closing || event===status.tunnel) return;
      console.log('Cloudflare: ' + event);
      progress({tunnel:event});
    });
    if (closing) tunnel();
  } catch(err) { shutdown('Public test failed: ' + err.message); }
});
for (const signal of ['SIGINT','SIGTERM','SIGHUP']) process.once(signal,()=>shutdown());
