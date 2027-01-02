"""
backup_db.py - Phase 25B-B: a real, scheduled, SQLite-consistent backup of
paksh.db, replacing the prior practice of ad-hoc manual copies made by
individual work sessions before a risky operation.

    py backup_db.py                 # take one backup and check it. Nothing old is deleted.
    py backup_db.py --status        # what is known about every backup, and how it is known
    py backup_db.py --verify FILE   # check an older backup and write down the result
    py backup_db.py --no-verify     # a quick copy; it stays marked as never checked

WHAT A BACKUP IS CALLED (state()): never more than there is evidence for.
  unusable     empty, cut off or not a database
  plausible    looks complete from outside; its contents were never checked
  failed       was checked and is damaged
  verified     the whole file passed integrity_check on the date in its record, and is unchanged since
  restored     verified, and it was also copied back and compared (tools/restore_test.py); the record says when and on which computer
The record is a small file beside the backup: paksh_backup_<timestamp>.db.record.json

WHY sqlite3's native .backup() and not a raw file copy: paksh.db runs in WAL
mode (see database.py's PRAGMA journal_mode=WAL). A plain file copy of
paksh.db alone can miss committed data still sitting in the paksh.db-wal
sidecar file, producing a backup that LOOKS complete but is actually stale or
inconsistent. sqlite3.Connection.backup() is SQLite's own hot-backup API: it
walks the source page-by-page under SQLite's own locking, correctly folding
in the WAL, and produces a single self-contained, immediately-valid database
file - this is the officially recommended way to back up a live SQLite
database, and it is safe to run WHILE other processes are writing paksh.db
(concurrent writers may cause a transient busy-retry inside backup(), which
Python's binding already handles).

No pipeline lock is taken for this reason: unlike a raw copy, backup() does
not need exclusive access to produce a correct result, so coupling it to
.pipeline.lock (see runlocked.py) would only add unnecessary contention with
zero correctness benefit. It is deliberately NOT wired into runlocked.py.

Every backup is:
  1. taken via the native backup() API into backups/paksh_backup_<UTC
     timestamp>.db
  2. immediately checked with PRAGMA integrity_check on the fresh copy
  3. logged (success or failure) to backup_log.txt, matching the project's
     existing refresh_log.txt/reframe_log.txt/autopush_log.txt convention
  4. recorded: what was checked, when, and how many stories and reports it holds.

RETENTION IS OFF (owner, 2 Jan 2027): RETENTION_ON = False and no run deletes anything. When it is switched on one day, apply_retention()
deletes only managed, verified backups that are older than the newest `keep` verified ones, only after checking those again from
beginning to end, and never the newest restored one. A copy that is unchecked, damaged or unknown neither counts nor is deleted.

See RECOVERY.md for the restore procedure.
"""
import argparse
import datetime
import json
import os
import platform
import re
import sqlite3
import sys
from pathlib import Path

import paksh_paths

ROOT = Path(__file__).parent
DB_PATH = paksh_paths.db_path()          # default <repo>/paksh.db; another drive if configured (paksh_paths.py)
BACKUP_DIR = paksh_paths.backup_dir()    # default <repo>/backups; <data dir>/backups/daily if configured
LOG_PATH = ROOT / "backup_log.txt"       # stays in the repo so a missing data drive can still be reported
NAME_PREFIX = "paksh_backup_"
NAME_SUFFIX = ".db"


def _stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _log(line: str):
    print(line)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"[{_stamp()}] {line}\n")
    except OSError:
        pass   # logging must never be the reason a backup run fails


def _backup_name(ts: datetime.datetime) -> str:
    return f"{NAME_PREFIX}{ts.strftime('%Y%m%d_%H%M%S')}{NAME_SUFFIX}"


