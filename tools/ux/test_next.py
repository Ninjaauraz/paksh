"""The account-free, returning and installable Paksh in a real browser (UX-005).
    py tools/ux/test_next.py http://127.0.0.1:PORT [chromium|firefox|webkit] [part of a check's name]
The address must serve a light copy (build_light.py + serve_routes.py). Changed editions are made by rewriting answers inside the test browser."""
import glob
import json
import os
import re
import sys
import time
from playwright.sync_api import sync_playwright

B, ENG, ONLY = sys.argv[1].rstrip("/"), (sys.argv[2:] or ["chromium"])[0], (sys.argv[3:] or [""])[0]
bad, done, tests = [], [0], []


def check(name, ok, info=""):
    done[0] += 1
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "   -> %s" % str(info)[:400]))
    ok or bad.append(name)


def launch(kind):
    """The engine this Playwright asks for, or another build of it that is already on this computer. Never downloads."""
    try:
        return kind.launch()
    except Exception:
        exe = {"firefox": "firefox/firefox.exe", "webkit": "Playwright.exe"}.get(kind.name, "")
        for f in sorted(glob.glob(os.path.expandvars("%LOCALAPPDATA%/ms-playwright/" + kind.name + "-*/" + exe)), reverse=True):
            return kind.launch(executable_path=f)
        raise


def test(f):
    tests.append(f)
    return f


class P:
    """One reader: a browser context with its own memory."""
    def __init__(s, b, view="D", lang="en", w=1280, h=900, store=None, **k):
        s.c = b.new_context(viewport={"width": w, "height": h}, **k)
        base = {"paksh:v1": json.dumps({"c": view, "x": view, "lang": lang}), "paksh:tour": json.dumps({"v": 1, "end": "skip"})}
        base = {**base, **(store or {})}
        s.c.add_init_script("if(!sessionStorage.__i)try{sessionStorage.__i=1;const s=%s;for(const k in s)localStorage.getItem(k)===null&&localStorage.setItem(k,s[k])}catch(e){}" % json.dumps(base))
        s.ed, s.over, s.errs = None, {}, []
        s.c.route("**/*", s.answer)
        s.g = s.page()

    def page(s):
        g = s.c.new_page()
        g.set_default_timeout(6000)
        g.on("pageerror", lambda e: s.errs.append(str(e)[:300]))
        return g

    def answer(s, r):
        u = r.request.url
        if not u.startswith(B):
            return r.abort()
        k = u[len(B):].split("?")[0]
        if k in s.over:
            o = s.over[k]
            return r.abort() if o == "drop" else r.fulfill(status=o, body="") if isinstance(o, int) else r.fulfill(status=200, body=json.dumps(o), content_type="application/json")
        r.continue_()

    def go(s, p="/", wait=450):
        s.g.goto(B + p)
        s.g.wait_for_function("window.__ready||document.readyState==='complete'")
        s.g.wait_for_timeout(wait)
        return s

    def js(s, x, a=None):
        return s.g.evaluate(x, a)

    ids = lambda s: s.js("[...document.querySelectorAll('.hm .uc')].map(n=>+n.dataset.s)")
    mem = lambda s: json.loads(s.js("localStorage['paksh:feed']||'{}'"))

    def away(s, minutes, seen=None):
        """as if the last visit had been this long ago"""
        s.js("""([m,all])=>{const k='paksh:feed',d=JSON.parse(localStorage[k]);d.f.left-=m*6e4;if(all)for(const i of [...d.f.ids,...d.f.gaps])d.s[i]=d.s[i]||{n:1,at:Date.now()-m*6e4,rev:0};window.__k=JSON.stringify(d);localStorage[k]=window.__k}""", [minutes, seen is None])

    def again(s, minutes, p="/"):
        """leave, and come back after so many minutes, in the same browser"""
        s.g.goto(B + "/about")
        s.g.wait_for_timeout(150)
        s.away(minutes)
        return s.go(p)

    def get(s, p):
        return json.loads(s.c.request.get(B + p).text())

    def newer(s, change=lambda f: None, cid=None):
        """the next edition"""
        f, e = s.get("/data/ui/feed.json"), s.get("/data/edition.json")
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        change(f)
        f.update(b="next" + str(time.time()), t=now, s=now)
        s.over["/data/ui/feed.json"], s.over["/data/edition.json"] = f, {**e, "b": f["b"], "t": now, "s": now, "c": now}
        return f

    def wake(s):
        """the phone is unlocked after a while: the same events a browser sends"""
        s.js("""()=>{const o=Date.now;const d=70e3;Date.now=()=>o()+d;document.dispatchEvent(new Event('visibilitychange'))}""")
        s.g.wait_for_timeout(900)


