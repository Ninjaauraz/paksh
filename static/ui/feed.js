/* The returning reader's homepage (UX-005). Decides which stories take which place, and remembers on this device what was seen.
   No network, no tracking. The same file runs in the browser and in Node (tests).

   Importance is production's own homepage score, sent with each story in feed.json: this file never makes a second ranking.
   It reads only: that score, a story's age, its topic, whether it is world news, its developing story, and whether THIS reader has
   seen it. It never reads, stores or infers a side, a publication or a topic the reader prefers.
   The main story is not this file's choice: it is named by the edition (or is the most important one), and it is taken out first, before
   Coverage Gaps or any place that reading history may fill. So every reader of one edition has the same main story.
   A story counts as live only when the list says so in so many words. Missing or unknown means no: an unknown story may keep a place it
   already has, but it is never given one. */
const PINS={max:2};
const valid = (p, now) => !!p && typeof p === 'object' && p.at <= now && p.until > now;
const pinsOf = (all, now) => all.filter(s => valid(s.pin, now) && s.state === 'live' && s.pub <= now).sort((a, b) => a.pin.n - b.pin.n || b.pin.at - a.pin.at).slice(0, PINS.max);
const RULES = {
  steps: [[15, .2], [30, .35], [60, .6], [180, 1]],   // minutes away, share of seen secondary places that may change. Experimental
  dayStart: 5,                                       // a new day begins at 5 am, reader's time
  maxAge: 48, maxAgeLong: 96,                        // hours. The longer limit is for pinned and developing stories
  floor: .34,                                        // below this a story never enters the homepage
  top: 3,                                            // the most important stories of the moment. Opening one never moves it
  major: .78,                                        // at or above this, opening a story may move it down, never off the page
  similar: .14,                                      // two stories may trade places only when this close in importance
  similarAsked: .2,                                  // the same, when the reader asks for more by refreshing
  reach: [[3, 14], [7, 22]],                         // places 2 to 4 take only the 14 most important stories, places 5 to 8 the 22 most important
  perSection: 4, perWorld: 6,                        // guidelines among the twelve places. One of the three most important stories, or a pin, may pass the international one
  newFor: 12,                                        // hours a story may be called New
  keepDays: 14, keepMax: 400,                        // reading memory
};
const H = 36e5;
const hash = s => { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return (h >>> 0) / 4294967296; };

/* ---------- importance: the same for every reader ---------- */
const importance = s => s.im || 0;
/* edt: when this edition was made. A late edition keeps its stories (and the page says it is late) instead of emptying the page */
function eligible(s, now, R = RULES, edt = now) {
  if (s.state !== 'live' || s.pub > now) return false;
  const pin = valid(s.pin, now); return (Math.min(edt, now) - s.at) / H <= (pin || s.line ? R.maxAgeLong : R.maxAge) && (pin || importance(s) >= R.floor);
}
const dayOf = (t, R = RULES) => { const d = new Date(t - R.dayStart * H); return `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`; };

class Feed {
  /* store: an object like localStorage, or null. now: a function. places: how many tiles the page has */
  constructor({ stories = [], store = null, now = Date.now, places = 12, gaps = 2, key = 'paksh:feed', rules = {} } = {}) {
    Object.assign(this, { now, places, gapPlaces: gaps, key, R: { ...RULES, ...rules } }); this.store = this.works(store) ? store : null;
    this.m = this.load(); this.set(stories); this.log = [];
  }
  works(s) { try { const k = this.key + ':t'; s.setItem(k, '1'); s.removeItem(k); return true; } catch (e) { return false; } }
  load() {
    const d = { v: 1, on: true, s: {}, f: null, last: 0 }; if (!this.store) return d;
    try { const m = JSON.parse(this.store.getItem(this.key)); if (m && m.v === 1 && m.s && typeof m.s === 'object') return { ...d, ...m }; } catch (e) {} return d;
  }
  save() {
    if (!this.store) return false; const old = this.now() - this.R.keepDays * 24 * H; let e = Object.entries(this.m.s).filter(([, r]) => r.at > old);
    if (e.length > this.R.keepMax) e = e.sort((a, b) => b[1].at - a[1].at).slice(0, this.R.keepMax); this.m.s = Object.fromEntries(e);
    try { this.store.setItem(this.key, JSON.stringify(this.m)); return true; } catch (x) { return false; }
  }
  /* top: the story this edition itself puts first */
  set(stories, top) { this.all = stories; this.by = new Map(stories.map(s => [s.id, s])); if (top !== undefined) this.top = top; }
  /* the main story. Reads the edition only: never what was seen, opened, saved or shown before */
  leadOf() {
    const t = this.by.get(this.top); if (t && t.state === 'live' && t.pub <= this.now()) return t;
    return this.pool().sort((a, b) => (this.pin(a) || 9) - (this.pin(b) || 9) || this.imp(b) - this.imp(a) || b.at - a.at || b.id - a.id)[0];
  }

