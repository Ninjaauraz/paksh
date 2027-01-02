/* Where the totals live. Two stores with the same five functions: a file on this computer (tests, preview) and the database of the
   live plan (founder/migrations/001_desk.sql). Nothing here decides what is allowed: core.js has done that before a store is called. */
import { iso, KEEP, LIMITS, dayNum } from './core.js';
const key = b => JSON.stringify(Object.fromEntries(Object.entries(b).sort(([a], [c]) => a < c ? -1 : 1)));
export async function fileStore(path = ':memory:') {
  const { DatabaseSync } = await import('node:sqlite'), db = new DatabaseSync(path);
  db.exec(`pragma busy_timeout=4000;create table if not exists counts(day integer,name text,bucket text,n integer not null,primary key(day,name,bucket)) without rowid;create table if not exists seen(nonce text primary key,at integer);create table if not exists open(nonce text primary key,seq integer,day integer,rows text,at integer);create table if not exists money(day integer,kind text,label text,rupees real,estimated integer);create table if not exists runs(at integer,name text,ok integer,detail text)`);
  const q = s => db.prepare(s), addQ = q('insert into counts values(?,?,?,?) on conflict do update set n=n+excluded.n'), tx = f => { db.exec('begin immediate'); try { const r = f(); db.exec('commit'); return r; } catch (e) { db.exec('rollback'); throw e; } };
  const add = (day, rows) => { for (const [name, b, n] of rows) { const k = key(b), known = q('select 1 from counts where day=? and name=? and bucket=?').get(day, name, k); if (!known && q('select count(*) c from counts where day=?').get(day).c >= LIMITS.buckets) continue; addQ.run(day, name, k, n); } };
  return {
    async take(nonce, seq, day, rows, hold, now) { return tx(() => {
      if (q('select 1 from seen where nonce=?').get(nonce)) return 'again';
      if (hold) { const o = q('select seq from open where nonce=?').get(nonce); if (o && o.seq >= seq) return 'again'; q('insert into open values(?,?,?,?,?) on conflict(nonce) do update set seq=excluded.seq,rows=excluded.rows,at=excluded.at').run(nonce, seq, day, JSON.stringify(rows), now); return 'held'; }
      q('insert into seen values(?,?)').run(nonce, now); add(day, rows); return 'counted'; }); },
    /* a visit counts once it has been quiet for 45 minutes */
    async close(now, quiet = 45 * 6e4) { return tx(() => { const L = q('select * from open where at<?').all(now - quiet); for (const o of L) { add(o.day, JSON.parse(o.rows)); q('insert or ignore into seen values(?,?)').run(o.nonce, now); q('delete from open where nonce=?').run(o.nonce); } return L.length; }); },
    async prune(now) { const d = dayNum(now); q('delete from seen where at<?').run(now - KEEP.seen * 864e5); q("delete from counts where name='beat' and day<?").run(d - KEEP.beat); q("delete from counts where name='story' and day<?").run(d - KEEP.story); q("delete from counts where name='pub' and day<?").run(d - KEEP.pub); q('delete from counts where day<?').run(d - KEEP.day); },
    async read(a, b) { return q('select day,name,bucket,n from counts where day between ? and ?').all(a, b).map(r => ({ ...r, bucket: JSON.parse(r.bucket) })); },
    async money(a, b) { return q('select * from money where day between ? and ?').all(a, b); }, async spend(day, kind, label, rupees, est) { q('insert into money values(?,?,?,?,?)').run(day, kind, label, rupees, est ? 1 : 0); }, db };
}
/* url and key: the server's own key. It stays in the collector's or the desk's environment and is never sent to a browser */
export function supabaseStore(url, secret, get = fetch) {
  const call = async (path, o = {}) => { const r = await get(url.replace(/\/$/, '') + '/rest/v1/' + path, { ...o, headers: { apikey: secret, Authorization: 'Bearer ' + secret, 'Content-Type': 'application/json', ...o.headers } }); if (!r.ok) throw new Error('store ' + r.status); const t = await r.text(); return t ? JSON.parse(t) : null; }, rpc = (f, b) => call('rpc/' + f, { method: 'POST', body: JSON.stringify(b) });
  return { take: (n, s, d, rows, hold) => rpc('desk_take', { p_nonce: n, p_seq: s, p_day: iso(d), p_rows: rows, p_hold: hold }), close: () => rpc('desk_close', {}), prune: () => rpc('desk_prune', {}),
    async read(a, b) { const out = []; for (let i = 0; ; i += 1000) { const l = await call(`desk_counts?select=day,name,bucket,n&day=gte.${iso(a)}&day=lte.${iso(b)}&order=day,name,bucket`, { headers: { Range: `${i}-${i + 999}` } }); out.push(...l); if (l.length < 1000) return out.map(r => ({ ...r, day: Date.parse(r.day) / 864e5 })); } },
    async money(a, b) { return (await call(`desk_money?select=*&day=gte.${iso(a)}&day=lte.${iso(b)}`)).map(r => ({ ...r, day: Date.parse(r.day) / 864e5 })); },
    spend: (day, kind, label, rupees, est) => call('desk_money', { method: 'POST', headers: { Prefer: 'return=minimal' }, body: JSON.stringify({ day: iso(day), kind, label, rupees, estimated: !!est }) }) };
}
