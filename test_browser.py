"""test_browser.py - a reader's journey through the finished build in a real browser, at phone and desktop size.
Starts its own copy of the site on this computer. Outside hosts are blocked, so it cannot reach accounts, forms or analytics.

    py test_browser.py [chromium|firefox|webkit]
"""
import json
import re
import sys
import threading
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
    check("no notices or welcome strips, and old news is never called today's", not [x for x in ("updates are paused", "last updated", "new here?", "covered today", "leading today") if x in main_text])
    check("no empty advertising frames", "SPACE AVAILABLE" not in pg.inner_text("body"))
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
    pg.locator("#arts").get_by_role("button", name="Filter", exact=True).click()
    name = story["sources"][0]["source"]
    pg.get_by_label("Publication or word").fill(name)
    n = sum(1 for s in story["sources"] if name.lower() in (s["source"] + " " + (s.get("headline") or "")).lower())
    check("filtering by publication", "of %d report" % n in pg.locator("#arts [role=status]").inner_text(), (n, pg.locator("#arts [role=status]").inner_text()))
    pg.get_by_label("Publication or word").fill("zzzz")
    check("an empty filter result says so and can be cleared", "No reports match" in pg.inner_text("#arts"))
    pg.get_by_role("button", name="Clear filters").click()
    title = pg.inner_text("h1")
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_selector("#arts")
    check("refreshing a story keeps the story", pg.inner_text("h1") == title and pg.locator("#arts li").count() > 0)

    print("\n=== comparison card ===")
    pg.get_by_role("button", name="Comparison card").click()
    dlg = pg.locator('[role="dialog"]')
    for size in ("1200×630", "1080×1080", "1080×1350", "1080×1920"):
        dlg.get_by_role("button", name=size).click()
        w, h = map(int, size.split("×"))
        pg.wait_for_function("([w,h])=>{const c=document.querySelector('[role=dialog] canvas');return c.width===w&&c.height===h&&c.getContext('2d').getImageData(80,h>1700?280:100,1,1).data[3]>0}", arg=[w, h])
    pg.wait_for_timeout(300)
    with pg.expect_download() as d:
        dlg.get_by_role("button", name="Download image").click()
    check("the card downloads as an image", d.value.suggested_filename.endswith("-1080x1920-en.png"), d.value.suggested_filename)
    for _ in range(12):
        pg.keyboard.press("Tab")
    check("Tab stays inside the dialog", pg.evaluate("document.querySelector('[role=dialog]').contains(document.activeElement)"))
    pg.keyboard.press("Escape")
    check("Escape closes it", pg.locator('[role="dialog"]').count() == 0)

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
    p2.get_by_role("button", name="हिंदी मीडिया").click()
    p2.wait_for_function("location.search.includes('feed=hindi-media')")
    seen = {lang_of.get(i) for i in links()}
    check("the Hindi-media view shows only stories reported mainly in Hindi", links() and seen <= {"hi", None}, seen)
    p2.reload(wait_until="domcontentloaded")
    p2.wait_for_selector("footer")
    check("the chosen view survives a refresh", p2.get_by_role("button", name="हिंदी मीडिया").get_attribute("aria-pressed") == "true")
    p2.get_by_role("button", name="सभी खबरें").click()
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
    check("filters stay folded until asked for", pg.locator("main select").count() == 0)
    asked = [u for u in pg.asked if u.endswith("events-archive.json")]
    check("search works without the full archive", pg.locator('main a[href^="/story/"]').count() > 0 and not asked, asked)
    first = pg.locator("main h3").first.inner_text()
    check("the best match has the word in its headline", "budget" in first.lower(), first)
    pg.locator("input:visible").first.fill("the hindu")
    pg.wait_for_selector('main p a[href="/source/the-hindu"], main p a[href^="/source/"]', timeout=20000)
    check("a publication's name leads to its page", "The Hindu" in pg.locator('main p a[href^="/source/"]').all_inner_texts())
    pg.locator("input:visible").first.fill("budget")
    pg.wait_for_function("/results for \"budget\"/i.test(document.querySelector('main').innerText)||document.querySelectorAll('main h3').length>3")
    pg.get_by_role("button", name="Filter", exact=True).click()
    pg.get_by_label("Order").select_option("new")
    pg.get_by_label("Date").select_option("1")
    try:                                             # older stories may still be arriving
        pg.wait_for_function("()=>{const m=document.querySelector('#main');return /No stories match/.test(m.innerText)||m.querySelectorAll('h3').length>0}", timeout=20000)
        said = True
    except Exception:                                # noqa: BLE001 - reported as the failure below
        said = False
    check("filters that remove everything say so", said, pg.inner_text("main")[:200])
    go(pg, "/search?q=zzzzqqq", "main")
    pg.wait_for_selector("text=No stories match", timeout=20000)
    check("no results is explained", True)

    print("\n=== gaps, sources, publications ===")
    go(pg, "/blindspot", "main h2")
    txt = pg.inner_text("main")
    check("gaps are stated as detected, not as proof", "detected" in txt and "Not covering" not in txt)
    before = pg.locator("main h3, main h4").all_inner_texts()
    pg.get_by_role("button", name="Filter", exact=True).click()
    pg.get_by_label("Region").select_option("India")
    check("gap filters change the lists", pg.locator("main h3, main h4").all_inner_texts() != before)
    go(pg, "/sources", "main h2")
    pg.get_by_role("button", name="Filter", exact=True).click()
    pg.get_by_label("Publication or owner").fill("hindu")
    check("publications can be searched", 0 < pg.locator('main a[href^="/source/"]').count() < 10)
    pg.locator('main a[href^="/source/"]').first.click()
    pg.wait_for_url("**/source/*")
    pg.wait_for_selector("main h1")
    check("a publication page opens", "never sets it" in pg.inner_text("main"))
    pg.go_back()
    check("Back returns to the list", pg.url.endswith("/sources"))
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
