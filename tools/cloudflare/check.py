"""Is the Cloudflare folder the same site? py tools/cloudflare/check.py SITE FOLDER [PORT]
Opens every bundle and compares every story and data file, byte for byte, with the published site; looks for stories on hold;
counts files. Every other file must be the one in Git too, and nothing else may lie there than what build.py makes itself.
PAKSH_EDITION names the commit to compare with (otherwise the last one); PAKSH_WITHOUT names stories that were taken out on purpose.
With PORT (serve.mjs or wrangler pages dev on this computer) it asks for addresses instead and compares the answers."""
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT))
from build import MAX_FILES, held_now, name      # noqa: E402
from publish_guard import own_file      # noqa: E402
EDITION = os.environ.get("PAKSH_EDITION") or "HEAD"
AGAIN = os.environ.get("PAKSH_AGAIN") or ""
WITHOUT = {int(i) for i in os.environ.get("PAKSH_WITHOUT", "").split(",") if i}
MADE = {"_worker.js", "_headers", "_redirects", "_routes.json", "data/host.json"}      # written by build.py and publish.py themselves
HELD = held_now(SITE)
HB = [h.encode() for h in HELD]
EDGE = re.compile(rb"[0-9A-Za-z]")


def holds(raw):        # the number of a held story, standing by itself
    out = set()
    for h in HB:
        i = raw.find(h)
        while i >= 0:
            if not EDGE.match(raw[max(0, i - 1):i]) and not EDGE.match(raw[i + len(h):i + len(h) + 1]):
                out.add(h.decode())
                break
            i = raw.find(h, i + 1)
    return out


def published(*part):
    """Git's own fingerprint of these files of the edition; None where SITE is not the production folder."""
    r = subprocess.run(["git", "--no-optional-locks", "-C", str(SITE), "ls-tree", "-r", "-z", EDITION, *part], capture_output=True)
    if (r.returncode or not r.stdout) and os.environ.get("PAKSH_EDITION"):
        raise SystemExit("FAILED: the edition %s cannot be read from Git" % EDITION[:10])
    L = {n.decode(): h.split()[2].decode() for h, n in (x.split(b"\t", 1) for x in r.stdout.split(b"\0") if x)} if not r.returncode and r.stdout else None
    return L and {n: h for n, h in L.items() if not own_file(n, WITHOUT)}


def others(files):
    """Every file that is no story: the same as in the edition, all of them there, and nothing besides."""
    git = published(".")
    if git is None:
        git = {p.relative_to(SITE).as_posix(): None for p in SITE.rglob("*") if p.is_file()}
    want = {name(n): n for n in git if not n.startswith(("story/", "data/events/", "static/og/v2/")) and n != "vercel.json"}
    here = {p.relative_to(OUT).as_posix(): p for p in files}
    here = {n: p for n, p in here.items() if not n.startswith(("story/", "data/events/")) and not (n.startswith("_b/") and p.stem.isdigit())}
    bad = []

    def one(a):
        n, src = a
        big = "_b/%s.gz.bin" % Path(src).stem
        p = here.get(n) or here.get(big)
        raw = None if p is None else p.read_bytes() if n in here else gzip.decompress(p.read_bytes())
        used.add(n if n in here else big)
        if raw is not None and src == "data/edition.json" and AGAIN:      # going back: only its time may be another (publish.py, back)
            was = subprocess.run(["git", "--no-optional-locks", "-C", str(SITE), "cat-file", "blob", git[src]], capture_output=True).stdout if git[src] else (SITE / src).read_bytes()
            return None if json.loads(raw) == dict(json.loads(was), t=AGAIN) else "%s differs" % src
        return "%s is missing" % src if raw is None else None if same(raw, src, None if git[src] is None else git) else "%s differs" % src
    used = set()
    with ThreadPoolExecutor(8) as ex:
        bad += [x for x in ex.map(one, want.items()) if x]
    for n in sorted(set(here) - used - MADE):       # the account page under its other addresses, or something that does not belong here
        if "/" in n or not n.endswith(".html") or "account.html" not in git or not same(here[n].read_bytes(), "account.html", None if git["account.html"] is None else git):
            bad.append("%s does not belong here" % n)
    print("other files: %d, each compared with the edition" % len(want))
    return bad


def same(raw, rel, git):
    if git is None:
        return raw == (SITE / rel).read_bytes()
    # Git keeps Windows line ends as plain ones; both forms are the same file to it
    return git.get(rel) in {hashlib.sha1(b"blob %d\0" % len(x) + x).hexdigest() for x in (raw, raw.replace(b"\r\n", b"\n"))}


