import { backup } from 'node:sqlite';
import { mkdirSync, existsSync } from 'node:fs';
import { dbPath, openStore } from './store.js';

process.umask(0o077);
if (!existsSync(dbPath())) throw new Error('Missing database');
const store = openStore();
try {
  mkdirSync('backups', { recursive: true, mode: 0o700 });
  const file = 'backups/immortal-' + Date.now() + '.sqlite';
  await backup(store.db, file);
  console.log(file);
} finally {
  store.db.close();
}