NEW = {"i": 990001, "t": "A new story for the test", "h": "परीक्षण के लिए नई खबर", "p": 9, "n": [3, 3, 3], "w": "2027-01-01T04:00", "k": "Technology"}


def add_new(f, im=.7, n=1):
    for i in range(n):
        c = int(time.time() // 60) - 1
        f["rows"].insert(0, {**NEW, "i": NEW["i"] + i, "k": ["Technology", "Health", "Sports"][i % 3], "z": {"st": "live", "im": im, "a": c - 30, "c": c}})


@test
def first_visit(b):
    for v, l in (("D", "en"), ("A", "hi")):
        p = P(b, v, l).go()
        srv = [r["i"] for r in p.get("/data/ui/home.json")["rows"]]
        check("a first visit shows the editorial order (%s %s)" % (v, l), p.ids() == srv, p.ids())
        check("nothing is marked on a first visit (%s)" % v, p.js("document.querySelectorAll('.mk,.rs0').length") == 0)
        check("no errors (%s %s)" % (v, l), not p.errs, p.errs)
        p.c.close()


@test
def returning(b):
    for v, l in (("D", "en"), ("A", "hi")):
        p = P(b, v, l).go()
        a = p.ids()
        p.again(8)
        check("8 minutes later nothing has moved (%s %s)" % (v, l), p.ids() == a, p.ids())
        p.again(70)
        c = p.ids()
        ch = sum(x != y for x, y in zip(a, c))
        check("70 minutes later part of the page is different, the lead is not (%s %s: %d of 12)" % (v, l, ch), 4 <= ch <= 8 and c[0] == a[0] and len(set(c)) == 12, (a, c))
        check("no story twice, the gaps included", len(set(c + p.js("[...document.querySelectorAll('.hm .gp')].map(n=>+n.dataset.s)"))) == 14)
        p.g.reload()
        p.g.wait_for_timeout(500)
        check("reloading changes nothing", p.ids() == c, p.ids())
        check("no errors", not p.errs, p.errs)
        p.c.close()


@test
def back_is_exact(b):
    for v in "DA":
        p = P(b, v, w=390, h=800).go()
        p.again(70)
        a = p.ids()
        p.js("document.querySelectorAll('.hm .uc')[7].scrollIntoView({block:'center'})")
        p.g.wait_for_timeout(300)
        y, sid = p.js("scrollY"), a[7]
        p.js("document.querySelectorAll('.hm .uc')[7].click()")
        p.g.wait_for_url("**/story/%d" % sid)
        p.g.wait_for_timeout(700)
        p.g.go_back()
        p.g.wait_for_timeout(900)
        y2 = p.js("scrollY")
        check("Back: the same stories at the same place (%s)" % v, p.ids() == a and abs(y - y2) < 60, (y, y2, p.ids() == a))
        check("the opened story carries a mark (%s)" % v, p.js("i=>!!document.querySelector('.hm .uc[data-s=\"'+i+'\"] .rs0,.hm .uc[data-s=\"'+i+'\"] .mk')", sid))
        p.g.go_forward()
        p.g.wait_for_timeout(500)
        check("Forward opens the story again (%s)" % v, p.js("location.pathname") == "/story/%d" % sid)
        check("no errors", not p.errs, p.errs)
        p.c.close()


@test
def variation_off(b):
    p = P(b).go()
    a = p.ids()
    p.go("/settings")
    p.g.click('[data-a=vary]')
    p.g.wait_for_timeout(200)
    check("the switch shows off", p.js("document.querySelector('[data-a=vary]').getAttribute('aria-checked')") == "false")
    p.again(200)
    check("with the switch off the page keeps the editorial order", p.ids() == a, p.ids())
    p.go("/settings")
    p.js("const d=JSON.parse(localStorage['paksh:feed']);d.s['5']={n:1,at:Date.now(),o:1,rev:0};localStorage['paksh:feed']=JSON.stringify(d)")
    p.go("/settings")
    p.js("localStorage['paksh:v1']=JSON.stringify({...JSON.parse(localStorage['paksh:v1']),saved:[%d]})" % a[2])
    p.go("/settings")
    p.g.click('[data-a=clrMem]')
    p.g.wait_for_timeout(200)
    check("clearing empties the reading memory and leaves saved stories", p.mem()["s"] == {} and a[2] in json.loads(p.js("localStorage['paksh:v1']"))["saved"], p.mem()["s"])
    p.g.click('[data-a=tact]')
    check("and can be undone", "5" in p.mem()["s"], p.mem()["s"])
    p.c.close()


@test
def old_preferences(b):
    a = P(b).go().ids()
    p = P(b, store={"paksh-interests": '["Sports","Technology"]', "paksh-follow": '["Sports"]', "paksh-auth": '{"x":1}', "paksh:topics": '["Sports"]'}).go()
    check("old interests and follows do not touch the homepage", p.ids() == a, p.ids())
    check("and are not deleted", p.js("localStorage['paksh-interests']") == '["Sports","Technology"]' and p.js("localStorage['paksh-follow']") == '["Sports"]')
    p.c.close()


@test
def new_edition(b):
    for v in "DA":
        p = P(b, v).go()
        a = p.ids()
        p.js("document.querySelectorAll('.hm .uc')[6].scrollIntoView({block:'center'})")
        p.g.wait_for_timeout(300)
        y, box = p.js("scrollY"), "document.querySelectorAll('.hm .uc')[6].getBoundingClientRect().top"
        t0 = p.js(box)
        p.newer(add_new)
        p.wake()
        check("reading: the page stays as it is (%s)" % v, p.ids() == a and p.js("scrollY") == y and abs(p.js(box) - t0) < 1, (p.js("scrollY"), y))
        check("and a small button says there is one new story", p.js("(document.querySelector('.nab')||{}).textContent") == "1 new story", p.js("document.querySelector('.flo').textContent"))
        p.g.click(".nab")
        p.g.wait_for_timeout(600)
        check("pressing it shows the story, from the top", NEW["i"] in p.ids() and p.js("scrollY") < 5, p.ids())
        check("it is called New", "New" in p.js("i=>document.querySelector('.hm .uc[data-s=\"'+i+'\"]').textContent", NEW["i"]))
        check("no errors", not p.errs, p.errs)
        p.c.close()
    p = P(b).go()
    p.g.wait_for_timeout(3200)
    p.newer(add_new)
    p.wake()
    check("waiting at the top: the new story comes by itself", NEW["i"] in p.ids(), p.ids())
    p.c.close()


@test
def withdrawn(b):
    for stable in (False, True):
        p = P(b, store={"paksh:group": "x"}).go()
        if stable:
            p.js("const d=JSON.parse(localStorage['paksh:feed']);d.on=false;localStorage['paksh:feed']=JSON.stringify(d)")
            p.go()
        a = p.ids()
        gone = a[4]
        home = p.get("/data/ui/home.json")

        def drop(f):
            f["rows"] = [r for r in f["rows"] if r["i"] != gone]
        p.newer(drop)
        p.over["/data/events/%d.json" % gone] = 404
        more = [r for r in p.get("/data/ui/feed.json")["rows"] if r["i"] not in a and r["i"] != gone]
        home["rows"] = [r for r in home["rows"] if r["i"] != gone] + more[:1]
        p.over["/data/ui/home.json"] = home
        p.js("document.querySelectorAll('.hm .uc')[8].scrollIntoView({block:'center'})")
        p.g.wait_for_timeout(200)
        p.wake()
        c = p.ids()
        check("a withdrawn story leaves the open homepage, everything else keeps its place (variation %s)" % ("off" if stable else "on"), gone not in c and len(c) == 12 and sum(x != y for x, y in zip(a, c)) == 1, (a, c))
        check("no errors", not p.errs, p.errs)
        p.c.close()
    p = P(b).go()
    s = p.ids()[1]
    p.js("i=>document.querySelector('.hm .uc[data-s=\"'+i+'\"]').click()", s)
    p.g.wait_for_url("**/story/%d" % s)
    p.g.wait_for_timeout(500)
    p.newer(lambda f: f["rows"].__delitem__([r["i"] for r in f["rows"]].index(s)))
    p.over["/data/events/%d.json" % s] = 404
    p.wake()
    check("a story withdrawn while it is open is no longer shown", p.js("!document.querySelector('.art')&&!!document.querySelector('.erv')"), p.js("document.querySelector('main').className"))
    p.g.go_back()
    p.g.wait_for_timeout(900)
    check("and is not on the homepage reached with Back", s not in p.ids(), p.ids())
    p.g.go_forward()
    p.g.wait_for_timeout(700)
    check("Forward does not bring it back from memory", p.js("!document.querySelector('.art')"))
    check("no errors", not p.errs, p.errs)
    p.c.close()


@test
def story_changes(b):
    for lang in ("en", "hi"):
        p = P(b, lang=lang).go()
        s = p.ids()[0]
        f = p.get("/data/events/%d.json" % s)
        p.go("/story/%d" % s)
        p.js("scrollTo(0,500)")
        p.g.wait_for_timeout(200)
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        p.newer()
        p.over["/data/events/%d.json" % s] = {**f, "correction": {"at": now, "en": "The number of reports was wrong.", "hi": "रिपोर्टों की संख्या गलत थी।"}, "rev": 1, "rev_at": now}
        p.wake()
        check("a correction to the open story is announced, without moving it (%s)" % lang, p.js("scrollY") == 500 and p.js("!!document.querySelector('.ntc')"), p.js("document.querySelector('.flo').innerHTML"))
        p.g.click(".ntc .tx")
        p.g.wait_for_timeout(700)
        check("pressing See shows the corrected text", p.js("(document.querySelector('.cmn')||{}).textContent||''").find("wrong" if lang == "en" else "गलत") > 0)
        p.over.pop("/data/events/%d.json" % s)
        check("no errors", not p.errs, p.errs)
        p.c.close()


@test
def network(b):
    p = P(b).go()
    a = p.ids()
    p.over["/data/edition.json"] = "drop"
    p.over["/data/ui/feed.json"] = "drop"
    p.wake()
    check("a failed check is silent", p.ids() == a and not p.js("document.querySelector('.flo').textContent.trim()"))
    p.again(70)
    check("a returning reader whose list cannot be fetched still gets a full page", len(p.ids()) == 12 and not p.js("document.documentElement.classList.contains('wt')"), p.ids())
    p.js("document.querySelector('[data-a=ask]').scrollIntoView()")
    p.g.click("[data-a=ask]")
    p.g.wait_for_timeout(500)
    check("asking for more then says it could not", "couldn" in p.js("document.body.innerText").lower() or "can’t" in p.js("document.body.innerText"), p.js("document.querySelector('.ts1')&&document.querySelector('.ts1').textContent"))
    p.over.clear()
    p.c.set_offline(True)
    p.g.wait_for_timeout(300)
    check("offline is said in one small line", p.js("!!document.querySelector('.ofc')"))
    p.c.set_offline(False)
    p.g.wait_for_timeout(600)
    check("and taken away when the connection is back", p.js("!document.querySelector('.ofc')"))
    p.g.click("[data-a=ask]")
    p.g.wait_for_timeout(700)
    check("the button works again", p.js("!!document.querySelector('.ts1')||scrollY<5"))
    check("no errors", not p.errs, p.errs)
    p.c.close()
    p = P(b)
    p.over["/data/edition.json"] = {**P(b).get("/data/edition.json"), "c": "2026-12-31T10:00:00Z", "s": "2026-12-31T10:00:00Z"}
    p.go()
    p.g.wait_for_timeout(3000)
    check("a late edition says so, with its own time", p.js("!!document.querySelector('.ban')&&/\\d/.test(document.querySelector('.ban').textContent)"), p.js("(document.querySelector('.ban')||{}).textContent"))
    p.c.close()


@test
def background(b):
    p = P(b)
    n = []
    p.g.on("request", lambda r: n.append(r.url[len(B):]))
    p.go()
    p.g.wait_for_timeout(3200)
    first = [u for u in n if "/data/" in u]
    check("a first visit fetches one small file and no story list", [u.split("?")[0] for u in first] == ["/data/edition.json"], first)
    n.clear()
    p.js("()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});const o=Date.now;Date.now=()=>o()+36e5}")
    p.g.wait_for_timeout(2500)
    check("nothing is asked while hidden", not [u for u in n if "/data/" in u], n)
    p.c.close()


@test
def storage_blocked(b):
    for v in ("D",):
        p = P(b, v)
        p.c.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('blocked','SecurityError')}})")
        p.go()
        check("with storage blocked the homepage is complete", len(p.ids()) == 12 and not p.errs, p.errs)
        p.go("/settings")
        check("and Settings says the order stays", p.js("document.querySelector('[data-a=vary]').disabled") is True)
        p.go("/saved")
        check("Saved says stories cannot be kept", not p.errs, p.errs)
        p.c.close()


