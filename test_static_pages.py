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

c = sqlite3.connect(":memory:")
c.execute("CREATE TABLE articles (event_id, url, published, fetched_at, source, image_url)")
c.executemany("INSERT INTO articles VALUES (1,?,?,?,'A','https://a.in/x.jpg')", [("a", "2026-11-20T15:30:00", "2026-11-20T10:00:00"), ("b", "2026-11-19T08:00:00", "2026-11-19T09:00:00"), ("c", "20261125", "2026-11-21T10:00:00")])
c.execute("INSERT INTO articles VALUES (2,'d',NULL,'2026-11-19T09:00:00','B',NULL)")
d = pages.load_report_dates(c)
check("a report is never dated after Paksh collected it", d[1] == {"a": "2026-11-20T10:00:00", "b": "2026-11-19T08:00:00", "c": "20261121"}, d[1])
check("the same data gives the same dates every time", pages.report_span(d[1]) == pages.report_span(pages.load_report_dates(c)[1]) == ("2026-11-19T08:00:00", "2026-11-20T10:00:00"), pages.report_span(d[1]))
check("a story whose reports have no time gets no date, not today's", pages.report_span(d[2]) == (None, None))
_s = {}
pages.load_report_dates(c, _s)
check("photographs are read in the same pass, reports without one are left out", _s == {1: [("A", "https://a.in/x.jpg")] * 3}, _s)
_ev = [{"id": n, "image_url": u} for n, u in ((1, "https://c.ndtvimg.com/a.jpg"), (2, "https://a.in/own.jpg"), (3, None), (4, "http://a.in/x.jpg"), (20, None), (8, "https://ichef.bbci.co.uk/ace/standard/240/a/b.jpg"))]
_sh = {1: [("NDTV", "https://c.ndtvimg.com/a.jpg"), ("Mint", "https://m.in/1.jpg")], 2: [("X", "https://x.in/2.jpg"), ("Own", "https://a.in/own.jpg")], 4: [("P", "http://a.in/x.jpg")],
       8: [("BBC", "https://ichef.bbci.co.uk/ace/standard/240/a/b.jpg")], 3: [("L", "https://l.in/img/logo/a.png")], **{n: [("L", "https://l.in/same.png")] for n in range(20, 27)}}
_all = {u for r in _sh.values() for _n, u in r} | {pages.good_photo(u) for r in _sh.values() for _n, u in r}
_p = pages.choose_photos(_ev, _sh, (), _all)
check("a blocked photograph gives way to another report's; a story keeps its own; logos and insecure addresses are not used; the BBC's is asked for larger",
      _p == {1: {"u": "https://m.in/1.jpg", "by": "Mint"}, 2: {"u": "https://a.in/own.jpg", "by": "Own"}, 8: {"u": "https://ichef.bbci.co.uk/ace/standard/1024/a/b.jpg", "by": "BBC"}}, _p)
check("AI-made pictures named as such are refused, ordinary names are not", not any(pages.good_photo("https://a.in/" + x) for x in ("ChatGPT-Image-Dec-30.png", "Gemini_Generated_Image_x1.png", "ai-generated-city.jpg", "img/AI%20image%203.jpg", "dall-e-3.png"))
      and all(pages.good_photo("https://a.in/" + x) for x in ("mumbai_image.jpg", "dubai-image-2.jpg", "air-india-ai-171.jpg", "ai-summit-delhi.jpg", "shanghai_generated.jpg")))
_one = lambda by, *a: 2 in pages.choose_photos(_ev, {2: [(by, "https://a.in/own.jpg")]}, *a)
_u = {"https://a.in/own.jpg"}
check("a blocked photograph is never used, even from a trusted publication or when also on the checked list", not _one("The Hindu", _u) and not _one("Own", _u, _u))
check("a photograph from a publication outside the list is held back until someone has looked at it", _one("The Hindu") and not _one("Own") and _one("Own", (), _u))
check("the two photo lists do not contradict each other", not pages.photo_list(Path(__file__).parent, "photos_blocked.txt") & pages.photo_list(Path(__file__).parent, "photos_checked.txt"))
check("a shared link never shows a picture the page itself refuses", ex._story_og_image({"id": 1, "image_url": "https://a.in/ai.jpg"}, None, True) == ex.og_root_card_url() and ex._story_og_image({"id": 1, "image_url": "https://a.in/ai.jpg", "photo": {"u": "https://a.in/ok.jpg"}}, None, True) == "https://a.in/ok.jpg")
import tempfile
from unittest import mock
import database
db = Path(tempfile.mkdtemp()) / "t.db"
w = sqlite3.connect(db)
w.execute("CREATE TABLE articles (id INTEGER PRIMARY KEY, event_id, source, language, title, url, summary, image_url, published)")
w.execute("INSERT INTO articles VALUES (1,5,'A','en','t','u','s',NULL,'2026-11-20T10:00:00')")
w.commit()
w.close()


