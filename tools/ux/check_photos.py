"""Keeps AI-made pictures off the site. Reads the photographs of the newest stories, looks for an AI label inside each file,
and makes sheets to look through (each picture with its story number).

    py tools/ux/check_photos.py SITE_FOLDER OUT_FOLDER [NUMBER_OF_STORIES=1500]            what the pages show now
    py tools/ux/check_photos.py SITE_FOLDER OUT_FOLDER [NUMBER_OF_STORIES=1500] --waiting  what is held back until looked at

Then, with the same words, one of these:
    --not 33233,33048          these stories' pictures are AI-made or unsuitable: never show them (photos_blocked.txt)
    --rest-ok                  all others on the sheets are fine (photos_checked.txt); use it only after looking at every sheet

A picture that carries an AI label is always blocked by these two. Most AI-made pictures carry none, so looking is the real check.
Nothing is published. The files are only read into memory; the sheets are for checking and stay outside the project."""
import concurrent.futures as cf
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import static_pages as pages  # noqa: E402

V = sys.argv[1:]
NOT = set()
if "--not" in V:
    k = V.index("--not")
    NOT = {x.strip() for x in V[k + 1].split(",") if x.strip()}
    del V[k:k + 2]
A = [a for a in V if not a.startswith("--")]
WAITING = "--waiting" in V
site, out, n = Path(A[0]), Path(A[1]), int(A[2]) if len(A) > 2 else 1500
out.mkdir(parents=True, exist_ok=True)
SIGN = re.compile(rb"trainedAlgorithmicMedia|algorithmicMedia|compositeSynthetic|Made with Google AI|Midjourney|DALL.E|Stable Diffusion|OpenAI|ChatGPT|Adobe Firefly|AI[- ]generated|generated (?:by|with|using) AI", re.I)


def look(job):
    i, p = job
    try:
        r = urllib.request.urlopen(urllib.request.Request(p["u"], headers={"User-Agent": "Mozilla/5.0"}), timeout=15)
        b = r.read(8_000_000)
        im = Image.open(io.BytesIO(b))
        im.draft("RGB", (400, 300))
        im = im.convert("RGB")
        im.thumbnail((240, 160))
        m = SIGN.search(b)
        return i, p, m and m.group(0).decode("latin-1"), im
    except Exception as e:
        return i, p, None, str(e)[:60]


jobs = []
blocked = pages.photo_list(ROOT, "photos_blocked.txt")
for e in json.loads((site / "data" / "events.json").read_text(encoding="utf-8"))["events"][:n]:
    f = json.loads((site / "data" / "events" / ("%s.json" % e["id"])).read_text(encoding="utf-8"))
    if f.get("visual"):
        continue
    if f.get("photo") and not WAITING:
        jobs.append((e["id"], f["photo"]))
    u = pages.good_photo(f.get("image_url"))
    if WAITING and not f.get("photo") and u and u not in blocked:
        by = next((x.get("source") for x in f.get("sources") or [] if x.get("url", "").split("/")[2:3] and x["url"].split("/")[2].split(".")[-2:] == u.split("/")[2].split(".")[-2:]), "?")
        jobs.append((e["id"], {"u": u, "by": by}))
with cf.ThreadPoolExecutor(12) as ex:
    R = list(ex.map(look, jobs))
ok = [r for r in R if not isinstance(r[3], str)]
print("%d stories have a publication's photograph on these sheets, %d load here, %d carry an AI label" % (len(R), len(ok), sum(bool(r[2]) for r in R)))
for i, p, m, im in R:
    if m or isinstance(im, str):
        print("AI LABEL" if m else "not loaded", i, p["by"], m or im, p["u"][:150])
for k in range(0, len(ok), 70):
    s = Image.new("RGB", (10 * 244, 7 * 182), "white")
    d = ImageDraw.Draw(s)
    for j, (i, p, m, im) in enumerate(ok[k:k + 70]):
        x, y = j % 10 * 244, j // 10 * 182
        s.paste(im, (x, y))
        d.text((x + 2, y + 162), "%s %s%s" % (i, p["by"][:22], " AI" if m else ""), fill="red" if m else "black")
    s.save(out / ("photos-%02d.jpg" % (k // 70 + 1)), quality=80)
if NOT or "--rest-ok" in sys.argv:
    unknown = NOT - {str(r[0]) for r in R}
    if unknown:
        sys.exit("not on the sheets: %s. Nothing written." % ", ".join(sorted(unknown)))
    for name, pick in (("photos_blocked.txt", lambda i, m: m or str(i) in NOT), ("photos_checked.txt", lambda i, m: "--rest-ok" in sys.argv and not m and str(i) not in NOT)):
        have = pages.photo_list(ROOT, name)
        new = [(p["u"], i, p["by"]) for i, p, m, im in R if not isinstance(im, str) and pick(i, m) and p["u"] not in have and p["by"] not in ("" if name == "photos_blocked.txt" else pages.PHOTO_PUBLICATIONS)]
        with (ROOT / name).open("a", encoding="utf-8", newline="\n") as h:
            h.writelines("%s %s %s\n" % x for x in new)
        print("%d added to %s" % (len(new), name))
