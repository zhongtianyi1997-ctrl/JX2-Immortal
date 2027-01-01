import { openStore } from './store.js';
import { spawnSync } from 'node:child_process';
import { createInterface } from 'node:readline/promises';

process.umask(0o077);
const publish = process.argv[2] === '--public';
if (publish) {
  console.log('PUBLIC TEST • JX2 Immortal');
  console.log('This shares your game and player portal via a temporary Cloudflare HTTPS link.');
  console.log('Anyone with the link can visit. Keep this window open. Press Ctrl+C to stop.');
}
delete process.env.DATABASE_URL;
delete process.env.RENDER_EXTERNAL_URL;
delete process.env.RENDER;
process.env.IMMORTAL_PUBLIC_TEST = publish ? '1' : '0';
const store = openStore();
const initialized = store.get("SELECT 1 FROM accounts WHERE role='owner'");
store.db.close();
if (!initialized) {
  const rl = createInterface({input:process.stdin,output:process.stdout});
  const name = await rl.question('Choose your local owner username (3–20 letters, digits or _, start with a letter): ');
  rl.close();
  const result = spawnSync(process.execPath, ['server/owner.js', name], {stdio:'inherit'});
  if (result.status !== 0) process.exit(1);
}
process.env.HOST = '127.0.0.1';
process.env.PORT = '3000';
process.env.PUBLIC_ORIGIN = 'http://127.0.0.1:3000';
process.env.TRUST_PROXY = '0';
process.env.OPEN_BROWSER = '1';
await import('./main.js');