  /* ---------- reading memory: a number, times and a revision. Never a headline, publication, topic or side ---------- */
  rec(id) { const s = this.by.get(id); return this.m.s[id] || (this.m.s[id] = { n: 0, at: this.now(), rev: s ? s.rev || 0 : 0 }); }
  seen(id) { const r = this.rec(id); r.n++; r.at = this.now(); this.save(); }
  opened(id) { const r = this.rec(id), s = this.by.get(id); r.n = r.n || 1; r.o = r.at = this.now(); if (s) r.rev = s.rev || 0; r.p = r.p || .02; this.save(); }
  /* p: how far down the article, 0 to 1 */
  progress(id, p) { const r = this.rec(id); if (p > (r.p || 0)) { r.p = Math.min(1, p); r.at = this.now(); if (r.p >= .9) r.r = this.now(); this.save(); } }
  state(id) {
    const s = this.by.get(id), r = this.m.s[id], out = { seen: !!(r && r.n), opened: !!(r && r.o), read: !!(r && r.r), part: r && r.p || 0, updated: false, isNew: false }; if (!s) return out;
    if (out.opened && (s.rev || 0) > (r.rev || 0)) { out.updated = true; out.read = false; }                                // materially changed since this reader opened it
    out.isNew = !out.opened && !!this.since && s.pub > this.since && (this.now() - s.pub) / H <= this.R.newFor;              // published after the previous visit, and recently. Unseen alone is never "New"
    return out;
  }
  clear() { const on = this.m.on; this.m = { v: 1, on, s: {}, f: this.m.f, last: this.m.last }; this.save(); }
  undo() { return JSON.parse(JSON.stringify(this.m)); } restore(m) { this.m = m; this.save(); }
  rotation(on) { this.m.on = !!on; this.save(); }
  /* the 10% group of the proposed experiment: everything except rotation. Off unless the site sets it */
  get stable() { return this.group === 'stable'; }
  get adaptive() { return this.m.on && !!this.store && !this.stable; }
  pin(s) { const k = this.now(); if (!this._p || this._p.k !== k || this._p.a !== this.all) this._p = { k, a: this.all, l: pinsOf(this.all, k).map(x => x.id) }; return this._p.l.indexOf(s.id) + 1; }

