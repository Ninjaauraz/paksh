"""Counting from the browser to the private desk, on this computer only.
    py founder/test_end_to_end.py http://127.0.0.1:PORT      (a light copy built with "analytics": true and "count_url": "/count")
It starts its own desk with its own empty totals in a temporary folder, and ends it. Nothing is sent anywhere else."""
import http.client
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

B, HERE = sys.argv[1].rstrip("/"), Path(__file__).resolve().parent
bad, n = [], 0


def check(name, ok, info=""):
    global n
    n += 1
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "   -> %s" % str(info)[:500]))
    ok or bad.append(name)


with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    PORT = s.getsockname()[1]
tmp, word = tempfile.mkdtemp(prefix="paksh-desk-"), secrets.token_hex(12)
desk = subprocess.Popen(["node", str(HERE / "server.js"), "--port", str(PORT), "--private", tmp, "--collect", B, "--tidy", "0", "--site", os.environ.get("DESK_SITE", str(HERE.parent / "_site"))],
                        env={**os.environ, "DESK_FIRST_PASSPHRASE": word}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def ask(path, method="GET", body=None, **h):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=15)
    c.request(method, path, body, {"Host": h.pop("host", "127.0.0.1:%d" % PORT), **{k.replace("_", "-"): v for k, v in h.items()}})
    r = c.getresponse()
    t = r.read().decode("utf-8", "replace")
    c.close()
    return r.status, dict(r.getheaders()), t