def one(a):
    f, git = a
    b, bad, ids = Path(f).read_bytes(), [], []
    n = int.from_bytes(b[:4], "big")
    for k, e in json.loads(b[4:4 + n]).items():
        ids.append(k)
        for (at, ln, tag), src in ((e[:3], "story/%s.html" % k), (e[3:], "data/events/%s.json" % k)):
            raw = gzip.decompress(b[4 + n + at:4 + n + at + ln])
            if not same(raw, src, git):
                bad.append("%s differs" % src)
            bad += ["hold %s named in %s" % (m, src) for m in holds(raw)]
    return ids, bad


def ask(path, **head):
    class No(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    r = urllib.request.Request("http://127.0.0.1:%s%s" % (sys.argv[3], path), headers=head)
    try:
        f = urllib.request.build_opener(No).open(r, timeout=30)
    except urllib.error.HTTPError as e:
        f = e
    except OSError as e:
        return 0, str(e).encode(), {}
    b = f.read()
    return f.status, (gzip.decompress(b) if f.headers.get("Content-Encoding") == "gzip" else b), f.headers


def main():
    if len(sys.argv) > 3:
        return end(served(sorted((p.stem for p in (SITE / "story").glob("*.html")), key=int)))
    fail = []
    files = [Path(d) / n for d, _, N in os.walk(OUT) for n in N]
    sizes = {p: p.stat().st_size for p in files}
    top = max(sizes, key=sizes.get)
    print("files %d, %.0f MB, largest %s %.1f MB" % (len(files), sum(sizes.values()) / 1e6, top.relative_to(OUT), sizes[top] / 1e6))
    if len(files) > MAX_FILES or sizes[top] > 25 * 1024 * 1024:
        fail.append("over a limit")
    shift = int(re.search(r"const SHIFT = (\d+);", (OUT / "_worker.js").read_text(encoding="utf-8"))[1])
    packs = [str(p) for p in (OUT / "_b").glob("*.bin") if p.stem.isdigit()]
    git, part = published("story", "data/events"), {}
    for k, v in (git or {}).items():
        part.setdefault(int(k.split("/")[-1].split(".")[0]) >> shift, {})[k] = v
    jobs = [(f, part.get(int(Path(f).stem), {}) if git else None) for f in packs]
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(one, jobs, chunksize=8))
    ids = {i for r in res for i in r[0]}
    want = {k[6:-5] for k in git if k.startswith("story/")} if git else {p.stem for p in (SITE / "story").glob("*.html")}
    fail += [x for r in res for x in r[1]]
    print("stories in bundles %d, in the published site %d, same set: %s, each compared with %s" % (len(ids), len(want), ids == want, "the fingerprint in Git" if git else "the file, byte for byte"))
    if ids != want:
        fail.append("the sets of stories differ")

    own = [(p, p.relative_to(OUT).as_posix()) for d in ("story", "data/events") if (OUT / d).is_dir() for p in (OUT / d).iterdir()]
    with ThreadPoolExecutor(8) as ex:
        fail += [x for x in ex.map(lambda a: None if same(a[0].read_bytes(), a[1], git) else "%s differs" % a[0], own) if x]
    near = [x[len("/story/"):-1] for x in json.loads((OUT / "_routes.json").read_text(encoding="utf-8"))["exclude"] if x.startswith("/story/")]
    need = {i for i in want if near and i.startswith(tuple(near))}
    if {p.stem for p, _ in own if p.suffix == ".html"} != need or len(own) != 2 * len(need):
        fail.append("the plain stories are not the ones the address rules expect")
    print("newest stories as plain files: %d (numbers beginning with %s)" % (len(need), ", ".join(near)))

    fail += others(files)

    def plain(p):
        rel = p.relative_to(OUT).as_posix()
        out = ["hold in the name: " + rel] if p.stem in HELD and not rel.startswith("_b/") else []
        if p.suffix in (".html", ".json", ".xml", ".txt") or rel.endswith(".gz.bin"):
            raw = gzip.decompress(p.read_bytes()) if rel.endswith(".gz.bin") else p.read_bytes()
            out += ["hold %s named in %s" % (m, rel) for m in holds(raw)]
        return out
    with ThreadPoolExecutor(8) as ex:
        hits = [x for r in ex.map(plain, files) for x in r]
    print("stories on hold: %d, named in %d files" % (len(HELD), len(hits) + sum("hold" in x for x in fail)))
    return end(fail + hits)


def end(fail):
    for f in fail[:40]:
        print("  FAIL " + f)
    print("%s, %d faults" % ("FAILED" if fail else "ALL GOOD", len(fail)))
    return 1 if fail else 0


