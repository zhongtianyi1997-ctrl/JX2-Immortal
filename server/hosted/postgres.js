import pg from 'pg';
import { readFileSync } from 'node:fs';
import { AsyncLocalStorage } from 'node:async_hooks';
import { check, username, passwordHash, verify } from '../store.js';

const schema = readFileSync(new URL('./schema.sql',import.meta.url),'utf8');
const integer = value => {
  const num = Number(value);
  if (!Number.isSafeInteger(num)) throw Error('PostgreSQL integer outside safe range');
  return num;
};

export async function postgres(connectionString) {
  const url = new URL(connectionString);
  if (!['postgres:', 'postgresql:'].includes(url.protocol)) throw Error('Expected PostgreSQL database URL');
  const local = ['localhost','127.0.0.1','[::1]'].includes(url.hostname);
  // No query parameters can downgrade TLS or point the driver at local key files.
  url.search = '';
  const pool = new pg.Pool({
    connectionString:url.href, ssl:local ? false : { rejectUnauthorized:true },
    max:6, idleTimeoutMillis:25000, connectionTimeoutMillis:12000, statement_timeout:12000,
    types:{getTypeParser:(oid,format) => oid === 20 && format!=='binary' ? integer : pg.types.getTypeParser(oid,format)}
  });
  pool.on('error',err=>console.error('PostgreSQL connection error',err.code));
  const context = new AsyncLocalStorage();
  function query(sql,...values) {
    let i=0;
    // The shared statements only use ? for parameter placeholders.
    return (context.getStore() || pool).query(sql.replace(/\?/g,()=>'$'+(++i)),values);
  }
  const get = async (...args)=>(await query(...args)).rows[0];
  const all = async (...args)=>(await query(...args)).rows;
  const run = async (...args)=>{await query(...args);};
  async function atomic(fn) {
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      // Serialize the small number of administrative, account and wallet writes,
      // including across the overlap of two Render deployments.
      await client.query('SELECT pg_advisory_xact_lock(4102381)');
      const result = await context.run(client,fn);
      await client.query('COMMIT');
      return result;
    } catch (error) {
      await client.query('ROLLBACK').catch(()=>{});
      throw error;
    } finally { client.release(); }
  }
  async function createAccount(name, hash, role = 'player') {
    username(name);
    check(!await get('SELECT id FROM accounts WHERE lower(name)=lower(?)',name),'taken',409);
    return (await get('INSERT INTO accounts(name,hash,role,created) VALUES(?,?,?,?) RETURNING id',name,hash,role,Date.now())).id;
  }
  const audit = (actor,action,subject)=>run('INSERT INTO audit(actor,action,subject,created) VALUES(?,?,?,?)',actor,action,String(subject),Date.now());
  async function changeJP(account,actor,delta,reason,event) {
    if (!context.getStore()) throw Error('JP changes require a transaction');
    check(Number.isSafeInteger(delta) && delta!==0);
    check(!await get('SELECT id FROM ledger WHERE event=?',event),'processed',409);
    const row = await get('UPDATE accounts SET jp=jp+? WHERE id=? AND jp+? BETWEEN 0 AND 1000000000 RETURNING jp',delta,account,delta);
    check(row,'balance',409);
    await run('INSERT INTO ledger(account,actor,delta,balance,reason,event,created) VALUES(?,?,?,?,?,?,?)',
      account,actor,delta,row.jp,reason,event,Date.now());
    return row.jp;
  }
  try {
    await atomic(()=>context.getStore().query(schema));
  } catch(err) { await pool.end(); throw err; }

  return { get,all,run,audit,changeJP,atomic,createAccount,db:{close:()=>pool.end()},hosted:true };
}

export async function setupOwner(store,name,password) {
  // The hosting dashboard controls the owner credentials. Never promote a player.
  username(name);
  const current = await store.get("SELECT name,hash FROM accounts WHERE role='owner'");
  if (current && current.name !== name) throw Error('Owner name does not match the database');
  if (current && await verify(password,current.hash)) return;
  const hash = await passwordHash(password);
  await store.atomic(async()=>{
    const owner=await store.get("SELECT id,name FROM accounts WHERE role='owner'");
    if (owner) {
      check(owner.name===name);
      await store.run('UPDATE accounts SET hash=? WHERE id=?',hash,owner.id);
      await store.run('DELETE FROM sessions WHERE account=?',owner.id);
      await store.audit(owner.id,'owner-reset',name);
    } else {
      const id=await store.createAccount(name,hash,'owner');
      await store.audit(id,'owner-created',name);
    }
  });
}
