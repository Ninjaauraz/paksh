import FD from './founder.js';
FD.mount(document.getElementById('desk'), { get: async o => { const r = await fetch('/figures?' + new URLSearchParams(o)); if (r.status === 401) location.reload(); if (r.status === 400) throw new Error('dates'); if (!r.ok) throw new Error('fail'); return r.json(); } });
