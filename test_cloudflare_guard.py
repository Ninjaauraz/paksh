"""The Cloudflare way out under publish_guard.py: real Git, the real build and checks, a small invented site, a pretended Cloudflare.
No network, nothing of production.    py test_cloudflare_guard.py"""
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="paksh-cf-guard-"))
A, S = TMP / "prod", TMP / "prod/_site"
os.environ.update(PAKSH_PROD=str(A), PAKSH_CF=str(TMP / "work"), PAKSH_DATA_DIR=str(TMP / "data"))
sys.path[:0] = [str(ROOT), str(ROOT / "tools/cloudflare")]
import live                     # noqa: E402
import publish as P             # noqa: E402
import publish_guard as g       # noqa: E402

BAD, lines, sent, sites = [], [], [], {}
host = {"on": ""}               # the address of the upload on show
KEY = "gsk_" + "a1B2" * 12


def check(label, ok, extra=""):
    print("  %s %s %s" % ("PASS" if ok else "FAIL", label, "" if ok else str(extra)[-900:]), flush=True)
    if not ok:
        BAD.append(label)


def git(*a):
    r = subprocess.run(["git", "-C", str(A), *a], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, (a, r.stderr)
    return r.stdout.strip()


def put(rel, text):
    p = A / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def holds(ids, released=()):
    put("editorial_holds.json", json.dumps({"holds": [{"id": i, "reason": "SECRET-REASON"} for i in ids], "released": [{"id": i} for i in released]}))


STORIES = {i: "Story number %d" % i for i in range(30001, 30121)}
clock = [0]


def export(source=None):
    """What a finished export leaves behind."""
    clock[0] += 1
    for d in ("story", "data/events"):
        shutil.rmtree(S / d, ignore_errors=True)
    for i, t in STORIES.items():
        put("_site/story/%d.html" % i, "<title>%s</title><script src='/static/app.js'></script>" % t)
        put("_site/data/events/%d.json" % i, json.dumps({"id": i, "title": t, "sources": clock[0] if i == 30001 else 1}))
    put("_site/data/events.json", json.dumps({"events": [{"id": i, "title": t} for i, t in STORIES.items()]}))
    put("_site/data/freshness.json", json.dumps({"event_count": len(STORIES), "built_at": "2027-01-02T%02d:00:00" % clock[0]}))
    put("_site/index.html", "<title>Paksh</title> edition %d" % clock[0])
    g.write_receipt(A, source or g.source_state(A))


def commit(msg, *paths):
    git("add", "-A", "--", *(paths or (".",)))
    git("commit", "-q", "-m", msg)
    return git("rev-parse", "HEAD")


# ---- a pretended Cloudflare
def answer(path, base=None):
    d = sites.get(host["on"] if base in (None, P.URL, "https://www.paksh.news") else base.split("//")[1].split(".")[0])
    if not d:
        return 0, b""
    rel = "index.html" if path == "/" else path[1:] + (".html" if path.startswith("/story/") else "")
    if (d / rel).is_file():
        return 200, (d / rel).read_bytes()
    k = Path(rel).name.split(".")[0]
    for f in (d / "_b").glob("*.bin") if k.isdigit() else []:
        b = f.read_bytes()
        n = int.from_bytes(b[:4], "big")
        e = json.loads(b[4:4 + n]).get(k)
        if e:
            e = e[:3] if rel.startswith("story/") else e[3:]
            return 200, gzip.decompress(b[4 + n + e[0]:4 + n + e[0] + e[1]])
    return 404, b""


def ask(path, base=None):
    s, b = answer(path, base)
    return {"time": "t", "host": (base or P.URL).split("//")[-1], "path": path, "status": s, "body": b, "length": len(b)}


def wrangler(*a, limit=0):
    if "list" in a:
        return 0, json.dumps([{"Id": k, "Deployment": "https://%s.paksh.pages.dev" % k, "Status": "x", "Source": v} for k, v in reversed(sent) if k in sites]), ""
    if "delete" in a:
        sites.pop(a[3])
        return 0, "", ""
    k = "%08x" % (len(sent) + 1)
    shutil.copytree(a[2], TMP / "host" / k)
    sites[k] = TMP / "host" / k
    sent.append((k, a[a.index("--commit-hash") + 1][:10]))
    host["on"] = k
    after_upload[:] and after_upload.pop()()
    return 0, "Uploaded 5 files\nhttps://%s.paksh.pages.dev" % k, ""


after_upload = []
P.ask, P.wrangler, P.time.sleep = ask, wrangler, lambda s: None
P.note = lambda t: lines.append(t)
g._cloudflare_says = lambda: P.shown()
live.__file__, live._log, live.HOSTS = str(A / "live.py"), lines.append, ("cloudflare",)


def go(*a):
    lines.clear()
    return P.main(list(a))


def update(build=True):
    """What live.py does after an export: commit what was checked, then the publisher (its own program, here in this one)."""
    lines.clear()
    if build:
        export()
    d = live._deploy()
    return P.main(["--go"]) if d["commit_ok"] else 9


def refused(label, word, build=True):
    n, was = len(sent), host["on"]
    rc = update(build)
    check(label, rc != 0 and len(sent) == n and host["on"] == was and any(word in x for x in lines), (rc, lines))


def main():
    A.mkdir(), (TMP / "work").mkdir()
    git("init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.autocrlf", "false"), ("core.safecrlf", "false")):
        git("config", k, v)
    for f in ("publish_guard.py", *("tools/cloudflare/" + n for n in ("publish.py", "build.py", "check.py", "private_check.py", "worker.js"))):
        put(f, (ROOT / f).read_text(encoding="utf-8"))
    put("code.py", "x = 1\n")
    put("photos_blocked.txt", "https://x.example/1.jpg?a=1&b=2 1\n")
    put(".gitignore", ".release-approved\n.release-history.jsonl\n.site-receipt.json*\n.holds-known.json*\n.pipeline.lock*\n")
    for n in ("404.html", "account.html", "robots.txt", "sitemap.xml", "static/app.js", "static/og/v3/home-1.jpg", "static/og/v3/30050-ab.jpg"):
        put("_site/" + n, "content of " + n)
    put("_site/data/edition.json", json.dumps({"b": "abc", "t": "2026-01-01T00:00:00Z", "v": "1"}))
    put("_site/vercel.json", json.dumps({"routes": [{"src": "/(.*)", "headers": {"X-Frame-Options": "DENY"}, "continue": True}, {"handle": "filesystem"}]}))
    holds([29506])
    commit("program")
    export()
    first = commit("edition one")

    # the edition that is on show from before the guard existed
    P.run(P.HERE / "build.py", S, P.OUT)
    mark = {"edition": first, "made": "m0", "built_at": P.read(S / "data/freshness.json")["built_at"]}
    (P.OUT / "data/host.json").write_text(json.dumps(mark))
    P.upload(P.OUT, mark), P.keep(P.OUT, first)
    return first


