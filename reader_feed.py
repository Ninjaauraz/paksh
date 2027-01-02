"""What the pages need to know beyond the stories themselves (UX-005). Nothing here writes to the database.

  features()        the on/off switches in features.json
  story_notes()     hides a comparison note that contradicts the number of publications. The count is never changed
  next_rev()        has a story changed enough to tell a reader who already read it
  load_pins()       the editor's pins and boosts for the homepage: at most two, every one with an end
  feed_model()      /data/ui/feed.json, the short list a returning reader's browser chooses the homepage from
"""
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SWITCHES = ("accounts_retired", "install_invitation", "freshness", "rotation", "instagram", "analytics", "experiment")


def features(path=None):
    """A missing file, a missing name or anything that is not exactly true means off. accounts_retired is the exception:
    the accounts come back only when somebody writes false."""
    f = Path(path or os.environ.get("PAKSH_FEATURES") or ROOT / "features.json")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    out = {k: d.get(k) is True for k in SWITCHES}
    out["accounts_retired"] = d.get("accounts_retired") is not False
    # where the counts go: this site's own address, or the collector online. Without a usable address nothing is counted
    u = d.get("count_url")
    if out["analytics"] and isinstance(u, str) and re.fullmatch(r"/[a-z/]+|https://[a-z0-9]+\.supabase\.co/functions/v1/count", u):
        out["count_url"] = u
    else:
        out["analytics"] = False
    if out["experiment"] and re.fullmatch(r"\d{4}-\d\d-\d\d", str(d.get("experiment_ends"))):
        out["exp_ends"] = int(datetime.fromisoformat(d["experiment_ends"] + "T23:59:59+05:30").timestamp() * 1000)
    else:
        out["experiment"] = False           # never without a last day
    if not out["analytics"]:
        out["experiment"] = False       # an experiment that is not measured would only change the site for nothing
    return out


# ---- comparison notes and counts ----
N = dict(one=1, two=2, both=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10)
NH = {"एक": 1, "दो": 2, "दोनों": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10}
OUTLET = r"(?:outlets?|publications?|newspapers?|sources?|portals?|channels?)"
OUTLET_HI = r"(?:प्रकाशन(?:ों)?|आउटलेट(?:्स)?|स्रोत(?:ों)?|अखबार(?:ों)?|अख़बार(?:ों)?)"
OUTLETS = r"(?:outlets|publications|newspapers|sources|portals|channels)"      # a number above one takes the plural: "all 14 portal beams" counts beams
KIND = r"(?:(?:rated|left|right|centre|center|centrist|leaning|left-leaning|right-leaning|centre-leaning|center-leaning)\s+)*"
SOLE = re.compile(r"(?:sole|only|single|lone)\s+(?:[A-Za-z0-9_-]+\s+){0,2}?" + OUTLET, re.I)
MANY = re.compile(r"(one|two|both|three|four|five|six|seven|eight|nine|ten|[0-9]{1,2})\s+(?:of the\s+)?" + KIND + "(?:" + OUTLETS + r"|(?<=\bone )" + OUTLET + ")", re.I)
# only "no outlet reported it" speaks of the count. "No outlet framed it as a threat" says how they wrote, and may well be right
NONE = re.compile(r"no\s+" + KIND + OUTLET + r"\s+(?:(?:has|have|had)\s+)?(?:covered|reported|carried|published)(?:\s+(?:it|this|the (?:story|event|news)))?(?=\s*(?:[.,;]|$))", re.I)
SOLE_HI = re.compile(r"(?:एकमात्र|इकलौत[ाे]|(?:केवल|सिर्फ|सिर्फ़)\s+एक)\s+(?:\S+\s+){0,2}?" + OUTLET_HI)
# the word between the number and "outlets" must say which kind of outlet it is, as in English: three Domino's outlets are shops. And an
# outlet that something was sent or done TO (...को, ...पर) is part of the news itself, not one of those reporting it (story 28839)
KIND_HI = r"(?:(?:रेटेड|अलग|अन्य|ही|मीडिया|समाचार|लेफ्ट|राइट|सेंटर|सेंट्रिस्ट|वाम\S*|दक्षिण\S*|बाएं|बाएँ|बाईं|दाएं|दाएँ|दाईं|मध्य\S*|केंद्र\S*|केन्द्र\S*|झुकाव|वाले)\s+){0,4}"
MANY_HI = re.compile(r"(एक|दोनों|दो|तीन|चार|पांच|पाँच|छह|सात|आठ|नौ|दस|[0-9]{1,2})\s+" + KIND_HI + OUTLET_HI + r"(?!\s+(?:को|पर)(?:\s|$))")
NONE_HI = re.compile(r"कोई\s+(?:\S+\s+)?(?:प्रकाशन|आउटलेट|स्रोत)\s+नहीं")


