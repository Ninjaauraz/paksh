"""security_check.py - the routine safety check. It reads; it changes nothing, sends nothing and never shows a key.

    py security_check.py             this computer and the finished website, about a minute
    py security_check.py --online    also paksh.news: reachable, safety headers, certificate, domain date
    py security_check.py --json      the same for a program

OK = fine.  WARN = look at it this week.  ACT = look at it today.  ?  = could not be found out (not the same as fine).
The limits are in LIMITS. feed_health.py answers "is the news flowing", this answers "is Paksh safe".
"""
import argparse
import json
import re
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import publish_guard as guard

ROOT = Path(__file__).resolve().parent
LIMITS = {"c_gb": (10, 5), "d_gb": (5, 2), "cycle_h": (5, 9), "backup_days": (2, 7), "cert_days": (21, 7), "domain_days": (60, 21)}      # (WARN, ACT)
HEADERS = ("content-security-policy", "strict-transport-security", "x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy")
KEY_FILES = ("ai_keys.env", ".env", ".env.local")
OK, WARN, ACT, UNKNOWN = "OK", "WARN", "ACT", "?"


def below(v, lim):
    return ACT if v < lim[1] else WARN if v < lim[0] else OK


def above(v, lim):
    return ACT if v > lim[1] else WARN if v > lim[0] else OK


def space(drive, lim):
    free = shutil.disk_usage(drive).free / 1e9
    return below(free, lim), "%.1f GB free" % free


def last_cycle(log, now=None):
    """From live_log.txt: when an update was last finished and public, and what happened since."""
    now = now or datetime.now()
    done = bad = None
    for line in log.splitlines():
        m = re.match(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\]\s*(.*)", line)
        if m:
            t = datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S")
            if "pushed and verified" in m[2] or "nothing new to deploy" in m[2]:
                done, bad = t, None
            elif re.search(r"cycle failed|cycle stopped|WITHOUT a verified deploy|NOT PUBLISHED|FATAL", m[2]):
                bad = m[2].strip("! ")[:110]
    if not done:
        return UNKNOWN, "no finished update in the log"
    h = (now - done).total_seconds() / 3600
    state = above(h, LIMITS["cycle_h"])
    return (WARN if bad and state == OK else state), "last published %.1f hours ago%s" % (h, "; since then: " + bad if bad else "")


def backups(folder, now=None):
    good = [p for p in Path(folder).glob("paksh_backup_*.db") if p.stat().st_size > 4096 and "FAILED" not in p.name]
    if not good:
        return ACT, "no usable database copy in %s" % folder
    new = max(good, key=lambda p: p.stat().st_mtime)
    days = ((now or time.time()) - new.stat().st_mtime) / 86400
    return above(days, LIMITS["backup_days"]), "newest database copy is %.1f days old (%s)" % (days, new.name)


def keys_in_program(root):
    """Names of files known to Git (without the website) that contain something shaped like a key."""
    names = subprocess.run(["git", "ls-files", "-z", "--", ":(exclude)_site"], cwd=str(root), capture_output=True, timeout=60).stdout.decode("utf-8", "replace").split("\0")
    return [n for n in names if n and (Path(root) / n).is_file() and (Path(root) / n).stat().st_size < 20_000_000 and guard.key_kinds((Path(root) / n).read_bytes())]


def key_files(root):
    bad = []
    for n in KEY_FILES:
        if not (Path(root) / n).exists():
            continue
        if subprocess.run(["git", "ls-files", "--error-unmatch", n], cwd=str(root), capture_output=True).returncode == 0:
            bad.append("%s is IN GIT" % n)
        elif subprocess.run(["git", "check-ignore", "-q", n], cwd=str(root), capture_output=True).returncode:
            bad.append("%s is not ignored by Git" % n)
    return (ACT, "; ".join(bad)) if bad else (OK, "key files are outside Git")