sent, mode = [], {"m": "ok"}
T0 = time.time()
try:
    for _ in range(80):
        try:
            ask("/")
            break
        except OSError:
            time.sleep(.1)

    print("the door")
    me = "http://127.0.0.1:%d" % PORT
    for p in ("/figures?range=d7", "/founder.js", "/desk.js", "/private/totals.db", "/private/sign-in.json", "/server.js", "/../features.json", "/core.js"):
        st, _, t = ask(p)
        check("without signing in, %s gives nothing" % p, st in (401, 404) and not t, (st, t[:80]))
    st, h, t = ask("/")
    check("only the sign-in page is shown", st == 200 and "Passphrase" in t and "desk.js" not in t and h.get("X-Robots-Tag") == "noindex, nofollow" and h.get("Cache-Control") == "no-store")
    check("another name in the address bar is refused", ask("/", host="paksh.news")[0] == 421 and ask("/figures", host="evil.example:%d" % PORT)[0] == 421)
    check("a form on another website cannot sign in", ask("/sign-in", "POST", "p=" + word, Origin="https://evil.example")[0] == 403)
    check("a wrong passphrase is refused", ask("/sign-in", "POST", "p=wrong", Origin=me)[1].get("Location") == "/?wrong=1")
    st, h, _ = ask("/sign-in", "POST", "p=" + word, Origin=me)
    ck = h.get("Set-Cookie", "")
    check("the right one opens it, with a cookie scripts cannot read", st == 303 and "HttpOnly" in ck and "SameSite=Strict" in ck)
    cookie = ck.split(";")[0]
    check("a made-up cookie is refused", ask("/figures?range=d7", Cookie="desk=" + "0" * 64)[0] == 401)
    check("the passphrase itself is not stored", word not in Path(tmp, "sign-in.json").read_text())

    def figures(r="today", more=""):
        st, _, t = ask("/figures?range=%s%s" % (r, more), Cookie=cookie)
        return json.loads(t) if st == 200 else {"status": st}

    f = figures("d7")
    check("before anything is counted every figure is missing, not zero", f["none"] and all(x["how"] == "n" and "v" not in x for g in f["A"]["groups"] for x in g[1]), f.get("A"))
    check("wrong dates are refused", ask("/figures?range=custom&from=2027-05-01&to=2026-01-01", Cookie=cookie)[0] == 400)

    with sync_playwright() as p:
        b = p.chromium.launch()

        def reader(shift=0, store=None, **k):
            c = b.new_context(viewport={"width": 1280, "height": 900}, **k)
            c.add_init_script("window.__pakshCountTest=1;(()=>{const D=Date,s=%d;if(s){const N=function(...a){return a.length?new D(...a):new D(D.now()+s)};N.prototype=D.prototype;N.now=()=>D.now()+s;N.parse=D.parse;N.UTC=D.UTC;window.Date=N}})();if(!sessionStorage.__i)try{sessionStorage.__i=1;const s=%s;for(const k in s)localStorage.getItem(k)===null&&localStorage.setItem(k,s[k])}catch(e){}"
                              % (shift * 864e5, json.dumps({"paksh:tour": '{"v":1,"end":"skip"}', **(store or {})})))

            def answer(r):
                u = r.request.url
                if u.startswith(B + "/count"):
                    d = r.request.post_data
                    sent.append(json.loads(d))
                    if mode["m"] == "drop":
                        return r.abort()
                    for _ in range(2 if mode["m"] == "twice" else 1):
                        st, _, _ = ask("/count", "POST", d, Origin=B, User_Agent="Mozilla/5.0 test")
                    if mode["m"] == "lost answer":
                        return r.abort()
                    return r.fulfill(status=st, body="")
                r.continue_() if u.startswith(B) else r.abort()
            c.route("**/*", answer)
            g = c.new_page()
            g.set_default_timeout(6000)
            g.errs = []
            g.on("pageerror", lambda e: g.errs.append(str(e)))
            return c, g

        def go(g, path, w=500):
            g.goto(B + path)
            g.wait_for_timeout(w)

        def leave(g):       # the reader goes to another app
            g.evaluate("Object.defineProperty(document,'hidden',{get:()=>true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
            g.wait_for_timeout(350)
            g.evaluate("delete document.hidden")

        print("permission")
        c, g = reader(-2, {"paksh-consent": "granted"})
        go(g, "/?utm_source=instagram&utm_campaign=Launch%20Week")
        ids = g.evaluate("[...new Set([...document.querySelectorAll('a[data-s]')].map(a=>+a.dataset.s))]")
        go(g, "/story/%d" % ids[0])
        check("nothing is sent and the counting file is not fetched before permission; the earlier yes for Vercel does not count", not sent and not g.evaluate("!!window.PakshCount") and not g.evaluate("!!window.va"))
        go(g, "/?utm_source=instagram&utm_campaign=Launch%20Week")
        keys = g.evaluate("Object.keys(localStorage)")
        check("and nothing is remembered for it", not [k for k in keys if k.startswith("paksh:count")], keys)
        calm = g.evaluate("async L=>{for(const i of L){const t=await(await fetch('/story/'+i)).text();if(!/class=\"art[^>]*data-sens/.test(t))return i}}", ids[1:12])
        go(g, "/story/%d" % calm)
        g.wait_for_timeout(3300)
        check("the question comes once, below what is being read", g.locator("[data-consent]").count() == 1 and g.evaluate("document.querySelector('[data-consent]').getBoundingClientRect().top>innerHeight"))
        bt = g.evaluate("[...document.querySelectorAll('[data-consent] button')].map(b=>[b.textContent,getComputedStyle(b).backgroundColor,getComputedStyle(b).fontWeight])")
        check("yes and no look the same", len(bt) == 2 and bt[0][1:] == bt[1][1:], bt)
        go(g, "/?utm_source=instagram&utm_campaign=Launch%20Week")
        g.evaluate("localStorage.setItem('paksh-consent-count','granted')")
        go(g, "/?utm_source=instagram&utm_campaign=Launch%20Week", 900)
        day = [m for m in sent if m["e"] == "day"]
        check("after a yes the day is counted once, with source and campaign", len(day) == 1 and day[0]["f"]["source"] == "instagram" and day[0]["f"]["camp"] == "launch-week" and day[0]["f"]["gap"] == "new", day)

        print("a visit")
        g.evaluate("i=>document.querySelector('a[data-s=\"'+i+'\"]').click()", ids[0])
        g.wait_for_selector(".art")
        g.wait_for_timeout(500)
        mode["m"] = "twice"
        rep = g.locator("a[data-rep]").first
        rep.evaluate("a=>{a.addEventListener('click',e=>e.preventDefault());a.click()}")
        for _ in range(12):
            g.mouse.wheel(0, 900)
            g.wait_for_timeout(950)
        g.evaluate("document.querySelector('[data-a=save]').click()")
        g.wait_for_timeout(300)
        g.evaluate("history.back()")
        g.wait_for_timeout(700)
        g.evaluate("i=>document.querySelector('a[data-s=\"'+i+'\"]').click()", ids[1])
        g.wait_for_selector(".art")
        g.wait_for_timeout(600)
        mode["m"] = "ok"
        st = [m["f"] for m in sent if m["e"] == "story"]
        what = sorted(w for m in st if m["id"] == ids[0] for w in m["what"])
        check("the first story: opened, a report opened, read to the end, saved", what == ["finish", "save", "source", "view"], st)
        check("the next story is marked as such", any(m["id"] == ids[1] and "related" in m["what"] and "view" in m["what"] for m in st), st)
        mode["m"] = "drop"
        go(g, "/search?q=zzqxqq", 1200)
        leave(g)
        q = g.evaluate("JSON.parse(localStorage.getItem('paksh:count:q')||'[]').length")
        check("when the collector cannot be reached the messages wait", q > 0, q)
        mode["m"] = "lost answer"
        g.evaluate("dispatchEvent(new Event('online'))")
        g.wait_for_timeout(600)
        mode["m"] = "ok"
        go(g, "/", 900)
        leave(g)
        g.wait_for_timeout(500)
        check("and are delivered later", g.evaluate("JSON.parse(localStorage.getItem('paksh:count:q')||'[]').length") == 0)
        check("no script errors", not g.errs, g.errs)
        keep = c.storage_state()
        c.close()

        print("the same reader a day later, and somebody new today")
        c, g = reader(-1)
        g.goto(B + "/static/ui/search.js")
        g.evaluate("s=>s.forEach(x=>localStorage.setItem(x.name,x.value))", keep["origins"][0]["localStorage"])
        go(g, "/", 900)
        leave(g)
        d2 = [m for m in sent if m["e"] == "day"]
        check("counted as back after 1 day, still from Instagram", len(d2) == 2 and d2[1]["f"]["age"] == "1" and d2[1]["f"]["gap"] == "1" and d2[1]["f"]["source"] == "instagram", d2)
        before = len(sent)
        go(g, "/settings")
        g.evaluate("document.querySelector('[data-a=consent][data-x=a]')?.click()")
        if not g.evaluate("!!document.querySelector('[data-a=consent][data-x=a]')"):
            go(g, "/privacy")
            g.evaluate("document.querySelector('[data-a=consent][data-x=a]').click()")
        g.wait_for_timeout(300)
        k = g.evaluate("Object.keys(localStorage)")
        check("saying no again removes what was remembered for counting, and keeps the rest", not [x for x in k if x.startswith("paksh:count")] and "paksh:v1" in k and g.evaluate("localStorage.getItem('paksh-consent-count')") == "denied", k)
        before = len(sent)
        go(g, "/story/%d" % ids[2])
        leave(g)
        check("and nothing more is sent", len(sent) == before, sent[before:])
        c.close()
        c, g = reader(0, {"paksh-consent-count": "granted", "paksh:v1": json.dumps({"c": "A", "x": "A", "lang": "hi"})})
        go(g, "/", 900)
        leave(g)
        go(g, "/story/%d" % ids[3], 900)
        leave(g)
        c.close()
        c, g = reader(0, {"paksh-consent-count": "granted"}, user_agent="Mozilla/5.0")
        c.add_init_script("for(const m of ['getItem','setItem'])Storage.prototype[m]=()=>{throw new Error('blocked')}")
        x = len(sent)
        go(g, "/", 900)
        check("a browser that cannot remember is not counted, and the page works", len(sent) == x and g.locator("a[data-s]").count() > 5 and not g.errs, (sent[x:], g.errs))
        c.close()

        print("what left the browser")
        whole = json.dumps(sent, ensure_ascii=False)
        check("no searched words, no address, no name of a side", not re.search(r"zzqx|https?:|paksh\.news|\"(left|right|center|centre|lean)\"", whole), whole[:300])
        check("no number is used for two different things", len({(m["n"]) for m in sent}) == len({(m["n"], m["e"]) for m in sent}))
        two = [m for m in sent if sum(1 for i in ids if re.search(r"\b%d\b" % i, json.dumps(m))) > 1]
        check("no message names two stories", not two, two)

        print("what the desk makes of it")
        import sqlite3
        db = sqlite3.connect(str(Path(tmp, "totals.db")), timeout=10)
        db.execute("update open set at=at-3600000")
        db.commit()
        g7 = figures("custom", "&from=%s&to=%s" % tuple(time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800 - 86400 * i)) for i in (2, 0)))
        fig = {x["name"]: x for G in g7["A"]["groups"] for x in G[1]}
        check("two new readers", fig["New readers"]["v"] == 2, fig["New readers"])
        check("one reader day after the first", fig["Returning readers"]["v"] == 1, fig["Returning readers"])
        opened = len({(m["n"]) for m in sent if m["e"] == "story" and "view" in m["f"]["what"]})
        check("story views: each once, although some messages came twice", fig["Article views"]["v"] == opened, (fig["Article views"], opened))
        vis = len({m["n"] for m in sent if m["e"] == "visit"})
        check("visits: each once, although each was sent several times", fig["Visits"]["v"] == vis, (fig["Visits"], vis))
        check("where new readers came from", {x["key"]: x["v"] for x in g7["C"]["ch"]} == {"instagram": 1, "direct": 1}, g7["C"]["ch"])
        rows = db.execute("select day,name,bucket,n from counts").fetchall()
        check("the totals hold no message number and no time of day", not re.search(r"[a-f0-9]{24}", json.dumps(rows)) and db.execute("select count(*) from open").fetchone()[0] == 0)
        check("small figures are held back, not shown as zero", any(x.get("why", "").startswith("Out of") for G in g7["B"]["groups"] for x in G[1]), g7["B"]["groups"][0][1][:2])
        db.close()

        print("the desk's own page")
        c = b.new_context(viewport={"width": 1280, "height": 900})
        g = c.new_page()
        errs = []
        g.on("pageerror", lambda e: errs.append(str(e)))
        g.on("console", lambda m: m.type == "error" and errs.append(m.text))
        g.goto(me)
        g.fill("[name=p]", word)
        g.click("button")
        g.wait_for_selector(".fh")
        g.wait_for_selector(".ti h1")
        g.wait_for_selector(".ld", state="detached")
        for w in (1280, 390):
            g.set_viewport_size({"width": w, "height": 860})
            for v in "ABCDEF":
                for r in ("today", "yesterday", "d7", "d30", "d90"):
                    g.click("[data-range=%s]" % r)
                    g.click("[data-view=%s]" % v)
                    g.wait_for_selector("[data-range=%s][aria-pressed=true]" % r)
                g.wait_for_timeout(250)
                over = g.evaluate("document.documentElement.scrollWidth-innerWidth")
                txt = g.inner_text("#fdm")
                check("%d px, view %s: complete, nothing wider than the screen" % (w, v), over <= 1 and len(txt) > 60 and not re.search(r"NaN|undefined|Infinity|\[object", txt), (over, txt[:200]))
        g.click("text=Sign out")
        g.wait_for_selector("[name=p]")
        check("signing out closes it", ask("/figures?range=d7", Cookie=cookie)[0] == 200 and g.evaluate("fetch('/figures?range=d7').then(r=>r.status)") == 401)
        check("no errors on the page", not [e for e in errs if "401" not in e], errs)
        b.close()
    for _ in range(9):
        last = ask("/sign-in", "POST", "p=x", Origin=me)[0]
    check("after eight wrong passphrases it waits", last == 429, last)
finally:
    desk.terminate()
    out = desk.communicate(timeout=10)[0].decode("utf-8", "replace")
print("desk said:", out.strip()[-500:])
print("%d checks, %d failed, %d s" % (n, len(bad), time.time() - T0))
print("FAILED: " + "; ".join(bad) if bad else "ALL ASSERTIONS PASSED")
sys.exit(bool(bad))
