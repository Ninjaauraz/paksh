"""
live.py - keep Paksh fresh, hands-off. One long-running process: every CYCLE
minutes it runs the full pipeline (ingest + GDELT + cluster + summarize +
export), ripens a few extractive events via backfill, and - if you ask it to -
commits and pushes so Vercel redeploys. Leave it running in a terminal window;
press Ctrl-C to stop.

    set PAKSH_LLM_BACKEND=gemini
    py live.py                 # refresh every 1 min (no auto-deploy)
    py live.py --deploy        # also git commit+push each cycle (Vercel redeploys)
    py live.py --every 15      # change cadence (minutes)
    py live.py --backfill 10   # upgrade up to N extractive events each cycle
    py live.py --once          # run a single cycle and exit (good for testing)
    py live.py --deploy --host cloudflare           # publish to Cloudflare only (no GitHub, no Vercel)
    py live.py --deploy --host vercel,cloudflare    # to both; one failing does not stop the other
    py live.py --publish       # no new news: export the site again and publish it through the same checks (releases, corrections); --host as above

The Gemini key must live in your environment (or a .gitignored .env) - NEVER in
this file or the repo. live.py only inherits whatever PAKSH_LLM_BACKEND /
GEMINI_API_KEY you've set, so child runs use the same backend.
"""

import collections
import datetime
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

import cycle_timings as timings
import paksh_paths
import publish_guard
import runlocked

PY = sys.executable
CYCLE_MIN = 12
BACKFILL_N = 100
HOSTS = ("vercel",)        # where --deploy publishes; --host changes it. Without --host all is as it always was
ALL_HOSTS = ("vercel", "cloudflare")

# Phase 21-fix (2026-09-23): live.py is Paksh's one production launcher (no scheduled
# task or shortcut starts it - it is always run by hand in a terminal, per this
# module's own docstring). Two incidents showed that letting every child process in
# the chain (refresh.py -> ingest/gdelt/cluster/analyze -> backfill -> export_static)
# independently re-derive the data directory from LOCALAPPDATA/data_dir.txt is
# fragile: LOCALAPPDATA can be absent (2026-09-22) or simply resolve to something
# that doesn't have data_dir.txt set up (2026-09-23) in whatever terminal happens to
# be running it, and neither is visible until the wrong (repo-local) database has
# already been used. So live.py now resolves the production data directory ONCE,
# explicitly, here - not via LOCALAPPDATA - and every child inherits it as a normal
# environment variable (subprocess.run() with no `env=` override already inherits
# the parent's os.environ, which is how PAKSH_LLM_BACKEND/PAKSH_BACKEND below already
# propagate). paksh_paths.require_ready() additionally requires a validated
# production marker inside this directory before trusting it - see paksh_paths.py.
PRODUCTION_DATA_DIR = r"D:\Paksh_Data"

# Phase 25B-D: live.py previously printed to stdout only - if the terminal was
# closed, or this ran headless with output not redirected, a crashed cycle at
# 3 AM left zero trace on disk. LOG_PATH matches the project's existing
# refresh_log.txt/reframe_log.txt/autopush_log.txt/backup_log.txt convention.
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_log.txt")
LOG_MAX_BYTES = 5 * 1024 * 1024   # bounded log: truncate rather than grow forever


def _stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


_BARE_KEY_RE = re.compile(r"(?i:bearer\s+)[\w\-.~+/]{12,}=*|\b(?:AIza|gsk_|csk-|sk-|gh[pousr]_|github_pat_|sb_secret_)[\w\-]{12,}|://[^/\s:@]+:[^/\s@]+@")
_SECRET_RE = re.compile(r"(key|token|secret|password|apikey)[\"'=:\s]+[\w\-\.]{12,}", re.IGNORECASE)


def _redact(text: str) -> str:
    """Best-effort scrub before anything reaches the log file - a crash
    message that happens to embed a key/token (e.g. an HTTP client's error
    including the request URL) must never be written verbatim."""
    text = _BARE_KEY_RE.sub("<redacted>", text)
    return _SECRET_RE.sub(lambda m: m.group(0).split(m.group(1))[0] + m.group(1) + "=<redacted>", text)


