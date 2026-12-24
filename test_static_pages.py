"""test_static_pages.py - readable pages, truthful dates, search index and address rules (static_pages.py and the
routing in export_static.py). Uses small in-memory fixtures. If a finished _site exists, its pages are checked too.
Run: py test_static_pages.py"""
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import export_static as ex
import preview_site
import static_pages as pages

ROOT = Path(__file__).parent
F = []


def check(label, cond, got=""):
    print("  %s ... %s%s" % (label, "OK" if cond else "FAIL", "" if cond else "  got: %r" % (got,)))
    if not cond:
        F.append(label)


now = datetime(2026, 11, 24, 12, 0)
print("=== dates ===")
check("GDELT day, RSS time and rubbish", [pages.parse_when(x, now)[0] and pages.parse_when(x, now)[0].isoformat() for x in ("20261120", "2026-11-20T10:00:00+05:30", "soon", "")]
      == ["2026-11-20T00:00:00", "2026-11-20T04:30:00", None, None])
check("a future date is clamped to now", pages.parse_when("2027-01-01T00:00:00", now)[0] == now)
check("a day without a time never becomes the 'latest report' when a real time exists",
      pages.report_span({"a": "20261121", "b": "2026-11-20T10:00:00"}, now) == ("2026-11-20T10:00:00", "2026-11-20T10:00:00") or
      pages.report_span({"a": "20261121", "b": "2026-11-20T10:00:00"}, now)[1] == "2026-11-20T10:00:00")
check("dates for search engines carry a timezone", pages.utc_z("2026-11-20T10:00:00.123") == "2026-11-20T10:00:00+00:00")

print("\n=== reports and pictures ===")
src = [{"source": "A", "headline": "Same: thing"}, {"source": "A", "headline": "Same thing"}, {"source": "B", "headline": "Same thing"}, {"source": "A", "headline": ""}, {"source": "A", "headline": ""}]
check("only a true repeat is dropped", len(pages.drop_repeated_reports(src)) == 4)
check("a picture on four stories is a logo, on three it is not",
      pages.generic_images([{"image_url": "x"}] * 4 + [{"image_url": "y"}] * 3) == {"x"})

print("\n=== monitoring status ===")
c = sqlite3.connect(":memory:")
c.execute("CREATE TABLE articles (id INTEGER PRIMARY KEY, source, language, fetched_at)")
c.executemany("INSERT INTO articles (source,language,fetched_at) VALUES (?,?,?)",
              [("A", "en", "2026-11-22T00:00:00"), ("B", "hi", "2026-11-24T01:00:00"), ("C", "en", "2026-11-24T10:00:00")])
st = pages.feed_status(c, [], ["A", "B", "Z"])
check("counts only rated publications heard from in the last active day", (st["rated_publications"], st["rated_publications_active"]) == (3, 1), st)

print("\n=== news sitemap ===")
import xml.etree.ElementTree as ET
ns = pages.news_sitemap("https://x", [{"id": 1, "title": "A & B <c>", "published_at": "2026-11-24T10:00:00"}, {"id": 2, "title": "Old", "published_at": "2026-11-20T10:00:00"}], now)
check("only the last two days, valid XML, dated with a timezone", [u[0].text for u in ET.fromstring(ns.encode())] == ["https://x/story/1"] and "2026-11-24T10:00:00+00:00" in ns)
check("no file at all while updates are paused", pages.news_sitemap("https://x", [{"id": 2, "title": "Old", "published_at": "2026-11-20T10:00:00"}], now) == "")

print("\n=== search index and HTML ===")
ix = pages.search_index([({"id": 7, "title": "T", "lean_counts": {"left": 1}, "created_at": "2026-11-24T10:00:00.5"}, {"B", "Q"})], ["A", "B"])
check("one compact row, unknown publications ignored", ix["rows"] == [[7, "T", "", "", "", "en", "2026-11-24T10:00", [1, 0, 0, 0], [1]]], ix["rows"])
evil = '"><script>alert(1)</script>'
page = pages.outlet_page({"name": evil, "id": "x", "rationale": evil}, [{"id": 1, "title": evil}], 1)
check("text from feeds cannot become markup", "<script>" not in page)
shell = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
out = pages.set_body(shell, page, pages.breadcrumb("https://x", ("</script>", "/")))
check("the two markers the exporter relies on survive once each", out.count('<div id="root">') == 1 and out.count('<script src="/static/app.js"></script>') == 1)
check("structured data cannot close its own tag", "</script>\"" not in out.split("application/ld+json")[-1][:120])

print("\n=== addresses: the app and the host agree ===")
jsx = (ROOT / "static" / "app.jsx").read_text(encoding="utf-8")
parse = jsx[jsx.index("function parsePath()"):jsx.index("const SECTION_ORDER")]
views = set(re.findall(r'"([a-z-]+)"', re.search(r"seg\.length===1 && \[(.*?)\]\.includes", parse).group(1))) | {"search"}
exp = (ROOT / "export_static.py").read_text(encoding="utf-8")
hubs = set(re.findall(r'^\s+\("([a-z-]+)", ".*?\| Paksh"\)', exp, re.M))
check("every in-app screen has a page or is listed in APP_ONLY_ROUTES", views == hubs | set(ex.APP_ONLY_ROUTES), views ^ (hubs | set(ex.APP_ONLY_ROUTES)))
check("nested screens are parsed", all('seg[0]==="%s"' % x in parse for x in ("story", "topic", "section", "source", "storyline")))