  /* ---------- order ---------- */
  imp(s) { return importance(s); }
  ok(s) { return eligible(s, this.now(), this.R, this.edt || Infinity); }
  /* how fresh a story is to this reader, 0 to 4. Only ever separates stories of similar importance */
  novelty(s) { if (!this.adaptive) return 2; const t = this.state(s.id); return t.isNew && !t.seen ? 4 : t.updated ? 4 : !t.seen ? 3 : t.read ? 0 : t.opened ? 1 : 2; }
  rank() { const k = this.now(); if (!this._r || this._r.k !== k || this._r.a !== this.all) this._r = { k, a: this.all, m: new Map(this.pool().sort((a, b) => this.imp(b) - this.imp(a)).map((s, i) => [s.id, i])) }; return this._r.m; }
  isTop(s) { const r = this.rank().get(s.id); return r !== undefined && r < this.R.top && this.imp(s) >= this.R.major; }
  val(s, w = .045) { const i = this.imp(s); return i + (this.adaptive ? (this.novelty(s) - 2) * (this.isTop(s) && this.novelty(s) < 2 ? 0 : w) + hash(s.id + dayOf(this.now(), this.R)) * .02 : 0); }
  pool(skip = []) { return this.all.filter(s => this.ok(s) && !skip.includes(s.id)); }
  fits(s, ids, out) { const on = ids.filter(i => i !== out).map(i => this.by.get(i)).filter(Boolean); return on.filter(x => x.sec === s.sec).length < this.R.perSection && (!s.world || this.isTop(s) || this.pin(s) || on.filter(x => x.world).length < this.R.perWorld) && !(s.line && on.some(x => x.line === s.line)); }
  gaps(old = [], keep) {
    const lead = (this.leadOf() || {}).id, side = d => { const p = this.all.filter(s => s.id !== lead && s.state === 'live' && s.pub <= this.now() && (Math.min(this.edt || Infinity, this.now()) - s.at) / H <= this.R.maxAgeLong), g = p.filter(s => s.gap === d && !(s.line && p.some(x => x !== s && x.line === s.line && this.imp(x) > this.imp(s)))).sort((a, b) => this.val(b) - this.val(a)), was = old.find(i => (this.by.get(i) || {}).gap === d); return keep && was && g.some(s => s.id === was) ? was : (g[0] || {}).id; };
    return [side(0), side(2)].filter(Boolean);                                                                              // always one missing on the Left and one missing on the Right, when both exist
  }
  why(id, slot, text) { this.log.push({ slot, id, why: text }); }
  fresh(gaps, w) {
    const ids = [], lead = this.leadOf(); if (!lead) return ids; const p = this.pool([...gaps, lead.id]), pins = p.filter(s => this.pin(s)).sort((a, b) => this.pin(a) - this.pin(b));
    ids.push(lead.id); this.why(lead.id, 0, this.pin(lead) ? 'pinned by an editor' : 'the edition\'s main story');
    for (const s of pins) { ids.push(s.id); this.why(s.id, ids.length - 1, 'pinned by an editor'); }
    const q = p.filter(s => !ids.includes(s.id)).sort((a, b) => this.val(b, w) - this.val(a, w));
    for (const strict of [true, false]) for (const s of q) { if (ids.length >= this.places) break; if (ids.includes(s.id) || strict && !this.fits(s, ids)) continue; ids.push(s.id); const t = this.state(s.id); this.why(s.id, ids.length - 1, !this.adaptive ? 'importance' : t.isNew ? 'new' : t.updated ? 'updated since opened' : !t.seen ? 'not seen yet' : 'still important'); }
    return ids;
  }
  /* change at most k places. Only places this reader has already seen, and only for a story of similar importance */
  rotate(old, gaps, k, asked) {
    const ids = [...old], moved = new Set(); let n = 0; const S = i => this.by.get(i);
    const rk = this.rank(), may = (c, slot) => { const b = this.R.reach.find(x => slot <= x[0]); return !b || asked && slot > 3 || (rk.has(c.id) ? rk.get(c.id) : 99) < b[1]; }, stays = s => this.imp(s) >= this.R.major;
    const pick = (inc, slot) => { const nv = this.novelty(inc); return this.pool([...gaps]).filter(c => c.id !== inc.id && !moved.has(c.id) && this.novelty(c) > nv && may(c, slot) && (ids.indexOf(c.id) >= 0 || !stays(inc) || spare(inc)) && (!asked || ids.indexOf(c.id) < 0) && this.imp(c) >= this.imp(inc) - (asked ? this.R.similarAsked : this.R.similar) && (ids.indexOf(c.id) < 0 ? this.fits(c, ids, inc.id) : ids.indexOf(c.id) > slot && !this.pin(S(c.id)))).sort((a, b) => this.novelty(b) - this.novelty(a) || this.val(b) - this.val(a))[0]; };
    /* an important story that must leave its place takes the last place that holds a lesser one */
    const spare = inc => ids.map((id, slot) => ({ id, slot, s: S(id) })).filter(o => o.slot > 0 && o.s && !moved.has(o.id) && o.id !== inc.id && !this.pin(o.s) && !stays(o.s) && this.state(o.id).seen).pop();
    const order = ids.map((id, slot) => ({ id, slot, s: S(id) })).slice(1).filter(x => x.s && !this.pin(x.s) && this.state(x.id).seen && !this.isTop(x.s)).sort((a, b) => this.novelty(a.s) - this.novelty(b.s) || a.slot - b.slot);
    for (const x of order) {
      if (n >= k) break; if (moved.has(x.id)) continue; const slot = ids.indexOf(x.id), c = pick(x.s, slot); if (!c) continue; const from = ids.indexOf(c.id), t = this.state(c.id);
      const sp = from < 0 && stays(x.s) ? spare(x.s) : null; if ((from >= 0 || sp) && n + 2 > k) continue;      // an exchange changes two places, and both count
      ids[slot] = c.id; if (sp) { ids[sp.slot] = x.id; n++; moved.add(sp.id); this.why(x.id, sp.slot, 'moved down, still on the page'); }
      if (from >= 0) { ids[from] = x.id; n++; this.why(x.id, from, 'moved down for an unseen story'); } n++; moved.add(c.id); moved.add(x.id); this.why(c.id, slot, t.isNew ? 'new' : t.updated ? 'updated since opened' : 'not seen yet');
    }
    return ids;
  }
  /* a story this reader opened, and which has materially changed, moves to places 2 to 5 */
  raise(old, gaps, since = Infinity) {
    if (!this.adaptive && !this.stable) return old; const ids = [...old]; for (const s of this.pool(gaps).filter(x => this.state(x.id).updated).sort((a, b) => this.imp(b) - this.imp(a)).slice(0, 2)) {
      const from = ids.indexOf(s.id); if (from >= 0 && from <= 4) continue; const at = [1, 2, 3, 4].find(i => { const x = this.by.get(ids[i]); return x && !this.pin(x) && !this.isTop(x) && !this.state(x.id).updated && !(x.pub > since) && this.imp(s) >= this.imp(x) - this.R.similar; }); if (!at) continue;
      const out = ids[at]; if (from < 0 && !this.fits(s, ids, out)) continue; ids[at] = s.id; if (from >= 0) { ids[from] = out; this.why(out, from, 'moved down for an updated story'); } this.why(s.id, at, 'updated since opened'); } return ids;
  }
  repair(ids, gaps) { for (let i = 0; i < ids.length; i++) { const s = this.by.get(ids[i]); if (s && (s.state === 'live' || s.state === 'unknown') && !gaps.includes(s.id)) continue; const c = this.pool([...gaps, ...ids]).filter(x => this.fits(x, ids, ids[i])).sort((a, b) => this.val(b) - this.val(a))[0]; if (c) { ids[i] = c.id; this.why(c.id, i, 'replaces a story that is no longer available'); } else ids.splice(i--, 1); } return ids; }
  lead(ids, gaps) {
    ids = this.lead0(ids, gaps); const q = pinsOf(this.all, this.now())[1], i = q ? ids.indexOf(q.id) : 1; if (q && i !== 1 && i !== 0 && !gaps.includes(q.id) && this.ok(q)) { const out = ids[1]; ids[1] = q.id; if (i > 1) ids[i] = out; else if (ids.length > 2) ids[ids.length - 1] = out; this.why(q.id, 1, 'pinned by an editor'); } return this.fill(ids, gaps);
  }
  /* the edition's main story to the first place, whatever was there. The one before it follows if it is still good; as few others as possible move */
  lead0(ids, gaps) {
    const c = this.leadOf(), S = i => this.by.get(i) || {}; if (!c || ids[0] === c.id) return ids;
    const was = S(ids[0]), twin = s => c.line && s.line === c.line, back = (was.state === 'unknown' || was.state === 'live' && this.ok(was)) && !gaps.includes(was.id) && !twin(was);
    let L = [c.id, ...ids.slice(1).map(i => i === c.id || twin(S(i)) ? null : i)]; this.why(c.id, 0, this.pin(c) ? 'pinned by an editor' : 'the edition\'s main story');
    if (back) { const k = L[1] && this.pin(S(L[1])) ? 2 : 1, out = L[k]; L[k] = was.id; this.why(was.id, k, 'was the main story'); if (out) { let h = L.indexOf(null); if (h < 0 && L.length < this.places) h = L.length; if (h < 0) for (h = L.length - 1; h > k && this.pin(S(L[h]));) h--; if (h > k) L[h] = out; } }
    return this.fill(L.filter(Boolean), gaps);
  }
  fill(ids, gaps) { while (ids.length < this.places) { const s = this.pool([...gaps, ...ids]).filter(x => this.fits(x, ids)).sort((a, b) => this.val(b) - this.val(a))[0]; if (!s) break; ids.push(s.id); } return ids; }
  /* does the page show another main story than the present edition? */
  due() { const f = this.m.f, l = this.leadOf(); return !!(f && l && f.ids[0] !== l.id); }
  share(min) { let r = 0; for (const [m, v] of this.R.steps) if (min >= m) r = v; return r; }

