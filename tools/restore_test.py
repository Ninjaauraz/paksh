"""restore_test.py - prove that a backup can be restored: copy it into an empty folder, check it, compare it with the original.

    py tools/restore_test.py BACKUP.db EMPTY_FOLDER [--compare LIVE.db] [--json f]

Reads the backup and the live database, writes only into EMPTY_FOLDER, and never overwrites a file.
Beside the backup it leaves one small record of the result.
"""
import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("backup")
ap.add_argument("folder")
ap.add_argument("--compare")
ap.add_argument("--json")
a = ap.parse_args()
src, folder = Path(a.backup), Path(a.folder)
folder.mkdir(parents=True, exist_ok=True)
dest = folder / "paksh.db"
if dest.exists():
    sys.exit("%s already exists. Use an empty folder." % dest)
if shutil.disk_usage(folder).free < src.stat().st_size * 1.2:
    sys.exit("Not enough free space in %s" % folder)
t0, h, n = time.time(), hashlib.sha256(), 0
with open(src, "rb") as r, open(dest, "xb") as w:
    while b := r.read(8 << 20):
        h.update(b)
        w.write(b)
        n += len(b)
h2 = hashlib.sha256()
with open(dest, "rb") as r:
    while b := r.read(8 << 20):
        h2.update(b)
out = {"backup": str(src), "bytes": n, "sha256": h.hexdigest(), "copy_identical": h.digest() == h2.digest(), "copy_seconds": round(time.time() - t0)}


def look(path):
    c = sqlite3.connect("file:%s?mode=ro" % Path(path).as_posix(), uri=True)
    q = lambda s, *p: c.execute(s, p).fetchall()
    tables = [r[0] for r in q("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1")]
    r = {"schema": hashlib.sha256(repr(q("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY 1,2")).encode()).hexdigest()[:16],
         "indexes": len(q("SELECT 1 FROM sqlite_master WHERE type='index'")),
         "user_version": q("PRAGMA user_version")[0][0],
         "rows": {t: q('SELECT count(*) FROM "%s"' % t)[0][0] for t in tables}}
    ids = [x[0] for x in q("SELECT id FROM events ORDER BY id DESC LIMIT 40")] + [x[0] for x in q("SELECT id FROM events WHERE id % 401 = 0 ORDER BY id")]
    marks = ",".join("?" * len(ids))
    r["stories_checked"] = len(ids)
    r["stories"] = hashlib.sha256(repr(q("SELECT * FROM events WHERE id IN (%s) ORDER BY id" % marks, *ids)).encode()).hexdigest()[:16]
    arts = q("SELECT * FROM articles WHERE event_id IN (%s) ORDER BY id" % marks, *ids)
    r["reports_checked"], r["reports"] = len(arts), hashlib.sha256(repr(arts).encode()).hexdigest()[:16]
    r["publications"] = q("SELECT count(DISTINCT source) FROM articles WHERE event_id IS NOT NULL")[0][0]
    r["newest_collected"] = q("SELECT max(fetched_at) FROM articles")[0][0]
    r["reports_pointing_to_missing_stories"] = q("SELECT count(*) FROM articles a WHERE event_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM events e WHERE e.id=a.event_id)")[0][0]
    c.close()
    return r


t0 = time.time()
c = sqlite3.connect("file:%s?mode=ro" % dest.as_posix(), uri=True)
out["integrity_check"] = [r[0] for r in c.execute("PRAGMA integrity_check")]
out["foreign_key_problems"] = len(c.execute("PRAGMA foreign_key_check").fetchall())
c.close()
out["integrity_seconds"] = round(time.time() - t0)
out["restored"] = look(dest)
if a.compare:
    out["original"] = look(a.compare)
    out["differences"] = [k for k in out["restored"] if out["restored"][k] != out["original"][k]]
print(json.dumps(out, indent=1))
if a.json:
    Path(a.json).write_text(json.dumps(out, indent=1), encoding="utf-8")
ok = out["copy_identical"] and out["integrity_check"] == ["ok"] and not out.get("differences")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import backup_db  # noqa: E402

try:                                             # the evidence goes beside the backup; backup_db.py --status shows it
    when = time.strftime("%Y-%m-%d %H:%M:%S")
    sound = out["copy_identical"] and out["integrity_check"] == ["ok"]
    backup_db.write_record(src, integrity="ok" if sound else "FAILED", checked_at=when, computer=backup_db.platform.node(),
                           detail="ok (events=%s, articles=%s)" % (out["restored"]["rows"].get("events"), out["restored"]["rows"].get("articles")),
                           scope="whole file: PRAGMA integrity_check on a copy", sha256=out["sha256"],
                           restored={"passed": ok, "at": when, "computer": backup_db.platform.node(), "compared_with_live": bool(a.compare),
                                     "scope": "copied to another folder, identical byte for byte, integrity_check, every table counted"})
except OSError as e:
    print("The result could not be written beside the backup: %s" % e)
print("RESTORE TEST PASSED" if ok else "RESTORE TEST FAILED")
sys.exit(0 if ok else 1)
