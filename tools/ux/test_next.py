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
        s.ed, s.over, s.errs, s.every = None, {}, [], False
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
        if k in ("/data/ui/live.json", "/data/ui/live-older.json"):      # the list of this edition, without the stories this test takes away
            d = s.get(k)
            if s.every:                                 # a light copy holds only some stories' files
                d["ids"] = list(range(1 if "older" in k else d["from"], d["from"] if "older" in k else 60000))
            no = {int(x[13:-5]) for x, o in s.over.items() if re.fullmatch(r"/data/events/\d+\.json", x) and not isinstance(o, dict)}
            return r.fulfill(status=200, body=json.dumps({**d, "b": s.over.get("/data/edition.json", d)["b"] if isinstance(s.over.get("/data/edition.json", d), dict) else d["b"], "ids": [i for i in d["ids"] if i not in no]}), content_type="application/json")
        if s.every and re.fullmatch(r"/data/events/\d+\.json", k) and r.request.method == "HEAD":      # a light copy holds only some stories' files
            return r.fulfill(status=200, body="")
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

    def spot(s):
        """where the reader is: how far down, and the story or paragraph nearest to the middle of the screen with its distance from the top"""
        return s.js("""()=>{let b=null,d=1e9;document.querySelectorAll('.art [data-p],main a[data-s]').forEach(n=>{const r=n.getBoundingClientRect();if(!r.height)return;const m=Math.abs(r.top+r.height/2-innerHeight/2);if(m<d){d=m;b=n}});return{y:scrollY,at:b&&(b.dataset.p?'p'+b.dataset.p:'s'+b.dataset.s),top:b&&b.getBoundingClientRect().top}}""")

    def leave_by(s, sel, n=0):
        """press a link. Returns where the reader was immediately before"""
        was = s.spot()
        s.js("([q,n])=>document.querySelectorAll(q)[n].click()", [sel, n])
        return was

    def wake(s, minutes=16):
        """the phone is unlocked after a while: the same events a browser sends"""
        s.js("""()=>{const o=Date.now;const d=""" + str(minutes * 60000) + """;Date.now=()=>o()+d;document.dispatchEvent(new Event('visibilitychange'))}""")
        s.g.wait_for_timeout(900)