def take_backup() -> Path:
    """Runs sqlite3's native hot-backup API. Returns the path to the new file.
    Raises on failure (caller decides what to do)."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)   # parents: <data dir>/backups/daily may not exist yet
    dest = BACKUP_DIR / _backup_name(datetime.datetime.now())
    part = dest.with_name(dest.name + ".partial")       # a copy that is cut off never carries the name of a good one
    src_conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=30)
    dst_conn = sqlite3.connect(part)
    try:
        src_conn.backup(dst_conn)
        # The destination inherits WAL mode from the copied page content, which
        # would otherwise leave empty-but-present -wal/-shm sidecar files next
        # to it. Switch it to a plain rollback journal and checkpoint, so the
        # backup is one clean, self-contained file - simpler to restore (a
        # single file to copy, nothing to remember to bring along) and no
        # different in content, since there was nothing pending in the WAL.
        dst_conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        dst_conn.execute("PRAGMA journal_mode=DELETE")
    finally:
        dst_conn.close()
        src_conn.close()
    for sidecar_suffix in ("-wal", "-shm"):
        sidecar = part.with_name(part.name + sidecar_suffix)
        if sidecar.exists():
            try:
                sidecar.unlink()
            except OSError:
                pass
    part.rename(dest)
    return dest


def verify_backup(path: Path) -> tuple[bool, str]:
    """Opens the fresh backup read-only and runs PRAGMA integrity_check plus a
    minimal application-level sanity check (the tables Paksh actually reads
    exist and are non-empty where a live DB would never be empty)."""
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
        c = conn.cursor()
        result = c.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            return False, f"integrity_check returned: {result}"
        events = c.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        articles = c.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        if events == 0 or articles == 0:
            return False, f"suspiciously empty (events={events}, articles={articles})"
        conn.close()
        return True, f"ok (events={events}, articles={articles})"
    except Exception as e:
        return False, f"verify raised: {e}"


_GOOD_BACKUP_RE = re.compile(r"^" + re.escape(NAME_PREFIX) + r"\d{8}_\d{6}" + re.escape(NAME_SUFFIX) + r"$")


RETENTION_ON = False
MIN_KEEP = 3


def _looks_usable(p: Path) -> bool:
    """Complete from outside: a database file with all the pages its own header names."""
    try:
        with open(p, "rb") as f:
            head = f.read(100)
        pages = int.from_bytes(head[28:32], "big")
        size = int.from_bytes(head[16:18], "big")
        return head[:16] == b"SQLite format 3\0" and p.stat().st_size >= pages * (65536 if size == 1 else size) > 0
    except OSError:
        return False


def _record_file(p: Path) -> Path:
    return p.with_name(p.name + ".record.json")


def _same_file(p: Path, r: dict) -> bool:
    st = p.stat()
    return r.get("bytes") == st.st_size and abs(r.get("mtime", 0) - st.st_mtime) < 3      # the card keeps times to 2 seconds


def record(p: Path) -> dict:
    """What was found out about this file. {} when nothing, or when the file is no longer the one that was looked at."""
    try:
        r = json.loads(_record_file(p).read_text(encoding="utf-8"))
        return r if isinstance(r, dict) and _same_file(p, r) else {}
    except (OSError, ValueError):
        return {}


def write_record(p: Path, **new) -> dict:
    st = p.stat()
    r = {**record(p), **new, "bytes": st.st_size, "mtime": st.st_mtime}
    t = p.with_name(p.name + ".record.new")
    t.write_text(json.dumps(r, indent=1), encoding="utf-8")
    t.replace(_record_file(p))
    return r


def verify_and_record(p: Path) -> tuple[bool, str]:
    ok, detail = verify_backup(p)
    write_record(p, integrity="ok" if ok else "FAILED", detail=detail, checked_at=_stamp(), computer=platform.node(),
                 scope="whole file: PRAGMA integrity_check, and the number of stories and reports")
    return ok, detail


def state(p: Path) -> str:
    if ".FAILED" in p.name:
        return "failed"
    if not _looks_usable(p):
        return "unusable"
    r = record(p)
    if r.get("integrity") == "FAILED":
        return "failed"
    if r.get("integrity") != "ok" or not r.get("checked_at"):
        return "plausible"
    return "restored" if (r.get("restored") or {}).get("passed") is True else "verified"


def evidence(p: Path) -> str:
    """One plain sentence."""
    s, r = state(p), record(p)
    if s in ("verified", "restored"):
        t = "contents checked %s (%s)" % (r["checked_at"], r.get("detail"))
        x = r.get("restored") or {}
        return t + ("; restored as a test %s on %s" % (x.get("at"), x.get("computer")) if s == "restored" else "; restoring it was never tried")
    return {"plausible": "looks complete, but its contents were never checked; whether it can be restored is unknown", "unusable": "empty or cut off",
            "failed": "was checked and is damaged"}[s]


def managed(folder: Path = None) -> list:
    """Every file of this script's own naming, newest first (the time is in the name)."""
    folder = Path(folder or BACKUP_DIR)
    return sorted((p for p in folder.iterdir() if p.is_file() and _GOOD_BACKUP_RE.match(p.name)), key=lambda p: p.name, reverse=True) if folder.is_dir() else []


def keep_number(text) -> int:
    try:
        n = int(text)
    except (TypeError, ValueError):
        n = 0
    if not MIN_KEEP <= n <= 1000:
        raise argparse.ArgumentTypeError("the number of backups to keep must be between %d and 1000" % MIN_KEEP)
    return n


