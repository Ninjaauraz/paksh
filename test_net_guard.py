"""test_net_guard.py - downloads from publications are limited. A tiny server on this computer plays the bad publication."""
import gzip
import threading
import urllib.error
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import feedparser

import gdelt_source
import ingest
import net_guard as n

BAD = []


def check(label, ok):
    print("  %s ... %s" % (label, "OK" if ok else "FAIL"))
    if not ok:
        BAD.append(label)


print("addresses")
for u in ("https://a.example/x?y=1", "http://a.example", "HTTPS://A.example/é"):
    check("accepted: " + u, n.web_url(u) == u)
for u in ("javascript:alert(1)", "data:text/html,x", "file:///C:/x", "ftp://a.example/x", "//a.example/x", "https://u:p@a.example/", "https://", "", None, 5, "https://a.example/\nx", "http://a.example:x/"):
    check("refused: %r" % (u,), n.web_url(u) == "")
real = n.socket.getaddrinfo
n.socket.getaddrinfo = lambda h, *a, **k: [(0, 0, 0, "", (h.strip("[]"), 0))]
for h, want in (("127.0.0.1", False), ("10.1.2.3", False), ("192.168.1.17", False), ("169.254.169.254", False), ("::1", False), ("fe80::1", False), ("93.184.216.34", True)):
    check("host %s public: %s" % (h, want), n.public_host(h) is want)
n.socket.getaddrinfo = real

print("a feed entry")
src = {"name": "Test", "language": "en"}
e = {"title": "A perfectly ordinary headline here", "link": "https://a.example/1", "media_content": [{"url": "https://a.example/p.jpg"}]}
ok = ingest.normalize_entry(feedparser.FeedParserDict(e), src)
check("an ordinary entry is kept unchanged", ok and ok["url"] == "https://a.example/1" and ok["image_url"] == "https://a.example/p.jpg")
check("a script address is left out", ingest.normalize_entry(feedparser.FeedParserDict(e, link="javascript:alert(1)"), src) is None)
b = ingest.normalize_entry(feedparser.FeedParserDict(e, media_content=[{"url": "javascript:alert(1)"}]), src)
check("a bad picture address costs only the picture", b and b["image_url"] == "")
g = {"title": "A perfectly ordinary headline here", "url": "https://a.example/1", "language": "English", "domain": "a.example", "socialimage": "data:x"}
r = gdelt_source.normalize_gdelt(g)
check("GDELT: picture refused, report kept", r and r["image_url"] == "" and r["url"] == "https://a.example/1")
check("GDELT: script address refused", gdelt_source.normalize_gdelt(dict(g, url="javascript:x")) is None)

print("feeds from a server")
FEED = ("<?xml version='1.0' encoding='utf-8'?><rss version='2.0'><channel><title>t</title>" + "".join(
    "<item><title>Ordinary headline number %d हिंदी</title><link>https://a.example/%d</link></item>" % (i, i) for i in range(30)) + "</channel></rss>").encode("utf-8")
BOMB = b"<?xml version='1.0'?><!DOCTYPE r [<!ENTITY a 'aaaaaaaaaa'><!ENTITY b '&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;'><!ENTITY c SYSTEM 'file:///C:/Windows/win.ini'>]><rss version='2.0'><channel><item><title>&b;&c; something</title><link>https://a.example/z</link></item></channel></rss>"


class H(BaseHTTPRequestHandler):
    hits = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        H.hits.append(self.path)
        enc, code, head, body = None, 200, {}, FEED
        if self.path == "/gzip": enc, body = "gzip", gzip.compress(FEED)
        if self.path == "/deflate": enc, body = "deflate", zlib.compress(FEED)
        if self.path == "/rawdeflate": enc, body = "deflate", zlib.compress(FEED)[2:-4]
        if self.path == "/bomb": enc, body = "gzip", gzip.compress(bytes(3_000_000))
        if self.path == "/rawbomb": enc, body = "deflate", zlib.compress(bytes(3_000_000))[2:-4]
        if self.path == "/big": body = FEED + bytes(1_100_000)
        if self.path == "/broken": enc, body = "gzip", gzip.compress(FEED)[:200]
        if self.path == "/entities": body = BOMB
        if self.path == "/moved": code, head, body = 301, {"Location": "/plain"}, b""
        if self.path == "/inside": code, head, body = 302, {"Location": "http://10.0.0.1/secret"}, b""
        if self.path == "/file": code, head, body = 302, {"Location": "file:///C:/Windows/win.ini"}, b""
        if self.path == "/404": code = 404
        self.send_response(code)
        self.send_header("Content-Type", "application/rss+xml")
        self.send_header("Content-Length", str(len(body)))
        if enc: self.send_header("Content-Encoding", enc)
        for k, v in head.items(): self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % srv.server_port
check("the home network is refused before any request", not ingest.fetch_feed(base + "/plain").entries and H.hits == [])
n.public_host = lambda h: h != "10.0.0.1"                 # from here the test server may be asked
n.read_capped.__defaults__, n.check_unpacked.__defaults__ = (1_000_000,), (2_000_000,)
plain = feedparser.parse(base + "/plain", agent=ingest.USER_AGENT, request_headers=ingest.REQUEST_HEADERS)       # as before this change
for p in ("/plain", "/gzip", "/deflate", "/rawdeflate", "/moved"):
    f = ingest.fetch_feed(base + p)
    check("%s: the same 30 entries as without limits" % p, [(x.title, x.link) for x in f.entries] == [(x.title, x.link) for x in plain.entries] and len(f.entries) == 30)
check("a moved feed still reports it", ingest.fetch_feed(base + "/moved").status == 301)
check("an error page keeps its status", ingest.fetch_feed(base + "/404").status == 404)
for p in ("/big", "/bomb", "/rawbomb", "/inside", "/file"):
    f = ingest.fetch_feed(base + p)
    check("%s: refused, reported, nothing raised" % p, f is not None and not f.entries and isinstance(f.bozo_exception, urllib.error.URLError))
check("a damaged archive does not stop anything", ingest.fetch_feed(base + "/broken") is not None)
t = ingest.fetch_feed(base + "/entities")
check("no file of this computer gets in through XML", "fonts" not in str(t).lower() and "extensions" not in str(t).lower())
srv.shutdown()
print("FAILED: %s" % BAD if BAD else "ALL PASSED")
raise SystemExit(1 if BAD else 0)
