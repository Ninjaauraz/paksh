/* node tools/ux/test_lead.js [another feed.js]
   One edition, many readers: the main story must be the same, whatever each of them opened, saw, saved, or had on the page before, and however
   often they came. Made-up stories only. With the feed.js from before 2 January 2027 the first check fails: that is the fault this guards. */
const fs = require('fs'), path = require('path');
const { Feed } = new Function(fs.readFileSync(process.argv[2] || path.join(__dirname, '../../static/ui/feed.js'), 'utf8') + ';return{Feed}')();
const H = 36e5, T0 = new Date(2027, 0, 1, 12).getTime(); let n = 0, bad = 0; const check = (name, ok, x = '') => { n++; if (!ok) { bad++; console.log('  [FAIL]', name, JSON.stringify(x)); } else console.log('  [PASS]', name); };
const mem = () => { const m = {}; return { getItem: k => k in m ? m[k] : null, setItem: (k, v) => { m[k] = String(v); }, removeItem: k => { delete m[k]; } }; };
const mk = (id, im, o = {}) => ({ id, im, state: 'live', at: T0 - 3 * H, pub: T0 - 2 * H, rev: 0, sec: 's' + id % 9, ...o });
const plain = () => [...Array(30)].map((_, i) => mk(i + 1, .7 - i * .01));
const feed = (stories, st, now, top) => { const f = new Feed({ stories, store: st, now: () => now }); f.edt = now; if (top && f.leadOf) f.set(stories, top); return f; };
const visit = (L, st, now, opens, how = 'open', top) => { const f = feed(L, st, now, top), r = f.arrive(how); r.ids.concat(r.gaps).forEach(i => f.seen(i)); opens.forEach(i => { f.opened(i); f.progress(i, 1); }); f.leave(); return r; };

/* 1. the reviewed counterexample: the two strongest stories are both one-sided. Which of them went to Coverage Gaps depended on what was read, and the other one led */
{ const L = [mk(101, .76, { gap: 0 }), mk(102, .75, { gap: 0 }), mk(103, .5, { gap: 2 }), mk(104, .5, { gap: 2 }), ...plain().map(s => ({ ...s, im: s.im - .1 }))], lead = [];
  for (const opens of [[], [101], [102], [103, 104], [101, 102]]) { const st = mem(); visit(L, st, T0, opens); lead.push(visit(L, st, T0 + 4 * H, []).ids[0]); }
  check('readers who opened different one-sided stories get the same main story', new Set(lead).size === 1, lead); check('and it is the most important one', lead[0] === 101, lead); }

/* 2. many readers with opposite and random habits, different numbers of visits, different earlier editions; then all open the same edition */
let seed = 11; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
for (const [name, top] of [['the edition names its main story', 3], ['it does not', 0]]) {
  const worlds = [...Array(6)].map((_, d) => [...Array(40)].map((_, i) => mk(i + 1, .4 + .5 * rnd(), { gap: [0, 2, 1, 1][i % 4], line: i % 11 === 5 ? 'L' + i % 3 : '', rev: d, at: T0 - (i % 30) * H, pub: T0 - (i % 30) * H }))), last = worlds[5];
  const leads = new Map(), places = new Set(); for (let who = 0; who < 300; who++) { const st = mem(), times = Math.floor(rnd() * 6); let now = T0 + 1 * H;
    for (let v = 0; v < times; v++) { const L = worlds[Math.floor(rnd() * 5)], side = who % 4; visit(L, st, now, L.filter(s => side === 3 ? rnd() < .3 : s.gap === side).map(s => s.id), ['open', 'home', 'resume'][v % 3], top); now += [4, 20, 45, 200, 1500][Math.floor(rnd() * 5)] * 6e4; }
    const at = T0 + 200 * H; last.forEach(s => { s.at = at - 2 * H; s.pub = at - 1 * H; });
    if (times && who % 2) { const f = feed(worlds[0], st, at - 5 * 6e4, top); f.arrive('open'); f.leave(); }        /* half of them were on the page five minutes ago */
    const r = visit(last, st, at, [], ['open', 'home', 'resume'][who % 3], top); leads.set(r.ids[0], (leads.get(r.ids[0]) || 0) + 1); places.add(r.ids.slice(1).join()); if (new Set([...r.ids, ...r.gaps]).size !== r.ids.length + r.gaps.length || r.ids.length !== 12) check('twelve places, no story twice', false, r); }
  check(`300 readers, one main story (${name})`, leads.size === 1, [...leads]); if (top) check('it is the one the edition names', leads.has(top), [...leads]); check('the other places still differ from reader to reader', places.size > 50, places.size); }

