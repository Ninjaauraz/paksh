"""
preview_site.py - look at the built site on this computer exactly as the web host would serve it.

    py preview_site.py                 open http://localhost:8095
    py preview_site.py --assets        first rebuild only the app's code and styles (seconds, not a full export)

Follows the address rules and security headers in _site/vercel.json, so a wrong address gives a real 404 here
too. Plain `py -m http.server` does not do that. Serves this computer only. Never uploads anything.
"""
import argparse
import gzip
import hashlib
import json
import re
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "_site"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json; charset=utf-8", ".xml": "application/xml; charset=utf-8", ".txt": "text/plain; charset=utf-8",
         ".png": "image/png", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".ico": "image/x-icon",
         ".jpg": "image/jpeg", ".webp": "image/webp", ".webmanifest": "application/manifest+json; charset=utf-8"}


def rebuild_assets():
    import export_static as ex
    ex.OUT = SITE
    if not ex.FEATURES["accounts_retired"]:                 # the account screens, only while there are any
        for f in ("styles.css", "fonts.css"):
            shutil.copy2(ROOT / "static" / f, SITE / "static" / f)
        ex._precompile_jsx()
        ex._build_tailwind()
    ex.reader_ui.Reader(ROOT, SITE, ex._gap_qualifies)      # the reader pages' script and two stylesheets


def resolve(path, site=None, routes=None):
    """(status, file) for an address, using the host's own rules: real files first, then the rewrites in order."""
    site = site or SITE
    routes = routes if routes is not None else json.loads((site / "vercel.json").read_text(encoding="utf-8")).get("routes", [])

    def file(p):
        for name in dict.fromkeys((p, unquote(p))):     # some topic files carry the encoded name itself
            f = (site / name.lstrip("/")).resolve()
            if site.resolve() not in [f, *f.parents]:
                return None
            f = f / "index.html" if f.is_dir() else f
            if f.is_file():
                return f
        return None
    hit = file(path)
    if hit:
        return 200, hit
    after = False
    for r in routes:
        if r.get("handle") == "filesystem":
            after = True
            continue
        if not after or "src" not in r or "has" in r:
            continue
        m = re.match("^(?:%s)$" % r["src"].lstrip("^").rstrip("$"), path)
        if not m or not (r.get("dest") or r.get("status")):
            continue
        dest = re.sub(r"\$(\d)", lambda g: m.group(int(g.group(1))) or "", r.get("dest") or "")
        hit = file(dest) if dest else None
        if hit is None and r.get("check"):
            continue
        return r.get("status", 200), hit
    return 404, file("/404.html")


class Handler(BaseHTTPRequestHandler):
    routes, headers_out, caching = [], {}, []
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = urlsplit(self.path).path
        status, f = resolve(path, routes=self.routes)
        body = f.read_bytes() if f else b"Not found"
        # Like the live host: unchanged files are answered with a short "not modified", fonts may be kept.
        etag = '"%s"' % hashlib.md5(body).hexdigest()
        cache = next((v for src, v in self.caching if re.match(src, path)), "public, max-age=0, must-revalidate")
        if status == 200 and self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", cache)
            self.end_headers()
            return
        kind = TYPES.get(f.suffix, "application/octet-stream") if f else "text/plain"
        self.send_response(status)
        if 300 <= status < 400:         # a moved address: say where it went
            to = next((r["headers"]["Location"] for r in self.routes if r.get("status") == status and "has" not in r
                       and "Location" in r.get("headers", {}) and re.match("^(?:%s)$" % r["src"].lstrip("^").rstrip("$"), path)), "/")
            self.send_header("Location", to)
        for k, v in self.headers_out.items():
            if k.lower() != "strict-transport-security":
                self.send_header(k, v.replace("; upgrade-insecure-requests", ""))
        if "gzip" in self.headers.get("Accept-Encoding", "") and not kind.startswith(("image", "font")):
            body = gzip.compress(body, 5)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", cache)
        self.send_header("ETag", etag)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            pass

    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass        # a browser closing a connection early is normal


def server(port):
    cfg = json.loads((SITE / "vercel.json").read_text(encoding="utf-8"))
    Handler.routes = cfg.get("routes", [])
    Handler.headers_out = {}
    for r in Handler.routes:
        if r.get("continue") and r.get("src") in ("/(.*)", "/.*"):
            Handler.headers_out.update(r.get("headers", {}))
    Handler.caching = [(r["src"], r["headers"]["Cache-Control"]) for r in Handler.routes
                       if r.get("continue") and "Cache-Control" in r.get("headers", {})]
    return Server(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8095)
    ap.add_argument("--assets", action="store_true")
    ap.add_argument("--site", help="folder of another finished build to show")
    a = ap.parse_args()
    if a.site:
        SITE = Path(a.site).resolve()
    if not (SITE / "vercel.json").exists():
        raise SystemExit("There is no finished build in %s. Run: py runlocked.py export -- py export_static.py" % SITE)
    if a.assets:
        rebuild_assets()
    print("Paksh preview: http://localhost:%d   (Ctrl+C to stop)" % a.port, flush=True)
    try:
        server(a.port).serve_forever()
    except KeyboardInterrupt:
        pass
