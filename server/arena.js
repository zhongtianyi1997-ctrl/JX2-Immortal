// The server owns the clock, combat, progression and spawn state. Clients send intent only.
import { check } from './store.js';

export const level = xp => Math.min(50, 1 + Math.floor(Math.sqrt(xp / 40)));
export const prices = { ember: 0, jade: 100, frost: 200, sun: 500 };
export const capacity = 12;
const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const near = (xs, pos) => xs.reduce((a, b) => !a || distance(a, pos) > distance(b, pos) ? b : a, null);
function move(o, dx, dy) {
  o.x = clamp(o.x + dx, 80, 1200);
  o.y = clamp(o.y + dy, 165, 634);
}

export class Arena {
  players = new Map();
  enemies = [];
  tick = 0;
  wave = 0;
  next = 0;
  serial = 0;

  saves = new Map();
  constructor(store) { this.store = store; }

  save(p) {
    if (!this.store.hosted) {
      this.store.run('UPDATE accounts SET xp=?, kills=? WHERE id=?',p.xp,p.kills,p.id);
      return;
    }
    // One live arena. Absolute progress makes a retry after a lost reply safe.
    this.saves.set(p.id,{xp:p.xp,kills:p.kills});
    if (!this.writing) this.flush();
  }

  async flush() {
    if (!this.store.hosted) return;
    if (this.writing) return this.writing;
    this.writing = (async()=>{
      while (this.saves.size) {
        const [id,value] = this.saves.entries().next().value;
        try {
          await this.store.run('UPDATE accounts SET xp=greatest(xp,?),kills=greatest(kills,?) WHERE id=?',
            value.xp,value.kills,id);
          if (this.saves.get(id)===value) this.saves.delete(id);
        } catch (err) {
          console.error('Could not persist arena progress, retrying',err.code);
          break;
        }
      }
    })();
    try { await this.writing; }
    finally { this.writing = null; }
  }

  join(account) {
    if (this.players.has(account.id)) return;
    check(this.players.size < capacity, 'full', 409);
    const max = 100 + 5 * level(account.xp);
    this.players.set(account.id, {
      id: account.id, name: account.name, xp: account.xp, skin: account.skin,
      x: 600 + Math.random() * 80, y: 390, face: 1, hp: max, max, kills: account.kills,
      slash: 0, burst: 0, dash: 0, guard: 24, revive: 0, seen: this.tick,
      input: { x: 0, y: 0 }, hit: 0, strike: 0
    });
  }

  leave(id) {
    this.players.delete(id);
    if (!this.players.size) {
      this.enemies = [];
      this.wave = this.next = 0;
    }
  }

  input(account, keys) {
    const p = this.players.get(account.id);
    check(p, 'left', 409);
    check([-1, 0, 1].includes(keys.x) && [-1, 0, 1].includes(keys.y));
    p.input = { x: keys.x, y: keys.y, slash: keys.slash === true,
      dash: keys.dash === true, burst: keys.burst === true };
    p.seen = this.tick;
    p.skin = account.skin;
    return this.snapshot();
  }

  snapshot() {
    const round = o => ({ ...o, x: Math.round(o.x), y: Math.round(o.y) });
    return { tick: this.tick, wave: this.wave, next: this.next, enemies: this.enemies.map(round),
      players: [...this.players.values()].map(({ input, seen, ...p }) => round(p)) };
  }

  spawn() {
    this.wave++;
    const count = Math.min(18, 2 + this.players.size + Math.floor(this.wave / 2));
    for (let i = 0; i < count; i++) {
      const boss = i === 0 && this.wave % 3 === 0;
      const max = (42 + this.wave * 7) * (boss ? 5 : 1);
      const angle = 2 * Math.PI * i / count + this.wave;
      this.enemies.push({ id: ++this.serial, boss, max, hp: max, face: 1, hit: 0,
        x: 640 + Math.cos(angle) * 535, y: 395 + Math.sin(angle) * 218,
        attack: 0, wind: 0, radius: boss ? 133 : 67 });
    }
    for (const p of this.players.values()) if (p.hp) p.hp = Math.min(p.max, p.hp + 30);
  }

  attack(p, burst) {
    const target = near(this.enemies, p);
    if (target) {
      p.face = Math.sign(target.x - p.x) || 1;
      p.strike = Math.atan2(target.y - p.y, target.x - p.x);
    }
    if (burst) p.burst = 95;
    else p.slash = 8;
    for (const e of this.enemies) {
      if (distance(e, p) > (burst ? 210 : 100)) continue;
      e.hp = Math.max(0, e.hp - (burst ? 54 : 21) - level(p.xp) * 3);
      e.hit = 4;
      if (!e.hp) {
        const reward = e.boss ? 60 : 10;
        p.kills++;
        p.xp += reward;
        this.save(p);
        p.max = 100 + 5 * level(p.xp);
        p.hp = Math.min(p.max, p.hp + 6);
      }
    }
    this.enemies = this.enemies.filter(e => e.hp > 0);
    if (!this.enemies.length && !this.next) this.next = 60;
  }

  stepPlayer(p) {
    for (const k of ['slash','dash','burst','guard','hit','revive']) if (p[k]) p[k]--;
    if (p.revive) return;
    if (!p.hp) Object.assign(p, { hp: p.max, x: 640, y: 390, guard: 40 });
    if (this.tick - p.seen > 6) return;
    const { x, y, dash, burst, slash } = p.input;
    if (x) p.face = x;
    const jump = dash && !p.dash;
    if (jump) {
      p.guard = 9;
      p.dash = 36;
    }
    const speed = (jump ? 148 : 11) / (Math.hypot(x, y) || 1);
    move(p, speed * (jump && !x && !y ? p.face : x), speed * y);
    if (burst && !p.burst) this.attack(p, true);
    else if (slash && !p.slash) this.attack(p, false);
  }

  stepEnemy(e, alive) {
    if (e.hit) e.hit--;
    if (e.attack) e.attack--;
    if (e.wind) {
      if (--e.wind) return;
      e.attack = 25;
      for (const p of alive) {
        if (p.guard || !p.hp || distance(p, e) > e.radius) continue;
        p.hp = Math.max(0, p.hp - (e.boss ? 32 : 11));
        p.hit = 5;
        if (!p.hp) p.revive = 65;
      }
      return;
    }
    const p = near(alive, e);
    if (!p) return;
    const d = distance(p, e);
    e.face = Math.sign(p.x - e.x) || 1;
    if (d < e.radius * .8 && !e.attack) {
      e.wind = e.boss ? 20 : 12;
    } else if (d > 42) {
      const speed = Math.min(d - 42, 3.4 + Math.min(3, this.wave * .23));
      move(e, (p.x - e.x) * speed / d, (p.y - e.y) * speed / d);
    }
    for (const other of this.enemies) {
      const gap = distance(e, other);
      if (gap > 0 && gap < 48) move(e, (e.x - other.x) / gap, (e.y - other.y) / gap);
    }
  }

  step() {
    if (this.saves.size && !this.writing && Date.now() >= (this.retry || 0)) {
      this.retry = Date.now() + 3000;
      this.flush();
    }
    if (!this.players.size) return;
    this.tick++;
    for (const p of this.players.values()) if (this.tick - p.seen > 200) this.leave(p.id);
    if (!this.players.size) return;
    if (!this.wave || (this.next && !--this.next)) this.spawn();
    for (const p of this.players.values()) this.stepPlayer(p);
    const alive = [...this.players.values()].filter(p => p.hp);
    for (const e of this.enemies) this.stepEnemy(e, alive);
  }
}
