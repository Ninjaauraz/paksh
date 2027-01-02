/* Serves the few addresses that are not plain files on Cloudflare: stories and their data lie in bundles of 32, because a free
   project may hold 20,000 files and Paksh has more stories than that. Everything else is a plain file and never comes here
   (_routes.json). build.py fills in the three constants; do not edit the copy in the built folder. */
const HEADERS = /*HEADERS*/{};
const ROUTES = /*ROUTES*/[];      // the host's own address rules for /sources/..., /topic/... and the rest, in order
const BIG = /*BIG*/{};            // files over the size limit, kept compressed

const SHIFT = /*SHIFT*/5;         // a bundle holds 2^SHIFT story numbers; build.py decides
const AI = /*AI*/'';              // extra lines for robots.txt

const TYPES = { html: 'text/html; charset=utf-8', json: 'application/json; charset=utf-8' };

function head(url, extra) {
  const h = new Headers(HEADERS);
  h.set('Cache-Control', 'public, max-age=0, must-revalidate');      // a correction or a withdrawal reaches the reader at once
  if (url.hostname.endsWith('.pages.dev')) h.set('X-Robots-Tag', 'noindex');
  for (const k in extra) h.set(k, extra[k]);
  return h;
}

/* A body that is already compressed. A program that cannot read gzip gets it opened. */
function packed(req, url, body, type, tag) {
  const h = { 'Content-Type': type, 'Vary': 'Accept-Encoding' };
  if (tag) {
    h.ETag = 'W/"' + tag + '"';
    if ((req.headers.get('If-None-Match') || '').includes(tag)) return new Response(null, { status: 304, headers: head(url, h) });
  }
  const can = (req.cf && req.cf.clientAcceptEncoding !== undefined ? req.cf.clientAcceptEncoding : req.headers.get('Accept-Encoding')) || '';
  if (!/\bgzip\b|\*/.test(can)) {
    const s = body instanceof ReadableStream ? body : new Response(body).body;
    return new Response(req.method === 'HEAD' ? null : s.pipeThrough(new DecompressionStream('gzip')), { headers: head(url, h) });
  }
  h['Content-Encoding'] = 'gzip';
  return new Response(req.method === 'HEAD' ? null : body, { headers: head(url, h), encodeBody: 'manual' });
}

/* a plain file, or null. An answer that is not wanted is closed: left open it keeps a connection busy */
async function file(env, url, path) {
  const r = await env.ASSETS.fetch(new Request(new URL(path, url.origin)));
  if (r.status === 200) return r;
  if (r.body) await r.body.cancel();
  return null;
}

async function missing(req, env, url) {
  const r = await env.ASSETS.fetch(new Request(new URL('/404', url.origin)));
  const b = await r.text();
  return new Response(req.method === 'HEAD' ? null : b, { status: 404, headers: head(url, { 'Content-Type': TYPES.html }) });
}

/* bundle = 4 bytes (length of the list), the list {"id":[start,length,tag,start,length,tag]}, then the compressed texts */
async function fromBundle(req, env, url, id, kind) {
  const n = Number(id);
  if (!/^\d{1,9}$/.test(id) || String(n) !== id) return null;
  const r = await file(env, url, '/_b/' + Math.floor(n / 2 ** SHIFT) + '.bin');
  if (!r) return null;
  const buf = await r.arrayBuffer(), len = new DataView(buf).getUint32(0);
  if (4 + len > buf.byteLength) return null;
  const e = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len)))[id];
  if (!e) return null;
  const k = kind === 'html' ? 0 : 3, at = 4 + len + e[k];
  return packed(req, url, buf.slice(at, at + e[k + 1]), TYPES[kind], e[k + 2]);
}

async function answer(req, env) {
  const url = new URL(req.url), p = url.pathname;
  if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405, headers: head(url, { Allow: 'GET, HEAD' }) });
  /* an older upload keeps its own address (<letters>.paksh.pages.dev). Lead from there to the edition of today, where a story that was withdrawn is gone */
  const old = /^[^.]+\.([^.]+\.pages\.dev)$/.exec(url.hostname);
  if (old) return new Response(null, { status: 302, headers: head(url, { Location: 'https://' + old[1] + p + url.search, 'Cache-Control': 'no-store' }) });
  let m;
  if (p === '/robots.txt') {          // the test address asks every robot to stay away; the real domain keeps its own file
    if (url.hostname.endsWith('.pages.dev')) return new Response('User-agent: *\nDisallow: /\n', { headers: head(url, { 'Content-Type': 'text/plain; charset=utf-8' }) });
    const r = await file(env, url, p);
    return r ? new Response(await r.text() + AI, { headers: head(url, { 'Content-Type': 'text/plain; charset=utf-8' }) }) : missing(req, env, url);
  }
  if (BIG[p]) {
    const r = await file(env, url, BIG[p]);
    return r ? packed(req, url, r.body, TYPES.json, '') : missing(req, env, url);
  }
  if ((m = /^\/data\/events\/([^/]+)\.json$/.exec(p))) return (await fromBundle(req, env, url, m[1], 'json')) || missing(req, env, url);
  if ((m = /^\/story\/([^/]+?)(\.html)?\/?$/.exec(p))) return (await fromBundle(req, env, url, m[1], 'html')) || missing(req, env, url);
  let plain = p;                       // the same name typed with a space or & instead of %20 and %26
  try { plain = decodeURIComponent(p); } catch (e) { /* not a readable address: no rule will match */ }
  for (const [src, dest, status, location] of ROUTES) {
    const re = new RegExp('^' + src);
    if (!re.test(p) && !re.test(plain)) continue;
    if (location) return new Response(null, { status, headers: head(url, { Location: location }) });
    if (!dest) return status === 404 ? missing(req, env, url) : new Response(null, { status, headers: head(url, {}) });
    const r = await file(env, url, dest);
    if (r) return new Response(req.method === 'HEAD' ? null : await r.arrayBuffer(), { status, headers: head(url, { 'Content-Type': TYPES.html, ...(status === 200 ? { ETag: r.headers.get('ETag') || '' } : {}) }) });
  }
  return missing(req, env, url);
}

export default {
  async fetch(req, env) {
    try {
      return await answer(req, env);
    } catch (e) {
      return new Response('Paksh is temporarily unavailable. Please try again.', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Retry-After': '60', 'Cache-Control': 'no-store' } });
    }
  },
};