  /* ---------- arriving ----------
     how: 'open' a new page or app launch, 'home' the Home link, 'resume' the tab came back, 'back' browser history.
     reading: the reader is part way down the page */
  arrive(how = 'open', { reading = false } = {}) {
    const now = this.now(), f = this.m.f, away = f ? (now - f.left) / 6e4 : Infinity, day = dayOf(now, this.R); this.log = [];
    if (this.since === undefined) this.since = f ? f.cycle : 0; if (f && away >= 15 && how !== 'back') this.since = f.cycle;
    if (f && how === 'back') return this.done(f.ids, f.gaps, 'same', 'returned through history', f);
    if (f && how === 'resume' && reading) { const r = this.done(f.ids, f.gaps, 'same', 'the reader was part way down', f); r.offer = this.waiting(); return r; }
    const before = f ? f.ids : []; let ids, gaps, mode;
    if (!f) { gaps = this.gaps(); ids = this.fresh(gaps); mode = 'first'; }
    else if (day !== f.day && away >= 15) { /* a new day begins at five in the morning, but not under somebody who was here a few minutes ago */ gaps = this.gaps(); ids = this.fresh(gaps, .08); mode = 'daily'; }
    else if (!this.adaptive) { const due = away >= 15; gaps = due ? this.gaps() : this.gaps(f.gaps, true); ids = due ? this.raise(this.fresh(gaps), gaps) : this.lead(this.repair([...f.ids], gaps), gaps); mode = due ? 'editorial' : 'same'; }
    else {
      const s = this.share(away); gaps = s >= .4 ? this.gaps(f.gaps) : this.gaps(f.gaps, true); ids = this.repair([...f.ids], gaps);
      ids = this.lead(ids, gaps); if (s >= 1) { this.log = []; ids = this.fresh(gaps, .08); mode = 'recomposed'; }
      else if (s) { ids = this.raise(ids, gaps); ids = this.rotate(ids, gaps, Math.max(0, Math.round(s * (this.places - 1)) - ids.filter((id, i) => id !== before[i]).length)); /* places that changed for another reason count too */ mode = 'rotated'; } else mode = 'same';
    }
    return this.done(ids, gaps, mode, '', f, before);
  }
  done(ids, gaps, mode, note, f, before) {
    const now = this.now(), old = before || ids, changed = ids.map((id, i) => old[i] === id ? -1 : i).filter(i => i >= 0);
    this.m.f = { ids, gaps, day: mode === 'same' && f ? f.day : dayOf(now, this.R), left: now, cycle: mode === 'same' && f ? f.cycle : this.cycle() }; this.save();
    return this.view = { ids, gaps, mode, note, changed, log: this.log, away: f ? Math.round((now - f.left) / 6e4) : null };
  }
  cycle() { return Math.max(0, ...this.all.filter(s => s.pub <= this.now()).map(s => s.pub)); }
  leave() { if (this.m.f) { this.m.f.left = this.now(); this.save(); } }

