import { test } from 'node:test';
import assert from 'node:assert/strict';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { mkdtempSync, rmSync } from 'node:fs';
import { backup } from 'node:sqlite';
import { openStore, passwordHash, digest, token } from '../server/store.js';
import { createApp } from '../server/app.js';
import { Arena } from '../server/arena.js';

const origin = 'https://game.example';
const password = token();
const defaults = { rate: 120, registration: true, maintenance: false, payment: 'Test receiver', notice: 'Hello' };
function fixture(t, file = ':memory:') {
  const store = openStore(file);
  t.after(() => store.db.close());
  const { respond, arena, version } = createApp(store, origin);
  function client(session = '') {
    let cookie = '__Host-immortal=' + session;
    return async function call(path, body, expected = 200, headers = {}) {
      const request = new Request(origin + (path.startsWith('/') ? path : '/api/' + path), {
        method: body === undefined ? 'GET' : 'POST',
        headers: { cookie, 'content-type': 'application/json', origin, ...headers },
        body: JSON.stringify(body)
      });
      const res = await respond(request);
      assert.equal(res.status, expected, path + ' returned ' + res.status);
      if (res.headers.has('set-cookie')) {
        const value = res.headers.get('set-cookie');
        assert.match(value, /HttpOnly; SameSite=Strict; .*; Secure/);
        cookie = value.split(';')[0];
      }
      return res.json();
    };
  }
  function create(name, role) {
    const id = store.createAccount(name, 'unused', role);
    const secret = token();
    store.run('INSERT INTO sessions VALUES(?,?,?)',digest(secret),id,Date.now()+300000);
    return client(secret);
  }
  return { client, store, arena, version, respond, owner: create('Operator','owner'), player: create('PlayerOne','player') };
}

test('registration, password verification, no role or JP injection, cookie revocation', async t => {
  const { client, store, owner } = fixture(t);
  const a = client(), b = client();
  await a('register', { name:'short', password:'1234' },400);
  await a('register', { name:'<script>', password },400);
  await a('register', { name:'YoungSword', password, jp: 5, role:'owner' });
  const { user } = await a('me');
  assert.equal(user.jp,0);
  assert.equal(user.role,'player');
  assert.equal(user.hash, undefined);
  const row = store.get('SELECT * FROM accounts WHERE id=?', user.id);
  assert.notEqual(row.hash,password);
  assert.notEqual(await passwordHash(password),row.hash);
  await a('admin', undefined,403);
  await a('admin/settings', defaults,403);
  await a('logout',{});
  await a('me', undefined,401);
  await b('register',{ name:'youngsword', password },409);
  await b('login',{ name:'YoungSword', password:token() },401);
  await b('login',{ name:'youngsword', password });
  assert.equal((await b('me')).user.id,user.id);
  await owner('admin/disable',{ id:user.id, name:user.name, disabled:true });
  await b('me',undefined,401);
  await b('login',{ name:user.name, password },401);
  await owner('admin/disable',{ id:user.id, name:user.name, disabled:false });
  await b('me',undefined,401);
  await owner('admin/settings',{ ...defaults,registration:false });
  await a('register',{ name:'NewUser',password },403);
});

test('origin, media type, session expiry and server-only files', async t => {
  const { player, store, respond } = fixture(t);
  await player('shop',{skin:'jade'},403,{origin:'https://other.example'});
  await player('shop',{skin:'jade'},415,{'content-type':'text/plain'});
  await player('shop',{skin:'constructor'},400);
  await player('admin/adjust',{},403);
  await player('/launcher.json',undefined,404);
  await player('/runtime/jx2game.dll',undefined,404);
  await player('/data/immortal.sqlite',undefined,404);
  await player('/server/store.js',undefined,404);
  const { files,version } = await player('/manifest.json');
  assert.equal((await player('status')).version,version);
  for (const [path, hash] of Object.entries(files)) {
    const res = await respond(new Request(origin + path));
    assert.equal(digest(Buffer.from(await res.arrayBuffer())),hash);
    assert.ok(res.headers.get('content-security-policy'));
  }
  store.run('UPDATE sessions SET expires=1');
  await player('me',undefined,401);
});

test('order amount set by server, duplicate review or bank reference cannot double-credit', async t => {
  const { player, owner, store } = fixture(t);
  await player('order',{usd:1,rate:100},409);
  await owner('admin/settings',defaults);
  await player('order',{usd:-1,rate:120},409);
  await player('order',{usd:1,rate:1},409);
  const { orders:[order] } = await player('order',{usd:5,rate:120,jp:90000,account:1});
  assert.equal(order.jp,600);
  assert.equal((await player('me')).user.jp,0);
  await player('order',{usd:1,rate:120},409);
  await owner('admin/settings',{...defaults,rate:200});
  const data = { code:order.code, status:'approved', usd:5, reference:'TX-12345', confirmed:true };
  await player('admin/review',data,403);
  await owner('admin/review',{...data,usd:1},400);
  await owner('admin/review',{...data,confirmed:false},400);
  await owner('admin/review',data);
  await owner('admin/review',data,409);
  assert.equal((await player('me')).user.jp,600);
  const next = await player('order',{usd:5,rate:200});
  const code = next.orders.find(o => o.status === 'pending').code;
  await owner('admin/review',{...data,code,reference:'tx-12345'},409);
  await owner('admin/review',{status:'rejected',code});
  assert.equal((await player('me')).user.jp,600);
  assert.equal((await owner('admin')).paid,5);
  assert.equal(store.get('SELECT COUNT(*) n FROM ledger').n,1);
});

