import { km, switchLanguage, label as L, t, errorText } from './lang.js';
import { startArena, stopArena } from './game.js';

const $ = selector => document.querySelector(selector);
const dialog = $('#dialog');
const panel = $('#panel');
const icons = {
  play: 'M4 4l4 1 12 15m-6-1 5-5m-3 3 4 3M20 4l-4 1-5 6m-2 2-5 7m1-6 5 5',
  settings: 'M4 6h8m5 0h3M4 12h2m5 0h9M4 18h8m5 0h3M12 4h5v4h-5zM6 10h5v4H6zM12 16h5v4h-5z',
  repair: 'M21 6a5 5 0 0 1-6 7L6 22l-4-4 9-9a5 5 0 0 1 7-6l-4 4 3 3z',
  profile: 'M17 8a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM3 22a9 8 0 0 1 18 0',
  robe: 'M8 3l-6 4 2 6 3-1-1 9h12l-1-9 3 1 2-6-6-4-4 5zM8 3l8 11m0-11-8 11m-1 0h10',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20M12 2q-9 10 0 20 9-10 0-20Z',
  notice: 'M3 9h4l13-5v16L7 15H3zM7 9v6m2 1 2 5H7l-2-6',
  wallet: 'M12 2 22 12 12 22 2 12zM12 7l5 5-5 5-5-5z'
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[name]}"/></svg>`;
const esc = v => String(v).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const btn = (act, text = L(act), cls = 'ghost', value = '') =>
  `<button type="button" class="${cls}" data-act="${act}" data-val="${esc(value)}">${text}</button>`;
const submit = title => `<button class="primary" type="submit">${title}</button>`;
const fmt = ms => new Date(ms).toLocaleString(km ? 'km-KH' : 'en-GB');
const lvl = xp => Math.min(50, 1 + Math.floor(Math.sqrt(xp / 40)));
const empty = () => `<p class="empty">${L('empty')}</p>`;
const input = (name, label, value = '', attr = '') =>
  `<label>${label}<input name="${name}" value="${esc(value)}" ${attr}></label>`;
const checkbox = (name, title, checked = false) =>
  `<label><input type="checkbox" name="${name}" ${checked ? 'checked' : ''}>${title}</label>`;
const defaultNews = () => t('សហការជាមួយមិត្តភក្តិនៅ Jade Summit','Team up with friends at Jade Summit');
let status, profile, admin, selected, pendingAction = '', version, playing = false;
let search = '';
let graphics = localStorage.getItem('graphics') || 'full';

async function api(path, data) {
  let res;
  try {
    res = await fetch('/api/' + path, {
      ...(data ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) } : {}),
      signal: AbortSignal.timeout(8000)
    });
  } catch { throw new Error('network'); }
  const result = await res.json();
  if (!res.ok) throw new Error(result.error);
  return result;
}

