"""test_publish_guard.py - what the last check before publishing stops. Throw-away Git repositories; no network."""
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import live
import publish_guard as g

BAD = []
TMP = Path(tempfile.mkdtemp(prefix="paksh_guard_"))
A, B = TMP / "a", TMP / "b.git"
S = A / "_site"
NOW = datetime.now(timezone.utc)


def check(label, ok, extra=""):
    print("  %s ... %s %s" % (label, "OK" if ok else "FAIL", "" if ok else str(extra)[:600]))
    if not ok:
        BAD.append(label)


def git(*a, cwd=A):
    r = subprocess.run(["git", *a], cwd=str(cwd), capture_output=True, text=True)
    assert r.returncode == 0, (a, r.stderr)
    return r.stdout.strip()


def put(rel, text):
    p = A / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text) if isinstance(text, bytes) else p.write_text(text, encoding="utf-8")


def holds(held, released=()):
    put("editorial_holds.json", json.dumps({"holds": [{"id": i, "reason": "SECRET-REASON"} for i in held], "released": [{"id": i} for i in released]}))


def commit(msg, *paths):
    git("add", "-A", "--", *(paths or (".",)))
    git("commit", "-q", "-m", msg)


def built():
    """What a finished export leaves."""
    ids = [p.stem for p in (S / "story").glob("*.html")]
    put("_site/data/freshness.json", json.dumps({"event_count": len(ids)}))
    g.write_receipt(A, g.source_state(A))


def story(i, page="<p>", data=None):
    put("_site/story/%d.html" % i, page)
    put("_site/data/events/%d.json" % i, json.dumps(data if data is not None else {"id": i}))


def drop(i):
    (S / ("story/%d.html" % i)).unlink(), (S / ("data/events/%d.json" % i)).unlink()


def look(held=(29506, 30931)):
    return g.held_in_site(A, set(held))


def remote():
    return git("rev-parse", "main", cwd=B)


def deploy(text=None, build=True):
    lines.clear()
    if text:
        put("_site/index.html", "<p>%s</p>" % text)
    if build:
        built()
    return live._deploy()


def raises(f):
    try:
        f()
    except RuntimeError as e:
        return str(e)
    return ""