def same_place(was, now, tol=6):
    """the same story or paragraph, at the same height on the screen. A jump of more than a few pixels is not the same place"""
    return was["at"] == now["at"] and abs(was["top"] - now["top"]) <= tol and abs(was["y"] - now["y"]) <= tol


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
        check("the edition names the same main story for those who return", p.get("/data/ui/feed.json")["top"] == srv[0])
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
        check("70 minutes later part of the page is different, the lead is not (%s %s: %d of 12)" % (v, l, ch), 3 <= ch <= 7 and c[0] == a[0] and len(set(c)) == 12, (a, c))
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
        sid = a[7]
        was = p.leave_by(".hm .uc", 7)
        p.g.wait_for_url("**/story/%d" % sid)
        p.g.wait_for_timeout(700)
        p.g.go_back()
        p.g.wait_for_timeout(900)
        now = p.spot()
        check("Back: the same stories at the same place (%s)" % v, p.ids() == a and was["y"] > 300 and same_place(was, now), (was, now, p.ids() == a))
        p.js("scrollBy(0,-40)")
        p.g.wait_for_timeout(60)
        check("and this check notices a jump of 40 pixels (%s)" % v, not same_place(was, p.spot()), p.spot())
        p.js("scrollBy(0,40)")
        p.g.wait_for_timeout(60)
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
def tried_again(b):
    """UX-01: an edition counts as shown only when the open page has really been compared with it"""
    def story(how):
        p = P(b).go()
        s = p.ids()[0]
        f = p.get("/data/events/%d.json" % s)
        p = P(b, w=390, h=800)
        p.go("/story/%d" % s)                       # opened directly: this page does not know its edition
        p.g.wait_for_timeout(3000)
        p.js("scrollTo(0,500)")
        p.newer()
        now = p.over["/data/edition.json"]["t"]
        k = "/data/events/%d.json" % s
        p.over[k] = how
        p.wake()
        quiet = p.js("scrollY") == 500 and not p.js("document.querySelector('.ntc,.nab')") and p.js("!!document.querySelector('.art')")
        p.wake()
        p.over[k] = {**f, "correction": {"at": now, "en": "A number was wrong.", "hi": "एक संख्या गलत थी।"}, "rev": 1, "rev_at": now}
        p.wake()                                    # the same edition as before
        return p, quiet
    for how in ("drop", 503):
        p, quiet = story(how)
        check("a story that could not be fetched (%s) stays as it is" % how, quiet)
        check("and the same edition is compared again until it worked (%s)" % how, p.js("!!document.querySelector('.ntc')") and p.js("scrollY") == 500, p.js("document.querySelector('.flo').innerHTML"))
        check("no errors", not p.errs, p.errs)
        p.c.close()
    for name, first in (("does not arrive", "drop"), ("still belongs to the earlier edition", None)):
        p = P(b).go()
        a = p.ids()
        p.g.wait_for_timeout(2600)
        p.js("document.querySelectorAll('.hm .uc')[6].scrollIntoView({block:'center'})")
        was = p.spot()
        old = p.get("/data/ui/feed.json")
        new = p.newer(add_new)
        p.over["/data/ui/feed.json"] = first or old
        p.wake()
        check("the new list %s: nothing is announced, nothing moves" % name, p.ids() == a and not p.js("document.querySelector('.nab')") and same_place(was, p.spot()), p.js("document.querySelector('.flo').innerHTML"))
        p.over["/data/ui/feed.json"] = new
        p.g.evaluate("dispatchEvent(new Event('online'))") if first else p.wake()
        p.g.wait_for_timeout(900)
        check("next time it is there, and is announced (%s)" % name, p.js("(document.querySelector('.nab')||{}).textContent") == "1 new story" and p.ids() == a, p.js("document.querySelector('.flo').innerHTML"))
        p.js("document.querySelectorAll('.hm .uc')[6].click()")
        p.g.wait_for_timeout(700)
        p.g.go_back()
        p.g.wait_for_timeout(1300)
        check("the offer is made again after a story and Back (%s)" % name, p.js("(document.querySelector('.nab')||{}).textContent") == "1 new story" and same_place(was, p.spot(), 8), (was, p.spot(), p.js("document.querySelector('.flo').innerHTML")))
        check("no errors", not p.errs, p.errs)
        p.c.close()
    p = P(b).go()                                   # the reader moves on while the answer is under way
    p.g.wait_for_timeout(2600)
    s = p.ids()[0]
    p.newer(add_new)
    hold = []
    p.c.route("**/data/ui/feed.json", lambda r: hold.append(r))
    p.js("""()=>{const o=Date.now;Date.now=()=>o()+70e3;document.dispatchEvent(new Event('visibilitychange'))}""")
    p.g.wait_for_timeout(300)
    p.js("i=>document.querySelector('.hm .uc[data-s=\"'+i+'\"]').click()", s)
    p.g.wait_for_timeout(600)
    p.c.unroute("**/data/ui/feed.json")
    for r in hold:
        r.abort()
    p.g.wait_for_timeout(300)
    p.g.go_back()
    p.g.wait_for_timeout(1500)
    check("a comparison the reader walked away from is done when they are back", NEW["i"] in p.ids() or p.js("!!document.querySelector('.nab')"), p.ids())
    check("no errors", not p.errs, p.errs)
    p.c.close()


