"""hold_check.py - prove that no story on hold is anywhere in a finished website folder, old or new version.

    py tools/hold_check.py [SITE FOLDER]

Reads every text file of the site and looks for each held story's address, number and headlines (English and Hindi,
taken from the database, which is only read). Use it before publishing anything, above all an older version.
Exit code 0 means nothing was found.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import database   # noqa: E402

SITE = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "_site").resolve()
HOLDS = [h["id"] for h in json.loads((ROOT / "editorial_holds.json").read_text(encoding="utf-8"))["holds"]]


def main():
    if not (SITE / "index.html").exists():
        raise SystemExit("There is no finished website in %s" % SITE)
    ids = "|".join(map(str, HOLDS))
    number = re.compile(r'(?:/story/|/og/(?:v\d+/)?|/events/|"(?:id|story_id|event_id)": ?"?)(%s)(?!\d)' % ids)
    heads = {}
    for i in HOLDS:
        ev = database.get_event(i) or {}
        for k in ("title", "title_hi"):
            t = (ev.get(k) or "").strip()
            if len(t) > 15:
                for form in (t, json.dumps(t)[1:-1], t.replace("&", "&amp;").replace("'", "&#x27;").replace('"', "&quot;")):
                    heads[form] = i
    if len({*heads.values()}) != len(HOLDS):
        print("note: no headline in this database for", sorted(set(HOLDS) - set(heads.values())))
    files = [p for p in SITE.rglob("*") if p.is_file()]
    ids_set = {str(i) for i in HOLDS}

    def scan(p):
        rel = p.relative_to(SITE).as_posix()
        out = [(rel, p.stem)] if p.stem in ids_set and p.parent.name != "fonts" else []
        if p.suffix in (".html", ".json", ".xml", ".txt"):
            s = p.read_text(encoding="utf-8", errors="replace")
            out += [(rel, m) for m in set(number.findall(s))] + [(rel, "headline of %d" % i) for t, i in heads.items() if t in s]
        return out

    with ThreadPoolExecutor(8) as ex:
        found = sorted({x for r in ex.map(scan, files, chunksize=100) for x in r})
    pages = sum(p.parent.name == "story" and p.suffix == ".html" for p in files)
    print("%d files read, %d story pages, %d stories on hold: %s" % (len(files), pages, len(HOLDS), HOLDS))
    for i in HOLDS:
        hits = [f for f, w in found if str(i) in w]
        print("  %d  %s" % (i, "not found anywhere" if not hits else "FOUND in %d files, e.g. %s" % (len(hits), hits[:3])))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
