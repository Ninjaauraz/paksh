#!/usr/bin/env python3
"""
feed_health.py - one answer to "is Paksh's feed healthy, and if not, which part is stuck?"

    py feed_health.py                     # check and print; exit 0 = fine, 1 = needs attention
    py feed_health.py --json              # the same as JSON
    py feed_health.py --pause "holiday"   # say the stop is deliberate (state INTENTIONALLY_PAUSED)
    py feed_health.py --resume            # cancel that
    py feed_health.py --notify            # also send a message IF a notifier is configured (off by default)

It reads; it never ingests, publishes, commits or changes the database (opened in SQLite read-only mode).
It uses no AI and no network unless --notify is given, and takes about a second.

Existing tools keep their jobs: verify_fresh.py (did THIS run work?), check_scheduled_health.py (did the
scheduled tasks fire?), site_watch.py (what do readers get, checked from outside this PC?). This one adds
what none of them had: a named state per stage, and the difference between "paused" and "broken".

Stages
  ingestion    when articles last arrived
  processing   when articles were last turned into stories (events)
  publication  when the site in _site/ was last built, and whether a finished build is stuck unpublished
  language:xx  when articles in each language last arrived
  coverage     how many publications delivered in the last 24h of feed activity, against the days before
  pipeline     consecutive failed cycles in live_log.txt
  backup       age of the newest database backup that looks complete (not a proof that it can be restored)

States: HEALTHY, INTENTIONALLY_PAUSED, DELAYED, DEGRADED, FAILED, RECOVERING, UNKNOWN.
Limits live in feed_health_config.json; delete a line there to fall back to the default below.

Optional notifications: set PAKSH_TELEGRAM_BOT_TOKEN and PAKSH_TELEGRAM_CHAT_ID as environment variables
(never in a file). A message goes out only when the overall state changes, so a long outage is one message.
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAUSE_FILE = ROOT / ".feed_pause.json"
STATE_FILE = ROOT / ".feed_health_state.json"
CONFIG_FILE = ROOT / "feed_health_config.json"

HEALTHY, PAUSED, DELAYED, DEGRADED, FAILED, RECOVERING, UNKNOWN = (
    "HEALTHY", "INTENTIONALLY_PAUSED", "DELAYED", "DEGRADED", "FAILED", "RECOVERING", "UNKNOWN")
OK_STATES = (HEALTHY, PAUSED, RECOVERING)
SEVERITY = {HEALTHY: 0, PAUSED: 0, RECOVERING: 1, UNKNOWN: 2, DELAYED: 3, DEGRADED: 4, FAILED: 5}

# [delayed_after, failed_after] in hours. The gap allows for the overnight schedule (17 quiet hours).
DEFAULTS = {
    "ingestion_hours": [6, 24],
    "processing_hours": [8, 30],
    "publication_hours": [8, 30],
    "language_hours": {"en": [6, 24], "hi": [12, 36]},
    "coverage_min_fraction": 0.6,       # of the publications seen on a normal day
    "failed_cycles": [1, 3],
    "backup_hours": [48, 168],
    "sample_articles": 40000,
}


def load_config(path=CONFIG_FILE):
    cfg = dict(DEFAULTS)
    try:
        cfg.update({k: v for k, v in json.loads(Path(path).read_text(encoding="utf-8")).items() if k in DEFAULTS})
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print("  ! %s ignored (%s) - using built-in limits" % (Path(path).name, e), file=sys.stderr)
    return cfg


def parse_utc(s):
    """Naive timestamps in this project are UTC. Returns naive UTC, or None."""
    if not s:
        return None
    try:
        t = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.astimezone(timezone.utc).replace(tzinfo=None) if t.tzinfo else t


def ist(t):
    return (t + timedelta(hours=5, minutes=30)).strftime("%d %b %Y, %I:%M %p IST") if t else "never"


def classify_age(when, now, limits):
    """The one rule for every time-based stage."""
    if when is None:
        return UNKNOWN
    h = (now - when).total_seconds() / 3600.0
    if h < -1:                          # a timestamp from the future means a wrong clock, not a fresh feed
        return UNKNOWN
    return HEALTHY if h <= limits[0] else DELAYED if h <= limits[1] else FAILED


def stage(name, state, when=None, detail=""):
    return {"stage": name, "state": state, "at": when.isoformat() if when else None, "detail": detail}


# ---------------------------------------------------------------- reading the signals
def read_db(path, sample):
    """Newest rows only (walks the primary key backwards), so it is quick on a 3.7 GB file."""
    con = sqlite3.connect("file:%s?mode=ro" % Path(path).as_posix(), uri=True, timeout=10)
    try:
        arts = con.execute("SELECT source, language, fetched_at FROM articles ORDER BY id DESC LIMIT ?", (sample,)).fetchall()
        ev = con.execute("SELECT MAX(created_at) FROM events WHERE is_demo = 0").fetchone()[0]
    finally:
        con.close()
    return arts, ev


def failed_streak(log_text):
    """Consecutive most-recent cycles that did not complete. A cycle the owner stopped counts as neither."""
    n = 0
    for block in reversed(re.split(r"=== cycle @", log_text)[1:]):
        if "cycle completed" in block:
            break
        if re.search(r"cycle (failed|stopped)|unhandled exception|WITHOUT a verified deploy|^.*FATAL", block, re.M):
            n += 1
    return n


def newest_backup(folder):
    best = None
    try:
        import backup_db
        for f in Path(folder).glob("*.db"):
            if backup_db.state(f) not in ("unusable", "failed"):      # an age only. What was proved about it: py backup_db.py --status
                best = max(best or 0, f.stat().st_mtime)
    except OSError:
        return None
    return datetime.fromtimestamp(best, timezone.utc).replace(tzinfo=None) if best else None


# ---------------------------------------------------------------- judging them (pure: no clock, no disk)
def evaluate(sig, cfg, now, paused=None, previous=None):
    """sig: articles[(source, lang, fetched_at)], newest_event, built_at, stuck_build, failed_cycles, backup_at,
    db_error. Returns {"overall", "stages", ...}. Every rule is here, so every rule can be tested."""
    out = []
    arts = [(s, l, parse_utc(f)) for s, l, f in sig.get("articles") or []]
    times = [f for _s, _l, f in arts if f]
    newest = max(times) if times else None
    if sig.get("db_error"):
        out.append(stage("ingestion", UNKNOWN, None, "database not readable: %s" % sig["db_error"]))
        out.append(stage("processing", UNKNOWN))
    else:
        out.append(stage("ingestion", classify_age(newest, now, cfg["ingestion_hours"]), newest))
        ev = parse_utc(sig.get("newest_event"))
        out.append(stage("processing", classify_age(ev, now, cfg["processing_hours"]), ev))
    built = parse_utc(sig.get("built_at"))
    pub = classify_age(built, now, cfg["publication_hours"])
    detail = ""
    if sig.get("half_published"):
        detail = "the last publish was cut off half-way - the next export puts the previous site back first"
        pub = FAILED
    elif sig.get("stuck_build"):
        detail = "a finished build is waiting in _site.building - the last publish did not go through"
        pub = FAILED if pub in (HEALTHY, DELAYED) else pub
    out.append(stage("publication", pub, built, detail))
    for lang, limits in sorted(cfg["language_hours"].items()):
        t = [f for _s, l, f in arts if l == lang and f]
        if not sig.get("db_error"):
            out.append(stage("language:" + lang, classify_age(max(t) if t else None, now, limits), max(t) if t else None))
    if newest:
        # measured against the feed's own last day, so a paused feed is not also reported as "narrow"
        day = newest - timedelta(hours=24)
        recent = {s for s, _l, f in arts if f and f > day}
        older = {}
        for s, _l, f in arts:
            if f and f <= day:
                older.setdefault(int((newest - f).total_seconds() // 86400), set()).add(s)
        full = [len(v) for k, v in sorted(older.items())[:-1]]     # the oldest sampled day is usually cut short
        if full:
            usual = sorted(full)[len(full) // 2]
            low = len(recent) < cfg["coverage_min_fraction"] * usual
            out.append(stage("coverage", DEGRADED if low else HEALTHY, newest,
                             "%d publications in the last active day; usually about %d" % (len(recent), usual)))
        else:
            out.append(stage("coverage", UNKNOWN, newest, "%d publications in the last active day; not enough history sampled" % len(recent)))
    fc = sig.get("failed_cycles")
    if fc is not None:
        lim = cfg["failed_cycles"]
        out.append(stage("pipeline", FAILED if fc >= lim[1] else DEGRADED if fc >= lim[0] else HEALTHY, None,
                         "%d failed cycle(s) in a row" % fc))
    b = parse_utc(sig.get("backup_at"))
    bs = classify_age(b, now, cfg["backup_hours"])
    out.append(stage("backup", DEGRADED if bs in (DELAYED, FAILED) else bs, b))   # old backup: a risk, not an outage

    prev = (previous or {}).get("overall")
    feed = {s["stage"]: s["state"] for s in out}
    core = [feed[k] for k in ("ingestion", "processing", "publication")]
    if paused:
        overall = PAUSED
        for s in out:
            if s["stage"] in ("ingestion", "processing", "publication") or s["stage"].startswith("language:"):
                if s["state"] in (DELAYED, FAILED) and not s["detail"]:
                    s["state"] = PAUSED
    elif all(c == UNKNOWN for c in core):
        overall = UNKNOWN
    elif all(c == FAILED for c in core):
        overall = FAILED
    elif feed["ingestion"] == HEALTHY and any(c != HEALTHY for c in core) and prev in (FAILED, DEGRADED, PAUSED, RECOVERING):
        overall = RECOVERING                       # news is arriving again; stories/site are catching up
    elif FAILED in core or feed.get("pipeline") == FAILED:
        overall = FAILED if feed["ingestion"] == FAILED or feed["publication"] == FAILED else DEGRADED
    elif UNKNOWN in core:
        overall = DEGRADED
    elif DELAYED in core:
        overall = DELAYED
    elif any(s["state"] in (DELAYED, DEGRADED, FAILED) for s in out if s["stage"] != "backup"):
        overall = DEGRADED
    else:
        overall = HEALTHY
    return {"overall": overall, "checked_at": now.isoformat(timespec="seconds"), "paused": paused, "stages": out}


# ---------------------------------------------------------------- putting it together
def gather(cfg):
    import paksh_paths
    sig = {}
    try:
        sig["articles"], sig["newest_event"] = read_db(paksh_paths.db_path(), cfg["sample_articles"])
    except Exception as e:                                        # noqa: BLE001 - report it, never crash
        sig["db_error"] = "%s: %s" % (type(e).__name__, e)
    try:
        sig["built_at"] = json.loads((ROOT / "_site/data/freshness.json").read_text(encoding="utf-8")).get("built_at")
    except (OSError, ValueError):
        pass
    try:                                                          # only written near the end of a build
        waiting = json.loads((ROOT / "_site.building/data/freshness.json").read_text(encoding="utf-8")).get("built_at") or ""
        sig["stuck_build"] = (ROOT / "_site.building/sitemap.xml").exists() and waiting > (sig.get("built_at") or "")
    except (OSError, ValueError):
        pass
    sig["half_published"] = (ROOT / "_site.publishing").exists()
    try:
        with open(ROOT / "live_log.txt", "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 200000))
            sig["failed_cycles"] = failed_streak(f.read().decode("utf-8", "replace"))
    except OSError:
        pass
    try:
        b = newest_backup(paksh_paths.describe()["backup_dir"])
        sig["backup_at"] = b.isoformat() if b else None
    except Exception:                                             # noqa: BLE001
        pass
    return sig


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def notify(text):
    """Returns what happened. Does nothing unless the owner has set both variables."""
    token, chat = os.environ.get("PAKSH_TELEGRAM_BOT_TOKEN"), os.environ.get("PAKSH_TELEGRAM_CHAT_ID")
    if not token or not chat:
        return "not configured"
    import urllib.parse
    import urllib.request
    try:
        data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
        with urllib.request.urlopen("https://api.telegram.org/bot%s/sendMessage" % token, data, timeout=15) as r:
            return "sent" if r.status == 200 else "failed (status %s)" % r.status
    except Exception as e:                                        # noqa: BLE001 - and never print the URL: it holds the token
        return "failed (%s)" % type(e).__name__


ADVICE = {
    "ingestion": "No new articles are arriving. Is the pipeline window running? Is the internet up?",
    "processing": "Articles arrive but no new stories are made. Check the summary/embedding step in live_log.txt.",
    "publication": "The site on this PC has not been rebuilt. Run: py runlocked.py export -- py export_static.py",
    "pipeline": "Recent cycles failed. The reason is in live_log.txt, just above 'cycle failed'.",
    "backup": "Make a fresh backup before changing anything: py backup_db.py",
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--pause", metavar="REASON")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--notify", action="store_true")
    a = ap.parse_args()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if a.pause:
        PAUSE_FILE.write_text(json.dumps({"reason": a.pause, "since": now.isoformat(timespec="seconds")}), encoding="utf-8")
    if a.resume and PAUSE_FILE.exists():
        PAUSE_FILE.unlink()
    cfg = load_config()
    prev = read_json(STATE_FILE)
    rep = evaluate(gather(cfg), cfg, now, paused=read_json(PAUSE_FILE), previous=prev)
    changed = (prev or {}).get("overall") != rep["overall"]
    if a.json:
        print(json.dumps(rep, indent=1))
    else:
        print("\nPaksh feed: %s%s" % (rep["overall"], "  (%s, since %s)" % (rep["paused"]["reason"], ist(parse_utc(rep["paused"]["since"]))) if rep["paused"] else ""))
        for s in rep["stages"]:
            print("  %-13s %-21s %s%s" % (s["stage"], s["state"], ("last: " + ist(parse_utc(s["at"]))) if s["at"] else "",
                                          ("  - " if s["at"] else "") + s["detail"] if s["detail"] else ""))
        for s in rep["stages"]:
            if SEVERITY[s["state"]] >= 3 and s["stage"] in ADVICE:
                print("  -> %s: %s" % (s["stage"], ADVICE[s["stage"]]))
    if a.notify and changed:
        bad = ", ".join("%s %s" % (s["stage"], s["state"]) for s in rep["stages"] if SEVERITY[s["state"]] >= 3)
        print("notification: %s" % notify("Paksh feed is now %s. %s" % (rep["overall"], bad)), file=sys.stderr)
    try:
        STATE_FILE.write_text(json.dumps({"overall": rep["overall"], "at": rep["checked_at"]}), encoding="utf-8")
    except OSError:
        pass
    sys.exit(0 if rep["overall"] in OK_STATES else 1)


if __name__ == "__main__":
    main()
