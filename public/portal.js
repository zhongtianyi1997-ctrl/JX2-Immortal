import { km, t, label as L, errorText, switchLanguage } from './lang.js';

const $ = selector => document.querySelector(selector);
const escape = v => String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const level = xp => Math.min(50, 1 + Math.floor(Math.sqrt(xp / 40)));
const path = location.pathname;
const paths = {
  user: 'M17 8a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM3 22a9 8 0 0 1 18 0',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20M12 2q-9 10 0 20 9-10 0-20Z',
  sword: 'M3 3l5 1 12 16m-6-1 5-5m2-11-5 1-5 7m-2 2-5 7m1-6 5 5',
  news: 'M3 9h4l13-5v16L7 15H3zM7 9v6m2 1 2 5H7l-2-6',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
  eye: 'M2 12Q12 -3 22 12Q12 27 2 12ZM15 12a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z',
  crown: 'M3 6l5 5 4-7 4 7 5-5-2 11H5ZM5 20h14',
  diamond: 'M12 2 22 12 12 22 2 12zM12 7l5 5-5 5-5-5z'
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
const link = (href, content, cls = '') => `<a href="${href}" class="${cls}">${content}</a>`;
const play = '/play?open=play';
const campaign = () => t('ព្រឹត្តិការណ៍', 'Events');
const createName = () => t('បង្កើតគណនីហ្គេម','Create game account');
const playerCenter = () => t('គណនីហ្គេម','Player center');
const chant = () => t('កំពូលភ្នំត្បូង','Jade Summit');
let status, profile, ranks = [], sending = false;
const date = n => new Date(n).toLocaleDateString(km ? 'km-KH' : 'en-GB', {year:'numeric',month:'short',day:'numeric'});

async function request(endpoint, body) {
  const response = await fetch('/api/'+endpoint, {
    ...(body ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)} : {}),
    signal: AbortSignal.timeout(10000)
  }).catch(() => { throw Error('network'); });
  if (endpoint === 'me' && response.status === 401) return null;
  const data = await response.json();
  if (!response.ok) throw Error(data.error);
  return data;
}

function header() {
  document.documentElement.lang = km ? 'km' : 'en';
  $('#skip').textContent = t('រំលងទៅមាតិកា','Skip to content');
  $('#nav').innerHTML = link('/', L('home'), path === '/' ? 'selected' : '') +
    link('/#events',campaign()) + link('/#ranking',L('leaders')) + link('/#guide',L('help'));
  $('#actions').innerHTML = `<button class="language" id="language" type="button">${icon('globe')} ${km ? 'EN' : 'ខ្មែរ'}</button>` +
    (profile ? link('/account',icon('user')+escape(profile.user.name),'line user')
      : link('/login',L('login'),'nav-login') + link('/register',icon('user')+L('register'),'line signup'));
  $('#foot').innerHTML = `<span>© JX2 Immortal</span>${link('/play',t('ផ្ទាំងហ្គេម','Game lobby'))}
    ${link(profile ? '/account':'/login',playerCenter())}
    <span class="private">${icon('lock')} ${location.hostname === '127.0.0.1' ? t('សាកល្បងលើម៉ាស៊ីនផ្ទាល់','Local test') : 'Jade Summit'}</span>`;
  $('#language').onclick = () => {
    if (sending) return;
    const values = [...document.querySelectorAll('input')].map(input => input.value);
    switchLanguage();
    render();
    document.querySelectorAll('input').forEach((input,i) => { input.value=values[i] || ''; });
  };
}