/* 3. asking for more, a saved or much-read story, a changed mind about rotation */
{ const L = plain(), st = mem(); visit(L, st, T0, [1, 2, 3]); let f = feed(L, st, T0 + 6e4); f.arrive('open'); for (let i = 0; i < 5; i++) { const r = f.refresh('ok'); if (r.ids[0] !== 1) check('refreshing keeps the main story', false, r.ids[0]); } check('refreshing five times never replaces the main story by another of the same edition', f.m.f.ids[0] === 1);
  f.rotation(false); check('the same with taking turns switched off', visit(L, st, T0 + 30 * H > 0 ? T0 + 2 * 6e4 : 0, []).ids[0] === 1);
  const M = [...L, mk(900, .71)]; f = feed(M, st, T0 + 5 * 6e4); check('a new main story is known to be due', f.due && f.due()); check('Back keeps the page as it was', f.arrive('back').ids[0] === 1); check('a reader in the middle of the page is not moved', f.arrive('resume', { reading: true }).ids[0] === 1); check('opening the page brings it, also minutes later', f.arrive('open').ids[0] === 900 && f.m.f.ids.includes(1)); check('then nothing is due', f.due && !f.due()); }

/* 4. an editor's pin, a withdrawn main story, an unknown one */
{ const L = [...plain(), mk(50, .5, { pin: { n: 1, kind: 'breaking', at: T0 - H, until: T0 + H } })]; check('an editor’s pin leads for everybody', [[], [50], [1, 2]].every(o => { const s = mem(); visit(L, s, T0, o); return visit(L, s, T0 + 20 * 6e4, []).ids[0] === 50; }));
  const st = mem(); visit(plain(), st, T0, []); const M = plain().slice(1), r = visit(M, st, T0 + 2 * 6e4, [], 'open', 1); check('a main story that is no longer listed is replaced by the next, for everybody', r.ids[0] === 2 && visit(M, mem(), T0 + 2 * 6e4, [], 'open', 1).ids[0] === 2 && !r.ids.includes(1), r.ids);
  const U = plain(); U[0].state = 'unknown'; check('a story nobody can vouch for never leads', visit(U, mem(), T0, [], 'open', 1).ids[0] === 2); }
/* 5. the promise about turns: after 15, 30 and 60 minutes at most 20, 35 and 60 per cent of the eleven places below the main story change */
for (const [min, most] of [[16, 2], [31, 4], [70, 7]]) { let worst = 0, some = 0;
  for (let w = 0; w < 200; w++) { const L = [...Array(45)].map((_, i) => mk(i + 1, .42 + .45 * rnd(), { gap: [0, 2, 1, 1][i % 4], sec: 's' + Math.floor(rnd() * 6), world: rnd() < .3 })), st = mem(), a = visit(L, st, T0, L.filter(() => rnd() < .25).map(s => s.id)).ids, b = visit(L, st, T0 + min * 6e4, []).ids;
    const ch = a.filter((x, i) => x !== b[i]).length; worst = Math.max(worst, ch); some += ch > 0; }
  check(`${min} minutes away: never more than ${most} places change, and usually some do`, worst <= most && some > 100, [worst, some]); }
console.log(`${n} checks, ${bad} failed`); process.exit(bad ? 1 : 0);