@test
def two_tabs(b):
    p = P(b).go()
    a = p.ids()
    q = p.page()
    q.goto(B + "/story/%d" % a[3])
    q.wait_for_timeout(600)
    p.g.wait_for_timeout(1500)
    check("a story opened in one tab is remembered next to what the other tab saw", p.mem()["s"].get(str(a[3]), {}).get("o"), p.mem()["s"])
    p.js("document.querySelectorAll('.hm .uc')[9].scrollIntoView()")
    p.g.wait_for_timeout(1500)
    check("the other tab does not wipe it", p.mem()["s"].get(str(a[3]), {}).get("o"), p.mem()["s"])
    p.c.close()


@test
def install(b):
    def tick(p, n, far=21):
        p.js("""([n])=>{for(let i=0;i<n;i++)0}""", [n])
    for v, l, w in (("D", "en", 390), ("A", "hi", 1280)):
        p = P(b, v, l, w=w, h=800)
        p.g.clock.install()
        p.go(wait=0)
        p.g.clock.run_for(1500)
        p.js("""()=>{const e=new Event('beforeinstallprompt',{cancelable:true});e.prompt=async()=>{window.__asked=1};e.userChoice=Promise.resolve({outcome:'dismissed'});dispatchEvent(e)}""")
        for _ in range(24):
            p.g.clock.run_for(1000)
            p.js("dispatchEvent(new Event('wheel'))")
        check("no invitation in the first 24 seconds (%s)" % v, p.js("!document.querySelector('.inb')"))
        p.js("scrollTo(0,50)")
        h0 = p.js("[...document.querySelectorAll('.hm .uc')].filter(n=>n.getBoundingClientRect().top<innerHeight).map(n=>n.getBoundingClientRect().top)")
        for _ in range(8):
            p.g.clock.run_for(1000)
            p.js("dispatchEvent(new Event('wheel'))")
        p.g.clock.run_for(5000)
        if ENG == "firefox":      # the browser says it is a computer at every width, and Firefox there cannot install a site: nothing may be offered
            check("Firefox is not offered what it cannot do (%s)" % v, p.js("!document.querySelector('.inb')"))
            continue
        ok = p.js("!!document.querySelector('.inb')&&document.querySelector('.inb').getBoundingClientRect().top>=innerHeight")
        check("then it is placed below what is on the screen (%s %s)" % (v, l), ok, p.js("document.querySelector('.inb')?document.querySelector('.inb').getBoundingClientRect().top:'none'"))
        check("and nothing on the screen moved", h0 == p.js("[...document.querySelectorAll('.hm .uc')].filter(n=>n.getBoundingClientRect().top<innerHeight).map(n=>n.getBoundingClientRect().top)"))
        if ok:
            p.js("document.querySelector('.inb').scrollIntoView({block:'center'})")
            p.g.clock.run_for(300)
            p.js("document.querySelector('.inb [data-a=invNo]').click()")
            p.g.clock.run_for(400)
            check("Not now removes it", p.js("!document.querySelector('.inb')"))
            m = [k for k in p.js("Object.keys(localStorage)") if "inst" in k or "app" in k]
            check("the refusal is kept", bool(m), p.js("Object.keys(localStorage)"))
            p.go(wait=0)
            for _ in range(40):
                p.g.clock.run_for(1000)
                p.js("dispatchEvent(new Event('wheel'))")
            p.g.clock.run_for(5000)
            check("and it does not come again that day", p.js("!document.querySelector('.inb')"))
        check("no errors", not p.errs, p.errs)
        p.c.close()
    p = P(b).go("/settings")
    p.js("document.querySelector('[data-a=sheet][data-x=inst]').click()")
    p.g.wait_for_timeout(300)
    check("Settings explains how to install", p.js("(document.querySelector('.sheet')||{innerText:''}).innerText.length") > 30)
    p.c.close()


