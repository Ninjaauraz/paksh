"""Holds, releases, review flags and Hindi repairs. Run:  py test_editorial.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

box = Path(tempfile.mkdtemp(prefix="paksh_hold_"))
os.environ["PAKSH_HOLDS_FILE"] = str(box / "holds.json")
import database
import editorial as ed
import hindi_text as hi

FAILED = []


def check(label, ok):
    print("  %s ... %s" % (label, "OK" if ok else "FAIL"))
    if not ok:
        FAILED.append(label)


urls = ["https://example.org/%d" % i for i in range(10)]
row = lambda i, **k: dict({"id": i, "title": "A real headline"}, **k)
check("1: no file means nothing is held", database._is_publishable(row(5)))
ed.hold(5, "checking", urls)
check("2: a held story is not publishable, others are", not database._is_publishable(row(5)) and database._is_publishable(row(6)))
check("3: holding twice adds nothing", ed.hold(5, "again") is False and len(ed.load()["holds"]) == 1)
H = ed.load()["holds"]
check("4: the same reports under a new story number are still held", ed.held_by(99, urls[:6], H) is not None)
check("5: a different story that shares a few reports is not held", ed.held_by(98, urls[:3] + ["https://other.example/%d" % i for i in range(9)], H) is None)
check("6: the file holds fingerprints, not links", "example.org" not in ed.HOLDS_FILE.read_text(encoding="utf-8"))
check("7: release puts the story back and keeps a record", ed.release(5, "checked by the owner") and database._is_publishable(row(5)) and ed.load()["released"][0]["id"] == 5)
ed.HOLDS_FILE.write_text("{ not json", encoding="utf-8")
try:
    database._is_publishable(row(5)); stopped = False
except ValueError:
    stopped = True
check("8: a damaged hold file stops the export instead of publishing everything", stopped)

F = ed.flags
check("9: a hedge in the reports that the summary drops is flagged",
      "allegation_unattributed" in F("Official took bribes", "Ravi Kumar took bribes from builders.", ["Ravi Kumar accused of taking bribes"]))
check("10: an attributed allegation is not", "allegation_unattributed" not in F("Official accused", "Ravi Kumar is accused of bribery.", ["Ravi Kumar accused of taking bribes"]))
check("11: a crime involving a child is flagged", "minor" in F("Man arrested", "Police arrested a man accused of assault on a 12-year-old girl.", []))
check("12: ordinary news has no flags", F("RBI keeps repo rate at 5.25%", "The Reserve Bank of India left rates unchanged.", ["RBI holds rates", "Rates unchanged, says Sanjay Malhotra"]) == [])
check("13: death tolls are read from headlines", ed.tolls(["Six killed in blast", "Death toll rises to 24", "At least 1,200 people killed", "Budget 2026 claims 7% growth"]) == [6, 24, 1200])
check("14: differing tolls are flagged, equal ones are not", "casualty_figures_differ" in F("Fire", "", ["3 killed in fire", "24 dead in fire"]) and F("Fire", "", ["3 killed", "Three dead"]) == [])
check("15: readers see the allegation note only when the text speaks of one",
      ed.reader_notes(["crime_allegation"], "Ravi Kumar was convicted of murder") == [] and ed.reader_notes(["crime_allegation"], "He is accused of murder") == ["allegations"])

check("16: a word stuck to a Hindi postposition is separated", hi.tidy("कांग्रेस नेCEC के खिलाफ प्रदर्शन") == "कांग्रेस ने CEC के खिलाफ प्रदर्शन")
for s in ("ESPN और CSIR-CEERI ने GaN तकनीक पर साझेदारी की", "रिलायंस Jio का IPO मंज़ूर", "राज्य में 5G सेवा"):
    check("17: normal mixed text is untouched: " + s, hi.tidy(s) == s and not hi.is_garbled(s))
check("18: a name broken in the middle is reported, never guessed", hi.is_garbled("सैनofi ने कहा") and hi.tidy("सैनofi ने कहा") == "सैनofi ने कहा")
check("19: Bengali in the Hindi field counts as missing", hi.tidy("তারাপিঠ হোটেল অগ্নিকাণ্ডে ৯ জনের মৃত্যু") == "")
fx = hi.corrections()
check("20: every correction is clean Hindi", len(fx) == 59 and all(not hi.is_garbled(v["to"]) and hi.is_hindi(v["to"]) for v in fx.values()))
k = next(iter(fx))
check("21: a correction applies only to the exact headline that was reviewed", hi.headline(k, fx[k]["from"], fx) == fx[k]["to"] and hi.headline(k, "नया शीर्षक", fx) == "नया शीर्षक")
real = json.loads((Path(ed.__file__).parent / "editorial_holds.json").read_text(encoding="utf-8"))
check("22: story 30931 is on hold or its release is recorded", 30931 in [h["id"] for h in real["holds"]] + [h["id"] for h in real.get("released", [])])

print("FAILED: %s" % FAILED if FAILED else "ALL ASSERTIONS PASSED")
sys.exit(1 if FAILED else 0)
