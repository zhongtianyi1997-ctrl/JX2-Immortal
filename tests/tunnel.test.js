import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkPublic, tunnelURL } from '../server/quick.js';

test('Only accept an assigned HTTPS quick tunnel, never a lookalike or unrelated URL', async t=>{
  const url='https://jade-summit-sword-cloud.trycloudflare.com';
  assert.equal(tunnelURL('INF |  ' + url + '   |'),url);
  for (const invalid of ['http://example.trycloudflare.com','https://example.trycloudflare.com.site.invalid/',
    'https://trycloudflare.com', 'https://example.trycloudflare.com@invalid.local','https://example.org']) {
    assert.equal(tunnelURL(invalid),undefined);
  }
  const signal=new AbortController();
  const f=t.mock.method(globalThis,'fetch', async (path,opts)=>{
    assert.equal(path,url+'/api/status');
    assert.equal(opts.redirect,'error');
    return Response.json({version:'verified-version'});
  });
  assert.equal(await checkPublic(url,'verified-version',signal.signal),true);
  signal.abort();
  assert.equal(await checkPublic(url,'other',signal.signal),false);
  assert.equal(f.mock.callCount(),1);
});