def rules(first):
    print("what is public comes from Cloudflare itself")
    says, on = P.shown(), host["on"]
    host["on"] = ""
    refused("Cloudflare gives no answer: nothing is published, nothing is sent", "did not say which edition")
    host["on"] = on
    check("the edition on show is the public version", g.baseline(A, host="cloudflare") == first)
    for what, d in (("an unknown number", dict(says, edition="a" * 40)), ("another build time", dict(says, built_at="2026-01-01")), ("no number", {"made": "x"})):
        try:
            g.cloudflare_baseline(A, d)
            check("%s: refused" % what, False)
        except RuntimeError:
            check("%s: refused" % what, True)
    git("checkout", "-q", "--orphan", "elsewhere"), git("commit", "-q", "-m", "x")
    other = git("rev-parse", "HEAD")
    git("checkout", "-q", "main")
    try:
        g.cloudflare_baseline(A, dict(says, edition=other))
        check("an edition of another history: refused", False)
    except RuntimeError as e:
        check("an edition of another history: refused", "does not belong" in str(e), e)

    print("ordinary updates go on without a question")
    check("a new edition: committed, checked, sent, seen", update() == 0 and P.shown()["edition"] == git("rev-parse", "HEAD") and not (A / g.APPROVAL).exists(), lines)
    check("GitHub was not needed and not asked", git("remote") == "")
    put("photos_blocked.txt", "https://x.example/1.jpg?a=1&b=2 1\nhttps://x.example/2.jpg 2\n")
    holds([29506, 29507])
    check("one more blocked picture and one more hold: still without a question", update() == 0, lines)
    check("the holds in force are remembered, without reasons", "29507" in (A / g.KNOWN_HOLDS).read_text() and "SECRET" not in (A / g.KNOWN_HOLDS).read_text())

    print("what is refused")
    holds([29506])
    refused("a hold that vanished, although it was never committed", "vanished")
    (A / "editorial_holds.json").unlink()
    refused("no hold list", "missing")
    holds([29506], [29507])
    check("a proper release: goes on", update() == 0, lines)
    holds([29506, 30077], [29507])
    refused("a held story in the site", "held story 30077")
    holds([29506], [29507])
    put("_site/static/app.js", "k = '%s'" % KEY)
    refused("a key in the site", "looks like a Groq key")
    check("the key and the reasons are not repeated", KEY not in str(lines) and "SECRET" not in str(lines))
    put("_site/static/app.js", "C:\\Users\\somebody\\x")
    refused("a path of this computer in the site", "path on this computer")
    put("_site/static/app.js", "content of static/app.js")
    export(), put("_site/index.html", "edited after the export")
    refused("a site that was changed after its export", "changed after", build=False)
    put("code.py", "x = 2\n")
    refused("a program change that is not committed", "not committed")
    two = commit("new program", "code.py")
    refused("a committed program change without approval", "new program")
    check("the same when the publisher is started by hand", go("--go") == 1 and any("nothing was approved" in x or "_site has changes" in x for x in lines), lines)
    git("checkout", "-q", "--", "_site"), export(), commit("site by hand", "_site")
    n = len(sent)
    check("and when somebody committed the site by hand", go("--go") == 1 and len(sent) == n and any("new program" in x for x in lines), lines)
    d = g.approve(A, hosts=("cloudflare",))
    check("an approval names the edition on Cloudflare", json.loads((A / g.APPROVAL).read_text())["baseline"] == P.shown()["edition"] and d == git("rev-parse", "HEAD"))
    check("approved: it goes out, and the approval is used up", update() == 0 and g._is_ancestor(A, two, P.shown()["edition"]) and not (A / g.APPROVAL).exists(), lines)
    check("the next ordinary update needs none", update() == 0, lines)

    print("exactly the checked files are sent")
    real = P.run

    def spoil(where, what):
        def run(*a, **k):
            r = real(*a, **k)
            if Path(a[0]).name == where:
                what()
            return r
        return run
    n = len(sent)
    for label, where, rel in (("a plain file that differs from the edition", "build.py", "index.html"), ("a file changed after the checks", "private_check.py", "index.html"), ("a file that does not belong there", "build.py", "extra.html"),
                              ("a story that differs from the edition", "build.py", "story/30100.html")):
        def change(p=P.OUT / rel):
            p.unlink(missing_ok=True), p.write_text("something else")
        P.run = spoil(where, change)
        check(label + ": not sent", update() == 1 and len(sent) == n, lines)
    P.run = spoil("build.py", lambda: (P.OUT / "robots.txt").unlink())
    check("a file that is missing: not sent", update() == 1 and len(sent) == n, lines)
    P.run = spoil("private_check.py", lambda: holds([29506, 30099], [29507]))
    check("a hold that arrives during the checks: not sent", update() == 1 and len(sent) == n, lines)
    P.run = real
    holds([29506], [29507])
    after_upload.append(lambda: (P.OUT / "index.html").write_text("changed while sending"))
    check("a file changed while it was being sent: the edition is not taken for good", update() == 2 and "while they were being sent" in str(P.read(P.STATE)["wrong"]), lines)
    keep = g.tree_problems
    g.tree_problems = lambda *a: 1 / 0
    n = len(sent)
    check("a check that breaks is a refusal", update() == 9 and len(sent) == n)
    g.tree_problems = keep
    keep = g.receipt_problems
    g.receipt_problems = lambda *a: (_ for _ in ()).throw(RuntimeError("cannot look"))
    check("also in the publisher", go("--go", "--again") == 1 and len(sent) == n, lines)
    g.receipt_problems = keep
    put("tools/cloudflare/worker.js", "other")
    git("add", "-A"), git("commit", "-q", "-m", "x")
    check("a publisher that is not the approved program: refused", go("--go", "--again") == 1 and len(sent) == n and any("not the approved one" in x for x in lines), lines)
    git("reset", "-q", "--hard", "HEAD~1")
    holds([29506], [29507])
    export()
    check("and afterwards everything goes on", update() == 0, lines)


