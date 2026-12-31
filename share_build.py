"""Share cards for the site build: link previews, downloads and page cards (design approved by the owner, 1 January 2027).

export_static.py calls this. share_cards/ draws; this file decides what is drawn, from what, and which files stay:
  * a card's name holds a fingerprint of everything on it, so an unchanged story is never drawn twice;
  * finished cards are taken over from the site that is being replaced (hard links: no second copy on the disk);
  * a story that is not on the site has no card file, whatever the reason, and nothing here says why;
  * drawing runs in its own process with a time limit. If it fails, the previous cards stay and the update goes on;
  * a photograph that is taken out of story_visuals.json (or gets "block": 1) takes its cards with it;
  * a photograph comes only from story_visuals.json. A publication's own picture never reaches a card.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import reader_ui
from sources import owner_by_source

ROOT = Path(__file__).resolve().parent
OWNERS = owner_by_source()
HERE = ROOT / "share_cards"
DESIGN = "v3"                # the one setting to go back: "v2" brings the old cards and the old share list with the next export
CACHE = ".share_cards.json"  # beside _site, never inside it
KEEP_DAYS = 14               # a card that was replaced stays this long at its old address
TIME_LIMIT = 900
SIDES = (("left", "L"), ("center", "C"), ("right", "R"))
TOPIC_HI = {"Politics": "राजनीति", "Economy": "अर्थव्यवस्था", "International": "अंतरराष्ट्रीय", "Sports": "खेल", "Crime & Law": "अपराध व कानून",
            "Science & Tech": "विज्ञान व तकनीक", "Health": "स्वास्थ्य", "Entertainment": "मनोरंजन", "Environment": "पर्यावरण", "Society": "समाज", "General": "सामान्य"}

# The quiet card: deaths, war, accidents, abuse. Wider than reader_ui.sensitive(), which only picks a tile's colour. When in doubt, quiet.
_QUIET = re.compile(
    r"\b(?:shoot(?:ing|ings|out)|shot (?:dead|in|at|by|outside|inside|near)|gun(?:man|men|fire|shots?)|drown\w*|deadly|fatal\w*|kill\w*|dead|dies|died|dying|deaths?|murder\w*|homicide|manslaughter"
    r"|pass(?:es|ed) away|funeral|mourn\w*|condol\w*|obituary|bodies|body found|remains found|stab(?:s|bed|bing)\w*|behead\w*|hanged|execut(?:ed|ions?)"
    r"|assault\w*|harass\w*|groping|groped|traffick\w*|tortur\w*|kidnap\w*|missing (?:girl|boy|child|children|woman|man|teen\w*|student)|minors?|paedophil\w*|pedophil\w*|pocso"
    r"|violen(?:ce|t)|communal|mob|vandal\w*|arson\w*|bomb\w*|blasts?|explosions?|explosives?|ied|grenades?|missiles?|air ?strikes?|drone (?:strike|attack)s?|shelling|warplanes?"
    r"|terror\w*|militants?|encounter|troops|casualt\w*|wounded|injur\w*|victims?|survivors?|stampede|crash\w*|collision|collid\w*|derail\w*|collaps\w*|capsiz\w*|sink(?:s|ing)|trapped"
    r"|avalanches?|landslides?|earthquakes?|quake|tsunami|cyclone|hurricane|wildfires?|bushfires?|inferno|blaze|flood\w*|hit-and-run|suicid\w*|self-harm|overdose|famine|starv\w*)\b"
    r"|\b(?:strikes?|struck|attacks?|attacked|raids?|war)\b"
    r"|(?<![\u0900-\u097f])(?:हत्या|मौत|मृत|मारे|मरे|निधन|शव|हमल|गोली|गोलीबारी|धमाक|विस्फोट|बम|युद्ध|जंग|हादस|दुर्घटन|घायल|डूब|आग |भूकंप|बाढ़|भूस्खलन|हिमस्खलन|भगदड़|हिंसा|आतंक|उग्रवाद|मुठभेड़|उत्पीड़न|नाबालिग|मानव तस्करी|यातना|अपहरण|छेड़छाड़|आत्मदाह)", re.I)
_NOT_QUIET = re.compile(r"\bcyber ?-?attacks?\b|\bransomware attacks?\b|\bheart attack risk\b|\bstrikes? (?:a )?(?:deals?|gold|pacts?|agreements?|balance|chords?)\b|\b(?:hunger|bank|doctors'?|workers'?|union|transport|rail|bus) strikes?\b|\bstruck (?:a )?(?:deals?|pacts?)\b"
                        r"|\b(?:trade|price|tariff|bidding|turf|word) wars?\b|\bwar(?: |-)(?:room|chest)\b|\bverbal attacks?\b|\b(?:market|stock|crypto|bitcoin|price)s? crash\w*\b|\bcrash course\b|\bcollaps\w* (?:deal|talks)\b|\bsurvivor (?:contestant|season)\b|साइबर हमल\w*", re.I)
_GAME = re.compile(r"^(?:Sports|Entertainment)$")
_GAME_QUIET = re.compile(r"\b(?:dies|died|death|dead|killed|murder\w*|passes away|passed away|funeral|assault\w*|abuse\w*|harass\w*|stampede|shooting|terror\w*)\b|निधन|मौत|हत्या|उत्पीड़न", re.I)


def _corrections():
    """quiet_stories.txt: a person's word on one story, "33210 quiet" or "33210 normal". It wins over the word lists."""
    try:
        rows = (ROOT / "quiet_stories.txt").read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    return {int(a): b == "quiet" for a, b in (r.split("#")[0].split() for r in rows if len(r.split("#")[0].split()) == 2) if a.isdigit() and b in ("quiet", "normal")}


