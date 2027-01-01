"""test_publish_guard.py - what the last check before publishing stops. A throwaway Git repository; no network."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import live
import publish_guard as g

BAD = []
TMP = Path(tempfile.mkdtemp(prefix="paksh_guard_"))
A, B = TMP / "a", TMP / "b.git"


def check(label, ok, extra=""):
    print("  %s ... %s %s" % (label, "OK" if ok else "FAIL", "" if ok else extra))
    if not ok:
        BAD.append(label)


def git(*a, cwd=A):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false", *a], cwd=str(cwd), capture_output=True, text=True)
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


def remote_head():
    return git("rev-parse", "main", cwd=B)


try:
    A.mkdir()
    git("init", "-q", "--bare", "-b", "main", str(B), cwd=TMP)
    git("init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.autocrlf", "false")):
        git("config", k, v)
    git("remote", "add", "origin", str(B))
    holds([5, 77])
    put("code.py", "x = 1\n")
    put(".gitignore", ".release-approved\n")
    put("_site/index.html", "<p>home</p>")
    commit("start")
    git("push", "-q", "-u", "origin", "main")
    S = A / "_site"

    print("held stories")
    check("a clean site passes", g.site_problems(A) == [], g.site_problems(A))
    for rel, text in (("story/5.html", "x"), ("data/events/77.json", "{}"), ("static/og/v3/77-ab12.jpg", "x"), ("sitemap.xml", "<loc>https://paksh.news/story/77</loc>"),
                      ("rss/politics.xml", "https://paksh.news/story/5?x"), ("data/search-index.json", '[{"i": 77}]'), ("data/events.json", '{"id":5}'), ("topic/a.html", '<a href="/story/5">')):
        put("_site/" + rel, text)
        check("found in " + rel, len(g.held_in_site(S, {5, 77})) == 1)
        (S / rel).unlink()
    put("_site/data/events.json", '{"id": 55, "n": 5, "x": "/story/777"}')
    check("other numbers are not mistaken for a held one", g.held_in_site(S, {5, 77}) == [])
    (A / "editorial_holds.json").rename(A / "h")
    check("no hold list: refused", len(g.site_problems(A)) == 1)
    put("editorial_holds.json", "{ damaged")
    check("damaged hold list: refused", len(g.site_problems(A)) == 1)
    holds([5])
    check("a hold that vanished: refused", any("77" in x for x in g.site_problems(A)))
    holds([5], [77])
    check("a proper release: fine", g.site_problems(A) == [])
    holds([5, 77])
    (A / "h").unlink()

    print("private files and keys")
    fake = "gsk_" + "a1B2" * 12
    for rel, text, n in (("_site/paksh.db", "x", 1), ("_site/data/.env", "x", 1), ("_site/refresh_log.txt", "x", 1), ("_site/static/app.js", "k='%s'" % fake, 1), ("_site/static/ok.js", "sk-short", 0), ("_site/data/k.json", "sk-proj-" + "aB3" * 14, 1),
                          ("_site/data/news.json", "https://x.example/2026/8/14/country-faces-highest-risk-of-famine-in-2026-says-the-agency-in-a-report", 0), ("_site/robots.txt", "ok", 0)):
        put(rel, text)
        r = g.file_problems(A, [rel])
        check("%s: %d problem(s)" % (rel, n), len(r) == n, r)
        check("  the key itself is never repeated", fake not in str(r))
        (A / rel).unlink()
    check("a staged code file is refused", len(g.file_problems(A, ["code.py"])) == 1)
    check("reasons of holds are never printed", "SECRET-REASON" not in str(g.site_problems(A)))

    print("the whole way through live._deploy(), with real Git")
    live.__file__ = str(A / "live.py")
    lines = []
    live._log = lines.append
    put("_site/index.html", "<p>second</p>")
    r = live._deploy()
    check("an ordinary update is published", r["remote_ok"] and remote_head() == git("rev-parse", "HEAD"), (r, lines))
    before = remote_head()
    put("_site/story/5.html", "held")
    r = live._deploy()
    check("a held story is not committed and not pushed", not r["commit_ok"] and not r["push_ok"] and remote_head() == before and git("rev-parse", "HEAD") == before, r)
    check("nothing stays staged, the files stay", git("diff", "--cached", "--name-only") == "" and (S / "story/5.html").exists())
    (S / "story/5.html").unlink()
    put("code.py", "x = 2\n")
    commit("unfinished work", "code.py")
    put("_site/index.html", "<p>third</p>")
    r = live._deploy()
    check("an unapproved code commit stays on this computer", not r["push_ok"] and remote_head() == before and any("unfinished work" in x for x in lines), (r, lines))
    g.approve(A)
    put("_site/index.html", "<p>fourth</p>")
    r = live._deploy()
    check("after the owner's approval it goes out", r["remote_ok"] and remote_head() == git("rev-parse", "HEAD"), (r, lines[-5:]))
    put("code.py", "x = 3\n")
    commit("later work", "code.py")
    put("_site/index.html", "<p>fifth</p>")
    check("the approval does not cover later commits", not live._deploy()["push_ok"])
    put("code.py", "x = 2\n")
    commit("taken back", "code.py")
    check("a commit and its undo are still history that would become public", not live._deploy()["push_ok"])
    git("reset", "-q", "--hard", "origin/main")
    git("checkout", "-q", "-b", "side")
    put("code.py", "x = 9\n")
    commit("on a branch")
    git("checkout", "-q", "main")
    git("merge", "-q", "--no-ff", "-m", "merge side", "side")
    check("a merge is seen as code", len(g.commit_problems(A)) == 1, g.commit_problems(A))
    keep = g.hold_list_problems
    g.hold_list_problems = lambda *a: 1 / 0
    put("_site/index.html", "<p>sixth</p>")
    r = live._deploy()
    check("a check that breaks counts as a refusal", not r["commit_ok"] and "guard" in r["detail"], r)
    g.hold_list_problems = keep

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
