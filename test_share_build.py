"""Share cards in the site build (share_build.py, export_static.py). No network, no database, nothing outside a temporary folder.
py test_share_build.py"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import export_static as X
import reader_ui
import share_build as S

sys.stdout.reconfigure(encoding="utf-8")
bad = []


def ok(name, cond, note=""):
    print("  %s ... %s" % (name, "OK" if cond else "FAILED %s" % (note,)))
    if not cond:
        bad.append(name)


ROOT = Path(__file__).resolve().parent
STORY = {"id": 900001, "title": "Parliament Passes the Budget", "title_hi": "संसद ने बजट पारित किया", "topic": "Economy", "summary": ["Dr. A. Rao spoke at 5.30 pm. The vote was close.", "More."], "summary_hi": ["संसद ने मतदान किया। और बातें।"],
         "lean_counts": {"left": 2, "center": 3, "right": 1}, "total_sources": 7, "source_count": 31, "evidence_status": "PUBLISHABLE",
         "coverage": {"left": {"sources": ["A", "B"]}, "center": {"sources": ["C", "D", "E"]}, "right": {"sources": ["F"]}},
         "framing": {"left": ["one | two"], "center": ["three"], "right": ["four"]}, "framing_hi": {"left": ["एक"], "center": ["दो"], "right": ["तीन"]}}
VIS = reader_ui.Visuals(ROOT)
q = X._gap_qualifies

print("what a card is given")
r = S.record(STORY, "en", S.NO_PHOTOS, q)
ok("the number is the publications on the page, not the reports", r["n"] == 7)
ok("the three counts are the story's own", r["l"] == [2, 3, 1])
ok("one sentence, whole, abbreviations and times do not end it", r["sum"] == "Dr. A. Rao spoke at 5.30 pm.", r["sum"])
ok("a line inside a note cannot be taken for a new note", r["v"]["L"] == "one / two")
ok("Hindi has its own headline, section and notes", (lambda h: h["t"] == STORY["title_hi"] and h["sec"] == "अर्थव्यवस्था" and h["v"]["R"] == "तीन" and h["sum"] == "संसद ने मतदान किया।")(S.record(STORY, "hi", S.NO_PHOTOS, q)))
ok("no Hindi headline, no Hindi card", S.record(dict(STORY, title_hi=""), "hi", S.NO_PHOTOS, q) is None)
ok("a new note does not change the link card", S.for_preview(r) == S.for_preview(S.record(dict(STORY, framing={"left": ["new"]}), "en", S.NO_PHOTOS, q)))
ok("a publication's own picture is never used", S.record(dict(STORY, image_url="https://example.com/a.jpg"), "en", S.NO_PHOTOS, q)["ph"] is None and "example.com" not in json.dumps(S.download_jobs(S.record(dict(STORY, image_url="https://example.com/a.jpg"), "en", S.NO_PHOTOS, q))))
ok("a comparison needs notes from every side that has publications", S.comparable(r) and not S.comparable(S.record(dict(STORY, framing={"left": ["x"]}), "en", S.NO_PHOTOS, q)))
hours = dict(STORY, lean_counts={"center": 2}, coverage={"center": {"sources": ["Business Today", "The Financial Express", "The Indian Express"]}})
ok("two papers of one owner are one vote and one name", S.record(hours, "en", S.NO_PHOTOS, q)["p"]["C"] == ["Business Today", "The Financial Express"], S.record(hours, "en", S.NO_PHOTOS, q)["p"])
one = dict(STORY, lean_counts={"left": 3}, framing={"left": ["x"]})
ok("one side needs two notes", not S.comparable(S.record(one, "en", S.NO_PHOTOS, q)) and S.comparable(S.record(dict(one, framing={"left": ["x", "y"]}), "en", S.NO_PHOTOS, q)))
ok("limited evidence, no comparison", not S.comparable(S.record(dict(STORY, evidence_status="LIMITED"), "en", S.NO_PHOTOS, q)))

print("the quiet card")
for t in ("Three Die in Nightclub Shooting", "Boy Drowns in River", "Man Held for Trafficking of a Child", "Airstrike Hits Hospital", "Bridge Collapses in Gujarat", "Avalanche Traps Climbers", "Veteran Actor Passes Away", "Israeli strikes hit Gaza", "Mob violence in Manipur"):
    ok(t, S.sens(t) == 1)
for t in ("India Wins the Test Match", "Sensex Falls 400 Points", "Cyber Attack on Banks", "Bank Strike on Monday", "RBI Holds Rates", "US and India Strike Deal", "Awards Announced", "Trade War Fears Lift Gold"):
    ok(t, S.sens(t) == 0)
ok("a goal is not an attack", S.sens("England attack struggles in Sydney", topic="Sports") == 0 and S.sens("Former Captain Dies at 80", topic="Sports") == 1)
S._SAID.update({7: False, 8: True})
ok("a person's word on one story wins", S.sens("Blast kills 9", sid=7) == 0 and S.sens("Budget passed", sid="8") == 1 and S.sens("Blast kills 9", sid=9) == 1)
S._SAID.clear()
ok("Hindi words, whole words only", S.sens("x", "बम धमाके में मौतें") == 1 and S.sens("x", "नवंबर में मुंबई की योजना") == 0)
ok("nobody is given the sealed card by a machine", "return 2" not in (ROOT / "share_build.py").read_text(encoding="utf-8"))

print("photographs")
raw = json.loads((ROOT / "story_visuals.json").read_text(encoding="utf-8"))
ok("every record but one has a source page, and the page is not a picture address", [k for k, p in raw["photos"].items() if not p.get("source")] == ["fog"] and not any((p.get("source") or "").endswith(".webp") for p in raw["photos"].values()))

ph = {k: S.photo(VIS, i) for i, k in VIS.stories.items()}
ok("a photograph brings its credit, licence, source and size", all(p["by"] and p["lic"] and p["w"] and p["alt"] and p["type"] in ("file", "rep", "event") and (p["page"].startswith("https://") or k == "fog") for k, p in ph.items()), ph)
ok("a story without an approved photograph has none", S.photo(VIS, -1) is None)

print("files")
FAKE = {}


def draw_all(b):
    """stands in for the browser"""
    for stem, name, job in b.todo:
        (b.dst / name).write_bytes(b"card"); b.now[stem] = {"f": name, "t": "C", "d": b.today, **S._photo_of(job)}; b.made += 1
    b.todo = []


with tempfile.TemporaryDirectory() as t:
    t = Path(t); S.CACHE = str(t / "cache.json"); real = S.Build.draw
    def build(n, ids, title="One", draw=draw_all, old=None):
        out = t / ("s%d" % n); b = S.Build(old or t / ("s%d" % (n - 1)), out, ids)
        for i in ids:
            b.want(str(i), {"t": title if i == 1 else "Same"})
        draw(b)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            b.finish(); b.save()
        return b, {f.name for f in (out / "static" / "og" / S.DESIGN).glob("*.jpg")}, log.getvalue()
    b1, f1, _ = build(1, [1, 2, 3]); b2, f2, _ = build(2, [1, 2, 3])
    ok("an unchanged site draws nothing", b1.made == 3 and b2.made == 0 and f1 == f2)
    b3, f3, _ = build(3, [1, 2, 3], "Changed")
    ok("a changed headline gives a new address; the old card stays for a while", b3.made == 1 and len(f3) == 4 and f1 < f3)
    b4, f4, log = build(4, [1, 2], "Changed")
    ok("a story that is no longer on the site has no card left, old or new", not any(n.startswith("3-") for n in f4) and len(f4) == 3)
    ok("and nothing names it", "3-" not in log and '"3"' not in Path(S.CACHE).read_text() and "3-" not in Path(S.CACHE).read_text())
    c = json.loads(Path(S.CACHE).read_text()); c["_old"] = {k: ["2020-01-01", ""] for k in c["_old"]}; Path(S.CACHE).write_text(json.dumps(c))
    ok("a replaced card goes after %d days" % S.KEEP_DAYS, len(build(5, [1, 2], "Changed")[1]) == 2)

    # the drawing program breaks
    here = S.HERE; S.HERE = t / "broken"; S.HERE.mkdir()
    for f in ("cards.css", "cards.js", "home.js"):
        (S.HERE / f).write_text("x")
    (S.HERE / "paksh_cards.py").write_text("raise SystemExit(3)")
    with contextlib.redirect_stdout(io.StringIO()):
        b6, f6, _ = build(6, [1, 2, 9], "Changed again", draw=real)
    ok("a broken drawing program keeps every earlier card, and a new story simply has none", b6.failed == 3 and b6.get("1") and b6.get("2") and not b6.get("9"))
    S.TIME_LIMIT = 2; (S.HERE / "paksh_cards.py").write_text("import time; time.sleep(60)")
    with contextlib.redirect_stdout(io.StringIO()):
        b7, _, _ = build(7, [1], "Slow", draw=real)
    ok("one that hangs is stopped at the time limit", b7.failed == 1 and b7.get("1"))
    S.HERE = here

    def ph(n, photos, title, draw=draw_all):
        with contextlib.redirect_stdout(io.StringIO()):
            b = S.Build(t / ("p%d" % (n - 1)), t / ("p%d" % n), [5], photos); b.want("5", {"story": {"t": title, "ph": {"f": "x"} if photos else None}}); draw(b); b.finish(); b.save()
        return len(list((t / ("p%d" % n)).rglob("*.jpg")))
    ok("a photograph that is withdrawn takes its cards with it", [ph(1, ["x"], "a"), ph(2, ["x"], "b"), ph(3, [], "b")] == [1, 2, 1])

    v2 = t / "s7" / "static" / "og" / "v2"; v2.mkdir(parents=True)
    for i in ("1", "2", "3", "root"):
        (v2 / (i + ".png")).write_bytes(b"old")
    S.carry_v2(t / "s7", t / "s8", {1, 2}, {2})
    ok("earlier cards stay, but not for a story that is gone or a photograph that may never be used", sorted(p.stem for p in (t / "s8" / "static" / "og" / "v2").glob("*")) == ["1", "root"])
    ok("no list of cards is inside the site", not [p for p in t.glob("s*/**/*.json")])

print("what a link shows")
shell = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
tag = lambda h, k: re.findall(r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(k), h)
h = X._share_tags(shell, "Title & more", "", "https://paksh.news/static/og/v3/1-a.jpg", 'Say "x"')
ok("every tag once, no empty description", all(len(tag(h, k)) == 1 for k in ("og:title", "og:image", "og:image:type", "og:image:width", "og:image:height", "og:image:alt", "twitter:title", "twitter:image", "twitter:card")) and not tag(h, "og:description") and not tag(h, "twitter:description"))
ok("text is escaped", "Title &amp; more" in h and "Say &quot;x&quot;" in h)
try:
    X._share_tags(shell.replace("og:image:alt", "og:image:other"), "a", "b", "c", "d"); ok("a changed shell stops the build", False)
except SystemExit:
    ok("a changed shell stops the build", True)
p = X._story_html(shell, dict(STORY, articles=[]))
ok("a story's shared title has no site name", tag(p, "og:title") == ["Parliament Passes the Budget"])
ok("a story without a card shows the homepage card and says so", tag(p, "og:image")[0].endswith("/static/og-home.jpg") and tag(p, "og:image:alt") == [S.HOME[2]])
ok("a short first sentence is the description", tag(p, "og:description") == ["Dr. A. Rao spoke at 5.30 pm."])
ok("the search description stays the long one", len(tag(p, "description")[0]) > 40)
ok("a quiet story has no description, one publication is singular", S.description(dict(r, sens=1)) == "" and S.description(dict(r, sum="x" * 81, n=1)) == "1 publication, compared on Paksh.")
ok("the picture is described in words", S.alt(r, "D") == "Parliament Passes the Budget. 7 publications: Left 2, Centre 3, Right 1." and S.alt(r, "sealed") == "Paksh.")
print("FAILED: %s" % bad if bad else "ALL ASSERTIONS PASSED")
sys.exit(bool(bad))
