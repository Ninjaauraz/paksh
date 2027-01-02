"""Is anything in the Cloudflare folder that must not be public? py tools/cloudflare/private_check.py FOLDER
Only kinds of file the site uses, no database or key file, and no text that looks like a key, a path on this computer or an
editorial record, also inside the bundles. Prints places and kinds, never the text that was found."""
import gzip
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import publish_guard as guard       # noqa: E402 - what is private is written down once, there

OUT = Path(sys.argv[1]).resolve()
KINDS = {".html", ".json", ".js", ".css", ".jpg", ".png", ".webp", ".svg", ".ico", ".woff2", ".xml", ".txt", ".webmanifest", ".bin"}
BARE = {"_headers", "_redirects"}
NAMES = re.compile(r"(?i)\.env|\.db|sqlite|ai_keys|secret|credential|hold|backup|\.log$|\.py$|\.bat$|\.map$|CLAUDE|AGENTS|photos_(?:blocked|checked)|quiet_stories|settings\.local")

def look(name, raw):
    return ["%s: %s" % (k, name) for k in guard.private_kinds(raw)]


def one(p):
    rel, b = p.relative_to(OUT).as_posix(), p.read_bytes()
    out = []
    if p.suffix.lower() not in KINDS and rel not in BARE:
        out.append("kind of file not expected: " + rel)
    if NAMES.search(rel) or guard.PRIVATE_NAME.search(rel):
        out.append("name not expected: " + rel)
    if b[:15] == b"SQLite format 3":
        out.append("database: " + rel)
    if rel.startswith("_b/") and p.stem.isdigit():
        n = int.from_bytes(b[:4], "big")
        for k, e in json.loads(b[4:4 + n]).items():
            for at, ln in (e[:2], e[3:5]):
                out += look("story " + k, gzip.decompress(b[4 + n + at:4 + n + at + ln]))
    elif rel.endswith(".gz.bin"):
        out += look(rel, gzip.decompress(b))
    elif p.suffix.lower() not in {".jpg", ".png", ".webp", ".ico", ".woff2"}:
        out += look(rel, b)
    return out


files = [p for p in OUT.rglob("*") if p.is_file()]
with ThreadPoolExecutor(8) as ex:
    bad = [x for r in ex.map(one, files) for x in r]
print(len(files), "files:", dict(Counter(p.suffix or p.name for p in files)))
print("top level:", sorted(p.name for p in OUT.iterdir()))
for k, n in Counter(x.split(":")[0] for x in bad).items():
    print("  FOUND", n, k, [x.split(": ", 1)[1] for x in bad if x.startswith(k)][:6])
print("NOTHING PRIVATE FOUND" if not bad else "%d PLACES TO LOOK AT" % len(bad))
raise SystemExit(bool(bad))
