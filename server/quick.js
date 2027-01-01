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

export async function connectQuick(port, onReady, onClose) {
  const binary = await prepareClient();
  const child = spawn(binary,['tunnel','--no-autoupdate','--url','http://127.0.0.1:' + port],
    {stdio:['ignore','pipe','pipe']});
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
      if (stopped || url) return;
      const assigned = tunnelURL(line);
      if (!assigned) return;
      url=assigned;
      clearTimeout(deadline);
      onReady(url,controller.signal);
    });
  }
  return stop;
}

export async function checkPublic(origin,version,signal) {
  for (let attempt=0;attempt<24 && !signal.aborted;attempt++) {
    try {
      const response = await fetch(origin + '/api/status',{
        redirect:'error',signal:AbortSignal.any([signal,AbortSignal.timeout(4500)])
      });
      if (response.ok && (await response.json()).version===version) return true;
    } catch {}
    await pause(2000,undefined,{signal}).catch(()=>{});
  }
  return false;
}
