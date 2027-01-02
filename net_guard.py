"""net_guard.py - limits for everything Paksh downloads from publications. Feeds and article links are untrusted.

Every download of something a publication chose (feed, page, picture, robots.txt) goes through one of these:
  FeedLimits()     handlers for feedparser
  open_url(u)      instead of urllib.request.urlopen
  get(u) session() instead of requests.get and requests.Session
They look a name up ONCE, refuse it when any of its addresses is this computer, the home network or otherwise not public, and connect to
exactly the address that was looked at. So a redirect, or a name that answers differently the second time, leads nowhere else.

  web_url(u)       the address if it is an ordinary http(s) one, else ""  (no javascript:, data:, file:, no passwords in it)
  public_host(h)   False when a name leads to this computer or the home network (a question only; the connection asks again)
  read_capped(r)   a response's body, or TooLarge; memory use is bounded

A refused download raises urllib.error.URLError, which ingest.py already treats as "this feed gave nothing":
one bad feed never stops an update.
"""
import gzip
import http.client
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
PORTS = (80, 443, 8080, 8443)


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


def public_address(text) -> bool:
    """Also looks at the ordinary address hidden inside the special IPv6 forms."""
    a = ipaddress.ip_address(text.split("%")[0])
    if a.version == 6:
        inner = a.ipv4_mapped or a.sixtofour or (a.teredo or (None, None))[1]
        if a in ipaddress.ip_network("64:ff9b::/96"):
            inner = ipaddress.ip_address(int(a) & 0xFFFFFFFF)
        if inner:
            return public_address(str(inner))
    return a.is_global and not a.is_multicast and not a.is_reserved and not a.is_unspecified


def public_host(host) -> bool:
    """A name that cannot be looked up counts as public: the download itself then fails and says why."""
    try:
        found = {a[4][0] for a in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        return True
    return all(public_address(a) for a in found)


def connect(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, **_):
    """socket.create_connection, for public addresses only. The address that is checked is the address that is used."""
    host, port = address[0].strip("[]"), address[1]
    if port not in PORTS:
        raise Refused("address refused: unusual port %s" % port)
    found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not found or not all(public_address(a[4][0]) for a in found):
        raise Refused("address refused: it leads into a private network")
    last = None
    for family, kind, proto, _name, where in found:
        s = None
        try:
            s = socket.socket(family, kind, proto)
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                s.settimeout(timeout)
            if source_address:
                s.bind(source_address)
            s.connect(where)
            return s
        except OSError as e:
            last = e
            if s:
                s.close()
    raise last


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


class _Plain(http.client.HTTPConnection):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._create_connection = connect


class _Secure(http.client.HTTPSConnection):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._create_connection = connect


class _HTTP(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_Plain, req)


class _HTTPS(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_Secure, req, context=self._context)


class _Limits(urllib.request.BaseHandler):
    """On the first request AND every redirect."""
    handler_order = 100                          # before urllib's own steps

    def __init__(self, limit=MAX_BYTES):
        self.limit = limit

    def http_request(self, req):
        check(req.full_url)
        return req

    def http_response(self, req, resp):
        data = read_capped(resp, self.limit)
        check_unpacked(data, resp.headers.get("Content-Encoding"))
        body = io.BytesIO(data)
        resp.read = body.read
        return resp

    https_request, https_response = http_request, http_response


def FeedLimits():
    """Handlers for feedparser.parse(..., handlers=FeedLimits()). No proxy: through one, the address could not be checked."""
    return [_Limits(), _HTTP(), _HTTPS(), urllib.request.ProxyHandler({})]


def open_url(url, headers=None, timeout=20, limit=MAX_BYTES):
    """One file from a publication. Returns the answer; .read() gives at most `limit` bytes, more is TooLarge."""
    return urllib.request.build_opener(_Limits(limit), _HTTP(), _HTTPS(), urllib.request.ProxyHandler({})).open(
        urllib.request.Request(url, headers=headers or {}), timeout=timeout)


def session():
    """A requests.Session with the same rule for every connection it opens, redirects included."""
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3 import connection, connectionpool, exceptions, poolmanager

    def _new_conn(self):
        try:
            return connect((self._dns_host, self.port), self.timeout, self.source_address)
        except socket.timeout as e:
            raise exceptions.ConnectTimeoutError(self, "the connection took too long") from e
        except OSError as e:                     # Refused is one of these
            raise exceptions.NewConnectionError(self, str(e)) from e

    plain = type("_P", (connectionpool.HTTPConnectionPool,), {"ConnectionCls": type("_C", (connection.HTTPConnection,), {"_new_conn": _new_conn})})
    secure = type("_S", (connectionpool.HTTPSConnectionPool,), {"ConnectionCls": type("_D", (connection.HTTPSConnection,), {"_new_conn": _new_conn})})

    class Adapter(HTTPAdapter):
        def init_poolmanager(self, *a, **k):
            super().init_poolmanager(*a, **k)
            self.poolmanager.pool_classes_by_scheme = {"http": plain, "https": secure}

        def send(self, request, *a, **k):
            if not web_url(request.url):
                raise requests.exceptions.InvalidURL("address refused: not an ordinary web address")
            return super().send(request, *a, **k)

    s = requests.Session()
    s.trust_env = False                          # no proxy and no passwords from a .netrc file
    s.mount("http://", Adapter())
    s.mount("https://", Adapter())
    return s


def get(url, **k):
    return session().get(url, **k)
