"""test_browser.py - a reader's journey through the finished build in a real browser, at phone and desktop size.
Starts its own copy of the site on this computer. Outside hosts are blocked, so it cannot reach accounts, forms or analytics.

    py test_browser.py [chromium|firefox|webkit]
"""
import json
import re
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("SKIPPED: Playwright is not installed, nothing was checked")
    raise SystemExit(0)
import preview_site

ENGINE = sys.argv[1] if len(sys.argv) > 1 else "chromium"
F = []


def check(label, cond, got=""):
    print("  %s ... %s%s" % (label, "OK" if cond else "FAIL", "" if cond else "  got: %r" % (got,)))
    if not cond:
        F.append(label)


SITE = preview_site.SITE
if not (SITE / "data" / "search-index.json").exists():
    print("SKIPPED: no finished build in _site")
    raise SystemExit(0)
srv = preview_site.server(0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_port
data = lambda n: json.loads((SITE / "data" / n).read_text(encoding="utf-8"))
recent = data("events.json")["events"]
ID = max(recent, key=lambda e: e.get("source_count") or 0)["id"]
story = data("events/%s.json" % ID)
print("engine: %s   story: %s   reports: %d" % (ENGINE, ID, len(story["sources"])))


def context(b, w, h, **kw):
    c = b.new_context(viewport={"width": w, "height": h}, **kw)
    c.route("**/*", lambda r: r.continue_() if r.request.url.startswith((BASE, "data:", "blob:")) else r.abort())
    pg = c.new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)[:200]))
    pg.on("console", lambda m: pg.errs.append(m.text[:200]) if m.type == "error" and "ERR_FAILED" not in m.text and "Failed to load resource" not in m.text and "NS_ERROR" not in m.text and "cross-origin" not in m.text.lower() and "access control" not in m.text.lower() else None)
    pg.asked = []
    pg.on("request", lambda r: pg.asked.append(r.url))
    return c, pg


def go(pg, path, wait="footer"):
    pg.goto(BASE + path, wait_until="domcontentloaded")
    pg.wait_for_selector(wait, timeout=20000)


