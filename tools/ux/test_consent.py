"""Permission to count visits, taken back in one tab, holds in all of them; and switched off means nothing at all (UX-04).
    py tools/ux/test_consent.py URL_ON URL_OFF [chromium|firefox|webkit]
URL_ON: a light copy built with "analytics": true and "count_url": "/count" (PAKSH_FEATURES names the file). URL_OFF: one built as released.
Counting messages are answered here. Nothing leaves the computer."""
import json
import sys
import urllib.error
import urllib.request
from playwright.sync_api import sync_playwright

ON, OFF, ENG = sys.argv[1].rstrip("/"), sys.argv[2].rstrip("/"), (sys.argv[3:] or ["chromium"])[0]
bad, n = [], 0


def check(name, ok, info=""):
    global n
    n += 1
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "   -> %s" % str(info)[:400]))
    ok or bad.append(name)


def launch(kind):
    import glob
    import os
    try:
        return kind.launch()
    except Exception:
        for f in sorted(glob.glob(os.path.expandvars("%LOCALAPPDATA%/ms-playwright/" + kind.name + "-*/" + {"firefox": "firefox/firefox.exe", "webkit": "Playwright.exe"}.get(kind.name, ""))), reverse=True):
            return kind.launch(executable_path=f)
        raise


class R:
    def __init__(s, b, base, store):
        s.b, s.sent, s.all, s.down, s.errs, s.out = base, [], [], False, [], []
        s.c = b.new_context(viewport={"width": 1280, "height": 900})
        s.c.add_init_script("window.__pakshCountTest=1;try{if(!localStorage.__i){localStorage.__i=1;const s=%s;for(const k in s)localStorage.setItem(k,s[k])}}catch(e){}" % json.dumps({"paksh:tour": '{"v":1,"end":"skip"}', **store}))
        s.c.route("**/*", s.answer)

    def answer(s, r):
        u = r.request.url
        s.all.append(u)
        if not u.startswith(s.b) and r.request.resource_type != "image":
            s.out.append(u)
        if u.startswith(s.b + "/count"):
            s.sent.append(json.loads(r.request.post_data))
            return r.abort() if s.down else r.fulfill(status=204, body="")
        r.continue_() if u.startswith(s.b) else r.abort()

    def tab(s, path):
        g = s.c.new_page()
        g.set_default_timeout(6000)
        g.on("pageerror", lambda e: s.errs.append(str(e)))
        g.goto(s.b + path)
        g.wait_for_timeout(900)
        return g


def act(g):
    """everything that is counted: reading, pressing, a second of use, and going to another app"""
    g.evaluate("""()=>{dispatchEvent(new Event('wheel'));document.querySelectorAll('[data-a=save]').forEach((b,i)=>i||b.click());const a=document.querySelector('a[data-s]');a&&a.click()}""")
    g.wait_for_timeout(1300)
    g.evaluate("Object.defineProperty(document,'hidden',{get:()=>true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
    g.wait_for_timeout(300)
    g.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));dispatchEvent(new Event('online'))")
    g.wait_for_timeout(300)


KEYS = "Object.keys(localStorage).filter(k=>k.startsWith('paksh:count')||k==='paksh:group')"
with sync_playwright() as pw:
    br = launch(getattr(pw, ENG))
    print("=== counting switched on, %s ===" % ENG)
    r = R(br, ON, {"paksh-consent-count": "granted"})
    one = r.tab("/")
    story = one.evaluate("+document.querySelector('.hm .uc').dataset.s")
    two, three = r.tab("/story/%d" % story), r.tab("/privacy")
    act(one)
    check("with permission, tabs count", len(r.sent) > 3, r.sent)
    r.down = True
    act(two)
    check("messages are waiting", two.evaluate("JSON.parse(localStorage.getItem('paksh:count:q')||'[]').length") > 0)
    r.down = False
    three.evaluate("document.querySelector('[data-a=consent][data-x=a]').click()")
    three.wait_for_timeout(400)
    x = len(r.sent)
    check("taken back in the third tab", three.evaluate("localStorage.getItem('paksh-consent-count')") == "denied" and not three.evaluate(KEYS), three.evaluate(KEYS))
    for g, name in ((one, "first"), (two, "second"), (three, "third")):
        act(g)
        check("the %s tab sends nothing more, also not what was waiting" % name, len(r.sent) == x, r.sent[x:])
    check("and none of them remembers anything for counting again", not one.evaluate(KEYS), one.evaluate(KEYS))
    three.evaluate("localStorage.setItem('paksh-consent-count','granted')")
    one.wait_for_timeout(500)
    act(one)
    check("permission given again holds in the other tabs too", len(r.sent) > x, len(r.sent))
    ids = [(m["n"], m["q"], m["e"]) for m in r.sent[x:]]
    check("and after stopping and starting nothing is counted twice", len(ids) == len(set(ids)) and sum(m["e"] == "story" and "save" in m["f"]["what"] for m in r.sent[x:]) <= 2, r.sent[x:])
    # a tab that slept and never got the message
    one.evaluate("localStorage.setItem('paksh-consent-count','denied')")
    x = len(r.sent)
    act(one)
    check("a tab that was asleep meanwhile looks for itself before sending", len(r.sent) == x and not one.evaluate(KEYS), (r.sent[x:], one.evaluate(KEYS)))
    three.evaluate("localStorage.setItem('paksh-consent-count','granted')")
    one.wait_for_timeout(400)
    three.evaluate("localStorage.clear()")
    one.wait_for_timeout(400)
    x = len(r.sent)
    act(one)
    act(two)
    check("clearing the browser's storage is a no", len(r.sent) == x and not one.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('paksh:count'))"), r.sent[x:])
    check("no errors", not r.errs, r.errs)
    r.c.close()

    print("=== as released: switched off, %s ===" % ENG)
    try:
        st = urllib.request.urlopen(OFF + "/static/ui/count.js").status
    except urllib.error.HTTPError as e:
        st = e.code
    check("the counting file is not part of the site", st == 404, st)
    old = {"paksh-consent": "granted", "paksh-consent-count": "granted", "paksh:count": '{"first":1,"last":2}', "paksh:count:q": '[{"v":1,"n":"x","q":0,"d":99999,"e":"day","f":{}}]', "paksh:group": "stable"}
    r = R(br, OFF, old)
    g = r.tab("/")
    check("what an earlier trial left behind is removed", not g.evaluate(KEYS), g.evaluate(KEYS))
    act(g)
    for p in ("/story/%d" % story, "/search?q=india", "/settings", "/privacy", "/saved", "/national"):
        g.goto(OFF + p)
        g.wait_for_timeout(500)
        act(g)
    off = [u for u in r.all if "/count" in u or "/_vercel" in u or "insights" in u or "supabase" in u or "google" in u and not u.startswith(OFF)]
    check("no counting, experiment or earlier measuring traffic on seven pages, an old yes changes nothing", not off, off)
    check("nothing but photographs is asked for outside the site", not r.out, r.out[:5])
    check("nobody is put in a group, no counting in the page", not g.evaluate(KEYS) and not g.evaluate("!!window.PakshCount||!!window.va"), g.evaluate(KEYS))
    check("no errors", not r.errs, r.errs)
    br.close()
print("\n%d checks, %d failed" % (n, len(bad)))
print("ALL ASSERTIONS PASSED" if not bad else "FAILED: " + "; ".join(bad))
raise SystemExit(1 if bad else 0)
