// Integration test with a disposable database and a real desktop browser.
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtempSync, rmSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import assert from 'node:assert/strict';
import { openStore, passwordHash, token } from '../server/store.js';

const dir = mkdtempSync(join(tmpdir(),'jx2-smoke-'));
const db = join(dir,'test.sqlite');
const store = openStore(db);
const password = token(16);
store.createAccount('Operator',await passwordHash(password),'owner');
store.run("UPDATE settings SET payment='Test transfer'");
store.db.close();
const origin = 'http://127.0.0.1:39032';
const server = spawn(process.execPath, ['server/main.js'], {
  stdio: 'inherit', env: { ...process.env, DB_PATH:db, PORT:'39032', HOST:'127.0.0.1', PUBLIC_ORIGIN:origin }
});
let browser;
const errors = [];
mkdirSync('screenshots',{recursive:true});
try {
  for (let n=0;n<80;n++) {
    if (server.exitCode !== null) throw new Error('Server startup failed');
    if (await fetch(origin+'/health').then(r=>r.ok,()=>false)) break;
    await delay(100);
  }
  browser = await chromium.launch({channel:'chrome'});
  const page = await browser.newPage({viewport:{width:1440,height:900}});
  page.setDefaultTimeout(12000);
  page.on('pageerror', err => errors.push(err.message));
  const click = async key => {
    const selector = '[data-act="' + key + '"]:visible';
    const inPanel = page.locator('#panel ' + selector);
    await (await inPanel.count() ? inPanel : page.locator(selector).first()).click();
  };
  const fill = (key,value) => page.locator('#panel [name="'+key+'"]').fill(value);
  const submit = () => page.locator('#panel [type="submit"]').click();
  const wait = key => page.locator('[data-act="' + key + '"]:visible').first().waitFor();
  const screenshot = name => page.screenshot({path:'screenshots/'+name+'.png'});
  async function signIn(mode,name) {
    await click(mode);
    await fill('name',name);
    await fill('password',password);
    await submit();
    await page.locator('#tools [data-act=profile]').waitFor();
  }
  await page.goto(origin);
  await page.locator('.dot.ok').waitFor();
  await screenshot('km');
  await click('lang');
  await screenshot('en');
  await click('repair');
  await page.locator('#panel').getByText(/8 \/ 8/).waitFor();
  await page.keyboard.press('Escape');
  await signIn('register','SwordTest');
  await click('play');
  await page.locator('#court').waitFor();
  await page.keyboard.down('Space');
  await page.keyboard.down('q');
  await page.waitForResponse(r => r.url().endsWith('/api/play') && r.ok());
  await delay(1750);
  await screenshot('arena');
  await page.keyboard.up('Space');
  await page.keyboard.up('q');
  await click('exit');
  await delay(300);
  await wait('wallet');
  await click('wallet');
  await submit();
  await page.locator('#panel strong').filter({hasText:/IM[A-F0-9]{12}/}).waitFor();
  await click('profile');
  await click('logout');
  await signIn('login','Operator');
  await click('admin');
  await click('review');
  await fill('reference','TEST-REF1');
  await fill('usd','1');
  await page.check('[name="confirmed"]');
  await submit();
  await page.locator('#panel').getByText(/SwordTest · 100 JP/).waitFor();
  await page.keyboard.press('Escape');
  await click('profile');
  await click('logout');
  await signIn('login','SwordTest');
  await click('shop');
  page.on('dialog', d => d.accept());
  await page.click('[data-val="jade"]');
  await page.locator('[data-val="jade"]').getByText('Equipped').waitFor();
  assert.deepEqual(errors,[]);
  console.log('Verified registration, play, top-up approval, JP purchase in Chrome on',process.platform);
} finally {
  if (browser) await browser.close();
  if (server.exitCode === null) {
    const done = once(server,'exit');
    server.kill();
    await done;
  }
  rmSync(dir,{recursive:true,force:true});
}