def _letter(c):
    return bool(c) and unicodedata.category(c)[0] in "LM"


def _find(rx, t):
    """Whole words only, in any script (\\b does not work after a Hindi vowel sign)."""
    at = 0
    while True:
        m = rx.search(t, at)
        if not m:
            return None
        if not _letter(t[m.start() - 1:m.start()]) and not _letter(t[m.end():m.end() + 1]):
            return m
        at = m.start() + 1


def claim(t):
    """What a note says about HOW MANY publications its side has: ('all', n), ('some', n) or None.
    'The sole outlet' and 'both outlets' speak for the whole side. 'Two outlets report' may mean two of five, so it only
    contradicts a count that is smaller. (The design's own rule hid those as well; that took away correct notes.)"""
    if _find(NONE, t) or _find(NONE_HI, t):
        return "all", 0
    if _find(SOLE, t) and not re.search(r"not the only", t, re.I) or _find(SOLE_HI, t):
        return "all", 1
    m = _find(MANY, t) or _find(MANY_HI, t)
    if not m:
        return None
    w = m[1].lower()
    n = N.get(w) or NH.get(w) or int(w)
    return ("all" if w in ("both", "दोनों") else "some"), n


def contradicts(t, counted, named=None):
    """counted: the arithmetic count (one vote for each owner). named: how many publications are listed under it. A note may mean either."""
    have = {counted, counted if named is None else named}
    if not counted:
        return True                     # a note for a side that has nobody
    c = claim(t)
    if not c:
        return False
    return c[1] not in have if c[0] == "all" else c[1] > max(have)


SIDES = ("left", "center", "right")


# Some Hindi publications hand over a headline with the words of its web address behind it ("... - owaisi offers alliance to
# opposition"). Five or more small Latin words after a dash, behind Hindi text, are taken off where the headline is shown.
_ADDRESS = re.compile(r"^(.*[\u0900-\u097F].*?)\s+[-\u2013|]\s+(?:[a-z0-9]+\s+){4,}[a-z0-9]+\s*$", re.S)


def clean_headline(t):
    m = _ADDRESS.match(t or "")
    if m and len(re.findall(r"[\u0900-\u097F]", m[1])) >= 15:
        t = m[1].strip()
    # one feed writes a space before every comma ("Breaks Record , Becomes"). No word changes
    return re.sub(r"(?<=\S)\s+([,;!?])(?=\s|$)", r"\1", t) if t else t


def story_notes(full):
    """Take contradicting notes out of the story's public copy. Returns how many were hidden. Nothing is rewritten, no count changes."""
    hidden = 0
    en, hi = full.get("framing"), full.get("framing_hi")
    new = {k: dict(f) for k, f in (("framing", en), ("framing_hi", hi)) if isinstance(f, dict)}
    for s in SIDES:
        n = (full.get("lean_counts") or {}).get(s, 0)
        named = len((((full.get("coverage") or {}).get(s) or {}).get("sources")) or []) or n
        notes = {k: list(f.get(s) or []) for k, f in new.items()}
        out = {k: {i for i, t in enumerate(v) if contradicts(str(t), n, named)} for k, v in notes.items()}
        # the same note in the two languages stands at the same place: what is hidden in one is hidden in the other
        if len(notes) == 2 and len(notes["framing"]) == len(notes["framing_hi"]):
            out = dict.fromkeys(out, out["framing"] | out["framing_hi"])
        for k, v in notes.items():
            if out[k]:
                new[k][s] = [t for i, t in enumerate(v) if i not in out[k]]
                if n:
                    hidden += len(out[k])
        # a side that would be empty in one language only would show the other language's text in its place
        if len(notes) == 2 and any(out.values()) and any(notes.values()) and not (new["framing"].get(s) and new["framing_hi"].get(s)):
            hidden += sum(1 for k in new if new[k].get(s)) if n else 0
            new["framing"][s], new["framing_hi"][s] = [], []
    full.update(new)
    if hidden:
        full["notes_held"] = 1
    return hidden


