"""Publishing to Cloudflare: nothing here contacts anybody, uses a real site, or touches the production folder.    py test_cloudflare_publish.py"""
import json
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp(prefix="paksh-cf-test-"))
os.environ.update(PAKSH_PROD=str(tmp / "prod"), PAKSH_CF=str(tmp / "work"), PAKSH_DATA_DIR=str(tmp / "data"))
for d in ("prod/_site/story", "prod/_site/data", "work"):
    (tmp / d).mkdir(parents=True)
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools/cloudflare")]
import build as B           # noqa: E402
import publish as P         # noqa: E402

FAILS = []


def check(label, ok):
    print("  %s %s" % ("PASS" if ok else "FAIL", label))
    if not ok:
        FAILS.append(label)


print("the newest stories roll on, and the files never pass the limit")
random.seed(1)
for stories in (18514, 25000, 50000, 100000, 250000, 500000, 1000000):
    ids = sorted(random.sample(range(1, int(stories / .54)), stories))
    other = 4100 + int(stories * .006)
    shift, near, n = B.plan(ids, other)
    print("    %9d stories: %3d numbers a bundle, plain %s, %d files" % (stories, 1 << shift, near, n))
    check("%d: under the limit, newest thousand is plain" % stories, n <= B.MAX_FILES and near and near[-1] == ids[-1] // 1000)
worst = max(B.plan(list(range(1, top)), 4300)[2] for top in range(9000, 130000, 997))
check("numbers without gaps, every size from 9,000 to 130,000: at most %d files" % worst, worst <= B.ROOM)
a, b = B.plan(list(range(20000, 34408)), 4100)[1], B.plan(list(range(20000, 35002)), 4100)[1]
check("one thousand further the oldest drops out: %s -> %s" % (a, b), a == [32, 33, 34] and b == [33, 34, 35])
check("no room: fewer plain stories instead of too many files", B.plan(list(range(20000, 34408)), 16400)[1] == [])

print("publishing")
head = ["a" * 40]
W, sleeps, runs = [], [], []
host = {}          # what the pretended Cloudflare shows
live_ids = [str(i) for i in range(1, 101)]
holds = {"7000"}
busy = [None]


def folder(path, made="m0", edition="0" * 40, ids=live_ids):
    for d in ("_b", "data", "story"):
        (path / d).mkdir(parents=True, exist_ok=True)
    h = json.dumps({i: [0, 0, "", 0, 0, ""] for i in ids}).encode()
    (path / "_b/0.bin").write_bytes(len(h).to_bytes(4, "big") + h)
    (path / "index.html").write_text("home " + edition)
    (path / "data/host.json").write_text(json.dumps({"edition": edition, "made": made, "built_at": "2027-01-01T00:00:00"}))


def fake_run(program, *a):
    runs.append(Path(program).name)
    if Path(program).name == "build.py":
        shutil.rmtree(P.OUT, ignore_errors=True)
        folder(P.OUT, edition=head[0])
    if runs[-1] in broken:
        raise P.Stop(runs[-1] + " found a fault")
    return ""


def fake_get(path, base=None):
    if not host:
        return 0, b""
    f = host["folder"]
    if path in ("/", "/data/host.json"):
        return 200, (f / ("index.html" if path == "/" else "data/host.json")).read_bytes()
    k = path.split("/")[-1].split(".")[0]
    return (200, b"x") if k in P.story_ids(f) or k in leaks else (404, b"")


def fake_wrangler(*a, limit=0):
    W.append(a)
    r = answers.pop(0) if answers else "ok"
    if r in ("ok", "late"):
        shutil.rmtree(tmp / "host", ignore_errors=True)
        shutil.copytree(a[2], tmp / "host")
        host["folder"] = tmp / "host"
    return {"ok": (0, "Uploaded 5 files\nhttps://0abc1234.paksh.pages.dev", ""), "late": (1, "", "fetch failed"), "net": (1, "", "fetch failed"),
            "out": (1, "", "Authentication error [code: 10000] for someone@example.com"), "slow": (-1, "", "no result after 2400 s")}[r]


def new_edition(c, built, n=100):
    head[0] = c * 40
    for p in (P.SITE / "story").iterdir():
        p.unlink()
    for i in range(n):
        (P.SITE / "story" / ("%d.html" % i)).touch()
    (P.SITE / "data/freshness.json").write_text(json.dumps({"built_at": built}))


P.run, P.get, P.wrangler, P.edition, P.held_now = fake_run, fake_get, fake_wrangler, lambda: head[0], lambda s: set(holds)
P.time.sleep = sleeps.append
answers, broken, leaks = [], [], set()


def go(*a):
    W.clear(), runs.clear(), sleeps.clear()
    return P.main(list(a))


new_edition("a", "2027-01-02T01:00:00")
check("without --go: built and checked, nothing sent", go() == 0 and runs == ["build.py", "check.py", "private_check.py"] and not W)
check("with --go: sent once and seen", go("--go") == 0 and len(W) == 1 and P.read(P.STATE)["stage"] == "shown")
check("the same edition again: nothing built, nothing sent", go("--go") == 0 and not W and not runs)

new_edition("b", "2027-01-02T02:00:00")
broken[:] = ["check.py"]
check("a fault in the check: not sent, the edition before stays", go("--go") == 1 and not W and P.shown()["edition"] == "a" * 40)
broken[:] = ["private_check.py"]
check("something private: not sent", go("--go") == 1 and not W)
broken[:] = []
answers[:] = ["net", "slow", "ok"]
check("two failures, then good: three attempts with a wait between", go("--go") == 0 and len(W) == 3 and sleeps[:2] == [30, 120])
check("the edition before is kept for going back", P.read(P.BEFORE / "data/host.json")["edition"] == "a" * 40)

new_edition("c", "2027-01-02T03:00:00")
answers[:] = ["net"] * 9
check("never more than three attempts", go("--go") == 1 and len(W) == 3 and P.shown()["edition"] == "b" * 40)
check("remembered as cut off", P.read(P.STATE)["stage"] == "uploading")
answers[:] = ["late"]
check("an upload that arrived although it reported an error is not sent twice", go("--go") == 0 and len(W) == 1)

new_edition("d", "2027-01-02T04:00:00")
answers[:] = ["out"]
check("signed out: one attempt, and it says what to do", go("--go") == 1 and len(W) == 1 and "signin" in P.LOG.read_text(encoding="utf-8"))
check("no mail address in the log", "someone@" not in P.LOG.read_text(encoding="utf-8"))
answers[:] = []
leaks.add("7000")
check("a story on hold that answers is reported", go("--go") == 2 and P.read(P.STATE)["stage"] == "LOOK AT IT")
leaks.clear()
check("and that edition is not taken for finished", go("--go") == 0 and len(W) == 1)
real_get, slow_page = P.get, [2]
def late_page(path, base=None):
    if path.startswith("/story/") and real_get(path, base)[0] == 200 and slow_page[0]:
        slow_page[0] -= 1
        return 404, b""
    return real_get(path, base)
P.get = late_page
check("a page that answers only after some seconds is no fault", go("--go", "--again") == 0 and slow_page == [0] and 10 in sleeps and P.read(P.STATE)["stage"] == "shown")
slow_page[0] = 99
check("a page that stays away is reported, after a minute", go("--go", "--again") == 2 and sleeps[-3:] == [10, 20, 30])
P.get = real_get
check("the next attempt puts it right", go("--go") == 0)

new_edition("e", "2027-01-02T05:00:00", 90)
check("a tenth of the stories gone: stopped", go("--go") == 1 and not W)
new_edition("e", "2027-01-01T05:00:00")
check("an older edition: stopped", go("--go") == 1 and not W)

print("locks")
new_edition("e", "2027-01-02T06:00:00")
(P.PROD / ".pipeline.lock").write_text("live\n%d\n2027-01-02 06:00:00\n" % os.getppid())
check("an update at work: stopped", go("--go") == 1 and not W)
os.environ["PAKSH_LOCK_OWNER"] = str(os.getppid())
check("started by that very update: goes on", go("--go") == 0 and len(W) == 1)
check("the update's lock is left alone", (P.PROD / ".pipeline.lock").exists())
os.environ.pop("PAKSH_LOCK_OWNER", None)
(P.PROD / ".pipeline.lock").unlink()
(P.WORK / ".publish.lock").write_text("cloudflare\n%d\nx\n" % os.getppid())
check("another upload at work: stopped", go("--go", "--again") == 1 and not W)
(P.WORK / ".publish.lock").write_text("cloudflare\n999999\nx\n")
check("a lock left by a program that is gone does not block", go("--go", "--again") == 0)

print("going back")
before = P.read(P.BEFORE / "data/host.json")["edition"]
check("back shows the edition before", go("back") == 0 and P.shown()["edition"] == before)
holds.add("50")
check("not when a story of it is on hold now", go("back") == 1 and not W)
holds.discard("50")

print("old uploads")
L = [{"Id": x + "0000000", "Deployment": "https://%s.paksh.pages.dev" % x, "Status": "1 day ago", "Source": "x"} for x in ("new1", "abcd", "old2", "old3")]
gone = []
P.wrangler = lambda *a, limit=0: (0, json.dumps(L), "") if "list" in a else (gone.append(a[3]), (0, "", ""))[1]
P.remember(address="abcd")
go("old")
check("without --delete nothing is removed", not gone)
go("old", "--delete")
check("the one on show and one more stay", gone == ["old20000000", "old30000000"])
gone.clear(), holds.add("50")
go("old", "--delete")
check("with a story on hold in the edition before, that one goes too", gone == ["new10000000", "old20000000", "old30000000"])

print("live.py")
import live                  # noqa: E402
live.LOG_PATH = str(tmp / "live_log.txt")
live.runlocked.LOCK = tmp / "live.lock"
live._verify_production_db_identity = lambda: None
calls = []
live._run = lambda a: (calls.append(a[0]), codes.get(a[0], 0))[1]
live.timings.published = lambda d: None
G = {"commit_ok": True, "push_ok": True, "remote_ok": True, "detail": "x"}
live._deploy = lambda: dict(G)
codes, CF = {}, "tools/cloudflare/publish.py"
live.cycle(True, 5)
check("without --host: as before, no Cloudflare", CF not in calls)
live.HOSTS = ("vercel", "cloudflare")
G.update(remote_ok=False, detail="git push failed"), calls.clear(), live.cycle(True, 5)
check("GitHub or Vercel failing does not stop Cloudflare", calls[-1] == CF)
codes[CF] = 1
G.update(remote_ok=True), calls.clear(), live.cycle(True, 5)
check("Cloudflare failing: the cycle ends and says so", "cloudflare: see" in open(live.LOG_PATH, encoding="utf-8").read())
codes.clear(), codes.update({"export_static.py": 1}), calls.clear(), live.cycle(True, 5)
check("a failed export is never published", CF not in calls)
codes.clear(), calls.clear(), live.cycle(False, 5)
check("without --deploy nothing is published", CF not in calls)
live.HOSTS = ("cloudflare",)
g = []
src = (ROOT / "live.py").read_text(encoding="utf-8")
ns = {"__name__": "live_copy", "__file__": str(tmp / "live.py")}
exec(compile(src, "live.py", "exec"), ns)
ns["HOSTS"], ns["_git_exe"], ns["LOG_PATH"] = ("cloudflare",), lambda: "git", live.LOG_PATH
ns["_git"] = lambda git, a, timeout=0: (g.append(a[0]), (0, "main\n", ""))[1]
r = ns["_deploy"]()
check("Cloudflare only: a commit, no contact with GitHub", r["commit_ok"] and not set(g) & {"fetch", "push", "ls-remote"})
sys.argv = ["live.py", "--host", "elsewhere", "--once"]
try:
    live.main()
    check("an unknown host is refused", False)
except SystemExit as e:
    check("an unknown host is refused", e.code == 2)

shutil.rmtree(tmp, ignore_errors=True)
print("\n%s" % ("FAILED: " + "; ".join(FAILS) if FAILS else "ALL PASS"))
raise SystemExit(1 if FAILS else 0)
