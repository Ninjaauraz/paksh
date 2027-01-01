"""essentials_backup.py - one small encrypted file with everything that cannot be made again, except the news database.

    py essentials_backup.py --to E:\\            make it (asks for a passphrase), then open it again and check it
    py essentials_backup.py --check FILE         only check a file
    py essentials_backup.py --unpack FILE --to NEWFOLDER

Inside: the program itself as Git bundles (every local branch, also the ones that are not on GitHub), the coordination folder,
editorial holds and corrections, photo lists, settings files. Left out on purpose: the database (backup_db.py), key files and .env
files, the built website, pictures of tests. Nothing is uploaded. An existing file is never replaced.
The passphrase is stored nowhere. Without it nobody can open the file, the owner included.
"""
import argparse
import getpass
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

import offsite_backup as enc

ROOT = Path(__file__).resolve().parent
LIVE = Path(r"C:\paksh_project\paksh")
FOLDERS = {"coordination": Path(r"C:\paksh_project\paksh-coordination"), "editorial": Path(r"D:\Paksh_Data\editorial")}
REPOS = {"studio": Path(r"C:\paksh_project\paksh-studio"), "photo-desk": Path(r"C:\paksh_project\paksh-photo-desk")}
WORKING = ("editorial_holds.json", "hindi_corrections.json", "photos_blocked.txt", "photos_checked.txt", "quiet_stories.txt", "story_visuals.json",
           "feed_health_config.json", "contact_settings.json", "editorial_corrections_log.txt")
NEVER = re.compile(r"(^|[\\/])(\.env(\..*)?|.*keys\.env|.*\.(?:db|sqlite|pem|key|pfx|p12|pyc)(?:[.-].*)?|private|node_modules|__pycache__|\.git)([\\/]|$)", re.I)
PICTURE = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".zip"}
BIG = 20_000_000


def _git(repo, *a):
    r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    if r.returncode:
        raise RuntimeError("git %s in %s: %s" % (a[0], repo, r.stderr.strip()[:200]))
    return r.stdout


def _bundle(repo, dest, have_remote):
    """Branches and everything they need. Where GitHub holds the long history, only what GitHub does not have, plus the exact
    commit on GitHub to put it on."""
    if have_remote:
        refs = _git(repo, "for-each-ref", "--format=%(refname)", "refs/heads").split()
        ours = [r for r in refs if _git(repo, "rev-list", "--max-count=1", r, "--not", "--remotes=origin").strip()]
        if not ours:
            return None
        _git(repo, "bundle", "create", str(dest), *ours, "--not", "--remotes=origin")
    else:
        if not _git(repo, "for-each-ref", "--count=1").strip():
            return None
        _git(repo, "bundle", "create", str(dest), "--all")
    _git(repo, "bundle", "verify", str(dest))
    return dest


def _files(folder):
    for d, dirs, names in os.walk(folder):
        dirs[:] = [x for x in dirs if not NEVER.search(x)]
        for n in names:
            p = Path(d) / n
            if not NEVER.search(n) and not p.is_symlink() and p.suffix.lower() not in PICTURE and p.stat().st_size <= BIG:
                yield p


def build(zip_path, live=LIVE, folders=None, repos=None, log=print):
    folders, repos = FOLDERS if folders is None else folders, REPOS if repos is None else repos
    sums, missing = {}, []

    def add(z, p, name):
        data = Path(p).read_bytes()
        sums[name] = hashlib.sha256(data).hexdigest()
        z.writestr(name, data)

    with tempfile.TemporaryDirectory(prefix="paksh_ess_") as tmp, zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, repo in {"paksh": Path(live), **repos}.items():
            if not (Path(repo) / ".git").exists():
                missing.append(name)
                continue
            b = _bundle(repo, Path(tmp) / (name + ".bundle"), name == "paksh")
            if b:
                add(z, b, "git/%s.bundle" % name)
        names = set(_git(live, "ls-files", "--", ":(exclude)_site", ":(exclude)sync_sql", ":(exclude)migration_sql", ":(exclude)migration_sql_v2").splitlines())
        for rel in sorted(names | set(WORKING)):
            p = Path(live) / rel
            if p.is_file() and not NEVER.search(rel) and p.stat().st_size <= BIG and not (rel.startswith("docs/") and p.suffix.lower() in PICTURE):
                add(z, p, "program/" + rel.replace("\\", "/"))
        for name, folder in folders.items():
            if not Path(folder).is_dir():
                missing.append(name)
                continue
            for p in _files(folder):
                add(z, p, "%s/%s" % (name, p.relative_to(folder).as_posix()))
        z.writestr("CONTENT.json", json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "commit": _git(live, "rev-parse", "HEAD").strip(),
                                               "github_commit": _git(live, "rev-parse", "origin/main").strip(), "sha256": sums, "missing": missing}, indent=1))
    for m in missing:
        log("  NOTE  not found, so not inside: " + m)
    return sums, missing