def clean_story(full):
    """Everything that is put right in a story's public copy only. The database keeps what the publications and the writer gave."""
    for s in full.get("sources") or []:
        if s.get("headline"):
            s["headline"] = clean_headline(s["headline"])
    return story_notes(full)


# ---- has a story really changed ----
_WORDS = re.compile(r"[^\W\d_]+", re.U)
_NUMS = re.compile(r"\d[\d,]*(?:\.\d+)?")
_SMALL = set("a an the of in on at to for from by with and or as is are was were after over amid".split())
_words = lambda t: {w for w in _WORDS.findall((t or "").lower()) if w not in _SMALL}
_nums = lambda t: {n.replace(",", "") for n in _NUMS.findall(t or "")}


def reasons(old, new):
    """A later time is never enough. It reads whether a side that had nobody now has somebody, never which side."""
    if not old:
        return []
    out = []
    if (new.get("correction") or {}).get("at") != (old.get("correction") or {}).get("at") and new.get("correction"):
        out.append("correction")
    a, b = _words(old.get("title")), _words(new.get("title"))
    if a and b and len(a & b) / len(a | b) < .5:
        out.append("headline")
    if _nums(old.get("title")) != _nums(new.get("title")):
        out.append("number in the headline")
    elif _nums(old.get("summary")) - _nums(new.get("summary")):
        out.append("number in the summary")
    lo, ln = old.get("lean_counts") or {}, new.get("lean_counts") or {}
    if any(not lo.get(s) and ln.get(s) for s in SIDES):
        out.append("a side that had no coverage now has some")
    p, q = old.get("total_sources") or 0, new.get("total_sources") or 0
    if p and q >= p + 4 and q >= p * 1.5:
        out.append("much wider coverage")
    return out


def next_rev(old, new, now):
    """(number, time of the last real change). 0 and '' for a story that has not changed since it was first published."""
    if not old:
        return (1, new["correction"]["at"]) if new.get("correction") else (0, "")
    r, at = int(old.get("rev") or 0), old.get("rev_at") or ""
    why = reasons(old, new)
    return (r + 1, now) if why else (r, at)


def carry(events, old_rows, now, fixes):
    """Put live_at (when Paksh first published it), rev and rev_at on every event, from the previous edition's own list.
    created_at cannot be used: production renews it when a story is analysed again, and an old story would be called new."""
    old = {r["id"]: r for r in old_rows}
    iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    for e in events:
        if e["id"] in fixes:
            e["correction"] = fixes[e["id"]]
        o = old.get(e["id"])
        first, made = when(e.get("first_report_at")), when(e.get("created_at"))
        if o:
            earliest = min([t for t in (when(o.get("live_at")), ) if t] or [t for t in (first, made) if t] or [now])
        else:       # not in the last edition: new, unless its reports are old (a story that was away and came back)
            earliest = now if old and first and now - first < timedelta(hours=36) else min([t for t in (first, made) if t] or [now])
        e["live_at"] = earliest.strftime("%Y-%m-%dT%H:%M:%SZ")
        e["rev"], e["rev_at"] = next_rev(o, e, iso)


