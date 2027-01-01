import { DatabaseSync } from 'node:sqlite';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import { randomBytes, scrypt, timingSafeEqual, createHash } from 'node:crypto';
import { promisify } from 'node:util';

export class Problem extends Error {
  constructor(code, status = 400) {
    super(code);
    this.status = status;
  }
}
export function check(condition, code = 'invalid', status) {
  if (!condition) throw new Problem(code, status);
}

export const token = (size = 32) => randomBytes(size).toString('hex');
export const digest = value => createHash('sha256').update(value).digest('hex');
export const dbPath = () => process.env.DB_PATH || 'data/immortal.sqlite';
export function username(value) {
  check(typeof value === 'string' && /^[A-Za-z][A-Za-z0-9_]{2,19}$/.test(value), 'username');
  return value;
}

const derive = promisify(scrypt);
export async function passwordHash(value, salt = token(16)) {
  check(typeof value === 'string' && value.length >= 12 && value.length <= 128, 'password');
  const key = await derive(value, salt, 64, { N: 131072, r: 8, p: 1, maxmem: 160 * 1024 ** 2 });
  return salt + '.' + key.toString('hex');
}
export async function verify(value, hash) {
  const actual = await passwordHash(value, hash?.split('.')[0]);
  return !!hash && timingSafeEqual(Buffer.from(actual), Buffer.from(hash));
}

export function openStore(file = dbPath()) {
  if (file !== ':memory:') mkdirSync(dirname(file), { recursive: true, mode: 0o700 });
  const db = new DatabaseSync(file);
  db.exec(`
    PRAGMA busy_timeout = 5000;
    PRAGMA foreign_keys = ON;
    PRAGMA journal_mode = WAL;
    PRAGMA synchronous = FULL;
    CREATE TABLE IF NOT EXISTS accounts (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, hash TEXT NOT NULL,
      role TEXT NOT NULL DEFAULT 'player' CHECK(role IN ('player','owner')),
      disabled INTEGER NOT NULL DEFAULT 0, xp INTEGER NOT NULL DEFAULT 0,
      kills INTEGER NOT NULL DEFAULT 0, skin TEXT NOT NULL DEFAULT 'ember',
      jp INTEGER NOT NULL DEFAULT 0 CHECK(jp BETWEEN 0 AND 1000000000),
      created INTEGER NOT NULL
    ) STRICT;
    CREATE UNIQUE INDEX IF NOT EXISTS single_owner ON accounts(role) WHERE role='owner';
    CREATE TABLE IF NOT EXISTS sessions (
      digest TEXT PRIMARY KEY, account INTEGER NOT NULL REFERENCES accounts, expires INTEGER NOT NULL
    ) STRICT;
    CREATE INDEX IF NOT EXISTS session_account ON sessions(account);
    CREATE TABLE IF NOT EXISTS settings (
      id INTEGER PRIMARY KEY CHECK(id=1), registration INTEGER NOT NULL DEFAULT 1,
      maintenance INTEGER NOT NULL DEFAULT 0, payment TEXT NOT NULL DEFAULT '',
      notice TEXT NOT NULL DEFAULT '', rate INTEGER NOT NULL DEFAULT 100 CHECK(rate BETWEEN 1 AND 10000)
    ) STRICT;
    INSERT OR IGNORE INTO settings(id) VALUES (1);
    CREATE TABLE IF NOT EXISTS orders (
      code TEXT PRIMARY KEY, account INTEGER NOT NULL REFERENCES accounts,
      usd INTEGER NOT NULL CHECK(usd>0), jp INTEGER NOT NULL CHECK(jp>0), payment TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
      reference TEXT UNIQUE, created INTEGER NOT NULL, reviewed INTEGER, actor INTEGER REFERENCES accounts
    ) STRICT;
    CREATE UNIQUE INDEX IF NOT EXISTS pending ON orders(account) WHERE status='pending';
    CREATE TABLE IF NOT EXISTS ledger (
      id INTEGER PRIMARY KEY, account INTEGER NOT NULL REFERENCES accounts, actor INTEGER NOT NULL REFERENCES accounts,
      delta INTEGER NOT NULL CHECK(delta<>0), balance INTEGER NOT NULL CHECK(balance>=0),
      reason TEXT NOT NULL, event TEXT UNIQUE NOT NULL, created INTEGER NOT NULL
    ) STRICT;
    CREATE INDEX IF NOT EXISTS ledger_account ON ledger(account,id);
    CREATE TABLE IF NOT EXISTS skins (
      account INTEGER NOT NULL REFERENCES accounts, skin TEXT NOT NULL, PRIMARY KEY(account, skin)
    ) STRICT;
    CREATE TABLE IF NOT EXISTS audit (
      id INTEGER PRIMARY KEY, actor INTEGER NOT NULL REFERENCES accounts, action TEXT NOT NULL,
      subject TEXT NOT NULL, created INTEGER NOT NULL
    ) STRICT;
  `);
  const cache = new Map();
  function statement(sql) {
    if (!cache.has(sql)) cache.set(sql, db.prepare(sql));
    return cache.get(sql);
  }
  const get = (sql, ...args) => statement(sql).get(...args);
  const all = (sql, ...args) => statement(sql).all(...args);
  const run = (sql, ...args) => statement(sql).run(...args);
  function transaction(fn) {
    db.exec('BEGIN IMMEDIATE');
    try {
      const result = fn();
      db.exec('COMMIT');
      return result;
    } catch (error) {
      db.exec('ROLLBACK');
      throw error;
    }
  }
  function createAccount(name, hash, role = 'player') {
    username(name);
    check(!get('SELECT id FROM accounts WHERE name=?', name), 'taken', 409);
    return run('INSERT INTO accounts(name, hash, role, created) VALUES(?,?,?,?)',
      name, hash, role, Date.now()).lastInsertRowid;
  }
  function audit(actor, action, subject) {
    run('INSERT INTO audit(actor,action,subject,created) VALUES(?,?,?,?)',
      actor, action, String(subject), Date.now());
  }
  function changeJP(account, actor, delta, reason, event) {
    if (!db.isTransaction) throw new Error('JP changes require a transaction');
    check(Number.isSafeInteger(delta) && delta !== 0);
    check(!get('SELECT id FROM ledger WHERE event=?', event), 'processed', 409);
    const row = get('UPDATE accounts SET jp=jp+? WHERE id=? AND jp+? BETWEEN 0 AND 1000000000 RETURNING jp',
      delta, account, delta);
    check(row, 'balance', 409);
    run('INSERT INTO ledger(account,actor,delta,balance,reason,event,created) VALUES(?,?,?,?,?,?,?)',
      account, actor, delta, row.jp, reason, event, Date.now());
    return row.jp;
  }
  // SQLite work inside this queue only awaits statement results, never remote I/O.
  // The desktop CLI also has a synchronous transaction helper above.
  let pending = Promise.resolve();
  function atomic(fn) {
    const job = pending.then(async () => {
      db.exec('BEGIN IMMEDIATE');
      try {
        const result = await fn();
        db.exec('COMMIT');
        return result;
      } catch (error) {
        db.exec('ROLLBACK');
        throw error;
      }
    });
    pending = job.catch(() => {});
    return job;
  }
  return { db, get, all, run, transaction, atomic, createAccount, audit, changeJP };
}
