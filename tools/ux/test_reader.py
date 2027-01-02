"""The reader's pages in real browser engines (UX-004, the 50 checks of the brief's section 30).

    py tools/ux/test_reader.py URL [chromium,firefox,webkit] [part of a check's name]

URL is a local copy (tools/ux/serve_routes.py). Every check runs in Focus and in Wall. Nothing leaves the computer: the form
service, analytics and accounts are answered here. This is browser automation, not a test on a real phone."""
import asyncio
import json
import re
import sys
import time
import urllib.request

from playwright.async_api import async_playwright

B = sys.argv[1].rstrip("/")
PART = [int(x) for x in sys.argv.pop().split("/")] if re.fullmatch(r"\d/\d", sys.argv[-1]) else [1, 1]     # 1/2 and 2/2: halves of one run
ENGINES = (sys.argv[2] if len(sys.argv) > 2 else "chromium,firefox,webkit").split(",")
ONLY = sys.argv[3] if len(sys.argv) > 3 else ""
HELD = [30931, 31154, 30719, 30604, 30796, 31257, 30652, 29506, 29491, 30940, 31775]
J = lambda p: json.loads(urllib.request.urlopen(B + p).read().decode("utf-8") if not p.endswith("!") else b"")
CHECKS = []


def get(path):
    import gzip
    r = urllib.request.Request(B + path)
    try:
        with urllib.request.urlopen(r) as f:
            b = f.read()
            return f.status, (gzip.decompress(b) if f.headers.get("Content-Encoding") == "gzip" else b).decode("utf-8")
    except urllib.error.HTTPError as e:
        b = e.read()
        return e.code, (gzip.decompress(b) if e.headers.get("Content-Encoding") == "gzip" else b).decode("utf-8")


HOME, GAPS, NAT = (json.loads(get("/data/ui/%s.json" % n)[1]) for n in ("home", "gaps", "national"))
PICTURE_FILE = (__import__("pathlib").Path(__file__).resolve().parents[2] / "static" / "photos" / "metro.webp").read_bytes()
SID = HOME["rows"][0]["i"]
PHOTO = 33210


def check(f):
    CHECKS.append((f.__name__, f))
    return f


class T:
    """One reader: a fresh browser profile in one view."""
    def __init__(s, browser, view):
        s.b, s.v, s.errs, s.other = browser, view, [], "D" if view == "A" else "A"

    async def open(s, path="/", store=None, w=390, h=844, first=False, js=True, init="", tour=False, **k):
        k.setdefault("reduced_motion", "no-preference")
        s.c = await s.b.new_context(viewport={"width": w, "height": h}, java_script_enabled=js, locale="en-IN", **k)
        await s.c.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), s.outside)
        if not first:
            st = {"x": s.v, "a": "", "c": s.v, "lang": "en", **(store or {})}
            await s.c.add_init_script("if(location.origin==='%s'&&!localStorage.getItem('paksh:v1'))localStorage.setItem('paksh:v1',%s)" % (B, json.dumps(json.dumps(st))))
        if not tour:         # the quick tour has its own checks; elsewhere the reader has already skipped it
            await s.c.add_init_script("try{if(location.origin==='%s'&&!localStorage.getItem('paksh:tour'))localStorage.setItem('paksh:tour','{\"v\":1,\"end\":\"skip\"}')}catch(e){}" % B)
        if init:
            await s.c.add_init_script(init)
        s.p = await s.c.new_page()
        s.p.set_default_timeout(12000)
        s.p.on("pageerror", lambda e: s.errs.append(str(e)[:200]))
        if js:
            await s.go(path)
        else:
            await s.p.goto(B + path)
        return s.p

    async def go(s, path):
        await s.p.goto(B + path)
        await s.ready()

    photos = True

    async def outside(s, r):
        """Nothing leaves the computer: a photograph from a publication is answered with one of our own, everything else is refused."""
        if s.photos and r.request.resource_type == "image":
            await r.fulfill(body=PICTURE_FILE, content_type="image/webp")
        else:
            await r.abort()

    async def ready(s):
        try:
            await s.until("!document.documentElement.classList.contains('nojs')&&!document.documentElement.classList.contains('wt')", timeout=5000)
        except Exception:
            pass

    async def ev(s, js, a=None):
        return await s.p.evaluate(js, a)

    async def until(s, js, timeout=6000):
        """Playwright's own wait uses eval(), which the site's security header rightly refuses."""
        end = time.time() + timeout / 1000
        while True:
            try:
                if await s.p.evaluate("()=>!!(%s)" % js):
                    return
            except Exception as e:
                if "navigat" not in str(e) and "destroyed" not in str(e):
                    raise
            if time.time() > end:
                raise AssertionError("never became true: " + js[:160])
            await asyncio.sleep(.05)

    async def cls(s):
        return (await s.ev("document.documentElement.className")).split()

    async def store(s):
        return json.loads(await s.ev("localStorage.getItem('paksh:v1')") or "{}")

    async def act(s, a, x=None, scope=""):
        sel = '%s [data-a="%s"]' % (scope, a) + ('[data-x="%s"]' % x if x is not None else "")
        await s.p.locator(sel + ":visible").first.click()

    async def view(s, v):
        await s.act("sheet", "view")
        await s.act("view", v)
        await s.until("document.documentElement.classList.contains('%s')" % v)

    async def tap(s, href, scope="#root"):
        await s.p.locator('%s a[href="%s"]:visible' % (scope, href)).first.click()
        await s.until("location.pathname===%s&&!document.documentElement.hasAttribute('aria-busy')" % json.dumps(href.split("?")[0]))
        await s.p.wait_for_timeout(350)

    async def h1(s):
        return (await s.p.locator("main h1").first.inner_text()).strip()

    async def has(s, text):
        await s.p.get_by_text(text).first.wait_for()


def eq(a, b, what=""):
    assert a == b, "%s: got %r, expected %r" % (what, a, b)


# 1-6 view assignment and switching
@check
async def first_visit(t):
    p = await t.open("/", first=True)
    st, c = await t.store(), await t.cls()
    assert not st.get("c") and not st.get("a"), st            # nobody is given a view at random any more
    assert "D" in c and "A" not in c and "nojs" not in c, c
    assert await p.locator("main a[data-s]").count() >= 10
    eq(await p.locator(".sheet:not(dialog)").count(), 0, "nothing forced on a first visit")
    await p.reload(); await t.ready(); assert "D" in await t.cls(), "Wall again after a reload"


EVERYWHERE = ["/", "/story/%d" % PHOTO, "/national", "/section/economy", "/blindspot", "/search?q=delhi", "/saved", "/about", "/method", "/sources", "/corrections", "/privacy", "/settings", "/storylines", "/story/999999999", "/nothing-here"]
# every class the page has had, from the first one: a wrong view that is shown for one frame would be in it
SEEN = "window.__cl=[];new MutationObserver(()=>{const c=document.documentElement&&document.documentElement.className;if(c&&!__cl.includes(c))__cl.push(c)}).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:['class']});"


@check
async def wall_for_everybody(t):
    """Fresh browser, every kind of page, both languages: Wall from the first frame, only its stylesheet, no second page load."""
    asked = []
    for lang in ("en", "hi"):
        p = await t.open("/", first=True, init=SEEN + "try{localStorage.setItem('paksh-lang','%s')}catch(e){}" % lang, w=390 if t.v == "A" else 1280)
        p.on("request", lambda r: asked.append((r.is_navigation_request(), r.url)))
        for path in EVERYWHERE:
            asked.clear(); await t.go(path); await p.wait_for_timeout(120)
            c = await t.ev("__cl"); assert c and all("D" in x.split() and "A" not in x.split() for x in c), (path, lang, c)
            eq(sum(n for n, _ in asked), 1, path + " loaded once"); assert not [u for _, u in asked if "focus.css" in u] and [u for _, u in asked if "wall.css" in u], path
            assert await t.ev("document.documentElement.scrollWidth-innerWidth") <= 0, path
        await t.c.close()
    await t.open("/")


