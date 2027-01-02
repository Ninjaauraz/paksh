"""The rules behind the returning reader's homepage, pins, comparison notes, switches and small browser helpers (UX-005).
No network, no database, no real pins file.   Run:  py test_reader_feed.py"""
import json
import os
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import homepage_pins
import reader_feed as F

bad, ROOT = [], Path(__file__).resolve().parent
NOW = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
Z = lambda h: (NOW + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")


def check(name, ok, got=""):
    print("  %s ... %s%s" % (name, "OK" if ok else "FAIL", "" if ok else "  got: %r" % (got,)))
    ok or bad.append(name)


print("only what is known to be public")
ev = lambda i, **k: {"id": i, "published_at": Z(-3), "live_at": Z(-2), **k}
rows = lambda *e: [(x, {"i": x["id"], "t": "T%d" % x["id"]}) for x in e]
ids = lambda m: [r["i"] for r in m["rows"]]
A = {1, 2, 3, 4, 5, 6}
check("a story that did not pass the publication gate is left out", ids(F.feed_model(rows(ev(1), ev(9)), {}, A, set(), NOW)) == [1])
check("a held story is left out, also with a pin and a boost", ids(F.feed_model(rows(ev(1), ev(2)), {}, A, {2}, NOW, {"pins": [{"id": 2, "kind": "breaking", "at": Z(-1), "until": Z(1)}], "boosts": [{"id": 2, "v": .1}]})) == [1])
check("nobody allowed means nobody shown", ids(F.feed_model(rows(ev(1), ev(2)), {}, set(), set(), NOW)) == [])
check("no publication time, a future time or an old report: left out", ids(F.feed_model(rows(ev(1, published_at=None), ev(2, live_at=Z(1)), ev(3, published_at=Z(-120)), ev(4)), {}, A, set(), NOW)) == [4])
check("every row says in words that it is live", all(r["z"]["st"] == "live" for r in F.feed_model(rows(ev(1), ev(2)), {}, A, set(), NOW)["rows"]))
check("a story comes once", ids(F.feed_model(rows(ev(1), ev(1)), {}, A, set(), NOW)) == [1])
m = F.feed_model(rows(ev(1), ev(2)), {1: 10, 2: 9}, A, set(), NOW, {"pins": [], "boosts": [{"id": 2, "v": 5}]})["rows"]
check("a boost adds at most 0.1", max(r["z"]["im"] for r in m if r["i"] == 2) == round(.92 * .9 + .1, 3), m)
check("a pin moves a story in front; a held or unknown one does not", [e["id"] for e in F.pinned_order([{"id": i} for i in (1, 2, 3)], {"pins": [{"id": 3}, {"id": 2}, {"id": 8}]}, {1, 3}, {2})] == [3, 1, 2])
run = subprocess.run(["node", "-e", "const F=require('fs').readFileSync('static/ui/feed.js','utf8');const Feed=new Function(F+';return Feed')();process.stdout.write(typeof Feed.prototype.arrive==='function'?'y':'n')"], cwd=ROOT, capture_output=True, text=True)
check("the browser's rules load by themselves", run.stdout == "y", run.stderr[-300:])

print("pins end by themselves")
pin = lambda **k: {"id": 1, "kind": "national", "by": "Editor", "at": Z(-1), "until": Z(2), **k}


def refused(**k):
    try:
        F.check_pin(pin(**k))
        return False
    except ValueError:
        return True


check("a good one", not refused())
for w, k in (("no end", dict(until=None)), ("no name", dict(by=" ")), ("unknown kind", dict(kind="sponsor")), ("paid", dict(paid=True)), ("ends before it begins", dict(until=Z(-3)))):
    check("refused: " + w, refused(**k))
for kind, h in (("breaking", 2), ("national", 6), ("international", 6), ("advisory", 12), ("exceptional", 24)):
    check("%s: %d hours at most" % (kind, h), not refused(kind=kind, at=Z(0), until=Z(h)) and refused(kind=kind, at=Z(0), until=Z(h + .1)))
with tempfile.TemporaryDirectory() as t:
    f = Path(t) / "p.json"
    f.write_text(json.dumps({"pins": [pin(id=1, at=Z(-2)), pin(id=2, at=Z(-.5)), pin(id=3, at=Z(-1)), pin(id=4, until=Z(-.1), at=Z(-2)), pin(id=5, at=Z(1), until=Z(3)), "rubbish", pin(id="6")]}), encoding="utf-8")
    check("two at most, the newest; ended, future and broken ones are ignored", [p["id"] for p in F.load_pins(f, NOW)["pins"]] == [2, 3], F.load_pins(f, NOW))
    f.write_text("{broken", encoding="utf-8")
    check("a broken file pins nothing", F.load_pins(f, NOW) == {"pins": [], "boosts": []} == F.load_pins(None, NOW))
    os.environ["PAKSH_PINS_FILE"] = str(Path(t) / "q.json")
    homepage_pins.main(["pin", "33950", "breaking", "--hours", "1", "--by", "Editor"], NOW)
    check("the command writes what the site reads", [p["id"] for p in F.load_pins(Path(t) / "q.json", NOW + timedelta(minutes=30))["pins"]] == [33950])
    check("and it is gone an hour later", not F.load_pins(Path(t) / "q.json", NOW + timedelta(minutes=61))["pins"])
    del os.environ["PAKSH_PINS_FILE"]

print("what a note says against the count")
for t, n, want in (("The sole rated outlet reporting this story on the left", 4, True), ("The sole rated outlet on the left", 1, False), ("Both centrist outlets highlight the cost", 2, False), ("Both centrist outlets highlight the cost", 5, True),
                   ("Two outlets report a delay", 5, False), ("Three outlets report a delay", 2, True), ("Notes the two ministers' statement", 1, False), ("इस कहानी पर बाईं ओर से रिपोर्ट करने वाला एकमात्र रेटेड आउटलेट", 3, True), ("दोनों प्रकाशन", 2, False), ("No left-leaning outlets covered it", 2, True), ("Anything at all", 0, True)):
    check("%s, %d publications: %s" % (t[:44], n, "hidden" if want else "kept"), F.contradicts(t, n) is want)
for t, n, want in (("हांगकांग के दो मीडिया आउटलेट्स को भेजे गए सफेद पाउडर वाले संदिग्ध पत्रों की रिपोर्ट करता है।", 1, False), ("दो मीडिया आउटलेट्स ने देरी की रिपोर्ट दी", 1, True),
                   ("महाराष्ट्र एफडीए ने 4 डोमिनोज आउटलेट्स के लाइसेंस निलंबित किए", 3, False), ("Completes all 14 portal beams over the railway", 1, False), ("Three portals report a delay", 1, True),
                   ("No outlet framed the row as a security concern", 2, False), ("No outlet reported this.", 2, True), ("One outlet reports a delay", 1, False), ("दोनों मध्यमार्गी आउटलेट्स ने जोर दिया", 3, True),
                   ("अंग्रेजी और हिंदी दोनों के सेंट्रिस्ट आउटलेट रिपोर्ट कर रहे हैं", 7, False)):
    check("%s, %d publications: %s" % (t[:44], n, "hidden" if want else "kept"), F.contradicts(t, n) is want)
pair = {"lean_counts": {"center": 3}, "framing": {"center": ["Both outlets lead with the cost", "One adds a date"]}, "framing_hi": {"center": ["कवरेज में लागत आगे है", "एक में तारीख भी है"]}}
F.story_notes(pair)
check("one of two notes hidden: the same one in both languages", pair["framing"]["center"] == ["One adds a date"] and pair["framing_hi"]["center"] == ["एक में तारीख भी है"], pair)
same = {"lean_counts": {"left": 1, "center": 1, "right": 0}, "framing": {"left": ["A"], "center": ["Sent to two Hong Kong media outlets"]}, "framing_hi": {"left": ["क"], "center": ["हांगकांग के दो मीडिया आउटलेट्स को भेजे गए पत्र"]}}
check("story 28839: both languages keep their comparison", F.story_notes(same) == 0 and same["framing_hi"]["center"] and "notes_held" not in same, same)
full = {"lean_counts": {"left": 2, "center": 1}, "framing": {"left": ["The sole outlet says so"], "center": ["A"]}, "framing_hi": {"left": ["ठीक"], "center": ["क"]}}
h = F.story_notes(full)
check("a wrong note goes in both languages, the rest stays, the counts stay", h and not full["framing"]["left"] and not full["framing_hi"]["left"] and full["framing"]["center"] == ["A"] and full["lean_counts"] == {"left": 2, "center": 1} and full["notes_held"] == 1, full)
H = "2026 में गर्मी ने तोड़े सारे रिकॉर्ड , जनवरी में बारिश का अलर्ट"
check("the words of a web address are taken off a Hindi headline", F.clean_headline(H + " - imd weather report 2026 breaks 125 year heat record") == H.replace(" ,", ","))
check("and the space before a comma", F.clean_headline("2026 Breaks Record , Becomes India Warmest Year") == "2026 Breaks Record, Becomes India Warmest Year")
for t in (H, "Trump on Iran - what we know so far about the strikes", H + " - Dainik Jagran", "क - a b c d e f", None, ""):
    check("left alone: %s" % str(t)[:40], F.clean_headline(t) == (t and t.replace(" ,", ",")))

print("new and updated")
o = {"id": 1, "title": "Court hears plea on dams", "summary": "S 10", "lean_counts": {"left": 1, "center": 1, "right": 1}, "total_sources": 4, "live_at": Z(-20), "rev": 0}
check("a later time alone changes nothing", F.next_rev(o, {**o, "created_at": Z(0)}, Z(0)) == (0, ""))
check("one more report changes nothing", F.next_rev(o, {**o, "total_sources": 5}, Z(0)) == (0, ""))
check("a new number in the headline does", F.next_rev(o, {**o, "title": "Court hears plea on 4 dams"}, Z(0)) == (1, Z(0)))
e = [{**o, "created_at": Z(0), "first_report_at": Z(-30)}, {"id": 2, "title": "N", "created_at": Z(0), "first_report_at": Z(-90)}, {"id": 3, "title": "M", "created_at": Z(0), "first_report_at": Z(-1)}]
F.carry(e, [o], NOW, {})
check("a story analysed again keeps the time it first went live", e[0]["live_at"] == Z(-20), e[0])
check("a story that comes back after days is not called new; a fresh one is", e[1]["live_at"] == Z(-90) and e[2]["live_at"] == Z(0), e[1:])

print("one very large story does not empty the homepage")
_big = [30.0] + [9 - i * .12 for i in range(60)]
_f = F.scale(_big)
check("the order stays exactly production's", [_f(x) for x in _big] == sorted((_f(x) for x in _big), reverse=True) and len({round(_f(x), 6) for x in _big}) == len(_big))
check("the largest keeps .92 and at least 20 stories stay above the lowest mark", round(_f(30.0), 3) == .92 and sum(_f(x) >= .34 for x in _big) >= 20)
_usual = [10 - i * .2 for i in range(40)]
check("on a usual day nothing changes", all(abs(F.scale(_usual)(x) - .92 * x / 10) < 1e-9 for x in _usual))
check("few stories, no stories and a missing score", F.scale([5, 1])(1) == .92 / 5 and F.scale([])(None) == 0 and F.scale([0, None])(0) == 0)
import export_static as _X
check("the Instagram page has a web address, with and without confirmed posts", ("instagram" in _X.HUB_PAGES + _X.PRIVATE_PAGES) == _X.FEATURES["instagram"])
print("switches")
with tempfile.TemporaryDirectory() as t:
    def sw(d):
        f = Path(t) / "f.json"
        f.write_text(json.dumps(d) if d is not None else "{", encoding="utf-8")
        return F.features(f)
    check("a broken file: everything off, and the accounts stay away", not any(v for k, v in sw(None).items() if k != "accounts_retired") and sw(None)["accounts_retired"])
    check("\"true\" in quotes is not on", not sw({"rotation": "true"})["rotation"])
    U = "https://abcdefgh.supabase.co/functions/v1/count"
    check("counting needs an address that is ours", not sw({"analytics": True})["analytics"] and not sw({"analytics": True, "count_url": "https://evil.example/count"})["analytics"] and sw({"analytics": True, "count_url": U})["analytics"])
    check("the experiment needs counting and a last day", not sw({"experiment": True, "experiment_ends": "2027-03-01"})["experiment"] and not sw({"analytics": True, "count_url": U, "experiment": True})["experiment"] and sw({"analytics": True, "count_url": U, "experiment": True, "experiment_ends": "2027-03-01"})["experiment"])
f = F.features(ROOT / "features.json")
check("as delivered: no counting, no experiment", not f["analytics"] and not f["experiment"] and "count_url" not in f, f)

print("browser helpers")
JS = """const fs=require('fs');const K=new Function(fs.readFileSync('static/ui/kit.js','utf8')+';return{platform,Invite,Places,parseQ,isLate,groupOf,GAP_MIN}')();
const R=[],c=(n,x,g)=>R.push([n,!!x,g===undefined?'':g]);const box=()=>{const m=new Map();return{getItem:k=>m.has(k)?m.get(k):null,setItem:(k,v)=>m.set(k,String(v)),removeItem:k=>m.delete(k)}};
for(const[q,w]of[['33683',33683],['#33683',33683],['story 33683',33683],['खबर ३३६८३',33683],['https://paksh.news/story/33683?utm_source=x',33683],['www.paksh.news/story/033683/',33683]]){const p=K.parseQ(q);c('finds '+q,p.kind==='id'&&p.id===w,p)}
for(const q of['https://evil.example/story/33683','paksh.news/about'])c('not a story: '+q,K.parseQ(q).kind==='badurl');for(const[q,w]of[['5',5],['#8',8],['story 16',16],['३३',33],['https://paksh.news/story/16',16]]){const p=K.parseQ(q);c('an early story by its short number: '+q,p.kind==='id'&&p.id===w,p)}c('a bare number is also looked up as a word',K.parseQ('12').words===true&&K.parseQ('#12').words===false);for(const q of ['budget 2027','10 years','0','G20'])c('words: '+q,K.parseQ(q).kind==='words');
let t=1e12;const s=box(),I=new K.Invite({store:s,now:()=>t});const ok={invite:true};for(let i=0;i<40;i++){t+=1000;I.second(true)}c('time without a touch does not count',I.secs===0);I.act();for(let i=0;i<40;i++){t+=1000;if(i%10===9)I.act();I.second(i<5?false:true)}c('hidden seconds do not count',I.secs===35,I.secs);
I.act();c('ready after 30 s, a touch and a pause',I.ready({plat:ok})&&!I.ready({plat:ok,still:1})&&!I.ready({plat:ok,free:false}));t+=21e3;c('not when the last touch was over 20 s ago',!I.ready({plat:ok}));I.act();I.no();c('14 days quiet after a no',!I.allowed);t+=13.9*864e5;c('still quiet on day 13',!I.allowed);t+=.2*864e5;c('allowed on day 14',I.allowed);I.no();t+=900*864e5;c('never again after the second no',!I.allowed&&!new K.Invite({store:s,now:()=>t}).allowed);I.reset();c('until it is reset',I.allowed);c('nothing is asked when it could not be remembered',!new K.Invite({store:null}).allowed);
c('inside Instagram nothing is offered',!K.platform({ua:'Mozilla/5.0 (iPhone) Instagram 300'}).invite);c('installed: nothing',!K.platform({ua:'Chrome/140',installed:true,prompt:true}).invite&&!K.platform({ua:'Chrome/140',standalone:true}).invite);
const P=new K.Places({store:box()});P.set(5,3,9,1);c('the paragraph is kept',P.get(5,9)===3&&P.get(5,3)===0);P.set(5,8,9,2);c('and forgotten at the end',P.get(5,9)===0);
c('an edition is late after nine hours',!K.isLate(1e12,1e12+8.9*36e5)&&K.isLate(1e12,1e12+9.1*36e5));
c('nobody is in a group while it is off or without permission',K.groupOf({store:box()})===null&&K.groupOf({on:true,store:box()})===null&&K.groupOf({on:true,consent:true,store:box(),ends:1,now:2})===null);let n=0;for(let i=0;i<20000;i++)if(K.groupOf({on:true,consent:true,store:box()})==='stable')n++;c('one in ten is in the stable group',Math.abs(n/20000-.1)<.01,n/20000);const g=box(),a=K.groupOf({on:true,consent:true,store:g});c('and stays in it',[...Array(50)].every(()=>K.groupOf({on:true,consent:true,store:g})===a));
console.log(JSON.stringify(R))"""
r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
if r.returncode:
    check("the helpers run", False, r.stderr[-600:])
else:
    for n, ok, g in json.loads(r.stdout):
        check(n, ok, g)

print("=" * 60)
print("FAILED: %d" % len(bad) if bad else "ALL ASSERTIONS PASSED")
raise SystemExit(bool(bad))