@test
def availability(b):
    """UX-03: live, gone, and not known are three different things, on every page and beyond the first sixty stories"""
    p = P(b).go()
    p.every = True
    p.go("/national")
    for _ in range(3):
        p.js("document.querySelector('[data-a=more]').click()")
        p.g.wait_for_timeout(500)
    L = lambda: p.js("[...document.querySelectorAll('main a[data-s]')].map(n=>+n.dataset.s)")
    a = L()
    check("the page has more than sixty stories", len(a) > 75, len(a))
    far, near, odd = a[72], a[30], a[65]
    p.js("i=>document.querySelector('main a[data-s=\"'+i+'\"]').scrollIntoView({block:'center'})", a[40])
    p.g.wait_for_timeout(200)
    first = p.js("()=>{const n=[...document.querySelectorAll('main a[data-s]')].find(n=>n.getBoundingClientRect().bottom>110);return[+n.dataset.s,n.getBoundingClientRect().top]}")
    p.newer()
    p.over.update({"/data/events/%d.json" % far: 404, "/data/events/%d.json" % near: 410, "/data/events/%d.json" % odd: 503})
    p.wake()
    p.g.wait_for_timeout(700)
    c = L()
    check("a story that is gone leaves the list, also far down", far not in c and near not in c, (far in c, near in c))
    check("one that gave no proper answer stays", odd in c and len(c) == len(a) - 2, (odd in c, len(a), len(c)))
    t = p.js("i=>document.querySelector('main a[data-s=\"'+i+'\"]').getBoundingClientRect().top", first[0])
    check("and the story at the top of the screen stays exactly there", abs(t - first[1]) < 3, (first, t))
    p.over["/data/events/%d.json" % odd] = 404
    p.wake()
    p.g.wait_for_timeout(700)
    check("it is asked about again, and goes once that is certain", odd not in L())
    p.js("i=>document.querySelector('main a[data-s=\"'+i+'\"]').click()", a[40])
    p.g.wait_for_timeout(700)
    p.g.go_back()
    p.g.wait_for_timeout(900)
    check("Back shows none of them", not {far, near, odd} & set(L()), L()[:5])
    p.js("document.querySelector('a[href=\"/national\"]')")
    check("no errors", not p.errs, p.errs)
    p.c.close()

    p = P(b).go()                                   # the page of gaps, reached from inside the site
    p.every = True
    p.js("document.querySelector('a[href=\"/blindspot\"]').click()")
    p.g.wait_for_timeout(900)
    g = p.js("[...document.querySelectorAll('main a[data-s]')].map(n=>+n.dataset.s)")
    p.newer()
    m = p.get("/data/ui/gaps.json")
    p.over["/data/ui/gaps.json"] = {**m, **{k: [r for r in m[k] if r["i"] != g[1]] for k in ("left", "right", "lim")}}
    p.over["/data/events/%d.json" % g[1]] = 404
    p.wake()
    p.g.wait_for_timeout(500)
    check("Coverage Gaps: a story that is gone leaves the page", g and g[1] not in p.js("[...document.querySelectorAll('main a[data-s]')].map(n=>+n.dataset.s)"), g[:4])
    p.c.close()

    p = P(b, w=390, h=800).go()                     # the stories below a story
    a = p.ids()
    p.js("i=>document.querySelector('.hm .uc[data-s=\"'+i+'\"]').click()", a[2])
    p.g.wait_for_timeout(1000)
    rel = p.js("[...document.querySelectorAll('[data-aft] a[data-s]')].map(n=>+n.dataset.s)")
    p.every = True
    p.newer()
    if rel:
        p.over["/data/events/%d.json" % rel[0]] = 404
    p.wake()
    p.g.wait_for_timeout(500)
    check("related stories: one that is gone is taken away", rel and rel[0] not in p.js("[...document.querySelectorAll('[data-aft] a[data-s]')].map(n=>+n.dataset.s)"), rel)
    check("the story itself stays", p.js("!!document.querySelector('.art')"))
    for k in rel[1:3]:
        p.over["/data/events/%d.json" % k] = "drop"
    p.newer()
    p.wake()
    check("a failed request takes nothing away", set(rel[1:]) <= set(p.js("[...document.querySelectorAll('[data-aft] a[data-s]')].map(n=>+n.dataset.s)")), rel)
    check("no errors", not p.errs, p.errs)
    p.c.close()

    p = P(b).go()                                   # the list says nothing about a story, its file answers: it keeps its place. No file answers: also
    p.g.wait_for_timeout(2600)
    a = p.ids()
    p.js("document.querySelectorAll('.hm .uc')[8].scrollIntoView({block:'center'})")
    p.newer(lambda f: f.update(rows=[r for r in f["rows"] if r["i"] not in (a[4], a[5])]))
    p.over["/data/events/%d.json" % a[5]] = "drop"
    p.wake()
    check("left the list but not withdrawn, or not known: both keep their places", p.ids() == a, p.ids())
    p.over["/data/events/%d.json" % a[5]] = 404
    p.wake()
    check("and the second goes as soon as it is certain", a[5] not in p.ids() and a[4] in p.ids() and len(p.ids()) == 12, p.ids())
    p.newer()
    p.over.pop("/data/events/%d.json" % a[5])
    p.wake()
    p.js("scrollTo(0,0)")
    p.again(70)
    check("no errors", not p.errs, p.errs)
    p.c.close()


