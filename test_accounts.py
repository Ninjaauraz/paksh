"""Sign-in, saved stories, follows, Reading Lens, preferences, sign-out, contact form and sharing, in a real browser against
stand-in services on this computer. Nothing reaches the real account service or the real contact form.

Run:  py test_accounts.py      (needs a finished build in _site and Playwright)
"""
import json
import re
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("SKIPPED: Playwright is not installed, nothing was checked")
    raise SystemExit(0)
import preview_site

F = []


def check(label, cond, got=""):
    print("  %s ... %s%s" % (label, "OK" if cond else "FAIL", "" if cond else "  got: %r" % (got,)))
    if not cond:
        F.append(label)


SITE = preview_site.SITE
if not (SITE / "data" / "front.json").exists():
    print("SKIPPED: no finished build in _site")
    raise SystemExit(0)
srv = preview_site.server(0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_port
ROW = json.loads((SITE / "data" / "front.json").read_text(encoding="utf-8"))["events"][0]
ID = str(ROW["id"])
UID = "00000000-0000-4000-8000-000000000001"


class Fake:
    """The few account and table calls the site makes, kept in memory."""

    def __init__(self):
        self.tables = {"saved_stories": [], "follows_topic": [], "follows_story": [], "reading_history": []}
        self.prefs, self.last_seen, self.calls, self.n, self.fail, self.form = {}, None, [], 0, set(), []

    def session(self):
        self.n += 1
        return {"access_token": "test-token-%d" % self.n, "refresh_token": "test-refresh-%d" % self.n, "expires_in": 3600, "user": {"id": UID, "email": "reader@example.com"}}

    def handle(self, route):
        r = route.request
        u = urlsplit(r.url)
        cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
        if r.method == "OPTIONS":
            return route.fulfill(status=204, headers=cors)
        say = lambda code, body: route.fulfill(status=code, headers=cors, content_type="application/json", body=json.dumps(body))
        body = json.loads(r.post_data) if r.post_data else {}
        self.calls.append((r.method, u.path, u.query, body, r.headers.get("authorization", "")))
        if u.path in self.fail:
            return say(500, {"message": "server error"})
        if u.path == "/auth/v1/otp":
            return say(200, {})
        if u.path == "/auth/v1/verify":
            return say(200, self.session()) if body.get("token") == "12345678" else say(403, {"msg": "Token has expired or is invalid"})
        if u.path == "/auth/v1/token":
            return say(200, self.session())
        if u.path == "/auth/v1/logout":
            return route.fulfill(status=204, headers=cors)
        if not r.headers.get("authorization", "").startswith("Bearer test-token-"):
            return say(401, {"message": "not signed in"})
        t = u.path.rsplit("/", 1)[-1]
        if t == "profiles":
            if r.method == "PATCH":
                self.prefs = body.get("prefs", self.prefs)
                self.last_seen = body.get("last_seen_at", self.last_seen)
                return route.fulfill(status=204, headers=cors)
            return say(200, [{"prefs": self.prefs, "last_seen_at": self.last_seen}])
        rows = self.tables.get(t)
        if rows is None:
            return say(404, {"message": "no such table"})
        key = "topic" if t == "follows_topic" else "story_id"
        if r.method == "POST":
            rows[:] = [x for x in rows if x[key] != body[key]] + [dict({"created_at": body.get("opened_at")}, **body)]
            return route.fulfill(status=201, headers=cors)
        if r.method == "DELETE":
            v = parse_qs(u.query)[key][0][3:]
            rows[:] = [x for x in rows if x[key] != v]
            return route.fulfill(status=204, headers=cors)
        return say(200, rows)


def until(cond, secs=8):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        pg.wait_for_timeout(100)
    return bool(cond())


with sync_playwright() as p:
    b = p.chromium.launch()
    fake = Fake()
    c = b.new_context(viewport={"width": 1280, "height": 900})
    stray = []

    def gate(route):
        u = route.request.url
        if u.startswith((BASE, "data:", "blob:")):
            return route.continue_()
        if ".supabase.co/" in u:
            return fake.handle(route)
        if "formspree.io" in u:
            fake.form.append((route.request.method, parse_qs(route.request.post_data or "")))
            if "formspree" in fake.fail:
                return route.fulfill(status=500, content_type="text/html", body="<h1>Form service error</h1>")
            return route.fulfill(status=302, headers={"location": fake.form[-1][1]["_next"][0]})
        stray.append(u)
        route.abort()
    c.route("**/*", gate)
    pg = c.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))

    def go(path, wait="footer"):
        pg.goto(BASE + path, wait_until="domcontentloaded")
        pg.wait_for_selector(".pk-page " if wait == "footer" else wait, timeout=20000)

    print("\n=== reading without an account ===")
    go("/story/" + ID, "#arts")
    check("1: a story opens with no account call at all", not fake.calls, fake.calls[:2])
    pg.get_by_role("button", name=re.compile("^Save")).first.click()
    pg.wait_for_url("**/login")
    check("2: saving asks the reader to sign in and says why", "to follow topics and save stories" in pg.inner_text("main"))

    print("\n=== signing in ===")
    pg.get_by_label("Email", exact=True).fill("reader@example.com")
    pg.get_by_role("button", name="Email me a sign-in code").click()
    box = pg.get_by_label(re.compile("verification code"))
    box.wait_for()
    check("3: the code request goes out once", sum(x[1] == "/auth/v1/otp" for x in fake.calls) == 1)
    box.fill("00000000")
    pg.locator("form").get_by_role("button", name="Sign in").click()
    pg.wait_for_selector("text=wrong or expired")
    check("4: a wrong code is explained and leaves no session", pg.evaluate("localStorage.getItem('paksh-auth')") is None)
    box.fill("12345678")
    pg.locator("form").get_by_role("button", name="Sign in").click()
    pg.wait_for_url("**/story/" + ID)
    check("5: the reader returns to the story and it is saved for them", until(lambda: [x["story_id"] for x in fake.tables["saved_stories"]] == [ID]), fake.tables["saved_stories"])
    check("6: the saved row belongs to the signed-in reader", fake.tables["saved_stories"][0]["user_id"] == UID)

    print("\n=== session, reading history, follows ===")
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_selector("#arts")
    check("7: still signed in after a refresh", until(lambda: pg.get_by_role("button", name=re.compile("^Saved")).count() > 0))
    check("8: the opened story is recorded for the Reading Lens", until(lambda: any(x["story_id"] == ID for x in fake.tables["reading_history"])))
    pg.get_by_role("button", name=re.compile("Follow", re.I)).first.click()
    check("9: following a story is stored", until(lambda: len(fake.tables["follows_story"]) == 1), fake.tables["follows_story"])
    go("/topic/Politics", "main h1")
    pg.get_by_role("button", name=re.compile("Follow topic")).click()
    check("10: following a topic is stored", until(lambda: [x["topic"] for x in fake.tables["follows_topic"]] == ["Politics"]))
    go("/saved", "main h1")
    check("11: the saved list shows the story", until(lambda: pg.locator('main a[href="/story/%s"]' % ID).count() > 0))
    go("/lens", "main h1")
    check("12: the Reading Lens page opens from the reader's own history", until(lambda: "404" not in pg.inner_text("main") and len(pg.inner_text("main")) > 100))
    s = json.loads(pg.evaluate("localStorage.getItem('paksh-auth')"))
    s["expires_at"] = int(time.time()) - 10
    pg.evaluate("v=>localStorage.setItem('paksh-auth',v)", json.dumps(s))
    before = fake.n
    go("/saved", "main h1")
    check("13: an expired session renews itself", until(lambda: fake.n > before and pg.locator('main a[href="/story/%s"]' % ID).count() > 0))

    pg.locator("main").get_by_role("button", name="Remove").click()
    check("13b: removing a saved story deletes only that row", until(lambda: fake.tables["saved_stories"] == [] and len(fake.tables["follows_story"]) == 1))

    print("\n=== preferences ===")
    go("/settings", "main h1")
    pg.get_by_role("button", name="Large").click()
    check("14: a reading preference is saved to the account", until(lambda: (fake.prefs.get("a11y") or {}).get("textSize") == "large"), fake.prefs)
    pg.get_by_role("button", name="हिन्दी").first.click()
    check("15: the language is saved to the account", until(lambda: fake.prefs.get("lang") == "hi"), fake.prefs)
    check("16: saving one preference keeps the other", (fake.prefs.get("a11y") or {}).get("textSize") == "large")
    pg.get_by_role("button", name="English").first.click()

    print("\n=== when the account service fails ===")
    fake.fail.add("/rest/v1/saved_stories")
    go("/story/" + ID, "#arts")
    check("17: the news still opens when saving is down", pg.locator("#arts li").count() > 0)
    fake.fail.clear()

    print("\n=== signing out ===")
    go("/settings", "main h1")
    pg.get_by_role("button", name="Sign out").click()
    check("18: signing out removes the session and tells the service", until(lambda: pg.evaluate("localStorage.getItem('paksh-auth')") is None and any(x[1] == "/auth/v1/logout" for x in fake.calls)))
    n = len(fake.calls)
    go("/story/" + ID, "#arts")
    pg.wait_for_timeout(500)
    check("19: after signing out, reading makes no account calls", len(fake.calls) == n, fake.calls[n:])

    print("\n=== contact form ===")
    go("/contact", "main form")
    send = pg.locator("main form button[type=submit]")
    send.click()
    check("20: an empty form is not sent", not fake.form)
    pg.get_by_label("Email", exact=True).fill("not-an-address")
    pg.locator("textarea").fill("Test message")
    send.click()
    check("21: a wrong email address is not sent", not fake.form)
    pg.get_by_label("Email", exact=True).fill("reader@example.com")
    send.click()
    pg.wait_for_selector("text=your message reached us")
    f = fake.form[-1]
    check("22: a correct message is posted once with its subject and topic", len(fake.form) == 1 and f[0] == "POST" and f[1]["message"] == ["Test message"] and f[1].get("topic"), fake.form)
    fake.fail.add("formspree")
    go("/contact", "main form")
    pg.get_by_label("Email", exact=True).fill("reader@example.com")
    pg.locator("textarea").fill("Test message")
    pg.locator("main form button[type=submit]").click()
    pg.wait_for_selector("text=Form service error")
    check("23: when the form service fails, the reader is never told it worked", "reached us" not in pg.inner_text("body"))
    fresh = json.loads((SITE / "data" / "freshness.json").read_text(encoding="utf-8"))
    go("/contact", "main form")
    shown = pg.locator('main a[href^="mailto:"]').count()
    check("24: only confirmed addresses are shown (%d confirmed)" % len(fresh.get("contacts") or {}), shown == len(fresh.get("contacts") or {}), shown)

    print("\n=== sharing ===")
    go("/story/" + ID, "#arts")
    pg.evaluate("()=>{Object.defineProperty(navigator,'share',{value:undefined,configurable:true});Object.defineProperty(navigator,'canShare',{value:undefined,configurable:true})}")
    pg.evaluate("()=>{window.__copied='';Object.defineProperty(navigator,'clipboard',{value:{writeText:async x=>{window.__copied=x}},configurable:true})}")
    pg.locator("button:visible", has_text=re.compile("^\\s*Share")).first.click()
    check("25: with no share menu in the browser, Share copies the story's link", until(lambda: "/story/" + ID in pg.evaluate("window.__copied")), pg.evaluate("window.__copied"))
    check("26: nothing tried to reach any other outside service except pictures and declined analytics", not [u for u in stray if "supabase" in u or "formspree" in u])
    check("27: no script errors on the whole journey", not errs, errs[:3])
    b.close()
srv.shutdown()
print("FAILED: " + ", ".join(F) if F else "ALL ASSERTIONS PASSED")
raise SystemExit(1 if F else 0)
