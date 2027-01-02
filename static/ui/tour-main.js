/* Paksh quick tour. No dependencies, no network, no tracking.
   const tour = PakshTour.mount({ root: document.querySelector('.pk') });
   Margin note: starts by itself, at most once in a visit. Spotlight: only when the reader asks, from Settings.
   tour.start()    "Take a quick tour"    tour.refresh()   after a route or data change
   tour.hints(on)  the Tips switch        tour.destroy()   on unmount                    */
import { STR } from './strings.js';

const KEY = 'paksh:tour', GO = 'paksh:tour:go', ON = 'paksh:tour:on', HASH = '#quick-tour', VISIT = 30 * 60e3, GAP = 30, FAR = .9, PAD = 8, EDGE = 8;
const ALL = (r, q) => [...r.querySelectorAll(q)];

/* ---------- what the site tells the tour. Override any of these in mount(). ---------- */
export const SITE = {
  scroller: r => { const e = r.querySelector('[data-sc]'); return e && /auto|scroll/.test(getComputedStyle(e).overflowY) ? e : null; },                         // null when the window scrolls
  page: r => r.querySelector('.erv,.skel') ? 'none' : r.matches('.v-home') ? 'home' : r.matches('.v-story') ? 'story' : r.matches('.v-gaps') ? 'gaps' : r.matches('.v-settings') ? 'settings' : 'none',
  lang: r => (r.getAttribute('lang') || document.documentElement.lang || 'en').startsWith('hi') ? 'hi' : 'en',
  still: r => r.matches('.m-red,.m-none') || matchMedia('(prefers-reduced-motion: reduce)').matches,
  quiet: r => r.matches('.quiet'),
  sensitive: el => !!el.closest('[data-sens]'),                        // deaths, violence, abuse
  blocked: r => ALL(r, '.sheet:not(dialog),[data-consent],.ban,.nt0,[data-notice],dialog[open],[aria-modal=true]').some(e => !e.closest('.qt') && e.getClientRects().length),
  header: r => ALL(r, '.top,.t0,.tb'), footer: r => ALL(r, '.bot,.ts1,[data-consent]'),
  showHeader: r => r.classList.remove('sc-hid'),
  link: (r, to) => r.querySelector(to === 'home' ? '.wm' : 'a[data-tour=gaps],a[href$="/blindspot"]'),                       // the site's own links, for "Take a quick tour" and "Open Coverage Gaps"
  tileCount: a => +(a.dataset.n || (a.textContent.match(/(\d+)\s*(?:publication|प्रकाशन)/) || [])[1]) || 0,
  body: r => ALL(r, 'main.art p').filter(e => !e.closest('[data-tour]') && e.textContent.length > 80),                      // the text people are reading
};

/* ---------- the steps. A step whose target is absent is dropped, and the count follows. ---------- */
const one = q => r => { const e = ALL(r, q).find(e => e.getClientRects().length); return e ? [e] : []; };
const STEPS = {
  home: [
    { id: 'feed', h: 'feedH', b: 'feedB', at: (r, c) => c.tile() },
    { id: 'view', h: 'viewH', b: 'viewB', at: one('[data-tour=view]'), header: true },
  ],
  story: [
    { id: 'sum', h: 'sumH', b: (r, c) => { const n = c.count(r); const k = +(r.querySelector('[data-tour=meta]').dataset.reports || n); return n === 1 && k < 2 ? 'sum1B' : n === 1 || c.owners(r) === 1 ? 'sumOwnB' : n === 2 && k < 3 ? 'sum2B' : 'sumB'; }, at: (r, c) => c.count(r) && !r.querySelector('[data-tour=meta][data-combined="0"]') ? one('[data-tour=meta]')(r) : [], text: true },
    { id: 'cov', h: 'covH', b: (r, c) => c.count(r) === 1 ? 'cov1B' : 'covB', at: one('[data-tour=coverage]') },
    { id: 'cmp', h: r => ['cmp1H', 'cmp1H', 'cmp2H'][sides(r)] || 'cmpH', b: r => sides(r) > 1 ? 'cmpB' : 'cmp1B', at: (r, c) => c.count(r) === 1 ? [] : cards(r) },
    { id: 'view', h: 'viewH', b: 'viewB', at: one('[data-tour=view]'), header: true },
  ],
  gaps: [
    { id: 'gap', h: 'gapH', b: 'gapB', at: r => { const a = one('.gh .stk')(r); return a.length ? a : one('.gp:not([data-sens]) .hole')(r); } },
    { id: 'lim', h: 'limH', b: 'gapB', at: r => r.querySelector('.gp .hole') ? [] : one('.lm:not([data-sens])')(r) },
  ],
};
/* how many of Left, Centre and Right the comparison really holds */
function sides(r) { const e = r.querySelector('[data-tour=compare]'); return e ? +e.dataset.sides || ALL(e, '.room:not(.none):not(.q3)').length : 0; }
/* cards side by side: every name and count. One column: the first card's name and first point. */
function cards(r) {
  const c = ALL(r, '[data-tour=compare] .room:not(.none)').filter(e => e.getClientRects().length); if (!c.length) return [];
  const y = c[0].getBoundingClientRect().top; const row = c.filter(e => Math.abs(e.getBoundingClientRect().top - y) < 4);
  return (row.length > 1 ? row.map(e => e.querySelector('.wh') || e) : [row[0].querySelector('.wh') || row[0], row[0].querySelector('.pts > *')]).filter(Boolean);
}
const HINTS = {};                                                                                                         // the tips are left out of this release (guide, section 13)

export class Tour {
  constructor(o) {
    this.o = { ...SITE, auto: true, delay: 900, store: undefined, tab: undefined, now: Date.now, ...o };
    this.r = o.root; this.sc = this.o.scroller(this.r); this.on = null; this.touched = -1e9;
    this.memo = this.read(); this.want = this.arrive(); this.build(); this.wire(); this.refresh();
  }

