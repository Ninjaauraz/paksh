/* What may be counted, and what the totals mean (UX-005). The same file runs in the collector, in the private desk and in the tests.
   Rules: no row describes a reader. Nothing is accepted that is not on the lists below. A combination of a visit's facts is split into
   separate totals before it is stored. All days are India days (UTC+5:30), worked out the same way in the browser. */
export const DAY = 864e5, IST = 198e5;
export const dayNum = t => Math.floor((t + IST) / DAY), iso = d => new Date(d * DAY).toISOString().slice(0, 10), fromIso = s => { const t = Date.parse(s + 'T00:00:00Z'); return Number.isFinite(t) ? t / DAY : NaN; };
export const monday = d => d - ((d + 3) % 7 + 7) % 7;
export const SOURCES = ['instagram', 'whatsapp', 'telegram', 'reddit', 'google', 'search-other', 'ai', 'campaign', 'college', 'newsletter', 'other', 'direct'];
const int = (a, b) => v => Number.isInteger(v) && v >= a && v <= b, of = (...L) => v => L.includes(v), slug = n => v => typeof v === 'string' && v.length <= n && /^[a-z0-9][a-z0-9-]*$/.test(v), flag = of(0, 1);
const GAP = v => v === 'new' || v === '30+' || /^([1-9]|[12]\d|30)$/.test(v), AGE = v => v === '90+' || /^(\d|[1-8]\d|90)$/.test(v), G = of('adaptive', 'stable');
/* name: { field: [check, must it be there] } */
export const EVENTS = {
  day: { age: [AGE, 1], gap: [GAP, 1], nth: [int(1, 7), 1], source: [of(...SOURCES), 1], camp: [slug(30)], app: [of('new', 'ret')], design: [of('wall', 'focus'), 1], pref: [of('default', 'chose', 'kept'), 1], lang: [of('en', 'hi'), 1], g: [G] },
  visit: { opened: [int(0, 20), 1], finished: [int(0, 20), 1], sec: [v => int(0, 3600)(v) && v % 15 === 0, 1], design: [of('wall', 'focus'), 1], chose: [flag, 1], lang: [of('en', 'hi'), 1], switched: [flag], view: [flag], home: [flag], second: [flag], compare: [flag], gaps: [flag], line: [flag], changed: [int(0, 12)], seen: [int(0, 200)], exposed: [int(0, 200)], source: [of(...SOURCES), 1], search: [flag], back: [int(0, 20)], err: [flag], g: [G] },
  story: { id: [int(1, 1e9), 1], sec: [slug(40)], lang: [of('en', 'hi'), 1], what: [v => Array.isArray(v) && v.length > 0 && v.length <= 10 && new Set(v).size === v.length && v.every(of('view', 'finish', 'press', 'sent', 'copy', 'card', 'save', 'compare', 'source', 'related', 'early')), 1] },
  pub: { p: [slug(60), 1] },
  search: { found: [flag, 1], opened: [flag, 1], kind: [of('number', 'link', 'words'), 1] },
  install: { what: [of('invited', 'pressed', 'refused', 'accepted', 'installed', 'launch'), 1], platform: [of('android', 'android-other', 'iphone', 'ipad', 'ios-other', 'mac', 'chrome', 'edge', 'other')], again: [flag] },
  saved: { what: [of('open', 'remove', 'clear'), 1] }, tour: { what: [of('start', 'finish', 'skip'), 1] },
  active3: { age: [int(0, 6), 1] },
  fail: { what: [of('script', 'refresh', 'card', 'link', 'search', 'gone', 'number'), 1], page: [of('home', 'story', 'search', 'other'), 1] },
  refresh: { ok: [flag, 1] },
  perf: { m: [of('lcp', 'inp', 'cls'), 1], b: [int(0, 60), 1] },                     /* steps of 250 ms, 50 ms and 0.01 */
  beat: {},
};
export const KEEP = { day: 400, story: 120, pub: 200, beat: 1, seen: 3 };            /* days. Everything else: as day */
export const LIMITS = { body: 1200, back: 3, perDay: 60000, buckets: 6000 };
/* one message: { v:1, n: a number made for this message only, q: 0.., d: day, e: name, f: fields }. Returns { rows, hold } or { bad } */
export function take(m, now = Date.now()) {
  if (!m || typeof m !== 'object' || m.v !== 1 || !/^[a-f0-9]{24}$/.test(m.n) || !int(0, 999)(m.q)) return { bad: 'shape' };
  const D = dayNum(now), S = Object.hasOwn(EVENTS, m.e) && EVENTS[m.e], f = m.f || {}; if (!S || typeof f !== 'object' || Array.isArray(f)) return { bad: 'name' };
  if (!int(D - LIMITS.back, D)(m.d)) return { bad: 'day' };
  for (const k of Object.keys(f)) if (!Object.hasOwn(S, k) || !S[k][0](f[k])) return { bad: 'field ' + String(k).slice(0, 20).replace(/[^\w-]/g, '') };
  for (const k of Object.keys(S)) if (S[k][1] && !(k in f)) return { bad: 'missing ' + k };
  if (m.e === 'day' && (f.age === '0') !== (f.gap === 'new')) return { bad: 'age and gap disagree' };
  return { rows: split(m.e, f, m.d, now), hold: m.e === 'visit' };
}
const on = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined));
function split(e, f, d, now) {
  const R = [], add = (name, b = {}, n = 1) => n && R.push([name, on(b), n]);
  if (e === 'day') {
    const age = f.age === '90+' ? 999 : +f.age; add('day', { age: f.age, source: f.source }); add('gap', { gap: f.gap }); add('nth', { nth: f.nth }); add('dlang', { lang: f.lang }); add('pref', { design: f.design, pref: f.pref });
    if (f.nth === 1 && age < 90) add('wk', { wk: (monday(d) - monday(d - age)) / 7 }); if (f.app) add('dapp', { app: f.app }); if (f.camp && age <= 30) add('camp', { camp: f.camp, age: f.age }); if (f.g) add('gday', { g: f.g, age: f.age });
  } else if (e === 'visit') {
    add('visit'); for (const k of ['opened', 'finished', 'sec', 'changed', 'back']) if (f[k] !== undefined) add('v.' + k, { v: f[k] }); for (const k of ['design', 'lang', 'source']) add('v.' + k, { v: f[k] });
    for (const k of ['chose', 'switched', 'view', 'home', 'second', 'compare', 'gaps', 'line', 'search', 'err']) if (f[k]) add('v.did', { k }); if (f.opened) add('v.did', { k: 'open' }); if (f.finished) add('v.did', { k: 'finish' }); if (!f.opened) add('v.did', { k: 'left' });
    if (f.chose) add('v.chosen', { v: f.design }); add('v.sum', { k: 'seen' }, f.seen || 0); add('v.sum', { k: 'exposed' }, f.exposed || 0);
    if (f.g) { add('g.visit', { g: f.g }); add('g.opened', { g: f.g, v: f.opened }); add('g.sec', { g: f.g, v: f.sec }); add('g.back', { g: f.g, v: f.back || 0 }); for (const k of ['compare']) if (f[k]) add('g.did', { g: f.g, k }); if (!f.opened) add('g.did', { g: f.g, k: 'left' }); }
  } else if (e === 'story') { for (const w of f.what) { add('story', { id: f.id, what: w }); add('act', { what: w }); } if (f.what.includes('view')) { if (f.sec) add('sec', { k: f.sec }); add('slang', { lang: f.lang }); } }
  else if (e === 'beat') add('beat', { t: Math.floor(now / 3e5) }); else if (e === 'pub') add('pub', { p: f.p });
  else if (e === 'install') { add('install', { what: f.what }); if (f.platform) add('iplat', { what: f.what, platform: f.platform }); if (f.what === 'launch' && f.again) add('install', { what: 'again' }); }
  else add(e, f); return R;
}
/* ---------- what the totals mean. rows: [{ day, name, bucket, n }] ---------- */
export class Totals {
  constructor(rows) { this.by = new Map(); this.days = new Set(); for (const r of rows) { let m = this.by.get(r.name); if (!m) this.by.set(r.name, m = new Map()); let l = m.get(r.day); if (!l) m.set(r.day, l = []); l.push(r); if (r.name !== 'beat') this.days.add(r.day); } }
  sum(name, a, b, f) { const m = this.by.get(name); let t = 0; if (m) for (let d = a; d <= b; d++) for (const r of m.get(d) || []) if (!f || f(r.bucket, d)) t += r.n; return t; }
  each(name, a, b, k) { const o = new Map(), m = this.by.get(name); if (m) for (let d = a; d <= b; d++) for (const r of m.get(d) || []) { const x = k(r.bucket, d); if (x !== undefined) o.set(x, (o.get(x) || 0) + r.n); } return o; }
  daily(d) { return this.sum('gap', d, d); }
  /* every device once: it is counted on its first day inside the window. True for windows up to 30 days */
  active(d, w) { return this.sum('gap', d - w + 1, d, (b, x) => b.gap === 'new' || b.gap === '30+' || +b.gap > x - (d - w + 1)); }
  fresh(a, b, f) { return this.sum('day', a, b, x => x.age === '0' && (!f || f(x))); }
  /* of the devices first seen on days a..b, how many were seen again exactly k days later. Only days whose day k is over count */
  back(a, b, k, last, f) { const e = Math.min(b, last - k); let of = 0, v = 0; for (let c = a; c <= e; c++) { if (!this.days.has(c + k)) continue; of += this.fresh(c, c, f); v += this.sum('day', c + k, c + k, x => x.age === String(k) && (!f || f(x))); } return { v, of }; }
  /* whole weeks from Monday: how many devices read on exactly 1..7 days */
  week(mon) { const at = k => this.sum('nth', mon, mon + 6, b => b.nth === k); return [1, 2, 3, 4, 5, 6, 7].map(k => at(k) - (k < 7 ? at(k + 1) : 0)); }
  cohort(mon, k) { return { v: this.sum('wk', mon + 7 * k, mon + 7 * k + 6, b => b.wk === k), of: this.fresh(mon, mon + 6) }; }
  quantile(name, a, b, q, f, key = 'v') { const h = [...this.each(name, a, b, x => !f || f(x) ? x[key] : undefined)].sort((x, y) => x[0] - y[0]), n = h.reduce((s, x) => s + x[1], 0); let c = 0; for (const [v, m] of h) if ((c += m) >= n * q) return { v, n }; return { v: undefined, n }; }
  mean(name, a, b, f) { let s = 0, s2 = 0, n = 0; for (const [v, m] of this.each(name, a, b, x => f(x) ? x.v : undefined)) { s += v * m; s2 += v * v * m; n += m; } const u = n ? s / n : 0, sd = n > 1 ? Math.sqrt(Math.max(0, (s2 - n * u * u) / (n - 1))) : 0; return { v: u, n, lo: u - 1.96 * sd / Math.sqrt(n || 1), hi: u + 1.96 * sd / Math.sqrt(n || 1) }; }
}
/* 95% range of a share (Wilson) */
export function share(v, n) { if (!n) return { v: 0, n, lo: 0, hi: 1 }; const z = 1.96, p = v / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return { v: p, n, lo: c - h, hi: c + h }; }
