// Optional GitHub Codespaces preview. Only run from the user's own Codespace.
import { spawn } from 'node:child_process';
import { openSync, closeSync, mkdirSync } from 'node:fs';

const { CODESPACES, CODESPACE_NAME, GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN } = process.env;
const domain = GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN;
if (CODESPACES !== 'true' || !/^[a-z0-9-]+$/.test(CODESPACE_NAME || '') ||
    !/^[a-z0-9.-]+$/.test(domain || '')) {
  throw new Error('Use the desktop launcher outside GitHub Codespaces.');
}
const origin = 'https://' + CODESPACE_NAME + '-3000.' + domain;
mkdirSync('data', { recursive:true, mode:0o700 });
const log = openSync('data/preview.log','a',0o600);
const child = spawn(process.execPath,['server/main.js'], {
  env:{ ...process.env, PORT:'3000', HOST:'127.0.0.1', PUBLIC_ORIGIN:origin,
    CODESPACE_PREVIEW:'1', OPEN_BROWSER:'0', TRUST_PROXY:'0' },
  stdio:['ignore',log,log],detached:true
});
closeSync(log);
child.unref();
console.log('Keep port 3000 Private in the Ports tab. Preview at ' + origin);