  /* ---------- memory: one small record on this device ---------- */
  box() { if (this.o.store !== undefined) return this.o.store; try { const s = localStorage, k = KEY + ':t'; s.setItem(k, '1'); s.removeItem(k); return s; } catch (e) { return null; } }
  read() { this.db = this.box(); let m = {}; try { m = JSON.parse(this.db && this.db.getItem(KEY) || '{}') || {}; } catch (e) {} return { v: 1, end: '', seen: {}, did: {}, tips: true, hint: {}, ...(m && m.v === 1 ? m : {}) }; }
  save() { try { this.db && this.db.setItem(KEY, JSON.stringify(this.memo)); } catch (e) { this.db = null; } }

  /* one tab: "carry on with the tour on the next page". Storage first, then the address, then memory for single-page sites. */
  tab() { if (this.o.tab !== undefined) return this.o.tab; try { return sessionStorage; } catch (e) { return null; } }
  stash(k, v) { try { const t = this.tab(); if (!t) return false; v == null ? t.removeItem(k) : t.setItem(k, v); return true; } catch (e) { return false; } }
  arrive() {
    let w = null; try { w = JSON.parse(this.tab().getItem(GO)); } catch (e) {} this.stash(GO, null);
    if (location.hash === HASH) { try { history.replaceState(history.state, '', location.pathname + location.search); } catch (e) {} w = { to: '', t: this.o.now() }; }
    return w && Math.abs(this.o.now() - w.t) < 60e3 ? w : null;
  }
  /* a visit ends after 30 minutes without activity, in any tab */
  visit() { const n = this.o.now(), s = this.memo.s, old = !s || n - s.at > VISIT; if (old) this.carry(false); if (old || n - s.at > 60e3) { this.memo.s = { at: n, shown: old ? 0 : s.shown }; this.save(); } return this.memo.s; }
  /* the reader pressed Next: later parts may follow in the same visit */
  carry(v) { if (v === undefined) { if (this.keepOn) return true; try { return this.tab().getItem(ON) === '1'; } catch (e) { return false; } } this.keepOn = v; this.stash(ON, v ? '1' : null); }

  /* ---------- small helpers ---------- */
  w(k, x = {}) { const s = STR[k][this.lang === 'hi' ? 1 : 0]; return s.replace(/\{(\w+)\}/g, (_, a) => x[a]); }
  get page() { return this.o.page(this.r); }
  get lang() { return this.o.lang(this.r); }
  get quick() { return this.o.still(this.r); }
  count(r) { const e = r.querySelector('[data-tour=meta]'), m = e && (e.dataset.n || (e.textContent.match(/(\d+)\s*(?:publication|प्रकाशन)/) || [])[1]); return +m || 0; }
  owners(r) { const e = r.querySelector('[data-tour=meta]'); return e && +e.dataset.owners || 0; }                            // independent publishers, when the page says
  get spot() { return !!this.on && this.on.look === 'spot'; }
  get k() { const w = this.r.offsetWidth; return w ? this.r.getBoundingClientRect().width / w || 1 : 1; }  // scale, for zoomed previews
  size() { const vv = window.visualViewport; return this.sc ? { w: this.r.clientWidth, h: this.r.clientHeight } : { w: document.documentElement.clientWidth, h: vv ? Math.min(innerHeight, vv.height * vv.scale) : innerHeight }; }
  box4(els, text) {
    if (!els.length) return null; const o = this.sc ? this.r.getBoundingClientRect() : { left: 0, top: 0 }, k = this.sc ? this.k : 1, b = els.map(e => { if (!text) return e.getBoundingClientRect(); const g = document.createRange(); g.selectNodeContents(e); return g.getBoundingClientRect(); }).filter(b => b.width && b.height); if (!b.length) return null;
    const l = Math.min(...b.map(b => b.left)), t = Math.min(...b.map(b => b.top)), r = Math.max(...b.map(b => b.right)), d = Math.max(...b.map(b => b.bottom));
    return { l: (l - o.left) / k, t: (t - o.top) / k, r: (r - o.left) / k, b: (d - o.top) / k };
  }
  /* the space between the sticky header and the bottom bar */
  room(step) {
    const s = this.size(); let t = 0, b = s.h;
    if (!(step && step.header)) this.o.header(this.r).forEach(e => { const q = this.box4([e]); if (q && q.t < 90 && q.b > 0 && q.b < s.h / 3) t = Math.max(t, q.b); });
    this.o.footer(this.r).forEach(e => { const q = this.box4([e]); if (q && q.t > s.h / 2 && q.b > s.h - 180 && !(step && step.at(this.r, this).some(t => e.contains(t)))) b = Math.min(b, q.t); });
    return { ...s, t, b };
  }
  inView(b, part = .6, step) { if (!b) return false; const m = this.room(step), h = Math.min(b.b, m.b) - Math.max(b.t, m.t); return h >= Math.min(b.b - b.t, m.b - m.t) * part && b.r > 0 && b.l < m.w; }
  /* a story on screen with three or more publications, not about death or violence. The words are ringed when the photo fills the screen. */
  tile() {
    const m = this.room();
    for (const a of ALL(this.r, '[data-tour=story]')) {
      if (this.o.sensitive(a) || this.o.tileCount(a) < 3) continue; const t = a.querySelector('.ux') || a, b = this.box4([a]); if (!b) continue;
      const pick = [b.b - b.t < (m.b - m.t) * .55 && [a], [t], ALL(t, '.hd,.mt1')].find(e => e && e.length && this.inView(this.box4(e), .95)); if (pick) return pick;
    }
    if (this.spot || this.any) { const a = ALL(this.r, '[data-tour=story]').find(a => !this.o.sensitive(a) && this.o.tileCount(a) > 2 && a.getClientRects().length); if (a) return [a.querySelector('.ux') || a]; }   // Spotlight may go to the first one
    return this.held && this.held.every(e => e.isConnected) ? this.held : [];
  }

