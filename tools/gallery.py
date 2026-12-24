"""gallery.py - pictures of the finished build at phone, tablet and desktop size, plus layout checks.  py tools/gallery.py OUTFOLDER"""
import json
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_site

OUT = Path(sys.argv[1])
srv = preview_site.server(0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_port
L = lambda n: json.loads((preview_site.SITE / "data" / n).read_text(encoding="utf-8"))
big = max(L("events.json")["events"], key=lambda e: e.get("source_count") or 0)["id"]
line = L("storylines.json")["storylines"][0]["id"]
PAGES = {"home": "/", "home-hi": "/?lang=hi", "home-hindi-media": "/?lang=hi&feed=hindi-media", "story": "/story/%s" % big, "story-hi": "/story/%s?lang=hi" % big,
         "gaps": "/blindspot", "gaps-hi": "/blindspot?lang=hi", "search": "/search?q=the+hindu", "publication": "/source/the_hindu", "topic": "/topic/Politics",
         "storyline": "/storyline/%s" % line, "contact": "/contact", "privacy": "/privacy", "login": "/login", "missing": "/no-such-page"}
SIZES = {"phone": (390, 844), "tablet": (820, 1180), "desktop": (1440, 900)}
bad = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for size, (w, h) in SIZES.items():
        c = b.new_context(viewport={"width": w, "height": h}, is_mobile=size != "desktop", has_touch=size != "desktop")
        c.route("**/*", lambda r: r.abort() if any(x in r.request.url for x in ("supabase", "formspree", "insights", "google")) else r.continue_())
        pg = c.new_page()
        pg.on("pageerror", lambda e: bad.append(("script error", str(e)[:120])))
        for name, path in PAGES.items():
            pg.goto(BASE + path + ("&" if "?" in path else "?") * ("lang=" not in path) + "lang=en" * ("lang=" not in path), wait_until="domcontentloaded")
            pg.wait_for_function("()=>document.querySelector('.pk-page') && !document.querySelector('.skel')" if name != "missing" else "()=>true", timeout=30000)
            pg.wait_for_timeout(2200 if name in ("home", "search", "topic", "home-hi") else 700)
            m = pg.evaluate("""()=>({over:document.documentElement.scrollWidth-document.documentElement.clientWidth,h1:document.querySelectorAll('h1').length,
              alt:[...document.images].filter(i=>!i.hasAttribute('alt')).length})""")
            if m["over"] > 0 or m["h1"] != 1 or m["alt"]:
                bad.append((size, name, m))
            if pg.get_by_role("button", name="Decline").count():
                pg.get_by_role("button", name="Decline").click()
            pg.screenshot(path=str(OUT / ("%s-%s.jpg" % (name, size))), type="jpeg", quality=62)
        if size == "phone":
            pg.goto(BASE + PAGES["story"] + "?lang=en", wait_until="domcontentloaded")
            pg.wait_for_selector("#arts")
            pg.get_by_role("button", name="Comparison card").click()
            pg.wait_for_timeout(1200)
            pg.screenshot(path=str(OUT / "comparison-card-phone.jpg"), type="jpeg", quality=62)
        c.close()
    b.close()
print(len(list(OUT.glob("*.jpg"))), "pictures; problems:", bad or "none")
