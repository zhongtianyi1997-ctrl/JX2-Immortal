import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync, chmodSync, mkdtempSync, rmSync, renameSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { spawn, execFileSync } from 'node:child_process';
import { createInterface } from 'node:readline';
import { setTimeout as pause } from 'node:timers/promises';

// GitHub release asset SHA-256 values (the macOS .tgz values differ from the release notes).
// https://github.com/cloudflare/cloudflared/releases/expanded_assets/2026.12.2
const version = '2026.12.2';
const releases = {
  'darwin-x64': ['darwin-amd64.tgz','f64432dc7b116f78f70853900cc2bb2fd8bc2d9b38acd704b23dcdce2cacfa97'],
  'darwin-arm64': ['darwin-arm64.tgz','9a01239dc2fbdb1af4b7ea7230db612069ae2e6a2ca4466ee70e18b04b7156e3'],
  'win32-x64': ['windows-amd64.exe','6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264'],
  'linux-x64': ['linux-amd64','758796d8fdea3c095a6899865e50a7a80b99d12d63a6e0e881ac14dcb1da51c2'],
  'linux-arm64': ['linux-arm64','4dcab96c353485a9b7f3919c2762f2875560553469460c821a696b6f16e2d947']
};

export function tunnelURL(line) {
  const match = line.match(/https:\/\/[a-z0-9]+(?:-[a-z0-9]+)*\.trycloudflare\.com(?=\s|[|/]|$)/);
  return match?.[0];
}

export async function prepareClient() {
  const release = releases[process.platform + '-' + process.arch];
  if (!release) throw Error('Unsupported platform for public testing.');
  const [asset, expected] = release;
  const dir = resolve('data','tunnel',version);
  mkdirSync(dir, {recursive:true, mode:0o700});
  const source = join(dir,asset);
  if (!existsSync(source)) {
    console.log('Downloading the official Cloudflare tunnel client ' + version + ' from GitHub…');
    const reply = await fetch('https://github.com/cloudflare/cloudflared/releases/download/' + version + '/cloudflared-' + asset,
      {signal:AbortSignal.timeout(150000)});
    if (!reply.ok) throw Error('Cloudflare download failed: ' + reply.status);
    const bytes = Buffer.from(await reply.arrayBuffer());
    if (createHash('sha256').update(bytes).digest('hex') !== expected) throw Error('Unexpected download checksum.');
    writeFileSync(source,bytes,{mode:0o700,flag:'wx'});
  }
  if (createHash('sha256').update(readFileSync(source)).digest('hex') !== expected) {
    throw Error('Tunnel client verification failed. Remove the cached file ' + source + ' and retry.');
  }
  if (!asset.endsWith('.tgz')) return source;
  const temp = mkdtempSync(join(dir,'extract-'));
  try {
    execFileSync('/usr/bin/tar',['-xzf',source,'-C',temp]);
    const output = join(dir,'cloudflared');
    renameSync(join(temp,'cloudflared'),output);
    chmodSync(output,0o700);
    return output;
  } finally {
    rmSync(temp, {recursive:true,force:true});
  }
}

// Keep raw Cloudflare logs (which may contain credentials and request data)
// out of both the console and the launch status file.
export function tunnelEvent(line) {
  if (/Registered tunnel connection/i.test(line)) return 'connected';
  if (/no such host|failed to resolve|server misbehaving/i.test(line)) return 'dns-error';
  if (/x509:|certificate verify|tls handshake/i.test(line)) return 'tls-error';
  if (/unable to reach the origin service/i.test(line)) return 'origin-unreachable';
  if (/timeout|timed out/i.test(line)) return 'timeout';
  if (/failed to dial|connection refused|network is unreachable/i.test(line)) return 'connection-failed';
  if (/retrying connection/i.test(line)) return 'reconnecting';
}

export async function connectQuick(port, onReady, onClose, onEvent = () => {}) {
  const binary = await prepareClient();
  const localHost = '127.0.0.1:' + port;
  const child = spawn(binary,['tunnel','--no-autoupdate','--http-host-header',localHost,'--url','http://' + localHost],
    {stdio:['ignore','pipe','pipe'], env:{...process.env,
      TUNNEL_TRANSPORT_PROTOCOL:process.env.TUNNEL_TRANSPORT_PROTOCOL || 'http2'}});
  const controller = new AbortController();
  let url, stopped = false;
  function stop() {
    stopped=true;
    controller.abort();
    clearTimeout(deadline);
    if (child.exitCode===null) child.kill();
  }
  const deadline = setTimeout(()=>{stop(); onClose('No public URL was assigned. Check your internet connection.');},60000);
  const unexpected = () => {
    if (!stopped) { stop(); onClose('The public tunnel stopped.'); }
  };
  child.once('error',unexpected);
  child.once('exit',unexpected);
  for (const stream of [child.stdout, child.stderr]) {
    createInterface({input:stream}).on('line',line=>{
      if (stopped) return;
      const event = tunnelEvent(line);
      if (event) onEvent(event);
      if (url) return;
      const assigned = tunnelURL(line);
      if (!assigned) return;
      url=assigned;
      clearTimeout(deadline);
      onReady(url,controller.signal);
    });
  }
  return stop;
}

export async function probeGame(origin,version,signal) {
  for (const path of ['/api/status','/health','/','/register','/play']) {
    try {
      const response = await fetch(origin + path,{
        redirect:'manual',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(6000)])
      });
      if (response.status !== 200) {
        await response.body?.cancel();
        return path + ' HTTP ' + response.status;
      }
      if (path==='/api/status') {
        if ((await response.json()).version!==version) return path + ' wrong-version';
      } else if (path==='/health') {
        if ((await response.json()).ok!==true) return path + ' database-error';
      } else {
        const html = await response.text();
        const script = path==='/play' ? '/app.js' : '/portal.js';
        if (!html.includes('<title>JX2 Immortal</title>') || !html.includes('src="'+script+'"')) {
          return path + ' unexpected-page';
        }
      }
    } catch (err) {
      const code = err.cause?.code;
      if (typeof code==='string' && /^[A-Z0-9_]{2,50}$/.test(code)) return path + ' ' + code;
      if (err.name==='TimeoutError') return path + ' timeout';
      return path + (err instanceof SyntaxError ? ' invalid-json' : ' fetch-failed');
    }
  }
  return 'ok';
}

export async function checkPublic(origin,version,signal,report = () => {}) {
  const timeout = AbortSignal.timeout(180000);
  const stop = AbortSignal.any([signal,timeout]);
  while (!stop.aborted) {
    const result = await probeGame(origin,version,stop);
    if (stop.aborted) break;
    if (result==='ok') return true;
    report(result);
    await pause(3000,undefined,{signal:stop}).catch(()=>{});
  }
  return false;
}
