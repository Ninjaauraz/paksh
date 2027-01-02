"""
test_phase25b_db_backup.py - Phase 25B-B: deterministic tests for
backup_db.py's take_backup()/verify_backup()/apply_retention() logic.

Runs entirely against a tiny synthetic SQLite fixture in a temp directory -
NEVER touches the real paksh.db (1.7GB) or the real backups/ directory. The
real end-to-end drill (real backup of the real DB, restored to a disposable
copy, verified via database.py) was performed manually as part of Phase
25B-B's validation and is documented in the phase report, not repeated here
as a fast unit test since running a real ~1.7GB backup on every test run
would be far too slow for a regression suite.

Run:  py test_phase25b_db_backup.py
"""
import shutil
import sqlite3
import tempfile
from pathlib import Path

import backup_db

FAILURES = []


def check(label, cond):
    status = "OK" if cond else "FAIL"
    print(f"  {label} ... {status}")
    if not cond:
        FAILURES.append(label)


TMP = Path(tempfile.mkdtemp(prefix="paksh_backup_test_"))
try:
    fixture_db = TMP / "fixture.db"
    conn = sqlite3.connect(fixture_db)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, title TEXT)")
    conn.execute("CREATE TABLE articles (id INTEGER PRIMARY KEY, event_id INTEGER)")
    conn.execute("INSERT INTO events VALUES (1, 'test event')")
    conn.execute("INSERT INTO articles VALUES (1, 1)")
    conn.commit()
    conn.close()

    orig_db, orig_dir, orig_log = backup_db.DB_PATH, backup_db.BACKUP_DIR, backup_db.LOG_PATH
    backup_db.DB_PATH = fixture_db
    backup_db.BACKUP_DIR = TMP / "backups"
    backup_db.LOG_PATH = TMP / "backup_log.txt"

    print("TEST 1: take_backup() produces a clean, single-file, verifiable copy")
    dest = backup_db.take_backup()
    check("1a: backup file exists", dest.exists())
    check("1b: no -wal/-shm sidecar left behind", not dest.with_name(dest.name + "-wal").exists()
          and not dest.with_name(dest.name + "-shm").exists())
    ok, detail = backup_db.verify_backup(dest)
    check("1c: verify_backup() passes on a genuinely good backup", ok)
    print(f"     detail: {detail}")

    print("\nTEST 2: verify_backup() correctly FAILS on a corrupt file")
    corrupt = TMP / "corrupt.db"
    corrupt.write_bytes(b"this is not a sqlite database")
    ok2, detail2 = backup_db.verify_backup(corrupt)
    check("2: verify_backup() returns False for a non-database file", ok2 is False)

    print("\nTEST 3: verify_backup() correctly FAILS on a suspiciously-empty database "
          "(schema present, zero rows - the 'silently backed up nothing' failure mode)")
    empty_db = TMP / "empty.db"
    ec = sqlite3.connect(empty_db)
    ec.execute("CREATE TABLE events (id INTEGER PRIMARY KEY)")
    ec.execute("CREATE TABLE articles (id INTEGER PRIMARY KEY)")
    ec.commit()
    ec.close()
    ok3, detail3 = backup_db.verify_backup(empty_db)
    check("3: verify_backup() returns False for an empty-but-valid database", ok3 is False)

    print("\nTEST 4: what a backup is called, and what retention may delete")
    dest.unlink()
    B = backup_db.BACKUP_DIR
    source = sqlite3.connect(fixture_db)

    def copy(day, checked=True):
        p = B / f"paksh_backup_202601{day:02d}_000000.db"
        d = sqlite3.connect(p); source.backup(d); d.execute("PRAGMA journal_mode=DELETE"); d.close()
        if checked:
            backup_db.verify_and_record(p)
        return p

    def there():
        return sorted(int(p.name[19:21]) for p in B.glob("paksh_backup_*_000000.db"))

    old = [copy(d) for d in range(1, 7)]
    plain = copy(7, checked=False)
    empty = B / "paksh_backup_20260108_000000.db"; empty.write_bytes(b"")
    zeros = B / "paksh_backup_20260109_000000.db"; zeros.write_bytes(bytes(9000))
    header = B / "paksh_backup_20260110_000000.db"
    header.write_bytes(b"SQLite format 3\0" + (4096).to_bytes(2, "big") + bytes(10) + (1).to_bytes(4, "big") + bytes(4064))
    others = [B / "paksh_pre_something_ad_hoc.db", B / "paksh_backup_20260111_000000.FAILED.db", B / "paksh_backup_20260112_000000.db.partial"]
    for p in others:
        p.write_text("leave me")
    every = there()
    check("4a: verified, plausible and unusable are told apart", [backup_db.state(p) for p in (old[0], plain, empty, zeros, header, others[1])]
          == ["verified", "plausible", "unusable", "unusable", "plausible", "failed"])
    check("4b: a made-up file with a good header is never called verified, and checking it says damaged",
          backup_db.verify_and_record(header)[0] is False and backup_db.state(header) == "failed")
    check("4c: retention is off: nothing goes", backup_db.RETENTION_ON is False and backup_db.apply_retention(3, old[-1]) == [] and there() == every)

    backup_db.RETENTION_ON = True
    for n in (0, -1, 1, 2, "x", None, 5000):
        try:
            backup_db.apply_retention(n, old[-1]); took = True
        except backup_db.argparse.ArgumentTypeError:
            took = False
        check(f"4d: keep={n} is refused and deletes nothing", not took and there() == every)
    check("4e: after an unchecked copy nothing goes", backup_db.apply_retention(3, plain) == [] and there() == every)
    check("4f: after a run that made no copy nothing goes", backup_db.apply_retention(3, None) == [] and backup_db.apply_retention(3, empty) == [] and there() == every)
    check("4g: too few verified ones: nothing goes", backup_db.apply_retention(6, old[-1]) == [] and there() == every)
    hurt = old[4]; whole = hurt.read_bytes(); st = hurt.stat()
    hurt.write_bytes(whole[:4096] + b"\xff" * 4096 + whole[8192:]); backup_db.os.utime(hurt, (st.st_atime, st.st_mtime))      # same size, same time: only reading finds it
    check("4h: one of those to keep has gone bad since: nothing goes", backup_db.apply_retention(3, old[-1]) == [] and there() == every)
    hurt.write_bytes(whole); backup_db.verify_and_record(hurt)
    backup_db.write_record(old[1], restored={"passed": True, "at": "2026-01-02 00:00:00", "computer": "t"})
    gone = backup_db.apply_retention(3, old[-1])
    check("4i: then only older verified ones go, never the one that was really restored", gone == [old[0], old[2]] or sorted(gone) == [old[0], old[2]])
    check("4j: unchecked, damaged, unfinished and foreign files are all still there", there() == [2, 4, 5, 6, 7, 8, 9, 10] and all(p.exists() for p in others))
    backup_db.RETENTION_ON = False

    print("\nTEST 5: the program from the command line, with historical copies present")
    import sys
    before = {p.name: p.read_bytes() for p in B.glob("*.db")}
    def run(*a):
        sys.argv = ["backup_db.py", *a]
        try:
            backup_db.main()
        except SystemExit as e:
            return e.code
    check("5a: --keep 0 stops before anything is made", run("--keep", "0") == 2 and {p.name for p in B.glob("*.db")} == set(before))
    check("5b: an unchecked copy is made and stays unchecked", run("--no-verify") == 0 and backup_db.state(backup_db.managed()[0]) == "plausible")
    real_backup = backup_db.take_backup
    def cut():
        raise OSError("card pulled out")
    backup_db.take_backup = cut
    check("5c: a run that breaks off reports failure", run("--keep", "3") == 1)
    backup_db.take_backup = real_backup
    import time
    time.sleep(1.1)
    check("5d: an ordinary run makes a verified one", run("--keep", "3") == 0 and backup_db.state(backup_db.managed()[0]) == "verified")
    check("5e: every historical copy is untouched", all((B / n).read_bytes() == b for n, b in before.items()))
    check("5f: --status changes nothing and succeeds", run("--status") == 0)
    source.close()

    backup_db.DB_PATH, backup_db.BACKUP_DIR, backup_db.LOG_PATH = orig_db, orig_dir, orig_log

finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("\n" + "=" * 60)
if FAILURES:
    print(f"FAILED: {len(FAILURES)} check(s) failed:")
    for f in FAILURES:
        print(f"  - {f}")
    raise SystemExit(1)
print("ALL ASSERTIONS PASSED")