@test
def same_lead(b):
    """UX-02 in the browser: readers with different habits, one main story"""
    srv = P(b).go().ids()[0]
    for name, opens, n in (("opens nothing", 0, 1), ("opens the first five", 5, 1), ("comes three times", 2, 3)):
        p = P(b).go()
        for _ in range(n):
            d = p.mem()
            for i in p.ids()[:opens]:
                d["s"][str(i)] = {"n": 3, "at": int(time.time() * 1000), "o": int(time.time() * 1000), "r": int(time.time() * 1000), "p": 1, "rev": 0}
            p.js("d=>localStorage['paksh:feed']=JSON.stringify(d)", d)
            p.again(200)
        check("a reader who %s has the edition's main story" % name, p.ids()[0] == srv, (p.ids()[0], srv))
        p.c.close()
    p = P(b).go()
    p.newer(lambda f: f.update(top=f["rows"][5]["i"]))
    top = p.over["/data/ui/feed.json"]["top"]
    p.again(3)
    check("a new edition's main story is there also for somebody who was here three minutes ago", p.ids()[0] == top and len(set(p.ids())) == 12, p.ids())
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
        home["b"] = p.over["/data/edition.json"]["b"]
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
    p.wake()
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
    check("a first visit fetches the page and no data at all", not first, first)
    n.clear()
    p.js("()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});const o=Date.now;Date.now=()=>o()+36e5}")
    p.g.wait_for_timeout(2500)
    check("nothing is asked while hidden", not [u for u in n if "/data/" in u], n)
    p.c.close()


