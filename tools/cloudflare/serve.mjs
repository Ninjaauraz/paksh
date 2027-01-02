/* The built folder on this computer, answered the way Cloudflare Pages documents it: _routes.json decides who comes to the
   script, _redirects and _headers apply to plain files, /name finds name.html, /name.html moves to /name, unknown is 404.html.
     node tools/cloudflare/serve.mjs FOLDER PORT
   A stand-in for quick tests. The real runtime is: npx wrangler pages dev FOLDER */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';
import { pathToFileURL } from 'node:url';

const ROOT = path.resolve(process.argv[2]), PORT = +process.argv[3], B = 'http://127.0.0.1:' + PORT;
const text = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const copy = path.join(fs.mkdtempSync(path.join(process.env.TEMP || '/tmp', 'pk-cf-')), 'worker.mjs');
fs.copyFileSync(path.join(ROOT, '_worker.js'), copy);
const worker = (await import(pathToFileURL(copy))).default;
const glob = s => new RegExp('^' + s.split('*').map(x => x.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('(.*)') + '$');
const routing = JSON.parse(text('_routes.json')), include = routing.include.map(glob), exclude = routing.exclude.map(glob);
const redirects = text('_redirects').split('\n').filter(Boolean).map(l => { const [a, b, c] = l.split(/\s+/); return [glob(a), b, +c]; });
const rules = []; text('_headers').split('\n').filter(Boolean).forEach(l => l[0] !== ' ' ? rules.push([l, []]) : rules.at(-1)[1].push(l.trim()));
const TYPE = { html: 'text/html; charset=utf-8', js: 'text/javascript', css: 'text/css; charset=utf-8', json: 'application/json', webmanifest: 'application/manifest+json', xml: 'application/xml', txt: 'text/plain; charset=utf-8', svg: 'image/svg+xml', png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp', ico: 'image/x-icon', woff2: 'font/woff2' };
const names = new Map(), isFile = p => { let d = path.dirname(p); if (!names.has(d)) names.set(d, new Set(fs.existsSync(d) ? fs.readdirSync(d, { withFileTypes: true }).filter(e => e.isFile()).map(e => e.name) : [])); return names.get(d).has(path.basename(p)); };      // exact case, as on the host

function asset(url, inm) {
  let p; try { p = decodeURIComponent(url.pathname); } catch { p = url.pathname; }
  for (const [re, to, st] of redirects) if (re.test(p)) return new Response(null, { status: st, headers: { Location: to } });
  const move = to => new Response(null, { status: 308, headers: { Location: to + url.search } });
  const at = q => path.join(ROOT, q), hidden = /^\/_(worker\.js|routes\.json|headers|redirects)$/.test(p);
  let f = null, st = 200;
  if (!hidden) {
    if (p === '/') f = '/index.html';
    else if (p.endsWith('/index.html')) return move(p.slice(0, -10));
    else if (p.endsWith('.html') && isFile(at(p))) return move(p.slice(0, -5));
    else if (isFile(at(p))) f = p;
    else if (isFile(at(p + '.html'))) f = p + '.html';
    else if (p.endsWith('/') && isFile(at(p.slice(0, -1) + '.html'))) return move(p.slice(0, -1));
  }
  if (!f) { f = '/404.html'; st = 404; }
  const body = fs.readFileSync(at(f)), tag = '"' + crypto.createHash('md5').update(body).digest('hex') + '"', h = new Headers({ 'Content-Type': TYPE[f.split('.').pop()] || 'application/octet-stream', 'Cache-Control': 'public, max-age=0, must-revalidate', ETag: tag });
  for (const [pat, L] of rules) if (pat[0] === '/' && glob(pat).test(p)) for (const l of L) { if (l[0] === '!') h.delete(l.slice(2)); else { const i = l.indexOf(': '); h.append(l.slice(0, i), l.slice(i + 2)); } }
  return st === 200 && inm === tag ? new Response(null, { status: 304, headers: h }) : new Response(body, { status: st, headers: h });
}
const env = { ASSETS: { fetch: r => Promise.resolve(asset(new URL(r.url))) } };

http.createServer(async (q, s) => {
  const url = new URL(q.url, B), mine = include.some(r => r.test(url.pathname)) && !exclude.some(r => r.test(url.pathname));
  const r = mine ? await worker.fetch(new Request(url, { method: q.method, headers: Object.entries(q.headers).filter(([k]) => !/^(host|connection)$/.test(k)) }), env) : asset(url, q.headers['if-none-match']);
  let b = Buffer.from(await r.arrayBuffer());
  const h = Object.fromEntries(r.headers);
  if (!h['content-encoding'] && b.length > 500 && /text|json|javascript|xml/.test(h['content-type'] || '') && /gzip/.test(q.headers['accept-encoding'] || '')) { b = zlib.gzipSync(b); h['content-encoding'] = 'gzip'; }
  h['x-by'] = mine ? 'script' : 'file';
  if (r.status !== 304) h['content-length'] = b.length;
  s.writeHead(r.status, h); s.end(q.method === 'HEAD' ? undefined : b);
}).listen(PORT, '127.0.0.1', () => console.log('ready ' + B));
