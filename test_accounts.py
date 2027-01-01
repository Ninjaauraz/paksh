"""Sign-in, saved stories, follows, Reading Lens and sign-out, in a real browser against
stand-in services on this computer. Nothing reaches the real account service or the real contact form.
The form, sharing and settings themselves are tested in tools/ux/test_reader.py.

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
if json.loads((Path(__file__).resolve().parent / "features.json").read_text(encoding="utf-8")).get("accounts_retired") is not False:
    print("SKIPPED: reader accounts are retired (features.json). tools/ux/test_next.py checks that nothing of them is left")
    raise SystemExit(0)
if not (SITE / "account.html").exists():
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
        pg.wait_for_selector(wait, timeout=20000)
        if pg.evaluate("document.documentElement.classList.contains('pk')"):
            pg.wait_for_selector("html:not(.nojs):not(.wt)", state="attached", timeout=20000)

    def act(name, x=None):
        pg.locator('[data-a="%s"]%s:visible' % (name, '[data-x="%s"]' % x if x else "")).first.click()

    local = lambda: json.loads(pg.evaluate("localStorage.getItem('paksh:v1')") or "{}")
    token = lambda: pg.evaluate("localStorage.getItem('paksh-auth')")

    print("\n=== reading without an account ===")
    go("/story/" + ID, "main h1")
    act("save")
    check("1: a story opens and is saved on this device with no account call at all", until(lambda: [str(x) for x in local().get("saved", [])] == [ID]) and not fake.calls, fake.calls[:2])
    go("/lens", "main h1")
    check("2: the Reading Lens asks for sign-in and shows nothing private", "sign in" in pg.inner_text("main").lower() and not fake.calls)

    print("\n=== signing in, from Settings ===")
    go("/settings", "main h1")
    pg.locator('main a[href="/login"]').click()
    pg.wait_for_url("**/login")
    pg.get_by_label("Email", exact=True).fill("reader@example.com")
    pg.get_by_role("button", name="Email me a sign-in code").click()
    box = pg.get_by_label(re.compile("verification code"))
    box.wait_for()
    check("3: the code request goes out once", sum(x[1] == "/auth/v1/otp" for x in fake.calls) == 1)
    box.fill("00000000")
    pg.locator("form").get_by_role("button", name="Sign in").click()
    pg.wait_for_selector("text=wrong or expired")
    check("4: a wrong code is explained and leaves no session", token() is None)
    box.fill("12345678")
    pg.locator("form").get_by_role("button", name="Sign in").click()
    pg.wait_for_url(re.compile("/$"))
    check("5: a right code signs the reader in and opens the news", until(lambda: token() is not None))

    print("\n=== session, reading history, saving, follows ===")
    go("/story/" + ID, "main h1")
    check("6: the opened story is recorded for the Reading Lens", until(lambda: [x["story_id"] for x in fake.tables["reading_history"]] == [ID]), fake.tables["reading_history"])
    act("save")
    check("7: Save works at once", until(lambda: not local().get("saved")))
    act("save")
    check("8: ... and reaches the reader's own account", until(lambda: [(x["story_id"], x["user_id"]) for x in fake.tables["saved_stories"]] == [(ID, UID)]), fake.tables["saved_stories"])
    pg.locator('[data-a="follow"]').wait_for()
    act("follow")
    check("9: following a story is stored", until(lambda: len(fake.tables["follows_story"]) == 1), fake.tables["follows_story"])
    go("/topic/Politics", "main h1")
    pg.locator('[data-a="followT"]').wait_for()
    act("followT")
    check("10: following a topic is stored", until(lambda: [x["topic"] for x in fake.tables["follows_topic"]] == ["Politics"]))
    pg.evaluate("()=>{const s=JSON.parse(localStorage.getItem('paksh:v1'));s.saved=[];localStorage.setItem('paksh:v1',JSON.stringify(s))}")
    go("/saved", "main h1")
    check("11: stories saved in the account are shown on another device", until(lambda: pg.locator('main a[href="/story/%s"]' % ID).count() > 0))
    go("/lens", "main h1")
    check("12: the Reading Lens page opens from the reader's own history", until(lambda: "404" not in pg.inner_text("main") and len(pg.inner_text("main")) > 100))
    s = json.loads(token())
    s["expires_at"] = int(time.time()) - 10
    pg.evaluate("v=>localStorage.setItem('paksh-auth',v)", json.dumps(s))
    before = fake.n
    go("/saved", "main h1")
    check("13: an expired session renews itself", until(lambda: fake.n > before and pg.locator('main a[href="/story/%s"]' % ID).count() > 0))
    go("/story/" + ID, "main h1")
    act("save")
    until(lambda: local().get("saved"))
    act("save")
    check("14: removing a saved story deletes only that row", until(lambda: fake.tables["saved_stories"] == [] and len(fake.tables["follows_story"]) == 1))

    print("\n=== when the account service fails ===")
    fake.fail.add("/rest/v1/saved_stories")
    go("/story/" + ID, "main h1")
    act("save")
    check("15: the news opens and Save still works on this device when the account service is down", until(lambda: [str(x) for x in local().get("saved", [])] == [ID]))
    fake.fail.clear()

    print("\n=== signing out ===")
    go("/account", "main h1")
    pg.get_by_role("button", name="Sign out").first.click()
    check("16: signing out removes the session and tells the service", until(lambda: token() is None and any(x[1] == "/auth/v1/logout" for x in fake.calls)))
    n = len(fake.calls)
    go("/story/" + ID, "main h1")
    pg.wait_for_timeout(500)
    check("17: after signing out, reading makes no account calls", len(fake.calls) == n, fake.calls[n:])

    print("\n=== contact ===")
    fresh = json.loads((SITE / "data" / "freshness.json").read_text(encoding="utf-8"))
    go("/contact", "main form")
    shown = pg.locator('main a[href^="mailto:"]').count()
    check("18: only confirmed addresses are shown (%d confirmed)" % len(fresh.get("contacts") or {}), shown == len(fresh.get("contacts") or {}), shown)
    check("19: nothing was sent to the contact form in these tests", not fake.form)
    check("20: no script errors on the whole journey", not errs, errs[:3])
    b.close()
srv.shutdown()
print("FAILED: " + ", ".join(F) if F else "ALL ASSERTIONS PASSED")
raise SystemExit(1 if F else 0)