test('adjustments are idempotent, reversible by recorded entry and never overdraw', async t => {
  const { player, owner, store } = fixture(t);
  const { user } = await player('me');
  const data = { id:user.id, name:user.name, reason:'event prize', delta:500, key:token(16) };
  await player('shop',{skin:'sun'},409);
  await owner('admin/adjust',data);
  await owner('admin/adjust',data,409);
  await owner('admin/adjust',{...data,delta:-501,key:token(16)},409);
  await owner('admin/adjust',{...data,delta:-100,key:token(16)});
  await player('shop',{skin:'jade'});
  await player('shop',{skin:'ember'});
  const profile = await player('shop',{skin:'jade'});
  assert.equal(profile.user.jp,300);
  assert.equal(profile.user.skin,'jade');
  assert.equal(profile.ledger.length,3);
  assert.equal(store.get('SELECT SUM(delta) n FROM ledger').n,300);
  assert.throws(() => store.transaction(() => {
    store.changeJP(user.id,1,5,'test','rollback');
    throw new Error('rollback');
  }),/rollback/);
  assert.equal((await player('me')).user.jp,300);
});

test('two players share an authoritative wave, level, leave, and respect maintenance', async t => {
  const { arena, player, owner, version, store } = fixture(t);
  const keys = {x:0,y:0,slash:true,burst:true,damage:900000, xp:99999};
  await player('play',keys,409);
  await player('join',{version:'old'},409);
  await player('join',{version});
  arena.step();
  await owner('join',{version});
  await player('play',{x:9999,y:1},400);
  const first = await player('play',keys);
  assert.equal(first.players.length,2);
  assert.equal(first.players[0].xp,0);
  assert.ok(Number.isFinite(first.players[0].x));
  const enemies = first.enemies.length;
  assert.ok(enemies > 0);
  assert.deepEqual((await owner('play',{x:-1,y:0})).enemies,first.enemies);
  for (const e of arena.enemies) { e.x = first.players[0].x + 20; e.y = 390; }
  arena.step();
  const second = await player('play',keys);
  assert.equal(second.enemies.length,0);
  assert.equal((await player('me')).user.xp,10 * enemies);
  assert.equal((await owner('me')).user.xp,0);
  for (let i=0; i<60; i++) arena.step();
  assert.equal(arena.wave,2);
  await player('leave',{});
  await player('join',{version});
  assert.equal(arena.players.get(2).xp,10 * enemies);
  await owner('admin/settings',{ ...defaults,maintenance:true });
  assert.equal(arena.players.size,0);
  await player('join',{version},503);
  await owner('admin/settings',defaults);
  await player('join',{version});
  const another = new Arena(store);
  assert.equal(another.wave,0);
  for (let i=0;i<210;i++) arena.step();
  assert.equal(arena.players.size,0);
});

test('SQLite backup preserves account, settings and transaction history', async t => {
  const dir = mkdtempSync(join(tmpdir(),'immortal-'));
  const { player, owner, store } = fixture(t,join(dir,'source.sqlite'));
  // Node runs after hooks in registration order. Close SQLite before removing its directory.
  t.after(() => rmSync(dir, { recursive:true,force:true,maxRetries:3 }));
  await owner('admin/settings',defaults);
  const { user } = await player('me');
  await owner('admin/adjust',{id:user.id,name:user.name,delta:50,key:token(16),reason:'test'});
  const file = join(dir,'copy.sqlite');
  await backup(store.db,file);
  const restored = openStore(file);
  try {
    assert.equal(restored.get('SELECT jp FROM accounts WHERE name=?',user.name).jp,50);
    assert.equal(restored.get('SELECT balance FROM ledger').balance,50);
    assert.equal(restored.get('SELECT rate FROM settings').rate,120);
  } finally { restored.db.close(); }
});

test('portal and arena share the same account, origin, session and XP', async t => {
  const { respond, client, owner, arena, version } = fixture(t);
  for (const path of ['/', '/register', '/login', '/account','/play?open=play']) {
    const page = await respond(new Request(origin + path));
    assert.equal(page.status,200);
    assert.equal(page.headers.get('cache-control'),'no-store');
    const html = await page.text();
    assert.match(html,path.startsWith('/play') ? /src="\/app.js"/ : /src="\/portal.js"/);
    assert.doesNotMatch(html,/jx2return\.com/);
  }
  const user = client();
  const data = { name:'PortalUser', password };
  await user('register',data);
  const {user:a} = await user('me');
  assert.equal(a.role,'player');
  const initial = await user('join',{version});
  assert.equal(initial.players[0].name,a.name);
  arena.step();
  for (const enemy of arena.enemies) Object.assign(enemy,{x:initial.players[0].x,y:390});
  await user('play',{x:0,y:0,burst:true});
  arena.step();
  await user('leave',{});
  const progress = (await user('me')).user;
  assert.ok(progress.xp>0);
  await owner('admin/adjust',{id:a.id,name:a.name,delta:100,key:token(16),reason:'test event'});
  await user('logout',{});
  await user('join',{version},401);
  await user('login',data);
  const restored = await user('me');
  assert.equal(restored.user.id,a.id);
  assert.equal(restored.user.xp,progress.xp);
  assert.equal(restored.user.jp,100);
  assert.equal(restored.ledger.length,1);
  await user('/.openai/hosting.json',undefined,404);
  await user('/.env',undefined,404);
});
