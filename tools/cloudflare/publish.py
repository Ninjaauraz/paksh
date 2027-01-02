"""Brings the last finished edition to Cloudflare. Needs this computer, Node and the owner's own sign-in; not Vercel, GitHub, Claude or Codex.

    py tools/cloudflare/publish.py              build and check only; nothing leaves this computer
    py tools/cloudflare/publish.py --go         the same, then upload and look at the result   (--again: also an edition that is there already)
    py tools/cloudflare/publish.py status       what is shown now, what waits here, how the last attempt went
    py tools/cloudflare/publish.py back         show the edition before this one again
    py tools/cloudflare/publish.py old          earlier uploads that are still readable at their own address   (--delete removes them)
    py tools/cloudflare/publish.py signin       sign in to Cloudflare once, in the browser

live.py --deploy --host cloudflare calls it with --go after each update. Whatever goes wrong before the host has everything, the
edition before stays on show: Cloudflare switches over in one step. An upload that was cut off is simply started again; files that
arrived are not sent twice. Results: exit 0 good, 1 stopped and nothing changed, 2 uploaded but look at it."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROD = Path(os.environ.get("PAKSH_PROD", r"C:\paksh_project\paksh")).resolve()
WORK = Path(os.environ.get("PAKSH_CF", r"C:\paksh_project\paksh-cloudflare")).resolve()
SITE, OUT = PROD / "_site", WORK / "site"
SHOWN, BEFORE = WORK / "site.shown", WORK / "site.before"      # second names for the same files: hardly any room on the disk
STATE, LOG, SETTINGS = WORK / "state.json", WORK / "publish.log", WORK / "settings.json"
PROJECT = "paksh"
URL = os.environ.get("PAKSH_CF_URL", "https://paksh.pages.dev")
WAITS = (30, 120)                   # seconds before the second and the third attempt; then it waits for the next update
UPLOAD_LIMIT = 40 * 60
SIGNED_OUT = re.compile(r"(?i)not logged in|not authenticated|authentication error|CLOUDFLARE_API_TOKEN|failed to fetch auth token|\bcode: (?:10000|9109|10001)\b|wrangler login")
MAIL = re.compile(r"[\w.%+-]+@[\w.-]+\.\w+")

sys.path.insert(0, str(HERE))
from build import held_now          # noqa: E402


class Stop(Exception):
    code = 1


def note(text):
    """One line for the screen and for publish.log, which never grows past about 1 MB. No address of a person, no key."""
    text = MAIL.sub("<mail>", text)
    print(text, flush=True)
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 1_000_000:
            LOG.write_text("\n".join(LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-2000:]) + "\n", encoding="utf-8")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%S-") + os.urandom(3).hex()        # never the same twice


def read(f, empty=None):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {} if empty is None else empty


def remember(**new):
    d = {**read(STATE), **new}
    t = STATE.with_suffix(".new")
    t.write_text(json.dumps(d, indent=1), encoding="utf-8")
    os.replace(t, STATE)
    return d


def lock(path):
    """runlocked.py's lock, for the given file."""
    s = importlib.util.spec_from_file_location("lock_" + re.sub(r"\W", "_", path.name), ROOT / "runlocked.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    m.LOCK = path
    return m


def git(*a):
    r = subprocess.run(["git", "--no-optional-locks", "-C", str(PROD), *a], capture_output=True, text=True, encoding="utf-8", timeout=180)
    if r.returncode:
        raise Stop("git %s: %s" % (a[0], r.stderr.strip()[:200]))
    return r.stdout.strip()


def edition():
    if (PROD / "_site.publishing").exists():
        raise Stop("_site is only partly replaced; the next export puts it right")
    if git("status", "--porcelain", "--", "_site"):
        raise Stop("_site has changes that are not committed")
    return git("log", "-1", "--format=%H", "--", "_site")


def run(*a):
    t = time.time()
    r = subprocess.run([sys.executable, "-B", *map(str, a)], capture_output=True, text=True, encoding="utf-8", timeout=3600, env=dict(os.environ, PYTHONUTF8="1"))
    note("  %s: %s, %.0f s" % (Path(a[0]).name, "good" if not r.returncode else "FAILED", time.time() - t))
    if r.returncode:
        raise Stop((r.stdout + r.stderr).strip()[-1200:])
    return r.stdout


def get(path, base=None):
    try:
        with urllib.request.urlopen(urllib.request.Request((base or URL) + path, headers={"User-Agent": "paksh-publish"}), timeout=30) as f:
            return f.status, f.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except OSError:
        return 0, b""


def shown(base=None):
    """What the host shows: {} when it says nothing readable."""
    s, b = get("/data/host.json", base)
    try:
        return json.loads(b) if s == 200 else {}
    except ValueError:
        return {}


def wrangler(*a, limit=300):
    env = dict(os.environ, WRANGLER_SEND_METRICS="false", CI="1")
    if (WORK / "signin").is_dir():
        env["XDG_CONFIG_HOME"] = str(WORK / "signin")
    cmd = ["node", str(WORK / "wrangler/node_modules/wrangler/bin/wrangler.js"), *map(str, a)]
    try:
        r = subprocess.run(cmd, cwd=WORK / "wrangler", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limit, env=env)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "no result after %d s" % limit
    except OSError as e:
        return -1, "", "cannot start Wrangler: %s" % e


def upload(folder, mark):
    """At most three attempts. Before each further one it looks whether the one before did arrive after all."""
    for n in range(len(WAITS) + 1):
        t = time.time()
        rc, out, err = wrangler("pages", "deploy", folder, "--project-name", PROJECT, "--branch", "main", "--commit-hash", mark["edition"],
                                "--commit-message", "Edition " + mark["edition"][:10], "--commit-dirty=true", limit=UPLOAD_LIMIT)
        if rc == 0:
            m = re.findall(r"https://([0-9a-f]+)\.[\w-]+\.pages\.dev", out)
            sent = re.findall(r"Uploaded (\d+) files", out)
            note("  upload: good, %.0f s, %s new files, %s" % (time.time() - t, sent[-1] if sent else "?", m[-1] if m else "?"))
            return m[-1] if m else ""
        why = re.sub(r"\x1b\[[\d;]*m", "", out + err).strip()
        note("  upload: attempt %d failed after %.0f s: %s" % (n + 1, time.time() - t, " ".join(why.split())[-300:]))
        if SIGNED_OUT.search(why):
            raise Stop("Cloudflare wants a new sign-in. The edition before is still shown. Once: py tools\\cloudflare\\publish.py signin")
        if shown().get("made") == mark["made"]:
            note("  but it did arrive")
            return ""
        if n < len(WAITS):
            time.sleep(WAITS[n])
    raise Stop("not uploaded after %d attempts; the edition before is still shown. The next update tries again" % (len(WAITS) + 1))


def story_ids(folder):
    out = set()
    for f in (folder / "_b").glob("*.bin"):
        if f.stem.isdigit():
            with open(f, "rb") as h:
                out |= set(json.loads(h.read(int.from_bytes(h.read(4), "big"))))
    return out


def look(folder, mark):
    """Cloudflare needs some seconds until every page of a new edition is there: a fault counts only when it is still there after a minute."""
    for wait in (10, 20, 30, 0):
        wrong = look_once(folder, mark)
        if not wrong or not wait or "not seen at" in wrong[0]:
            return wrong
        time.sleep(wait)


def look_once(folder, mark):
    """A few requests: the edition, one page of each kind compared with what was uploaded, and every story on hold."""
    for _ in range(12):
        if shown().get("made") == mark["made"]:
            break
        time.sleep(10)
    else:
        return ["the new edition is not seen at " + URL]
    ids = sorted(map(int, story_ids(folder)))
    wrong = []
    new = folder / "story" / ("%d.html" % ids[-1])
    for path, want in (("/", folder / "index.html"), ("/story/%d" % ids[-1], new if new.is_file() else None), ("/story/%d" % ids[len(ids) // 2], None), ("/data/events/%d.json" % ids[0], None)):
        s, b = get(path)
        if s != 200 or not b or want and b != want.read_bytes():
            wrong.append("%s answers %d" % (path, s))
    wrong += ["story %s is on hold but answers" % h for h in sorted(held_now(SITE)) if get("/story/" + h)[0] not in (404, 410)]
    for base in read(SETTINGS).get("also_look_at", ["https://www.paksh.news"]):
        if shown(base).get("made") != mark["made"]:
            wrong.append("%s does not show this edition" % base)
    return wrong


def twin(src, dst):
    """The same files under a second folder, without copying them."""
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, copy_function=os.link)


def finish(folder, mark, stories, name):
    wrong = look(folder, mark)
    remember(**mark, stories=stories, address=name, uploaded=time.strftime("%Y-%m-%d %H:%M:%S"), stage="LOOK AT IT" if wrong else "shown", wrong=wrong)
    if wrong:
        note("UPLOADED, BUT LOOK AT: " + "; ".join(wrong[:6]) + ". To show the edition before: py tools\\cloudflare\\publish.py back")
        return 2
    note("DONE: edition %s, %d stories, seen at %s" % (mark["edition"][:10], stories, URL))
    return 0


def publish(go, again):
    prod, mine = lock(PROD / ".pipeline.lock"), lock(WORK / ".publish.lock")
    parent, took = prod.held_by_parent(), False
    if not mine.acquire("cloudflare"):
        raise Stop("another upload is at work")
    try:
        # the job lock is held only while _site is read, so that an update need not wait for the upload
        if not parent and ROOT == PROD:
            took = prod.acquire("cloudflare")
        held = prod._read_lock()
        if not parent and not took and held and prod._pid_alive(held[1]):
            raise Stop("an update is at work; try again when it has finished")
        head, last = edition(), read(STATE)
        if last.get("edition") == head and last.get("stage") == "shown" and not again and go:
            note("nothing to do: edition %s is there already" % head[:10])
            return 0
        fresh = read(SITE / "data/freshness.json").get("built_at", "")
        if fresh < last.get("built_at", "") and not again:
            raise Stop("this edition (%s) is older than the one on show (%s)" % (fresh, last["built_at"]))
        n = sum(1 for e in os.scandir(SITE / "story") if e.name.endswith(".html"))
        if last.get("stories") and n < 0.97 * last["stories"]:
            raise Stop("%d stories, last time %d" % (n, last["stories"]))
        if shutil.disk_usage(WORK).free < 1.5e9:
            raise Stop("less than 1.5 GB free on the disk")
        note("edition %s, %d stories" % (head[:10], n))
        if last.get("stage") == "uploading":
            note("  the upload of %s was cut off at %s; starting again" % (last.get("trying", "?")[:10], last.get("started", "?")))
        holds = held_now(SITE)
        run(HERE / "build.py", SITE, OUT)
        mark = {"edition": head, "made": stamp(), "built_at": fresh}
        (OUT / "data/host.json").write_text(json.dumps(mark), encoding="utf-8")
        run(HERE / "check.py", SITE, OUT)
        run(HERE / "private_check.py", OUT)
        if edition() != head or held_now(SITE) != holds:
            raise Stop("a new edition or a new hold arrived meanwhile; start again")
        if took:
            prod.release()
            took = False
        if not go:
            note("READY, nothing was uploaded (no --go)")
            return 0
        remember(stage="uploading", trying=head, started=time.strftime("%Y-%m-%d %H:%M:%S"))
        name = upload(OUT, mark)
        rc = finish(OUT, mark, n, name)
        if rc == 0:
            if SHOWN.exists() and read(SHOWN / "data/host.json").get("edition") != head:
                if BEFORE.exists():
                    shutil.rmtree(BEFORE)
                SHOWN.rename(BEFORE)
            twin(OUT, SHOWN)
            if read(SETTINGS).get("delete_old") is True:      # only after the owner has allowed it, see settings.json
                old(True)
        return rc
    finally:
        if took:
            prod.release()
        mine.release()


def back():
    mine = lock(WORK / ".publish.lock")
    if not mine.acquire("cloudflare"):
        raise Stop("another upload is at work")
    try:
        mark = read(BEFORE / "data/host.json")
        if not mark:
            raise Stop("no earlier edition is kept here")
        ids, held = story_ids(BEFORE), held_now(SITE)
        if ids & held:
            raise Stop("the edition before still has a story that is now on hold: %s" % sorted(ids & held))
        note("going back to edition %s, built %s" % (mark["edition"][:10], mark["built_at"]))
        mark["made"] = stamp()
        f = BEFORE / "data/host.json"
        f.unlink()                                            # a second name for the same file exists; do not write into it
        f.write_text(json.dumps(mark), encoding="utf-8")
        return finish(BEFORE, mark, len(ids), upload(BEFORE, mark))
    finally:
        mine.release()


def old(delete):
    """Earlier uploads stay readable at <letters>.paksh.pages.dev. Kept: the one on show, and the one before unless it holds a withdrawn story."""
    rc, out, err = wrangler("pages", "deployment", "list", "--project-name", PROJECT, "--json")
    try:
        L = json.loads(out[out.index("["):])
    except ValueError:
        raise Stop("the list of uploads could not be read: " + " ".join(err.split())[-200:])
    keep = 2 if BEFORE.exists() and not story_ids(BEFORE) & held_now(SITE) else 1
    now = read(STATE).get("address") or ""
    L.sort(key=lambda d: not (now and d["Deployment"].startswith("https://" + now + ".")))      # the one on show first, the others stay newest first
    rest, bad = L[keep:], 0
    note("uploads: %d, kept: %s, older: %d" % (len(L), ", ".join(d["Id"][:8] for d in L[:keep]), len(rest)))
    for d in rest:
        if not delete:
            print("  %s  %s  edition %s" % (d["Deployment"], d["Status"], d["Source"]))
            continue
        rc, out, err = wrangler("pages", "deployment", "delete", d["Id"], "--project-name", PROJECT, "--force")
        bad += rc != 0
        note("  %s %s" % (d["Deployment"], "removed" if rc == 0 else "NOT removed: " + " ".join((out + err).split())[-160:]))
    return 2 if bad else 0


def status():
    s = read(STATE)
    print("Last attempt:   %s, edition %s (%s stories), %s" % (s.get("stage", "none yet"), s.get("edition", "-")[:10], s.get("stories", "-"), s.get("uploaded", "-")))
    for w in s.get("wrong") or []:
        print("   look at:     " + w)
    try:
        head = edition()
        print("Newest here:    %s, built %s UTC%s" % (head[:10], read(SITE / "data/freshness.json").get("built_at"), "" if head == s.get("edition") else "   <- NOT uploaded yet"))
    except Stop as e:
        head = ""
        print("Newest here:    %s" % e)
    held = lock(PROD / ".pipeline.lock")
    h = held._read_lock()
    print("Update running: %s" % ("yes, since " + h[2] if h and held._pid_alive(h[1]) else "no"))
    good = True
    for base in [URL] + read(SETTINGS).get("also_look_at", ["https://www.paksh.news"]):
        m = shown(base)
        good &= bool(m) and m.get("edition") == s.get("edition")
        print("%-28s %s" % (base.split("//")[1] + ":", "edition %s, built %s UTC" % (m["edition"][:10], m["built_at"]) if m else "no answer"))
    if LOG.exists():
        print("Last lines of %s:" % LOG)
        print("\n".join("   " + x for x in LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-6:]))
    return 0 if good and head == s.get("edition") else 1


def signin():
    (WORK / "signin").mkdir(exist_ok=True)      # its own place, so that every window on this computer uses the same sign-in
    env = dict(os.environ, WRANGLER_SEND_METRICS="false", XDG_CONFIG_HOME=str(WORK / "signin"))
    return subprocess.run(["node", str(WORK / "wrangler/node_modules/wrangler/bin/wrangler.js"), "login"], cwd=WORK / "wrangler", env=env).returncode


def main(a):
    known = {"--go", "--again", "--delete", "status", "back", "old", "signin"}
    if set(a) - known:
        print(__doc__)
        return 1
    try:
        if "status" in a:
            return status()
        if "signin" in a:
            return signin()
        if "old" in a:
            return old("--delete" in a)
        if "back" in a:
            return back()
        return publish("--go" in a, "--again" in a)
    except (Stop, subprocess.TimeoutExpired, OSError) as e:
        note("STOPPED, nothing changed on the website: %s" % e)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
