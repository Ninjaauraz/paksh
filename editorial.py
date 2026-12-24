#!/usr/bin/env python3
"""
editorial.py - hold a story back from the public site, release it, and list stories that deserve a second look.

    py editorial.py list                          # stories currently held
    py editorial.py hold 30931 "reason"           # leave a story out of every future export
    py editorial.py release 30931 "who checked"   # put it back
    py editorial.py review [--days 7] [--json f]  # recent stories an editor should read first

A hold is a line in editorial_holds.json, which is committed with the code, so every hold and release has a date and a
history. The database is never changed. A held story is left out by database._is_publishable(), the one gate that every
public list, page, feed, sitemap and share card already passes through.

Hold reasons are kept short and must not repeat the allegation: this file is in the repository.
A hold also stores fingerprints of the story's report links, so the same story is still held if the pipeline
later rebuilds it under a new number.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HOLDS_FILE = Path(os.environ.get("PAKSH_HOLDS_FILE") or Path(__file__).parent / "editorial_holds.json")
REBUILT_SHARE = 0.5      # a story is the held one under a new number when at least half of its reports are the held ones
REBUILT_MIN = 3


# ------------------------------------------------------------------ holds
def fingerprint(url):
    return hashlib.sha1((url or "").strip().encode("utf-8")).hexdigest()[:12]


def load(path=None):
    """{"holds": [...], "released": [...]}. A missing file means no holds. A damaged file raises: publishing without
    knowing what is held would be worse than not publishing."""
    p = Path(path or HOLDS_FILE)
    if not p.exists():
        return {"holds": [], "released": []}
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data.get("holds"), list) or any(not isinstance(h.get("id"), int) for h in data["holds"]):
        raise ValueError("%s is damaged: every hold needs a numeric id. Nothing should be published until it is fixed." % p)
    return data


def held_by(event_id, urls, holds):
    """The hold that applies to this story, or None."""
    marks = None
    for h in holds:
        if h["id"] == event_id:
            return h
        prints = set(h.get("reports") or ())
        if prints:
            if marks is None:
                marks = {fingerprint(u) for u in urls if u}
            same = len(marks & prints)
            if same >= REBUILT_MIN and same / len(marks) >= REBUILT_SHARE:
                return h
    return None


def _save(data, path=None):
    p = Path(path or HOLDS_FILE)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def hold(event_id, reason, urls=(), by="owner", path=None):
    data = load(path)
    if any(h["id"] == event_id for h in data["holds"]):
        return False
    data["holds"].append({"id": event_id, "since": datetime.date.today().isoformat(), "by": by, "reason": reason,
                          "reports": sorted({fingerprint(u) for u in urls if u})})
    _save(data, path)
    return True


def release(event_id, note, path=None):
    data = load(path)
    keep = [h for h in data["holds"] if h["id"] != event_id]
    if len(keep) == len(data["holds"]):
        return False
    old = next(h for h in data["holds"] if h["id"] == event_id)
    data["holds"] = keep
    data.setdefault("released", []).append({"id": event_id, "held_since": old.get("since"),
                                            "released": datetime.date.today().isoformat(), "note": note})
    _save(data, path)
    return True


# ------------------------------------------------------------------ review flags
# Word rules, not AI. They never hide anything: they tell an editor where to look, and two of them add a neutral
# line on the story page. Broad on purpose, because a missed case costs more than an extra look.
_CRIME = re.compile(r"\b(murder\w*|rap(?:e|ed|ist)|sexual(?:ly)? (?:assault|abuse|harass)\w*|molest\w*|kidnap\w*|traffick\w*|"
                    r"brib\w*|fraud\w*|launder\w*|embezzl\w*|espionage|spy(?:ing)?|spies|terror(?:ist|ism)?|extort\w*|"
                    r"scam|corruption|abuse[ds]?|arrest(?:ed|s)?|charg(?:ed|es) with|accused)\b", re.I)
_PERSONAL = re.compile(r"\b(affairs?(?= (?:with|by|allegation|claim|scandal))|extramarital|(?:sexual|personal|professional) misconduct|mistress|infidelity|"
                       r"honeytrap\w*|sex(?:ual)? (?:scandal|tape)|intimate (?:photo|video|image)s?)\b", re.I)
_PRIVATE = re.compile(r"\b(suicide|suicid\w+|self-harm|HIV|abortion|mental health|psychiatric|medical records?|"
                      r"sexual orientation|home address|leaked (?:chats?|photos?|video))\b", re.I)
_MINOR = re.compile(r"\b(minor(?: girl| boy)s?|schoolgirls?|schoolboys?|POCSO|toddler|infant|child(?:ren)? (?:abuse|victim)|"
                    r"(?:[1-9]|1[0-7])[- ]year[- ]old (?:girl|boy|student|child))\b", re.I)
_ALLEGED = re.compile(r"\b(alleg\w*|accus\w*|suspect\w*|claim\w*|reportedly|charged|according to|denie[ds]|denial)\b", re.I)
_ACCUSES = re.compile(r"\b(alleg\w*|accus\w*|suspect(?:ed|s)?)\b", re.I)
_NAMED = re.compile(r"\b[A-Z][a-z]+ (?:[A-Z]\.? )?[A-Z][a-z]+\b")
_NUM = r"(\d{1,3}(?:,\d{3})+|\d{1,6}|one|two|three|four|five|six|seven|eight|nine|ten)"
_TOLL = [re.compile(r"\b(?:kill(?:s|ed|ing)?|claims?|leaves?)(?: at least| over| more than| nearly)? " + _NUM + r"(?= (?:dead|people|lives|others|soldiers|workers|,|in|as|after|at|on|and)\b|$|[,.])", re.I),
         re.compile(r"\b" + _NUM + r"(?: people| workers| soldiers| persons| passengers| children| tourists| others)?(?: (?:are|were|have been))? (?:killed|dead|die[ds]?)\b", re.I),
         re.compile(r"\bdeath toll (?:rises?|climbs?|reaches|jumps?|at|now|hits)(?: to| past| at)? " + _NUM + r"\b", re.I)]
_WORDS = {w: i + 1 for i, w in enumerate("one two three four five six seven eight nine ten".split())}
SERIOUS = ("allegation_unattributed", "minor", "personal_allegation")


def tolls(headlines):
    """Every number of deaths stated in the headlines, smallest first."""
    out = set()
    for h in headlines:
        for rx in _TOLL:
            for m in rx.finditer(h or ""):
                w = m.group(1).lower().replace(",", "")
                out.add(_WORDS.get(w) or int(w))
    return sorted(out)


def flags(title, summary, headlines=()):
    """Which review rules a story meets. Pure function of its text."""
    text = "%s. %s" % (title or "", summary or "")
    heads = " | ".join(h or "" for h in headlines)
    out = []
    crime, personal, named = _CRIME.search(text), _PERSONAL.search(text), _NAMED.search(summary or "")
    if crime and named:
        out.append("crime_allegation")
    if personal and named:
        out.append("personal_allegation")
    if (crime or personal) and named and _ALLEGED.search(heads) and not _ALLEGED.search(text):
        out.append("allegation_unattributed")        # the reports hedge, the summary does not
    if _MINOR.search(text) and (crime or personal or _PRIVATE.search(text)):
        out.append("minor")
    if _PRIVATE.search(text) and named:
        out.append("sensitive_personal")
    t = tolls(headlines)
    if len(t) > 1:
        out.append("casualty_figures_differ")
    return out


def reader_notes(found, text=""):
    """The flags a reader is told about. The rest are for editors only. A conviction or a plain arrest report is not
    an allegation, so the text itself must speak of one."""
    out = []
    if ("crime_allegation" in found or "personal_allegation" in found) and _ACCUSES.search(text):
        out.append("allegations")
    if "casualty_figures_differ" in found:
        out.append("casualties")
    return out


# ------------------------------------------------------------------ command line
def main(argv=None):
    ap = argparse.ArgumentParser(description="Hold, release and review stories.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for c in ("hold", "release"):
        p = sub.add_parser(c)
        p.add_argument("id", type=int)
        p.add_argument("note")
    p = sub.add_parser("review")
    p.add_argument("--days", type=int, default=7, help="how far back from the newest story")
    p.add_argument("--json")
    a = ap.parse_args(argv)

    if a.cmd == "list":
        d = load()
        for h in d["holds"]:
            print("HELD  %-6d since %s by %s: %s" % (h["id"], h.get("since"), h.get("by"), h.get("reason")))
        print("%d held, %d released earlier." % (len(d["holds"]), len(d.get("released") or [])))
        return 0
    if a.cmd == "release":
        ok = release(a.id, a.note)
        print("Released. It returns to the site at the next export." if ok else "Story %d is not held." % a.id)
        return 0 if ok else 1

    import database
    if a.cmd == "hold":
        ev = database.get_event(a.id)
        if not ev:
            print("There is no story %d." % a.id)
            return 1
        ok = hold(a.id, a.note, [s.get("url") for s in ev.get("sources") or []])
        print("Held. It leaves the site at the next export; the live site changes only when that export is published."
              if ok else "Story %d is already held." % a.id)
        return 0

    ev = database.get_all_events()
    newest = max((e["created_at"] for e in ev), default="")
    if newest:
        cut = (datetime.datetime.fromisoformat(newest) - datetime.timedelta(days=a.days)).isoformat()
        ev = [e for e in ev if e["created_at"] >= cut]
    full = database.get_events_by_ids([e["id"] for e in ev])
    rows = []
    for e in ev:
        f = flags(e["title"], e["summary"], [s.get("headline") for s in (full.get(e["id"]) or {}).get("sources") or []])
        if f:
            rows.append({"id": e["id"], "title": e["title"], "flags": f})
    rows.sort(key=lambda r: (-sum(x in SERIOUS for x in r["flags"]), -r["id"]))
    if a.json:
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("%d of %d stories from the last %d days of coverage meet at least one rule." % (len(rows), len(ev), a.days))
    for r in rows[:60]:
        print("%-6d %-70s %s" % (r["id"], r["title"][:70], ", ".join(r["flags"])))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
