"""Brings the last finished edition to Cloudflare. Needs this computer, Node and the owner's own sign-in; not Vercel, GitHub, Claude or Codex.

    py tools/cloudflare/publish.py              build and check only; nothing leaves this computer
    py tools/cloudflare/publish.py --go         the same, then upload and look at the result   (--again: also an edition that is there already)
    py tools/cloudflare/publish.py verify       look again at the edition on show; sends nothing, and puts the record here right only when all is good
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
SETTLE = (5, 10, 20, 30)            # seconds between looks at a page that does not answer yet after the switch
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


def ask(path, base=None):
    """One answer: status, body, and the few headers that explain a fault. Never the body in a log."""
    base = base or URL
    a = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "host": base.split("//")[-1], "path": path, "status": 0, "body": b""}
    try:
        with urllib.request.urlopen(urllib.request.Request(base + path, headers={"User-Agent": "paksh-publish"}), timeout=30) as f:
            a.update(status=f.status, body=f.read(), head=f.headers)
            if f.url != base + path:
                a["led to"] = f.url.split("?")[0][:200]
    except urllib.error.HTTPError as e:
        a.update(status=e.code, head=e.headers, length=e.headers.get("Content-Length") or "?")
    except OSError as e:
        a["error"] = type(getattr(e, "reason", e)).__name__
    h = a.pop("head", None) or {}
    a.update({k: h[k][:80] for k in ("CF-Ray", "CF-Cache-Status", "Age", "Cache-Control") if h.get(k)})
    a.setdefault("length", len(a["body"]))
    return a


def get(path, base=None):
    a = ask(path, base)
    return a["status"], a["body"]


def told(a):
    return ", ".join("%s %s" % (k, v) for k, v in a.items() if k not in ("body", "host", "path", "status"))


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
    return bounded(["node", str(WORK / "wrangler/node_modules/wrangler/bin/wrangler.js"), *map(str, a)], WORK / "wrangler", env, limit)


def bounded(cmd, cwd, env, limit):
    """Never longer than limit. Ends the programs it started as well: one of them left alive would keep this one waiting for ever."""
    try:
        p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env)
    except OSError as e:
        return -1, "", "cannot start Wrangler: %s" % e
    try:
        out, err = p.communicate(timeout=limit)
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        return -1, "", "no result after %d s" % limit
    finally:
        if p.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            p.kill()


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


def other_hosts():
    return read(SETTINGS).get("also_look_at", ["https://www.paksh.news"])


def local(folder, path, mark):
    """The same page on this computer, or None: what was uploaded, else the finished edition it was made from."""
    name = "index.html" if path == "/" else path[1:] + (".html" if path.startswith("/story/") else "")
    if (folder / name).is_file():
        return (folder / name).read_bytes()
    if (SITE / name).is_file() and read(SITE / "data/freshness.json").get("built_at") == mark["built_at"]:
        return (SITE / name).read_bytes()
    return None


def fault(a, want, exact):
    """What is wrong with an answer, or ''. At paksh.pages.dev every byte must agree. On the real address Cloudflare may add to a page,
    so there the headline must be in it."""
    if a["status"] != 200 or not a["body"]:
        return "answers %s" % (a["status"] or "nothing")
    if want is None or a["body"] == want:
        return ""
    title = re.search(rb"<title>.*?</title>", want, re.S)
    return "" if not exact and title and title[0] in a["body"] else "answers with other content than was uploaded"


def look(folder, mark, address=""):
    """What is wrong with the edition on show, [] when nothing is. Few requests. A page that should be there gets about a minute, because
    Cloudflare needs some seconds after the switch, and only pages that failed are asked again. A story on hold gets no second chance."""
    for _ in range(12):
        if shown().get("made") == mark["made"]:
            break
        time.sleep(10)
    else:
        return ["the new edition is not seen at " + URL]
    have = story_ids(folder)
    ids = sorted(map(int, have))
    new = "/story/%d" % ids[-1]
    todo = [(URL, p) for p in ("/", new, "/story/%d" % ids[len(ids) // 2], "/data/events/%d.json" % ids[0], "/data/events/%d.json" % ids[-1])]
    todo += [(h, p) for h in other_hosts() for p in ("/data/host.json", new)]
    gone = sorted(map(int, story_ids(SHOWN) - have))[-1:] if SHOWN.exists() else []       # a story that left the site with this edition
    todo += [(URL, "/story/%d" % g) for g in gone]
    left = {"/story/%d" % g for g in gone}
    held, bad, failed = sorted(held_now(SITE)), [], {}
    todo += [(h, p) for x in held for h, p in ((URL, "/story/" + x), (URL, "/data/events/%s.json" % x), *((h, "/story/" + x) for h in other_hosts()))]
    secret = {p for x in held for p in ("/story/" + x, "/data/events/%s.json" % x)}
    for wait in (*SETTLE, None):
        again = []
        for base, path in todo:
            a = ask(path, base)
            if path in secret:
                why = "" if a["status"] in (404, 410) else "on hold, and could not be checked (%s)" % (a["status"] or "no answer")
                if 200 <= a["status"] < 400:
                    bad.append("%s%s is on hold but answers" % (a["host"], path))
                    note("  %s%s IS ON HOLD BUT ANSWERS: %s" % (a["host"], path, told(a)))
                    continue
            elif path in left:
                why = "" if a["status"] in (404, 410) else "left the site but answers %s" % (a["status"] or "nothing")
            elif path == "/data/host.json":
                why = "" if a["status"] == 200 and mark["made"].encode() in a["body"] else "does not show this edition"
            else:
                why = fault(a, local(folder, path, mark), base == URL)
            if why:
                note("  %s%s %s: status %s, %s" % (a["host"], path, why, a["status"], told(a)))
                failed[base, path] = why
                again.append((base, path))
            elif failed.pop((base, path), None):
                note("  %s%s is right now" % (a["host"], path))
        todo = again
        if not todo or bad or wait is None:
            break
        time.sleep(wait)
    own = "https://%s.%s" % (address, URL.split("//")[-1]) if address else ""
    if own:
        m = shown(own)
        if m and m.get("made") != mark["made"]:
            bad.append("the upload's own address %s shows another edition" % address)
        elif not m:
            note("  %s could not be read; the public addresses count" % own)
    for (base, path), why in failed.items():
        if own and (path == "/" or (folder / (path[1:] + (".html" if path.startswith("/story/") else ""))).is_file()):      # not for pages the script makes: it leads on to the public address
            a = ask(path, own)
            f = fault(a, local(folder, path, mark), True)
            note("  the same at the upload's own address: %s, %s" % (f or "good", told(a)))
            why += "; missing in the upload itself" if f else "; the upload itself is good, so it has not reached this address"
        bad.append("%s%s %s" % (base.split("//")[-1], path, why))
    return bad


def twin(src, dst):
    """The same files under a second folder, without copying them. Complete or not there at all."""
    part = dst.with_name(dst.name + ".part")
    shutil.rmtree(part, ignore_errors=True)
    shutil.copytree(src, part, copy_function=os.link)
    if dst.exists():
        shutil.rmtree(dst)
    part.rename(dst)


def keep(folder, edition):
    """The good edition on show, and the one before it, for going back."""
    if SHOWN.exists() and read(SHOWN / "data/host.json").get("edition") != edition:
        if BEFORE.exists():
            shutil.rmtree(BEFORE)
        SHOWN.rename(BEFORE)
    twin(folder, SHOWN)


def finish(folder, mark, stories, name):
    wrong = look(folder, mark, name)
    remember(**mark, stories=stories, address=name, uploaded=time.strftime("%Y-%m-%d %H:%M:%S"), stage="LOOK AT IT" if wrong else "shown", wrong=wrong)
    if wrong:
        note("UPLOADED, BUT LOOK AT: " + "; ".join(wrong[:6]) + ". Look again: py tools\\cloudflare\\publish.py verify   Show the edition before: py tools\\cloudflare\\publish.py back")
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
        if not parent and not took and held and prod._holder_alive(held):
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
            keep(OUT, head)
            if read(SETTINGS).get("delete_old") is True:      # only after the owner has allowed it, see settings.json
                old(True)
        return rc
    finally:
        if took:
            prod.release()
        mine.release()


def verify():
    """Looks at the edition on show without sending anything. Only when everything is good it puts the record and the kept copies right."""
    mine = lock(WORK / ".publish.lock")
    if not mine.acquire("cloudflare"):
        raise Stop("another upload is at work")
    try:
        m = shown()
        if not m:
            raise Stop("%s says nothing readable about its edition" % URL)
        folder = next((f for f in (OUT, SHOWN, BEFORE) if read(f / "data/host.json").get("made") == m.get("made")), None)
        if not folder:
            raise Stop("the edition on show (%s, made %s) is not one that is kept here" % (m.get("edition", "?")[:10], m.get("made")))
        mark, s = read(folder / "data/host.json"), read(STATE)
        if mark != m:
            raise Stop("the edition on show calls itself otherwise than the one kept here")
        address, n = (s.get("address") or "") if s.get("made") == mark["made"] else "", len(story_ids(folder))
        if s.get("made") == mark["made"] and s.get("stories") not in (None, n):
            raise Stop("%d stories here, but %s were uploaded" % (n, s["stories"]))
        wrong = look(folder, mark, address)
        if wrong:
            note("LOOKED AGAIN, NOT GOOD: " + "; ".join(wrong[:6]) + ". The record here was not changed")
            return 2
        if folder == OUT:
            keep(OUT, mark["edition"])
        remember(**mark, stories=n, address=address, uploaded=s.get("uploaded") if s.get("made") == mark["made"] else None, stage="shown", wrong=[], verified=time.strftime("%Y-%m-%d %H:%M:%S"))
        note("LOOKED AGAIN, ALL GOOD: edition %s, %d stories. Nothing was uploaded" % (mark["edition"][:10], n))
        return 0
    finally:
        mine.release()


def back():
    mine = lock(WORK / ".publish.lock")
    if not mine.acquire("cloudflare"):
        raise Stop("another upload is at work")
    try:
        # After an upload that did not pass, the last good one is still in SHOWN: only good ones are kept.
        s, good, older = read(STATE), *(read(f / "data/host.json").get("edition") for f in (SHOWN, BEFORE))
        src = SHOWN if good and s.get("stage") != "shown" and s.get("edition") not in (good, older) else BEFORE
        mark = read(src / "data/host.json")
        if not mark:
            raise Stop("no earlier edition is kept here")
        ids, held = story_ids(src), held_now(SITE)
        if ids & held:
            raise Stop("the edition before still has a story that is now on hold: %s" % sorted(ids & held))
        note("going back to edition %s, built %s" % (mark["edition"][:10], mark["built_at"]))
        mark["made"] = stamp()
        f = src / "data/host.json"
        f.unlink()                                            # a second name for the same file exists; do not write into it
        f.write_text(json.dumps(mark), encoding="utf-8")
        return finish(src, mark, len(ids), upload(src, mark))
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
    print("Update running: %s" % ("yes, since " + h[2] if h and held._holder_alive(h) else "no"))
    loop = lock(PROD / ".pipeline.lock.loop")
    h = loop._read_lock()
    if h and loop._holder_alive(h):
        print("Regular updates: running since %s, next one about %s" % (h[2], read(PROD / ".pipeline.lock.next").get("next") or "now"))
    else:
        print("Regular updates: NOT RUNNING. Nothing new appears until you start them: .\\paksh.bat live cloudflare")
    good = True
    for base in [URL] + other_hosts():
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
    known = {"--go", "--again", "--delete", "verify", "status", "back", "old", "signin"}
    if set(a) - known:
        print(__doc__)
        return 0 if set(a) <= {"--help", "-h", "/?", "help"} else 1
    try:
        if "status" in a:
            return status()
        if "signin" in a:
            return signin()
        if "old" in a:
            return old("--delete" in a)
        if "verify" in a:
            return verify()
        if "back" in a:
            return back()
        return publish("--go" in a, "--again" in a)
    except (Stop, subprocess.TimeoutExpired, OSError) as e:
        note("STOPPED, nothing changed on the website: %s" % e)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
