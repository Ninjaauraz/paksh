"""An app installed before the move to Cloudflare, tested with the files that were really published then.

    py tools/ux/test_old_app.py NEW_SITE [chromium|webkit|firefox] [OLD_COMMIT] [PORT]

NEW_SITE: a small site made by small_site.py (with share pictures). The old edition is read from Git (default 9bdaff9529, 2 January 2027) and served with
its own vercel.json. Then the same address is answered by tools/cloudflare's build of NEW_SITE, while the reader's browser profile stays the same."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import small_site

ROOT = small_site.ROOT
NEW, ENG = Path(sys.argv[1]).resolve(), sys.argv[2] if len(sys.argv) > 2 else "chromium"
OLD, PORT = sys.argv[3] if len(sys.argv) > 3 else "9bdaff9529", int(sys.argv[4]) if len(sys.argv) > 4 else 8831
URL, bad = "http://127.0.0.1:%d" % PORT, 0
git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, encoding="utf-8").stdout


def ok(name, good, got=""):
    global bad
    bad += not good
    print("  [%s] %s%s" % ("PASS" if good else "FAIL", name, "" if good and not got else "   -> %s" % (got,)), flush=True)


def serve(*cmd):
    p = subprocess.Popen(list(map(str, cmd)), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try:
            urllib.request.urlopen(URL + "/manifest.webmanifest").read()
            return p
        except OSError:
            time.sleep(0.1)
    raise SystemExit("the server did not start")


def old_site(dst):
    """Everything of that edition but the share pictures and most stories."""
    L = git("ls-tree", "-r", "--name-only", OLD, "--", "_site/static", "_site/data/ui", "_site/national.html", "_site/saved.html", "_site/settings.html", "_site/index.html", "_site/404.html",
            "_site/vercel.json", "_site/manifest.webmanifest", "_site/data/freshness.json", "_site/data/sources.json").split()
    small_site.take(OLD, dst, [p[6:] for p in L if "/static/og/" not in p])
    h = json.loads((dst / "data/ui/home.json").read_text(encoding="utf-8"))["rows"]
    small_site.take(OLD, dst, [f % r["i"] for r in h for f in ("data/events/%d.json", "story/%d.html")])
    return [r["i"] for r in h]


with tempfile.TemporaryDirectory(prefix="pk-old-", ignore_cleanup_errors=True) as t, sync_playwright() as p:
    t = Path(t)
    was = old_site(t / "old")
    now = json.loads((NEW / "data/ui/home.json").read_text(encoding="utf-8"))["rows"]
    have = {int(f.stem) for f in (NEW / "data/events").glob("*.json")}
    both, left = [i for i in was if i in have], [i for i in was if i not in have]
    if not (NEW / "vercel.json").is_file():          # build_light.py writes the rules of the new program itself
        small_site.take("HEAD", NEW, ["vercel.json"])
    csp = json.loads((NEW / "vercel.json").read_text(encoding="utf-8"))["routes"]
    csp = next(r["headers"]["Content-Security-Policy"] for r in csp if "Content-Security-Policy" in r.get("headers", {}))
    ok("the security header of the last edition still fits the new pages", csp == (NEW / "csp.txt").read_text(encoding="utf-8"))
    r = subprocess.run([sys.executable, str(ROOT / "tools/cloudflare/build.py"), str(NEW), str(t / "cf")], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit("build.py: " + (r.stdout + r.stderr)[-600:])
    inc = json.loads((t / "cf/_routes.json").read_text(encoding="utf-8"))
    print("  the script is asked for: %s" % inc["include"])
    sv = serve(sys.executable, ROOT / "tools/ux/serve_routes.py", t / "old", PORT)
    kind = getattr(p, ENG)
    exe = {} if Path(kind.executable_path).is_file() else {"executable_path": small_site.program(ENG)}

    def app():
        c = kind.launch_persistent_context(str(t / "profile"), viewport={"width": 390, "height": 844}, locale="en-IN", **exe)
        c.route("**/*", lambda q: q.continue_() if q.request.url.startswith((URL, "data:", "blob:")) else q.abort())
        return c

    def go(g, path):
        g.goto(URL + path)
        g.wait_for_function("!document.documentElement.classList.contains('nojs')")
        g.wait_for_timeout(500)
    later = "m=>{const o=Date.now;Date.now=()=>o()+m*6e4;document.dispatchEvent(new Event('visibilitychange'))}"
    ids = "[...document.querySelectorAll('main a[data-s]')].map(n=>+n.dataset.s)"
    line = "(document.querySelector('.ban')||{textContent:''}).textContent"
    try:
        print("=== the old app on the old host (%s, %s) ===" % (ENG, OLD))
        c = app()
        home = c.pages[0]
        go(home, "/")
        home.evaluate("localStorage.setItem('paksh:tour','{\"v\":1,\"end\":\"skip\"}')")
        go(home, "/story/%d" % both[0])
        home.evaluate("document.querySelector('[data-a=save]').click()")
        home.evaluate("()=>{const s=JSON.parse(localStorage.getItem('paksh:v1'));s.p=Object.assign({},s.p,{size:120});s.recent=['bihar'];localStorage.setItem('paksh:v1',JSON.stringify(s))}")
        mine = home.evaluate("localStorage.getItem('paksh:v1')")
        ok("a story is saved, the text size changed", json.loads(mine)["saved"] == [both[0]], json.loads(mine)["saved"])
        ok("no service worker is registered", home.evaluate("(async()=>navigator.serviceWorker?(await navigator.serviceWorker.getRegistrations()).length:0)()") == 0)
        go(home, "/")
        home.wait_for_timeout(600)
        story, section, same = c.new_page(), c.new_page(), c.new_page()
        go(story, "/story/%d" % left[0])
        go(section, "/national")
        go(same, "/story/%d" % both[0])
        sv.kill()
        sv.wait()
        sv = serve("node", ROOT / "tools/cloudflare/serve.mjs", t / "cf", PORT)
        print("=== the same address, now answered by Cloudflare; the app was left open ===")
        for g in (home, story, section, same):
            g.evaluate(later, 11)
        home.wait_for_timeout(1500)
        ok("homepage left open: the old app offers the news", "New reporting" in home.evaluate(line), home.evaluate(line))
        home.evaluate("document.querySelector('.ban button').click()")
        home.wait_for_timeout(1500)
        ok("and shows today's stories when asked", home.evaluate(ids)[0] == now[0]["i"], home.evaluate(ids)[:3])
        home.evaluate("i=>document.querySelector('main a[data-s=\"'+i+'\"]').click()", now[1]["i"])
        home.wait_for_selector(".art")
        ok("a story opens from there", home.url.endswith("/story/%d" % now[1]["i"]))
        ok("a story that is gone: the old app takes it away", story.evaluate("!document.querySelector('.art')"), story.evaluate("document.querySelector('main').textContent.trim().slice(0,70)"))
        ok("a section page left open stays as it was and says nothing (the worst case)", section.evaluate("document.querySelectorAll('main a[data-s]').length>5") and not section.evaluate(line))
        ok("a story that is still there stays", same.evaluate("!!document.querySelector('.art')"))
        section.evaluate("document.querySelector('a[href=\"/\"]').click()")
        section.wait_for_timeout(1200)
        ok("its first step to another page brings today's stories", section.evaluate(ids)[0] == now[0]["i"], section.evaluate(ids)[:3])
        print("=== closed and opened again ===")
        c.close()
        c = app()
        g = c.pages[0]
        errs = []
        g.on("pageerror", lambda e: errs.append(str(e)))
        go(g, "/")
        ok("the new version runs, without anything the reader must do", g.evaluate("!!document.querySelector('.hm[data-ed]')") and g.evaluate("document.querySelector('script[src*=\"app.js\"]').src").split("?")[1] != "v=c982cc9f4d")
        ok("today's stories", g.evaluate(ids)[0] == now[0]["i"], g.evaluate(ids)[:3])
        s, m = json.loads(g.evaluate("localStorage.getItem('paksh:v1')")), json.loads(mine)
        ok("saved story, view, language, text size and searches are all there", all(s.get(k) == m.get(k) for k in ("saved", "x", "lang", "p", "recent")), {k: s.get(k) for k in ("saved", "x", "recent")})
        go(g, "/saved")
        g.wait_for_timeout(800)
        ok("and the saved story is shown", g.evaluate("i=>!!document.querySelector('main a[href=\"/story/'+i+'\"]')", both[0]))
        go(g, "/story/%d" % both[0])
        ok("and opens", g.evaluate("!!document.querySelector('.art[data-fp]')"))
        ok("no errors", not errs, errs)
        c.close()
    finally:
        sv.kill()
print("FAILED" if bad else "ALL ASSERTIONS PASSED")
raise SystemExit(bad > 0)
