import { openStore } from './store.js';
import { spawnSync } from 'node:child_process';
import { createInterface } from 'node:readline/promises';

process.umask(0o077);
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
