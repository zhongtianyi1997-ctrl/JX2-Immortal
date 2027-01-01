// Disposable CI PostgreSQL instance only. Never points at a supplied production database.
import { postgres, setupOwner } from '../server/hosted/postgres.js';
import { createApp } from '../server/app.js';
import { token } from '../server/store.js';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { setTimeout as wait } from 'node:timers/promises';
import { once } from 'node:events';

const password = token(20);
const connection = 'postgres://postgres:' + encodeURIComponent(process.env.PGPASSWORD) + '@127.0.0.1:5432/immortal_ci';
const origin = 'https://immortal.example.org';
const ownerName='Operator';
let store = await postgres(connection);
await setupOwner(store,ownerName,password);
let app = createApp(store,origin);

function client() {
  let cookie='';
  return async (route,body,status=200)=>{
    const req = new Request(origin+'/api/'+route,{
      method:body?'POST':'GET',body:JSON.stringify(body),
      headers:{cookie,origin,'content-type':'application/json'}
    });
    const res = await app.respond(req);
    const data = await res.json();
    assert.ok([status].flat().includes(res.status),route+' '+res.status+' '+(data.error || ''));
    if (res.headers.has('set-cookie')) {
      assert.match(res.headers.get('set-cookie'),/^__Host-immortal=.*Secure$/);
      cookie=res.headers.get('set-cookie').split(';')[0];
    }
    return data;
  };
}
const player=client(),owner=client();
await owner('login',{name:ownerName,password});
await owner('admin/settings',{payment:'TEST ONLY',notice:'Welcome',rate:100,registration:true,maintenance:false});
await player('register',{name:'HeroOne',password});
await client()('register',{name:'heroone',password},409);
await player('admin',undefined,403);
const { orders:[order] }=await player('order',{usd:5,rate:100});
const review={code:order.code,status:'approved',usd:5,reference:'SAMPLE-DB-01',confirmed:true};
const results = await Promise.all([1,2].map(()=>owner('admin/review',review,[200,409])));
assert.equal(results.filter(r=>r.ok).length,1);
assert.equal((await owner('admin')).paid,5);
assert.equal((await player('shop',{skin:'jade'})).user.jp,400);
const {players:[hero]}=await player('join',{version:app.version});
app.arena.step();
for (const enemy of app.arena.enemies) Object.assign(enemy,{x:hero.x,y:hero.y});
await player('play',{x:0,y:0,burst:true});
app.arena.step();
await player('leave',{});
await store.db.close();

store=await postgres(connection);
await setupOwner(store,ownerName,password);
app=createApp(store,origin);
assert.equal((await owner('admin?name=heroone')).ledger.length,2);
const restored=await player('me');
assert.equal(restored.user.jp,400);
assert.equal(restored.user.skin,'jade');
assert.equal(restored.user.kills,3);
assert.equal(restored.user.xp,30);
assert.equal(restored.orders[0].status,'approved');
await player('logout',{});
await player('login',{name:'heroone',password});
assert.equal((await player('me')).user.id,hero.id);
await store.db.close();

const server=spawn(process.execPath,['server/main.js'],{
  env:{ ...process.env,PORT:'39042',RENDER:'true',RENDER_EXTERNAL_URL:origin,
    DATABASE_URL:connection,OWNER_NAME:ownerName,OWNER_PASSWORD:password },
  stdio:'inherit'
});
try {
  const { default:http }=await import('node:http');
  async function get(path,host) {
    return new Promise((resolve,reject)=>{
      http.get({host:'127.0.0.1',port:39042,path,headers:{Host:host}},res=>{
        res.resume();
        res.on('end',()=>resolve(res.statusCode));
      }).on('error',reject);
    });
  }
  let up=false;
  for (let n=0;n<80 && !up;n++) {
    if (server.exitCode!==null) throw Error('Hosted server exited');
    await wait(150);
    up=await get('/health','immortal.example.org').then(status=>status===200,()=>false);
  }
  assert.ok(up);
  for (const path of ['/','/register','/play','/api/status']) {
    assert.equal(await get(path,'immortal.example.org'),200);
  }
  assert.equal(await get('/','other.example.org'),400);
  console.log('PostgreSQL verified: restart, sessions, XP, JP, concurrent approval and hosted routes.');
} finally {
  if (server.exitCode===null) {
    const exit=once(server,'exit');
    server.kill(); await exit;
  }
}