def served(ids):
    bad, q = [], urllib.parse.quote

    def same(path, rel, st=200):
        s, b, h = ask(path, **{"Accept-Encoding": "gzip"})
        if s != st or b != (SITE / rel).read_bytes():
            return "%s gives %d, not the same as %s" % (path, s, rel)
        for n in ("Content-Security-Policy", "X-Frame-Options", "X-Content-Type-Options", "Strict-Transport-Security", "Referrer-Policy"):
            if not h.get(n):
                return "%s has no %s" % (path, n)
        if h.get("Cache-Control") != "public, max-age=0, must-revalidate":
            return "%s Cache-Control %s" % (path, h.get("Cache-Control"))
    pick = ids[::max(1, len(ids) // 300)] + ids[:3] + ids[-60:]
    L = [("/story/" + i, "story/%s.html" % i) for i in pick] + [("/story/%s/" % i, "story/%s.html" % i) for i in pick[:5]] + [("/data/events/%s.json" % i, "data/events/%s.json" % i) for i in pick]
    R = json.loads((SITE / "vercel.json").read_text(encoding="utf-8"))["routes"]
    src = {r["dest"]: r["src"] for r in R if r.get("src", "").startswith("/sources/") and r.get("dest")}
    for d, s in src.items():
        n = re.sub(r"\\(.)", r"\1", re.sub(r"\(\?:(?:\\(.)|(.))\|%[0-9A-F]{2}\)", lambda m: m[1] or m[2], s))[len("/sources/"):-3]
        L += [("/sources/" + q(n), d[1:]), ("/sources/" + q(n, safe="()&'"), d[1:])]
    for p in (SITE / "topic").glob("*.html"):
        n = urllib.parse.unquote(p.stem)
        L += [("/topic/" + q(n, safe=""), "topic/" + p.name), ("/topic/" + q(n, safe="&"), "topic/" + p.name)]
    for p in (SITE / "section").glob("*.html"):
        L.append(("/section/" + p.stem, "section/" + p.name))
    for p in (SITE / "storyline").glob("*.html"):
        L.append(("/storyline/" + p.stem, "storyline/" + p.name))
    L += [("/" if p.stem == "index" else "/" + p.stem, p.name) for p in SITE.glob("*.html") if p.stem != "404"]
    L += [("/" + a, "account.html") for a in ("login", "lens", "my-paksh") if (SITE / "account.html").is_file()] + [("/" + p.name, p.name) for p in SITE.iterdir() if p.suffix in (".xml", ".txt", ".ico", ".webmanifest")]
    L += [("/" + p.relative_to(SITE).as_posix(), p.relative_to(SITE).as_posix()) for d in ("data", "data/ui", "data/topics", "data/storylines", "rss") for p in (SITE / d).iterdir() if p.is_file()]
    gone = ["/story/999999999", "/story/abc", "/story/0", "/story/01", "/data/events/999999999.json", "/nothing-here", "/section/nope", "/topic/Nope", "/sources/Nobody", "/storyline/nope", "/api/events", "/_worker.js"] + ["/story/" + h for h in HELD] + ["/data/events/%s.json" % h for h in HELD]
    with ThreadPoolExecutor(8) as ex:
        bad += [x for x in ex.map(lambda a: same(*a), L) if x]
        bad += ["%s gives %d, expected 404" % (p, s) for p, (s, _, _) in zip(gone, ex.map(ask, gone)) if s != 404]
    for p, st, to in (("/source/The%20Hindu", 308, "/sources"), ("/static/og/v2/34000.png", 302, "/static/og/v3/home-")):
        s, _, h = ask(p)
        if s != st or not (h.get("Location") or "").startswith(to):
            bad.append("%s gives %d %s" % (p, s, h.get("Location")))
    i = ids[-1]
    s, b, h = ask("/story/" + i)                                  # a program without gzip
    if s != 200 or b != (SITE / "story" / (i + ".html")).read_bytes() or h.get("Content-Encoding"):
        bad.append("without gzip: %d %s" % (s, h.get("Content-Encoding")))
    s, b, _ = ask("/story/" + i, **{"If-None-Match": h.get("ETag") or "", "Accept-Encoding": "gzip"})
    if s != 304:
        bad.append("asked again with its tag: %d" % s)
    s, _, h = ask("/static/fonts/" + next((SITE / "static/fonts").glob("*.woff2")).name)
    if h.get("Cache-Control") != "public, max-age=31536000, immutable":
        bad.append("fonts Cache-Control %s" % h.get("Cache-Control"))
    print("addresses asked for on this computer: %d compared, %d that must not exist" % (len(L), len(gone)))
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
