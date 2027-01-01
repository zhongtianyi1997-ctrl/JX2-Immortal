import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkPublic, probeGame, tunnelEvent, tunnelURL } from '../server/quick.js';
import { createApp } from '../server/app.js';
import { openStore } from '../server/store.js';

const url='https://jade-summit-sword-cloud.trycloudflare.com';

test('Only accept an assigned HTTPS quick tunnel, never a lookalike or unrelated URL', ()=>{
  assert.equal(tunnelURL('INF |  ' + url + '   |'),url);
  for (const invalid of ['http://example.trycloudflare.com','https://example.trycloudflare.com.site.invalid/',
    'https://trycloudflare.com', 'https://example.trycloudflare.com@invalid.local','https://example.org']) {
    assert.equal(tunnelURL(invalid),undefined);
  }
});

test('Public readiness requires database, portal, registration and game on the correct build', async t=>{
  const store=openStore(':memory:');
  t.after(()=>store.db.close());
  const app=createApp(store,url);
  const controller=new AbortController();
  const paths=[];
  t.mock.method(globalThis,'fetch', async (path,opts)=>{
    assert.equal(opts.redirect,'manual');
    assert.equal(new URL(path).origin,url);
    paths.push(new URL(path).pathname);
    return app.respond(new Request(path,opts));
  });
  assert.equal(await checkPublic(url,app.version,controller.signal),true);
  assert.deepEqual(paths,['/api/status','/health','/','/register','/play']);
  assert.equal(await probeGame(url,'old-version',controller.signal),'/api/status wrong-version');
  controller.abort();
  assert.equal(await checkPublic(url,app.version,controller.signal),false);
  assert.equal(paths.length,6);
});

test('Keep redirections, response content and raw tunnel log details out of launch diagnostics', async t=>{
  const controller=new AbortController();
  const request=t.mock.method(globalThis,'fetch',async()=>Response.redirect('https://example.com/secret'));
  assert.equal(await probeGame(url,'current',controller.signal),'/api/status HTTP 302');
  assert.equal(request.mock.callCount(),1);
  request.mock.mockImplementation(async()=>{ throw new Error('secret',{cause:{code:'ENOTFOUND'}}); });
  const failures=[];
  assert.equal(await checkPublic(url,'current',controller.signal,error=>{
    failures.push(error);
    controller.abort();
  }),false);
  assert.deepEqual(failures,['/api/status ENOTFOUND']);
  assert.equal(tunnelEvent('Registered tunnel connection connIndex=0 secret'),'connected');
  assert.equal(tunnelEvent('ERR Unable to reach the origin service secret'),'origin-unreachable');
  assert.equal(tunnelEvent('lookup secret: no such host'),'dns-error');
  assert.equal(tunnelEvent('Cookie: secret'),undefined);
});

test('Wrong game page and offline database both prevent a ready link', async t=>{
  let problem='/play';
  const controller=new AbortController();
  t.mock.method(globalThis,'fetch',async address=>{
    const path=new URL(address).pathname;
    if (path==='/api/status') return Response.json({version:'v1'});
    if (path==='/health') return Response.json({ok:problem!=='/health'});
    return new Response('<title>JX2 Immortal</title><script src="/portal.js"></script>');
  });
  assert.equal(await probeGame(url,'v1',controller.signal),'/play unexpected-page');
  problem='/health';
  assert.equal(await probeGame(url,'v1',controller.signal),'/health database-error');
});