def corrections(path=None):
    """corrections_public.json: what readers are told after an editor corrected a story. {"33950": {"at": "...Z", "en": "...", "hi": "..."}}"""
    try:
        d = json.loads(Path(path or ROOT / "corrections_public.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ok = lambda c: isinstance(c, dict) and when(c.get("at")) and all(isinstance(c.get(k), str) and c[k].strip() for k in ("en", "hi"))
    return {int(i): {k: c[k] for k in ("at", "en", "hi")} for i, c in (d.get("stories") or {}).items() if str(i).isdigit() and ok(c)}


# ---- pins and boosts ----
PIN_HOURS = {"breaking": 2, "national": 6, "international": 6, "advisory": 12, "exceptional": 24}
PINS, BOOST = 2, .1


def when(t):
    """A UTC time. Production writes UTC without saying so."""
    try:
        d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def check_pin(p):
    """Refuses a pin or boost without an end, without a name, of an unknown kind, paid for, or longer than its kind allows."""
    if p.get("kind") not in PIN_HOURS:
        raise ValueError("choose a kind: " + ", ".join(PIN_HOURS))
    if not str(p.get("by") or "").strip():
        raise ValueError("record who set it")
    if p.get("paid"):
        raise ValueError("a place on the homepage cannot be paid for")
    a, b = when(p.get("at")), when(p.get("until"))
    if not a or not b:
        raise ValueError("a start and an end are needed")
    if not timedelta(0) < b - a <= timedelta(hours=PIN_HOURS[p["kind"]]):
        raise ValueError("%s ends within %d hours" % (p["kind"], PIN_HOURS[p["kind"]]))
    return p


def load_pins(path, now):
    """{"pins": [...], "boosts": [...]} that are valid at this moment; the newest pin first, at most two."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"pins": [], "boosts": []}
    out = {}
    for k in ("pins", "boosts"):
        good = []
        for p in d.get(k) or []:
            try:
                check_pin(p)
                if when(p["at"]) <= now < when(p["until"]) and isinstance(p["id"], int):
                    good.append(p)
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
        out[k] = sorted(good, key=lambda p: p["at"], reverse=True)
    out["pins"] = out["pins"][:PINS]
    return out


# ---- the short list ----
KEEP_H, LIMIT = 96, 60
_min = lambda t: int(t.timestamp() // 60)


def scale(scores):
    """Production's score as a number from 0 to .92. The order never changes.

    Usually it is simply the share of the strongest story's score. When one very large story stands far above everything else, that
    share would push nearly every other story below the homepage's lowest mark (.34 in feed.js) and nothing could take turns any more.
    So the 20th story never gets less than .42; what lies above and below it is spread evenly."""
    s = sorted((x for x in scores if x and x > 0), reverse=True)
    top, mid = (s[0], s[19]) if len(s) >= 20 else (s[0] if s else 1, 0)
    if not mid or mid >= top or .92 * mid / top >= .42:
        return lambda x: .92 * max(0, x or 0) / top
    return lambda x: .42 * max(0, x or 0) / mid if (x or 0) <= mid else .42 + .5 * (x - mid) / (top - mid)


def feed_model(rows, scores, allowed, held, now, pins=None, skip_lines=(), gap_ids=(), made="", limit=LIMIT):
    """rows: [(event, row as drawn)] in the site's own order. scores: {id: production's homepage score}.

    allowed: ids that passed the exporter's own publication gate in this very run. A story that is not in it, or that is held,
    or whose state nobody can vouch for, is left out without a trace: nothing is ever assumed to be live."""
    pins = pins or {"pins": [], "boosts": []}
    boost = {p["id"]: min(BOOST, max(0, float(p.get("v") or 0))) for p in pins["boosts"]}
    pin = {p["id"]: (i + 1, p) for i, p in enumerate(pins["pins"])}
    young = {e.get("id") for e, _ in rows if when(e.get("published_at")) and now - when(e["published_at"]) <= timedelta(hours=48)}
    share = scale([s for i, s in scores.items() if i in young and i in allowed and i not in held])
    out, seen = [], set()
    for e, r in rows:
        i = e.get("id")
        a, c = when(e.get("published_at")), when(e.get("live_at") or e.get("created_at"))
        if i in seen or i not in allowed or i in held or e.get("held") or not a or not c or c > now:
            continue
        if e.get("storyline_id") and e["storyline_id"] in skip_lines:
            continue
        if now - a > timedelta(hours=KEEP_H):
            continue
        # production's own score, as a share of the strongest story's. Nothing about the reader, and no second ranking
        im = min(1, round(min(.92, share(scores.get(i))) + boost.get(i, 0), 3))
        z = {"st": "live", "im": im, "a": _min(min(a, now)), "c": _min(c)}
        if e.get("region") == "World":
            z["wd"] = 1
        if e.get("storyline_id"):
            z["ln"] = e["storyline_id"]
        if i in pin:
            n, p = pin[i]
            z["pin"] = {"n": n, "kind": p["kind"], "at": _min(when(p["at"])), "until": _min(when(p["until"]))}
        out.append(dict(r, z=z))
        seen.add(i)
    out.sort(key=lambda r: (r["z"].get("pin", {}).get("n", 9), -r["z"]["im"]))
    keep = out[:limit]
    for side in (0, 2):
        have = sum(r.get("g") == side for r in keep)
        keep += [r for r in out[limit:] if r.get("g") == side][:max(0, 3 - have)]
    return {"v": 1, "b": made, "rows": keep}


def pinned_order(order, pins, allowed, held):
    """The editor's pins in front, everything else as it was. A hold, or a story that did not pass the gate, outranks a pin."""
    by = {e["id"]: e for e in order}
    first = [by[p["id"]] for p in pins["pins"] if p["id"] in by and p["id"] in allowed and p["id"] not in held]
    ids = {e["id"] for e in first}
    return first + [e for e in order if e["id"] not in ids]