def _rotate_if_large():
    try:
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > LOG_MAX_BYTES:
            with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            keep = lines[-2000:]   # keep the most recent slice rather than the whole history
            with open(LOG_PATH, "w", encoding="utf-8") as f:
                f.writelines(keep)
    except OSError:
        pass   # logging must never be the reason a cycle fails


def _log(msg: str):
    """Prints (unchanged console behavior) AND appends to live_log.txt, so a
    crash or a closed terminal always leaves a durable, on-disk record."""
    print(msg)
    try:
        _rotate_if_large()
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"[{_stamp()}] {_redact(msg)}\n")
    except OSError:
        pass   # logging must never be the reason a cycle fails


FAILURE_TAIL_LINES = 40


def _run(args):
    with timings.span(lambda: os.path.basename(args[0]).split(".")[0].replace("export_static", "export")) as s:
        rc = _run_program(args)
        s.exit(rc)
        return rc


def _run_program(args):
    """Run one pipeline script. Its output still streams to this window; if it fails, the last lines
    are also written to live_log.txt. (Before this, the log only said "failed": the reason was lost
    with the terminal - which is why the November 2026 failures left no error message.)"""
    _log(f"  $ {os.path.basename(PY)} {' '.join(args)}")
    tail = collections.deque(maxlen=FAILURE_TAIL_LINES)
    env = timings.child_env(dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8"))
    p = subprocess.Popen([PY, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                         text=True, encoding="utf-8", errors="replace")
    try:
        for line in p.stdout:
            tail.append(line.rstrip("\n"))
            try:
                sys.stdout.write(line)
                sys.stdout.flush()
            except (OSError, UnicodeError):
                pass                      # a console that cannot show a character must not stop the run
        rc = p.wait()
    except BaseException:                 # Ctrl-C: do not leave the child running behind us
        p.terminate()
        p.wait()
        raise
    if rc != 0:
        _log(f"  ! {args[0]} exited with code {rc}. Last output:\n" + "\n".join("    | " + t for t in tail))
    return rc


def _git_exe():
    """Find git: PATH first, then the copy GitHub Desktop bundles."""
    g = shutil.which("git")
    if g:
        return g
    pat = os.path.expandvars(
        r"%LOCALAPPDATA%\GitHubDesktop\app-*\resources\app\git\cmd\git.exe")
    hits = glob.glob(pat)
    return hits[0] if hits else None


GIT_TIMEOUT_S = 180          # local git operations
GIT_NET_TIMEOUT_S = 300      # fetch / ls-remote
GIT_PUSH_TIMEOUT_S = 1800    # one whole push: a release is about 60 MB and must never go out in pieces


def _git(git, args, timeout=GIT_TIMEOUT_S):
    """Run one git command with a bounded timeout. Returns (returncode, stdout, stderr);
    a timeout or OS error is reported as returncode -1, never raised."""
    try:
        r = subprocess.run([git, *args], capture_output=True, text=True, timeout=timeout,
                           cwd=os.path.dirname(os.path.abspath(__file__)))
        return r.returncode, (r.stdout or ""), (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "", f"timeout after {timeout}s"
    except OSError as e:
        return -1, "", f"{type(e).__name__}: {e}"


def _git_lock_present():
    """True if .git/index.lock exists. This file is NEVER deleted automatically: its
    owner cannot be established from here (GitHub Desktop, a hung git, another clone
    operation), so the safe response is to skip this cycle's deploy and say why."""
    return os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".git", "index.lock"))


def _here():
    return os.path.dirname(os.path.abspath(__file__))


def _guard(when, look):
    """publish_guard.py decides; a check that cannot run counts as a refusal. Returns "" or why nothing is published."""
    try:
        bad = look()
    except Exception as e:                       # noqa: BLE001 - never publish on a check that did not finish
        bad = [f"the check itself failed ({type(e).__name__}: {e})"]
    if not bad:
        return ""
    _log(f"  ! NOT PUBLISHED - stopped by publish_guard.py {when}; the website stays as it was:")
    for b in bad[:20]:
        _log("    | " + b)
    return f"publish guard: {len(bad)} problem(s)"


def _deploy(label=None):
    """Publish the finished website: commit exactly what publish_guard.py has checked, push exactly that commit, read it back.
    Returns how far it got; "deployed" is only claimed once the REMOTE branch head has been read back and equals our commit:

        commit_ok  - a local commit of _site/ was created (or nothing new to commit)
        push_ok    - `git push` exited 0 within its timeout
        remote_ok  - `git ls-remote` shows the remote branch head == our commit

    (Vercel's own build is not observable from git; remote_ok means the push reached GitHub, not that the site finished building.)

    The commit contains _site/ and nothing else. It is prepared beside Git's staging area (publish_guard.make_tree), searched there, and
    only then becomes a commit, so what was checked and what is pushed are the same thing, and files somebody staged stay staged.
    No automatic lock deletion, no stash, no rebase: when the remote has moved ahead, a person integrates it."""
    res = {"commit_ok": False, "push_ok": False, "remote_ok": False, "detail": ""}

    def stop(detail, text=""):
        res["detail"] = detail
        if text:
            _log("  ! " + text)
        return res

    git = _git_exe()
    if not git:
        return stop("git not found", "git not found (PATH or GitHub Desktop). Skipping push.")
    if _git_lock_present():
        return stop(".git/index.lock present", ".git/index.lock exists - Git may be active (GitHub Desktop or another git process). "
                    "NOT removing it automatically. Deploy skipped this cycle; close the other Git tool or "
                    "remove the lock yourself once you are sure no git process is running.")
    rc, out, err = _git(git, ["rev-parse", "--abbrev-ref", "HEAD"])
    branch = out.strip()
    if rc != 0 or not branch or branch == "HEAD":
        return stop("cannot determine branch", f"deploy skipped - cannot determine the current branch ({err.strip()[:120] or branch}).")
    if os.path.exists(os.path.join(_here(), "_site.publishing")):
        return stop("the last publish on this PC is unfinished", "deploy skipped - _site is only partly replaced. The next export puts the previous site back.")

    # What is public now at each host? Everything below is compared with that. Never rewrite local history: only see whether GitHub moved.
    timings.mark("git_compare")
    hosts, refused, ahead = list(HOSTS), [], 0
    if "vercel" in hosts:
        why = ""
        rc, _o, err = _git(git, ["fetch", "origin", branch], timeout=GIT_NET_TIMEOUT_S)
        if rc != 0:
            why = ("git fetch failed", f"git fetch failed or timed out: {err.strip()[:200]}")
        else:
            rc, out, err = _git(git, ["rev-list", "--left-right", "--count", f"HEAD...origin/{branch}"])
            try:
                ahead, behind = (int(x) for x in out.split())
                if behind > 0:
                    why = (f"remote is {behind} commit(s) ahead", f"origin/{branch} has {behind} commit(s) this checkout lacks "
                           f"(a push from elsewhere). Integrate manually (GitHub Desktop); not rebasing automatically.")
            except ValueError:
                why = ("cannot compare with remote", f"cannot compare with origin/{branch}: {err.strip()[:200]}")
        if why:
            hosts.remove("vercel")
            refused.append("vercel: " + why[0])
            if not hosts:
                return stop(why[0], "deploy stopped - " + why[1])
            _log("  ! not to GitHub this time - " + why[1])

    timings.mark("git_stage")
    new = {}

    def look():
        """One set of rules for all hosts. What is wrong with the website or the hold list stops all of them; a host that does not
        say what it shows, or a program that is not approved there, stops only that one."""
        bases, held, bad, own = {}, set(), [], {}
        for h in hosts:
            try:
                bases[h] = publish_guard.baseline(_here(), branch, host=h)
            except Exception as e:               # noqa: BLE001
                own[h] = [f"{h}: {e}"]
        for h, base in bases.items():
            ids, wrong = publish_guard.hold_list_problems(_here(), base)
            held |= ids
            bad += wrong
            own[h] = [f"{h}: {x}" for x in publish_guard.source_problems(_here(), base)]
        bad = list(dict.fromkeys(bad)) + publish_guard.receipt_problems(_here())
        for h in [h for h in hosts if own.get(h)]:
            if len(hosts) == 1:
                bad += own[h]
                break
            hosts.remove(h)
            refused.append(f"{h}: publish guard")
            _log("  ! NOT PUBLISHED there - " + "; ".join(own[h][:5]))
        if not bad:
            new["tree"], new["held"] = publish_guard.make_tree(_here()), held
            bad = publish_guard.tree_problems(_here(), new["tree"], held) + publish_guard.receipt_problems(_here())     # again: nothing moved meanwhile
        return bad

    bad = _guard("before the commit", look)
    if bad:
        return stop(bad)

    timings.mark("git_commit")
    rc, head, err = _git(git, ["rev-parse", "HEAD"])
    rc2, now, err2 = _git(git, ["rev-parse", "HEAD^{tree}"])
    head = head.strip()
    if rc != 0 or rc2 != 0 or not head:
        return stop("cannot read the last commit", f"deploy stopped - cannot read the last commit: {(err or err2).strip()[:200]}")
    if new["tree"] == now.strip():
        sha = head
        res["commit_ok"] = True
        if ahead == 0 and hosts == ["vercel"]:
            _log("  nothing new to deploy this cycle.")
            res["remote_ok"] = True
            return stop("nothing new")
    else:
        msg = (f"auto: {label} content update " if label else "live refresh ") + datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        rc, out, err = _git(git, ["commit-tree", new["tree"], "-p", head, "-m", msg])
        sha = out.strip()
        if rc == 0:                              # only if nobody committed in between
            rc, _o, err = _git(git, ["update-ref", "-m", "commit: " + msg, "refs/heads/" + branch, sha, head])
        if rc != 0 or not sha:
            return stop("git commit failed", f"deploy stopped - git commit failed: {err.strip()[:200]}")
        res["commit_ok"] = True
        rc, _o, err = _git(git, ["add", "-A", "--", "_site"])      # Git's own staging area follows; anything else in it is left alone
        if rc != 0:
            _log(f"  note: the staging area does not know the new website yet ({err.strip()[:120]}); harmless, the next update puts it right.")

    if "vercel" not in hosts:            # the commit stays here: it says which edition this is, and lets an earlier one be found again
        return stop("; ".join(refused) or "committed on this computer, not sent to GitHub")

    bad = _guard("before the push", lambda: publish_guard.source_problems(_here(), publish_guard.baseline(_here(), branch)))
    if bad:
        return stop(bad)

    timings.mark("git_push")
    rc, _o, err = _git(git, ["push", "origin", f"{sha}:refs/heads/{branch}"], timeout=GIT_PUSH_TIMEOUT_S)
    if rc != 0:
        return stop("git push failed", f"push FAILED or timed out - NOT deployed ({err.strip()[:200]}). "
                    f"Local commit exists; will be retried next cycle.")
    res["push_ok"] = True

    # Authoritative read-back: ask the remote itself for the branch head.
    timings.mark("remote_receipt")
    rc, out, err = _git(git, ["ls-remote", "origin", f"refs/heads/{branch}"], timeout=GIT_NET_TIMEOUT_S)
    remote_head = out.split()[0] if rc == 0 and out.split() else ""
    if rc != 0 or not remote_head or remote_head != sha:
        return stop("remote read-back mismatch", f"push exited 0 but the remote head could NOT be verified "
                    f"(remote={remote_head[:10] or 'unknown'}, local={sha[:10]}). "
                    f"Treat as NOT deployed until confirmed.")
    res["remote_ok"] = True
    res["detail"] = f"remote {remote_head[:10]} verified"
    publish_guard.remember_holds(_here(), new["held"])
    if publish_guard.consume(_here(), sha):
        _log("  the release approval has been used up.")
    _log(f"  pushed and verified: origin/{branch} = {remote_head[:10]} "
         f"(GitHub received the commit; Vercel build status is not checked here)")
    return res


def _verify_production_db_identity():
    """Phase 21-fix round 2 (2026-09-23): the 79-minutes-old live.py process that
    caused the 457-event export guard trip proved that setting PAKSH_DATA_DIR once,
    at process startup, is not enough on its own - a long-running process's
    os.environ is fixed for its entire lifetime the moment main() finishes its
    one-time setup, so a process already running when this fix was DEPLOYED never
    picks it up, and every cycle it runs keeps inheriting the same stale (missing
    PAKSH_DATA_DIR) environment into refresh.py -> ingest/cluster/analyze ->
    export_static.py. That earlier chain still let the export-collapse guard catch
    it, but only after burning a full ~28-minute cycle first. This re-verifies, at
    the START of EVERY cycle (not just once at process launch), that this process's
    environment resolves to EXACTLY the known production database path - not just
    "some validated marker exists somewhere". Any mismatch is fatal: raises
    SystemExit (a BaseException, so the loop's `except Exception` below does NOT
    swallow it - this must stop the whole process, not just skip one cycle, since
    a stale environment will stay stale for every future cycle too)."""
    expected = Path(PRODUCTION_DATA_DIR) / "database" / paksh_paths.DB_NAME
    try:
        paksh_paths.require_ready(paksh_paths.db_path())
    except paksh_paths.DataDirError as e:
        _log(f"FATAL: production database identity check failed - {e}")
        sys.exit(1)
    actual = paksh_paths.db_path()
    if actual != expected:
        _log(f"FATAL: production database identity check failed - resolved DB_PATH "
             f"{actual} does not match the expected production path {expected}. "
             f"Refusing to ingest/cluster/analyze/export against an unverified "
             f"database. This process's environment may predate a path-resolution "
             f"fix (PAKSH_DATA_DIR={os.environ.get('PAKSH_DATA_DIR')!r}) - restart it.")
        sys.exit(1)


def _hosts_missing(d):
    """After _deploy(): sends the edition to Cloudflare when that is wanted. Returns the hosts that do not have it, with the reason."""
    bad = []
    if "vercel" in HOSTS and isinstance(d, dict) and not d.get("remote_ok"):
        bad.append(f"vercel: {d.get('detail')}")
    if "cloudflare" in HOSTS:             # the same guard again there, its own three attempts; whatever happens, the next cycle goes on
        if not d.get("commit_ok"):
            bad.append(f"cloudflare: not tried, {d.get('detail')}")
        elif _run(["tools/cloudflare/publish.py", "--go"]) != 0:
            bad.append("cloudflare: see the lines above")
    return bad


def cycle(deploy, backfill_n):
    stamp = datetime.datetime.now().strftime("%H:%M:%S")
    backend = os.environ.get("PAKSH_LLM_BACKEND", "ollama")
    started = time.monotonic()
    _log(f"\n=== cycle @ {stamp}  backend={backend} ===")
    _log("  cycle started")
    _verify_production_db_identity()

    # Phase 25B-A: share the SAME .pipeline.lock the scheduled Task Scheduler
    # jobs use (via runlocked.py) for the whole DB-writing span of this cycle
    # (refresh -> backfill -> export -> deploy), not just one subprocess call.
    # If a scheduled job (or another live.py) already holds it, defer - do
    # nothing this cycle rather than write paksh.db/_site/git concurrently.
    # The outer loop is untouched: we just return early and try again next
    # sleep interval, exactly like the existing "refresh failed" defer path.
    if not runlocked.acquire("live"):
        _log("  cycle skipped - another pipeline job holds the lock; will retry next cycle.")
        return
    try:
        # The export after backfill publishes everything, so skip refresh.py's own export when backfill
        # will run: exporting twice added ~27 minutes to every cycle for a build that was replaced at once.
        refresh_args = ["refresh.py", "--gdelt"] + (["--no-export"] if backfill_n > 0 else [])
        if _run(refresh_args) != 0:
            _log(f"  cycle failed (stage: refresh.py --gdelt) after {time.monotonic()-started:.0f}s; "
                 f"will retry next cycle.")
            return
        if backfill_n > 0:
            _run(["backfill.py", "--cap", str(backfill_n)])
            if _run(["export_static.py"]) != 0:      # publish the backfilled upgrades
                _log("  cycle stopped (stage: export_static.py failed) - NOT deploying; "
                     "the previous _site is untouched or was restored by the exporter.")
                return
        if deploy:
            with timings.span("publish"):
                d = _deploy()
            timings.published(d)
            bad = _hosts_missing(d)
            if bad:
                _log(f"  cycle finished WITHOUT a verified deploy ({'; '.join(bad)}).")
                return
        _log(f"  cycle completed in {time.monotonic()-started:.0f}s")
    finally:
        runlocked.release()


LOOP_LOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pipeline.lock.loop")
NEXT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pipeline.lock.next")


def _loop_lock():
    """A second copy of runlocked's lock: held as long as the loop runs, so that there is only one loop in this folder."""
    spec = importlib.util.spec_from_file_location("loop_lock", runlocked.__file__)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.LOCK = Path(LOOP_LOCK)
    return m


def _say_next(text):
    try:
        with open(NEXT_FILE, "w", encoding="utf-8") as f:
            json.dump({"next": text}, f)
    except OSError:
        pass


def _rest(minutes):
    """Waits by the clock on the wall. time.sleep alone stands still while the computer sleeps, so the next update came later by
    just that time. After waking up it gives the network a minute."""
    due, started = time.time() + minutes * 60, time.monotonic()
    while time.time() < due and time.monotonic() - started < minutes * 60:
        time.sleep(max(1, min(60, due - time.time())))
    late = time.time() - due
    if late > 120:
        _log(f"  the computer was asleep; the update is {late/60:.0f} min late.")
        time.sleep(60)


USAGE = """py live.py [--once] [--deploy | --publish] [--host vercel|cloudflare|vercel,cloudflare] [--every MINUTES] [--backfill STORIES]
Collects news and builds the site, again and again until Ctrl+C. --once: one time. --deploy: also publishes it.
--publish: no new news; builds the site again and publishes it once."""


def _check_args(args):
    """This program writes to the live database as soon as it runs, so it starts only when it understands every word."""
    if {"--help", "-h", "/?", "help"} & set(args):
        print(USAGE)
        sys.exit(0)
    wrong, i = [], 0
    while i < len(args):
        a = args[i]
        if a in ("--every", "--backfill"):
            i += 1
            if i >= len(args) or not args[i].isdigit() or (a == "--every" and int(args[i]) < 1):
                wrong.append(a + " needs a number")
        elif a == "--host":
            i += 1                        # its value is checked in main()
        elif a not in ("--once", "--deploy", "--publish"):
            wrong.append("unknown: " + a)
        i += 1
    if wrong:
        print("NOT STARTED. " + "; ".join(wrong) + "\n" + USAGE)
        sys.exit(2)


def publish_once():
    """`--publish`: one export and one guarded publication, under the same lock as an update. 0 when it is public."""
    _log("\n=== publishing by hand ===")
    _verify_production_db_identity()
    if not runlocked.acquire("publish"):
        _log("  not started - another Paksh job is running. Try again when it has finished.")
        return 1
    try:
        def look():
            bases = [publish_guard.baseline(_here(), "main", host=h) for h in HOSTS]
            return [x for b in bases for x in publish_guard.hold_list_problems(_here(), b)[1] + publish_guard.source_problems(_here(), b)]
        if _guard("before building", look) or _run(["export_static.py"]) != 0:
            return 1
        bad = _hosts_missing(_deploy())
        if bad:
            _log(f"  NOT public everywhere ({'; '.join(bad)}).")
        return 1 if bad else 0
    finally:
        runlocked.release()


def main():
    args = sys.argv[1:]
    _check_args(args)
    deploy = "--deploy" in args
    once = "--once" in args
    every, backfill_n = CYCLE_MIN, BACKFILL_N
    if "--every" in args:
        every = int(args[args.index("--every") + 1])
    if "--host" in args:
        global HOSTS
        i = args.index("--host") + 1
        HOSTS = tuple(h.strip().lower() for h in (args[i] if i < len(args) else "").split(",") if h.strip())
        if not HOSTS or set(HOSTS) - set(ALL_HOSTS):
            print("--host: one of, or both with a comma: " + ", ".join(ALL_HOSTS))
            sys.exit(2)
    if "--backfill" in args:
        backfill_n = int(args[args.index("--backfill") + 1])

    # Use the fast backends by DEFAULT even when this terminal didn't inherit the
    # setx'd env vars - setx never reaches already-open terminals or apps that cache
    # their environment (VS Code, GitHub Desktop), which is the #1 reason a plain
    # `py live.py` shows backend=ollama. Children (refresh -> cluster/analyze) inherit
    # these via the environment. An explicitly-set env var still overrides (setdefault).
    os.environ.setdefault("PAKSH_LLM_BACKEND", "pool")      # Groq/Gemini summary pool
    os.environ.setdefault("PAKSH_BACKEND", "cloudflare")    # Cloudflare bge-m3 embeddings
    os.environ.setdefault("PYTHONUTF8", "1")                # UTF-8 for child processes
    # Explicit, authoritative production data directory - see PRODUCTION_DATA_DIR
    # above. setdefault (not a plain assignment) so an operator who explicitly sets
    # PAKSH_DATA_DIR themselves before running live.py (e.g. to point at a
    # deliberately different location) is still respected.
    os.environ.setdefault("PAKSH_DATA_DIR", PRODUCTION_DATA_DIR)

    # Fail closed HERE, at startup, in the terminal someone is actually watching -
    # not silently, three subprocesses deep, the first time some child happens to
    # touch the database. _verify_production_db_identity() is ALSO called at the
    # top of every single cycle() (not just here, once) - a long-running process's
    # environment never changes after this point, so a fix deployed while this
    # process is already running would otherwise go undetected until this process
    # is restarted; re-checking every cycle at least makes that failure immediate
    # and cheap instead of a wasted ~28-minute cycle ending at the export guard.
    _verify_production_db_identity()
    _log(f"Paksh data directory: {paksh_paths.describe()}")
    if "--publish" in args:
        sys.exit(publish_once())

    backend = os.environ.get("PAKSH_LLM_BACKEND", "ollama")
    emb = os.environ.get("PAKSH_BACKEND", "ollama")
    _log(f"Paksh live: every {every} min | backfill {backfill_n}/cycle | "
         f"deploy={deploy}{' to ' + ' + '.join(HOSTS) if deploy else ''} | summaries={backend} | embeddings={emb}")
    if backend == "ollama":
        _log("NOTE: summary backend is OLLAMA (slow, ~80 min/cycle). "
             "Set PAKSH_LLM_BACKEND=pool (Groq/Gemini) for a fast cadence.")
    if deploy and not _git_exe():
        _log("NOTE: --deploy set but git not found; pushes will be skipped.")
    loop = None
    if not once:
        loop = _loop_lock()
        if not loop.acquire("loop"):
            _log("NOT STARTED: regular updates already run in another window.")
            sys.exit(3)
    _log("Ctrl-C to stop.\n")

    try:
        while True:
            # Phase 25B-D: an ordinary exception inside one cycle (a bug in a
            # child script, a transient environment problem, anything not
            # already caught inside cycle()/its subprocesses) must not kill
            # this whole always-on loop - the prior behavior was that only
            # KeyboardInterrupt was handled, so any other exception took the
            # entire process down with zero durable record of why. Log the
            # full traceback, then continue to the next scheduled cycle,
            # exactly like the existing "refresh failed this cycle; will
            # retry next cycle" pattern. KeyboardInterrupt/SystemExit are
            # BaseException, not Exception, so they still propagate to the
            # outer handler below untouched - Ctrl-C still stops the loop.
            if loop:
                _say_next("")
            try:
                with timings.cycle(every, deploy, once):
                    cycle(deploy, backfill_n)
            except Exception:
                _log("  ! cycle raised an unhandled exception - logging and continuing "
                     "(the always-on loop does not stop for this):")
                _log(_redact(traceback.format_exc()))
            if once:
                break
            _log(f"  sleeping {every} min ...")
            _say_next(time.strftime("%H:%M", time.localtime(time.time() + every * 60)))
            _rest(every)
    except KeyboardInterrupt:
        _log("\nstopped. NOTHING NEW IS PUBLISHED until this is started again.")
    finally:
        if loop:
            loop.release()


if __name__ == "__main__":
    main()