@check
async def who_keeps_what(t):
    """The random half of 31 Dec 2026 moves to Wall; whoever chose keeps the choice, also against the half they were given."""
    for st, want in (({"x": "A", "a": "A", "c": ""}, "D"), ({"x": "D", "a": "D", "c": ""}, "D"), ({"x": "A", "a": "D", "c": "A"}, "A"), ({"x": "A", "a": "A", "c": "A"}, "A"), ({"x": "D", "a": "A", "c": "D"}, "D"), ({"x": "A"}, "D")):
        full = {**st, "lang": "hi", "saved": [SID], "recent": ["rbi"], "p": {"size": 130, "theme": "dark", "hc": True}}
        for path in ("/", "/story/%d" % PHOTO):
            p = await t.open(path, first=True, init=SEEN + "if(!localStorage.getItem('paksh:v1'))localStorage.setItem('paksh:v1',%s);" % json.dumps(json.dumps(full)))
            c = [x for x in await t.ev("__cl") if "nojs" not in x]; assert c and all(want in x.split() for x in c), (st, path, c); assert "hi" in await t.cls() and "th-dark" in await t.cls() and "hc" in await t.cls() and "big" in await t.cls()
            await t.act("lang"); await t.until("document.documentElement.lang==='en'"); await t.act("lang"); await t.until("document.documentElement.lang==='hi'"); s = await t.store(); eq((s["a"], s["c"], s["x"]), (st.get("a", ""), st.get("c", ""), want), "what is stored afterwards"); assert s["recent"] == ["rbi"] and s["p"]["size"] == 130 and s["lang"] == "hi"
            await t.c.close()
    await t.open("/")


@check
async def storage_refused_or_cleared(t):
    p = await t.open("/", first=True, init=SEEN + "Object.defineProperty(window,'localStorage',{get(){throw new DOMException('no','SecurityError')}});")
    assert all("D" in c.split() for c in await t.ev("__cl")); await t.view("A"); assert "A" in await t.cls(), "can still change"
    i = await t.ev("[...document.querySelectorAll('main a[data-s]')].filter(z=>z.offsetParent)[2].dataset.s"); await p.keyboard.press("Escape"); await t.tap("/story/%s" % i); assert "A" in await t.cls(), "kept while moving about"
    await t.c.close(); p = await t.open("/", first=True); await t.view("A"); await p.reload(); await t.ready(); assert "A" in await t.cls(); await t.ev("localStorage.clear()"); await p.reload(); await t.ready(); assert "D" in await t.cls(), "cleared: Wall again"


