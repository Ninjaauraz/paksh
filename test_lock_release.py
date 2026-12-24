"""test_lock_release.py - a job lock is removed even while something is reading it (Windows refuses the delete).
Run: py test_lock_release.py   (uses a temporary folder)"""
import os
import tempfile
import threading
import time
from pathlib import Path

import runlocked

F = []


def check(label, cond):
    print("  %s ... %s" % (label, "OK" if cond else "FAIL"))
    if not cond:
        F.append(label)


with tempfile.TemporaryDirectory() as d:
    runlocked.LOCK = Path(d) / ".pipeline.lock"

    def hold(seconds):
        up = threading.Event()

        def go():
            with open(runlocked.LOCK):
                up.set()
                time.sleep(seconds)
        t = threading.Thread(target=go)
        t.start()
        up.wait()
        return t
    check("lock taken", runlocked.acquire("one"))
    t = hold(0.4)
    runlocked.release()
    t.join()
    check("released although a reader had it open", not runlocked.LOCK.exists())
    check("the same process can take it again", runlocked.acquire("two"))
    if os.name == "nt":
        t = hold(0.6)
        check("a delete that stays refused is reported, not raised", runlocked._unlink_lock(tries=2, wait=0.01) is False)
        t.join()
    runlocked.release()
print("FAILED: " + ", ".join(F) if F else "ALL ASSERTIONS PASSED")
raise SystemExit(1 if F else 0)