_SAID = _corrections()


def sens(title, title_hi="", topic="", sid=None):
    """1 = the quiet card. 2 (no headline at all) is only ever set by a person, and nobody has that task yet."""
    if sid is not None and str(sid).isdigit() and int(sid) in _SAID:
        return int(_SAID[int(sid)])
    if reader_ui.sensitive(title, title_hi):
        return 1
    t = "%s | %s" % (title or "", title_hi or "")
    return int(bool(_GAME_QUIET.search(t) if _GAME.match(topic or "") else _QUIET.search(_NOT_QUIET.sub(" ", t))))


_ABBR = re.compile(r"(?:\b(?:[A-Za-z]|Dr|Mr|Mrs|Ms|Prof|St|Sr|Jr|Rs|No|Nos|Lt|Col|Gen|Maj|Capt|Sgt|Gov|Sen|Rep|Justice|Smt|Shri|vs|v|Inc|Ltd|Co|Corp|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec|approx|est|डॉ|श्री|रु)|\b[A-Z]\.[A-Z])\.$")


def first_sentence(text):
    """The first whole sentence, never cut."""
    if isinstance(text, (list, tuple)):
        text = " ".join(str(x) for x in text)
    text = re.sub(r"\s+", " ", text or "").strip()
    for m in re.finditer(r"[.!?।][\"'”’)]*(?= )", text):
        s = text[:m.end()]
        nxt = text[m.end() + 1:m.end() + 2]
        if m.group()[0] == "." and (_ABBR.search(s) or not (nxt.isupper() or nxt in "\"'“‘(" or "\u0900" <= nxt <= "\u097f")):
            continue
        return s
    return text


def photo(visuals, sid):
    """The record a card needs, or None. cards.js checks it again: that check is the only gate."""
    k = visuals.stories.get(sid)
    p = visuals.photos.get(k)
    if not p:
        return None
    raw = visuals.raw.get(k) or {}
    c, base = raw.get("card") or {}, _PHOTOS().get(k) or {}
    o = {"f": k, "type": {"file": "file", "representative": "rep", "event": "event"}.get(raw.get("kind"), ""), "by": p["by"], "lic": p["li"], "page": p.get("src") or "",
         "w": base.get("w") or 0, "fx": c.get("fx", 50), "fy": c.get("fy", 50), "wide": int(c.get("wide") == 1), "calm": int(c.get("calm") == 1), "alt": base.get("alt") or raw.get("caption") or ""}
    if c.get("block"):
        o["block"] = 1
    return o


class NO_PHOTOS:
    stories, photos, raw = {}, {}, {}


def _PHOTOS():
    return json.loads((HERE / "photos.json").read_text(encoding="utf-8"))