  /* ---------- refreshing ---------- */
  fresher() { const f = this.m.f; return f ? this.pool([...f.ids, ...f.gaps]).filter(s => s.pub > f.cycle && !this.state(s.id).opened) : []; }
  unseen() { const f = this.m.f || { ids: [], gaps: [] }; return this.pool([...f.ids, ...f.gaps]).filter(s => !this.state(s.id).seen); }
  waiting() { const n = this.fresher().length; return n ? { kind: 'new', n } : this.adaptive && this.unseen().length ? { kind: 'unseen', n: this.unseen().length } : null; }
  /* the reader asked: pull, the Home link at the top, or the "new stories" button. status: 'ok', 'fail' or 'offline' */
  refresh(status = 'ok') {
    const f = this.m.f; this.log = []; if (status !== 'ok') return { ...this.view, kind: status, n: 0, changed: [] };
    const fr = this.fresher(), before = [...f.ids], since = f.cycle; let gaps = this.gaps(f.gaps, true), ids = this.lead(this.repair([...f.ids], gaps), gaps), kind = 'none', n = 0;
    if (fr.length) {
      this.since = since; ids = this.raise(ids, gaps, since); const add = fr.filter(s => !ids.includes(s.id)).sort((a, b) => this.imp(b) - this.imp(a)).slice(0, 6);
      for (const s of add) { const at = ids.map((id, slot) => ({ id, slot, x: this.by.get(id) })).filter(o => o.slot > 0 && o.x && !this.pin(o.x) && !this.state(o.id).updated && !(o.x.pub > since) && !this.isTop(o.x) && !(this.imp(o.x) >= this.R.major) && this.imp(s) >= this.imp(o.x) - this.R.similar && this.fits(s, ids, o.id)).sort((a, b) => this.novelty(a.x) - this.novelty(b.x) || a.slot - b.slot)[0]; if (at) { ids[at.slot] = s.id; this.why(s.id, at.slot, 'new'); } }
      n = ids.filter(i => this.by.get(i).pub > since).length; kind = n ? 'new' : 'none';
    }
    else ids = this.raise(ids, gaps, since);
    if (!n && this.adaptive) { const log = this.log; const t = this.rotate(ids, gaps, Math.round(.4 * (this.places - 1)), true); n = t.filter(i => !before.includes(i)).length; if (n) { ids = t; kind = 'unseen'; } else this.log = log; }
    if (kind === 'none' && ids.some((id, i) => id !== before[i])) kind = 'updated';
    const r = this.done(ids, gaps, kind === 'none' ? 'same' : 'refreshed', '', kind === 'none' ? null : f, before); if (kind === 'none') this.m.f.cycle = Math.max(since, this.cycle()); this.save(); return Object.assign(r, { kind, n });
  }

  /* ---------- elsewhere ---------- */
  /* six at a time, unseen first, never older or weaker than the homepage allows */
  more(shown, k = 6) { const p = this.pool(shown), q = [...p.filter(s => !this.state(s.id).opened).sort((a, b) => this.novelty(b) - this.novelty(a) || this.val(b) - this.val(a)), ...p.filter(s => this.state(s.id).opened).sort((a, b) => this.val(b) - this.val(a))]; return { ids: q.slice(0, k).map(s => s.id), end: q.length <= k }; }
  next(id) { const f = this.m.f || { ids: [] }, i = f.ids.indexOf(id), line = [...f.ids.slice(i + 1), ...f.ids.slice(0, Math.max(0, i))], open = x => { const t = this.state(x); return x !== id && (!t.opened || t.updated); }, a = line.find(open); if (a) return a; const p = this.pool([id]).sort((x, y) => this.val(y) - this.val(x)); return (p.find(s => open(s.id)) || p[0] || {}).id; }
  caughtUp() { return !this.fresher().length && !this.unseen().length; }
}
