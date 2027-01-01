import { label, t } from './lang.js';

const canvas = document.querySelector('#court');
const c = canvas.getContext('2d');
const floor = new Image();
floor.src = '/court.webp';
const colors = { ember:'#ff5738', jade:'#37eabe', frost:'#66c6ff', sun:'#ffbb38' };
const gold = '#ffdc91', white = '#fff5de', ink = '#0b1825';
const tau = Math.PI * 2;
let active;
const shapes = new Map();
function path(d, fill, stroke, line = 1) {
  if (!shapes.has(d)) shapes.set(d, new Path2D(d));
  const p = shapes.get(d);
  if (fill) { c.fillStyle = fill; c.fill(p); }
  if (stroke) { c.lineWidth = line; c.strokeStyle = stroke; c.stroke(p); }
}
function oval(x, y, rx, ry, fill, stroke, thickness = 1) {
  c.beginPath();
  c.ellipse(x,y,rx,ry,0,0,tau);
  if (fill) { c.fillStyle = fill; c.fill(); }
  if (stroke) { c.strokeStyle = stroke; c.lineWidth = thickness; c.stroke(); }
}
function text(str, x, y, size = 15, color = white, align = 'center') {
  c.font = '600 ' + size + 'px system-ui, "Khmer Sangam MN", "Leelawadee UI", sans-serif';
  c.textAlign = align;
  c.lineWidth = 3;
  c.strokeStyle = '#04151fc2';
  c.strokeText(str, x, y);
  c.fillStyle = color;
  c.fillText(str, x, y);
}
function bar(x, y, width, height, percent, color) {
  c.fillStyle = '#061118d9';
  c.fillRect(x - 1, y - 1, width + 2, height + 2);
  c.fillStyle = color;
  c.fillRect(x, y, width * Math.min(1, percent), height);
}
function sword() {
  path('M-8 -2H5L48 -4L60 0L48 4L5 2H-8Z', '#cdfaff', ink);
  path('M5 0L58 0L48 4L5 2Z', '#67a8be');
  path('M-11 -2H4V2H-11ZM6 -9L8 0L6 9L2 6V-6Z', gold, '#7b4625');
  path('M8 -2L48 -3L57 0', null, white, 1.5);
}
function hero(p, me, time, moving, simple) {
  const hue = colors[p.skin], bob = Math.sin(time * .006 + p.id);
  if (!p.hp) {
    oval(0,0,24,12,'#06131cc2',gold);
    text(Math.ceil(p.revive / 20),0,5,17);
    return;
  }
  oval(0,0,29,10,'#07142185',me ? '#ffe0a2' : '#5de8e2',1.7);
  if (p.guard) oval(0,-23,36,43,'#b6fcff25','#89ffefb0',2);
  c.save();
  c.scale(p.face, 1);
  const step = moving ? Math.sin(time * .018) : 0;
  for (const i of [-1,1]) {
    c.save();
    c.translate(i * (8 + step * 5), -3 - Math.max(0,step * i * 4));
    path('M-4 -18L4 -18L4 -3L9 0L9 3H-5Z',ink,'#997346');
    c.restore();
  }
  c.translate(moving ? 3 : 0, -Math.abs(step) * 3 + bob);
  // Trailing silk and hair follow the torso.
  c.save();
  c.translate(-6,-47);
  c.rotate(bob * .1 + step * .15);
  path('M0 -9Q-19 -25 -29 -6T-48 3Q-37 15 -20 1T-3 0Z', '#111821','#5f5052');
  path('M2 8Q-12 3 -29 14T-56 9Q-41 30 -28 23T3 14Z',hue,'#963a2d');
  path('M-2 8Q-17 3 -30 14T-53 11',null,gold);
  c.restore();
  path('M-11 -36L8 -36L11 -23L23 -8L7 -10L4 -4L-8 -7L-28 -4L-13 -23Z','#142e41',gold);
  path('M-9 -34L1 -27L-6 -10L-21 -7Z',hue);
  path('M-10 -41L10 -39L5 -22H-9Z','#224360',ink);
  path('M-9 -39L6 -24M9 -38L-5 -24M-11 -22H7', null,gold,2);
  path('M-14 -40L-3 -44L1 -32L-13 -29L-21 -33Z','#354053',gold);
  path('M-17 -35L-7 -36L-5 -41',null,gold);
  path('M-8 -47L-7 -58L9 -56L13 -50L9 -40L2 -38Z','#f8c89b',ink);
  oval(-6,-63,7,6,ink,'#967041');
  path('M-9 -59Q6 -72 14 -54L10 -55L9 -49L6 -54L0 -47L-4 -37L-6 -47L-12 -34Q-16 -52 -9 -59Z','#0c1721','#766453');
  path('M-12 -61L0 -64M-9 -56L-2 -60',null,gold,2);
  path('M6 -49L11 -48',null,ink,2);
  path('M-10 -44L11 -41L9 -36L-9 -37Z',hue);
  c.save();
  c.translate(10,-29);
  c.rotate(p.slash ? -1.2 + (8 - p.slash) * .37 : .64 + bob * .05);
  path('M-12 -7L6 -5L11 1L7 5L-8 5Z','#214255',gold);
  c.translate(11,0);
  sword();
  c.restore();
  c.restore();
  if (p.hit) oval(0,-29,21,30,'#ff856474');
  if (p.slash >= 4) {
    c.save();
    c.translate(0,-14);
    c.rotate(p.strike + (6 - p.slash) * .32);
    if (!simple) { c.shadowColor = hue; c.shadowBlur = 16; }
    path('M-13 -82C105 -91 136 38 3 86C110 27 85 -69 -13 -82Z','#b6f7ffe0',white,2);
    c.restore();
  }
  if (p.burst > 82) {
    const r = (96 - p.burst) / 13 * 210;
    oval(0,0,r,r,hue + '21',hue,3);
    oval(0,0,r*.9,r*.9,null,white);
    if (!simple) for (let i=0;i<12;i++) {
      c.save();
      c.rotate(i * tau/12 + r*.008);
      c.translate(r - 21,0); c.scale(.55,.55); sword(); c.restore();
    }
  }
  text(p.name,0,-84,15,me ? gold : white);
  bar(-29,-77,58,4,p.hp/p.max,'#63e9b6');
}
function spirit(e, time) {
  const pulse = Math.sin(time * .005 + e.id);
  const flame = e.boss ? '#ff9947' : '#d473f5';
  const dark = e.boss ? '#772b28' : '#432f60';
  oval(0,0,22,7,'#0e081780');
  c.save();
  c.scale(e.face,1);
  if (e.boss) c.scale(1.7,1.7);
  c.translate(0, -20 + pulse * 3);
  c.save();
  c.rotate(pulse * .2);
  path('M-9 7Q-43 19 -36 -16Q-23 -5 -27 -28Q-4 -13 -9 7Z',dark,flame);
  path('M-9 4Q-28 6 -29 -8Q-22 -2 -24 -18Q-12 -9 -9 4Z',flame);
  c.restore();
  path('M-22 0Q-23 -17 1 -14L12 -5L18 10L3 6L6 15L-5 8L-19 12Z',e.hit ? white : dark, ink,2);
  for (const side of [-1,1]) {
    c.save(); c.translate(6,-4); c.scale(side,1);
    path('M-1 -5L14 -27L14 -10L21 -8L12 2L9 7L0 13Z',e.hit ? white : '#ebe0ca',ink);
    path('M8 -9L12 -19L11 -9ZM1 -4L12 -8L6 1L1 0Z',dark);
    path('M3 -3L10 -6L6 -1Z',flame);
    if (e.boss) path('M6 -10L6 -24L13 -36L11 -23L20 -26L10 -18Z',gold,ink);
    c.restore();
  }
  path('M3 2H9L6 5ZM6 -17L9 -12L6 -7L3 -12Z',flame, dark);
  c.restore();
  const w = e.boss ? 84 : 39;
  bar(-w/2,e.boss ? -103 : -57,w,5,e.hp/e.max,'#ff7752');
}
function draw(s, id, time, last, simple) {
  const me = s.players.find(p => p.id === id);
  if (!me) return;
  c.fillStyle = '#26454c';
  c.fillRect(0,0,1280,720);
  if (floor.naturalWidth) c.drawImage(floor,0,0,1280,720);
  const entries = [...s.players, ...s.enemies].sort((a,b) => a.y-b.y);
  const present = new Set();
  for (const e of s.enemies) {
    if (e.wind) {
      oval(e.x,e.y,e.radius,e.radius,'#b5112040','#ff795b',2);
      const r = e.radius * (1 - e.wind / (e.boss ? 20 : 12));
      oval(e.x,e.y,r,r,'#ff533a65');
    } else if (e.attack > 21) oval(e.x,e.y,e.radius,e.radius,'#ffb36461',white,2);
  }
  for (const entity of entries) {
    const key = (entity.name ? 'p' : 'e') + entity.id;
    present.add(key);
    const pos = last.get(key) || { x: entity.x, y: entity.y };
    const moving = Math.hypot(pos.x-entity.x,pos.y-entity.y) > 1;
    pos.x += (entity.x - pos.x)*.36;
    pos.y += (entity.y - pos.y)*.36;
    last.set(key,pos);
    c.save();
    c.translate(pos.x,pos.y);
    if (entity.name) hero(entity, entity.id === id, time, moving, simple);
    else spirit(entity, time);
    c.restore();
  }
  for (const key of last.keys()) if (!present.has(key)) last.delete(key);
  if (!simple) for (let i=0;i<52;i++) {
    const x = (i*323 + time*.022)%1280;
    const y = (i*71 + time*.031 + 26*Math.sin(i + time*.001))%720;
    oval(x,y,1.8,1.1,i%3 ? '#ffcc7699' : '#f67645');
  }
  c.fillStyle = '#06141dda';
  c.fillRect(18,18,252,76);
  c.fillRect(506,18,268,51);
  c.strokeStyle = '#d1ad6b99'; c.lineWidth = 1;
  c.strokeRect(18,18,252,76);
  c.strokeRect(506,18,268,51);
  text(me.name,32,42,16,gold,'left');
  text('Lv. ' + Math.min(50,1+Math.floor(Math.sqrt(me.xp/40))),253,42,16,white,'right');
  bar(33,52,218,8,me.hp/me.max,'#55dab4');
  text(me.hp + '/' + me.max + ' HP   ·   ' + me.xp + ' XP',33,82,14,white,'left');
  text(label('wave') + ' ' + s.wave + '   ·   ' + s.enemies.length + ' ' + t('បិសាច','spirits'),640,51,19,gold);
  if (s.next) text(t('វគ្គបន្ទាប់','Next wave') + ' · ' + Math.ceil(s.next/20),640,193,30,gold);
  for (const [key, cooldown, x] of [['Space',me.slash,532],['Q',me.burst,640],['Shift',me.dash,748]]) {
    oval(x,660,34,34,'#07141ce3',cooldown ? '#8ca2a1' : gold,2);
    text(key, x, cooldown ? 657 : 665, 15, cooldown ? '#afc7cb' : gold);
    if (cooldown) text((cooldown/20).toFixed(1),x,676,13);
  }
}

