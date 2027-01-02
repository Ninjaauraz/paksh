"""test_security_tools.py - essentials_backup.py and security_check.py on made-up folders. No network, no real data."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import backup_db
import essentials_backup as eb
import security_check as sc

BAD = []
TMP = Path(tempfile.mkdtemp(prefix="paksh_sec_"))
WORD = "correct horse battery staple"


def check(label, ok, extra=""):
    print("  %s ... %s %s" % (label, "OK" if ok else "FAIL", "" if ok else extra))
    if not ok:
        BAD.append(label)


def git(cwd, *a):
    r = subprocess.run(["git", "-c", "core.autocrlf=false", *a], cwd=str(cwd), capture_output=True, text=True)
    assert r.returncode == 0, (a, r.stderr)
    return r.stdout.strip()


def repo(p):
    p.mkdir(parents=True)
    git(p, "init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.autocrlf", "false")):
        git(p, "config", k, v)


def stops(f, kind):
    try:
        f()
    except kind:
        return True
    return False


try:
    print("essentials")
    hub, A, studio, coord = TMP / "hub.git", TMP / "a", TMP / "studio", TMP / "coord"
    git(TMP, "init", "-q", "--bare", "-b", "main", str(hub))
    repo(A)
    (A / "code.py").write_text("x = 1\n")
    (A / "editorial_holds.json").write_text('{"holds": []}')
    (A / ".gitignore").write_text("ai_keys.env\n.env\n")
    (A / "_site").mkdir()
    (A / "_site" / "index.html").write_text("page")
    git(A, "add", "-A"); git(A, "commit", "-q", "-m", "one"); git(A, "remote", "add", "origin", str(hub)); git(A, "push", "-q", "-u", "origin", "main")
    git(A, "checkout", "-q", "-b", "ux-005")
    (A / "new.py").write_text("only on this laptop\n")
    git(A, "add", "new.py"); git(A, "commit", "-q", "-m", "two"); git(A, "checkout", "-q", "main")
    git(A, "checkout", "-q", "-b", "my-experiment"); (A / "odd.txt").write_text("NOT-THIS-ONE"); git(A, "add", "odd.txt"); git(A, "commit", "-q", "-m", "x"); git(A, "checkout", "-q", "main")
    git(A, "checkout", "-q", "-b", "option-b"); (A / "data.sqlite").write_text("NOT-THIS-ONE"); git(A, "add", "data.sqlite"); git(A, "commit", "-q", "-m", "x"); git(A, "checkout", "-q", "main")
    for n in ("sample_log.txt", "trial_results.csv", "photo.png", "notes.docx", "big.py"):
        (A / n).write_text("NOT-THIS-ONE" + (" " * 6_000_000 if n == "big.py" else ""))
    git(A, "add", "-A"); git(A, "commit", "-q", "-m", "things nobody needs in an emergency"); git(A, "push", "-q")
    (A / "editorial_holds.json").write_text('{"holds": [], "n": "not committed yet"}')
    (A / "ai_keys.env").write_text("NOT-THIS-ONE")
    (A / ".env").write_text("NOT-THIS-ONE")
    repo(studio)
    (studio / "s.txt").write_text("studio"); git(studio, "add", "-A"); git(studio, "commit", "-q", "-m", "s")
    (coord / "evidence/sub").mkdir(parents=True)
    (coord / "evidence/sub" / "note.md").write_text("record हिंदी", encoding="utf-8")
    for n in ("x.db", "secret.pem", ".env", "pic.png", "table.json", "run.py", "draft.md.tmp"):
        (coord / "evidence/sub" / n).write_text("NOT-THIS-ONE")
    (TMP / "out").mkdir()
    told = []
    kw = dict(live=A, folders={"coordination": (coord, eb.FOLDERS["coordination"][1]), "editorial": (TMP / "absent", ("*.json",))}, repos={"studio": studio}, log=told.append)
    dest, n, missing = eb.make(TMP / "out", WORD, **kw)
    check("one finished file, nothing half-made beside it", [p.name for p in (TMP / "out").iterdir()] == [dest.name])
    check("a missing folder is named, not passed over", missing == ["editorial"])
    check("what stays out is named: unlisted branch, branch with a database, other projects, the record of holds",
          [any(w in t for t in told) for w in ("my-experiment", "option-b", "studio", "photo-desk", "hold-record")] == [True] * 5, told)
    raw = dest.read_bytes()
    check("it is encrypted", not raw.startswith(b"PK\x03\x04") and b"only on this laptop" not in raw and b"note.md" not in raw)
    check("wrong passphrase refused", stops(lambda: eb.check(dest, "wrong wrong wrong wrong"), ValueError))
    (TMP / "cut").write_bytes(raw[:-40])
    (TMP / "flip").write_bytes(raw[:200] + bytes([raw[200] ^ 1]) + raw[201:])
    check("cut-off and altered files refused", stops(lambda: eb.check(TMP / "cut", WORD), ValueError) and stops(lambda: eb.check(TMP / "flip", WORD), ValueError))
    check("short passphrase refused", stops(lambda: eb.make(TMP / "out", "short", **kw), SystemExit))
    R = TMP / "new-computer"
    c = eb.unpack(dest, WORD, R)
    check("no key, database, picture, log, test data, scratch or large file inside", not any("NOT-THIS-ONE" in p.read_text(encoding="utf-8", errors="replace") for p in R.rglob("*") if p.is_file()))
    check("the website is not inside", not any("_site" in k for k in c["sha256"]))
    check("the uncommitted hold list is inside", "not committed yet" in (R / "program/editorial_holds.json").read_text())
    check("the coordination record is inside", (R / "coordination/evidence/sub/note.md").read_text(encoding="utf-8") == "record हिंदी")
    check("unpacking never goes over existing files", stops(lambda: eb.unpack(dest, WORD, R), SystemExit))
    git(TMP, "clone", "-q", str(hub), str(TMP / "again"))
    git(TMP / "again", "fetch", "-q", str(R / "git/paksh.bundle"), "refs/heads/ux-005:refs/heads/ux-005")
    check("the branch that was never on GitHub is back", git(TMP / "again", "show", "ux-005:new.py") == "only on this laptop")
    git(TMP, "clone", "-q", "-b", "main", str(R / "git/studio.bundle"), str(TMP / "studio2"))
    check("a folder without any GitHub copy is back", (TMP / "studio2/s.txt").read_text() == "studio")

    print("database copy")
    import sqlite3
    db = TMP / "live.db"
    con = sqlite3.connect(db)
    con.executescript("CREATE TABLE events(id); CREATE TABLE articles(id, event_id, source, fetched_at); INSERT INTO events VALUES(1); INSERT INTO articles VALUES(1, 1, 'a', '2027');"); con.close()
    backup_db.DB_PATH, backup_db.BACKUP_DIR, backup_db.LOG_PATH = db, TMP / "daily", TMP / "log.txt"
    good = backup_db.take_backup()
    check("a finished copy has its name and passes", good.exists() and backup_db.verify_backup(good)[0] and backup_db._looks_usable(good))
    good.write_bytes(good.read_bytes()[:-4096])
    check("a shortened copy is not counted as usable", not backup_db._looks_usable(good))
    real, good2 = sqlite3.connect, TMP / "daily"

    class Cut:
        def __init__(self, c): self.c = c
        def backup(self, d): d.execute("CREATE TABLE half(x)"); raise OSError("card pulled out")
        def close(self): self.c.close()
    sqlite3.connect = lambda *a, **k: Cut(real(*a, **k)) if "mode=ro" in str(a[0]) else real(*a, **k)
    before = set(good2.glob("*.db"))
    check("a copy that is cut off raises and never gets a good name", stops(backup_db.take_backup, OSError) and set(good2.glob("*.db")) == before)
    sqlite3.connect = real

    print("routine check")
    now = datetime(2027, 1, 1, 16, 0, 0)
    L = "[2027-01-01 14:14:14]   pushed and verified: origin/main = x\n"
    check("a fresh update is fine", sc.last_cycle(L, now)[0] == "OK")
    check("5 and 9 hours", [sc.last_cycle(L, datetime(2027, 1, 1, h, 30))[0] for h in (18, 20, 23)] == ["OK", "WARN", "ACT"])
    check("a failure since then is told", sc.last_cycle(L + "[2027-01-01 15:00:00]   cycle failed (stage: x)\n", now)[0] == "WARN")
    check("an empty log is not called fine", sc.last_cycle("", now)[0] == "?")
    D = TMP / "data"
    (D / "backups/daily").mkdir(parents=True)
    f = D / "backups/daily/paksh_backup_20270101_000000.db"
    f.write_bytes(b"")
    check("an empty copy is no copy", sc.backups(f.parent)[0] == "ACT")
    f.write_bytes(bytes(5000))
    check("5,000 zero bytes are no copy either", sc.backups(f.parent)[0] == "ACT")
    con = sqlite3.connect(db); con.execute("PRAGMA journal_mode=DELETE"); con.close()
    f.write_bytes(db.read_bytes())
    s, t = sc.backups(f.parent)
    check("a copy that only looks complete is never called fine or restorable", s == "WARN" and "none was ever checked" in t and "unknown" in t and "recover" not in t, (s, t))
    backup_db.verify_and_record(f)
    s, t = sc.backups(f.parent)
    check("a checked copy: with the date, and that restoring was never tried", s == "OK" and "contents checked 20" in t and "never tried" in t, (s, t))
    check("2 and 7 days", [sc.backups(f.parent, time.time() + d * 86400)[0] for d in (1, 3, 8)] == ["OK", "WARN", "ACT"])
    check("restoring: never recorded is said", sc.restored(f.parent) == ("WARN", "a local copy: never recorded; the copy outside this computer: never recorded"), sc.restored(f.parent))
    r = subprocess.run([sys.executable, "tools/restore_test.py", str(f), str(TMP / "back")], cwd=str(sc.ROOT), capture_output=True, text=True)
    s, t = sc.backups(f.parent)
    check("after a real restoring exercise it says so", "restored as a test 20" in t and "a local copy: last 20" in sc.restored(f.parent)[1], (r.stdout[-300:], r.stderr[-300:], t))
    f.write_bytes(f.read_bytes() + b"x" * 10)
    check("a file changed after its check is unchecked again", sc.backups(f.parent)[0] == "WARN")
    check("keys outside Git are fine", sc.key_files(A)[0] == "OK")
    (A / ".gitignore").write_text("")
    check("a key file that Git would take is reported", sc.key_files(A)[0] == "ACT" and "NOT-THIS-ONE" not in str(sc.key_files(A)))
    key = "gsk_" + "Zz9" * 16
    (A / "code.py").write_text("k = '%s'\n" % key)
    rows = {r[0]: r for r in sc.gather(A, D)}
    check("a key in the program is reported by file name only", rows["Keys in the program"][1] == "ACT" and key not in json.dumps(rows))
    check("what cannot be checked says so", rows["Safety headers"][1] == "?" and rows["Updates"][1] == "?")
    (A / "_site/vercel.json").write_text(json.dumps({"routes": [{"src": "/(.*)", "continue": True, "headers": {"X-Frame-Options": "DENY"}}]}))
    check("missing safety headers are named", sc.site_headers(A)[0] == "ACT" and "strict-transport" in sc.site_headers(A)[1])
finally:
    def writable(fn, p, e):
        os.chmod(p, 0o700)
        fn(p)
    shutil.rmtree(TMP, onexc=writable)
print("FAILED: %s" % BAD if BAD else "ALL PASSED")
raise SystemExit(1 if BAD else 0)
