/* The section bar. Ordinary links in a box that scrolls sideways by itself. This adds arrows where a mouse, a keyboard or assistive input needs them,
   fades on the side that holds more, and the current section in view. Any number of sections. No framework, no request, no polling.
   Without this file the bar still scrolls and every link works. */
export const RAIL = { zone: 64, fade: 28, slack: 2, ms: 220, part: .75, near: 24, key: 'paksh:rail', keep: 20 };
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), big = r => Math.max(0, r.full - r.width);
/* which sides hold more: none, left, right, both */
export const edges = r => { const l = r.at > RAIL.slack, k = r.at < big(r) - RAIL.slack; return l && k ? 'both' : l ? 'left' : k ? 'right' : 'none'; };
/* where the bar should be so that one link is whole and clear of the fades. Does not move when it already is */
export const reveal = (r, a, pad) => {
  const m = big(r), at = clamp(r.at, 0, m), L = at > RAIL.slack ? pad : 0, R = at < m - RAIL.slack ? pad : 0; if (a.left - at >= L && a.left + a.size - at <= r.width - R) return at;
  return clamp(Math.round(a.size > r.width - 2 * pad ? a.left - pad : a.left + a.size / 2 - r.width / 2), 0, m);
};
/* one press of an arrow: about three quarters of what can be read, landing on the start of a section. Never jumps over one */
export const step = (r, items, dir, pad = RAIL.zone) => {
  const m = big(r), at = clamp(r.at, 0, m), inner = Math.max(60, r.width - 2 * pad), goal = at + dir * inner * RAIL.part, stops = items.map(i => i.left - pad); let to = null;
  if (dir > 0) { const cut = items.find(i => i.left + i.size > at + r.width - pad + 1), lim = cut ? cut.left - pad : m; for (const s of stops) if (s > at + RAIL.near && s <= lim && (to === null || Math.abs(s - goal) < Math.abs(to - goal))) to = s; }
  else { const cut = [...items].reverse().find(i => i.left < at + pad - 1), lim = cut ? cut.left + cut.size - r.width + pad : 0; for (const s of stops) if (s < at - RAIL.near && s >= lim && (to === null || Math.abs(s - goal) < Math.abs(to - goal))) to = s; }
  if (to === null) { const far = stops.filter(s => (s - at) * dir > RAIL.near); to = far.length ? far.reduce((a, b) => Math.abs(b - at) < Math.abs(a - at) ? b : a) : goal; } to = clamp(Math.round(to), 0, m); return dir < 0 && to < RAIL.near ? 0 : dir > 0 && m - to < RAIL.near ? m : to;
};
/* touch only: a little more or less space between names, so that the last one is visibly cut and not hidden exactly at the edge */
export const peek = (width, sizes, gap, lead) => {
  const ok = g => { let x = lead; for (const s of sizes) { if (x + s > width) return x < width - 20 && x + s > width + 10; x += s + g; } return true; }; for (const d of [0, 1, 2, 3, 4, 5, 6, -1, -2, -3, -4]) if (ok(gap + d)) return gap + d; return gap;
};
export class Rail {
  /* store: sessionStorage or null. motion(): full, red, none. always(): the reader's own setting. fine(): for demonstrations, true or false instead of asking the browser */
  constructor(box, { store = null, motion = () => 'full', always = () => false, fine = () => null, page = () => location.pathname + location.search } = {}) {
    Object.assign(this, { box, store, motion, always, fine, page, off: [], mouse: false, other: false, to: null }); this.nav = box.querySelector('[data-rail]'); this.prev = box.querySelector('[data-rail-prev]'); this.next = box.querySelector('[data-rail-next]');
    const on = (t, e, f, o) => { t.addEventListener(e, f, o); this.off.push(() => t.removeEventListener(e, f, o)); }, P = { passive: true }; this.gap = parseFloat(getComputedStyle(this.nav).columnGap) || 0;
    this.mq = matchMedia('(any-hover: hover) and (any-pointer: fine)'); on(this.mq, 'change', () => this.tools());
    on(window, 'pointerdown', e => { if (!this.mouse && e.pointerType !== 'touch') { this.mouse = true; this.tools(); } }, { passive: true, capture: true });
    on(box, 'pointerover', e => { if (!this.mouse && e.pointerType === 'mouse') { this.mouse = true; this.tools(); } }, P);
    on(window, 'click', e => { if (!this.other && e.isTrusted && e.detail === 0) { this.other = true; this.tools(); } }, true);                  // a press that came from no finger, mouse or pen
    on(this.nav, 'scroll', () => { this.last = performance.now(); if (!this.f) this.f = requestAnimationFrame(() => { this.f = 0; this.mark(); }); clearTimeout(this.t); this.t = setTimeout(() => this.keep(), 150); }, P);
    for (const e of ['wheel', 'pointerdown', 'touchstart']) on(this.nav, e, () => this.halt(), P);
    on(this.nav, 'touchstart', () => { this.grab = { at: this.nav.scrollLeft, moving: performance.now() - (this.last || -999) < 80 }; }, P);
    on(this.nav, 'click', e => { const g = this.grab; this.grab = null; if (g && e.detail && (g.moving || Math.abs(this.nav.scrollLeft - g.at) > 6)) { e.preventDefault(); e.stopPropagation(); } }, true);          // the end of a swipe never opens a section
    on(this.nav, 'keydown', e => this.key(e)); on(box, 'focusin', e => { if (!e.target.matches(':focus-visible')) return; if (!this.other) { this.other = true; this.tools(); } const a = e.target.closest('a'); a && this.show(a, 'none'); });
    on(box, 'focusout', () => requestAnimationFrame(() => this.mark())); this.prev.addEventListener('click', this.pa = () => this.go(-1)); this.next.addEventListener('click', this.na = () => this.go(1));
    const soon = () => { if (!this.m) this.m = requestAnimationFrame(() => { this.m = 0; this.measure(); }); }; this.ro = new ResizeObserver(soon); this.mo = new MutationObserver(l => { if (l.some(x => x.type === 'childList' || x.type === 'characterData')) { this.watch(); soon(); } });
    this.mo.observe(this.nav, { childList: true, characterData: true, subtree: true }); this.watch(); let s = null; try { s = JSON.parse(store.getItem(RAIL.key)); } catch (e) {} s = s && typeof s === 'object' ? s : {}; this.by = Array.isArray(s.by) ? s.by : []; this.other = !!s.other;
    this.tools(true); const back = (performance.getEntriesByType('navigation')[0] || {}).type === 'back_forward' && this.by.find(x => x[0] === page()); if (back) { this.nav.scrollLeft = back[1]; this.measure(false); } else { if (Number.isFinite(s.at)) this.nav.scrollLeft = s.at; this.measure(false); this.current('none'); }
  }
  watch() { this.ro.disconnect(); this.ro.observe(this.nav); for (const a of this.nav.children) this.ro.observe(a); }
  tools(quiet) { const f = this.fine(), on = !!(this.always() || this.other || (f === null ? this.mq.matches || this.mouse : f)); if (on !== this.arrows) { this.arrows = on; this.box.dataset.arrows = on ? 'on' : 'off'; if (!quiet) this.measure(); } }
  get pad() { return this.arrows ? RAIL.zone : RAIL.fade; }
  /* sizes are read here, once, and kept. Scrolling reads only its own position */
  measure(hold = true) {
    const n = this.nav, had = hold && this.had; n.style.columnGap = ''; const list = () => { const o = n.getBoundingClientRect().left - n.scrollLeft + n.clientLeft, z = n.getBoundingClientRect().width / n.offsetWidth || 1; return [...n.children].map(a => { const b = a.getBoundingClientRect(); return { a, left: (b.left - o) / z, size: b.width / z }; }); }; let l = list();
    if (!this.arrows && l.length) { const g = peek(n.clientWidth, l.map(i => i.size), this.gap, l[0].left); if (g !== this.gap && n.scrollWidth > n.clientWidth) { n.style.columnGap = g + 'px'; l = list(); } }
    this.items = l; this.w = n.clientWidth; this.full = n.scrollWidth; if (had) this.current('none'); this.mark();
  }
  get now() { return { at: this.nav.scrollLeft, width: this.w, full: this.full }; }
  cur() { return this.items.find(i => i.a.matches('[aria-current=page],[aria-current=location]')); }
  mark() {
    const r = this.now, e = edges(r), c = this.cur(); if (this.box.dataset.edge !== e) this.box.dataset.edge = e; this.had = !!c && reveal(r, c, 0) === clamp(r.at, 0, big(r));
    for (const [b, on] of [[this.prev, e === 'left' || e === 'both'], [this.next, e === 'right' || e === 'both']]) { const show = on && this.arrows, hold = !show && this.arrows && document.activeElement === b && b.matches(':focus-visible'); if (b.hidden !== !(show || hold)) b.hidden = !(show || hold); const d = hold ? 'true' : 'false'; if (b.getAttribute('aria-disabled') !== d) b.setAttribute('aria-disabled', d); }
  }
  keep() { const at = Math.round(this.nav.scrollLeft), p = this.page(); this.by = [[p, at], ...this.by.filter(x => x[0] !== p)].slice(0, RAIL.keep); try { this.store.setItem(RAIL.key, JSON.stringify({ at, by: this.by, other: this.other || undefined })); } catch (e) {} }
  go(dir) { const r = { ...this.now, at: this.to === null ? this.nav.scrollLeft : this.to }; if ((dir > 0 ? big(r) - r.at : r.at) <= RAIL.slack) return; this.glide(step(r, this.items, dir)); }
  halt() { if (this.g) cancelAnimationFrame(this.g); this.g = 0; this.to = null; }
  glide(to, how = this.motion()) {
    this.halt(); const n = this.nav, a = n.scrollLeft, d = to - a; if (Math.abs(d) < 1) return; if (how !== 'full') { n.scrollLeft = to; this.mark(); return; } this.to = to; let t0 = null;
    const tick = t => { if (t0 === null) t0 = t; const k = Math.min(1, (t - t0) / RAIL.ms); n.scrollLeft = a + d * (1 - (1 - k) ** 3); if (k < 1) this.g = requestAnimationFrame(tick); else { this.g = 0; this.to = null; } }; this.g = requestAnimationFrame(tick);
  }
  show(a, how) { const i = this.items.find(x => x.a === a); if (i) this.glide(reveal(this.now, i, this.pad), how); }
  current(how) { const c = this.cur(); if (c) this.show(c.a, how); this.mark(); }
  key(e) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return; const l = this.items.map(i => i.a), i = l.indexOf(e.target.closest('a')), n = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: l.length - 1 }[e.key]; if (i < 0 || n === undefined || !l[n]) return; e.preventDefault(); l[n].focus({ preventScroll: true }); this.show(l[n], 'none');
  }
  stop() { this.halt(); this.off.forEach(f => f()); this.ro.disconnect(); this.mo.disconnect(); this.prev.removeEventListener('click', this.pa); this.next.removeEventListener('click', this.na); clearTimeout(this.t); cancelAnimationFrame(this.f); cancelAnimationFrame(this.m); }
}
