"""net_guard.py - limits for everything Paksh downloads from publications. Feeds and article links are untrusted.

  web_url(u)       the address if it is an ordinary http(s) one, else ""  (no javascript:, data:, file:, no passwords in it)
  public_host(h)   False when a name leads to this computer or the home network
  read_capped(r)   a response's body, or TooLarge; memory use is bounded
  FeedLimits()     handler for feedparser / urllib: the three rules above on the first request AND every redirect

A refused download raises urllib.error.URLError, which ingest.py already treats as "this feed gave nothing":
one bad feed never stops an update. Standard library only.
"""
import gzip
import io
import ipaddress
import socket
import urllib.error
import urllib.request
import zlib
from urllib.parse import urlsplit

MAX_BYTES = 15_000_000          # as sent
MAX_UNPACKED = 60_000_000       # after decompression (a small file can unpack to gigabytes)
_STEP = 65536


class Refused(urllib.error.URLError):
    pass


class TooLarge(Refused):
    pass


def web_url(u) -> str:
    u = (u or "").strip() if isinstance(u, str) else ""
    if any(ord(c) < 32 for c in u):
        return ""
    try:
        s = urlsplit(u)
        ok = s.scheme.lower() in ("http", "https") and s.hostname and s.username is None and s.password is None
        s.port                                   # raises ValueError when it is not a number
    except ValueError:
        return ""
    return u if ok else ""


def public_host(host) -> bool:
    """A name that cannot be looked up counts as public: the download itself then fails and says why."""
    try:
        found = {a[4][0].split("%")[0] for a in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        return True
    return all(ipaddress.ip_address(a).is_global for a in found)


def check(url):
    if not web_url(url):
        raise Refused("address refused: not an ordinary web address")
    if not public_host(urlsplit(url).hostname):
        raise Refused("address refused: it leads into a private network")


def read_capped(resp, limit=MAX_BYTES) -> bytes:
    data = resp.read(limit + 1)
    if len(data) > limit:
        raise TooLarge("download refused: larger than %d MB" % (limit // 1_000_000))
    return data


def check_unpacked(data, encoding, limit=MAX_UNPACKED):
    """Measure the unpacked size without keeping it. Damaged data is left for the reader to report."""
    encoding = (encoding or "").lower()
    if "gzip" in encoding:
        stream = gzip.GzipFile(fileobj=io.BytesIO(data))
        step = lambda: stream.read(_STEP)
    elif "deflate" in encoding:
        raw = len(data) < 2 or (data[0] & 15) != 8 or (data[0] * 256 + data[1]) % 31
        d, state = zlib.decompressobj(-15 if raw else 15), {"in": data}

        def step():
            out = d.decompress(state["in"], _STEP)
            state["in"] = d.unconsumed_tail
            return out
    else:
        return
    size = 0
    try:
        while True:
            b = step()
            if not b:
                return
            size += len(b)
            if size > limit:
                raise TooLarge("download refused: unpacks to more than %d MB" % (limit // 1_000_000))
    except (EOFError, zlib.error, gzip.BadGzipFile):
        return


class FeedLimits(urllib.request.BaseHandler):
    handler_order = 100                          # before urllib's own steps

    def http_request(self, req):
        check(req.full_url)
        return req

    def http_response(self, req, resp):
        data = read_capped(resp)
        check_unpacked(data, resp.headers.get("Content-Encoding"))
        body = io.BytesIO(data)
        resp.read = body.read
        return resp

    https_request, https_response = http_request, http_response