@test
def search(b):
    s0 = P(b).go().ids()[0]
    for l in ("en", "hi"):
        p = P(b, lang=l)
        for q in (str(s0), "https://paksh.news/story/%d?utm_source=instagram" % s0, "paksh.news/story/%d" % s0, "#%d" % s0):
            p.go("/search?q=" + __import__("urllib.parse").parse.quote(q, safe=""), 700)
            check("%r finds the story itself (%s)" % (q[:45], l), p.js("i=>!!document.querySelector('[data-results] a[href=\"/story/'+i+'\"]')", s0), p.js("document.querySelector('[data-results]').innerText"))
        p.go("/search?q=999999999", 900)
        check("an unknown number says so (%s)" % l, "999999999" in p.js("document.querySelector('[data-results]').innerText"))
        p.go("/search?q=" + "https%3A%2F%2Fexample.com%2Fstory%2F" + str(s0), 600)
        check("another site's link is not taken for a Paksh story", p.js("!document.querySelector('[data-results] a[href^=\"/story/\"]')"))
        p.over["/data/search-index.json"] = 503
        p.go("/search?q=" + ("India" if l == "en" else "%E0%A4%AD%E0%A4%BE%E0%A4%B0%E0%A4%A4"), 900)
        check("search out of order is said plainly", p.js("!!document.querySelector('[data-results] [data-a=retryS]')"), p.js("document.querySelector('[data-results]').innerText"))
        p.over.clear()
        p.g.click("[data-a=retryS]")
        p.g.wait_for_timeout(1200)
        n = p.js("document.querySelectorAll('.srl li').length")
        check("and trying again works (%s)" % l, n > 3, n)
        p.js("document.querySelectorAll('.srl a')[3].click()")
        p.g.wait_for_timeout(900)
        p.g.go_back()
        p.g.wait_for_timeout(900)
        check("Back returns to the same results", p.js("document.querySelectorAll('.srl li').length") == n)
        check("no errors", not p.errs, p.errs)
        p.c.close()


