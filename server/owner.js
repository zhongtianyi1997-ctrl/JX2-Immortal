import { openStore, passwordHash, username, check } from './store.js';
import { createInterface } from 'node:readline/promises';
import { Writable } from 'node:stream';

process.umask(0o077);
async function password() {
  if (!process.stdin.isTTY) throw new Error('Run in an interactive terminal.');
  const output = new Writable({ write(_chunk, _encoding, done) { done(); } });
  const reader = createInterface({ input: process.stdin, output, terminal: true });
  try {
    process.stdout.write('Owner password (12–128 characters, hidden): ');
    const first = await reader.question('');
    process.stdout.write('\nRepeat password: ');
    const second = await reader.question('');
    process.stdout.write('\n');
    check(first === second, 'Passwords differ');
    return await passwordHash(first);
  } finally {
    reader.close();
  }
}

try {
  const name = username(process.argv[2]);
  const store = openStore();
  try {
    const hash = await password();
    store.transaction(() => {
      const owner = store.get("SELECT id,name FROM accounts WHERE role='owner'");
      if (owner) {
        check(owner.name === name && process.argv[3] === '--reset', 'Owner exists. Use the exact owner name and --reset to rotate the password.');
        store.run('UPDATE accounts SET hash=? WHERE id=?', hash, owner.id);
        store.run('DELETE FROM sessions WHERE account=?', owner.id);
        store.audit(owner.id, 'owner-reset', name);
      } else {
        check(!process.argv[3], 'Usage: npm run owner -- YourName');
        const id = store.createAccount(name, hash, 'owner');
        store.audit(id, 'owner-created', name);
      }
    });
    console.log('Owner ready:', name);
  } finally { store.db.close(); }
} catch (err) {
  console.error(err.message, '\nUsage: npm run owner -- YourName [--reset]');
  process.exitCode = 1;
}
