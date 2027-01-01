import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { openStore } from './store.js';
import { createApp } from './app.js';

process.umask(0o077);
const port = Number(process.env.PORT || 3000);
const host = process.env.HOST || '127.0.0.1';
const local = 'http://127.0.0.1:' + port;
const origin = process.env.PUBLIC_ORIGIN || local;
const url = new URL(origin);
if (url.origin !== origin || (url.protocol !== 'https:' && !(host === '127.0.0.1' && origin === local))) {
  throw new Error('Set PUBLIC_ORIGIN to the exact HTTPS origin without a trailing slash.');
}
// The private Codespaces proxy may rewrite Host on its loopback connection.
// The original HTTPS origin remains mandatory on state-changing requests.
const preview = process.env.CODESPACES === 'true' && process.env.CODESPACE_PREVIEW === '1' &&
  host === '127.0.0.1' && url.protocol === 'https:';
const hosts = new Set([url.host]);
if (preview) {
  hosts.add('127.0.0.1:' + port);
  hosts.add('localhost:' + port);
}
const store = openStore();
const { respond, arena } = createApp(store, origin);
const clock = setInterval(() => arena.step(), 50);

const server = createServer({ requestTimeout: 15000, headersTimeout: 10000 }, async (req, res) => {
  try {
    const path = req.url;
    if (!hosts.has(req.headers.host) || !path.startsWith('/') || path.startsWith('//')) {
      res.writeHead(400).end();
      return;
    }
    let size = 0;
    const chunks = [];
    for await (const chunk of req) {
      size += chunk.length;
      if (size > 8192) {
        res.writeHead(413, { Connection: 'close' }).end();
        return;
      }
      chunks.push(chunk);
    }
    const request = new Request(origin + path, { method: req.method, headers: req.headers,
      body: size ? Buffer.concat(chunks) : undefined });
    // Only enable this with the supplied private reverse proxy. It overwrites X-Real-IP.
    const ip = process.env.TRUST_PROXY === '1' && req.headers['x-real-ip'] || req.socket.remoteAddress;
    const response = await respond(request, ip);
    res.writeHead(response.status, Object.fromEntries(response.headers));
    res.end(Buffer.from(await response.arrayBuffer()));
  } catch {
    if (!res.headersSent) res.writeHead(400);
    res.end();
  }
});

server.on('error', err => {
  clearInterval(clock);
  store.db.close();
  console.error(err.code === 'EADDRINUSE'
    ? 'Port in use. If JX2 Immortal is already running, open ' + origin
    : 'Cannot listen on ' + host + ':' + port + ' (' + err.code + '). Check network permissions.');
  process.exitCode = 1;
});
server.listen(port, host, () => {
  console.log('JX2 Immortal • ' + origin);
  if (process.env.OPEN_BROWSER === '1' && origin === local) {
    const launch = process.platform === 'darwin' ? 'open' : process.platform === 'win32' ? 'explorer.exe' : 'xdg-open';
    const browser = spawn(launch,[origin],{ stdio:'ignore' });
    browser.on('error', () => console.log('Open ' + origin + ' in your browser.'));
    browser.unref();
  }
});
for (const signal of ['SIGINT', 'SIGTERM']) process.once(signal, () => {
  clearInterval(clock);
  server.close(() => store.db.close());
});
