"""Serve a built site the way the host does, for tests: py tools/ux/serve_routes.py FOLDER PORT
Reads FOLDER/vercel.json when there is one (first match wins, 'continue' adds headers, 'check' falls through when the file is
missing); a light copy without it gets the same rules from export_static's own lists. Compresses text like the host.
Refuses the production folder. Test switches: /__fail?path=...&status=503 makes one address fail, /__fail clears it."""
import gzip
import json
import mimetypes
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

ROOT = Path(sys.argv[1]).resolve()
if ROOT.name == "_site":
    raise SystemExit("not on a production folder")
FAIL, CACHE = {}, {}


def rules():
    f = ROOT / "vercel.json"
    if f.is_file():
        return json.loads(f.read_text(encoding="utf-8"))["routes"]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import export_static as X
    import reader_ui
    R = [{"src": "/(.*)", "headers": {"Content-Security-Policy": (ROOT / "csp.txt").read_text(encoding="utf-8"), "X-Content-Type-Options": "nosniff"}, "continue": True},
         {"src": "/static/fonts/(.*)", "headers": {"Cache-Control": "public, max-age=31536000, immutable"}, "continue": True}, {"handle": "filesystem"},
         {"src": "/story/([^/]+)/?$", "dest": "/story/$1.html", "check": True}, {"src": "/story/([^/]+)/?$", "status": 404, "dest": "/404.html"}]
    R += [{"src": "/topic/%s/?$" % re.escape(p.stem), "dest": "/topic/" + p.name, "check": True} for p in (ROOT / "topic").glob("*.html")]
    R += [{"src": "/%s/?$" % s, "dest": "/%s.html" % s, "check": True} for s in X.HUB_PAGES]
    R += [{"src": "/section/([^/]+)/?$", "dest": "/section/$1.html", "check": True}, *reader_ui.publication_routes(X.SOURCES),
          {"src": "/storyline/([^/]+)/?$", "dest": "/storyline/$1.html", "check": True}, {"src": "/(%s)/?$" % "|".join(X.PRIVATE_PAGES), "dest": "/$1.html"},
          *([{"src": "/(%s)/?$" % "|".join(X.APP_ONLY_ROUTES), "dest": "/account.html"}] if X.APP_ONLY_ROUTES else []),
          *([{"src": "/(%s)/?$" % "|".join(X.RETIRED_ROUTES), "status": 410, "dest": "/retired.html"}] if X.RETIRED_ROUTES else []), {"src": "/(.*)", "status": 404, "dest": "/404.html"}]
    return R


ROUTES, STAMP = [], None


def routes():        # read again after a rebuild: the security header carries the page script's hash
    global ROUTES, STAMP
    f = ROOT / "vercel.json"
    t = (f if f.is_file() else ROOT / "csp.txt").stat().st_mtime_ns
    if t != STAMP:
        ROUTES, STAMP = rules(), t
    return ROUTES


routes()


def on_disk(path):
    for p in (path, unquote(path)):
        try:
            f = (ROOT / p.lstrip("/")).resolve()
        except (OSError, ValueError):
            continue
        if f.is_file() and ROOT in f.parents:
            return f
        if (f / "index.html").is_file() and (f == ROOT or ROOT in f.parents):
            return f / "index.html"
    return None


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def resolve(self, path):
        head = {}
        for r in routes():
            if r.get("handle") == "filesystem":
                f = on_disk(path)
                if f and f.name not in ("vercel.json", "csp.txt"):
                    return 200, f, head
                continue
            if r.get("has"):
                continue
            m = re.match("^" + r["src"].lstrip("^").rstrip("$") + "$", path)
            if not m:
                continue
            h = {k: re.sub(r"\$(\d)", lambda g: m.group(int(g[1])) or "", v) for k, v in (r.get("headers") or {}).items()}
            if r.get("continue"):
                head.update(h)
                continue
            if "dest" not in r:
                return r.get("status", 200), None, {**head, **h}
            f = on_disk(re.sub(r"\$(\d)", lambda g: m.group(int(g[1])) or "", r["dest"]))
            if f is None and r.get("check"):
                continue
            return r.get("status", 200 if f else 404), f, {**head, **h}
        return 404, None, head

    def do_GET(self):
        u = urlsplit(self.path)
        if u.path == "/__fail":
            q = parse_qs(u.query)
            FAIL.clear() if "path" not in q else FAIL.update({q["path"][0]: int(q["status"][0])})
            return self.out(200, b"ok", "text/plain", {})
        if u.path in FAIL:
            return self.out(FAIL[u.path], b"{}", "application/json", {})
        if u.path.startswith("/_vercel/"):
            return self.out(200, b"", "text/javascript", {})
        st, f, head = self.resolve(u.path)
        if f is None:
            return self.out(st, b"", "text/plain", head)
        t = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if f.suffix == ".js":
            t = "text/javascript"
        k = (f, f.stat().st_mtime_ns)
        text = f.suffix in (".html", ".js", ".css", ".json", ".xml", ".txt", ".svg")
        if k not in CACHE:
            b = f.read_bytes()
            CACHE[k] = gzip.compress(b, 6) if text else b
        if text:
            head = {**head, "Content-Encoding": "gzip"}
        self.out(st, CACHE[k], t + ("; charset=utf-8" if text else ""), {"Cache-Control": "public, max-age=0, must-revalidate", **head})

    do_HEAD = do_GET

    def out(self, st, body, t, head):
        self.send_response(st)
        for a, b in {**head, "Content-Type": t, "Content-Length": str(len(body))}.items():
            self.send_header(a, b)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except ConnectionError:
                pass


ThreadingHTTPServer.request_queue_size = 128          # the default of 5 refuses connections when a test opens many at once
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), H).serve_forever()
