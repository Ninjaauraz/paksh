"""audit_site.py - read every page in the finished build and check what a search engine would see.  py tools/audit_site.py [site folder] [--json f]"""
import collections
import html
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
args = [a for a in sys.argv[1:] if not a.startswith("--")]
SITE = Path(args[0] if args else ROOT / "_site").resolve()
DOMAIN = "https://paksh.news"
G = lambda rx, s: (re.search(rx, s, re.S) or [None, ""])[1]


def page(job):
    url, site = job
    path = url[len(DOMAIN):] or "/"
    f = Path(site) / ((path.strip("/") or "index") + ".html")
    if not f.exists():
        from urllib.parse import unquote
        f = Path(site) / ((unquote(path).strip("/") or "index") + ".html")
        if not f.exists():
            return url, ["no page file"], {}
    s = f.read_text(encoding="utf-8")
    bad = []
    title, desc = html.unescape(G(r"<title>(.*?)</title>", s)), html.unescape(G(r'<meta name="description" content="(.*?)"', s))
    canon = G(r'<link rel="canonical" href="(.*?)"', s)
    body = s.split("<body", 1)[-1]
    text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", " ", body, flags=re.S))))
    if not title: bad.append("no title")
    if not desc: bad.append("no description")
    if canon != url: bad.append("canonical differs")
    if re.search(r'<meta name="robots" content="[^"]*noindex', s): bad.append("noindex in sitemap")
    if not re.search(r"<h1", body): bad.append("no h1")
    if not re.search(r'<html[^>]* lang="en', s): bad.append("no language")
    if len(text) < 200: bad.append("thin")
    ld, undated = [], False
    for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        try:
            d = json.loads(x)
            ld += d if isinstance(d, list) else d.get("@graph", [d])
        except ValueError:
            bad.append("broken structured data")
    if "/story/" in url:
        na = [d for d in ld if d.get("@type") == "NewsArticle"]
        if not na: bad.append("no NewsArticle")
        else:
            if not na[0].get("headline"): bad.append("no headline in structured data")
            if not na[0].get("datePublished"): undated = True
            elif na[0].get("dateModified", "9") < na[0]["datePublished"]: bad.append("modified before published")
            if na[0].get("headline", "~")[:60] not in text and na[0].get("headline", "~")[:60] not in title: bad.append("headline not on page")
        if not re.search(r'<a [^>]*href="https?://(?!paksh\.news)', body): bad.append("no report links")
        if "og:image" not in s: bad.append("no share picture")
    return url, bad, {"title": title, "desc": desc, "undated": undated}


def main():
    xml = "".join(p.read_text(encoding="utf-8") for p in sorted(SITE.glob("sitemap*.xml")) if "news" not in p.name)
    urls = [html.unescape(u) for u in re.findall(r"<loc>(.*?)</loc>", xml) if not u.endswith(".xml")]
    out = collections.Counter()
    ex = collections.defaultdict(list)
    meta = {}
    with ProcessPoolExecutor(4) as ex_:
        for u, bad, m in ex_.map(page, [(u, str(SITE)) for u in urls], chunksize=200):
            meta[u] = m
            for x in bad:
                out[x] += 1
                ex[x].append(u)
    kinds = collections.Counter(u[len(DOMAIN):].strip("/").split("/")[0] or "home" for u in urls)
    print("addresses in the sitemap: %d (%d repeated)" % (len(urls), len(urls) - len(set(urls))), dict(kinds.most_common()))
    for k in ("title", "desc"):
        d = collections.Counter(m[k] for m in meta.values() if m.get(k))
        dup = {t: n for t, n in d.items() if n > 1}
        pub = collections.Counter(m[k] for u, m in meta.items() if "/source/" in u and m.get(k))
        print("repeated %s: %d values over %d pages; among publication pages: %d" % (k, len(dup), sum(dup.values()), sum(n for n in pub.values() if n > 1)), [t[:60] for t in list(dup)[:3]])
    print("stories with no known date, and none claimed: %d" % sum(bool(m.get("undated")) for m in meta.values()))
    print("problems:", dict(out) or "none")
    for k, v in ex.items():
        print("  ", k, v[:4])
    stories = {u.rsplit("/", 1)[1] for u in urls if "/story/" in u}
    pages = {p.stem for p in (SITE / "story").glob("*.html")}
    print("story pages not in sitemap: %d   sitemap stories without page: %d" % (len(pages - stories), len(stories - pages)))
    holds = [str(h["id"]) for h in json.loads((ROOT / "editorial_holds.json").read_text(encoding="utf-8"))["holds"]]
    leak = []
    for h in holds:
        rx = re.compile(r'(?:story/|og/|events/|storyline/|"id": ?|"story_id": ?"?|\[)%s(?!\d)' % h)
        files = [p for p in SITE.glob("*.*") if p.suffix in (".html", ".xml", ".json")] + [p for d in ("data", "topic", "rss", "source", "section", "storyline") for p in (SITE / d).rglob("*") if p.is_file()]
        leak += [str(p.relative_to(SITE)) for p in files if rx.search(p.name + " " + p.read_text(encoding="utf-8", errors="replace"))]
        leak += [str(q) for q in ("story/%s.html" % h, "data/events/%s.json" % h, "static/og/%s.png" % h) if (SITE / q).exists()]
    print("held stories %s found in: %s" % (holds, leak or "nothing"))
    return 1 if out or leak else 0


if __name__ == "__main__":
    raise SystemExit(main())
