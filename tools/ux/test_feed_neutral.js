/* node tools/ux/test_feed_neutral.js SITE   (a built site)
   Does what somebody reads change the main lead, or tilt the page to a side? Seven days of the same visits by readers with opposite habits:
   one opens only stories carried mostly on the Left, one only those on the Right, one opens everything, one nothing, the rest at random.
   feed.js is never given the sides; only this test looks them up, in the stories' own files. */
const fs = require('fs'), path = require('path'), site = process.argv[2], src = fs.readFileSync(path.join(__dirname, '../../static/ui/feed.js'), 'utf8');
const { Feed, RULES } = new Function(src + ';return{Feed,RULES}')(), raw = JSON.parse(fs.readFileSync(path.join(site, 'data/ui/feed.json'), 'utf8')), H = 36e5;
const t = v => v, list = raw.rows.filter(r => (r.z || {}).st === 'live').map(r => ({ id: r.i, state: r.z.st, im: r.z.im || 0, at: (r.z.a || 0) * 6e4, pub: (r.z.c || 0) * 6e4, rev: r.rv || 0, sec: r.k, world: !!r.z.wd, line: r.z.ln || '', gap: r.g, pin: null }));   // as engine.js toS()
const side = {}; for (const s of list) { const c = JSON.parse(fs.readFileSync(path.join(site, `data/events/${s.id}.json`), 'utf8')).coverage; side[s.id] = (c.right.count - c.left.count) / Math.max(1, c.left.count + c.center.count + c.right.count); }
let ok = 0, bad = 0; const check = (n, v, i = '') => { v ? ok++ : bad++; if (!v) console.log('  [FAIL]', n, i); };
check('what feed.js is given holds no side and no publication', !/"(lean|left|right|center|side|source|publication|owner)"/.test(JSON.stringify(list)));
const sets = [...src.matchAll(/this\.m\.s\[id\] = (\{[^}]*\})/g)].map(m => m[1]).join(' '); check('reading memory holds numbers only', sets && !/topic|title|sec|lean/.test(sets), sets);
const store = () => { const m = {}; return { getItem: k => k in m ? m[k] : null, setItem: (k, v) => { m[k] = String(v); }, removeItem: k => { delete m[k]; } }; };
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const newest = Math.max(...list.map(s => t(s.pub)));
/* the real list, spread over a week: each later day brings the same mixture again under new numbers, in another order of importance */
const week = []; for (let d = 0; d < 7; d++) { const im = list.map(s => s.im), r = im.map((_, i) => i); if (d) for (let i = r.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [r[i], r[j]] = [r[j], r[i]]; } list.forEach((s, i) => week.push({ ...s, id: s.id + d * 1e6, k: s.id, im: im[r[i]], pub: t(s.pub) + d * 24 * H, at: t(s.at) + d * 24 * H, pin: null, line: d ? '' : s.line })); }
const visits = []; for (let d = 0; d < 7; d++) for (const h of [0, .4, 1.5, 6, 11]) visits.push(newest + (d * 24 + h) * H);
const habits = { left: s => side[s.k] < -.05, right: s => side[s.k] > .05, all: () => true, none: () => false }; for (let i = 0; i < 40; i++) { const p = .1 + .8 * rnd(); habits['random' + i] = () => rnd() < p; }
const run = (opens, of) => {
  let now = 0; const st = store(), leads = [], tilt = [], over = []; for (const v of visits) {
    now = v; const f = new Feed({ stories: week.filter(s => s.pub <= v), store: st, now: () => now }), r = f.arrive('open'), by = new Map(week.map(s => [s.id, s]));
    leads.push(r.ids[0]); tilt.push(r.ids.slice(0, 12).reduce((a, i) => a + of[by.get(i).k], 0) / r.ids.length);
    const best = Math.max(...week.filter(s => s.pub <= v && f.ok(s) && s.id !== undefined).map(s => s.im)); over.push(best - by.get(r.ids[0]).im);
    r.ids.forEach(i => f.seen(i)); r.ids.forEach(i => { if (opens(by.get(i))) { f.opened(i); f.progress(i, 1); } }); now += 6e5; f.leave(); }
  return { leads, tilt: tilt.reduce((a, b) => a + b, 0) / tilt.length, over: Math.max(...over) }; };
const res = {}; for (const [name, opens] of Object.entries(habits)) res[name] = run(opens, side);
const base = res.none.leads; let same = 0, all = 0;
for (const [n, r] of Object.entries(res)) { r.leads.forEach((l, i) => { all++; same += l === base[i]; }); check(`${n}: the lead is the most important story`, r.over <= 1e-9, r.over.toFixed(3)); check(`${n}: same lead as a reader who opens nothing`, r.leads.every((l, i) => l === base[i]), r.leads.map((l, i) => l === base[i] ? '' : i).filter(String).join(',')); }
const rs = Object.entries(res).filter(([n]) => n.startsWith('random')).map(([, r]) => r.tilt), lo = Math.min(...rs), hi = Math.max(...rs), L = res.left.tilt, R = res.right.tilt;
console.log(`stories ${list.length}, visits ${visits.length} by ${Object.keys(res).length} readers; leads the same ${same} of ${all}`); console.log(`tilt of the page (-1 all Left, +1 all Right): opens only Left ${L.toFixed(4)}, only Right ${R.toFixed(4)}, nothing ${res.none.tilt.toFixed(4)}, random ${lo.toFixed(4)} to ${hi.toFixed(4)}`);
check('opening one side does not bring more of it', L >= res.none.tilt - .01 && R <= res.none.tilt + .01, `${L} ${R}`); /* What was read gives way to what was not, so a reader of one side sees a little less of it. Is that politics, or the same for any mark? Deal the same marks out to other stories by chance, many times */
const ids = list.map(s => s.id), chance = []; for (let n = 0; n < 60; n++) { const v = ids.map(i => side[i]); for (let i = v.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [v[i], v[j]] = [v[j], v[i]]; } const of = Object.fromEntries(ids.map((x, i) => [x, v[i]])); chance.push(run(s => of[s.k] < -.05, of).tilt - run(s => of[s.k] > .05, of).tilt); }
chance.sort((a, b) => a - b); console.log(`difference between the two one-sided readers ${(L - R).toFixed(4)}; with the same marks dealt out by chance, 60 times: ${chance[0].toFixed(4)} to ${chance[59].toFixed(4)}, middle ${chance[30].toFixed(4)}`);
check('a side moves the page no more than a mark dealt out by chance', Math.abs(L - R) <= Math.max(Math.abs(chance[1]), Math.abs(chance[58])) + .005, L - R);      // less than chance is fine
console.log(`${ok + bad} checks, ${bad} failed`); process.exit(bad ? 1 : 0);