def going_back(first):
    print("going back")
    update()
    check("two good editions are kept", update() == 0 and P.BEFORE.exists())
    was = P.read(P.BEFORE / "data/host.json")["edition"]
    check("nothing left, nothing changed: the edition before is shown", go("back") == 0 and P.shown()["edition"] == was, lines)
    e = P.read(P.BACK / "data/edition.json") or P.read(P.SHOWN / "data/edition.json")
    check("open pages can believe it: the same edition with the time of today", e.get("b") == "abc" and e.get("t", "") > "2026-12", [str(e)])
    check("then the next update goes on without a question", update() == 0 and P.shown()["edition"] == git("rev-parse", "HEAD"), lines)
    del STORIES[30050]
    STORIES[30051] = "Story with a corrected headline"
    check("an update in which one story left and one was corrected", update() == 0, lines)
    was, n = P.read(P.BEFORE / "data/host.json")["edition"], len(sent)
    check("back stops: its lists still name them", go("back") == 1 and len(sent) == n and any("still name 2" in x for x in lines), lines)
    check("with --names it is shown", go("back", "--names") == 0 and P.shown()["edition"] == was, lines)
    check("without their pages, data and cards", all(answer(p)[0] == 404 for p in ("/story/30050", "/data/events/30050.json", "/story/30051", "/data/events/30051.json", "/static/og/v3/30050-ab.jpg")))
    check("the others in the same bundle are whole", answer("/story/30049")[1].startswith(b"<title>Story number 30049<") and json.loads(answer("/data/events/30052.json")[1])["id"] == 30052)
    check("the kept copy was not touched", 30050 in {int(i) for i in P.story_ids(P.BEFORE)})
    check("verify knows that edition", go("verify") == 0, lines)
    check("the next update shows today's edition again", update() == 0 and P.shown()["edition"] == git("rev-parse", "HEAD") and answer("/story/30051")[0] == 200, lines)
    update()
    holds([29506, 30060])
    n = len(sent)
    check("a story held since: never, also with --names", go("back", "--names") == 1 and len(sent) == n and any("30060" in x for x in lines), lines)
    holds([29506])
    put("photos_blocked.txt", (A / "photos_blocked.txt").read_text() + "https://x.example/now.jpg 3\n")
    put("_site/topic/a.html", "<img src='https://x.example/now.jpg'>")
    update(), (S / "topic/a.html").unlink(), update()
    check("a picture blocked since: never", go("back", "--names") == 1 and any("blocked" in x for x in lines), lines)
    g.remember_holds(A, {30061})
    check("a hold that only this computer remembers still counts", go("back", "--names") == 1 and any("30061" in x for x in lines), lines)
    (A / g.KNOWN_HOLDS).unlink()

    print("uploads that are still readable")
    sent.insert(0, ("feedfeed", "ffffffffff")), sites.update(feedfeed=TMP / "host/00000001")
    plan = {d["Id"]: (w, y) for d, w, y in P.fate(json.loads(P.wrangler("list")[1]), host["on"], git("log", "-1", "--format=%H", "--", "_site"), {29506})}
    check("the one on show stays", plan[host["on"]] == ("keep", "on show"))
    check("an edition nobody here knows is only asked about", plan["feedfeed"][0] == "ask")
    check("an upload with a story that left is to be removed", plan["00000002"][0] == "remove" and "left or were changed" in plan["00000002"][1], plan)
    check("at most one more is kept", sum(w == "keep" for w, _y in plan.values()) <= 2)
    held = {d["Id"]: y for d, w, y in P.fate(json.loads(P.wrangler("list")[1]), host["on"], git("log", "-1", "--format=%H", "--", "_site"), {29506, 30002}) if w == "remove"}
    check("with a hold since, every older upload goes, and it says why", len(held) == len(plan) - 2 and all("30002" in y for y in held.values()), held)
    n = len(sites)
    go("old")
    check("looking removes nothing", len(sites) == n)
    check("removing without the owner's setting: refused", go("old", "--delete") == 1 and len(sites) == n and any("not allowed" in x for x in lines), lines)
    P.SETTINGS.write_text('{"delete_old": true}')
    on, host["on"] = host["on"], "gone"
    check("unclear which one is on show: nothing is removed", go("old", "--delete") == 1 and len(sites) == n, lines)
    host["on"] = on
    P.remember(address="00000002")
    check("with it: what the plan says, decided by what is on show and not by the record", go("old", "--delete") == 0 and set(sites) == {k for k, (w, _y) in plan.items() if w != "remove"}, (sites.keys(), plan))
    check("the website is still there", answer("/")[0] == 200)

    print("both hosts")
    live.HOSTS = ("vercel", "cloudflare")
    check("GitHub not reachable: Cloudflare still gets the update, by the same rules", update() == 0 and any("not to GitHub" in x for x in lines), lines)
    holds([])
    check("a wrong hold list stops both", update() == 9, lines)


if __name__ == "__main__":      # build.py's helper programs read this file again
    if len(sys.argv) < 2:       # two halves side by side, each with its own folders
        shutil.rmtree(TMP)
        ps = [subprocess.Popen([sys.executable, __file__, x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1")) for x in ("rules", "back")]
        print("\n".join(p.communicate()[0] for p in ps))
        raise SystemExit(any(p.returncode for p in ps))
    try:
        (rules if sys.argv[1] == "rules" else going_back)(main())
    finally:
        def writable(f, p, e):
            os.chmod(p, 0o700)
            f(p)
        shutil.rmtree(TMP, onexc=writable)
    print("FAILED: %s" % BAD if BAD else "ALL PASS")
    raise SystemExit(1 if BAD else 0)