def record(full, lang, visuals, qualifies, developing=False):
    """One finished story, exactly as its page shows it -> the record cards.js draws. None if this language has no headline."""
    hi = lang == "hi"
    t = (full.get("title_hi") if hi else full.get("title")) or ""
    if not t.strip():
        return None
    lc, cov, topic = full.get("lean_counts") or {}, full.get("coverage") or {}, full.get("topic") or ""
    l = [int(lc.get(s, 0) or 0) for s, _ in SIDES]
    o = {"id": full["id"], "lang": lang, "t": t.strip(), "n": int(full.get("total_sources") or sum(l)), "l": l,
         "sec": TOPIC_HI.get(topic, topic) if hi else topic, "topic": topic, "sens": sens(full.get("title"), full.get("title_hi"), topic, full.get("id")), "state": "live",
         "ph": photo(visuals, full["id"]), "sum": first_sentence(full.get("summary_hi") if hi else full.get("summary"))}
    if developing:
        o["dev"] = 1
    fr = (full.get("framing_hi") if hi else full.get("framing")) or {}
    v = {k: "|".join(str(p).replace("|", "/").strip() for p in fr.get(s) or [] if str(p).strip()) for s, k in SIDES}
    o["v"] = {k: x for k, x in v.items() if x}
    # one name for one vote: papers of one owner count once, so the names on a card always add up to its number
    o["p"] = {k: list({OWNERS.get(n, n): n for n in reversed((cov.get(s) or {}).get("sources") or [])}.values())[::-1] for s, k in SIDES}
    g = reader_ui.gap_sides(lc, qualifies)[0]
    if g is not None:
        o["gap"] = "LCR"[g]
    if full.get("degraded") or full.get("evidence_status") not in (None, "", "PUBLISHABLE"):
        o["evidence"] = "LIMITED"
    return o


def for_preview(r):
    """Only what the link card shows, so that a new comparison or summary does not make a new file."""
    return {k: r[k] for k in ("id", "lang", "t", "n", "l", "sec", "topic", "sens", "state", "ph", "dev") if k in r}


def comparable(r):
    """A comparison needs notes from every side that has publications, or at least two reports that differ on one side."""
    sides = [k for (_, k), n in zip(SIDES, r["l"]) if n]
    return not r.get("evidence") and bool(sides) and all(r["v"].get(k) for k in sides) and (len(sides) > 1 or "|" in r["v"][sides[0]])


DOWNLOADS = (("sq", False), ("pt", False), ("st", False), ("cmp", True))


def download_jobs(r):
    out = {}
    for f, cmp_ in DOWNLOADS:
        if cmp_ and not comparable(r):
            continue
        s = {k: v for k, v in r.items() if k not in (("sum",) if cmp_ else ("v", "p", "gap", "evidence"))}
        if f == "sq":
            s.pop("sum", None)
        out[f] = {"story": s, "format": "pt" if cmp_ else f, "compare": bool(cmp_)}
    if r["lang"] == "hi":
        out["og"] = {"story": for_preview(r)}
    return out


# ---- pages that are not stories ----
_C = "Compared across publications"
_SECTION_COLOUR = {"india": "ver", "politics-policy": "ink", "economy": "leaf", "finance-markets": "leaf", "defence-security": "ink", "technology": "ind", "india-world": "sky", "world": "sky",
                   "society": "mist", "health": "leaf", "science-space": "ind", "sports": "sun", "culture-entertainment": "ver"}
_TOPIC_COLOUR = {"Politics": "ink", "Economy": "leaf", "International": "sky", "Sports": "sun", "Crime & Law": "ink", "Science & Tech": "ind", "Health": "leaf", "Entertainment": "ver"}


def page_card(view, title="", key="", visuals=None):
    """(card, og:title, og:description, alt) for one page. The card is {"home": ..}, {"place": ..} or {"plain": 1}."""
    P = lambda t, c, s, og=None, **k: ({"place": dict(k=view, t=t, c=c, s=s, lang="en", **k)}, og or t, s, "%s. Paksh." % t.rstrip("."))
    ph = lambda f, fx, fy: dict(_PHOTOS()[f], fx=fx, fy=fy, wide=1, calm=1)
    if view == "nat":
        return P("National news", "ver", "India's news, compared across publications", kind="photo", ph=ph("fog", 60, 30))
    if view == "inl":
        return P("World news", "sky", _C, kind="photo", ph=ph("island", 50, 50))
    if view == "sec":
        return P(title, _SECTION_COLOUR.get(key, "mist"), _C, og="%s news" % title)
    if view == "topic":
        return P(title, _TOPIC_COLOUR.get(key, "mist"), _C, og="%s news" % title)
    if view == "gaps":
        return P("Coverage Gaps", "ink", "What's missing from coverage", kind="gap", max=170)
    if view == "lines":
        return P("Developing stories", "ver", "Followed day by day, in order", kind="steps", max=150)
    if view == "line":
        return ({"place": page_card("lines")[0]["place"]}, title, "Followed day by day, in order", "Developing stories. Paksh.")
    if view == "pubs":
        return P("Publications", "ink", "Who they are and how each is rated", og="Publications on Paksh", kind="names", max=150, names=["Amar Ujala", "Deccan Herald", "India Today", "Jansatta", "Mint", "Scroll.in"])
    if view == "pub":
        return P(title, "mist", "How Paksh rates this publication, and why", og="%s on Paksh" % title)
    if view == "about":
        c, _, _, _ = P("One story. Every side.", "sun", "About Paksh", max=300)
        return c, "About Paksh", "One story. Every side.", "About Paksh."
    if view == "how":
        return P("How Paksh works", "sky", "How coverage is counted, and the limits")[:3] + ("How Paksh works.",)
    if view == "corr":
        return P("Corrections", "mist", "Report an error")
    if view == "contact":
        return P("Contact Paksh", "mist", "")[:3] + ("Contact Paksh.",)
    if view == "err":
        return {"plain": 1}, "Page not found", "", "Paksh."
    if view in ("settings", "saved", "search", "account"):
        return {"plain": 1}, "Paksh", "", "Paksh."
    return {"home": "default"}, HOME[0], HOME[1], HOME[2]


