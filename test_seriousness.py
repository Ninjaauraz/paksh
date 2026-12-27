"""py test_seriousness.py: the rule for how serious a story is (order of the front page only)."""
import sqlite3
from datetime import datetime
import homepage_rank as hr, seriousness as s
bad = []
def ok(name, x): print("  ok  " if x else "  FAIL", name); x or bad.append(name)
L = lambda t: s.level_of(t, 2026)
print("several killed")
for t in ("Meghalaya illegal coal mine blast kills 8 workers", "Eight Dead, Many Feared Trapped In Meghalaya Rat-Hole Mine Blast", "Meghalaya mine blast toll rises to 10", "10 Assam workers killed in mine blast", "Fire at Brazil Retirement Home Kills at Least 13",
          "Peru mudslide death toll reaches 73 amid heavy rains", "खदान विस्फोट में आठ की मौत", "सड़क हादसे में 5 लोगों की मौत, 12 घायल", "Dozens killed as ferry sinks"): ok(t, L(t) == "grave")
print("numbers that are not deaths")
for t in ("Clint Eastwood dies at 96", "Sprinter Clarence Munyai dies at 28", "Attack on airport kills one, injures eight", "Man dies after falling from Six Flags roller coaster", "Police arrest 5 juveniles for murder of guard", "Two killed, 14 injured in bus accident",
          "17-year-old found shot dead", "17 साल के छात्र की मौत", "India names 28 Ladakh locations", "Woman killed 12 km from home"): ok(t, L(t) != "grave")
print("danger")
for t in ("Several feared trapped after building collapse", "Bus accident leaves two dead", "Thousands evacuated as cyclone nears", "हादसे में दो घायल"): ok(t, L(t) == "serious")
print("no extra weight")
for t in ("Convict in 2006 blasts that killed 189 gets bail", "Anniversary of the quake that killed 9000", "Court upholds death penalty for four", "Opposition kills the bill", "Stock markets crash", "Parliament deadlock enters day 4", "1984 riots: 3 killed, court hears plea", "Israel strikes Hezbollah chief near Beirut"): ok(t, L(t) == "plain")
print("light")
for t in ("Shah Rukh Khan-starrer King drops scene", "Bollywood actor welcomes baby", "फिल्म का ट्रेलर रिलीज"): ok(t, L(t) == "light")
for t in ("Actor Imran Khan detained during Mumbai protest", "High Court refuses to ban film"): ok(t + ": public affairs", L(t) == "plain")
ok("deaths at a film outweigh the film", L("Stampede at film premiere kills 6") == "grave")
print("one publisher, one voice")
G, P = "Blast kills 8", "Rescue teams reach site"
ok("one loud headline among six decides nothing", s.assess([("a", G)] + [(x, P) for x in "bcdef"])["level"] == "plain")
ok("a third is enough", s.assess([("a", G), ("b", G)] + [(x, P) for x in "cdef"])["level"] == "grave")
ok("the same owner twice is one voice", s.assess([("a", G), ("a", G)] + [(x, P) for x in "bcdef"])["level"] == "plain")
ok("grave and serious voices add up to serious", s.assess([("a", G), ("b", "Two hurt in blast")] + [(x, P) for x in "cdef"])["level"] == "serious")
ok("topic Entertainment is light, Sports lighter", s.assess([("a", P)], "Entertainment")["weight"] == .7 and s.assess([("a", P)], "Sports")["weight"] == .6)
ok("no headlines: plain", s.assess([])["weight"] == 1)
print("in the ranking")
now = datetime(2026, 12, 27, 2, 45); e = dict(id=1, title="x", region="India", topic="Crime & Law", lean_counts=dict(left=3, center=12, right=2), published_at="2026-12-26T18:51:38", summary_method="llm")
si, v = dict(independent_count=1, dev_count=0, latest_dev_time=None), dict(owners_recent=3); a = hr.homepage_rank_story(e, si, v, now); b = hr.homepage_rank_story(e, si, v, now, dict(level="grave", weight=1.6))
ok("without an assessment the score is the old one", a["seriousness"] == "plain" and abs(a["score"] - a["interest"] * a["freshness"] * a["india_relevance"]) < 1e-3)
ok("the weight multiplies the score and nothing else", abs(b["score"] / a["score"] - 1.6) < 1e-3 and all(a[k] == b[k] for k in a if k not in ("score", "seriousness")))
c = sqlite3.connect(":memory:"); c.execute("create table articles(event_id,source,title)"); c.executemany("insert into articles values(1,?,?)", [("A", G), ("B", G)])
F = s.fetch(c, [e, dict(id=2, topic="Entertainment")], now); ok("read from the stored headlines", F[1]["level"] == "grave" and F[2]["level"] == "light")
ok("the event itself is not touched", "seriousness" not in e and e["lean_counts"] == dict(left=3, center=12, right=2))
print("failed:", len(bad)); raise SystemExit(bool(bad))