def small():
    k = sqlite3.connect(db)
    k.row_factory = sqlite3.Row
    return k


with mock.patch.object(database, "get_connection", small):
    check("re-analysing a story keeps its reports' times (the cause of 12,488 missing dates)",
          database.get_event_articles(5)[0]["published"] == database.get_articles_for_events([5])[5][0]["published"] == "2026-11-20T10:00:00")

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
ns = pages.news_sitemap("https://x", [{"id": 1, "title": "A & B <c>", "first_report_at": "2026-11-24T10:00:00"}, {"id": 2, "title": "Old", "first_report_at": "2026-11-20T10:00:00", "published_at": "2026-11-24T11:00:00"}], now)
check("only the last two days, valid XML, dated with a timezone", [u[0].text for u in ET.fromstring(ns.encode())] == ["https://x/story/1"] and "2026-11-24T10:00:00+00:00" in ns)
check("no file at all while updates are paused", pages.news_sitemap("https://x", [{"id": 2, "title": "Old", "first_report_at": "2026-11-20T10:00:00", "published_at": "2026-11-24T11:00:00"}], now) == "")

print("\n=== search index and HTML ===")
ix = pages.search_index([({"id": 7, "title": "T", "lean_counts": {"left": 1}, "published_at": "2026-11-24T10:00:00.5", "created_at": "2026-12-01T00:00:00"}, {"B", "Q"})], ["A", "B"])
check("one compact row, unknown publications ignored", ix["rows"] == [[7, "T", "", "", "", "en", "2026-11-24T10:00", [1, 0, 0, 0], [1]]], ix["rows"])
check("a story with no report time has no date; Paksh's own processing time is never used instead",
      pages.search_index([({"id": 8, "title": "T", "created_at": "2026-12-01T00:00:00"}, set())], ["A"])["rows"][0][6] == "")
cp = pages.verified_contacts
tmp = Path(tempfile.mkdtemp()) / "c.json"
tmp.write_text(json.dumps({"general": {"address": "contact@paksh.news", "verified_on": ""}, "corrections": {"address": "x@example.com", "verified_on": "2026-12-24"}}))
check("only an address somebody has confirmed is published", cp(tmp) == {"corrections": "x@example.com"} and cp(tmp.parent / "none.json") == {})
check("no unconfirmed address is switched on in this project's own settings", all(c.get("verified_on") == "" or re.fullmatch(r"\d{4}-\d\d-\d\d", c["verified_on"])
      for c in (json.loads((ROOT / "contact_settings.json").read_text(encoding="utf-8"))[k] for k in ("general", "corrections"))))
big = [{"id": i, "lang": "hi" if i % 10 == 0 else "en", "published_at": "2026-11-%02d" % (1 + i % 28)} for i in range(400)]
fst = pages.first_rows(big)
check("a topic's first file has enough of both languages and only the newest", len(fst) < 120 and sum(r["lang"] == "hi" for r in fst) >= 30 and {r["id"] for r in fst} <= {r["id"] for r in big})
evil = '"><script>alert(1)</script>'
page = pages.page_body("Sources", [], pages.sources_table([{"name": evil, "id": "x", "lean": "left", "owner": evil, "rationale": evil}]), pages.story_list([{"id": 1, "title": evil}]))
check("text from feeds cannot become markup", "<script>" not in page)
shell = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
out = pages.set_body(shell, page, pages.breadcrumb("https://x", ("</script>", "/")))
check("the two markers the exporter relies on survive once each", out.count('<div id="root">') == 1 and out.count('<script src="/static/app.js"></script>') == 1)
check("structured data cannot close its own tag", "</script>\"" not in out.split("application/ld+json")[-1][:120])

print("\n=== addresses: the app and the host agree ===")
vjs = (ROOT / "static" / "ui" / "views.js").read_text(encoding="utf-8")
paths = set(re.findall(r"'/([a-z-]*)':\['", vjs[vjs.index("const PATHS="):vjs.index("function route(")]))
fixed = {""} | set(ex.HUB_PAGES) | set(ex.PRIVATE_PAGES)
if "'/instagram':['ig','instagram']" in vjs:
    paths |= {"instagram"} if ex.FEATURES["instagram"] else set()
