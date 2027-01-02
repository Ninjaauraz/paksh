"""test_feed_health.py - every feed state, from fixtures. No database, network or messages. Run: py test_feed_health.py"""
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import feed_health as fh

FAILURES = []


def check(label, cond, extra=""):
    print("  %s ... %s %s" % (label, "OK" if cond else "FAIL", "" if cond else extra))
    if not cond:
        FAILURES.append(label)


NOW = datetime(2026, 11, 24, 18, 40)          # 00:10 IST on the 25th: the day changes in India before UTC
CFG = dict(fh.DEFAULTS)
ago = lambda h: (NOW - timedelta(hours=h)).isoformat()


def feed(last_h=1, hi_last_h=1, pubs=30, days=5, recent_pubs=None):
    rows = []
    for d in range(days):
        n = recent_pubs if (d == 0 and recent_pubs is not None) else pubs
        for i in range(n):
            rows.append(("P%d" % i, "en", ago(last_h + 24 * d + i / 100.0)))
    rows += [("H%d" % i, "hi", ago(hi_last_h + i / 100.0)) for i in range(3)]
    return rows


def run(prev=None, paused=None, **over):
    sig = {"articles": feed(), "newest_event": ago(1), "built_at": ago(1), "failed_cycles": 0, "backup_at": ago(10)}
    sig.update(over)
    r = fh.evaluate(sig, CFG, NOW, paused=paused, previous={"overall": prev} if prev else None)
    return r["overall"], {s["stage"]: s for s in r["stages"]}


print("states")
o, s = run()
check("1 everything recent -> HEALTHY", o == fh.HEALTHY, str((o, s)))
o, s = run(articles=feed(30, 40), newest_event=ago(31), built_at=ago(31))
check("2 everything stopped -> FAILED", o == fh.FAILED, o)
o, s = run(articles=feed(30, 40), newest_event=ago(31), built_at=ago(31), paused={"reason": "x", "since": ago(30)})
check("3 the same, declared deliberate -> INTENTIONALLY_PAUSED", o == fh.PAUSED and s["ingestion"]["state"] == fh.PAUSED, str(s))
o, s = run(articles=feed(7, 7), newest_event=ago(7), built_at=ago(7))
check("4 a few hours late -> DELAYED", o == fh.DELAYED, o)
o, s = run(articles=feed(1, 50))
check("5 only Hindi stopped -> DEGRADED, and says which", o == fh.DEGRADED and s["language:hi"]["state"] == fh.FAILED and s["language:en"]["state"] == fh.HEALTHY, o)
o, s = run(articles=feed(recent_pubs=5))
check("6 most publications silent -> coverage DEGRADED", o == fh.DEGRADED and s["coverage"]["state"] == fh.DEGRADED, str(s["coverage"]))
o, s = run(prev=fh.FAILED, newest_event=ago(40), built_at=ago(40))
check("7 articles arriving again after a stop -> RECOVERING", o == fh.RECOVERING, o)
o, s = run(newest_event=ago(40), built_at=ago(40))
check("8 the same without a known earlier stop is NOT called recovery", o == fh.FAILED, o)
o, s = run(articles=[], newest_event=None, built_at=None, db_error="missing")
check("9 nothing readable -> UNKNOWN, not healthy and not failed", o == fh.UNKNOWN, o)
o, s = run(stuck_build=True)
check("10 a finished but unpublished build -> publication FAILED (the November fault)", o == fh.FAILED and "building" in s["publication"]["detail"], o)
o, s = run(stuck_build=True, paused={"reason": "x", "since": ago(1)})
check("11 pausing never hides a stuck build", s["publication"]["state"] == fh.FAILED, str(s["publication"]))
o, s = run(backup_at=ago(24 * 70))
check("12 an old backup is flagged but does not call the feed broken", o == fh.HEALTHY and s["backup"]["state"] == fh.DEGRADED, o)
o, s = run(failed_cycles=5)
check("13 five failed cycles in a row -> pipeline FAILED", s["pipeline"]["state"] == fh.FAILED and o != fh.HEALTHY, o)

print("time")
check("14 a timestamp from the future is UNKNOWN, not fresh", fh.classify_age(NOW + timedelta(hours=5), NOW, [6, 24]) == fh.UNKNOWN)
check("15 offsets are converted to UTC", fh.parse_utc("2026-11-25T00:10:00+05:30") == NOW and fh.parse_utc("2026-11-24T18:40:00Z") == NOW)
check("16 shown in IST, on the Indian date", fh.ist(NOW) == "25 Nov 2026, 12:10 AM IST", fh.ist(NOW))
check("17 unreadable dates do not crash", fh.parse_utc("yesterday") is None and fh.parse_utc(None) is None)

print("log, backups, config, notifications")
log = "=== cycle @ a\n cycle completed in 9s\n=== cycle @ b\n cycle failed (stage)\n=== cycle @ c\n cycle stopped (stage)\nstopped.\n=== cycle @ d\n$ refresh\nstopped."
check("18 counts failures since the last success; an owner's Ctrl-C is not one", fh.failed_streak(log) == 2, str(fh.failed_streak(log)))
check("19 an empty log is zero failures", fh.failed_streak("") == 0)
tmp = Path(tempfile.mkdtemp())
(tmp / "empty.db").write_bytes(b"")
check("20 a 0-byte backup does not count", fh.newest_backup(tmp) is None)
(tmp / "good.db").write_bytes(b"x")
check("20b nor does a file that is no database", fh.newest_backup(tmp) is None)
import sqlite3
_c = sqlite3.connect(tmp / "real.db"); _c.execute("CREATE TABLE t(x)"); _c.close()
check("21 a real one does", fh.newest_backup(tmp) is not None)
(tmp / "bad.json").write_text("{oops", encoding="utf-8")
check("22 a broken config file falls back to defaults", fh.load_config(tmp / "bad.json") == fh.DEFAULTS)
for k in ("PAKSH_TELEGRAM_BOT_TOKEN", "PAKSH_TELEGRAM_CHAT_ID"):
    os.environ.pop(k, None)
check("23 nothing is sent unless configured", fh.notify("x") == "not configured")

print("\n%s" % ("FAILED: %s" % FAILURES if FAILURES else "ALL ASSERTIONS PASSED"))
raise SystemExit(1 if FAILURES else 0)