function realm(online = true) {
  if (!online || !status) return errorText('network');
  const text = status.maintenance ? L('maintenance') : t('កំពុងដំណើរការ','Online');
  return `<span class="signal ${status.maintenance ? 'off':''}">${text}</span><span>Jade Summit</span>
    <span>${status.online} / ${status.capacity} ${L('online')}</span>`;
}
function ranking() {
  return ranks.length ? `<ol>${ranks.slice(0,5).map((p,i) =>
    `<li><strong>${i+1}</strong><span>${escape(p.name)}</span><small>Lv. ${level(p.xp)}</small><b>${p.xp} XP</b></li>`).join('')}</ol>` :
    `<div class="empty">${icon('crown')}<p>${t('កម្ចាត់បិសាចដំបូងដើម្បីចូលក្នុងតារាងចំណាត់ថ្នាក់។','Defeat your first spirit to appear on the leaderboard.')}</p></div>`;
}
function home() {
  const start = profile ? play : '/register';
  const news = status.notice || t('ចូលលេងនៅ Jade Summit ជាមួយមិត្តរួមក្រុមរហូតដល់ ១២ នាក់។','Join up to 12 players in the Jade Summit arena.');
  const shortTitle = profile ? L('play') : createName();
  return `<section class="sky welcome">
    <div class="wrap">
      <div class="intro">
        <h1 class="title" aria-label="JX2 Immortal">JX<span>2</span><small>Immortal</small></h1>
        <p class="tagline">${t('កាន់ដាវឡើង ការពារកំពូលភ្នំត្បូង','Draw your blade. Defend Jade Summit.')}</p>
        <div class="group hero-actions">
          ${link(start, icon(profile ? 'sword' : 'user')+shortTitle,'solid')}
          ${link(profile ? '/account' : '/login?next=play', profile ? playerCenter() : icon('sword')+L('play'),'line')}
        </div>
        <div class="realm">${realm()}</div>
      </div>
    </div>
  </section>
  <section class="bulletin"><div class="wrap"><b>${icon('news')} ${L('notice')}</b><p>${escape(news)}</p></div></section>
  <div class="wrap sections">
    <article id="events">
      <h2>${campaign()}</h2>
      <div class="boss">
        <div><span>${t('រៀងរាល់ ៣ វគ្គ','Every third wave')}</span>
        <h3>${t('អាណាព្យាបាលកំពូលភ្នំ','Guardian of the summit')}</h3>
        <p>${t('គេចពីរង្វង់ក្រហម ហើយកម្ចាត់មេបិសាចដើម្បីទទួលបាន ៦០ XP។','Dodge the red circle and land the final blow to earn 60 XP.')}</p>
        ${link(start,icon('sword')+L('play'),'event-link')}</div>
      </div>
    </article>
    <section id="ranking"><h2>${L('leaders')}</h2>${ranking()}</section>
  </div>
  <section id="guide" class="wrap guide">
    <img src="/court.webp" alt="Jade Summit" loading="lazy">
    <div><h2>${L('help')}</h2><p>${t('ចុះឈ្មោះមួយដង ហើយប្រើគណនីដដែលចូលលេងលើ Browser របស់ Windows ឬ Mac។','Register once and use the same game account to play in a browser on Windows or macOS.')}</p>
      <dl>${[['WASD',t('ផ្លាស់ទី','Move')],['Space',t('ចុចជាប់ដើម្បីវាយ','Hold to attack')],['Q',t('ព្យុះដាវ','Blade storm')],['Shift',t('គេច','Dash')]].map(([k,v]) => `<div><dt><kbd>${k}</kbd></dt><dd>${v}</dd></div>`).join('')}</dl>
    </div>
  </section>`;
}
function secret(name, title, autocomplete) {
  return `<label for="${name}">${title}</label><div class="secret">
      <input id="${name}" type="password" name="${name}" minlength="12" maxlength="128" autocomplete="${autocomplete}" required>
      <button type="button" data-toggle="${name}" aria-label="${t('បង្ហាញពាក្យសម្ងាត់','Show password')}" aria-pressed="false">${icon('eye')}</button></div>`;
}
function auth() {
  const create = path === '/register';
  const alternate = (create ? '/login' : '/register') + (nextPlay() ? '?next=play' : '');
  const heading = create ? createName() : L('login');
  const closed = create && !status.registration;
  return `<section class="sky sub"><div class="wrap"><div class="panel">
    <div class="wordmark">JX2 IMMORTAL</div>
    <h1>${heading}</h1>
    ${closed ? `<p>${errorText('closed')}</p>` : `<form id="auth" method="post" autocomplete="on">
      <label for="name">${L('username')}</label>
      <input id="name" name="name" autofocus required minlength="3" maxlength="20" autocapitalize="none" autocomplete="username" spellcheck="false" dir="ltr">
      ${create ? `<small>${t('ចាប់ផ្ដើមដោយអក្សរឡាតាំង។ ប្រើ A–Z, 0–9 ឬ _ ចំនួន ៣–២០ តួ។','Start with a letter. Use 3–20 letters, numbers or _.')}</small>` : ''}
      ${secret('password',L('password'),create ? 'new-password':'current-password')}
      ${create ? `<small>${t('យ៉ាងតិច ១២ តួ។ ប្រើពាក្យសម្ងាត់ថ្មីសម្រាប់ហ្គេមនេះ។','Use at least 12 characters and a password unique to this game.')}</small>` +
      secret('confirm',t('បញ្ជាក់ពាក្យសម្ងាត់','Confirm password'),'new-password') : ''}
      <p class="error" id="error" role="alert"></p>
      <button class="solid" type="submit">${heading}</button></form>`}
    <p class="alt">${create ? t('មានគណនីហើយ?','Already registered?') : t('មិនទាន់មានគណនី?','New player?')} ${link(alternate,create ? L('login') : L('register'))}</p>
    </div></div></section>`;
}
function account() {
  const {user,orders,ledger} = profile;
  const name = escape(user.name);
  const pending = orders.find(o => o.status === 'pending');
  return `<section class="sky sub"><div class="wrap"><div class="panel account">
    <div class="wordmark">${playerCenter()}</div><h1>${name}</h1>
    <div class="realm">${realm()}</div>
    <div class="stats"><span>Lv. ${level(user.xp)}<small>${user.xp} XP</small></span>
    <span>${user.kills}<small>${L('kills')}</small></span><span>${user.jp} JP<small>${t('សមតុល្យ','Balance')}</small></span></div>
    ${link(play, icon('sword') + L('play'),'solid')}
    <div class="group features">${link('/play?open=wallet', icon('diamond')+L('wallet'),'line')}
      ${link('/play?open=shop',L('shop'),'line')}${user.role === 'owner' ? link('/play?open=admin',L('admin'),'line') : ''}</div>
    ${pending ? `<p>${L('pending')} · ${escape(pending.code)} · ${pending.jp} JP</p>` : ''}
    <details><summary>${L('history')}</summary>${ledger.map(l => `<p class="entry">${escape(l.reason)} · ${date(l.created)}<b>${l.delta > 0 ? '+' : ''}${l.delta} JP</b></p>`).join('') || `<p>${L('empty')}</p>`}</details>
    <p class="error" id="error" role="alert"></p><button id="logout">${L('logout')}</button>
  </div></div></section>`;
}
const nextPlay = () => new URLSearchParams(location.search).get('next') === 'play';
async function authenticate(e) {
  e.preventDefault();
  if (sending) return;
  const form=e.currentTarget, fields=new FormData(form);
  const name=fields.get('name').trim(), password=fields.get('password');
  const create=path==='/register';
  const error=$('#error');
  error.textContent='';
  if (!/^[a-zA-Z][a-zA-Z0-9_]{2,19}$/.test(name)) {
    error.textContent=errorText('username');
    $('#name').focus(); return;
  }
  if (create && password!==fields.get('confirm')) {
    error.textContent=t('ពាក្យសម្ងាត់ទាំងពីរមិនដូចគ្នា។','Passwords do not match.');
    $('#confirm').focus(); return;
  }
  const button=form.querySelector('button[type=submit]');
  button.disabled=sending=true;
  try {
    await request(create ? 'register' : 'login',{name,password});
    form.reset();
    location.replace(nextPlay() ? play : '/account');
  } catch(err) {
    error.textContent=errorText(err.message);
    button.disabled=sending=false;
  }
}
function render() {
  header();
  $('#main').innerHTML = path==='/account' ? account() : ['/register','/login'].includes(path) ? auth() : home();
  if ($('#auth')) $('#auth').onsubmit=authenticate;
  for (const btn of document.querySelectorAll('[data-toggle]')) btn.onclick=()=>{
    const input=document.getElementById(btn.dataset.toggle);
    input.type=input.type==='text'?'password':'text';
    btn.setAttribute('aria-pressed',String(input.type==='text'));
    btn.setAttribute('aria-label',input.type==='text' ? t('លាក់ពាក្យសម្ងាត់','Hide password') : t('បង្ហាញពាក្យសម្ងាត់','Show password'));
  };
  if ($('#logout')) $('#logout').onclick=async()=>{
    try { await request('logout',{}); location.replace('/'); }
    catch(err) { $('#error').textContent=errorText(err.message); }
  };
  if (['#guide','#events','#ranking'].includes(location.hash)) document.getElementById(location.hash.slice(1))?.scrollIntoView();
}
async function boot() {
  [status,profile,ranks] = await Promise.all([request('status'),request('me'),
    ['/', '/portal.html'].includes(path) ? request('leaders') : []]);
  if (path==='/account' && !profile) return location.replace('/login');
  if (profile && ['/register','/login'].includes(path)) return location.replace(nextPlay() ? play : '/account');
  render();
}
window.addEventListener('pageshow', e=>{ if (e.persisted) location.reload(); });
boot().catch(()=>{
  $('#main').innerHTML=`<section class="sky sub"><div class="wrap"><div class="panel"><h1>JX2 Immortal</h1>
  <p>${errorText('network')}</p>${link(path,L('retry'),'line')}</div></div></section>`;
});
setInterval(async()=>{
  if (document.hidden || !$('.realm')) return;
  try {
    status=await request('status');
    if ($('#ranking')) {
      ranks=await request('leaders');
      $('#ranking').innerHTML=`<h2>${L('leaders')}</h2>${ranking()}`;
      if (status.notice) $('.bulletin p').textContent=status.notice;
    }
  } catch { $('.realm').innerHTML=realm(false); return; }
  $('.realm').innerHTML=realm();
},30000);