HOME = ("One story, every side", "India's news from many publications, compared in one place.", "Read once. See every side. Paksh.")


def page_jobs(sections, topics, publications):
    """name -> job, for the homepage, the plain card and every page above that has its own."""
    J = {"home": {"home": "default", "lang": "en"}, "plain": {"story": {"id": 0, "t": "", "state": "private", "lang": "en"}}}
    for v in ("nat", "inl", "gaps", "lines", "pubs", "about", "how", "corr", "contact"):
        J["page-" + v] = {"place": page_card(v)[0]["place"], "lang": "en"}
    for v, items in (("sec", sections), ("topic", topics), ("pub", publications)):
        for key, title in items:
            J["page-%s-%s" % (v, _slug(key))] = {"place": page_card(v, title, key)[0]["place"], "lang": "en"}
    return J


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:40] + "-" + hashlib.sha256(str(s).encode()).hexdigest()[:4]


def page_key(view, key=""):
    if view in ("sec", "topic", "pub"):
        return "page-%s-%s" % (view, _slug(key))
    if view == "line":
        return "page-lines"
    c = page_card(view)[0]
    return "plain" if "plain" in c else "home" if "home" in c else "page-" + view


# ---- files ----
def _fingerprint():
    h = hashlib.sha256(b"".join((HERE / f).read_bytes() for f in ("cards.css", "cards.js", "home.js")))
    return h.hexdigest()[:8]