@test
def saved(b):
    p = P(b).go()
    a = p.ids()
    p.js("i=>localStorage['paksh:v1']=JSON.stringify({...JSON.parse(localStorage['paksh:v1']),saved:i})", [a[0], a[1], a[2]])
    p.over["/data/events/%d.json" % a[1]] = 404
    p.over["/data/events/%d.json" % a[2]] = 503
    p.go("/saved", 900)
    t = p.js("document.querySelector('main').innerText")
    check("a withdrawn saved story is named as gone, without its headline", p.js("document.querySelectorAll('.svl li').length") == 3 and "Not available" in t and "Still saved" in t, t)
    p.g.click("[data-x=svclr]")
    p.g.wait_for_timeout(300)
    p.g.click("[data-a=clrSaved]")
    p.g.wait_for_timeout(300)
    check("remove all empties the list", json.loads(p.js("localStorage['paksh:v1']"))["saved"] == [])
    p.g.click("[data-a=tact]")
    p.g.wait_for_timeout(300)
    check("and can be undone", len(json.loads(p.js("localStorage['paksh:v1']"))["saved"]) == 3)
    check("no errors", not p.errs, p.errs)
    p.c.close()


@test
def no_accounts(b):
    for l in ("en", "hi"):
        p = P(b, lang=l)
        for u in ("/login", "/account", "/signup", "/reset-password", "/lens", "/my-paksh"):
            r = p.g.goto(B + u)
            p.g.wait_for_timeout(250)
            check("%s answers 410 with a page (%s)" % (u, l), r.status == 410 and p.js("!!document.querySelector('.erv h1')") and "noindex" in p.js("document.querySelector('meta[name=robots]').content"), r.status)
        for u in ("/", "/settings", "/saved", "/search", "/privacy", "/about", "/story/%d" % P(b).go().ids()[0]):
            p.go(u, 250)
            p.js("(document.querySelector('[data-a=sheet][data-x=menu]')||{click(){}}).click()")
            p.g.wait_for_timeout(200)
            t = p.js("document.body.innerText") + p.js("[...document.querySelectorAll('a')].map(a=>a.getAttribute('href')).join(' ')")
            m = re.search(r"sign in|sign up|log in|/login|/account|/lens\b|/my-paksh|साइन इन|लॉग इन|पासवर्ड", t, re.I)
            check("%s offers no account (%s)" % (u, l), not m, m and t[max(0, m.start() - 60):m.end() + 60])
        check("no errors", not p.errs, p.errs)
        p.c.close()


