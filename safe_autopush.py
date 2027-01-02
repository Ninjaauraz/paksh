"""
safe_autopush.py - guarded auto-deploy of the GENERATED site only.

Invoked by the scheduled tasks AFTER a successful export_static.py. It commits and
pushes ONLY _site/ (the generated output Vercel serves), with hard safety guards so
an automated run can never publish a half-built site, sweep in source or hand-edited
files, or push a giant database/backup. Every run is logged.

Usage:
    py safe_autopush.py <label> [--dry-run]
      <label>    -> commit message "auto: <label> content update <date>"
      --dry-run  -> run every check and say what stands against publishing. No commit, no push.

It publishes through live._deploy(), so publish_guard.py decides: unapproved program changes, held stories, private files, keys,
a changed or unfinished website, or a public version that cannot be read all stop it. Files somebody staged are left alone.
Every run is logged with its result in autopush_log.txt. Never force-pushes.
"""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
SITE = ROOT / "_site"
LOG = ROOT / "autopush_log.txt"


def _log(line):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {line}\n")
    except OSError:
        pass
    print(f"[{stamp}] autopush: {line}")


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    label = args[0] if args else "content"

    # Guard 1: export must have produced a site
    if not SITE.is_dir():
        _log("ABORT - _site/ missing; export did not produce output. Not pushing.")
        sys.exit(1)

    # Guard 1b: a file-by-file publish that was cut off leaves this marker and a mixed _site/
    if (ROOT / "_site.publishing").exists():
        _log("ABORT - _site/ is only partly replaced. The next export puts the previous site back. Not pushing.")
        sys.exit(1)

    import live
    import publish_guard
    if dry:
        try:
            bad = publish_guard.check_all(ROOT)
        except Exception as e:                   # noqa: BLE001 - a check that cannot finish is a refusal
            bad = [str(e)[:200]]
        _log("dry-run - " + ("would be refused: %s" % "; ".join(bad[:3]) if bad else "nothing stands against publishing") + "; no commit, no push")
        sys.exit(1 if bad else 0)
    r = live._deploy(label)                      # the same checks and the same way out as the update loop
    _log("%s - %s" % ("OK" if r["remote_ok"] else "NOT PUBLISHED", r["detail"]))
    sys.exit(0 if r["remote_ok"] else 2)


if __name__ == "__main__":
    main()
