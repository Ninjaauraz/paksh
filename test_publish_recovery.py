"""Publishing survives refused, interrupted, failed, crowded and simultaneous attempts. Real files, real processes, temporary folders only.

Run:  py test_publish_recovery.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

import export_static as es
import runlocked

HERE = Path(__file__).resolve().parent
FAILED = []


def check(label, ok):
    print("  %s ... %s" % (label, "OK" if ok else "FAIL"))
    if not ok:
        FAILED.append(label)


def build(d, tag, extra=()):
    for i in range(60):
        p = d / "data" / ("%02d.json" % i)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"build": tag}), encoding="utf-8")
    for rel in ("index.html", "vercel.json") + tuple(extra):
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(tag, encoding="utf-8")


def snap(d):
    return {str(p.relative_to(d)): p.read_bytes() for p in d.rglob("*") if p.is_file()}


CHILD = """
import os, sys, time
sys.path.insert(0, %r)
import export_static as es
from pathlib import Path
real, n = os.replace, [0]
def slow(a, b):
    real(a, b); n[0] += 1
    if n[0] == 40:
        print("HALF", flush=True); time.sleep(60)
os.replace = slow
es._publish_in_place(Path(sys.argv[1]), Path(sys.argv[2]))
"""

box = Path(tempfile.mkdtemp(prefix="paksh_publish_"))
try:
    # 1. power loss / closed window half-way through a file-by-file publish
    final, new, old = box / "_site", box / "_site.building", box / "_site.old"
    build(final, "good", ["only-old.html"]); build(new, "new", ["only-new.html"])
    before = snap(final)
    p = subprocess.Popen([sys.executable, "-c", CHILD % str(HERE), str(new), str(final)], stdout=subprocess.PIPE, text=True, cwd=box)
    p.stdout.readline(); p.kill(); p.wait()
    check("1: the publish really was cut off half-way (old and new files mixed)", snap(final) != before and es.publish_marker(final).exists())
    check("2: recovery reports that it did something", es.recover_interrupted_publish(final) is True)
    check("3: the previous site is back, byte for byte", snap(final) == before)
    check("4: nothing is left behind and a second recovery does nothing",
          not old.exists() and not es.publish_marker(final).exists() and es.recover_interrupted_publish(final) is False)
    shutil.rmtree(new); build(new, "new2"); es._publish_in_place(new, final)
    check("5: the next publish then works and leaves no marker", (final / "index.html").read_text() == "new2" and not es.publish_marker(final).exists())

    # 2. cut off between the two folder moves of the normal publish
    before = snap(final); final.rename(old)
    check("6: a site that was moved aside is moved back", es.recover_interrupted_publish(final) and snap(final) == before and not old.exists())

    # 3. a program holds one FILE of the live site open: roll back, report, keep the build
    build(new, "new3"); held = open(final / "data" / "30.json", "rb")
    if os.name == "nt":
        with mock.patch.object(es.time, "sleep", lambda s: None):
            try:
                es._publish_in_place(new, final); raised = False
            except OSError:
                raised = True
        check("7: an open file makes the publish fail loudly", raised)
        check("8: the live site is unchanged and the new build is whole", snap(final) == before and (new / "index.html").read_text() == "new3" and len(snap(new)) == 62)
    held.close()
    es._publish_in_place(new, final)
    check("9: retrying after the file is closed succeeds", (final / "data" / "30.json").read_text().find("new3") > 0)

    # 4. a marker that was itself cut off means nothing had moved yet
    before = snap(final); es.publish_marker(final).write_text("{\"add", encoding="utf-8")
    es.recover_interrupted_publish(final)
    check("10: a damaged marker never damages the site", snap(final) == before and not es.publish_marker(final).exists())

    # 5. not enough disk space: refuse before touching anything
    try:
        with mock.patch.object(es.shutil, "disk_usage", lambda p: mock.Mock(free=1_000_000_000)):
            es._check_free_space(box)
        msg = ""
    except SystemExit as e:
        msg = str(e)
    check("11: a full disk stops the export before it starts, with a plain reason", "free space" in msg and "Nothing was changed" in msg)

    # 6. simultaneous exports and the job lock
    lock = box / "lock"
    with mock.patch.object(runlocked, "LOCK", lock):
        lock.write_text("live\n%d\nnow\n" % os.getppid(), encoding="utf-8")
        os.environ.pop(runlocked.OWNER_ENV, None)
        t0 = time.time()
        try:
            es._take_job_lock(); refused = False
        except SystemExit as e:
            refused = "Nothing was changed" in str(e)
        check("12: a second export refuses at once instead of waiting (%.1fs)" % (time.time() - t0), refused and time.time() - t0 < 10)
        os.environ[runlocked.OWNER_ENV] = str(os.getppid())
        check("13: an export started by the job that holds the lock does not wait for itself", es._take_job_lock() is False)
        os.environ[runlocked.OWNER_ENV] = "999999"
        check("14: a forged or stale owner is not believed", runlocked.held_by_parent() is False)
        os.environ.pop(runlocked.OWNER_ENV, None); lock.unlink()
        check("15: with no other job the export takes the lock, and releases it", es._take_job_lock() is True and lock.exists() and (runlocked.release() or not lock.exists()))

    # 7. nothing deploys a half-replaced site
    live, auto = (HERE / "live.py").read_text(encoding="utf-8"), (HERE / "safe_autopush.py").read_text(encoding="utf-8")
    check("16: both deploy paths stop while the marker exists",
          live.index("_site.publishing") < live.index("publish_guard.make_tree(") and auto.index("_site.publishing") < auto.index("r = live._deploy("))
    src = (HERE / "export_static.py").read_text(encoding="utf-8"); body = src[src.index("def _export()"):]
    check("17: recovery runs before anything is deleted or built", body.index("recover_interrupted_publish(") < body.index("_rmtree_safe(build_dir)"))
finally:
    shutil.rmtree(box, ignore_errors=True)

print("FAILED: %s" % FAILED if FAILED else "ALL ASSERTIONS PASSED")
sys.exit(1 if FAILED else 0)