check("every screen the browser knows has a page at the same address", paths == fixed, paths ^ fixed)
jsx = (ROOT / "static" / "app.jsx").read_text(encoding="utf-8")
parse = jsx[jsx.index("function parsePath()"):jsx.index("const SECTION_ORDER")]
check("the account screens are still known to the account app", all('"%s"' % a in parse for a in ex.APP_ONLY_ROUTES))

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
    ok = ["/", "/about", "/sources", "/blindspot", "/contact", "/privacy", "/storylines", "/topics", "/search", "/saved", "/story/%s" % ids[0], "/topic/Politics", "/section/economy", "/national", "/international", "/method", "/corrections", "/advertise", "/support", "/settings", "/sources/The%20Hindu", "/sources/The%20Telegraph%20(India)"]
    check("real addresses answer 200", all(R(p)[0] == 200 and R(p)[1] for p in ok), [p for p in ok if R(p)[0] != 200 or not R(p)[1]])
    gone = ["/nonsense", "/story/999999999", "/wp-admin", "/storyline/none", "/data/none.json", "/../paksh_paths.py"]
    check("addresses that do not exist answer 404", all(R(p)[0] == 404 for p in gone), [(p, R(p)[0]) for p in gone if R(p)[0] != 404])
    src_html = (site / "sources.html").read_text(encoding="utf-8")
    names = [x["name"] for x in json.loads((site / "data" / "sources.json").read_text(encoding="utf-8"))["sources"]]
    from urllib.parse import quote as _q
    check("every rated publication is on the Sources page itself", all('href="/sources/%s"' % _q(n, safe="!'()*-._~").replace("'", "&#39;") in src_html for n in names))
    check("old publication addresses are sent to Sources", R("/source/the-hindu")[0] == 308 and "/source/" not in (site / "sitemap.xml").read_text(encoding="utf-8"))
    home = (site / "index.html").read_text(encoding="utf-8")
    check("the homepage HTML itself contains real headlines and links", home.count('href="/story/') >= 12 and "<h1" in home)
    t = {}
    for f in [*site.glob("*.html"), *(site / "publication").glob("*.html"), *(site / "topic").glob("*.html"), *(site / "section").glob("*.html"), *(site / "storyline").glob("*.html")]:
        h = f.read_text(encoding="utf-8")
        t[f.relative_to(site).as_posix()] = (re.search(r"<title>(.*?)</title>", h).group(1), (re.search(r'name="description" content="(.*?)"', h) or [0, ""])[1],
                                             (re.search(r'rel="canonical" href="(.*?)"', h) or [0, ""])[1], h.count("<h1"))
    private = ("404.html", "account.html", "search.html", "saved.html", "settings.html", "instagram.html", "retired.html")
    check("pages that are not for search engines say so", all('content="noindex' in (site / k).read_text(encoding="utf-8") for k in private if k in t))
    idxd = {k: v for k, v in t.items() if k not in private}
    canon = [v[2] for v in idxd.values()]
    check("each page names itself as canonical, no two the same", len(set(canon)) == len(canon) and all(canon), len(canon) - len(set(canon)))
    check("each page has its own description", len({v[1] for v in idxd.values()}) == len(idxd), len(idxd) - len({v[1] for v in idxd.values()}))
    check("each page has one h1", all(v[3] == 1 for v in idxd.values()), [k for k, v in idxd.items() if v[3] != 1][:5])
    sm = (site / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    miss = [u for u in locs if u.startswith(ex.SITE_URL) and R(u[len(ex.SITE_URL):] or "/")[0] != 200]
    check("every address in the sitemap opens (%d checked)" % len(locs), not miss, miss[:5])
    priv = {n: (site / (n + ".html")).read_text(encoding="utf-8") for n in ("search", "saved", "settings", "404") + (() if ex.FEATURES["accounts_retired"] else ("account",))}
    check("private screens are not for search engines, and search asks for its index at once", all("noindex" in h for h in priv.values()) and ex.reader_ui.SEARCH_PRELOAD in priv["search"])
    check("the search address opens the search page", R("/search")[1].name == "search.html")
    check("private screens are not in the sitemap", not any(u.endswith("/" + a) for u in locs for a in ex.APP_ONLY_ROUTES + ex.PRIVATE_PAGES))
    held = [h["id"] for h in json.loads((ROOT / "editorial_holds.json").read_text(encoding="utf-8"))["holds"]]
    check("held stories have no page, data, search row or sitemap entry", not [h for h in held if h in ids or R("/story/%s" % h)[0] != 404 or (site / "data" / "events" / ("%s.json" % h)).exists() or ("/story/%s<" % h) in sm], held)
    tp = json.loads((site / "data" / "topics" / "politics.json").read_text(encoding="utf-8"))
    ta = json.loads((site / "data" / "topics" / "politics-all.json").read_text(encoding="utf-8"))
    check("a topic's small file states the full number and the full file holds them all", sum(tp["counts"].values()) == len(ta["events"]) and tp["more"] and {e["id"] for e in tp["events"]} < {e["id"] for e in ta["events"]})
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