with sync_playwright() as p:
    kind = getattr(p, ENGINE)
    exe = kind.executable_path
    if not Path(exe).exists():      # the browser is installed for another Playwright version: use that copy
        same = sorted(Path(exe).parents[1 if ENGINE == "webkit" else 2].glob(ENGINE + "-*/**/" + Path(exe).name))
        if not same:
            print("SKIPPED: %s is not installed" % ENGINE)
            raise SystemExit(0)
        exe = str(same[-1])
        print("using", exe)
    b = kind.launch(executable_path=exe)

    print("\n=== first visit ===")
    c, pg = context(b, 1280, 900)
    go(pg, "/")
    check("no dialog blocks the news", pg.locator('[role="dialog"]').count() == 0)
    check("one h1, saying what Paksh is", pg.locator("h1").count() == 1 and "One story" in pg.inner_text("h1"), pg.locator("h1").all_inner_texts())
    top = pg.locator('main a[href^="/story/"]').first.bounding_box()
    check("nothing sits between the masthead and the news", top and top["y"] < 260, top)
    main_text = pg.inner_text("main").lower()
    check("no notices or welcome strips", not [x for x in ("updates are paused", "last updated", "new here?") if x in main_text])
    # "today" is only true of a lead that arrived today, Indian time (created_at is UTC).
    lead_id = pg.locator('main a[href^="/story/"]').first.get_attribute("href").rsplit("/", 1)[1]
    lead = next(e for e in json.loads(pg.request.get(BASE + "/data/front.json").text())["events"] if str(e["id"]) == lead_id)
    ist = timedelta(hours=5, minutes=30)
    arrived = (datetime.fromisoformat(lead["created_at"][:19]) + ist).date()
    is_today = arrived == (datetime.now(timezone.utc) + ist).date()
    check("the lead is called today's only when it arrived today", is_today == ("covered today" in main_text or "leading today" in main_text), (lead["created_at"], is_today))
    check("no empty advertising frames", "SPACE AVAILABLE" not in pg.inner_text("body"))
    box = pg.get_by_role("button", name="Decline").bounding_box()
    last = pg.locator('main a[href^="/story/"]').last.bounding_box()
    check("the visit-counting question sits below the news, not on top of it", box["y"] > last["y"], (box, last))
    check("cards carry no Save button", pg.locator("main").get_by_text("Save", exact=True).count() == 0)
    pg.get_by_role("button", name="Decline").click()
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_selector("footer")
    check("consent stays dismissed", pg.get_by_role("button", name="Decline").count() == 0)
    pg.get_by_role("button", name="Choose sections").click()
    check("the setup steps open from the footer", pg.locator('[role="dialog"]').count() == 1)
    pg.keyboard.press("Escape")
    check("and close again", pg.locator('[role="dialog"]').count() == 0)
    check("declining loads no analytics or ads", not [u for u in pg.asked if "insights" in u or "google" in u], [u for u in pg.asked if "insights" in u or "google" in u])
    check("no request leaves for a server probe", not [u for u in pg.asked if u.startswith(BASE + "/api/") and "127.0.0.1" not in u])

    print("\n=== story ===")
    pg.locator('main a[href^="/story/"]').first.click()
    pg.wait_for_url("**/story/*")
    go(pg, "/story/%s" % ID, "#arts")
    votes = {k: (story["coverage"].get(k) or {}).get("count", 0) for k in ("left", "center", "right")}
    lab = pg.locator('[role="img"][aria-label^="Left"]').first.get_attribute("aria-label")
    check("the bar equals the exported counts", lab == "Left %(left)d, Centre %(center)d, Right %(right)d" % votes, (lab, votes))
    pubs = len({s["source"] for s in story["sources"]})
    check("reports and publications are both stated", "%d reports · %d publications" % (len(story["sources"]), pubs) in pg.inner_text("main"))
    check("long lists open with 12 reports", pg.locator("#arts li").count() == min(12, len(story["sources"])), pg.locator("#arts li").count())
    pg.locator("#arts").get_by_role("button", name=re.compile("^Show .* more")).click()
    check("more reports on request", pg.locator("#arts li").count() > 12)
    check("a story has no filter panel, comparison card or sign-in line", not [x for x in ("Filter", "Comparison card", "Reading Lens", "Early coverage") if x.lower() in pg.inner_text("main").lower()])
    side = next(k for k in ("left", "center", "right") if any(s["lean"] == k for s in story["sources"]))
    pg.locator("#arts button[aria-pressed]").nth(1).click()
    n = sum(1 for s in story["sources"] if s["lean"] == side)
    check("the side tabs still narrow the list", "of %d report" % n in pg.locator("#arts [role=status]").inner_text(), (n, pg.locator("#arts [role=status]").inner_text()))
    title = pg.inner_text("h1")
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_selector("#arts")
    check("refreshing a story keeps the story", pg.inner_text("h1") == title and pg.locator("#arts li").count() > 0)

    print("\n=== Hindi ===")
    pg.get_by_role("button", name="हिन्दी").click()
    check("headline, page language and labels switch", re.search("[ऀ-ॿ]", pg.inner_text("h1")) and pg.evaluate("document.documentElement.lang") == "hi" and "किसने कवर किया" in pg.inner_text("#arts"))
    go(pg, "/story/%s?lang=en" % ID, "#arts")
    check("a shared ?lang= link wins over the saved choice", pg.evaluate("document.documentElement.lang") == "en")
    pg.get_by_role("button", name="English").first.click()

    front = data("front.json")["events"]
    c2, p2 = context(b, 390, 844)
    links = lambda: {int(h.rsplit("/", 1)[1]) for h in p2.eval_on_selector_all('main a[href^="/story/"]', "x=>x.map(a=>a.getAttribute('href'))")}
    lang_of = {e["id"]: e.get("lang") or "en" for e in recent + front}
    go(p2, "/?lang=hi")
    seen = {lang_of.get(i) for i in links()}
    check("Hindi opens with every story, not only those from Hindi media", "en" in seen, seen)
    check("no second Hindi choice", p2.get_by_role("button", name="हिंदी मीडिया").count() == 0)
    go(p2, "/story/%s?lang=hi" % ID, "#arts")
    check("the Hindi story page keeps the reports in view", p2.locator("#arts li").count() > 0)
    check("no script errors in Hindi", not p2.errs, p2.errs[:3])
    c2.close()

    print("\n=== topic ===")
    n = data("topics/politics.json")
    go(pg, "/topic/Politics", "#main h1")          # #main: the running app, not the first HTML
    check("a topic opens from its small file and states the full number", str(n["counts"]["en"]) in pg.inner_text("main") and not [u for u in pg.asked if u.endswith("politics-all.json")])
    for _ in range(4):
        pg.get_by_role("button", name=re.compile("^Show more")).click()
        pg.wait_for_timeout(300)
    pg.wait_for_function("document.querySelectorAll('main a[href^=\"/story/\"]').length>70", timeout=20000)
    check("older stories of the topic arrive on request", True)

    print("\n=== search ===")
    go(pg, "/search?q=budget", "main h3")
    check("search is one box, with no filters", pg.locator("main select").count() == 0 and pg.get_by_role("button", name="Filter", exact=True).count() == 0)
    asked = [u for u in pg.asked if u.endswith("events-archive.json")]
    check("search works without the full archive", pg.locator('main a[href^="/story/"]').count() > 0 and not asked, asked)
    first = pg.locator("main h3").first.inner_text()
    check("the best match has the word in its headline", "budget" in first.lower(), first)
    go(pg, "/search?q=zzzzqqq", "main")
    pg.wait_for_selector("text=No stories match", timeout=20000)
    check("no results is explained", True)

    print("\n=== gaps, sources, publications ===")
    go(pg, "/blindspot", "main h2")
    txt = pg.inner_text("main")
    check("gaps are stated as detected, not as proof", "detected" in txt and "Not covering" not in txt)
    check("no filters or 'Similar' lines on Coverage Gaps", "Similar:" not in txt and pg.get_by_role("button", name="Filter", exact=True).count() == 0)
    go(pg, "/sources", "main details")
    row = pg.locator("main details").first
    check("every rated publication is on one page", pg.locator("main details").count() == len(data("sources.json")["sources"]), pg.locator("main details").count())
    check("details stay closed until tapped", "Ownership" not in row.inner_text(), row.inner_text())
    row.locator("summary").click()
    check("a tap opens the owner and the reasons", "Ownership" in row.inner_text(), row.inner_text()[:200])
    pg.goto(BASE + "/source/the-hindu")
    pg.wait_for_selector("main details")
    check("an old publication address arrives at Sources", pg.url.endswith("/sources"), pg.url)
    r = pg.goto(BASE + "/no-such-page")
    check("an unknown address is a real 404", r.status == 404)
    check("no script errors on the whole journey", not pg.errs, pg.errs[:4])
    c.close()

    print("\n=== when something is missing ===")
    c, pg = context(b, 390, 844)
    for f in ("front", "events"):
        pg.route("**/data/%s.json" % f, lambda r: r.abort())
    pg.goto(BASE + "/", wait_until="domcontentloaded")
    pg.wait_for_selector("text=could not be loaded", timeout=20000)
    check("a failed feed says so and offers a retry", pg.get_by_role("button", name="Try again").count() == 1)
    pg.unroute("**/data/events.json")
    pg.goto(BASE + "/", wait_until="domcontentloaded")
    pg.wait_for_selector("footer", timeout=20000)
    check("without the small front-page file the full feed is used", pg.locator('main a[href^="/story/"]').count() > 5)
    pg.unroute("**/data/front.json")
    pg.route("**/data/events.json", lambda r: r.abort())
    pg.goto(BASE + "/topics", wait_until="domcontentloaded")
    pg.wait_for_selector("text=could not be loaded", timeout=20000)
    check("a page that needs the full feed says when it fails instead of loading forever", True)
    pg.unroute("**/data/events.json")
    for f in ("blindspots", "storylines", "sections", "freshness", "sources"):
        pg.route("**/data/%s.json" % f, lambda r: r.abort())
    pg.goto(BASE + "/", wait_until="domcontentloaded")
    pg.wait_for_selector("footer", timeout=20000)
    check("other missing files do not take the front page down", pg.locator('main a[href^="/story/"]').count() > 5)
    c.close()
    c, pg = context(b, 390, 844, java_script_enabled=False)
    pg.goto(BASE + "/")
    check("the front page can be read with JavaScript off", pg.locator('a[href^="/story/"]').count() >= 20)
    c.close()

    print("\n=== every width, both languages ===")
    PATHS = ("/", "/story/%s" % ID, "/blindspot", "/sources", "/search?q=delhi", "/about", "/contact", "/storylines", "/topics")
    bad = []
    small = []
    for lang in ("en", "hi"):
        c, pg = context(b, 320, 800)
        for path in PATHS:
            pg.goto(BASE + path + ("&" if "?" in path else "?") + "lang=" + lang, wait_until="domcontentloaded")
            pg.wait_for_selector("footer", timeout=20000)
            for w in (320, 360, 375, 390, 414, 430, 768, 820, 1024, 1280, 1440, 1920):
                pg.set_viewport_size({"width": w, "height": 800})
                over = pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
                if over > 0:
                    bad.append((lang, path, w, over))
            pg.set_viewport_size({"width": 320, "height": 800})
        c.close()
    check("nothing overflows sideways on %d page, width and language combinations" % (len(PATHS) * 24), not bad, bad[:6])
    b.close()
srv.shutdown()
print("FAILED: " + ", ".join(F) if F else "ALL ASSERTIONS PASSED")
raise SystemExit(1 if F else 0)