function show(title, content, wide = false) {
  dialog.classList.toggle('wide', wide);
  panel.innerHTML = '<h2>' + title + '</h2>' + content;
  $('#message').textContent = '';
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  panel.querySelector('input[autofocus]')?.focus();
}
function failure(err) {
  if (err.message === 'login') {
    profile = null;
    render();
    auth('login');
  }
  if (!dialog.open) show('JX2 Immortal', btn('reload'));
  $('#message').textContent = errorText(err.message);
}
function render() {
  const user = profile?.user;
  document.documentElement.lang = km ? 'km' : 'en';
  $('#nav').innerHTML = ['home','leaders','wallet','help'].map(name => btn(name, L(name), '')).join('');
  $('#tools').innerHTML = btn('lang', icon('globe') + (km ? 'EN' : 'ខ្មែរ'), 'row') +
    (user ? btn('profile', icon('profile') + esc(user.name)) : btn('login', icon('profile') + L('login')));
  $('#tag').textContent = t('ផ្សងព្រេងរួមគ្នា ប្រយុទ្ធការពារកំពូលភ្នំ','Defend the summit. Fight side by side.');
  $('#actions').innerHTML = btn('play', icon('play') + L('play'), 'primary') +
    (!user ? btn('register') : user.role === 'owner' ? btn('admin') : btn('shop', icon('wallet') + user.jp + ' JP'));
  $('#realm').innerHTML = !status ? '<i class="dot"></i>' + errorText('network') :
    `<i class="dot ${status.maintenance ? '' : 'ok'}"></i>Jade Summit &nbsp; · &nbsp; ${status.maintenance ? L('maintenance') : status.online + ' / ' + status.capacity + ' ' + L('online')}`;
  $('#footer').innerHTML = btn('notice', icon('notice') + `<strong>${L('notice')}</strong><span>${esc(status?.notice || defaultNews())}</span>`,'row announcement') +
    btn('repair', icon('repair') + L('repair'),'row') + '<i class="sep"></i>' + btn('settings',icon('settings') + L('settings'),'row');
  $('#exit').textContent = L('exit');
  $('#keys').textContent = t('បញ្ជា WASD   ·   ដាវ Space   ·   ព្យុះដាវ Q   ·   គេច Shift','WASD Move   ·   Space Slash   ·   Q Blade storm   ·   Shift Dash');
}
async function refresh() {
  status = await api('status');
  version ??= status.version;
  try { profile = await api('me'); }
  catch (e) { if (e.message !== 'login') throw e; profile = null; }
  render();
}
function auth(mode) {
  const create = mode === 'register';
  const hint = t('ឈ្មោះជាអក្សរឡាតាំង ៣–២០ តួ និងពាក្យសម្ងាត់យ៉ាងតិច ១២ តួ។','Choose a username of 3–20 letters, digits or _ and a password of at least 12 characters.');
  show(L(mode), `<form data-form="${mode}">
    ${create ? '<p class="subtle">' + hint + '</p>' : ''}
    ${input('name',L('username'),'','autocomplete="username" autofocus required maxlength="20" autocapitalize="none"')}
    ${input('password', L('password'),'','required type="password" minlength="12" maxlength="128" autocomplete="' + (create ? 'new' : 'current') + '-password"')}
    ${submit(L(mode))}</form>${create ? btn('login',L('login'),'link') : btn('register',L('register'),'link')}`);
}
function ledger(items) {
  return items.map(r => `<div class="list"><span>${esc(r.reason)}<small>${fmt(r.created)}</small></span>
    <strong>${r.delta > 0 ? '+' : ''}${r.delta} JP<small>→ ${r.balance} JP</small></strong></div>`).join('') || empty();
}
function account() {
  const a = profile.user;
  show(esc(a.name), `<p>Lv. ${lvl(a.xp)} &nbsp; · &nbsp; ${a.xp} XP &nbsp; · &nbsp; ${L('kills')} ${a.kills}</p>
    <div class="wallet"><strong>${a.jp} JP</strong></div><div class="row">${btn('wallet')}${btn('shop')}${a.role === 'owner' ? btn('admin') : ''}</div>
    <details><summary>${L('history')}</summary>${ledger(profile.ledger)}</details>${btn('logout', L('logout'), 'link')}`);
}
function wallet() {
  const pending = profile.orders.find(o => o.status === 'pending');
  const form = status.topup ? `<form data-form="order">
    <select name="usd" aria-label="USD">${status.packs.map(p => `<option value="${p}">$${p} USD → ${p * status.rate} JP</option>`).join('')}</select>
    <p class="subtle">${t('បង្កើតសំណើដើម្បីមើលព័ត៌មានផ្ទេរប្រាក់។ ម្ចាស់ Server នឹងពិនិត្យមុនបញ្ចូល JP។','Create an order to see payment instructions. The owner verifies each transfer before crediting JP.')}</p>
    ${submit(L('order'))}</form>` : `<p>${t('ការបញ្ចូលប្រាក់មិនទាន់បើកទេ។','Top-ups are currently closed.')}</p>`;
  show(L('wallet'), `<div class="wallet"><strong>${profile.user.jp} JP</strong></div>${pending ? `
    <p>$${pending.usd} USD → ${pending.jp} JP</p>
    <p>${esc(pending.payment)}</p><strong>${pending.code}</strong>
    <p class="subtle">${t('សូមសរសេរកូដខាងលើក្នុងកំណត់សម្គាល់ពេលផ្ទេរប្រាក់។ កុំផ្ទេរម្ដងទៀត បើអ្នកបានបង់រួច។','Use this code in the transfer memo. If you have already paid, wait for review.')}</p>${btn('wallet', L('refresh'))}` : form}
    <h3>${t('សំណើ','Orders')}</h3>${profile.orders.map(o => `<div class="list">${o.code} · $${o.usd}<strong>${L(o.status)}</strong></div>`).join('') || empty()}
    ${btn('profile',L('profile'),'link')}`);
}
function shop() {
  show(L('robe') + ' · ' + profile.user.jp + ' JP', `<p>${t('ទិញមួយដង អាចប្ដូរពាក់បានគ្រប់ពេល។','Buy once and switch robes any time.')}</p><div class="row">${
    Object.entries(profile.prices).map(([key, price]) => btn('buy', icon('robe') + L(key) +
      '<small>' + (key === profile.user.skin ? L('equipped') : profile.skins.includes(key) ? L('equip') : price + ' JP') + '</small>', 'slot ' + key, key)).join('')
  }</div>${btn('wallet',L('wallet'),'link')}`, true);
}
async function leaders() {
  const list = await api('leaders');
  show(L('leaders'), list.map((a,i) => `<div class="list"><span>${i+1}. ${esc(a.name)}</span> Lv. ${lvl(a.xp)} <strong>${a.xp} XP</strong></div>`).join('') || empty());
}
function help() {
  show(L('help'), `<p>${t('ចូលលេងជាមួយមិត្តភក្តិនៅ Jade Summit។ ប្រយុទ្ធជាមួយបិសាចដើម្បីបាន XP និងឡើងកម្រិត។ រាល់ ៣ វគ្គ មានមេបិសាចមួយ។','Join other players at Jade Summit. Defeat spirits to earn XP and level up. A guardian attacks every third wave.')}</p>
    <h3>${L('controls')}</h3>
    <div class="list"><kbd>W A S D / ↑ ↓ ← →</kbd> ${t('ផ្លាស់ទី','Move')}</div>
    <div class="list"><kbd>Space</kbd> ${t('វាយដោយដាវ ចុចឱ្យជាប់','Hold to slash nearby spirits')}</div>
    <div class="list"><kbd>Q</kbd> ${t('ព្យុះដាវ','Blade storm')}</div>
    <div class="list"><kbd>Shift</kbd> ${t('គេចពីរង្វង់ក្រហម','Dash out of red circles')}</div>
    <p class="subtle">${t('ប្រើ Browser លើ Windows ឬ macOS។ អេក្រង់ប៉ះ អាចអូសដើម្បីផ្លាស់ទី។','Play in your browser on Windows or macOS. On touchscreens, drag to move.')}</p>${btn('play',L('play'),'primary')}`);
}
async function management() {
  admin = await api('admin?name=' + encodeURIComponent(search));
  const s = admin.settings;
  const pending = admin.orders.filter(o => o.status === 'pending');
  show(L('admin'), `<div class="row"><strong>${admin.totals.accounts} ${L('profile')} · ${admin.totals.jp} JP · $${admin.paid} USD</strong>${btn('admin', L('refresh'))}</div>
    <details><summary>${L('settings')} · Server</summary>
      <form data-form="config">
      ${checkbox('registration',L('register'),s.registration)}
      ${checkbox('maintenance', L('maintenance'),s.maintenance)}
      ${input('notice',L('notice'),s.notice,'maxlength="240"')}
      ${input('rate','JP / 1 USD',s.rate,'type="number" required min="1" max="10000"')}
      ${input('payment',t('ព័ត៌មានទទួលប្រាក់ (ទុកទទេដើម្បីបិទ)','Transfer instructions (leave empty to close top-ups)'),s.payment,'maxlength="180"')}
      ${submit(L('save'))}</form>
    </details>
    <h3>${L('pending')} · ${pending.length}</h3>
    ${pending.map(o => `<div class="list"><span>${esc(o.name)} · $${o.usd} → ${o.jp} JP<small>${o.code} · ${fmt(o.created)}</small></span>${btn('review', L('review'),'ghost',o.code)}</div>`).join('') || empty()}
    <h3>${L('profile')}</h3>
    <form data-form="search" class="row">${input('name',L('username'),search,'maxlength="20"')}<button class="ghost">${L('search')}</button></form>
    ${admin.players.map(p => `<div class="list"><span>${esc(p.name)} · ${p.jp} JP<small>Lv. ${lvl(p.xp)} · ${p.role}</small></span>
    <div class="row">${btn('adjust',L('adjust'),'ghost',p.id)}${p.role === 'player' ? btn('block', L(p.disabled ? 'enable' : 'disable'),'ghost',p.id) : ''}</div></div>`).join('') || empty()}
    ${search ? ledger(admin.ledger) : ''}
    <details><summary>${t('ប្រតិបត្តិការចុងក្រោយ','Recent reviews')}</summary>
    ${admin.orders.filter(o => o.status !== 'pending').map(o => `<div class="list">${esc(o.name)} · ${o.code} · $${o.usd} · ${esc(o.reference || '—')} · ${L(o.status)}</div>`).join('') || empty()}</details>
    <details><summary>${t('កំណត់ហេតុម្ចាស់ Server','Owner activity')}</summary>
    ${admin.audit.map(a => `<div class="list">${esc(a.action)} · ${esc(a.subject)}<small>${fmt(a.created)}</small></div>`).join('')}</details>`, true);
}
function review(code) {
  selected = admin.orders.find(o => o.code === code);
  show(L('review'), `<strong>${esc(selected.name)} · ${code}</strong>
    <p>$${selected.usd} USD → ${selected.jp} JP<br>${esc(selected.payment)}</p>
    <form data-form="approve">
      ${input('reference',t('លេខប្រតិបត្តិការធនាគារ','Bank transaction reference'),'','required maxlength="64" minlength="6"')}
      ${input('usd',t('ចំនួនទទួលបាន (USD)','Received amount (USD)'),'','type="number" required min="1"')}
      ${checkbox('confirmed',t('បានផ្ទៀងផ្ទាត់លេខសំណើ និងប្រាក់ចូលគណនីធនាគារ','I verified the memo and deposit in the bank account.'))}
      ${submit(L('approve'))}
    </form>${btn('reject',L('reject'),'link')}${btn('admin',L('admin'),'link')}`);
}