site = ROOT / "_site"
if (site / "data" / "search-index.json").exists():
    print("\n=== the finished build ===")
    R = lambda p: preview_site.resolve(p)
    idx = json.loads((site / "data" / "search-index.json").read_text(encoding="utf-8"))
    ids = [r[0] for f in ("search-index", "search-index-older") for r in json.loads((site / "data" / (f + ".json")).read_text(encoding="utf-8"))["rows"]]
    front = json.loads((site / "data" / "front.json").read_text(encoding="utf-8"))["events"]
    full = json.loads((site / "data" / "events.json").read_text(encoding="utf-8"))["events"]
    lead = lambda ev, lang: [e["id"] for e in sorted((e for e in ev if (e.get("lang") or "en") == lang and e.get("region") != "World" and e.get("topic") != "Sports"), key=lambda e: -(e.get("feed_rank") or 0))[:30]]
    check("the small front-page file gives the same front page as the full feed, in both languages", all(lead(front, x) == lead(full, x) and lead(full, x) for x in ("en", "hi")))
    fr = json.loads((site / "data" / "freshness.json").read_text(encoding="utf-8"))
    check("search covers every published story", len(ids) == len(set(ids)) == fr["event_count"], (len(ids), fr["event_count"]))
    ok = ["/", "/about", "/sources", "/blindspot", "/contact", "/privacy", "/storylines", "/topics", "/search", "/login", "/saved", "/story/%s" % ids[0], "/topic/Politics", "/section/economy"]
    check("real addresses answer 200", all(R(p)[0] == 200 and R(p)[1] for p in ok), [p for p in ok if R(p)[0] != 200 or not R(p)[1]])
    gone = ["/nonsense", "/story/999999999", "/source/none", "/wp-admin", "/storyline/none", "/data/none.json", "/../paksh_paths.py"]
    check("addresses that do not exist answer 404", all(R(p)[0] == 404 for p in gone), [(p, R(p)[0]) for p in gone if R(p)[0] != 404])
    s_ids = [x["id"] for x in json.loads((site / "data" / "sources.json").read_text(encoding="utf-8"))["sources"]]
    check("every rated publication has a page and a data file", all((site / "source" / (i + ".html")).exists() and (site / "data" / "outlets" / (i + ".json")).exists() for i in s_ids))
    home = (site / "index.html").read_text(encoding="utf-8")
    check("the homepage HTML itself contains real headlines and links", home.count('href="/story/') >= 20 and "<h1" in home)
    t = {}
    for f in [*site.glob("*.html"), *(site / "source").glob("*.html"), *(site / "topic").glob("*.html"), *(site / "section").glob("*.html"), *(site / "storyline").glob("*.html")]:
        h = f.read_text(encoding="utf-8")
        t[f.relative_to(site).as_posix()] = (re.search(r"<title>(.*?)</title>", h).group(1), (re.search(r'name="description" content="(.*?)"', h) or [0, ""])[1],
                                             (re.search(r'rel="canonical" href="(.*?)"', h) or [0, ""])[1], h.count("<h1"))
    idxd = {k: v for k, v in t.items() if k not in ("404.html", "app.html")}
    canon = [v[2] for v in idxd.values()]
    check("each page names itself as canonical, no two the same", len(set(canon)) == len(canon) and all(canon), len(canon) - len(set(canon)))
    check("each page has its own description", len({v[1] for v in idxd.values()}) == len(idxd), len(idxd) - len({v[1] for v in idxd.values()}))
    check("each page has one h1", all(v[3] == 1 for v in idxd.values()), [k for k, v in idxd.items() if v[3] != 1][:5])
    sm = (site / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    miss = [u for u in locs if u.startswith(ex.SITE_URL) and R(u[len(ex.SITE_URL):] or "/")[0] != 200]
    check("every address in the sitemap opens (%d checked)" % len(locs), not miss, miss[:5])
    check("private screens are not in the sitemap", not any(u.endswith("/" + a) for u in locs for a in ex.APP_ONLY_ROUTES))
    st = json.loads((site / "data" / "events" / ("%s.json" % ids[0])).read_text(encoding="utf-8"))
    ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', (site / "story" / ("%s.html" % ids[0])).read_text(encoding="utf-8"), re.S)]
    art = next(x for x in ld if x.get("@type") == "NewsArticle")
    check("story structured data: dates have a timezone and are in order", art["datePublished"].endswith("+00:00") and art["dateModified"] >= art["datePublished"], art)
    check("story bar counts equal the publications listed for each side, one per owner",
          all((st["coverage"].get(k) or {}).get("count", 0) <= len((st["coverage"].get(k) or {}).get("sources", [])) for k in ("left", "center", "right")))
else:
    print("\nSKIPPED: no finished build in _site, page checks not run")
print("FAILED: " + ", ".join(F) if F else "ALL ASSERTIONS PASSED")
raise SystemExit(1 if F else 0)
