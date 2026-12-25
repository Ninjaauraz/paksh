"""run_tests.py - run every test_*.py (and tests/test_*.py) in parallel, ISOLATED from production data.

    py run_tests.py                          # everything, 4 at a time
    py run_tests.py export story             # only files whose name contains one of these words
    py run_tests.py --data-dir C:\\temp\\copy  # tests that need a corpus use this COPY of the database

Why a runner: each test is a standalone script, and by default a script on this PC resolves its database through
%LOCALAPPDATA%\\Paksh\\data_dir.txt - i.e. the LIVE database. This runner gives every test its own LOCALAPPDATA that
points at an isolated directory instead, and strips the AI provider keys, so a test run can never write to production
data or spend API quota. It refuses to run against the known production directory.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRODUCTION_DIR = r"D:\Paksh_Data"
KEY_HINTS = ("API_KEY", "_TOKEN", "_SECRET")


def isolated_env(data_dir, box):
    env = {k: v for k, v in os.environ.items() if not any(h in k.upper() for h in KEY_HINTS)}
    real_local = os.environ.get("LOCALAPPDATA", "")
    env.pop("PAKSH_DATA_DIR", None)
    env["LOCALAPPDATA"] = str(box)
    if real_local:                       # browsers for the end-to-end tests live in the real profile
        env.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.join(real_local, "ms-playwright"))
    if data_dir:
        cfg = Path(box) / "Paksh"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "data_dir.txt").write_text(str(data_dir), encoding="utf-8")
    env["SUPABASE_URL"] = "http://127.0.0.1:9"   # nothing listens there: no test can reach the real account service
    env["PAKSH_TIMINGS"] = "0"                    # tests that run live.main() must not add records to cycle_timings.jsonl
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_one(path, env, timeout):
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, str(path)], cwd=str(ROOT), env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout)
        rc, out = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired as e:
        rc, out = "timeout", str(e)
    return {"test": path.name, "rc": rc, "seconds": round(time.time() - t0, 1), "output": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("words", nargs="*")
    ap.add_argument("--data-dir")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--json", help="write full results here")
    a = ap.parse_args()
    if a.data_dir and os.path.normcase(os.path.abspath(a.data_dir)) == os.path.normcase(PRODUCTION_DIR):
        sys.exit("Refusing to test against the production data directory. Use a copy.")
    files = sorted(ROOT.glob("test_*.py")) + sorted((ROOT / "tests").glob("test_*.py"))
    if a.words:
        files = [f for f in files if any(w in f.name for w in a.words)]
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="paksh_tests_") as box:
        env = isolated_env(a.data_dir, box)
        with ThreadPoolExecutor(a.jobs) as ex:
            res = list(ex.map(lambda f: run_one(f, env, a.timeout), files))
    bad = [r for r in res if r["rc"] != 0]
    for r in bad:
        print("\n--- FAIL %s (exit %s, %.1fs)\n%s" % (r["test"], r["rc"], r["seconds"], r["output"][-1500:]))
    print("\n%d files: %d passed, %d failed, %.0fs" % (len(res), len(res) - len(bad), len(bad), time.time() - t0))
    for r in sorted(res, key=lambda r: -r["seconds"])[:3]:
        print("  slowest: %s %.1fs" % (r["test"], r["seconds"]))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