lines = []
try:
    A.mkdir()
    git("init", "-q", "--bare", "-b", "main", str(B), cwd=TMP)
    git("init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.autocrlf", "true"), ("core.safecrlf", "false")):
        git("config", k, v)
    git("remote", "add", "origin", str(B))
    put(".gitattributes", "* text=auto\n")
    put("code.py", "x = 1\n")
    put("static/app.js", "1\n")
    put("photos_blocked.txt", "https://x/1.jpg 1\nhttps://x/2.jpg 2\n")
    put(".gitignore", ".release-approved\n.release-history.jsonl\n.site-receipt.json*\n.holds-known.json*\n*.log\n")
    for n in ("index.html", "404.html", "sitemap.xml"):
        put("_site/" + n, "<p>home</p>")
    put("_site/vercel.json", "{}")
    put("_site/data/events.json", "[]")
    story(34078)
    commit("start")
    git("push", "-q", "-u", "origin", "main")

    print("SEC-01 the hold list and the public version it is compared with")
    check("no hold list: refused", len(g.hold_list_problems(A)[1]) == 1)
    holds([29506, 30931])
    check("the very first hold list is accepted", g.hold_list_problems(A) == ({29506, 30931}, []), g.hold_list_problems(A))
    check("an unknown public version: refused", len(g.hold_list_problems(A, "origin/nothing")[1]) == 1)
    commit("holds", "editorial_holds.json")
    git("push", "-q")
    check("normal: fine", g.hold_list_problems(A) == ({29506, 30931}, []))
    put("editorial_holds.json", "{ damaged")
    check("damaged here: refused", len(g.hold_list_problems(A)[1]) == 1)
    holds([29506])
    held, bad = g.hold_list_problems(A)
    check("a hold that vanished: refused, and still searched for", any("30931" in x for x in bad) and 30931 in held, (held, bad))
    holds([29506], [30931])
    check("a proper release: fine", g.hold_list_problems(A) == ({29506}, []))
    holds([29506, 30931])
    first = git("rev-parse", "HEAD")
    for name, text in (("damaged", "{ x"), ("no list in it", '{"holds": 3}')):
        put("editorial_holds.json", text)
        commit("t", "editorial_holds.json")
        broken = git("rev-parse", "HEAD")
        git("reset", "-q", "--hard", first)
        check("the public list is %s: refused" % name, len(g.hold_list_problems(A, broken)[1]) == 1)
    git("rm", "-q", "editorial_holds.json")
    git("commit", "-q", "-m", "t")
    gone = git("rev-parse", "HEAD")
    git("reset", "-q", "--hard", first)
    check("the public list has disappeared: refused, this is not first use", len(g.hold_list_problems(A, gone)[1]) == 1)
    check("the public version is asked for, not assumed", g.baseline(A) == remote())
    git("clone", "-q", str(B), str(TMP / "other"), cwd=TMP)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
        git("config", k, v, cwd=TMP / "other")
    git("commit", "-q", "--allow-empty", "-m", "elsewhere", cwd=TMP / "other")
    git("push", "-q", cwd=TMP / "other")
    check("GitHub has moved on and we do not know it: refused", "fetch first" in raises(lambda: g.baseline(A)))
    git("push", "-q", "-f", "origin", "main")
    git("remote", "set-url", "origin", str(TMP / "nowhere.git"))
    check("GitHub cannot be reached: refused", raises(lambda: g.baseline(A)) != "")
    git("remote", "set-url", "origin", str(B))

    print("SEC-04 held stories in every place a reader or a search engine sees")
    check("a clean site passes", look() == [], look())
    for rel, text in (
            ("story/30931.html", "x"), ("data/events/29506.json", "{}"), ("static/og/v3/29506-ab12.jpg", "x"), ("static/og/v3/dl/30931-ab12-story.png", b"\x89PNG\x00"),
            ("sitemap.xml", "<loc>https://paksh.news/story/29506</loc>"), ("news-sitemap.xml", "<loc>https://paksh.news/story/29506</loc>"), ("rss/politics.xml", "https://paksh.news/story/30931?x"),
            ("data/search-index.json", '[{"i": 29506}]'), ("data/events.json", '{"id":30931}'), ("data/topics.json", '{"lead_id": 30931, "n": 2}'),
            ("data/topics/x.json", '{"stories": [34078, 30931, 33950]}'), ("data/storylines/a.json", '{"steps":[{"story_id":"29506"}]}'), ("data/ui/feed.json", '{"rows":[{"i":30931,"k":1}]}'),
            ("data/ui/gone.json", '{"ids":[30931]}'), ("data/ui/fixed.json", '{"30931": {"at": "x"}}'), ("data/homepage.json", "[\n  34078,\n  30931\n]"),
            ("topic/a.html", '<a href="/story/30931">'), ("story/34078.html", '<section>Related <a href="/story/29506">'), ("publication/x.html", '<button data-s="30931">'),
            ("instagram.html", "<a href='/story/30931'>"), ("about.html", '<meta property="og:image" content="https://paksh.news/static/og/v3/30931-aa.jpg">'),
            ("data/events/34078.json", '{"id":34078,"related":[{"id":30931}]}'), ("new/place/deep.json", '{"event_id": 30931}'), ("vercel.json", '{"routes":[{"src":"/p/1","dest":"/story/30931"}]}')):
        old = (S / rel).read_bytes() if (S / rel).exists() else None
        put("_site/" + rel, text)
        check("found in " + rel, len(look()) == 1, look())
        (S / rel).unlink() if old is None else (S / rel).write_bytes(old)
    put("_site/data/events.json", '{"id": 309310, "n": 30931, "x": "/story/129506", "price": "30931 rupees", "c": [3, 5, 2], "h": "29506a"}')
    check("other numbers are not mistaken for a held one", look() == [], look())
    check("short old numbers: counts are not stories", look([5]) == [], look([5]))
    put("_site/data/events.json", '{"ids": [5, 34078]}')
    check("short old numbers: a list of stories is", len(look([5])) == 1)
    put("_site/data/events.json", "[]")
    check("reasons of holds are never printed", "SECRET-REASON" not in str(look()))

    print("private files and keys, in the prepared commit")
    fake = "gsk_" + "a1B2" * 12
    built()
    for rel, text, n in (("_site/paksh.db", "x", 1), ("_site/data/.env", "x", 1), ("_site/static/app.js", "k='%s'" % fake, 1), ("_site/static/ok.js", "sk-short", 0), ("_site/data/k.json", "sk-proj-" + "aB3" * 14, 1),
                         ("_site/data/news.json", "https://x.example/2026/8/14/country-faces-highest-risk-of-famine-in-2026-says-the-agency-in-a-report", 0), ("_site/robots.txt", "ok", 0)):
        put(rel, text)
        r = g.tree_problems(A, g.make_tree(A), set())
        check("%s: %d problem(s)" % (rel, n), len(r) == n, r)
        check("  the key itself is never repeated", fake not in str(r))
        (A / rel).unlink()
    put("_site/x_log.log", "x")
    check("a file of the website that Git would leave out: refused", "left out" in raises(lambda: g.make_tree(A)))
    (S / "x_log.log").unlink()

    print("SEC-02 and SEC-03, the whole way through live._deploy() with real Git")
    live.__file__ = str(A / "live.py")
    live._log = lines.append
    r = deploy("second")
    check("an ordinary website update is published without any approval", r["remote_ok"] and remote() == git("rev-parse", "HEAD"), (r, lines))
    check("everything is clean afterwards", git("status", "--porcelain") == "", git("status", "--porcelain"))
    before = remote()
    same = lambda: remote() == before and git("rev-parse", "HEAD") == before
    for what, rel, text in (("a held story", "story/34078.html", '<a href="/story/30931">'), ("a held story in a secondary list", "data/topics/y.json", "[30931, 34078]")):
        old = (S / rel).read_bytes() if (S / rel).exists() else None
        put("_site/" + rel, text)
        r = deploy()
        check(what + ": no commit, no push", not r["commit_ok"] and same() and any("30931" in x for x in lines), (r, lines))
        (S / rel).unlink() if old is None else (S / rel).write_bytes(old)
    story(40000)
    (S / "data/events/40000.json").unlink()
    r = deploy()
    check("an incomplete website: no commit", not r["commit_ok"] and same() and any("not complete" in x for x in lines), lines)
    (S / "story/40000.html").unlink()
    built()
    put("_site/index.html", "<p>edited after the export</p>")
    r = deploy(build=False)
    check("a website changed after its export: no commit", not r["commit_ok"] and same() and any("changed after" in x for x in lines), lines)
    (A / g.RECEIPT).unlink()
    r = deploy(build=False)
    check("a website without a finished export: no commit", not r["commit_ok"] and same(), lines)
    put("_site.publishing", "x")
    check("a half replaced website: nothing", not deploy()["commit_ok"] and same())
    (A / "_site.publishing").unlink()

    real = g.tree_problems
    def meddle(*a):
        put("_site/index.html", "<p>changed while it was being checked</p>")
        return real(*a)
    g.tree_problems = meddle
    r = deploy("third")
    g.tree_problems = real
    check("a file that changes during the check: no commit", not r["commit_ok"] and same(), lines)

    put("code.py", "x = 2\n")
    git("add", "code.py")
    r = deploy("third")
    check("a program change that is only staged: refused, and it stays staged", not r["commit_ok"] and same() and git("diff", "--cached", "--name-only") == "code.py", (r, lines))
    git("reset", "-q", "--", "code.py")
    r = deploy("third")
    check("a program change that is only on disk: refused", not r["commit_ok"] and same() and any("not committed" in x for x in lines), lines)
    put("code.py", "x = 1\n")
    put("static/new.js", "1")
    check("a new program file outside Git: refused", not deploy("third")["commit_ok"] and same())
    (A / "static/new.js").unlink()
    put("notes.txt", "somebody's work")
    git("add", "notes.txt")
    put("photos_blocked.txt", "https://x/1.jpg 1\nhttps://x/2.jpg 2\nhttps://x/3.jpg 3\n")
    r = deploy("third")
    check("somebody's staged note is a file of the program: refused, still staged", not r["commit_ok"] and git("diff", "--cached", "--name-only") == "notes.txt", (r, lines))
    git("rm", "-q", "--cached", "notes.txt")
    (A / "notes.txt").unlink()
    git("add", "photos_blocked.txt")
    r = deploy("third")
    check("one more blocked picture needs no release; it stays staged and is not in the commit", r["remote_ok"] and git("diff", "--cached", "--name-only") == "photos_blocked.txt"
          and git("show", "--name-only", "--format=", "HEAD").replace("_site/", "").split() == ["index.html"], (r, lines, git("show", "--name-only", "--format=", "HEAD")))
    put("photos_blocked.txt", "https://x/1.jpg 1\n")
    git("reset", "-q")
    check("a picture taken off the blocked list: refused", not deploy("fourth")["commit_ok"] and any("taken out" in x for x in lines), lines)
    git("checkout", "-q", "--", "photos_blocked.txt")
    before = remote()

    put("code.py", "x = 2\n")
    commit("release one", "code.py")
    one = git("rev-parse", "HEAD")
    r = deploy("fourth")
    check("an unapproved program commit stays on this computer", not r["commit_ok"] and remote() == before and any("release one" in x for x in lines), (r, lines))
    g.approve(A, now=NOW - timedelta(hours=25))
    check("an approval older than a day is worth nothing", not deploy()["push_ok"] and any("ran out" in x for x in lines), lines)
    g.approve(A)
    d = json.loads((A / g.APPROVAL).read_text())
    check("the approval names the version, the public version and the commits", (d["revision"], d["baseline"], d["commits"]) == (one, before, [one]), d)
    (A / g.APPROVAL).write_text(json.dumps(dict(d, baseline=first)))
    check("an approval for another public version: refused", not deploy()["push_ok"] and any("another public version" in x for x in lines), lines)
    (A / g.APPROVAL).write_text(one)
    check("an approval in the old form: refused", not deploy()["push_ok"])
    g.approve(A)
    put("code.py", "x = 3\n")
    commit("slipped in later", "code.py")
    check("a later program commit is not covered", not deploy()["push_ok"] and remote() == before and any("came after the approval" in x for x in lines), lines)
    put("code.py", "x = 2\n")
    commit("taken back", "code.py")
    check("nor a commit together with its undo", not deploy()["push_ok"] and len([x for x in lines if "came after" in x]) == 2, lines)
    git("reset", "-q", "--hard", one)
    git("checkout", "-q", "-b", "side")
    put("code.py", "x = 9\n")
    commit("on a branch")
    git("checkout", "-q", "main")
    git("merge", "-q", "--no-ff", "-m", "merge side", "side")
    check("nor a merge, with the commits inside it", len(g.commit_problems(A)) == 2, g.commit_problems(A))
    git("reset", "-q", "--hard", one)
    git("merge", "-q", "--no-ff", "-s", "ours", "-m", "merge that changes nothing", "side")
    check("nor a merge that hides its contents", len(g.commit_problems(A)) == 2, g.commit_problems(A))
    git("reset", "-q", "--hard", one)
    r = deploy("fourth")
    check("exactly the approved version goes out", r["remote_ok"] and remote() == git("rev-parse", "HEAD") and g._is_ancestor(A, one, "origin/main"), (r, lines))
    check("the approval is used up and remembered", not (A / g.APPROVAL).exists() and json.loads((A / g.HISTORY).read_text().splitlines()[-1])["revision"] == one)
    before = remote()
    put("code.py", "x = 4\n")
    commit("release two", "code.py")
    check("the next change needs a new approval", not deploy("fifth")["push_ok"] and remote() == before)
    g.write_receipt(A, "another program")
    g.approve(A)
    check("a website built from another program: refused even with approval", not deploy("fifth", build=False)["commit_ok"])
    git("reset", "-q", "--hard", before)
    (A / g.APPROVAL).unlink()
    keep = g.hold_list_problems
    g.hold_list_problems = lambda *a: 1 / 0
    r = deploy("sixth")
    check("a check that breaks counts as a refusal", not r["commit_ok"] and "guard" in r["detail"], r)
    g.hold_list_problems = keep
    check("and afterwards an ordinary update goes out again", deploy("seventh")["remote_ok"], lines)
    check("no helper files stay behind", not list((A / ".git").glob("index.paksh*")))

    print("log redaction")
    for t in ("Authorization: Bearer abcdefghijklmnop123", "GET https://x/?key=ABCDEFGHIJKLMNOP1234", "failed gsk_abcdefghijklmnopqrstu", "https://user:hunter2pass@host/x"):
        out = live._redact(t)
        check("nothing left of: " + t[:22], not any(s in out for s in ("abcdefghijklmnop", "ABCDEFGHIJKLMNOP", "hunter2pass")), out)
    check("ordinary text is unchanged", live._redact("cycle completed in 2828s, 71 new") == "cycle completed in 2828s, 71 new")
finally:
    def writable(f, p, e):
        os.chmod(p, 0o700)
        f(p)
    shutil.rmtree(TMP, onexc=writable)
print("FAILED: %s" % BAD if BAD else "ALL PASSED")
raise SystemExit(1 if BAD else 0)
