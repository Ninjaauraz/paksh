"""test_reader_ui.py - the rules behind what a reader is told (static/app.jsx), executed for real in Node:
"today" labels, counts in words, coverage-gap wording, near-duplicate folding, search ranking, card text fitting.
Run: py test_reader_ui.py   (needs node, no database, no network)"""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent
SRC = (ROOT / "static" / "app.jsx").read_text(encoding="utf-8").replace("\r\n", "\n")
NODE = shutil.which("node")
F = []


def check(label, cond, got=""):
    print("  %s ... %s%s" % (label, "OK" if cond else "FAIL", "" if cond else "  got: %r" % (got,)))
    if not cond:
        F.append(label)


def cut(a, b):
    i = SRC.index(a)
    return SRC[i:SRC.index(b, i)]


if not NODE:
    raise SystemExit("SKIPPED: node is not installed, nothing was checked")
JS = ("const BIAS={left:{en:'Left',hi:'वाम'},center:{en:'Centre',hi:'केंद्र'},right:{en:'Right',hi:'दक्षिण'}};const lbl=(s,l)=>BIAS[s][l];"
      + cut("    const _ts=(iso)", "    const timeAgo=") + cut("    const absDate=", "    const domSide=")
      + cut("    /* ---------------- counting, in words", "    /* ---------------- dialogs")
      + cut("    const wrapText=", "    async function drawShareCard"))