async function verifyFiles() {
  show(L('repair'), '<p>…</p>');
  const manifest = await (await fetch('/manifest.json', { cache: 'reload' })).json();
  if (manifest.version !== version) return show(L('reload'), btn('reload'));
  for (const [path, hash] of Object.entries(manifest.files)) {
    if (!/^\/[a-z0-9.-]+$/.test(path)) throw new Error('update');
    const bytes = await (await fetch(path, { cache: 'reload' })).arrayBuffer();
    const check = await crypto.subtle.digest('SHA-256', bytes);
    const hex = Array.from(new Uint8Array(check), x => x.toString(16).padStart(2,'0')).join('');
    if (hex !== hash) return show(L('repair'), '<p>' + esc(path) + ' · ' + errorText('update') + '</p>' + btn('reload'));
  }
  if (dialog.open) show(L('repair'), `<p>✓ ${Object.keys(manifest.files).length} / ${Object.keys(manifest.files).length} · ${esc(version)}</p>${btn('reload',L('refresh'))}`);
}
async function exitGame(error) {
  if (!playing) return;
  playing = false;
  stopArena();
  $('#arena').hidden = true;
  $('#home').hidden = false;
  try { await api('leave', {}); await refresh(); }
  catch (err) { failure(err); return; }
  if (error) failure(error);
}
async function act(name, val) {
  if (['play','profile','wallet','shop','admin'].includes(name) && !profile) {
    pendingAction = name;
    return auth('login');
  }
  switch (name) {
    case 'lang': switchLanguage(); render(); break;
    case 'home': location.assign('/'); break;
    case 'login': case 'register': auth(name); break;
    case 'notice': show(L('notice'), '<p>' + esc(status?.notice || defaultNews()) + '</p>'); break;
    case 'help': help(); break;
    case 'leaders': await leaders(); break;
    case 'profile': await refresh(); account(); break;
    case 'wallet': await refresh(); wallet(); break;
    case 'shop': await refresh(); shop(); break;
    case 'buy':
      if (!profile.skins.includes(val) && !confirm(L(val) + ' · ' + profile.prices[val] + ' JP?')) return;
      profile = await api('shop', { skin: val }); shop(); render(); break;
    case 'logout':
      await api('logout', {}); profile = admin = selected = null; search = ''; dialog.close(); render(); break;
    case 'settings':
      show(L('settings'), `<form data-form="settings">${checkbox('simple', t('ក្រាហ្វិកស្រាល','Reduced effects'), graphics === 'simple')}${submit(L('save'))}</form>${btn('repair', L('repair'),'link')}`);
      break;
    case 'repair': await verifyFiles(); break;
    case 'reload': location.reload(); break;
    case 'admin': await management(); break;
    case 'review': review(val); break;
    case 'reject':
      if (confirm(L('reject') + ' ' + selected.code + '?')) {
        await api('admin/review', { code: selected.code, status: 'rejected' });
        await management();
      }
      break;
    case 'adjust':
      selected = admin.players.find(p => p.id === +val);
      show(L('adjust') + ' · ' + esc(selected.name), `<form data-form="adjust">
        <input type="hidden" name="key" value="${crypto.randomUUID()}">
        ${input('delta','JP (+ / −)','','type="number" min="-1000000" max="1000000" required')}
        ${input('reason',t('មូលហេតុ','Reason'),'','minlength="3" maxlength="100" required')}
        ${submit(L('save'))}</form>${btn('admin', L('admin'),'link')}`);
      break;
    case 'block': {
      const p = admin.players.find(p => p.id === +val);
      if (!confirm(L(p.disabled ? 'enable' : 'disable') + ' ' + p.name + '?')) break;
      await api('admin/disable', { name: p.name, id: p.id, disabled: !p.disabled });
      await management();
      break;
    }
    case 'play': {
      const snapshot = await api('join', { version });
      dialog.close();
      playing = true;
      $('#home').hidden = true;
      $('#arena').hidden = false;
      startArena(snapshot, profile.user.id, graphics, api, exitGame);
      break;
    }
    case 'exit': await exitGame(); break;
  }
}
async function submitForm(name, data) {
  switch (name) {
    case 'login': case 'register': {
      await api(name, data);
      await refresh();
      const next = pendingAction;
      pendingAction = '';
      dialog.close();
      if (next) await act(next);
      break;
    }
    case 'settings':
      graphics = data.simple ? 'simple' : 'full';
      localStorage.setItem('graphics', graphics); dialog.close(); break;
    case 'order':
      profile = await api('order', { usd: +data.usd, rate: status.rate }); wallet(); break;
    case 'search': search = data.name.trim(); await management(); break;
    case 'config':
      await api('admin/settings', { ...data, registration: !!data.registration, maintenance: !!data.maintenance, rate: +data.rate });
      await refresh(); await management(); break;
    case 'approve':
      await api('admin/review', { ...data, code: selected.code, status: 'approved', confirmed: !!data.confirmed, usd: +data.usd });
      await management(); break;
    case 'adjust':
      if (!confirm(selected.name + ' · ' + data.delta + ' JP?')) return;
      await api('admin/adjust', { ...data, name: selected.name, id: selected.id, delta: +data.delta });
      await refresh(); await management(); break;
  }
}
let busy = false;
async function run(element, work) {
  if (busy) return;
  busy = true;
  element.disabled = true;
  $('#message').textContent = '';
  try { await work(); }
  catch (err) { failure(err); }
  finally { busy = false; element.disabled = false; }
}
dialog.addEventListener('close', () => { pendingAction = ''; });
document.addEventListener('click', e => {
  const el = e.target.closest('[data-act]');
  if (el) run(el, () => act(el.dataset.act, el.dataset.val));
});
panel.addEventListener('submit', e => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  run(e.submitter || e.target, () => submitForm(e.target.dataset.form, data));
});
render();
async function launch() {
  await refresh();
  const target = new URLSearchParams(location.search).get('open');
  if (!['play','admin','shop','wallet','profile','help'].includes(target)) return;
  history.replaceState(null, '', '/play');
  if (target === 'admin' && profile?.user.role !== 'owner') return;
  await act(target);
}
launch().catch(failure);
setInterval(async () => {
  if (playing || dialog.open || document.hidden || busy) return;
  try { status = await api('status'); version ??= status.version; }
  catch { status = null; }
  render();
}, 30000);
