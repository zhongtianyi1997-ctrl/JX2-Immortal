import { Arena, capacity, prices } from './arena.js';
import { Problem, check, passwordHash, verify, username, token, digest } from './store.js';

const packs = [1, 5, 10, 20, 50];
const fields = 'id,name,role,jp,xp,kills,skin,disabled,created';
const text = (v, max) => typeof v === 'string' && v.length <= max && !/[\x00-\x1f\x7f]/.test(v);
const positive = n => Number.isSafeInteger(n) && n > 0;

export function api(store, { origin, version }) {
  const { all, get, run, audit, atomic, changeJP } = store;
  const arena = new Arena(store);
  const limits = new Map();
  const inputs = new Map();
  const config = () => get('SELECT * FROM settings');
  const accountById = id => get('SELECT ' + fields + ' FROM accounts WHERE id=?', id);
  const activity = id => all('SELECT delta,balance,reason,created FROM ledger WHERE account=? ORDER BY id DESC LIMIT 50', id);
  const secure = origin.startsWith('https:');
  const cookie = secure ? '__Host-immortal' : 'immortal';
  const life = 12 * 3600;
  let hashing = 0;

  function limit(key, max, seconds) {
    const now = Date.now();
    let entry = limits.get(key);
    if (!entry || now >= entry.until) {
      if (limits.size >= 5000) {
        for (const [k, v] of limits) if (v.until <= now) limits.delete(k);
        check(limits.size < 5000, 'busy', 429);
      }
      entry = { until: now + seconds * 1000, count: 0 };
      limits.set(key, entry);
    }
    check(++entry.count <= max, 'busy', 429);
  }

  async function profile(id) {
    return {
      user: await accountById(id), ledger: await activity(id), prices,
      skins: ['ember', ...(await all('SELECT skin FROM skins WHERE account=?', id)).map(x => x.skin)],
      orders: await all('SELECT code,usd,jp,payment,status,created FROM orders WHERE account=? ORDER BY created DESC LIMIT 20', id)
    };
  }

  async function shop(id, skin) {
    check(typeof skin === 'string' && Object.hasOwn(prices, skin));
    await atomic(async () => {
      if (skin !== 'ember' && !await get('SELECT 1 FROM skins WHERE account=? AND skin=?', id, skin)) {
        await changeJP(id, id, -prices[skin], 'Robe · ' + skin, 'skin/' + id + '/' + skin);
        await run('INSERT INTO skins(account,skin) VALUES(?,?)', id, skin);
      }
      await run('UPDATE accounts SET skin=? WHERE id=?', skin, id);
    });
  }

  async function review(owner, b) {
    check(text(b.code, 20) && ['approved', 'rejected'].includes(b.status));
    await atomic(async () => {
      const order = await get("SELECT * FROM orders WHERE code=? AND status='pending'", b.code);
      check(order, 'processed', 409);
      let ref = null;
      if (b.status === 'approved') {
        check(b.usd === order.usd && b.confirmed === true, 'amount');
        check(text(b.reference, 64) && /^[a-zA-Z0-9-]{6,64}$/.test(b.reference), 'reference');
        ref = b.reference.toUpperCase();
        check(!await get('SELECT 1 FROM orders WHERE reference=?', ref), 'duplicate', 409);
        check(!(await accountById(order.account)).disabled, 'disabled', 403);
        await changeJP(order.account, owner, order.jp, 'USD ' + order.usd + ' · ' + b.code, 'order/' + b.code);
      }
      await run('UPDATE orders SET status=?,reference=?,reviewed=?,actor=? WHERE code=?',
        b.status, ref, Date.now(), owner, b.code);
      await audit(owner, b.status, order.code);
    });
  }

  async function admin(path, id, b, query) {
    if (path === 'admin') {
      const name = query.get('name') || '';
      check(text(name, 20));
      const players = name ? await all('SELECT ' + fields + ' FROM accounts WHERE lower(name)=lower(?)', name)
        : await all('SELECT ' + fields + ' FROM accounts ORDER BY id DESC LIMIT 50');
      const orders = await all("SELECT o.*,a.name FROM orders o JOIN accounts a ON a.id=o.account ORDER BY (status='pending') DESC,CASE WHEN status='pending' THEN o.created ELSE -o.reviewed END ASC LIMIT 100");
      return {
        players, orders, settings: await config(),
        audit: await all('SELECT action,subject,created FROM audit ORDER BY id DESC LIMIT 40'),
        ledger: name && players.length ? await activity(players[0].id) : [],
        totals: await get('SELECT count(*) AS accounts,coalesce(sum(jp),0) AS jp FROM accounts'),
        paid: (await get("SELECT coalesce(sum(usd),0) AS usd FROM orders WHERE status='approved'")).usd
      };
    }
    if (path === 'admin/settings') {
      check(typeof b.maintenance === 'boolean' && typeof b.registration === 'boolean' &&
        text(b.notice, 240) && text(b.payment, 180) && positive(b.rate) && b.rate <= 10000);
      await atomic(async () => {
        await run('UPDATE settings SET registration=?,maintenance=?,payment=?,rate=?,notice=?',
          +b.registration, +b.maintenance, b.payment.trim(), b.rate, b.notice.trim());
        await audit(id, 'settings', JSON.stringify(await config()));
      });
      inputs.clear();
      if (b.maintenance) for (const key of arena.players.keys()) arena.leave(key);
    } else if (path === 'admin/review') {
      await review(id, b);
    } else if (path === 'admin/adjust' || path === 'admin/disable') {
      check(positive(b.id));
      await atomic(async () => {
        const player = await accountById(b.id);
        check(player && player.name === b.name, 'missing', 404);
        if (path === 'admin/adjust') {
          check(Number.isSafeInteger(b.delta) && b.delta !== 0 && Math.abs(b.delta) <= 1000000 &&
            text(b.reason, 100) && b.reason.trim().length >= 3 &&
            text(b.key, 36) && /^[a-f0-9-]{32,36}$/.test(b.key));
          await changeJP(b.id, id, b.delta, b.reason.trim(), 'grant/' + b.key);
          await audit(id, 'adjust', player.name + ' ' + b.delta + ' JP · ' + b.reason.trim());
        } else {
          check(b.id !== id && typeof b.disabled === 'boolean');
          await run('UPDATE accounts SET disabled=? WHERE id=?', +b.disabled, b.id);
          await run('DELETE FROM sessions WHERE account=?', b.id);
          inputs.clear();
          arena.leave(b.id);
          await audit(id, b.disabled ? 'disable' : 'enable', player.name);
        }
      });
    } else throw new Problem('missing', 404);
    return { ok: true };
  }

  async function handle(request, ip) {
    const url = new URL(request.url);
    const path = url.pathname.slice('/api/'.length);
    const read = ['status', 'me', 'admin', 'leaders'].includes(path);
    check(request.method === (read ? 'GET' : 'POST'), 'method', 405);
    let b = {};
    if (!read) {
      check(request.headers.get('origin') === origin, 'origin', 403);
      check(request.headers.get('content-type')?.split(';')[0] === 'application/json', 'invalid', 415);
      try { b = await request.json(); } catch { throw new Problem('invalid'); }
      check(b && typeof b === 'object' && !Array.isArray(b));
    }
    const session = (request.headers.get('cookie') || '').split(/;\s*/).find(s => s.startsWith(cookie + '='))?.slice(cookie.length + 1);
    const key = digest(session || '');
    // Revalidate hosted combat sessions at least once a second. All financial
    // and admin actions always read the current database state.
    const cached = path === 'play' ? inputs.get(key) : null;
    if (cached && cached.until>Date.now() && arena.players.has(cached.user.id)) {
      limit('game:' + cached.user.id,35,1);
      return arena.input(cached.user,b);
    }
    if (cached) inputs.delete(key);
    const user = session && await get('SELECT a.*,s.expires FROM accounts a JOIN sessions s ON a.id=s.account WHERE a.disabled=0 AND s.digest=? AND s.expires>?', key, Date.now());
    const withCookie = (value, age) => Response.json({ ok: true }, { headers: {
      'Set-Cookie': cookie + '=' + value + '; Path=/; HttpOnly; SameSite=Strict; Max-Age=' + age + (secure ? '; Secure' : '')
    }});
    if (path === 'status') {
      const { payment, ...options } = await config();
      return { ...options, topup: !!payment, packs, online: arena.players.size, capacity, version };
    }
    if (path === 'leaders') return all('SELECT name,xp,kills FROM accounts WHERE disabled=0 AND xp>0 ORDER BY xp DESC,kills DESC,id LIMIT 20');
    if (path === 'login' || path === 'register') {
      limit('auth:' + ip, 16, 60);
      check(hashing < 2, 'busy', 429);
      const name = username(b.name);
      const register = path === 'register';
      hashing++;
      try {
        let id;
        if (register) {
          check((await config()).registration, 'closed', 403);
          const hash = await passwordHash(b.password);
          id = await atomic(async () => {
            check((await config()).registration, 'closed', 403);
            return store.createAccount(name, hash);
          });
        } else {
          const row = await get('SELECT * FROM accounts WHERE lower(name)=lower(?)', name);
          const valid = await verify(b.password, row?.hash);
          check(valid && await get('SELECT id FROM accounts WHERE id=? AND hash=? AND disabled=0', row.id, row.hash), 'credentials', 401);
          id = row.id;
        }
        const secret = token();
        await atomic(async () => {
          await run('DELETE FROM sessions WHERE expires<=? OR account=?', Date.now(), id);
          await run('INSERT INTO sessions VALUES(?,?,?)', digest(secret), id, Date.now() + life * 1000);
        });
        for (const [k,entry] of inputs) if (entry.user.id===id) inputs.delete(k);
        return withCookie(secret, life);
      } finally { hashing--; }
    }
    if (path === 'logout') {
      await run('DELETE FROM sessions WHERE digest=?', key);
      inputs.delete(key);
      if (user) arena.leave(user.id);
      return withCookie('', 0);
    }
    check(user, 'login', 401);
    const id = user.id;
    if (path === 'play') {
      limit('game:' + id, 35, 1);
      check(!(await config()).maintenance, 'maintenance', 503);
      const snapshot = arena.input(user,b);
      if (store.hosted) {
        for (const [k,entry] of inputs) if (entry.until<=Date.now()) inputs.delete(k);
        inputs.set(key,{ user:{id,skin:user.skin}, until:Math.min(user.expires,Date.now()+1000) });
      }
      return snapshot;
    }
    limit('user:' + id, 100, 60);
    if (path === 'admin' || path.startsWith('admin/')) {
      check(user.role === 'owner', 'denied', 403);
      return admin(path, id, b, url.searchParams);
    }
    if (path === 'me') return profile(id);
    if (path === 'join') {
      check(!(await config()).maintenance, 'maintenance', 503);
      check(b.version === version, 'update', 409);
      arena.join(user);
      return arena.snapshot();
    }
    if (path === 'leave') {
      inputs.delete(key);
      arena.leave(id);
      await arena.flush();
      return { ok: true };
    }
    if (path === 'shop') {
      await shop(id, b.skin);
      inputs.delete(key);
      return profile(id);
    }
    if (path === 'order') {
      await atomic(async () => {
        const { rate, payment } = await config();
        check(payment && packs.includes(b.usd) && rate === b.rate, 'payment', 409);
        check(!await get("SELECT 1 FROM orders WHERE account=? AND status='pending'", id), 'pending', 409);
        const code = 'IM' + token(6).toUpperCase();
        await run('INSERT INTO orders(code, account, usd, jp, payment, created) VALUES(?,?,?,?,?,?)',
          code, id, b.usd, b.usd * rate, payment, Date.now());
      });
      return profile(id);
    }
    throw new Problem('missing', 404);
  }
  return { arena, handle };
}