export function stopArena() {
  if (!active) return;
  active.controller.abort();
  clearTimeout(active.timer);
  cancelAnimationFrame(active.frame);
  active = null;
}

export function startArena(snapshot, id, graphics, api, leave) {
  stopArena();
  const controller = new AbortController();
  const options = { signal: controller.signal };
  const session = { controller };
  active = session;
  const keys = new Set(), taps = new Set(), positions = new Map();
  let touch, dx = 0, dy = 0;
  const press = code => { keys.add(code); taps.add(code); };
  window.addEventListener('keydown', e => {
    if (e.code === 'Escape') { leave(); return; }
    if (e.code === 'Space' || e.code.startsWith('Arrow')) e.preventDefault();
    if (!e.repeat) press(e.code);
  }, options);
  window.addEventListener('keyup', e => keys.delete(e.code), options);
  window.addEventListener('blur', () => { keys.clear(); taps.clear(); dx = dy = 0; }, options);
  canvas.addEventListener('pointerdown', e => {
    canvas.setPointerCapture(e.pointerId);
    touch = e;
  }, options);
  canvas.addEventListener('pointermove', e => {
    if (touch?.pointerId !== e.pointerId) return;
    const sign = x => Math.abs(x) > 9 ? Math.sign(x) : 0;
    dx = sign(e.clientX-touch.clientX); dy = sign(e.clientY-touch.clientY);
  }, options);
  canvas.addEventListener('lostpointercapture', () => { touch = null; dx = dy = 0; }, options);
  for (const el of document.querySelectorAll('[data-key]')) {
    el.addEventListener('pointerdown', e => { el.setPointerCapture(e.pointerId); press(el.dataset.key); }, options);
    el.addEventListener('lostpointercapture', () => keys.delete(el.dataset.key), options);
  }
  const held = (...codes) => codes.some(code => keys.has(code) || taps.has(code));
  async function poll() {
    const input = {
      x: dx || +held('KeyD','ArrowRight') - held('KeyA','ArrowLeft'),
      y: dy || +held('KeyS','ArrowDown') - held('KeyW','ArrowUp'),
      slash: held('Space'), burst: held('KeyQ'), dash: held('ShiftLeft','ShiftRight')
    };
    taps.clear();
    const start = performance.now();
    try {
      snapshot = await api('play', input);
      if (active === session) session.timer = setTimeout(poll, Math.max(0, 65 - (performance.now() - start)));
    } catch (err) { if (active === session) leave(err); }
  }
  function frame(time) {
    draw(snapshot,id,time,positions,graphics === 'simple');
    session.frame = requestAnimationFrame(frame);
  }
  frame(performance.now());
  poll();
}