def js(expr):
    r = subprocess.run([NODE, "-e", JS + ";console.log(JSON.stringify(%s))" % expr], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise SystemExit("node failed: " + r.stderr[-800:])
    return json.loads(r.stdout)


print("=== dates ===")
check("stored times are read as UTC and shown in Indian time, labelled", js("absDate('2026-11-24T12:00:00','en')").endswith("5:30 pm IST"), js("absDate('2026-11-24T12:00:00','en')"))
now = "Date.parse('2026-11-24T19:00:00Z')"      # 00:30 on the 25th in India
check("'today' follows the Indian calendar day across midnight",
      js("[isTodayIST('2026-11-24T18:45:00',%s),isTodayIST('2026-11-24T18:15:00',%s)]" % (now, now)) == [True, False])
card = lambda t, l, c, r: json.dumps({"created_at": t, "counts": {"left": l, "center": c, "right": r}})
A, B, OLD = card("2026-11-24T18:45:00", 2, 5, 3), card("2026-11-24T18:50:00", 4, 9, 6), card("2026-11-10T10:00:00", 9, 9, 9)
check("'Most covered today' only for today's most covered story", js("leadLabel(%s,[%s,%s,%s],'en',%s)" % (B, A, B, OLD, now)) == "Most covered today")
check("a leading story that is not the most covered does not claim it", js("leadLabel(%s,[%s,%s],'en',%s)" % (A, A, B, now)) == "Leading today")
check("an old story never says 'today'", js("[leadLabel(%s,[%s],'en',%s),leadLabel(%s,[%s],'hi',%s)]" % (OLD, OLD, now, OLD, OLD, now)) == ["Widely covered", "व्यापक रूप से कवर"])
check("two votes are not called widely covered", js("leadLabel(%s,[],'en',%s)" % (card("2026-11-10T10:00:00", 0, 2, 0), now)) == "Lead story")
check("a missing date is never fresh", js("[hoursOld(null)>1e9,isTodayIST('')]") == [True, False])

print("\n=== counts ===")
story = {"counts": {"left": 1, "center": 1, "right": 0}, "coverage": {"left": {"sources": ["A"]}, "center": {"sources": ["B", "C"]}},
         "outlets": [{"source": "A", "lean": "left"}, {"source": "A", "lean": "left"}, {"source": "B", "lean": "center"},
                     {"source": "C", "lean": "center"}, {"source": "X", "lean": "international"}]}
n = js("storyNumbers(%s)" % json.dumps(story))
check("reports, publications, rated and votes are four different numbers",
      (n["reports"], n["pubs"], n["rated"], n["votes"], n["intl"]) == (5, 4, 3, 2, 1), n)
t = js("numbersText(storyNumbers(%s),'en')" % json.dumps(story))
check("the sentence explains why votes are fewer than rated publications", "5 reports from 4 publications" in t and "2 votes" in t and "same owner" in t, t)
check("the Hindi sentence carries the same numbers", all(x in js("numbersText(storyNumbers(%s),'hi')" % json.dumps(story)) for x in ("5", "4", "3", "2")))

print("\n=== coverage gaps ===")
g = lambda l, c, r: json.dumps({"counts": {"left": l, "center": c, "right": r}})
check("zero / low / insufficient are told apart", js("[gapState(%s,'left'),gapState(%s,'left'),gapState(%s,'left')]" % (g(0, 5, 4), g(1, 5, 4), g(0, 1, 1))) == ["zero", "low", "insufficient"])
s = js("gapSentence(%s,'left','en')" % g(0, 5, 4))
check("the wording says 'detected', never 'missing' or 'ignored'", "detected" in s and not any(w in s.lower() for w in ("missing", "ignored", "yet")), s)
check("monitoring: ok, incomplete and unavailable", js("[monitoring({rated_publications:100,rated_publications_active:80}).state,monitoring({rated_publications:100,rated_publications_active:40}).state,monitoring({}).state]") == ["ok", "incomplete", "unavailable"])
cs = json.dumps([{"gapSide": "left", "story": {"id": i, "headline": h}} for i, h in enumerate((
    "Cyclone Akvan makes landfall near Puri coast", "Cyclone Akvan makes landfall near the Puri coast today", "Parliament passes the new broadcasting bill"))])
folded = js("foldSimilar(%s).map(c=>[c.story.id,c.similar.map(x=>x.id)])" % cs)
check("overlapping stories are folded under the first, unrelated ones kept", folded == [[0, [1]], [2, []]], folded)

print("\n=== search ===")
ev = [{"id": 1, "title": "Rain hits Mumbai", "summary": "The budget session was delayed", "published_at": "2026-11-20"},
      {"id": 2, "title": "Budget session opens in Delhi", "summary": "", "published_at": "2026-11-01"},
      {"id": 3, "title": "Session on budget rules", "summary": "", "published_at": "2026-11-22"},
      {"id": 4, "title": "Café owners protest", "title_hi": "कैफ़े मालिकों का विरोध", "published_at": "2026-11-02"}]
q = lambda x: js("rankSearch(%s,%s).map(e=>e.id)" % (json.dumps(ev), json.dumps(x)))
check("exact phrase in a headline first, summary-only match last", q("budget session") == [2, 3, 1], q("budget session"))
check("accents and nukta are ignored", q("cafe") == [4] and q("कैफे") == [4])
check("empty, blank and nonsense queries return nothing", q("") == [] and q("   ") == [] and q("zzz((") == [])
big = "Array.from({length:16000},(_,i)=>({id:i,title:'Story number '+i+' about the state budget and elections',title_hi:'राज्य बजट और चुनाव '+i}))"
ms = js("(()=>{const e=%s;const t=Date.now();rankSearch(e,'budget 159');return Date.now()-t;})()" % big)
check("16,000 stories are searched in under 400 ms (took %s ms)" % ms, ms < 400)

print("\n=== comparison card text ===")
m = "(x=>x.length*10)"
check("text wraps inside the width", js("wrapText(%s,'one two three four',90,3)" % m) == ["one two", "three", "four"])
check("too long, or a single word wider than the card, asks for a smaller size", js("[wrapText(%s,'one two three four',90,2),wrapText(%s,'unbreakablelongword',90,3)]" % (m, m)) == [None, None])

print("\n=== source rules ===")
check("no reader information goes to Google for icons", "google.com/s2" not in SRC)
check("no placeholder address ships", "paksh.example" not in SRC)
check("data is always fetched from an absolute path", 'fetch("/data/"' in SRC and "Date.now());" not in cut("async function apiGet", "async function loadAll"))
check("setup never opens by itself", "{onboard && setup && <Onboarding" in SRC)
check("the ad question is asked only when an ad unit exists", 'needAds={adsConsent==="" && !!ADSENSE_CLIENT}' in SRC)
print("FAILED: " + ", ".join(F) if F else "ALL ASSERTIONS PASSED")
raise SystemExit(1 if F else 0)