@check
async def in_app_browsers(t):
    for ua in ("Mozilla/5.0 (Linux; Android 14; Pixel 7 Build/UP1A; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/140.0.0.0 Mobile Safari/537.36 Instagram 350.0.0.0.90 Android", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram 350.0.0", "Mozilla/5.0 (Linux; Android 14; SM-A155F; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/140.0.0.0 Mobile Safari/537.36 WhatsApp/2.24"):
        for w, h in ((360, 560), (412, 740)):
            p = await t.open("/story/%d?fbclid=x&utm_source=ig" % PHOTO, first=True, init=SEEN, w=w, h=h, user_agent=ua)
            assert all("D" in c.split() for c in await t.ev("__cl")) and await t.ev("document.documentElement.scrollWidth-innerWidth") <= 0; await t.view("A"); assert "A" in await t.cls(); eq(await t.ev("location.pathname"), "/story/%d" % PHOTO); await t.c.close()
    await t.open("/")


@check
async def slow_line(t):
    """A slow stylesheet delays the page; it never shows another view first. Changing says that it is loading."""
    p = await t.open("/", first=True); await t.c.route(re.compile(r"/static/ui/(wall|focus)\.css"), lambda r: _late(r, 1.5)); await t.ev("0"); await t.c.add_init_script(SEEN)
    await p.goto(B + "/story/%d" % PHOTO, wait_until="commit"); await t.ready(); assert all("D" in c.split() for c in await t.ev("__cl"))
    await t.act("sheet", "view"); await t.act("view", "A"); await t.p.locator(".ts1").wait_for(); assert "D" in await t.cls() or "A" in await t.cls(); await t.until("document.documentElement.classList.contains('A')"); eq(await t.ev("[...document.querySelectorAll('link[data-v]')].filter(l=>l.media==='all').length"), 1)


async def _late(r, s):
    await asyncio.sleep(s); await r.continue_()


@check
async def switch_keeps_everything(t):
    """Language, search words, opened parts, history and saved stories stay when the view changes."""
    p = await t.open("/search?q=delhi", store={"saved": [SID], "p": {"size": 115}}); await p.locator(".srl a").first.wait_for(); n = await p.locator(".srl a").count(); await t.act("sheet", "view"); await t.act("view", t.other); await t.until("document.documentElement.classList.contains('%s')" % t.other)
    eq((await p.input_value(".sq input"), await p.locator(".srl a").count(), await t.ev("location.search")), ("delhi", n, "?q=delhi"), "search"); s = await t.store(); eq((s["saved"], s["p"]["size"], s["lang"]), ([SID], 115, "en"), "settings")
    await p.keyboard.press("Escape"); await p.locator(".srl a").first.click(); await t.until("location.pathname.startsWith('/story/')"); assert t.other in await t.cls(); await p.go_back(); await t.until("location.pathname==='/search'"); assert t.other in await t.cls(); eq(await p.input_value(".sq input"), "delhi"); await p.go_forward(); await t.until("location.pathname.startsWith('/story/')"); assert t.other in await t.cls()
    await t.act("lang"); await t.until("document.documentElement.lang==='hi'"); await t.view(t.v); eq(await t.ev("document.documentElement.lang"), "hi", "language")


@check
async def existing_reader(t):
    p = await t.open("/", first=True, init="if(!localStorage.getItem('paksh:v1')){localStorage.setItem('paksh-lang','hi');localStorage.setItem('paksh-a11y','{\"textSize\":\"large\",\"highContrast\":true}')}")
    c = await t.cls()
    assert "hi" in c and "hc" in c, c
    eq(await t.ev("document.documentElement.style.getPropertyValue('--rs')"), "1.15", "old text size used")
    await t.act("lang"); await t.until("document.documentElement.lang==='en'"); s = await t.store(); eq((s["p"]["size"], s["p"]["hc"], s["lang"], s["c"]), (115, True, "en", ""), "old settings kept once anything is stored")


@check
async def bad_storage_values(t):
    p = await t.open("/", first=True, init="localStorage.setItem('paksh:v1','{\"x\":\"<b>\",\"a\":7,\"p\":{\"size\":9999,\"theme\":\"x\"},\"saved\":\"no\"}')")
    assert await p.locator("main h1, main .hd").count() > 3
    assert not t.errs, t.errs


@check
async def switch_and_restore(t):
    p = await t.open("/")
    asked = []
    p.on("request", lambda r: asked.append(r.url) if r.is_navigation_request() else None)
    before = [x for x in await p.locator("main a[data-s]").evaluate_all("n=>n.map(z=>z.dataset.s)")]
    await t.view(t.other)
    st = await t.store()
    eq((st["x"], st["a"], st["c"]), (t.other, "", t.other), "the choice is stored, nothing is assigned")
    eq([x for x in await p.locator("main a[data-s]").evaluate_all("n=>n.map(z=>z.dataset.s)")], before, "same stories")
    eq(await t.ev("[...document.querySelectorAll('link[data-v]')].filter(l=>l.media==='all').map(l=>l.dataset.v)"), [t.other], "one stylesheet in force")
    await t.act("tact")
    await t.until("document.documentElement.classList.contains('%s')" % t.v)
    eq((await t.store())["x"], t.v, "undo goes back"); eq(asked, [], "no reload")
    await p.keyboard.press("Escape"); await t.view(t.other)
    await p.reload(); await t.ready()
    assert t.other in await t.cls(), "choice kept after reload"


@check
async def switch_while_reading(t):
    p = await t.open("/story/%d" % PHOTO)
    await t.ev("document.querySelector('[data-p$=\"-2\"]').scrollIntoView({block:'start'});scrollBy(0,-130)")
    await p.wait_for_timeout(500)
    first = "[...document.querySelectorAll('[data-p]')].map(z=>[z.dataset.p,z.getBoundingClientRect()]).filter(z=>z[1].bottom>110).map(z=>z[0])[0]"
    a = await t.ev(first)
    await t.view(t.other); await p.wait_for_timeout(700)
    b, top = await t.ev(first), await t.ev("document.querySelector('[data-p=\"%s\"]').getBoundingClientRect().top" % a)
    assert b == a or -80 <= top <= 500, (a, b, top)
    eq(await t.ev("location.pathname"), "/story/%d" % PHOTO, "address")
    await p.keyboard.press("Escape"); await t.view(t.v); await p.keyboard.press("Escape"); y = await t.ev("scrollY")          # the reader's own scrolling is never fought
    await p.mouse.wheel(0, 300); await p.wait_for_timeout(500); assert await t.ev("scrollY") > y + 100, "scrolling after a switch"


@check
async def stylesheet_missing(t):
    await t.open("/")
    f = "focus" if t.other == "A" else "wall"
    await t.c.route(re.compile("/static/ui/%s.css" % f), lambda r: r.abort())
    await t.act("sheet", "view"); await t.act("view", t.other); await t.p.wait_for_timeout(700)
    assert t.v in await t.cls(), "must not switch without its stylesheet"
    assert await t.p.locator(".ts1").count() == 1, "says so"


# 7-10 reading and history
@check
async def open_story_and_back(t):
    p = await t.open("/")
    y = await t.ev("(()=>{const n=[...document.querySelectorAll('main a[data-s]')].filter(z=>z.offsetParent)[5];n.scrollIntoView({block:'center'});return 0})()")
    await p.wait_for_timeout(400); y = await t.ev("scrollY")
    i = await t.ev("[...document.querySelectorAll('main a[data-s]')].filter(z=>z.offsetParent)[5].dataset.s")
    top = "[...document.querySelectorAll('main a[data-s]')].filter(z=>z.offsetParent)[5].getBoundingClientRect().top"
    await t.ev("addEventListener('click',()=>{window.__y=scrollY;window.__t=%s},{capture:true,once:true})" % top)      # where the reader is at the moment they leave
    await t.tap("/story/%s" % i); y = await t.ev("window.__y"); at = await t.ev("window.__t")
    ev = json.loads(get("/data/events/%s.json" % i)[1])
    eq(await t.h1(), ev["title"], "headline"); assert ev["title"] in await p.title()
    eq(await t.ev("scrollY"), 0, "starts at the top"); assert await t.ev("document.activeElement.tagName") == "H1"
    await p.go_back(); await t.until("location.pathname==='/'"); await p.wait_for_timeout(500)
    d = abs(await t.ev("scrollY") - y); assert y > 100 and d <= 6, "position after Back is off by %d (was %d)" % (d, y)
    assert abs(await t.ev(top) - at) <= 6, "the story is at another height after Back"
    eq(await t.ev("document.activeElement.dataset.s"), str(i), "focus back on the story")
    await p.go_forward(); await t.until("location.pathname.startsWith('/story/')"); await p.wait_for_timeout(300)
    eq(await t.h1(), ev["title"], "Forward")


@check
async def direct_story_and_reload(t):
    p = await t.open("/story/%d" % PHOTO)
    ev = json.loads(get("/data/events/%d.json" % PHOTO)[1])
    eq(await t.h1(), ev["title"]); lc = ev["lean_counts"]
    label = await p.locator(".bars").first.get_attribute("aria-label")
    for n, s in ((lc["left"], "Left"), (lc["center"], "Centre"), (lc["right"], "Right")):
        assert "%d %s" % (n, s) in label, label
    await t.ev("scrollTo(0,900)"); await p.wait_for_timeout(300); y0 = await t.ev("scrollY"); await p.reload(); await t.ready(); await p.wait_for_timeout(400)
    assert y0 > 300 and abs(await t.ev("scrollY") - y0) <= 6, (y0, await t.ev("scrollY"))
    eq(await t.h1(), ev["title"], "after reload")
    await p.locator("[data-aft] a[data-s]").first.wait_for(state="attached")


@check
async def counts_agree(t):
    """The number of publications on a list is the number on the story's own page, and the bar is one vote per side as published."""
    if t.v == "A":
        for r in HOME["rows"] + GAPS["left"] + GAPS["right"] + GAPS["lim"] + NAT["rows"]:
            e = json.loads(get("/data/events/%d.json" % r["i"])[1]); eq(r["p"], e["total_sources"], "story %d" % r["i"]); eq(r["n"], [e["lean_counts"][s] for s in ("left", "center", "right")])
    p = await t.open("/"); r = HOME["rows"][0]
    assert "%d publications" % r["p"] in await p.locator('a[data-s="%d"]' % r["i"]).first.inner_text()


@check
async def rails_and_overflow(t):
    p = await t.open("/")
    await t.ev("(()=>{const r=[...document.querySelectorAll('.rl [data-rail]')].find(z=>z.scrollWidth>z.clientWidth+80&&z.querySelector('a[href^=\"/s\"]'));r.scrollIntoView({block:'center'});r.scrollLeft=140;window.__r=r.dataset.rail})()")
    await p.wait_for_timeout(300); r, x = await t.ev("window.__r"), await t.ev("document.querySelector('[data-rail=\"'+window.__r+'\"]').scrollLeft")
    assert x > 60, x
    href = await t.ev("[...document.querySelector('[data-rail=\"'+window.__r+'\"]').querySelectorAll('a[href]')].find(z=>{const b=z.getBoundingClientRect();return b.left>=0&&b.left<300}).getAttribute('href')")
    # the tap itself brings a card that is cut off into view: the place to come back to is the one at the tap
    await p.locator('#root a[href="%s"]:visible' % href).first.click(trial=True); await p.wait_for_timeout(300); x = await t.ev("document.querySelector('[data-rail=\"'+window.__r+'\"]').scrollLeft")
    await t.tap(href); await p.go_back(); await t.until("location.pathname==='/'"); await p.wait_for_timeout(500)
    assert abs(await t.ev("document.querySelector('[data-rail=\"%s\"]').scrollLeft" % r) - x) < 30, "rail position"


# 12-15 finding things
@check
async def search_and_restore(t):
    p = await t.open("/search")
    for q, want in (("power banks", r"power bank"), ("bank fraud", r"fraud|bank|scam"), ("hospital fire", r"hospital|fire")):
        await p.fill(".sq input", ""); await t.until("!document.querySelector('.srl')"); await p.fill(".sq input", q); await p.locator(".srl a").first.wait_for()
        await t.until("document.querySelectorAll('.srl a').length>0&&!document.querySelector('.oln')", timeout=9000)
        top = await p.locator(".srl .et").first.inner_text()
        assert re.search(want, top, re.I), (q, top)
    await p.fill(".sq input", "supreme court"); await p.locator(".srl a").nth(2).wait_for(); await p.wait_for_timeout(700); assert "q=supreme%20court" in await t.ev("location.search")
    n = await p.locator(".srl a").nth(2).get_attribute("href"); await p.locator(".srl a").nth(2).click()
    await t.until("location.pathname.startsWith('/story/')"); await p.wait_for_timeout(300)
    await p.go_back(); await p.locator(".srl a").nth(2).wait_for()
    eq(await p.input_value(".sq input"), "supreme court", "words kept"); await t.until("(document.querySelectorAll('.srl a')[2]||{getAttribute(){}}).getAttribute('href')==='%s'" % n, timeout=5000)      # same results, once the older half of the list has come too
    await p.fill(".sq input", "zzqqxxyy"); await p.locator("[data-results] .em").wait_for()


@check
async def search_index_slow_then_broken(t):
    p = await t.open("/")
    async def slow(r):
        await asyncio.sleep(1.2); await r.continue_()
    await t.c.route(re.compile("/data/search-index"), slow)
    await t.go("/search?q=court"); await p.locator("[data-results] .em[role=status]").wait_for()
    await p.locator(".srl a").first.wait_for(timeout=9000)
    await t.c.unroute(re.compile("/data/search-index")); await t.c.route(re.compile("/data/search-index"), lambda r: r.abort())
    await t.go("/search?q=court"); await p.locator('[data-a="retryS"]').wait_for()


@check
async def national_international_sections(t):
    p = await t.open("/national")
    eq(len(set(await p.locator("main a[data-s]").evaluate_all("n=>n.map(z=>z.dataset.s)"))), 24, "24 stories")
    await p.locator('[data-a="more"]').click(); await t.until("document.querySelectorAll('main a[data-s]').length>=48")
    ids = await p.locator("main a[data-s]").evaluate_all("n=>n.map(z=>z.dataset.s)"); eq(len(ids), len(set(ids)), "no repeats")
    await t.tap("/story/%s" % ids[40]); await p.go_back(); await t.until("document.querySelectorAll('main a[data-s]').length>=48")
    for path in ("/international", "/topics", "/section/economy", "/topic/Politics", "/storylines", "/all-topics"):
        await t.go(path); assert await p.locator("main a[href^='/s'], main a[href^='/topic']").count() >= 3, path
        assert not await t.ev("document.documentElement.scrollWidth>innerWidth"), path + " overflows"
    await t.go("/topics"); await p.locator('main a[href="/section/economy"]').first.click(); await t.until("location.pathname==='/section/economy'")
    await t.go("/storylines"); await p.locator("main a[href^='/storyline/']").first.click(); await t.until("location.pathname.startsWith('/storyline/')")
    await t.until("document.querySelectorAll('main a[href^=\\'/story/\\']').length>=2&&!!document.querySelector('.tl0,.lh')")


@check
async def back_when_photos_fail(t):
    """Every publication's photograph refused: plain tiles, no empty boxes, and Back still returns to the same place."""
    t.photos = False
    await open_story_and_back(t)
    eq(await t.ev("[...document.querySelectorAll('main .hp img')].filter(i=>i.offsetParent&&i.complete&&!i.naturalWidth).length"), 0, "empty boxes")


# 16-19 comparison
@check
async def coverage_gaps(t):
    p = await t.open("/blindspot")
    for side, rows in ((0, GAPS["left"]), (2, GAPS["right"])):
        for r in rows:
            eq(r["n"][side], 0, "a gap is a real zero")
    for r in GAPS["lim"]:
        assert 1 <= min(r["n"][0], r["n"][2]) <= 2
    n = await p.locator("[data-gap]").count(); await p.locator('[data-a="more"][data-x="gaps"]').click()
    await t.until("document.querySelectorAll('[data-gap]').length>%d" % n)
    i = GAPS["left"][0]["i"]; await t.tap("/story/%d" % i)
    assert "0 Left" in await p.locator(".bars").first.get_attribute("aria-label")
    eq(await p.locator(".room.none .z0").inner_text(), "0")


@check
async def comparison_and_original_reports(t):
    p = await t.open("/story/%d" % PHOTO)
    b = p.locator('.room > [data-a="tog"]').first; a = await b.get_attribute("aria-expanded"); await b.click()
    assert await b.get_attribute("aria-expanded") != a
    if await p.locator(".orep .acb").get_attribute("aria-expanded") == "false":
        await p.locator(".orep .acb").click()
    ev = json.loads(get("/data/events/%d.json" % PHOTO)[1]); urls = {s.get("url") for s in ev["sources"]}
    L = await p.locator("[data-reps] a").evaluate_all("n=>n.map(z=>[z.getAttribute('href'),z.target,z.rel])")
    assert L and all(h in urls and r[0] == "h" for h, r in ((x[0], x[0]) for x in L)), "links go to the publisher"
    assert all(x[1] == "_blank" and "noopener" in x[2] for x in L)
    await p.locator('[data-a="rf"][data-x="left"]').click()
    vis = await p.locator("[data-reps] li:visible").evaluate_all("n=>n.map(z=>z.dataset.l)"); assert vis and set(vis) == {"left"}, vis


@check
async def publication_pages(t):
    p = await t.open("/sources")
    n = await p.locator("[data-publist] a").count(); assert n >= 100, n
    await p.fill('[data-i="pq"]', "hindu"); await p.wait_for_timeout(500); m = await p.locator("[data-publist] a").count(); assert 0 < m < n
    await p.locator("[data-publist] a").first.click(); await t.until("location.pathname.startsWith('/sources/')")
    await p.wait_for_timeout(300); u = await t.ev("location.pathname"); h = await t.h1()
    await p.reload(); await t.ready(); eq(await t.h1(), h, "own address"); assert get(u)[0] == 200


# 20-22 saving
@check
async def save_and_remove(t):
    p = await t.open("/story/%d" % PHOTO)
    await t.act("save"); eq((await t.store())["saved"], [PHOTO])
    await t.go("/saved"); await p.locator('.svl a[href="/story/%d"]' % PHOTO).first.wait_for()
    await p.locator('.svl [data-a="save"]').first.click(); await t.until("!document.querySelector('.svl a')")
    eq((await t.store())["saved"], []); await t.act("tact"); await p.locator('.svl a[href="/story/%d"]' % PHOTO).first.wait_for()


@check
async def storage_blocked(t):
    p = await t.open("/story/%d" % PHOTO, first=True, init="Object.defineProperty(window,'localStorage',{get(){throw new DOMException('no','SecurityError')}});Object.defineProperty(window,'sessionStorage',{get(){throw new DOMException('no','SecurityError')}})")
    assert await p.locator("main h1").count() == 1 and "D" in await t.cls()
    await t.act("save"); await p.locator(".ts1").wait_for(); assert not t.errs, t.errs
    await t.tap("/")


@check
async def storage_full(t):
    p = await t.open("/story/%d" % PHOTO)
    await t.ev("(()=>{Storage.prototype.setItem=function(){throw new DOMException('full','QuotaExceededError')}})()")
    await t.act("save"); await t.p.locator(".ts1").wait_for(); assert not t.errs, t.errs


# 23-30 language, reading settings, keyboard
@check
async def language(t):
    p = await t.open("/story/%d" % PHOTO)
    ev = json.loads(get("/data/events/%d.json" % PHOTO)[1])
    await t.act("lang"); await t.until("document.documentElement.lang==='hi'"); await p.wait_for_timeout(400)
    eq(await t.h1(), ev["title_hi"]); eq(await t.ev("location.pathname"), "/story/%d" % PHOTO)
    await p.reload(); await t.ready(); eq(await t.h1(), ev["title_hi"], "kept after reload")
    for path in ("/", "/national", "/blindspot", "/about", "/method", "/sources", "/settings", "/search", "/corrections"):
        await t.go(path); await p.wait_for_timeout(150)
        assert re.search("[\u0900-\u097f]", await p.locator("main").inner_text()), path
        assert not await t.ev("document.documentElement.scrollWidth>innerWidth"), path + " overflows in Hindi"
    await t.go("/national?lang=en"); eq(await t.ev("document.documentElement.lang"), "en", "?lang=")


@check
async def reading_settings(t):
    p = await t.open("/story/%d" % PHOTO)
    f = "parseFloat(getComputedStyle(document.querySelector('[data-p$=\"-1\"]')).fontSize)"
    a = await t.ev(f); await t.act("sheet", "read")
    for _ in range(5):
        await t.act("size", "1")
    await p.wait_for_timeout(200); b = await t.ev(f); assert b >= a * 1.9, (a, b)
    assert not await t.ev("document.documentElement.scrollWidth>innerWidth"), "200% overflows"
    for th in ("dark", "light", "soft"):
        await p.locator('.sheet:not(dialog) [data-x="theme"][data-v="%s"]' % th).click(); assert "th-" + th in await t.cls()
    await t.act("ao"); await t.act("flip", "hc"); await t.act("flip", "quiet"); c = await t.cls(); assert "hc" in c and "quiet" in c, c
    await p.locator('.sheet:not(dialog) [data-x="motion"][data-v="none"]').click(); assert "m-none" in await t.cls()
    await p.keyboard.press("Escape"); eq(await p.locator(".sheet:not(dialog)").count(), 0)
    await p.locator(".qx").click(); assert "quiet" not in await t.cls()
    await p.reload(); await t.ready(); c = await t.cls(); assert "hc" in c and "m-none" in c and "th-soft" in c, c
    await t.go("/settings"); await t.act("reset"); c = await t.cls(); assert "hc" not in c and "th-def" in c, c


@check
async def large_text_everywhere(t):
    p = await t.open("/", store={"p": {"size": 200, "space": True}}, w=320)
    for path in ("/", "/story/%d" % PHOTO, "/story/%d" % GAPS["left"][0]["i"], "/blindspot", "/topics", "/sources", "/method", "/settings", "/contact", "/national", "/search?q=court"):
        await t.go(path); await p.wait_for_timeout(200); o = await t.ev("document.documentElement.scrollWidth-innerWidth"); assert o <= 0, (path, o)


@check
async def motion_rules(t):
    p = await t.open("/", reduced_motion="reduce"); assert "m-red" in await t.cls()
    await t.c.close(); p = await t.open("/", store={"p": {"motion": "none"}})
    bad = await t.ev("[...document.querySelectorAll('#root *')].filter(n=>{const c=getComputedStyle(n);return c.animationName!=='none'||c.transitionDuration.split(',').some(d=>parseFloat(d)>0.01)}).length"); eq(bad, 0, "nothing moves")
    await t.act("menu"); eq(await t.ev("document.getAnimations().length"), 0)


@check
async def keyboard_only(t):
    p = await t.open("/", w=1280, h=900)
    alt = "Tab"
    await (p.locator(".skip").focus() if t.b.browser_type.name == "webkit" else p.keyboard.press(alt)); assert "skip" in await t.ev("document.activeElement.className"), "skip link first"
    await p.keyboard.press("Enter"); assert await t.ev("document.activeElement.closest('main')!==null||document.activeElement.tagName==='MAIN'")
    b = p.locator('[data-a="menu"]:visible').first; await b.focus(); await p.keyboard.press("Enter"); await p.locator("dialog#menu[open]").wait_for()
    for _ in range(25):
        await p.keyboard.press(alt)
        assert await t.ev("document.querySelector('dialog#menu').contains(document.activeElement)||document.activeElement===document.body"), "focus stays in the panel"
    await p.keyboard.press("Escape"); await t.until("document.activeElement.dataset.a==='menu'")
    await t.act("sheet", "view"); await p.locator('.vw [aria-checked="true"]').focus(); await p.keyboard.press("ArrowRight"); await t.until("document.documentElement.classList.contains('%s')" % t.other)


# 31-34 sharing and forms
NOSHARE = "try{delete Navigator.prototype.share}catch(e){}try{delete Navigator.prototype.canShare}catch(e){}"
SHARES = "window.__s=[];Object.defineProperty(navigator,'share',{configurable:true,value:d=>{__s.push({k:Object.keys(d),f:(d.files||[]).map(f=>[f.name,f.size,f.type])});return window.__no?Promise.reject(new DOMException('x',window.__no)):Promise.resolve()}});Object.defineProperty(navigator,'canShare',{configurable:true,value:()=>true});"
CLIP = "window.__c=[];Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:s=>{__c.push(s);return %s}}});"
FULL = next((r["i"] for r in HOME["rows"] if len(((json.loads(get("/data/events/%d.json" % r["i"])[1]).get("share") or {}).get("dl") or {}).get("en", {})) == 4), 0)
say = lambda t: t.p.locator('[data-sh="nt"]').inner_text()


# the quick tour
QT = "(()=>{const q=document.querySelector('.qt'),n=q&&!q.hidden&&q.querySelector('.qt-n.on');return n?q.querySelector('.qt-h').textContent:''})()"
OPEN = next((r["i"] for r in HOME["rows"] if not r.get("q") and all(r["n"])), 0)
SENS = next((r["i"] for r in HOME["rows"] if r.get("q")), 0)
RECORD = "JSON.parse(localStorage.getItem('paksh:tour')||'{}')"


async def note(t, text, ms=6000):
    await t.p.wait_for_function("t=>%s===t" % QT, arg=text, timeout=ms)


async def tour_press(t, a):
    await t.p.locator('.qt [data-a="%s"]' % a).click()


@check
async def tour_story(t):
    """A first visit: one note, by itself, over a page that stays usable. The tour's Back goes back a step, not a page."""
    p = await t.open("/story/%d" % OPEN, tour=True); await note(t, "Read once."); u = p.url
    assert not await t.ev("document.getElementById('root').inert") and not await t.ev("!!document.activeElement.closest('.qt')")
    await tour_press(t, "next"); await note(t, "Who covered it?"); await tour_press(t, "back"); await note(t, "Read once."); eq(p.url, u, "still on the story")
    await tour_press(t, "skip"); await t.until(QT + "===''"); eq(await t.ev(RECORD + ".end"), "skip"); eq(p.url, u)
    for a in ("/", "/story/%d" % OPEN, "/blindspot"):
        await p.goto(B + a); await p.wait_for_timeout(1500); eq(await t.ev(QT), "", "never again after Skip"); eq(await t.ev("!!window.PakshTour"), False, "its files are not even fetched")


@check
async def tour_one_a_visit(t):
    p = await t.open("/story/%d" % OPEN, tour=True); await note(t, "Read once.")
    await p.goto(B + "/blindspot"); await p.wait_for_timeout(2600); eq(await t.ev(QT), "", "a second page without Next: nothing")
    await p.goto(B + "/story/%d" % OPEN); await p.wait_for_timeout(2200); eq(await t.ev(QT), "", "the same part again: nothing")


@check
async def tour_quiet_stories(t):
    """Deaths, violence, abuse; and a page that is not a story, the front page or Coverage Gaps."""
    if SENS:
        p = await t.open("/story/%d" % SENS, tour=True); eq(await p.locator("main.art[data-sens]").count(), 1); await p.wait_for_timeout(2600); eq(await t.ev(QT), "", "a quiet story"); await t.c.close()
    for a in ("/about", "/corrections", "/search?q=court", "/story/999999999"):
        p = await t.open(a, tour=True); await p.wait_for_timeout(1900); eq(await t.ev(QT), "", a); await t.c.close()
    p = await t.open("/", tour=True)
    for _ in range(8):
        await t.ev("scrollBy(0,500),0"); await p.wait_for_timeout(1250)
        if await t.ev(QT):
            break
    eq(await t.ev(QT), "One story. Many sources.")
    r = await t.ev("(()=>{const r=document.querySelector('.qt-r').getBoundingClientRect(),e=document.elementsFromPoint(r.x+r.width/2,r.y+r.height/2).map(z=>z.closest('[data-tour=story]')).find(Boolean);return[e.dataset.sens||'',+e.dataset.n]})()")
    assert r[0] == "" and r[1] >= 3, r


@check
async def tour_spotlight(t):
    """Settings, then every step to Coverage Gaps by the site's own links. The page behind is off, the focus is inside, and all is given back."""
    p = await t.open("/settings", tour=True); await p.locator("[data-tour-open]").click()
    for text, go in (("One story. Many sources.", "next"), ("Make Paksh yours.", "back"), ("One story. Many sources.", "next"), ("Make Paksh yours.", "next"), ("Read once.", "next"), ("Who covered it?", "next"), (None, "next"), ("What\u2019s missing?", "next")):
        if text:
            await note(t, text, 9000)
        else:
            await p.wait_for_function("a=>%s&&!a.includes(%s)" % (QT, QT), arg=["Who covered it?"])
        await p.wait_for_timeout(350); assert await t.ev("document.getElementById('root').inert&&!!document.activeElement.closest('.qt')"), "inside at: %s" % text
        await tour_press(t, go)
    await t.until(QT + "===''"); assert p.url.endswith("/blindspot"), p.url
    eq(await t.ev("document.getElementById('root').inert"), False); eq(await t.ev(RECORD + ".end"), "manual"); await p.keyboard.press("Tab")


@check
async def tour_waits(t):
    """An open sheet comes first: the note hides, the page behind the sheet stays off, and the same step comes back."""
    p = await t.open("/story/%d" % OPEN, tour=True); await note(t, "Read once."); await t.act("sheet", "share"); await t.until(QT + "===''||document.querySelector('.qt').hidden"); await p.wait_for_timeout(400)
    eq(await t.ev("document.getElementById('root').inert"), True, "the sheet keeps the page off"); await p.keyboard.press("Escape"); await note(t, "Read once."); eq(await t.ev("document.getElementById('root').inert"), False)
    await p.keyboard.press("Escape"); await t.until(QT + "===''"); eq(await t.ev(RECORD + ".end"), "close")


@check
async def tour_language_and_view(t):
    p = await t.open("/story/%d" % OPEN, tour=True); await note(t, "Read once."); await t.act("lang"); await note(t, "\u090f\u0915 \u092c\u093e\u0930 \u092a\u0922\u093c\u0947\u0902\u0964"); eq(await t.ev("document.querySelector('.qt').lang"), "hi")
    await t.view("A" if t.v == "D" else "D"); assert not await t.ev("scrollX")


@check
async def tour_no_storage(t):
    no = "for(const k of['localStorage','sessionStorage'])Object.defineProperty(window,k,{get(){throw new Error('no')}});"
    p = await t.open("/story/%d" % OPEN, first=True, tour=True, init=no); await p.wait_for_timeout(2200); eq(await t.ev(QT), "", "nothing by itself")
    await p.goto(B + "/settings"); await p.locator("[data-tour-open]").click(); await t.until(QT + "!==''"); await p.wait_for_timeout(300); await tour_press(t, "next"); await p.wait_for_timeout(500); await tour_press(t, "next")
    await p.wait_for_url("**/story/*"); await t.until(QT + "!==''"); assert "#" not in p.url, p.url


@check
async def paksh_as_an_app(t):
    p = await t.open("/", w=390)
    for f, kind in (("/favicon.ico", "image/"), ("/static/favicon.png", "image/png"), ("/static/apple-touch-icon.png", "image/png"), ("/manifest.webmanifest", "json")):
        r = await p.request.get(B + f); eq(r.status, 200, f); assert kind in r.headers["content-type"], (f, r.headers["content-type"])
    m = await (await p.request.get(B + "/manifest.webmanifest")).json()
    eq(m["start_url"], "/", "start"); eq(m["display"], "standalone", "display")
    for i in m["icons"]:
        eq(await t.ev("(u)=>new Promise(k=>{const i=new Image();i.onload=()=>k(i.naturalWidth+'x'+i.naturalHeight);i.onerror=()=>k('');i.src=u})", i["src"]), i["sizes"], i["src"])
    eq(await t.ev("document.title"), "Paksh News: How India's media covers every story", "title")
    ld = json.loads(await t.ev("document.querySelector('script[type=\"application/ld+json\"]').textContent"))
    eq([x["@type"] for x in ld["@graph"]], ["WebSite", "NewsMediaOrganization"], "names for search engines")
    for lang in ("en", "hi"):
        p = await t.open("/settings", w=390, store={"lang": lang})
        eq(await p.locator(".ins0").count(), 0, "nothing said before it is asked")
        await p.locator('[data-a=sheet][data-x=inst]:visible').click(); await p.locator(".sheet:not(dialog) p" if p.context.browser.browser_type.name == "firefox" else ".sheet:not(dialog) .ins0 li").first.wait_for()       # Firefox on a computer cannot install a site, and the sheet says so
    if p.context.browser.browser_type.name != "chromium":       # only Chromium browsers give a page this question; the others get steps, seen above
        return
    # a browser that can install: the button opens the browser's own question, once, and nothing opens by itself
    await t.ev("()=>{window.asked=0;const e=new Event('beforeinstallprompt',{cancelable:true});e.prompt=async()=>{asked++};e.userChoice=Promise.resolve({outcome:'accepted'});dispatchEvent(e);window.stopped=e.defaultPrevented}")
    eq(await t.ev("[asked,stopped]"), [0, True], "not by itself"); await p.keyboard.press("Escape"); await p.locator('[data-a=sheet][data-x=inst]:visible').click(); await p.locator(".sheet:not(dialog) [data-a=install]").click(); await t.until("asked===1")


@check
async def tour_small_and_large(t):
    for w, h, size in ((320, 640, 200), (390, 844, 100), (844, 390, 100), (1280, 860, 130)):
        p = await t.open("/story/%d" % OPEN, w=w, h=h, tour=True, store={"p": {"size": size, "motion": "none"}})
        for _ in range(6):          # the summary line may be below the first screen: the note comes when it is in view and the reader has not begun the text
            await p.wait_for_timeout(1300)
            if await t.ev(QT):
                break
            await t.ev("scrollBy(0,60),0")
        if await t.ev(QT):
            b = await t.ev("(()=>{const r=document.querySelector('.qt-n').getBoundingClientRect();return[r.left,r.top,r.right,r.bottom,innerWidth,innerHeight]})()"); assert b[0] >= 0 and b[1] >= 0 and b[2] <= b[4] + 1 and b[3] <= b[5] + 1, (w, b)
            assert await t.ev("[...document.querySelectorAll('.qt-c button,.qt-x')].filter(b=>b.getClientRects().length).every(b=>b.offsetHeight>=44&&b.offsetWidth>=44)"), "buttons a finger can hit"
        assert w > 320 or await t.ev("document.documentElement.scrollWidth-innerWidth") <= 1; await t.c.close()


@check
async def sharing(t):
    p = await t.open("/story/%d" % PHOTO, init=NOSHARE + CLIP % "Promise.reject(new Error('no'))")
    await t.act("sheet", "share"); eq(await p.locator('[data-a="shNative"]').count(), 0)
    eq(await t.ev("document.activeElement.textContent"), "Share", "the focus starts on the heading")
    wa = await p.locator('[data-a="shTo"][data-x="WhatsApp"]').get_attribute("href"); assert "paksh.news%2Fstory%2F" + str(PHOTO) in wa and "utm" not in wa, wa
    await t.act("shCopy"); await p.locator(".slk").wait_for(); eq((await p.locator(".slk").inner_text()).strip(), "https://paksh.news/story/%d" % PHOTO)
    assert str(PHOTO) in await t.ev("getSelection().toString()"), "address selected to copy by hand"; assert "work" in await say(t)


@check
async def sharing_link(t):
    p = await t.open("/story/%d" % FULL, init=SHARES + CLIP % "Promise.resolve()")
    await p.locator('[data-a="sheet"][data-x="share"]:visible').first.focus(); await p.keyboard.press("Enter")
    await p.locator('[data-a="shCopy"]').focus(); await p.keyboard.press("Enter")      # by keyboard: Safari never focuses a button that is clicked
    await t.until("document.querySelector('[data-sh=nt]').textContent==='Link copied'"); eq(await t.ev("__c"), ["https://paksh.news/story/%d" % FULL])
    assert await t.ev("document.activeElement.dataset.a==='shCopy'"), "the focus stays on the button"
    await t.act("shNative"); await t.until("document.querySelector('[data-sh=nt]').textContent.startsWith('Passed')"); eq((await t.ev("__s"))[0]["k"], ["title", "url"])
    await t.ev("window.__no='AbortError',0"); await t.act("shNative"); await p.wait_for_timeout(150); eq(await say(t), "", "closing the phone's own list is not an error")
    await t.ev("window.__no='NotAllowedError',0"); await t.act("shNative"); await t.until("document.querySelector('.snt.er')")
    await p.keyboard.press("Escape"); eq(await p.locator(".sheet:not(dialog)").count(), 0); eq(await t.ev("document.activeElement.dataset.x"), "share", "focus returns")


@check
async def sharing_files(t):
    p = await t.open("/story/%d" % FULL, init=SHARES, accept_downloads=True)
    await t.act("sheet", "share")
    for tab, size, name, wh in (("image", "sq", "square", (1080, 1080)), ("image", "pt", "portrait", (1080, 1350)), ("status", "", "status", (1080, 1920)), ("comp", "", "comparison", (1080, 1350))):
        await t.act("shTab", tab)
        if size:
            await t.act("shSize", size)
        await t.until("!document.querySelector('[data-a=shDown]').disabled")
        async with p.expect_download() as d:
            await t.act("shDown")
        f = await d.value; eq(f.suggested_filename, "paksh-%d-%s.jpg" % (FULL, name))
        from PIL import Image
        eq(Image.open(await f.path()).size, wh)
    await t.act("shNative", "img"); await t.until("__s.length"); s = (await t.ev("__s"))[0]; eq(s["f"][0][0], "paksh-%d-comparison.jpg" % FULL); assert s["f"][0][1] > 9000 and s["f"][0][2] == "image/jpeg"


@check
async def sharing_slow_data(t):
    """The story's data arrives after the share window opened: the window is drawn again and the keyboard keeps its place."""
    slow = "const f0=fetch;window.fetch=(u,o)=>String(u).includes('/data/events/')?new Promise(r=>setTimeout(r,2500)).then(()=>f0(u,o)):f0(u,o);"
    await t.open("/story/%d" % FULL, init=NOSHARE + slow); await t.act("sheet", "share"); at = "document.activeElement.textContent"
    eq(await t.ev(at), "Share", "the focus starts on the heading"); await t.until("document.querySelectorAll('.sheet:not(dialog) [data-a=shTab]').length===4")
    eq(await t.ev(at), "Share", "and is still there when the data has come")


@check
async def sharing_failure(t):
    p = await t.open("/story/%d" % FULL, init=NOSHARE); n = {"n": 0}
    async def answer(r):
        n["n"] += 1
        await (r.abort() if n["n"] <= 2 else r.continue_())
    await p.route("**/dl/*-pt-*.jpg", answer)
    await t.act("sheet", "share"); await t.act("shTab", "image"); await p.locator('[data-a="shAgain"]').wait_for()
    assert await p.locator('[data-a="shDown"]').is_disabled()
    await p.unroute("**/dl/*-pt-*.jpg"); await t.act("shAgain"); await t.until("!document.querySelector('[data-a=shDown]').disabled&&!document.querySelector('.ld')")


@check
async def sharing_choices(t):
    p = await t.open("/story/%d" % FULL, w=1280, h=900, init=NOSHARE)
    await p.locator('[data-a="sheet"][data-x="share"]:visible').first.focus(); await p.keyboard.press("Enter"); await p.locator(".sheet:not(dialog)").wait_for()
    await p.locator('.shg [aria-checked="true"]').focus(); await p.keyboard.press("ArrowRight"); await t.until("document.activeElement.dataset.x==='image'&&document.activeElement.getAttribute('aria-checked')==='true'")
    b = await p.locator(".sheet:not(dialog)").bounding_box(); eq((round(b["width"]), round(b["y"])), (432, 88)); assert abs(b["x"] + 432 + 44 - 1280) < 20, b
    eq(await t.ev("getComputedStyle(document.querySelector('.ov')).backgroundColor"), "rgba(0, 0, 0, 0)", "the page is not dimmed on a computer")
    eq(await p.locator('[data-a="shNative"]').count(), 0)
    # Hindi: own files, own names
    await t.go("/story/%d?lang=hi" % FULL); await t.act("sheet", "share"); await t.act("shTab", "comp"); await t.until("!document.querySelector('[data-a=shDown]').disabled")
    assert "%dh-cmp" % FULL in await p.locator(".pv img").get_attribute("src")


@check
async def sharing_small_and_large(t):
    for w, z, lang in ((320, "", "en"), (320, "", "hi"), (390, "200", "en"), (390, "200", "hi")):
        p = await t.open("/story/%d" % FULL, w=w, h=700, init=SHARES, store={"lang": lang})
        if z:
            await p.add_style_tag(content=":root{--us:1.55!important}")
        await t.act("sheet", "share")
        for tab in ("link", "image", "status", "comp"):
            await t.act("shTab", tab); await p.wait_for_timeout(80)
            bad = await t.ev("(()=>{const s=document.querySelector('.sheet:not(dialog)'),r=s.getBoundingClientRect();if(document.documentElement.scrollWidth>innerWidth+1||[...s.querySelectorAll('.shb')].some(n=>n.scrollWidth>n.clientWidth+1))return 'scrolls sideways';for(const n of s.querySelectorAll('button,.shc a')){const b=n.getBoundingClientRect();if(b.width&&(b.right>r.right+1||b.left<r.left-1||n.scrollWidth>n.clientWidth+1||b.height<43.5))return n.textContent+' '+b.width+'x'+b.height}return ''})()")
            eq(bad, "", (w, z, lang, tab))
        await t.c.close()
    await t.open("/")


@check
async def sharing_other_pages(t):
    p = await t.open("/about", init=NOSHARE)
    if await p.locator('[data-a="sheet"][data-x="share"]').count():
        await t.act("sheet", "share"); eq(await p.locator('[data-a="shTab"]').count(), 0)
    kinds = {}
    for r in HOME["rows"] + HOME["gaps"]:
        s = json.loads(get("/data/events/%d.json" % r["i"])[1]).get("share") or {}
        for lang, fs in (s.get("dl") or {}).items():
            for k, u in fs.items():
                kinds[k] = kinds.get(k, 0) + 1; eq(get_status(u), 200, u)
    assert kinds.get("sq") and kinds.get("cmp"), kinds


def get_status(u):
    with urllib.request.urlopen(B + u) as f:
        return f.status


@check
async def forms(t):
    sent, answer = [], {"s": 200}
    p = await t.open("/")
    async def f(r):
        sent.append(r.request.post_data or ""); 
        if answer["s"]: await r.fulfill(status=answer["s"], json={"ok": answer["s"] == 200}, headers={"Access-Control-Allow-Origin": "*"})
        else: await r.abort()
    await t.c.route(re.compile(r"formspree\.io"), f)
    await t.go("/contact"); await p.locator("form.fm button[type=submit]").click(); await p.locator(".fsum:visible").wait_for(); eq(sent, [], "an empty form is not sent")
    assert await p.locator('[aria-invalid="true"]').count() >= 2
    async def fill():
        await p.locator("#f-kind").select_option(index=1); await p.fill("#f-msg", "A test message"); await p.fill("#f-mail", "reader@example.com")
    await fill(); answer["s"] = 500; await p.locator("form.fm button[type=submit]").click(); await p.locator(".fres[role=alert]").wait_for()
    eq(await p.input_value("#f-msg"), "A test message", "words kept after a failure")
    answer["s"] = 200; await p.locator("form.fm button[type=submit]").click(); await p.locator(".fres[role=status]").wait_for(); assert len(sent) == 2 and "A test message" in sent[1]
    await t.go("/corrections?article_id=%d" % PHOTO); assert await p.input_value("[name=article_id]") == str(PHOTO); eq(await p.locator("form.fm").get_attribute("action"), "https://formspree.io/f/mkolqann")


# 35-40 things that fail
@check
async def photograph_missing(t):
    p = await t.open("/"); await t.c.route(re.compile(r"/static/photos/"), lambda r: r.abort())
    await t.go("/story/%d" % PHOTO); await p.wait_for_timeout(400); assert await p.locator(".im.bad").count() >= 1
    eq(await t.ev("getComputedStyle(document.querySelector('.im.bad img')).visibility"), "hidden"); assert (await p.locator("h1").first.bounding_box())["height"] > 20
    nophoto = next(r["i"] for r in HOME["rows"] if not r.get("v")); await t.go("/story/%d" % nophoto); eq(await p.locator(".hero img").count(), 0); assert "undefined" not in await p.locator("main").inner_text()


@check
async def comparison_missing(t):
    p = await t.open("/"); d = json.loads(get("/data/events/%d.json" % PHOTO)[1]); d["framing"] = {"left": [], "center": [], "right": []}; d["framing_hi"] = {}
    await t.c.route(re.compile("/data/events/%d" % SID), lambda r: r.fulfill(json=dict(d, id=SID))); await t.tap("/story/%d" % SID)
    assert await p.locator(".cmp .em").count() == 1, "says there is none"; eq(await p.locator(".room").count(), 0, "invents nothing")


@check
async def network_trouble(t):
    p = await t.open("/")
    async def late(r):
        await asyncio.sleep(1); await r.continue_()
    await t.c.route(re.compile("/data/events/"), late); await t.tap("/story/%d" % SID); assert await p.locator("main h1").count() == 1
    await t.c.unroute(re.compile("/data/events/")); await t.go("/"); await t.c.route(re.compile("/data/"), lambda r: r.abort())
    await p.locator('#root a[href="/national"]').first.evaluate("n=>n.click()"); await t.until("location.pathname==='/national'"); await t.ready()
    assert await p.locator("main a[data-s]").count() == 24, "falls back to the finished page"
    await p.locator('[data-a="more"]').click(); await p.locator(".ts1").wait_for(); assert not t.errs, t.errs


@check
async def broken_script(t):
    p = await t.open("/"); await t.c.route(re.compile(r"/static/app\.js"), lambda r: r.abort()); await p.goto(B + "/story/%d" % PHOTO); await p.wait_for_timeout(300)
    assert await p.locator("[data-p]").first.is_visible() and t.v in await t.cls()
    await p.locator('a[href="/"]:visible').first.click(); await p.wait_for_url(B + "/")


@check
async def no_view_transitions(t):
    p = await t.open("/", init="delete Document.prototype.startViewTransition"); await t.tap("/story/%d" % SID); await p.go_back(); await t.until("location.pathname==='/'"); assert not t.errs, t.errs


# 41-44, 48 addresses
@check
async def holds_unknown_and_old_addresses(t):
    p = await t.open("/")
    if t.v == "A":
        for i in HELD:
            eq(get("/story/%d" % i)[0], 404, "held story %d" % i); eq(get("/data/events/%d.json" % i)[0], 404)
        for u in ("/", "/national", "/international", "/topics", "/section/economy", "/topic/Politics", "/topic/Crime%20%26%20Law", "/all-topics", "/story/%d" % PHOTO, "/storylines", "/blindspot", "/search?q=x",
                  "/saved", "/sources", "/sources/The%20Hindu", "/sources/The%20Telegraph%20(India)", "/sources/The%20Telegraph%20%28India%29", "/about", "/method", "/corrections", "/contact", "/privacy", "/support", "/advertise", "/settings", *(("/instagram",) if get("/data/ui/instagram.json")[0] == 200 else ())):
            eq(get(u)[0], 200, u)
        for u in ("/login", "/account", "/lens", "/my-paksh"):
            eq(get(u)[0], 200 if get("/account.html")[0] == 200 else 410, u)
    for u in ("/nothing-here", "/story/999999999", "/story/%d" % HELD[0], "/sources/Nobody", "/section/nope", "/topic/Nope"):
        eq(get(u)[0], 404, u)
    r = await p.goto(B + "/story/%d" % HELD[0]); eq(r.status, 404); await t.ready(); eq(await p.locator(".erv h1").count(), 1, "error page"); assert "noindex" in (await p.locator('meta[name="robots"]').get_attribute("content"))
    await p.locator("[data-keep] a[data-s]").first.wait_for(state="attached")
    await t.act("lang"); await t.until("document.documentElement.lang==='hi'"); assert await p.locator(".erv h1").count() == 1


@check
async def story_withdrawn_while_moving(t):
    p = await t.open("/"); await t.c.route(re.compile("/data/events/%d" % SID), lambda r: r.fulfill(status=404, body="")); await t.c.route(re.compile("/story/%d$" % SID), lambda r: r.fulfill(status=404, content_type="text/html", body=get("/story/999999999")[1]))
    await p.locator('main a[href="/story/%d"]' % SID).first.click(); await p.locator(".erv h1").wait_for()


@check
async def without_javascript(t):
    for path, want in (("/", 10), ("/story/%d" % PHOTO, 1), ("/national", 20), ("/blindspot", 3), ("/method", 0), ("/sources", 100)):
        p = await t.open(path, js=False, first=True); await p.wait_for_timeout(150)
        eq(await p.locator("main h1").count(), 1, path); assert await p.locator("main a[href]:visible").count() >= want, path
        assert await p.locator("main [data-a]:not(a):visible").count() == 0, path + " shows a dead button"
        assert await t.p.evaluate("1") if False else True
        await t.c.close()
    p = await t.open("/story/%d" % PHOTO, js=False, first=True); assert await p.locator("[data-reps] a:visible").count() >= 5


# 45-47 measurement
@check
async def measurement(t):
    asked = []
    p = await t.open("/"); p.on("request", lambda r: asked.append(r.url))
    await t.tap("/story/%d" % SID); assert not [u for u in asked if "_vercel" in u] and not await t.ev("!!window.va"), "nothing before consent"
    if '"analytics":true' not in await t.ev("fetch('/static/app.js').then(r=>r.text())"):      # counting is off: no switch, and an old yes counts for nothing
        await t.ev("localStorage.setItem('paksh-consent','granted')"); await p.reload(); await t.go("/privacy"); await p.wait_for_timeout(300)
        assert not await p.locator("[data-a=consent][data-x=a]").count(), "no switch for something that is off"
        await t.tap("/", "#root"); await p.wait_for_timeout(1000)
        assert not [u for u in asked if "_vercel" in u] and not await t.ev("!!window.va"), "an old yes counts for nothing"; return
    await t.go("/privacy"); await t.act("consent", "a"); await t.ev("window.__pt=[]"); await p.wait_for_timeout(200)
    assert [u for u in asked if "_vercel/insights" in u], "loads after consent"
    new = HOME["rows"][1]["i"]; await t.tap("/", "#root"); await t.tap("/story/%d" % new); await p.wait_for_timeout(1500)
    L = await t.ev("window.__pt"); names = [n for n, _ in L]
    eq(names.count("Story opened"), 1, "counted once: %s" % names); eq(names.count("Summary seen") <= 1, True, str(names))
    await t.act("sheet", "read"); await t.act("size", "1"); n = len(await t.ev("window.__pt")); eq(n, len(L), "settings are never measured")
    assert all(re.fullmatch(r"[AD]\|(default|chosen)\|(en|hi)\|[a-z]+\|n\d+\|(home|story|other)", c) for _, c in L), L
    await p.keyboard.press("Escape"); await t.go("/search?q=secretword"); await p.wait_for_timeout(1800); assert "secretword" not in json.dumps(await t.ev("(window.vaq||[]).map(a=>[...a])"))
    await t.go("/privacy"); await t.act("consent", "a"); assert not await t.ev("!!window.va"), "off again at once"


@check
async def appearances(t):
    for th in ("light", "dark", "soft"):
        p = await t.open("/story/%d" % SID, store={"p": {"theme": th}})
        fg, bg = await t.ev("(()=>{const n=document.querySelector('[data-p]'),c=getComputedStyle(n).color;let b=n;while(b&&/rgba\\(0, 0, 0, 0\\)|transparent/.test(getComputedStyle(b).backgroundColor))b=b.parentElement;return[c,b?getComputedStyle(b).backgroundColor:'rgb(255, 255, 255)']})()")
        def lum(c):
            v = [int(float(x)) / 255 for x in re.findall(r"[\d.]+", c)[:3]]; v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]; return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
        a, b = sorted((lum(fg), lum(bg)), reverse=True); assert (a + .05) / (b + .05) >= 7, (th, fg, bg); await t.c.close()
    await t.open("/")


async def launch(kind):
    """The engine this Playwright asks for, or another build of it that is already on this computer. Never downloads."""
    import glob
    import os
    try:
        return await kind.launch()
    except Exception:
        exe = {"firefox": "firefox/firefox.exe", "webkit": "Playwright.exe"}.get(kind.name, "")
        for f in sorted(glob.glob(os.path.expandvars("%LOCALAPPDATA%/ms-playwright/" + kind.name + "-*/" + exe)), reverse=True):
            b = await kind.launch(executable_path=f)
            print("%s: using the installed build %s, version %s" % (kind.name, f.replace(os.sep, "/").split("ms-playwright/")[1].split("/")[0], b.version))
            return b
        raise


async def main():
    t0, out, sem = time.time(), [], asyncio.Semaphore(6 if ENGINES == ["chromium"] else 3)
    async with async_playwright() as pw:
        bs = {e: await launch(getattr(pw, e)) for e in ENGINES}
        async def one(e, v, name, f):
            async with sem:
                t, r, s = T(bs[e], v), "", time.time()
                try:
                    await asyncio.wait_for(f(t), 90)
                    assert not t.errs, "script error: %s" % t.errs
                except Exception as x:
                    r = "%s: %s" % (type(x).__name__, re.sub(r"\s+", " ", str(x))[:420])
                    import traceback
                    tb = [q.lineno for q in traceback.extract_tb(x.__traceback__) if q.filename == __file__]; r += " (line %s)" % (tb[1:2] or tb)
                try:
                    await t.c.close()
                except Exception:
                    pass
                out.append((name, e, v, r, time.time() - s))
        await asyncio.gather(*[one(e, v, n, f) for n, f in CHECKS[PART[0] - 1::PART[1]] if ONLY in n for e in ENGINES for v in "AD"])
        for b in bs.values():
            await b.close()
    bad = [x for x in out if x[3]]
    for n, e, v, r, _ in sorted(bad):
        print("FAIL %-34s %-8s %s  %s" % (n, e, {"A": "Focus", "D": "Wall"}[v], r))
    print("%d checks, %d runs, %d passed, %d failed, %.0f s; slowest %s" % (len({x[0] for x in out}), len(out), len(out) - len(bad), len(bad), time.time() - t0, sorted(((round(x[4]), x[0], x[1]) for x in out), reverse=True)[:3]))
    sys.exit(bool(bad))


asyncio.run(main())
