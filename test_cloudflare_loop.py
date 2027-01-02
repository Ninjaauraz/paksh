"""What can stop regular updates: a second window, a restart, a sleeping laptop, a fault, Ctrl+C. Everything in a temporary folder; nothing is collected,
published or asked from anybody.    py test_cloudflare_loop.py"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp(prefix="paksh-loop-test-"))
os.environ["PAKSH_DATA_DIR"] = str(tmp)
sys.path.insert(0, str(ROOT))
import live                  # noqa: E402
import runlocked             # noqa: E402

FAILS = []
real_sleep = time.sleep


def check(label, ok):
    print("  %s %s" % ("PASS" if ok else "FAIL", label))
    if not ok:
        FAILS.append(label)


live.LOG_PATH, live.LOOP_LOCK, live.NEXT_FILE = str(tmp / "log.txt"), str(tmp / "loop"), str(tmp / "next")
live.runlocked.LOCK = tmp / "job"
live._verify_production_db_identity = lambda: None
log = lambda: Path(live.LOG_PATH).read_text(encoding="utf-8")


def loop(*faults):
    """Runs the real main() with pretended cycles: a fault to raise or None for each, then Ctrl+C in the pause."""
    did, todo = [], list(faults)

    def cycle(deploy, n):
        did.append((tmp / "loop").exists())
        f = todo.pop(0)
        if f:
            raise f

    def rest(minutes):
        if not todo:
            raise KeyboardInterrupt
    live.cycle, live._rest, sys.argv = cycle, rest, ["live.py", "--every", "180", "--host", "cloudflare"]
    try:
        live.main()
    except SystemExit as e:
        return did, e.code
    return did, 0


real_rest = live._rest
print("the loop")
did, rc = loop(None, RuntimeError("broken"), None)
check("a fault in one cycle: the next ones come all the same", did == [True] * 3 and rc == 0)
check("Ctrl+C: says that nothing new is published, and leaves no lock", "NOTHING NEW IS PUBLISHED" in log() and not (tmp / "loop").exists())
check("the time of the next update is written down", len(json.loads((tmp / "next").read_text())["next"]) == 5)

print("a second window")
p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
now = lambda s=0: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + s))
(tmp / "loop").write_text("loop\n%d\n%s\n" % (p.pid, now()))
did, rc = loop(None)
check("a loop runs already: the second does not start and says why", did == [] and rc == 3 and "already run in another window" in log())
check("the first one's lock is left alone", str(p.pid) in (tmp / "loop").read_text())

print("after a restart")
(tmp / "loop").write_text("loop\n%d\n%s\n" % (p.pid, now(-3600)))
check("the number now belongs to a program that began later: not the holder", not runlocked._holder_alive(("loop", p.pid, now(-3600))) and runlocked._holder_alive(("loop", p.pid, now())))
check("so the loop starts", loop(None) == ([True], 0))
(tmp / "job").write_text("live\n%d\n%s\n" % (p.pid, now(-3600)))
check("the same for the job lock that a power cut left behind", runlocked.acquire("live") and (runlocked.release() or True))
(tmp / "job").write_text("live\n%d\n%s\n" % (p.pid, now()))
check("a job that really runs keeps its lock", not runlocked.acquire("live"))
(tmp / "job").write_text("live\n%d\nno time\n" % p.pid)
check("unclear: the lock counts as held", not runlocked.acquire("live"))
(tmp / "job").write_text("live\n4\n%s\n" % now(-3600))
check("a Windows program we may not look at counts as the holder", runlocked._holder_alive(("x", 4, now(-10**9))) in (True, False))
p.kill(), p.wait()
(tmp / "loop").write_text("loop\n%d\n%s\n" % (p.pid, now()))
check("window closed without Ctrl+C: the next start works", loop(None) == ([True], 0))

print("words it does not know")
live._rest = lambda m: (_ for _ in ()).throw(KeyboardInterrupt)
for words, code in ((["--help"], 0), (["-h"], 0), (["--deploy", "--help"], 0), (["--deploi"], 2), (["--once", "now"], 2), (["--every"], 2), (["--every", "x"], 2), (["--every", "0"], 2), (["--every", "--deploy"], 2), (["--host"], 2), (["--host", "nowhere"], 2)):
    did = []
    live.cycle, sys.argv, before = lambda d, n: did.append(1), ["live.py"] + words, log()
    try:
        live.main()
        rc = None
    except SystemExit as e:
        rc = e.code
    check("live.py %s: nothing starts, exit %d" % (" ".join(words), code), rc == code and not did and log() == before)
for words in (["--once"], ["--deploy", "--every", "180", "--host", "cloudflare"], ["--once", "--deploy", "--backfill", "100"]):
    did = []
    live.cycle, sys.argv = lambda d, n: did.append(1), ["live.py"] + words
    live.HOSTS = ("vercel",)
    live.main()
    check("live.py %s: starts as before" % " ".join(words), did == [1])
# paksh.bat in an empty folder with a pretended py: whatever it would start is only written down
fake = tmp / "bat"
fake.mkdir()
(fake / "paksh.bat").write_bytes((ROOT / "paksh.bat").read_bytes())
(fake / "py.bat").write_text("@echo STARTED %*\r\n")
def bat(*w):
    r = subprocess.run(["cmd", "/c", str(fake / "paksh.bat"), *w], cwd=fake, input="\n", capture_output=True, text=True, timeout=30, env=dict(os.environ, PATH=str(fake) + ";" + os.environ["PATH"]))
    return r.returncode, r.stdout
for w in ((), ("help",), ("--help",), ("live", "--help"), ("live", "nowhere"), ("live",), ("live", "cloudflare"), ("unknown",), ("cycle", "--help"), ("cycle", "now"), ("export", "--help"), ("backup", "x"), ("release", "--help")):
    rc, out = bat(*w)
    check("paksh.bat %s: starts nothing" % " ".join(w), "STARTED" not in out)
check("paksh.bat publish --help only asks publish.py for its help", "STARTED tools\\cloudflare\\publish.py --help" in bat("publish", "--help")[1])
r = subprocess.run([sys.executable, "-B", str(ROOT / "tools/cloudflare/publish.py"), "--help"], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PAKSH_CF=str(tmp / "cf"), PAKSH_PROD=str(tmp), PYTHONUTF8="1"))
check("publish.py --help: only the help", r.returncode == 0 and "verify" in r.stdout and not (tmp / "cf").exists())

print("the laptop sleeps")
clock = {"wall": 1e9, "mono": 0.0}
slept = []


def fake_sleep(s):
    slept.append(s)
    clock["wall"] += s + (5 * 3600 if len(slept) == 10 else 0)       # in the tenth minute the lid is closed for five hours
    clock["mono"] += s


live.time.time, live.time.monotonic, live.time.sleep, keep = lambda: clock["wall"], lambda: clock["mono"], fake_sleep, (time.time, time.monotonic)
live._log = lambda x, r=live._log: None
real_rest(180)
check("after waking up the update comes at once, not after the rest of the three hours", len(slept) == 11)
slept.clear(), slept.extend([0] * 20), clock.update(wall=1e9, mono=0.0)
real_rest(180)
check("without sleep: three hours", clock["wall"] == 1e9 + 180 * 60)
live.time.time, live.time.monotonic, live.time.sleep = *keep, real_sleep

print("\n%s" % ("FAILED: " + "; ".join(FAILS) if FAILS else "ALL PASS"))
raise SystemExit(1 if FAILS else 0)