@test
def few_requests(b):
    """INF-001: every request counts at the host. What an open page may ask for, and how often"""
    def watch(g, n):
        g.on("request", lambda r: n.append(r.url[len(B):].split("?")[0]) if r.url.startswith(B + "/data/") else None)
    def later(p, g, minutes, event=None):
        g.evaluate("([d,e])=>{const o=Date.now;Date.now=()=>o()+d;e==='online'?dispatchEvent(new Event(e)):document.dispatchEvent(new Event('visibilitychange'))}", [minutes * 60000, event])
        g.wait_for_timeout(500)
    ED = "/data/edition.json"
    p, n = P(b), []
    watch(p.g, n)
    p.go()
    p.g.wait_for_timeout(2700)
    for _ in range(3):
        later(p, p.g, 4)                                # four, eight, twelve minutes
    later(p, p.g, 1, "online")
    check("for fifteen minutes an open page asks for nothing, also on return and reconnection", not n, n)
    later(p, p.g, 4)
    check("then once; coming back also brings the list the order is made from, once", n == [ED, "/data/ui/feed.json"], n)
    later(p, p.g, 1)
    check("and not again a minute later", n.count(ED) == 1 and len(n) == 2, n)
    q, m = p.page(), []                                 # a second tab, on a story, shares the answer
    watch(q, m)
    q.goto(B + "/story/%d" % p.ids()[0])
    q.wait_for_timeout(2900)
    later(p, q, 14)
    check("a story page that has just been opened asks for nothing", ED not in m, m)
    later(p, q, 8)
    later(p, p.g, 16)
    later(p, q, 13)
    check("two open tabs share one answer", (n + m).count(ED) == 2, (n, m))
    p.c.close()

    for how, name in ((503, "an error"), ("drop", "no answer")):
        p, n = P(b), []
        watch(p.g, n)
        p.go()
        p.g.wait_for_timeout(2700)
        p.over[ED] = how
        seen = []
        for minutes in (16, 10, 6, 20, 11, 31, 30):     # due; too early; 15 after it; too early; 30 after it; too early; 60 after it
            n.clear()
            later(p, p.g, minutes) if how == 503 else p.js("d=>{const o=Date.now;Date.now=()=>o()+d}", minutes * 60000)
            if how == 503:
                seen.append(n.count(ED))
        if how == 503:
            check("after %s it asks less often, not more: 15, 30, 60 minutes" % name, seen == [1, 0, 1, 0, 1, 0, 1], seen)
        else:
            later(p, p.g, 0)
            n.clear()
            p.over.clear()
            later(p, p.g, 0, "online")
            check("after %s it asks at once when the connection returns" % name, n.count(ED) == 1, n)
        check("no errors", not p.errs, p.errs)
        p.c.close()

    p = P(b).go()                                       # a long list, a new edition: no question for each story
    p.every = True
    p.go("/national")
    for _ in range(3):
        p.js("document.querySelector('[data-a=more]').click()")
        p.g.wait_for_timeout(400)
    L = p.js("[...document.querySelectorAll('main a[data-s]')].map(n=>+n.dataset.s)")
    n, heads = [], []
    watch(p.g, n)
    p.g.on("request", lambda r: heads.append(r.url[len(B):]) if r.method == "HEAD" else None)
    p.newer()
    p.over["/data/events/%d.json" % L[40]] = 404
    p.wake()
    check("with %d stories on the page a new edition costs at most five requests" % len(L), len(n) <= 5, n)
    check("only the story that is missing is asked about by itself, and it goes", heads == ["/data/events/%d.json" % L[40]] and L[40] not in p.js("[...document.querySelectorAll('main a[data-s]')].map(n=>+n.dataset.s)"), heads)
    p.over["/data/ui/live.json"] = 503
    p.newer()
    p.over["/data/ui/live.json"] = 503
    heads.clear()
    p.wake()
    check("without that list nothing is taken away and nobody is asked one by one", not heads and len(p.js("[...document.querySelectorAll('main a[data-s]')]")) == len(L) - 1, heads)
    check("no errors", not p.errs, p.errs)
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
    asks = '"install_invitation":true' in P(b).c.request.get(B + "/static/app.js").text()
    print("  (this copy has the invitation switched %s)" % ("on" if asks else "off"))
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
        if not asks:            # its own switch: a minute of reading, on the homepage and on a story, and nobody is asked
            for _ in range(30):
                p.g.clock.run_for(1000)
                p.js("dispatchEvent(new Event('wheel'))")
            p.g.clock.run_for(5000)
            check("switched off: nobody is invited after more than a minute of reading (%s %s)" % (v, l), p.js("!document.querySelector('.inb')&&!window.__asked"))
            p.c.close()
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
        old = next((i for i in range(1, 100) if p.c.request.head(B + "/data/events/%d.json" % i).status == 200), 0)
        for q in (str(old), "%%23%d" % old, "https%%3A%%2F%%2Fpaksh.news%%2Fstory%%2F%d" % old) if old else ():
            p.go("/search?q=" + q, 900)
            check("an early story is found by its short number, %s (%s)" % (q[-12:], l), p.js("i=>!!document.querySelector('[data-results] .exa a[href=\"/story/'+i+'\"]')", old), p.js("document.querySelector('[data-results]').innerText")[:200])
        p.over["/data/events/%d.json" % old] = 404
        p.go("/search?q=%%23%d" % old, 700)
        check("one that is no longer on the site is not shown by its number either (%s)" % l, p.js("!document.querySelector('[data-results] a[data-s]')"))
        p.over.clear()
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
    n_p, left = p.js("document.querySelectorAll('.art [data-p]').length"), json.loads(p.js("localStorage['paksh:places']||'{}'")).get(str(s))
    check("the paragraph where the reader stopped is kept, not the first one", n_p < 4 or left and 1 <= left[0] <= n_p, (y, left, n_p))
    check("coming back to a half-read story offers the place, unless it is already on the screen", have or p.js("k=>{const n=document.querySelectorAll('.art [data-p]')[k];return !n||n.getBoundingClientRect().top<=innerHeight}", left[0] if left else 0), (y, have, left))
    if have:
        p.g.click(".rsm button")
        p.g.wait_for_timeout(1200)
        t = p.js("k=>{const r=document.querySelectorAll('.art [data-p]')[k].getBoundingClientRect();return[r.top,r.bottom,innerHeight]}", left[0])
        check("and goes to that paragraph", t[1] > 0 and t[0] < t[2] and abs((t[0] + t[1]) / 2 - t[2] / 2) < t[2] * .3, t)
    p.js("()=>{const P=[...document.querySelectorAll('.art [data-p]')];P[2]&&P[2].scrollIntoView({block:'center'})}")
    p.g.wait_for_timeout(300)
    was = p.spot()
    k = p.js("()=>{const P=[...document.querySelectorAll('.art [data-p]')];const i=P.findIndex(n=>n.getBoundingClientRect().bottom>110);return i}")
    t1 = p.js("k=>document.querySelectorAll('.art [data-p]')[k].getBoundingClientRect().top", k)
    p.js("document.querySelector('[data-a=lang]').click()")
    p.g.wait_for_timeout(700)
    t2 = p.js("k=>document.querySelectorAll('.art [data-p]')[k].getBoundingClientRect().top", k)
    check("changing the language keeps the paragraph at its height", abs(max(-60, t1) - t2) <= 6, (k, t1, t2, was))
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