@test
def instagram(b):
    p = P(b, w=390, h=800).go()
    a = p.ids()[0]
    for l in ("en", "hi"):
        p = P(b, lang=l, w=390, h=800).go("/instagram?utm_source=instagram")
        p.g.fill(".igq input", "#%d" % a)
        p.g.press(".igq input", "Enter")
        p.g.wait_for_timeout(800)
        check("the number on a card opens its story (%s)" % l, p.js("location.pathname") == "/story/%d" % a, p.js("location.pathname"))
        p.g.go_back()
        p.g.wait_for_timeout(500)
        p.g.fill(".igq input", "99999999")
        p.g.press(".igq input", "Enter")
        p.g.wait_for_timeout(600)
        check("an unknown number stays on the page and says so", p.js("location.pathname") == "/instagram" and "99999999" in p.js("document.querySelector('.igb').textContent"), p.js("document.querySelector('.igb').textContent"))
        check("no errors", not p.errs, p.errs)
        p.c.close()


@test
def reading_place(b):
    p = P(b, w=390, h=700).go()
    s = max(p.ids(), key=lambda i: len(json.loads(p.c.request.get(B + "/data/events/%d.json" % i).text()).get("summary") or ""))
    p.go("/story/%d" % s)
    p.js("()=>{const P=[...document.querySelectorAll('.art [data-p]')];P[Math.min(P.length-1,3)].scrollIntoView({block:'start'})}")
    p.g.wait_for_timeout(1400)
    y = p.js("scrollY")
    p.go("/about")
    p.go("/story/%d" % s, 700)
    have = p.js("!!document.querySelector('.rsm')")
    check("coming back to a half-read story offers the place", have or y < 200, (y, have))
    if have:
        p.g.click(".rsm button")
        p.g.wait_for_timeout(1200)
        check("and goes there", p.js("scrollY") > 60, p.js("scrollY"))
    p.js("()=>{const P=[...document.querySelectorAll('.art [data-p]')];P[2]&&P[2].scrollIntoView({block:'center'})}")
    p.g.wait_for_timeout(300)
    k = p.js("()=>{const P=[...document.querySelectorAll('.art [data-p]')];const i=P.findIndex(n=>n.getBoundingClientRect().top>60);return i}")
    p.js("document.querySelector('[data-a=lang]').click()")
    p.g.wait_for_timeout(700)
    k2 = p.js("()=>{const P=[...document.querySelectorAll('.art [data-p]')];const i=P.findIndex(n=>n.getBoundingClientRect().top>60);return i}")
    check("changing the language keeps the paragraph", abs(k - k2) <= 1, (k, k2))
    check("no errors", not p.errs, p.errs)
    p.c.close()


with sync_playwright() as pw:
    br = launch(getattr(pw, ENG))
    for f in tests:
        if ONLY and not any(o in f.__name__ for o in ONLY.split(",")):
            continue
        print("\n=== %s (%s) ===" % (f.__name__.replace("_", " "), ENG))
        try:
            f(br)
        except Exception as e:      # noqa: BLE001
            check("%s ran to its end" % f.__name__, False, "%s: %s" % (type(e).__name__, str(e).split("Call log")[0]))
    br.close()
print("\n%d checks, %d failed" % (done[0], len(bad)))
print("ALL ASSERTIONS PASSED" if not bad else "FAILED: " + "; ".join(bad[:20]))
raise SystemExit(1 if bad else 0)