  /* ---------- the layer ---------- */
  build() {
    const d = this.el = document.createElement('div'); d.className = 'qt' + (this.sc ? '' : ' fixed'); d.hidden = true;
    d.innerHTML = `<div class="qt-s" hidden></div><div class="qt-r"></div><svg class="qt-a" aria-hidden="true"><path class="k"></path><path class="l"></path></svg>
<section class="qt-n" role="dialog" aria-labelledby="qt-h" aria-describedby="qt-b qt-w"><h2 class="qt-h" id="qt-h" tabindex="-1"></h2><p class="qt-b" id="qt-b"></p><p class="vh" id="qt-w"></p><div class="qt-c"><span class="qt-d" role="img"></span><button class="q" data-a="skip"></button><button data-a="back"></button><button class="g" data-a="next"></button></div><button class="qt-x" data-a="close"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M5 5 L19 19 M19 5 L5 19"></path></svg></button></section><p class="vh" role="status" aria-live="polite"></p>`;
    this.r.insertBefore(d, this.r.firstChild);
    this.$ = q => d.querySelector(q); this.n = this.$('.qt-n'); this.ring = this.$('.qt-r'); this.arw = this.$('.qt-a'); this.say = this.$('[role=status]');
  }
  wire() {
    const L = this.off = [], on = (t, e, f, o) => { t.addEventListener(e, f, o); L.push(() => t.removeEventListener(e, f, o)); };
    on(this.el, 'click', e => { const b = e.target.closest('[data-a]'); if (b) this.act(b.dataset.a); else if (e.target.matches('.qt-s')) this.act('close'); });
    on(window, 'keydown', e => { this.touched = performance.now(); this.key(e); }, true);
    ['pointerdown', 'wheel', 'touchmove'].forEach(t => on(this.r, t, () => { this.touched = performance.now(); if (this.auto && t !== 'pointerdown') this.halt(); }, { passive: true }));
    on(document, 'visibilitychange', () => { if (!document.hidden) this.refresh(); });
    on(window, 'pagehide', () => { if (this.on) this.leave(); }); on(window, 'pageshow', e => { if (e.persisted) { this.memo = this.read(); this.refresh(); } });
    on(this.sc || window, 'scroll', () => this.scrolled(), { passive: true });
    on(window, 'resize', () => this.moved()); if (window.visualViewport) { on(visualViewport, 'resize', () => this.moved()); on(visualViewport, 'resize', () => { if (visualViewport.scale > 1.15 && this.page === 'story') this.hint('text'); }); }
    on(window, 'storage', e => { if (e.key !== KEY) return; this.memo = this.read(); this.setting(); if (this.on && !this.spot && this.ended) this.end('left'); });
    on(this.r, 'click', e => this.clicked(e), true);
    on(this.r, 'scroll', e => { if (e.target.matches && e.target.matches('[data-rail]')) { this.rails(); this.used('rail'); if (this.on && this.on.hint === 'rail') this.end('used'); } }, true);
    const mo = new MutationObserver(l => { if (l.some(m => !this.el.contains(m.target) && m.target !== this.el)) { clearTimeout(this.mt); this.mt = setTimeout(() => this.refresh(), 60); } });
    mo.observe(this.r, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'lang'] }); if (!this.r.contains(document.documentElement)) mo.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'lang'] });   // Paksh keeps its view and language on <html>
     L.push(() => mo.disconnect());
    if (window.ResizeObserver) { const ro = new ResizeObserver(() => this.moved()); ro.observe(this.r); L.push(() => ro.disconnect()); }
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => this.moved());
  }
  destroy() { this.on = null; this.off.forEach(f => f()); clearTimeout(this.wt); clearTimeout(this.mt); clearTimeout(this.it); cancelAnimationFrame(this.raf); this.el.remove(); this.inert(false); }

  /* ---------- "Take a quick tour" ---------- */
  start() {
    if (this.on) this.end('left'); this.did_view = false; if (!this.ended) { this.memo.end = 'manual'; this.save(); }                            // an earlier Skip stays in force
    const p = this.page; if (p !== 'gaps' && STEPS[p] && this.fit(p) && this.list(p).length) { this.want = { to: p, t: this.o.now() }; clearTimeout(this.wt); this.begin(); return true; }
    return this.travel(this.o.link(this.r, 'home'), 'home');
  }
  /* follow one of the site's own links, and carry on there. Only ever from a button that says so. */
  travel(a, to) {
    if (!a) return false; const w = { to, from: this.page, t: this.o.now(), v: this.did_view }, kept = this.stash(GO, JSON.stringify(w)), h = a.getAttribute('href'); this.want = w;
    if (!kept && h && !h.includes('#')) { a.setAttribute('href', h + HASH); a.click(); a.setAttribute('href', h); } else a.click();
    return true;
  }
  /* what the last button does, when Spotlight can carry on to another page */
  onward() {
    const o = this.on; if (!o || !this.spot || o.i < o.L.length - 1) return null;
    if (o.part === 'home') { const e = (this.held || [])[0] || this.tile()[0], a = e && e.closest('[data-tour=story]'); return a && { a, to: 'story', k: 'openS' }; }
    if (o.part === 'story') { const a = this.o.link(this.r, 'gaps'); return a && { a, to: 'gaps', k: 'openG' }; }
    return null;
  }

  /* ---------- when to begin ---------- */
  refresh() {
    const p = this.page, l = this.lang; if (p !== this.lastPage) { this.lastPage = p; this.hinted = this.read60 = this.counted = false; this.held = null; if (this.on && this.on.part !== p) this.leave(); }
    this.rails(); this.setting();
    if (this.on) {
      if (this.on.wait) return;
      if (this.o.blocked(this.r)) return this.pause(true);
      if (this.paused) this.pause(false);
      if (l !== this.drawn) { this.draw(); }
      return this.moved();
    }
    clearTimeout(this.wt); this.wt = setTimeout(() => this.begin(), this.want ? 300 : this.o.delay);
  }
  get ended() { return /^(skip|close|manual)$/.test(this.memo.end); }
  fit(p) { return !(p === 'story' && this.r.querySelector('.art[data-sens]')); }                                             // never over a story about death or violence
  /* is the reader in the middle of something? */
  busy() { const a = document.activeElement, sel = window.getSelection && String(getSelection()); return document.hidden || !!sel || !!(a && a.matches('input,textarea,select,[contenteditable]')); }
  reading() { return this.page === 'story' && this.top > this.size().h * .4 && this.o.body(this.r).some(e => this.inView(this.box4([e]), .3)); }
  begin() {
    if (this.on || this.o.blocked(this.r)) return; const p = this.page, w = this.want;
    if (w) {                                                                                                                 // asked for: Spotlight
      if (Math.abs(this.o.now() - w.t) > 60e3) this.want = null;
      else if (p === 'none' || p === w.from && w.to !== w.from) return;                                                      // still loading
      else { this.want = null; if (w.v) this.did_view = true; if (w.to && w.to !== p || !STEPS[p] || !this.fit(p)) return; this.any = true; let L = this.list(p); this.any = false; if (p === 'story' && this.did_view) L = L.filter(s => s.id !== 'view'); return L.length ? this.open(p, L, 0, 'spot') : undefined; }
    }
    if (!this.o.auto || !this.db || this.o.quiet(this.r)) return;                                                            // no storage: only from Settings
    const rest = this.o.delay - (performance.now() - this.touched); if (rest > 0) { clearTimeout(this.wt); this.wt = setTimeout(() => this.begin(), rest); return; }
    if (this.busy()) return; const v = this.visit();
    if (!STEPS[p] || this.ended || this.memo.seen[p]) return this.tips();
    if (v.shown && !this.carry() || !this.fit(p) || p === 'story' && this.top > this.size().h * .4) return;                    // one introduction in a visit, and never into the text
    const L = this.list(p).filter(s => s.id !== 'view' || !this.memo.did.view), i = L.findIndex(s => this.inView(this.box4(s.at(this.r, this))));
    if (i === 0) this.open(p, L, 0, 'note');
  }
  list(p) { return (STEPS[p] || []).filter(s => s.at(this.r, this).length); }
  open(part, L, i, look) {
    if (look === 'note') { this.memo.seen[part] = 1; this.visit().shown = 1; this.save(); }                                    // recorded at first sight, so a reload never repeats it
    this.on = { part, L, i, look, was: [], from: this.top, moved: null }; this.el.classList.remove('hint'); this.from = document.activeElement;
    if (look === 'spot') { this.go(0); this.focus(); } else this.show();
  }

  /* ---------- draw one step ---------- */
  get step() { return this.on && (this.on.hint ? HINTS[this.on.hint] : this.on.L[this.on.i]); }
  show(jump) {
    const h = this.el, had = this.n.contains(document.activeElement); if (h.hidden) { h.hidden = false; h.classList.add('still'); this.draw(); this.place(); void h.offsetWidth; h.classList.remove('still'); } else { this.draw(); this.place(); }
    if (!this.on) return;                                                                                                     // a tip found no room
    if (this.step && this.step.header) { this.o.showHeader(this.r); setTimeout(() => this.moved(), 230); }
    this.inert(this.spot);
    if (had || this.spot) this.hold();
    if (!this.on.hint && !this.memo.did[this.step.id]) { this.memo.did[this.step.id] = 1; this.save(); } if (this.spot && this.step.id === 'view') this.did_view = true;
    this.say.textContent = ''; setTimeout(() => { if (this.on) this.say.textContent = [this.on.hint ? '' : this.w('tour') + '.', this.$('.qt-h').textContent, this.$('.qt-b').textContent].filter(Boolean).join(' '); }, 80);
  }
  draw() {
    const o = this.on, s = this.step, B = k => this.$(`[data-a=${k}]`), last = !o.hint && o.i === o.L.length - 1, solo = !o.hint && o.L.length === 1, spot = this.spot; this.drawn = this.lang;
    this.el.lang = o.hint && s.other ? (this.lang === 'hi' ? 'en' : 'hi') : this.lang; const f = k => typeof k === 'function' ? k(this.r, this) : k;
    this.el.classList.toggle('spot', spot); this.$('.qt-x').setAttribute('aria-label', this.w('close')); this.$('.qt-s').hidden = !spot; this.ring.classList.toggle('dim', spot);
    const d = this.$('.qt-d'), on = o.hint ? null : this.onward(); d.hidden = !!(o.hint || solo); B('back').hidden = !!(o.hint || !o.i || !o.was.length); B('next').hidden = !!o.hint; B('skip').hidden = !o.hint && last && !on;
    if (o.hint) { this.$('.qt-h').textContent = this.w(f(s.t)); this.$('.qt-b').textContent = ''; this.$('#qt-w').textContent = ''; B('skip').textContent = this.w('hOff'); return; }
    this.$('.qt-h').textContent = this.w(f(s.h)); this.$('.qt-b').textContent = this.w(f(s.b));
    const t = s.at(this.r, this)[0], n = t && (t.querySelector('[role=img][aria-label]') || t), nm = n ? (n.getAttribute('aria-label') || n.textContent).replace(/\s+/g, ' ').trim().slice(0, 140) : ''; this.$('#qt-w').textContent = nm ? this.w('at') + ': ' + nm : '';
    d.setAttribute('aria-label', this.w('step', { i: o.i + 1, t: o.L.length })); d.innerHTML = o.L.map((_, i) => `<i class="${i <= o.i ? 'o' : ''}"></i>`).join('');
    o.far = !last && !spot && this.isFar(o.L[o.i + 1]);
    B('back').textContent = this.w('back'); B('skip').textContent = this.w('skip'); B('next').textContent = this.w(on ? on.k : o.far ? 'keep' : solo ? 'got' : last ? (o.part === 'home' ? 'start' : 'keep') : 'next');
  }

  /* ---------- placing: ring, note, arrow ---------- */
  moved() { if (!this.on || this.paused || this.on.wait) return; cancelAnimationFrame(this.raf); this.raf = requestAnimationFrame(() => { this.el.classList.add('still'); this.place(); cancelAnimationFrame(this.r2); this.r2 = requestAnimationFrame(() => this.el.classList.remove('still')); }); }
  place() {
    const o = this.on, s = this.step; if (!s) return; const els = s.at(this.r, this);
    if (!els.length) return this.lost();
    if (o.part === 'home' && s.id === 'feed') this.held = els;
    const m = this.room(s), b = this.box4(els, s.text), hint = !!o.hint, spot = this.spot, small = m.w < 700 || m.h < 480, dock = !hint && (small || spot); this.el.classList.toggle('dock', dock && small); this.el.classList.toggle('hint', hint);
    if (!b) return this.lost();
    /* ring, kept inside the screen */
    const p = hint ? 0 : s.id === 'view' ? -6 : PAD, g = hint ? 0 : 8, R = b && { l: Math.max(g, b.l - p), t: Math.max((s.header ? 0 : m.t + g), b.t - p), r: Math.min(m.w - g, b.r + p), b: Math.min(m.b - g, b.b + p) }, seen = R.b - R.t > 12 && R.r - R.l > 12;
    this.ring.classList.toggle('on', seen && !hint); if (R && seen) { const q = this.ring.style; q.transform = `translate(${R.l}px,${R.t}px)`; q.width = R.r - R.l + 'px'; q.height = R.b - R.t + 'px'; }
    if (R && !hint) { R.l -= 8; R.t -= 8; R.r += 8; R.b += 8; }
    /* note */
    const n = this.n; n.style.maxHeight = ''; const W = n.offsetWidth, foot = parseFloat(getComputedStyle(this.r).getPropertyValue('--safe-b')) || 0; let H = n.offsetHeight, x, y, side = '';
    if (dock) {
      const lim = Math.round((m.b - m.t) * (small ? .56 : .5)); if (H > lim) { n.style.maxHeight = lim + 'px'; H = lim; }
      const e = spot ? 0 : EDGE, lo = m.b - H - e - foot, hi = m.t + e, cut = t => R ? Math.max(0, Math.min(R.b, t + H) - Math.max(R.t, t)) : 0;
      x = (m.w - W) / 2; const up = !spot && cut(hi) < cut(lo); y = up ? hi : lo; side = up ? 'b' : 't'; if (s.header && !spot && R.b + 26 + H < m.b) { y = R.b + 26; side = 't'; }
      if (!spot && cut(y) > 0) { const over = v => Math.max(0, Math.min(R.r, v + W) - Math.max(R.l, v)); x = [x, m.w - W - e, e].sort((a, b) => over(a) - over(b))[0]; }   // still touching the target: slide to the free side
    } else {
      const heads = ALL(this.r, 'h1:not(.logo),h2,h3,.hd').filter(e => !this.el.contains(e) && !els.some(t => t.contains(e))).map(e => this.box4([e], true)).filter(q => q && q.b > m.t && q.t < m.b), G = hint ? 12 : GAP, text = ALL(this.r, 'main p,main li,button,.mt1').filter(e => !this.el.contains(e) && !els.some(t => t.contains(e))).map(e => this.box4([e], true)).filter(q => q && q.b > m.t && q.t < m.b), lap = (a, c) => Math.max(0, Math.min(a.r, c.r) - Math.max(a.l, c.l)) * Math.max(0, Math.min(a.b, c.b) - Math.max(a.t, c.t));
      const cx = Math.min(Math.max((R.l + R.r) / 2 - W / 2, 12), m.w - W - 12), cy = Math.min(Math.max(R.t + Math.min(R.b - R.t, 260) / 2 - H / 2, m.t + 12), m.b - H - 12), xl = Math.max(12, Math.min(R.l, m.w - W - 12)), xr = Math.max(12, Math.min(R.r - W, m.w - W - 12));
      const past = Math.max(R.r + G, ...heads.filter(h => h.b > R.t - H && h.t < R.b && h.l < R.r + W).map(h => h.r + 22)), C = [['t', cx, R.b + G], ['t', xl, R.b + G], ['t', xr, R.b + G], ['l', R.r + G, cy], ['l', R.r + G, Math.min(R.t, m.b - 8 - H)], ['l', past, cy], ['r', R.l - G - W, cy], ['r', R.l - G - W, Math.min(R.t, m.b - 8 - H)], ['b', cx, R.t - G - H], ['b', xl, R.t - G - H], ['b', xr, R.t - G - H]].map(([s, x, y], i) => { const a = { l: x, t: y, r: x + W, b: y + H }, fit = x >= 8 && y >= (s === 't' ? m.t : m.t + 8) && x + W <= m.w - 6 && y + H <= m.b - 8; return { s, x, y, c: (fit ? 0 : 1e9) + lap(a, R) * 50 + heads.reduce((z, h) => z + lap(a, h), 0) * 12 + text.reduce((z, h) => z + lap(a, h), 0) + i * 400 }; }).sort((a, b) => a.c - b.c)[0];
      if (hint && (C.c >= 1e9 || heads.some(h => lap({ l: C.x, t: C.y, r: C.x + W, b: C.y + H }, h)))) return this.end('nofit');   // a tip never covers a headline
      if (C.c < 1e9) { x = C.x; y = C.y; side = C.s; } else { x = m.w - W - 16; y = m.b - H - 16; side = lap({ l: x, t: y, r: x + W, b: y + H }, R) ? 'none' : 'far'; }
    }
    if (!seen) { if (n.contains(document.activeElement)) this.kept = document.activeElement; this.n.classList.remove('on'); this.n.style.visibility = 'hidden'; this.arw.classList.remove('on'); return; }
    n.style.visibility = ''; if (this.kept || this.spot) { const k = this.kept; this.kept = null; if (k && k.isConnected) k.focus({ preventScroll: true }); this.hold(); }   // hidden while the header slid in: the keyboard keeps its place
    const first = !n.classList.contains('on'), mv = first && !this.quick && !this.el.classList.contains('still') ? (side === 'b' ? -8 : 8) : 0;
    if (first && !this.quick) { n.style.transition = 'none'; n.style.transform = `translate(${x}px,${y + (side === 'b' ? -8 : 8)}px)`; void n.offsetWidth; n.style.transition = ''; }
    n.style.transform = `translate(${x}px,${y}px)`; n.classList.add('on');
    this.arrow(R, { l: x, t: y, r: x + W, b: y + H }, side, m);
    if (s.header && !hint && !spot && side === 't' && !this.arw.classList.contains('on')) n.style.transform = `translate(${x}px,${R.b + 4}px)`;   // no room for an arrow: touch the ring instead
  }
  /* one straight arrow between the note and the ring. Left out when it would cross a control or a headline. */
  arrow(R, N, side, m) {
    let a = null; const mid = (l1, r1, l2, r2) => { const l = Math.max(l1, l2), r = Math.min(r1, r2); return r - l > 28 ? (l + r) / 2 : null; };
    if (R) {
      if (side === 't' || side === 'b' || side === 'far') { const x = mid(R.l, R.r, N.l + 14, N.r - 14), dn = N.t >= R.b; if (x != null) a = dn ? [x, N.t - 4, x, R.b + 3] : N.b <= R.t ? [x, N.b + 4, x, R.t - 3] : null; }
      if (side === 'l' || side === 'r') { const y = mid(R.t, R.b, N.t + 14, N.b - 14); if (y != null) a = N.l >= R.r ? [N.l - 4, y, R.r + 3, y] : [N.r + 4, y, R.l - 3, y]; }
    }
    if (this.on.hint) {   // tips have a small notch in place of an arrow
      const v = side === 't' || side === 'b', c = v ? Math.min(Math.max((R.l + R.r) / 2, N.l + 14), N.r - 14) : Math.min(Math.max((R.t + R.b) / 2, N.t + 14), N.b - 14), e = { t: N.t, b: N.b, l: N.l, r: N.r }[side], u = side === 't' || side === 'l' ? -1 : 1;
      this.arw.classList.add('on'); return this.arw.querySelectorAll('path').forEach(p => p.setAttribute('d', v ? `M${c - 9} ${e - u}L${c} ${e + u * 9}L${c + 9} ${e - u}Z` : `M${e - u} ${c - 9}L${e + u * 9} ${c}L${e - u} ${c + 9}Z`));
    }
    if (a) { const L = Math.abs(a[0] - a[2]) + Math.abs(a[1] - a[3]); if (L < 14 || L > (a[1] === a[3] ? 420 : 150) || this.crosses(a)) a = null; }
    this.arw.classList.toggle('on', !!a); if (!a) return;
    const [x1, y1, x2, y2] = a, v = x1 === x2, u = v ? Math.sign(y2 - y1) : Math.sign(x2 - x1), z = 7, d = `M${x1} ${y1}L${x2} ${y2}` + (v ? `M${x2 - z} ${y2 - u * z}L${x2} ${y2}L${x2 + z} ${y2 - u * z}` : `M${x2 - u * z} ${y2 - z}L${x2} ${y2}L${x2 - u * z} ${y2 + z}`);
    this.arw.querySelectorAll('path').forEach(p => p.setAttribute('d', d));
  }
  crosses([x1, y1, x2, y2]) {
    const l = Math.min(x1, x2) - 6, r = Math.max(x1, x2) + 6, t = Math.min(y1, y2) + 2, b = Math.max(y1, y2) - 2, T = this.step.at(this.r, this);
    return ALL(this.r, 'button,input,select,nav a,.hd,main p').some(e => { if (this.el.contains(e) || T.some(t => t.contains(e) || e.contains(t))) return false; const q = this.box4([e], true); return q && q.l < r && q.r > l && q.t < b && q.b > t; });
  }

  /* ---------- moving between steps ---------- */
  act(a) {
    const o = this.on; if (!o) return;
    if (o.hint) { if (a === 'skip' || a === 'close') { this.memo.tips = false; this.save(); this.setting(); } return this.end('hint'); }
    if (a === 'skip' || a === 'close') return this.end(a);
    if (a === 'back') { const w = o.was.pop(); return this.go(w.i, w.y); }
    if (!this.spot) this.carry(true);                                                                                        // the reader chose to continue
    this.trim(); const on = this.onward(); if (on) { this.end('travel'); this.travel(on.a, on.to); return; }
    if (o.i >= o.L.length - 1) return this.end('done');
    const nx = o.L[o.i + 1]; if (o.far && !nx.header) { o.i++; o.wait = true; o.was = []; return this.hide(); }                  // too far to carry anyone: it appears when they get there
    o.was.push({ i: o.i, y: this.top }); this.go(o.i + 1);
  }
  hide() { const el = this.el; this.$('.qt-s').hidden = true; const had = el.contains(document.activeElement); [this.n, this.ring, this.arw].forEach(e => e.classList.remove('on')); this.say.textContent = ''; setTimeout(() => { if (!this.on || this.on.wait) el.hidden = true; }, this.quick ? 0 : 160); if (had) this.refocus(); }
  refocus() { const f = this.from, t = f && f !== document.body && f.isConnected && !f.closest('.qt') && f.getClientRects().length ? f : this.r.querySelector('[data-focus],h1,main'); if (t) { if (!t.matches('a,button,input,[tabindex]')) t.setAttribute('tabindex', '-1'); t.focus({ preventScroll: true }); } }
  /* forget steps whose target has gone since the tour began */
  trim() { const o = this.on, cur = o.L[o.i]; o.L = o.L.filter((s, i) => i <= o.i || s.at(this.r, this).length); o.i = o.L.indexOf(cur); }
  /* where the page must be for this step to be comfortable */
  aim(s) {
    const b = this.box4(s.at(this.r, this)); if (!b) return null; const m = this.room(s), small = m.w < 700 || m.h < 480, H = this.n.offsetHeight, free = small || this.spot ? m.b - m.t - H - 30 : m.b - m.t, h = b.b - b.t;
    const pad = small || this.spot ? Math.max(26, Math.min((free - h) / 2, 90)) : Math.min(H + 70, Math.max(26, free - h - 40)); return b.t < m.t + 16 || b.b > m.t + free - 16 ? this.top + b.t - m.t - pad : this.top;
  }
  isFar(s) { if (s.header) return false; const y = this.aim(s); return y != null && Math.abs(y - this.top) > this.size().h * FAR; }
  go(i, y) {
    const o = this.on; o.i = i; const s = this.step; if (this.el.hidden) { this.el.hidden = false; this.el.classList.toggle('dock', this.room().w < 700); } if (s.header) { this.o.showHeader(this.r); return this.show(); }
    let to = y; if (to === undefined) { this.draw(); to = this.aim(s); if (to == null) return this.lost(); }
    if (o.moved == null || Math.abs(this.top - o.moved) > 4) o.from = this.top;                                               // remember the reader's own place
    this.scrollTo(to, () => { if (this.on === o) { o.moved = this.top; this.show(); } });
  }
  get top() { return this.sc ? this.sc.scrollTop : window.scrollY; }
  set top(v) { if (this.sc) this.sc.scrollTop = v; else window.scrollTo(window.scrollX, v); }
  /* short trips glide for 200 ms. Longer ones, and reduced motion, fade and jump. */
  scrollTo(y, then = () => {}) {
    const a = this.top, m = this.size(), max = (this.sc ? this.sc.scrollHeight : document.documentElement.scrollHeight) - m.h; y = Math.max(0, Math.min(max, y)); const d = y - a, my = this.trip = {}; this.auto = true;
    const done = () => { this.auto = false; if (this.trip === my) then(); }; if (Math.abs(d) < 2) return done();
    if (this.quick) { this.top = y; return requestAnimationFrame(done); }
    this.ring.classList.remove('on'); this.arw.classList.remove('on');
    if (Math.abs(d) > m.h * FAR) { this.n.classList.remove('on'); setTimeout(() => { if (this.trip !== my) return; this.top = y; requestAnimationFrame(done); }, 120); return; }
    const t0 = performance.now(), run = t => { if (this.trip !== my) return; const p = Math.min(1, (t - t0) / 200), e = 1 - Math.pow(1 - p, 3); this.top = a + d * e; p < 1 ? requestAnimationFrame(run) : done(); }; requestAnimationFrame(run);
  }
  halt() { this.trip = null; this.auto = false; if (this.on) { this.on.moved = null; this.show(); } }                             // the reader's hand always wins
  /* the reader is scrolling: nothing chases. The note leaves with its target and returns with it. */
  scrolled() {
    if (this.on && !this.auto) this.moved(); clearTimeout(this.it); this.touched = this.auto ? this.touched : performance.now(); this.it = setTimeout(() => this.idle(), this.o.delay);
    if (this.page === 'story') { const h = (this.sc || document.documentElement).scrollHeight - this.size().h; if (h > 0 && this.top / h > .55 && !this.counted) this.read60 = true; }
  }
  idle() {
    if (!this.on) return this.begin(); const o = this.on, see = p => this.inView(this.box4(this.step.at(this.r, this)), p, this.step);
    if (o.hint) { if (!see(.3)) this.end('left'); return; }
    if (o.wait && !this.o.blocked(this.r) && !this.busy() && see(.6)) { o.wait = false; o.moved = null; this.show(); }
  }
  lost() { const o = this.on; if (!o || this.trip && this.auto) return; if (o.hint) return this.end('left'); const i = o.L.findIndex((s, i) => i > o.i && s.at(this.r, this).length && (s.header || this.spot || this.inView(this.box4(s.at(this.r, this))))); if (i > 0) { o.L.splice(o.i, i - o.i); this.spot ? this.go(o.i) : this.show(); } else this.end('gone'); }
  pause(v) { this.paused = v; this.el.hidden = v; if (v) this.inert(false); else if (this.on) this.show(); }
  leave() { this.end('left'); }
  /* skip, close: nothing appears by itself again. left, gone: this part counts as seen, nothing more. */
  end(why) {
    const o = this.on; if (!o) return; const spot = this.spot, el = this.el, back = /^(done|skip|close)$/.test(why) && o.moved != null && Math.abs(this.top - o.moved) < 4 && Math.abs(o.from - o.moved) > 2 ? o.from : null; if (!o.wait) this.hide(); this.on = null; this.trip = null; this.auto = false; this.paused = false;
    if (o.hint) { if (why === 'nofit') { delete this.memo.hint[o.hint]; if (this.memo.s) this.memo.s.shown = 0; } }
    else { if (why === 'skip' || why === 'close') { this.memo.end = why; this.memo.tips = false; this.carry(false); this.setting(); } this.hinted = true; } this.save();
    this.inert(false); if (spot && why !== 'travel') this.refocus();
    if (back != null) this.scrollTo(back);                                                                                   // the page returns to where the reader was
    this.o.onEnd && this.o.onEnd(why);
  }

  /* ---------- keyboard, focus ---------- */
  /* the first step has no Back, and Safari does not focus a button that is clicked: the keyboard goes to Next, never out of the note */
  hold() { const a = document.activeElement; if (this.on && !this.kept && this.n.style.visibility !== 'hidden' && !(this.n.contains(a) && a.getClientRects().length)) this.$('[data-a=next]').focus({ preventScroll: true }); }
  focus() { setTimeout(() => { if (this.on) this.$('.qt-h').focus({ preventScroll: true }); }, 30); }
  key(e) {
    if (this.o.keys === false || !this.on || this.on.wait || this.paused || this.o.blocked(this.r)) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); return this.act('close'); }
    if (e.key === 'Tab' && this.spot) { const f = ALL(this.n, 'button').filter(b => b.getClientRects().length), a = document.activeElement; if (e.shiftKey ? a === f[0] || !f.includes(a) : a === f[f.length - 1] || !this.n.contains(a)) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); } }
  }
  inert(v) { this.n && (v ? this.n.setAttribute('aria-modal', 'true') : this.n.removeAttribute('aria-modal')); if (v) { if (!this.mute) (this.mute = [...this.r.children].filter(c => c !== this.el && !c.inert)).forEach(c => { c.inert = true; }); } else if (this.mute) { this.mute.forEach(c => { c.inert = false; }); this.mute = null; }   // only what the tour itself switched off: an open sheet keeps the page behind it off
    if (this.sc) this.sc.style.overflowY = v ? 'hidden' : ''; }

  /* ---------- hints: one a page, one at a time, each shown once ---------- */
  used(k) { if (!this.memo.hint[k]) { this.memo.hint[k] = 1; this.save(); } }
  clicked(e) {
    const t = e.target, h = t.closest && t.closest('[data-tour]'); if (t.closest && t.closest('[data-tour-open]')) { e.preventDefault(); this.start(); return; }
    if (t.closest && t.closest('[data-tour-tips]')) { this.hints(!this.memo.tips); return; }
    if (h) { const k = { save: 'save', share: 'share', text: 'text', lang: 'lang', originals: 'orig' }[h.dataset.tour]; if (k) this.used(k); const o = this.on; if (o && !o.hint && this.step && this.step.id === 'view' && h.dataset.tour === 'view') { this.end('used'); } if (o && o.hint) this.end('used'); if (k === 'text' && this.page === 'story') this.wantPrefs = true; }
  }
  tips() {
    if (!HINTS.lang || this.hinted || !this.memo.tips || !this.db || this.memo.s && this.memo.s.shown || this.reading()) return; const p = this.page, nl = (navigator.languages || [navigator.language || '']).map(l => l.slice(0, 2));
    if ((p === 'home' || p === 'story') && !this.memo.hint.lang && this.top < 40 && (this.lang === 'en' ? nl[0] === 'hi' : !nl.includes('hi') && nl[0] === 'en')) return this.hint('lang');
    if (p === 'story') {
      if (this.wantPrefs) { this.wantPrefs = false; return this.hint('prefs'); } const vis = k => this.inView(this.box4(HINTS[k].at(this.r, this)), .6, HINTS[k]);
      if (this.read60 && vis('orig') && !this.memo.hint.orig) return this.hint('orig');
      if (this.read60) { this.memo.n = (this.memo.n || 0) + 1; this.save(); this.read60 = false; this.counted = true; if (this.memo.n >= 2 && !this.memo.hint.save) return this.hint('save'); if (this.memo.n >= 4) return this.hint('share'); }
    }
    if (p === 'home') { this.rail = ALL(this.r, '.rl [data-rail]').find(r => r.dataset.qtMore && this.inView(this.box4([r]), .8)); if (this.rail && matchMedia('(pointer:coarse)').matches) return this.hint('rail'); }
  }
  hint(k) { if (!HINTS[k] || this.on || this.hinted || !this.memo.tips || this.memo.hint[k] || !this.db || !this.o.auto || this.o.blocked(this.r) || this.o.quiet(this.r) || this.busy() || this.reading() || this.visit().shown || !this.fit(this.page)) return; const b = this.box4(HINTS[k].at(this.r, this)); if (!this.inView(b, .6, HINTS[k])) return; this.hinted = true; this.memo.hint[k] = 1; this.memo.s.shown = 1; this.save(); this.on = { hint: k, was: [], part: this.page }; this.show(); }
  hints(v) { this.memo.tips = v; if (v) this.memo.hint = {}; this.save(); this.setting(); }
  setting() { const b = this.r.querySelector('[data-tour-tips]'); if (b) { const v = String(!!this.memo.tips); if (b.getAttribute('aria-checked') !== v) b.setAttribute('aria-checked', v); } }
  /* fade the edge of a row while more continues beyond it */
  rails() { if (HINTS.rail) ALL(this.r, '[data-rail]').forEach(r => { const m = r.scrollWidth - r.clientWidth, v = m > 10 ? [r.scrollLeft > 6 ? 'l' : '', r.scrollLeft < m - 6 ? 'r' : ''].filter(Boolean).join(' ') : ''; if ((r.dataset.qtMore || '') !== v) v ? r.dataset.qtMore = v : delete r.dataset.qtMore; }); }

  /* for the preview and tests: show one step now */
  force(id, look = 'note') { const p = this.page; this.any = true; const L = this.list(p), i = L.findIndex(s => s.id === id); this.any = false; if (HINTS[id]) { this.on = { hint: id, was: [], part: p }; if (id === 'rail') this.rail = ALL(this.r, '.rl [data-rail]').find(r => r.dataset.qtMore); const b = this.box4(HINTS[id].at(this.r, this)); if (b && !HINTS[id].header && !this.o.footer(this.r).some(f => f.contains(HINTS[id].at(this.r, this)[0]))) this.top = this.top + b.t - this.size().h * (id === 'rail' ? .12 : .4); return this.show(); } if (i < 0) return; this.on = { part: p, L, i, look, was: i ? [{ i: 0, y: 0 }] : [], from: 0, moved: null }; i || look === 'spot' || !this.inView(this.box4(this.step.at(this.r, this), this.step.text)) ? this.go(i) : this.show(); }
}
export const mount = o => { const r = o.root; if (r.pakshTour) r.pakshTour.destroy(); return r.pakshTour = new Tour(o); };