class Build:
    """One export. `old` is the site being replaced, `out` the folder being built."""
    def __init__(self, old, out, published, photos=()):
        self.old, self.dst = Path(old) / "static" / "og" / DESIGN, Path(out) / "static" / "og" / DESIGN
        self.published, self.version = {int(i) for i in published}, _fingerprint()
        self.photos = set(photos)          # photographs that may be on a card today
        self.today = datetime.date.today().isoformat()
        self.cache_file = ROOT / CACHE
        try:
            self.was = json.loads(self.cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.was = {}
        self.now, self.todo, self.why = {}, [], {}
        self.made = self.kept = self.failed = 0
        for d in (self.dst, self.dst / "dl"):
            d.mkdir(parents=True, exist_ok=True)

    def name(self, stem, job):
        return "%s-%s.jpg" % (stem, hashlib.sha256((self.version + json.dumps(job, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()[:12])

    def _take(self, name):
        a, b = self.old / name, self.dst / name
        if b.exists():
            return True
        if not a.is_file() or not a.stat().st_size:
            return False
        return link(a, b)

    def want(self, stem, job, folder=""):
        """Take the finished file over, or put the card on the list to draw."""
        name = folder + self.name(stem, job)
        w = self.was.get(folder + stem) or {}
        if w.get("f") == name and self._take(name):
            self.now[folder + stem] = dict(w, d=self.today)
            self.kept += 1
        else:
            self.todo.append((folder + stem, name, job))

    def draw(self):
        """Draw the list. A card that could not be drawn keeps the story's previous one, if there is one."""
        if not self.todo:
            return
        done = {}
        try:
            with tempfile.TemporaryDirectory(prefix="paksh-cards-") as t:
                f = Path(t) / "jobs.json"
                f.write_text(json.dumps([{"name": n, "job": j} for _, n, j in self.todo], ensure_ascii=False), encoding="utf-8")
                log = Path(t) / "done.jsonl"
                with open(log, "wb") as o:
                    p = subprocess.Popen([sys.executable, str(HERE / "paksh_cards.py"), "--jobs", str(f), str(self.dst)], stdout=o, stderr=subprocess.DEVNULL)
                    try:
                        code = p.wait(TIME_LIMIT)
                        if code:
                            print("  [share] the drawing program stopped with code %s" % code)
                    except subprocess.TimeoutExpired:
                        _kill_tree(p)
                        print("  [share] the drawing program passed its time limit and was stopped")
                for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
                    try:
                        r = json.loads(line)
                        done[r[0]] = r[1]
                    except (ValueError, IndexError):
                        pass
        except Exception as e:
            print("  [share] cards could not be drawn (%s)" % type(e).__name__)
        for stem, name, job in self.todo:
            if done.get(name) and (self.dst / name).is_file():
                self.now[stem] = {"f": name, "t": done[name], "d": self.today, **_photo_of(job)}
                self.made += 1
                continue
            if name in done and done[name] is None and stem.startswith("dl/"):
                continue                                   # "no such download" is an answer, not a fault
            self.failed += 1
            w = self.was.get(stem)
            if w and not stem.startswith("dl/") and w.get("p", "") in self.photos | {""} and self._take(w["f"]):
                self.now[stem] = dict(w, d=self.today)
        for f in self.dst.rglob("*.part"):
            f.unlink(missing_ok=True)
        self.todo = []

    def get(self, stem):
        return self.now.get(stem)

    def finish(self):
        """Replaced cards of stories that are still on the site stay for KEEP_DAYS. Then the record is written, outside the site."""
        used = {v["f"] for v in self.now.values()}
        prev = dict(self.was.get("_old") or {})
        for k, v in self.was.items():
            if k != "_old" and v.get("f") not in used:
                prev.setdefault(v["f"], [v.get("d") or self.today, v.get("p", "")])
        limit = (datetime.date.today() - datetime.timedelta(days=KEEP_DAYS)).isoformat()
        keep = {}
        for f, (d, p) in prev.items():
            i = re.match(r"(?:dl/)?(\d+)h?-", f)
            if f not in used and d >= limit and p in self.photos | {""} and (not i or int(i[1]) in self.published) and self._take(f):
                keep[f] = [d, p]
        self.now["_old"] = keep
        size = sum(f.stat().st_size for f in self.dst.rglob("*.jpg"))
        print("  [share] cards: %d drawn, %d unchanged, %d not drawn, %d earlier ones kept, %.0f MB" % (self.made, self.kept, self.failed, len(keep), size / 1e6))
        return self.now

    def save(self):
        """Called once the new site is in place."""
        t = self.cache_file.with_suffix(".part")
        t.write_text(json.dumps(self.now, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(t, self.cache_file)


def _photo_of(job):
    ph = (job.get("story") or job.get("place") or {}).get("ph")
    return {"p": ph["f"]} if ph else {}


def _kill_tree(p):
    """Only the drawing program and the browser it opened."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    p.kill()
    p.wait(20)


def link(a, b):
    b.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(a, b)
    except OSError:
        try:
            shutil.copy2(a, b)
        except OSError:
            return False
    return True


def carry_v2(old, out, published, blocked=()):
    """The cards of the earlier design stay at their addresses until the owner approves a clean-up. Not for a story that is
    no longer on the site, and not one drawn from a photograph on the never-use list."""
    src, dst, n = Path(old) / "static" / "og" / "v2", Path(out) / "static" / "og" / "v2", 0
    if src.is_dir():
        for f in src.glob("*.png"):
            if f.stem == "root" or f.stem.isdigit() and int(f.stem) in published and int(f.stem) not in blocked:
                n += link(f, dst / f.name)
    return n


# ---- words around a card ----
def description(r):
    s = first_sentence(r.get("sum"))
    if r.get("sens"):
        return ""
    return s if 0 < len(s) <= 80 else "%d publication%s, compared on Paksh." % (r["n"], "" if r["n"] == 1 else "s")


def alt(r, card):
    if card in (None, "sealed"):
        return "Paksh."
    t = "%s %s." % (r["t"] if r["t"][-1:] in ".?!।" else r["t"] + ".", "%d publication%s" % (r["n"], "" if r["n"] == 1 else "s"))
    if card in ("A", "B") and r.get("ph"):
        lab = {"file": "File photo: ", "rep": "Representative photo: "}.get(r["ph"]["type"], "")
        return t.replace(" %d publ" % r["n"], " %s%s. %d publ" % (lab, r["ph"]["alt"], r["n"]), 1)
    if card == "D":
        return t[:-1] + ": Left %d, Centre %d, Right %d." % tuple(r["l"])
    return t