def check_zip(path):
    with zipfile.ZipFile(path) as z:
        c = json.loads(z.read("CONTENT.json"))
        for name, want in c["sha256"].items():
            if hashlib.sha256(z.read(name)).hexdigest() != want:
                raise ValueError("damaged inside: " + name)
        if set(z.namelist()) != set(c["sha256"]) | {"CONTENT.json"}:
            raise ValueError("the list of contents does not fit")
    return c


def make(to, passphrase, **kw):
    to = Path(to)
    if len(passphrase) < 16:
        raise SystemExit("The passphrase needs 16 characters or more.")
    dest = to / ("paksh_essentials_%s.zip.enc" % datetime.now().strftime("%Y%m%d_%H%M%S"))
    if dest.exists():
        raise SystemExit("There is already a file of that name.")
    with tempfile.TemporaryDirectory(prefix="paksh_ess_") as tmp:
        plain, part = Path(tmp) / "e.zip", dest.with_name(dest.name + ".partial")
        sums, missing = build(plain, **kw)
        try:
            enc.compress_encrypt(plain, part, passphrase)
            check(part, passphrase)
            part.rename(dest)
        finally:
            part.unlink(missing_ok=True)
    return dest, len(sums), missing


def check(path, passphrase):
    with tempfile.TemporaryDirectory(prefix="paksh_ess_") as tmp:
        enc.decrypt_decompress(Path(path), Path(tmp) / "e.zip", passphrase)
        return check_zip(Path(tmp) / "e.zip")


def unpack(path, passphrase, to):
    to = Path(to)
    if to.exists() and any(to.iterdir()):
        raise SystemExit("The folder %s is not empty. Choose a new one." % to)
    with tempfile.TemporaryDirectory(prefix="paksh_ess_") as tmp:
        enc.decrypt_decompress(Path(path), Path(tmp) / "e.zip", passphrase)
        c = check_zip(Path(tmp) / "e.zip")
        with zipfile.ZipFile(Path(tmp) / "e.zip") as z:
            z.extractall(to)
    return c


def main():
    ap = argparse.ArgumentParser(description="Encrypted copy of the program, the decisions and the records.")
    ap.add_argument("--to")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--unpack", metavar="FILE")
    a = ap.parse_args()
    if not (a.to or a.check):
        ap.error("say where to: --to E:\\")
    if a.to and not a.unpack and not Path(a.to).is_dir():
        sys.exit("There is no folder %s" % a.to)
    word = getpass.getpass("Passphrase (not shown while typing): ")
    try:
        if a.check or a.unpack:
            c = unpack(a.unpack, word, a.to) if a.unpack else check(a.check, word)
            print("Sound. Made %s, %d files." % (c["made"], len(c["sha256"])))
            return 0
        if getpass.getpass("The same again: ") != word:
            sys.exit("The two were not the same. Nothing was written.")
        dest, n, missing = make(a.to, word)
    except ValueError as e:
        sys.exit("FAILED: %s" % e)
    print("Made and checked: %s (%.1f MB, %d files)." % (dest, dest.stat().st_size / 1e6, n))
    print("Keep the passphrase in your password manager. The file is useless without it.")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
