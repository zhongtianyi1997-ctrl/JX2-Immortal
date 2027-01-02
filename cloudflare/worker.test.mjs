import { test } from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';

const read = (path, env = {}, method = 'GET') =>
  worker.fetch(new Request('https://example.invalid' + path, {method}), env);

test('API availability never implies desktop login, updates or JP', async () => {
  for (const path of ['/', '/health', '/api/client/status']) {
    const res = read(path);
    assert.equal(res.status, 200);
    assert.equal(res.headers.get('cache-control'), 'no-store');
    assert.deepEqual(await res.json(), {
      service:'JX2 Immortal', apiVersion:1, apiOnline:true, serverListed:false,
      gameLoginVerified:false, updateReady:false, registrationEnabled:false, jpEnabled:false
    });
    assert.equal(await read(path, {}, 'HEAD').text(), '');
  }
  assert.equal(read('/manifest.json').status, 503);
});

test('only an explicitly published address appears in the directory', async () => {
  const path = '/api/client/server-list?t=1&GAME_SERVER_IPV4=8.8.8.8&PUBLISH_DIRECTORY=yes';
  const host = {GAME_SERVER_IPV4:'1.2.3.4'};
  for (const env of [{}, host, {...host,PUBLISH_DIRECTORY:'no'}]) {
    const res = read(path, env);
    assert.equal(res.status,503);
    assert.deepEqual(await res.json(), {ok:false,ini:''});
  }
  const enabled = {...host, PUBLISH_DIRECTORY:'yes'};
  const res = read(path, enabled);
  assert.equal(res.status,200);
  const listing = await res.json();
  assert.equal(listing.ok,true);
  assert.deepEqual(listing.ini.split('\r\n').filter(x=>x.includes('Address=')), ['0_Address=1.2.3.4']);
  assert.match(listing.ini, /0_Title=JX2 Immortal\r\n/);
  const status = await read('/health', enabled).json();
  assert.equal(status.serverListed,true);
  assert.equal(status.gameLoginVerified,false);
  assert.equal(read(path).status,503);
});

test('reject private, reserved, malformed and injected directory entries', () => {
  for (const ip of [null, 0, [], '', '10.1.1.1','192.168.1.1','127.0.0.1','0.0.0.0',
    '172.31.0.1','169.254.169.254','224.0.0.1','203.0.113.2','100.64.0.1','1.2.3.256',
    '1.2.3.-1','1.2.3','1.2.03.4','1.2.3.4\r\nCount=2','::1','https://example.invalid']) {
    const env = {PUBLISH_DIRECTORY:'yes', GAME_SERVER_IPV4:ip};
    assert.equal(read('/api/client/server-list', env).status,503);
  }
});

test('no public write, login, admin or file routes', async () => {
  for (const path of ['/api/login','/api/register','/api/admin/adjust','/settings.json','/worker.mjs','/files/launcher.json']) {
    assert.equal(read(path).status, 404);
  }
  for (const method of ['PUT','POST','PATCH','DELETE']) {
    const res = read('/api/client/server-list',{},method);
    assert.equal(res.status,405);
    assert.equal(res.headers.get('allow'),'GET, HEAD');
  }
});
