"""A test copy of the site, made from the files of the finished one: no database, no AI, no production folder touched.

    py tools/ux/build_light.py SITE_FOLDER OUT_FOLDER [NUMBER_OF_STORIES]      (default 1500, 0 = all)

SITE_FOLDER is only read. vendor/ (Babel, Tailwind) is taken from the folder in PAKSH_VENDOR when this worktree has none."""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ["PAKSH_DATA_DIR"] = tempfile.mkdtemp(prefix="paksh-no-db-")      # whatever is imported can never open the real one
import export_static as X          # noqa: E402
import reader_ui                   # noqa: E402

A = [a for a in sys.argv[1:] if a != "--fast"]      # --fast: without the account screens' two slow build steps
site, out = Path(A[0]).resolve(), Path(A[1]).resolve()
count = int(A[2]) if len(A) > 2 else X.RECENT_FEED_N
if out == site or site in out.parents or (out.exists() and not (out / ".light").exists() and any(out.iterdir())):
    raise SystemExit("OUT_FOLDER must be new, or one this script made")
t0 = time.time()
J = lambda *p: json.loads(site.joinpath("data", *p).read_text(encoding="utf-8"))
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)
(out / ".light").write_text("made by tools/ux/build_light.py", encoding="utf-8")
if not (ROOT / "vendor" / "babel.min.js").exists():
    v = Path(os.environ["PAKSH_VENDOR"])
    (ROOT / "vendor").mkdir(exist_ok=True)
    for f in ("babel.min.js", "tailwindcss.exe"):
        shutil.copy2(v / f, ROOT / "vendor" / f)
X.OUT = out
shutil.copytree(ROOT / "static", out / "static")
for f in ("index.html", "account.html"):
    (out / "static" / f).unlink()
if "--fast" not in sys.argv:
    X._precompile_jsx()
    X._build_tailwind()
reader = reader_ui.Reader(ROOT, out, X._gap_qualifies, [s["name"] for s in J("sources.json")["sources"]], X.share_build.DESIGN == "v2")
shell = reader.shell((ROOT / "static" / "index.html").read_text(encoding="utf-8"))
recent, archive = J("events.json")["events"], J("events-archive.json")["events"]
rows = recent + archive
for f in site.joinpath("data").glob("*.json"):
    shutil.copy2(f, out / "data" / f.name) if (out / "data").exists() else ((out / "data").mkdir(), shutil.copy2(f, out / "data" / f.name))
shutil.copytree(site / "data" / "storylines", out / "data" / "storylines")
gaps = J("blindspots-all.json")
want = [e["id"] for e in rows][: count or None]
want += [e["id"] for k in ("left_heavier", "right_heavier") for e in gaps[k][:80]] + list(reader.visuals.numbers) + list(reader.visuals.stories)
want += [r["i"] for r in J("ui", "home.json")["rows"] + J("ui", "home.json")["gaps"]]      # the homepage's own stories, whatever the size
want = list(dict.fromkeys(want))
# share cards exactly as the exporter makes them: taken over from the last copy made in OUT_FOLDER, only new ones drawn
X.OG_CARD_N = min(X.OG_CARD_N, count or X.OG_CARD_N)
X.share_build.CACHE = str(Path(str(out) + ".cards") / "cards.json")
card_ids = [e["id"] for e in rows][: X.OG_CARD_N]
fulls = {i: json.loads(f.read_text(encoding="utf-8")) for i in dict.fromkeys(card_ids + want) for f in [site / "data" / "events" / ("%s.json" % i)] if f.is_file()}
og = {int(p.stem) for p in (site / "static" / "og" / "v2").glob("*.png") if p.stem.isdigit()} if X.share_build.DESIGN == "v2" else set()
t2 = time.time()
X._share_all(Path(str(out) + ".cards"), reader, rows, fulls, recent, {i: 1 for i, f in fulls.items() if f.get("storyline")})
print("share cards in %.1f s" % (time.time() - t2))
names, size, n = {}, 0, 0
t1 = time.time()
for i in dict.fromkeys(want):
    src = site / "data" / "events" / ("%s.json" % i)
    if not src.is_file():
        continue
    full = reader.mark(json.loads(src.read_text(encoding="utf-8")))
    c = X._SHARE and X._SHARE.get(str(i))
    if c:
        full["share"] = {"og": "/static/og/%s/%s" % (X.share_build.DESIGN, c["f"]), **({"s": 1} if X.share_build.sens(full.get("title"), full.get("title_hi"), full.get("topic"), full["id"]) else {})}
    names[i] = {x for b in ("left", "center", "right") for x in (((full.get("coverage") or {}).get(b) or {}).get("sources") or [])}
    X.write_json(out / "data" / "events" / ("%s.json" % i), full)
    html = X._story_html(shell, full, og, reader)
    (out / "story").mkdir(exist_ok=True)
    (out / "story" / ("%s.html" % i)).write_text(html, encoding="utf-8")
    size += len(html.encode("utf-8"))
    n += 1
print("stories: %d in %.1f s, average page %d bytes" % (n, time.time() - t1, size / max(n, 1)))
lines = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((site / "data" / "storylines").glob("*.json"))]
X._write_reader_pages(reader, shell, (ROOT / "static" / "account.html").read_text(encoding="utf-8"),
                      {"rows": rows, "recent": recent, "homepage": J("homepage.json"), "sections": J("sections.json"), "gaps": gaps,
                       "storylines": lines, "sources": J("sources.json")["sources"], "names": names})
reader.close()
X._share_end()
keep = Path(str(out) + ".cards")            # stands in for "the site being replaced" the next time
shutil.rmtree(keep, ignore_errors=True)
if X._SHARE is not None:
    shutil.copytree(out / "static" / "og", keep / "static" / "og", copy_function=lambda a, b: X.share_build.link(Path(a), Path(b)))
    X._SHARE.save()
(out / "csp.txt").write_text(X.CSP_POLICY.replace("script-src 'self'", "script-src 'self' " + reader.csp_hash, 1), encoding="utf-8")
print("light copy ready in %.0f s: %s" % (time.time() - t0, out))
