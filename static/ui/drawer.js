/* The menu on a plain page. A native dialog gives the focus trap, Escape, the phone's Back gesture where supported, and an inert page behind.
   This adds the closing movement, pressing outside, and a page that cannot scroll or jump while the menu is open. No framework. */
export const TIME = { open: 220, close: 180, red: 120 };
export class Drawer {
  constructor(dialog, { motion = () => 'full', onclose = null } = {}) {
    Object.assign(this, { d: dialog, motion, onclose }); dialog.addEventListener('cancel', e => { e.preventDefault(); this.close(); });
    dialog.addEventListener('click', e => { if (e.target === dialog) { const r = dialog.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) this.close(); } else if (e.target.closest('[data-close]')) this.close(); });
    dialog.addEventListener('close', () => { if (!this.d.open) this.after(); });                                            // the browser can close it by itself: always tidy up
  }
  open(from = document.activeElement) {
    if (this.d.open) return; clearTimeout(this.t); this.from = from; this.y = window.scrollY; const h = document.documentElement, bar = window.innerWidth - h.clientWidth; this.was = [h.style.overflow, h.style.paddingRight]; h.style.overflow = 'hidden'; if (bar > 0) h.style.paddingRight = bar + 'px';
    this.d.dataset.go = 'in'; this.d.dataset.motion = this.motion(); this.d.showModal(); const c = this.d.querySelector('[data-close]'); c && c.focus({ preventScroll: true }); if (this.from && this.from.setAttribute) this.from.setAttribute('aria-expanded', 'true');
  }
  close() { if (!this.d.open || this.d.dataset.go === 'out') return; const m = this.motion(); this.d.dataset.motion = m; this.d.dataset.go = 'out'; this.t = setTimeout(() => this.d.close(), m === 'full' ? TIME.close : m === 'red' ? TIME.red : 0); }
  after() { clearTimeout(this.t); delete this.d.dataset.go; if (!this.was) return; const h = document.documentElement; [h.style.overflow, h.style.paddingRight] = this.was; this.was = null; if (Math.abs(window.scrollY - this.y) > 1) window.scrollTo({ top: this.y, behavior: 'instant' }); const f = this.from; this.from = null; if (f && f.isConnected) { f.setAttribute('aria-expanded', 'false'); f.focus({ preventScroll: true }); } this.onclose && this.onclose(); }
}