def site_headers(root):
    routes = json.loads((Path(root) / "_site" / "vercel.json").read_text(encoding="utf-8")).get("routes", [])
    have = {k.lower() for r in routes if r.get("src") == "/(.*)" and r.get("continue") for k in r.get("headers", {})}
    gone = [h for h in HEADERS if h not in have]
    return (ACT, "missing in the built site: " + ", ".join(gone)) if gone else (OK, "all %d safety headers are in the built site" % len(HEADERS))


def problems(found, state=ACT, fine="nothing found"):
    return (state, "; ".join(found[:3]) + (" and %d more" % (len(found) - 3) if len(found) > 3 else "")) if found else (OK, fine)


def _get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PakshSecurityCheck/1.0"}), timeout=20)


def online_site(host):
    with _get("https://%s/" % host) as r:
        gone = [h for h in HEADERS if not r.headers.get(h)]
        return (ACT, "paksh.news answers without: " + ", ".join(gone)) if gone else (OK, "answers, with all safety headers")


def online_held(host, held):
    import urllib.error
    bad = []
    for i in sorted(held):
        try:
            with _get("https://%s/story/%d" % (host, i)):
                bad.append("held story %d is public" % i)
        except urllib.error.HTTPError as e:
            if e.code not in (404, 410):
                return UNKNOWN, "story %d answered %d" % (i, e.code)
    return problems(bad, fine="%d held stories are not public" % len(held))


def certificate(host):
    with socket.create_connection((host, 443), timeout=20) as s, ssl.create_default_context().wrap_socket(s, server_hostname=host) as t:
        days = (ssl.cert_time_to_seconds(t.getpeercert()["notAfter"]) - time.time()) / 86400
    return below(days, LIMITS["cert_days"]), "certificate valid for %d more days (renews itself)" % days


def domain(host):
    with _get("https://rdap.org/domain/" + host) as r:
        end = next(e["eventDate"] for e in json.load(r)["events"] if e["eventAction"] == "expiration")
    days = (datetime.fromisoformat(end.replace("Z", "+00:00")) - datetime.now(timezone.utc)).days
    return below(days, LIMITS["domain_days"]), "domain paid until %s (%d days)" % (end[:10], days)


def gather(root=ROOT, data=Path(r"D:\Paksh_Data"), online=False, host="paksh.news"):
    root, data = Path(root), Path(data)
    held, hold_bad = guard.hold_list_problems(root)
    todo = [("Space on C:", lambda: space(root, LIMITS["c_gb"])), ("Space on D:", lambda: space(data, LIMITS["d_gb"])),
            ("Updates", lambda: last_cycle((root / "live_log.txt").read_text(encoding="utf-8", errors="replace"))),
            ("Database copy", lambda: backups(data / "backups" / "daily")),
            ("Hold list", lambda: problems(hold_bad, fine="%d stories on hold" % len(held))),
            ("Held stories in the built site", lambda: problems(guard.held_in_site(root / "_site", held))),
            ("Code waiting to go public", lambda: problems(guard.commit_problems(root), WARN)),
            ("Key files", lambda: key_files(root)), ("Keys in the program", lambda: problems(keys_in_program(root))),
            ("Safety headers", lambda: site_headers(root))]
    if online:
        todo += [("paksh.news", lambda: online_site(host)), ("Held stories online", lambda: online_held(host, held)), ("Certificate", lambda: certificate(host)), ("Domain", lambda: domain(host))]
    out = []
    for name, f in todo:
        try:
            out.append((name, *f()))
        except Exception as e:                    # noqa: BLE001 - one check that cannot run must not hide the others
            out.append((name, UNKNOWN, "could not be checked (%s)" % type(e).__name__))
    return out


def main():
    ap = argparse.ArgumentParser(description="Routine safety check. Reads only.")
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", default=str(ROOT), help="the Paksh folder to look at")
    a = ap.parse_args()
    rows = gather(a.root, online=a.online)
    if a.json:
        print(json.dumps([dict(zip(("check", "state", "detail"), r)) for r in rows], ensure_ascii=False, indent=1))
    else:
        for n, s, d in rows:
            print("  %-5s %-32s %s" % (s, n, d))
    return 2 if any(r[1] == ACT for r in rows) else 1 if any(r[1] in (WARN, UNKNOWN) for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