def apply_retention(keep: int, just_made: Path = None) -> list:
    """Delete what is older than the newest `keep` verified backups. Returns what was deleted. See RETENTION at the top."""
    if not RETENTION_ON:
        _log("retention: off - nothing was deleted")
        return []
    keep = keep_number(keep)
    if just_made is None or state(just_made) not in ("verified", "restored"):
        _log("retention: nothing deleted - this run made no verified backup")
        return []
    good = [p for p in managed() if state(p) in ("verified", "restored")]
    if len(good) <= keep:
        _log(f"retention: nothing deleted - {len(good)} verified backup(s), {keep} are to be kept")
        return []
    for p in good[:keep]:                        # the record is a memory; the file itself must still be good
        if p != just_made and not verify_and_record(p)[0]:
            _log(f"retention: nothing deleted - {p.name} no longer passes its check")
            return []
    spare = next((p for p in good if state(p) == "restored"), None)
    gone = []
    for old in good[keep:]:
        if old == spare:
            continue
        try:
            old.unlink()
            _record_file(old).unlink(missing_ok=True)
            gone.append(old)
            _log(f"retention: removed {old.name}")
        except OSError as e:
            _log(f"retention: could not remove {old.name}: {e}")
    return gone


def main():
    ap = argparse.ArgumentParser(description="Take a verified, SQLite-consistent backup of paksh.db.")
    ap.add_argument("--keep", type=keep_number, default=14,
                     help="how many verified backups retention keeps, once it is switched on (it is off: nothing is deleted)")
    ap.add_argument("--no-verify", action="store_true", help="skip the check; the copy stays marked as never checked")
    ap.add_argument("--status", action="store_true", help="what is known about every backup; changes nothing")
    ap.add_argument("--verify", metavar="FILE", help="check an existing backup and record the result")
    args = ap.parse_args()

    if args.status:
        rows = managed()
        for p in rows:
            print("%-10s %s  %s" % (state(p), p.name, evidence(p)))
        sys.exit(0 if any(state(p) in ("verified", "restored") for p in rows) else 1)
    if args.verify:
        p = Path(args.verify)
        if not p.is_file():
            sys.exit("There is no file %s" % p)
        ok, detail = verify_and_record(p)
        _log(f"CHECKED - {p.name} - {'ok' if ok else 'DAMAGED'}: {detail}")
        sys.exit(0 if ok else 1)

    if not DB_PATH.exists():
        _log(f"BACKUP FAILED - {DB_PATH} does not exist.")
        sys.exit(1)

    # Refuse to start a backup that cannot fit: a card that fills mid-backup leaves a partial file and starves the live database.
    import shutil
    need = int(DB_PATH.stat().st_size * 1.2) + 1_000_000_000
    try:
        free = shutil.disk_usage(BACKUP_DIR if BACKUP_DIR.exists() else BACKUP_DIR.parent if BACKUP_DIR.parent.exists() else ROOT).free
    except OSError:
        free = None
    if free is not None and free < need:
        _log(f"BACKUP FAILED - not enough free space at {BACKUP_DIR} ({free / 1e9:.1f} GB free, need {need / 1e9:.1f} GB). Nothing was written.")
        sys.exit(1)

    started = datetime.datetime.now()
    try:
        dest = take_backup()
    except Exception as e:
        _log(f"BACKUP FAILED - backup() raised: {e}")
        sys.exit(1)

    size_mb = dest.stat().st_size / (1024 * 1024)
    elapsed = (datetime.datetime.now() - started).total_seconds()

    if args.no_verify:
        _log(f"COPY MADE, NOT CHECKED - {dest.name} ({size_mb:.0f} MB, {elapsed:.0f}s). Nothing may be built on it until: py backup_db.py --verify")
    else:
        ok, detail = verify_and_record(dest)
        if ok:
            _log(f"BACKUP OK - {dest.name} ({size_mb:.0f} MB, {elapsed:.0f}s) - verify: {detail}")
        else:
            # Leave the bad file on disk for forensic inspection, but rename it so
            # retention's glob (which only matches the exact good-backup pattern)
            # and any human scanning backups/ for "the latest restorable copy"
            # never mistake it for a valid one.
            failed_path = dest.with_name(dest.name.replace(NAME_SUFFIX, ".FAILED" + NAME_SUFFIX))
            try:
                _record_file(dest).unlink(missing_ok=True)
                dest.rename(failed_path)
            except OSError:
                failed_path = dest
            _log(f"BACKUP FAILED VERIFICATION - {failed_path.name} - {detail}")
            sys.exit(1)

    apply_retention(args.keep, dest)
    sys.exit(0)


if __name__ == "__main__":
    main()
