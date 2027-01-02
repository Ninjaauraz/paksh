"""The reader's pages: Focus and Wall, two presentations of one page (UX-004).

export_static.py decides WHAT is on the site (stories, ranks, counts, gaps). This file only puts it into pages:
  * the templates are static/ui/views.js, the same file the browser runs, so the exported HTML and what the reader sees
    after a tap can never differ. One Node process renders every page (18,000 of them; a new process each would take hours);
  * the small data files under /data/ui/ hold the same rows the pages were made from;
  * nothing here touches the database, a rating, a count, a rank or a word of a story.
"""
import base64
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from html import escape as html_escape
from pathlib import Path

import reader_feed
import seriousness
import static_pages as pages

SIDES = ("left", "center", "right")
FIRST, HOME_N, CHUNK = 24, 12, 200
WORDS_SENSITIVE = re.compile(r"\b(?:rap(?:e|es|ed|ist)|gang-?rape|molest\w*|sexual(?:ly)? (?:assault|abuse|harass)\w*|abus(?:e|ed)|suicide|lynch\w*|riots?|genocide|massacre|hostages?|abduct\w*|acid attack|dowry)\b"
                             r"|दुष्कर्म|बलात्कार|आत्महत्या|यौन (?:शोषण|उत्पीड़न)|दंग[ाे]|लिंचिंग|अपहरण", re.I)
_JS = ("strings.js", "views.js", "feed.js", "kit.js", "client.js")
_NODE = r"""
const fs=require('fs'),Z=s=>{const V=new Function(s+';return views')();return{en:V('en'),hi:V('hi')}};
let X=null,b='';process.stdin.setEncoding('utf8');
process.stdin.on('data',d=>{b+=d;let i;while((i=b.indexOf('\n'))>=0){const q=JSON.parse(b.slice(0,i));b=b.slice(i+1);if(!X){X=Z(q);continue}let o;try{o=X[q.l||'en'].page(q.v,q.m,q.n||0,q.u)}catch(e){o={error:String(e&&e.stack||e)}}process.stdout.write(JSON.stringify(o)+'\n')}});
"""
_BABEL = "const B=require(process.argv[1]),fs=require('fs');for(let i=2;i<process.argv.length;i+=2)fs.writeFileSync(process.argv[i+1],B.transform(fs.readFileSync(process.argv[i],'utf8'),{compact:true,comments:false,sourceType:'script'}).code)"


def cut(text, fx):
    """Code and words that belong to something switched off are left out of what readers download:
    /*ACC[*/ ... /*]ACC*/ reader accounts, /*NOACC[*/ their absence, /*ANA[*/ and /*NOANA[*/ the counting of visits."""
    on = {"ACC": not fx["accounts_retired"], "NOACC": fx["accounts_retired"], "ANA": fx["analytics"], "NOANA": not fx["analytics"]}
    for k, keep in on.items():
        text = re.sub(r"/\*%s\[\*/(.*?)/\*\]%s\*/" % (k, k), (lambda m: m[1]) if keep else "", text, flags=re.S)
    return text.replace("/*FX*/{}/*FX*/", json.dumps(fx, separators=(",", ":")))


def gap_sides(lean_counts, qualifies):
    """(side with no publication, side with only one or two): 0 left, 2 right, or None. The rule for what counts as a
    lopsided story is the exporter's own (_gap_qualifies); this only separates a real zero from 'very few'."""
    L, R = (lean_counts or {}).get("left", 0), (lean_counts or {}).get("right", 0)
    if L == R or not qualifies(L, R):
        return None, None
    side, small = (0, L) if L < R else (2, R)
    return (side, None) if small == 0 else (None, side) if small <= 2 else (None, None)


def sensitive(title, title_hi=""):
    """Only for the colour of a tile: deaths, injuries, attacks and sexual violence get the quiet colours."""
    t = "%s | %s" % (title or "", title_hi or "")
    s = seriousness
    return bool(s.DEATH.search(t) or s.DEATH_HI.search(t) or WORDS_SENSITIVE.search(t) or s.MASS.search(t)
                or ((s.EVENT.search(t) or s.EVENT_HI.search(t)) and (s.HARM.search(t) or s.HARM_HI.search(t))))


# The quick tour keeps away from more than a share card does: marking one story too many only makes it point at another.
_TOUR_QUIET = re.compile(r"\b(?:sexual\w*|cruelty|missing|trag(?:edy|ic)|hunger strike|on fire|engulfs?|blaze|clash(?:es)?|cancer|chemotherapy|hostages?|detention|injur\w+|hospitali[sz]\w+|evict\w+|refugees?|"
                         r"famine|starv\w+|disaster|floods?|flooding|earthquakes?|cyclone|landslides?|militants?|militia|airstrikes?|missiles?|drones?|troops|ceasefire|execut(?:ed|ion|ions)|stalk\w+|dowry|kidnap\w*|abduct\w*|overdose|bereave\w*|funerals?|mourn\w*|girl'?s? complaint)\b"
                         r"|(?<![\u0900-\u097F])(?:यौन|लापता|त्रासदी|आग|कैंसर|झड़प|झड़पें|बंधक|घायल|हिरासत|बाढ़|भूकंप|चक्रवात|भूस्खलन|आतंकी|आतंकियों|मिसाइल|ड्रोन|दहेज|अपहरण|शोक|अंतिम संस्कार)(?![\u0900-\u097F])", re.I)


class Visuals:
    """story_visuals.json: photographs with a complete licence record, and hand-written figures."""
    NEED = ("wide", "kind", "caption", "caption_hi", "by", "licence", "licence_url")

    def __init__(self, root):
        self.photos, self.stories, self.numbers, self.raw = {}, {}, {}, {}
        try:
            d = json.loads((root / "story_visuals.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print("  visuals: none (%s)" % e)
            return
        self.raw = d.get("photos") or {}      # the whole record, for share_build.py
        for k, p in self.raw.items():
            ok = (all(isinstance(p.get(f), str) and p[f].strip() for f in self.NEED) and p["kind"] in ("file", "representative", "event")
                  and p["licence_url"].startswith("https://") and p.get("source", "https://").startswith("https://")
                  and all(re.fullmatch(r"[a-z0-9-]+\.webp", p[f]) and (root / "static" / "photos" / p[f]).is_file() for f in ("wide", "tall") if p.get(f)))
            if ok:
                self.photos[k] = {"u": "/static/photos/" + p["wide"], "c": p["caption"], "ch": p["caption_hi"], "by": p["by"], "li": p["licence"],
                                  "lu": p["licence_url"], "src": p.get("source", ""), "pos": p.get("position") if re.fullmatch(r"\d+% \d+%", p.get("position") or "") else "50% 50%",
                                  **({"up": "/static/photos/" + p["tall"]} if p.get("tall") else {}), **({"lt": 1} if p.get("light") else {})}
            else:
                print("  visuals: photograph %r left out, its record is incomplete" % k)
        self.stories = {int(i): k for i, k in (d.get("stories") or {}).items() if k in self.photos}
        self.numbers = {int(i): v for i, v in (d.get("numbers") or {}).items() if isinstance(v, list) and len(v) == 4 and all(v)}

    def photo(self, sid):
        return self.photos.get(self.stories.get(sid))

    def tile(self, sid):
        """What a tile needs; the credit is on the story's own page, next to the picture."""
        p = self.photo(sid)
        return {k: p[k] for k in ("u", "up", "c", "ch", "pos", "lt") if k in p} if p else None

    def figure(self, sid, text):
        v = self.numbers.get(sid)
        if not v:
            return None
        have = re.sub(r"(?<=\d),(?=\d)", "", text or "")
        want = re.findall(r"\d+(?:\.\d+)?", v[0].replace(",", ""))
        return v if want and all(re.search(r"(?<![\d.])%s(?![\d]|\.\d)" % re.escape(n), have) for n in want) else None


class Reader:
    def __init__(self, root, out, qualifies, listed=(), old_share=False):
        self.root, self.out, self.qualifies = Path(root), Path(out), qualifies
        self.listed, self.pubs, self.shots, self.quiet = set(listed), {}, {}, set()
        self.fx = reader_feed.features()
        self.held, self.pins, self.allowed = set(), {"pins": [], "boosts": []}, None
        self.ui, self.visuals, self.node = self.root / "static" / "ui", Visuals(self.root), None
        self._assets(old_share)

    # ---- files the browser loads ----
    def _assets(self, old_share=False):
        dst = self.out / "static" / "ui"
        babel = self.root / "vendor" / "babel.min.js"
        if not babel.exists():
            raise SystemExit("[reader_ui] missing vendor/babel.min.js")
        dst.mkdir(parents=True, exist_ok=True)
        tmp = dst / "_app.src.js"
        part = {n: cut((self.ui / n).read_text(encoding="utf-8"), self.fx) for n in _JS + ("engine.js",)}
        import section_rank
        labels = {k.replace("_", "-"): [v["label"], v.get("label_hi", v["label"])]
                  for k, v in section_rank.SECTIONS.items()}
        part["strings.js"] = part["strings.js"].replace("/*SECTIONS*/{}", json.dumps(labels, ensure_ascii=False))
        nav = "\n".join(re.sub(r"^export ", "", (self.ui / f).read_text(encoding="utf-8"), flags=re.M)
                        for f in ("rail.js", "drawer.js"))
        part["client.js"] = "const {Rail,Drawer}=(()=>{\n" + nav + "\nreturn {Rail,Drawer}})();\n" + part["client.js"]
        part["client.js"] = part["client.js"].replace("/*ENGINE*/", part.pop("engine.js"), 1)
        self.tpl = part["strings.js"] + part["views.js"]        # the page templates exactly as the browser gets them
        src = "".join(part[n] for n in _JS)
        if old_share:
            src = src.replace("const NEWSHARE=1;", "const NEWSHARE=0;", 1)
        tmp.write_text("(function(){\n" + src + "\n})();", encoding="utf-8")
        retired = self.fx["accounts_retired"]
        src = (self.root / "static" / "app.jsx").read_text(encoding="utf-8")
        u, k = re.search(r'url: "(https://[a-z]+\.supabase\.co)"', src), re.search(r'anonKey: "([\w.-]+)"', src)
        if not retired and not (u and k):
            raise SystemExit("[reader_ui] the public account settings were not found in static/app.jsx")
        acc = dst / "_account.src.js"
        if not retired:
            acc.write_text((self.ui / "account.js").read_text(encoding="utf-8").replace("__SUPABASE_URL__", u[1]).replace("__SUPABASE_KEY__", k[1]), encoding="utf-8")
        # the quick tour: its words and its code become one file, loaded only for readers who may see it
        tour = dst / "_tour.src.js"
        tour.write_text("var PakshTour=(function(){\n" + re.sub(r"^export ", "", (self.ui / "tour-words.js").read_text(encoding="utf-8"), flags=re.M)
                        + re.sub(r"^export ", "", re.sub(r"^import .*$", "", (self.ui / "tour-main.js").read_text(encoding="utf-8"), flags=re.M), flags=re.M)
                        + "\nreturn{mount,Tour,SITE,STR}})();\nwindow.PakshTour=PakshTour;\n", encoding="utf-8")
        pairs = [(tour, dst / "tour.js"), (tmp, self.out / "static" / "app.js"), *([] if retired else [(acc, dst / "account.js")]), (self.ui / "search.js", dst / "search.js"), *([(self.ui / "count.js", dst / "count.js")] if self.fx["analytics"] else []), (self.ui / "pre.js", dst / "_pre.js")]
        r = subprocess.run(["node", "-e", _BABEL, str(babel)] + [str(x) for p in pairs for x in p], capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            raise SystemExit("[reader_ui] script build failed:\n" + r.stderr)
        self.pre = (dst / "_pre.js").read_text(encoding="utf-8").strip()
        if "</" in self.pre:
            raise SystemExit("[reader_ui] pre.js may not contain '</'")
        shared = self._css("shared.css")
        for name in ("focus", "wall"):      # one file per view: the first page needs exactly one stylesheet
            (dst / (name + ".css")).write_text(shared + self._css(name + ".css") + self._css("next.css") + self._css("nav.css"), encoding="utf-8")
        (dst / "tour.css").write_text(self._css("tour.css"), encoding="utf-8")
        for n in ("rail.js", "drawer.js", "nav.css", "_tour.src.js", "tour-words.js", "tour-main.js", "_app.src.js", "_account.src.js", "_pre.js", "shared.css", "strings.js", "views.js", "client.js", "pre.js", "feed.js", "kit.js", "engine.js", "next.css", *(() if self.fx["analytics"] else ("count.js",)), *(("account.js",) if retired else ())):
            (dst / n).unlink(missing_ok=True)
        h = hashlib.sha256()
        for f in (self.out / "static" / "app.js", dst / "account.js", dst / "search.js", dst / "focus.css", dst / "wall.css", dst / "tour.js", dst / "tour.css"):
            h.update(f.read_bytes() if f.exists() else b"")
        self.q = "?v=" + h.hexdigest()[:10]
        self.csp_hash = "'sha256-%s'" % base64.b64encode(hashlib.sha256(self.pre.encode("utf-8")).digest()).decode()

    def _css(self, name):
        t = re.sub(r"/\*.*?\*/", "", (self.ui / name).read_text(encoding="utf-8"), flags=re.S)
        return re.sub(r"\n+", "\n", t).strip() + "\n"

    def shell(self, html):
        """static/index.html with the first-paint script in it. Scripts off: the noscript line loads Wall, the default."""
        mark, app = "<!--reader-head-->", '<script src="/static/app.js"></script>'
        if html.count(mark) != 1 or html.count(app) != 1 or html.count('<html lang="en">') != 1:
            raise SystemExit("[reader_ui] static/index.html changed: a marker is missing")
        return html.replace(mark, '<script>%s</script>\n<noscript><link rel="stylesheet" href="/static/ui/wall.css%s"/></noscript>' % (self.pre, self.q))

    # ---- rendering ----
    def body(self, view, model=None, n=0, ui=None, lang="en"):
        if self.node is None:
            self.node = subprocess.Popen(["node", "-e", _NODE],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
            self.node.stdin.write(json.dumps(self.tpl, ensure_ascii=False) + "\n")
        self.node.stdin.write(json.dumps({"v": view, "m": model or {}, "n": n, "u": ui, "l": lang}, ensure_ascii=False) + "\n")
        self.node.stdin.flush()
        line = self.node.stdout.readline()
        o = json.loads(line) if line else {"error": "node stopped"}
        if not isinstance(o, str):
            raise SystemExit("[reader_ui] page %r could not be drawn: %s" % (view, o.get("error")))
        return o

    def page(self, html, view, model=None, api="", code=None, extra_ld=None, n=0):
        """`html` is the shell with this page's own title and description already in it."""
        m = model or {}         # the lead photograph, so that the browser can ask for it before it has laid the page out
        v = (m.get("visual") or m.get("photo")) if view == "story" else (m.get("rows") or [{}])[0].get("v") if view == "home" else None
        inst = " v-inst" if view in ("about", "how", "privacy", "support") else ""
        attrs = '<html lang="en" class="pk D v2 en v-%s th-def m-full ft-def ln0 wd1%s nojs" data-v="%s"%s%s%s data-q="%s">' % (
            view, inst, view, ' data-j="%s"' % api if api else "", ' data-c="%s"' % code if code else "", (' data-i="%s"' % html_escape(v["u"] + "|" + v.get("up", v["u"])) if v else "") + (' data-f="1"' if view == "home" and self.fx["rotation"] else ""), self.q)
        return pages.set_body(html.replace('<html lang="en">', attrs, 1), self.body(view, model, n), extra_ld).replace(
            '<script src="/static/app.js"></script>', '<script src="/static/app.js%s"></script>' % self.q, 1)

    def close(self):
        if self.node:
            self.node.stdin.close()
            self.node.wait(20)
            self.node = None

    # ---- rows ----
    def mark(self, full):
        """Three display fields on a story's own data file. Additive: no existing field changes."""
        # Presentation only. Prefer an explicit section, then the first matching
        # specialist section in editorial order, then the geographic route.
        import section_rank
        full["nav_section"] = next((k.replace("_", "-") for k, spec in section_rank.SECTIONS.items()
                                    if k not in ("india", "world") and spec["classify"](full) is not None),
                                   "india" if full.get("region") == "India" else "world")
        g, l = gap_sides(full.get("lean_counts"), self.qualifies)
        for k, v in (("gap_side", g), ("lim_side", l), ("visual", self.visuals.photo(full["id"]))):
            if v is not None:
                full[k] = v
        import share_build           # it imports this module
        if share_build.sens(full.get("title"), full.get("title_hi"), full.get("topic"), full["id"]) or full["id"] not in share_build._SAID and _TOUR_QUIET.search("%s | %s" % (full.get("title") or "", full.get("title_hi") or "")) or full["id"] not in share_build._SAID and {"allegations", "casualties"} & set(full.get("notes") or []):
            full["quiet"] = 1        # deaths, violence, abuse: the quick tour says nothing here
            self.quiet.add(full["id"])
        if full.get("photo"):
            self.shots[full["id"]] = {"u": full["photo"]["u"], "r": 1}
        # counted publications that have no entry on the publications page: named, but not linked to a page that is not there
        self.pubs[full["id"]] = full.get("total_sources") or 0
        no = sorted({n for s in SIDES for n in ((full.get("coverage") or {}).get(s) or {}).get("sources") or []} - self.listed)
        if no:
            full["unlisted"] = no
        return full

    def count(self, e):
        """Publications, as the story's own page says. (`source_count` in the feed counts REPORTS: 23 reports can be 20 publications.)"""
        n = self.pubs.get(e["id"])
        return n if n is not None else sum((e.get("lean_counts") or {}).get(s, 0) for s in SIDES) + (e.get("international") or 0)

    def row(self, e, topic=True):
        lc = e.get("lean_counts") or {}
        g, l = gap_sides(lc, self.qualifies)
        r = {"i": e["id"], "t": e.get("title") or "", "p": self.count(e),
             "n": [lc.get(s, 0) for s in SIDES], "w": (e.get("published_at") or "")[:16]}
        if e.get("title_hi"):
            r["h"] = e["title_hi"]
        if topic and e.get("topic"):
            r["k"] = e["topic"]
        if g is not None:
            r["g"] = g
        if l is not None:
            r["l"] = l
        if sensitive(e.get("title"), e.get("title_hi")):
            r["s"] = 1
        if e["id"] in self.quiet:
            r["q"] = 1
        if e.get("rev"):
            r["rv"], r["rt"] = e["rev"], (e.get("rev_at") or "")[:16]
        v = self.tile(e["id"])
        if v:
            r["v"] = v
        elif e["id"] in self.visuals.numbers:
            f = self.visuals.figure(e["id"], self.texts.get(e["id"], ""))
            if f:
                r["f"] = f
        return r

    def tile(self, sid):
        """The picture for a story: one chosen by hand, else the photograph from one of its reports (r = loaded from the publication)."""
        return self.visuals.tile(sid) or self.shots.get(sid)

    texts = {}


def _write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _photo_first(rows):
    """The design opens a list with a picture when there is one near the top; the order is otherwise untouched."""
    i = next((k for k, r in enumerate(rows[:8]) if r.get("v")), 0)
    return [rows[i]] + rows[:i] + rows[i + 1:] if i else rows


def home_order(homepage, by_id):
    """The site's existing ranking: the hero stories, then India and World by the same score. No extra weights."""
    s = (homepage or {}).get("sections") or {}
    ids = [x["id"] for x in s.get("hero") or []]
    rest = {x["id"]: x["score"] for k in ("india", "world") for x in s.get(k) or []}
    ids += [i for i in sorted(rest, key=lambda i: (-rest[i], -i)) if i not in ids]
    if not ids:
        ids = [r["id"] for r in pages.front_order(list(by_id.values()), n=60)]
    return [by_id[i] for i in ids if i in by_id and by_id[i].get("topic") != "Sports"]


def one_per_line(rows):
    """A developing story takes one place on the homepage, with its best-ranked event."""
    seen, out, rest = set(), [], []
    for r in rows:
        k = r.get("storyline_id")
        (rest if k and k in seen else out).append(r)
        if k:
            seen.add(k)
    return out, rest


def write_models(R, d):
    """Every list page's data, written to /data/ui/ and returned for drawing. `d` holds what the exporter already has:
    rows (all stories, newest first), recent, homepage, sections, gaps (complete columns), storylines, sources, topics, details(ids)."""
    ui = R.out / "data" / "ui"
    rows, recent = d["rows"], d["recent"]
    by_id = {e["id"]: e for e in rows}
    by_id.update({e["id"]: e for e in recent})
    need = [i for i in R.visuals.numbers if i in by_id]
    R.texts = {i: " ".join(str(x.get(k) or "") for k in ("title", "summary")) + " ".join(str(s.get("headline") or "") for s in x.get("sources") or []) for i, x in d["details"](need).items()}
    line_by_id = {s["id"]: s for s in d["storylines"]}
    made = {}

    def lines_row(s):
        ids = [v["id"] for v in s["events"]]
        ph = next((R.tile(i) for i in reversed(ids) if R.tile(i)), None)
        o = {"i": s["id"], "t": s["title"], "h": s.get("title_hi") or "", "n": s.get("n_updates") or s["n_events"], "u": s["updated_at"]}
        return dict(o, v=ph) if ph else o

    # gaps: a real zero in the two columns, one or two publications below them
    left = [e for e in d["gaps"]["right_heavier"] if gap_sides(e.get("lean_counts"), R.qualifies)[0] == 0]
    right = [e for e in d["gaps"]["left_heavier"] if gap_sides(e.get("lean_counts"), R.qualifies)[0] == 2]
    lim = [e for pair in _zip(d["gaps"]["left_heavier"], d["gaps"]["right_heavier"]) for e in pair if e and gap_sides(e.get("lean_counts"), R.qualifies)[1] is not None]
    L, G, M = [R.row(e) for e in left[:300]], [R.row(e) for e in right[:300]], [R.row(e) for e in lim[:300]]
    made["gaps"] = {"v": "gaps", "left": _photo_first(L)[:4], "right": _photo_first(G)[:4], "lim": M[:4], "gn": max(len(L), len(G)), "ln": len(M)}
    _write(ui / "gaps-all.json", {"left": _photo_first(L), "right": _photo_first(G), "lim": M})

    # homepage
    allowed = R.allowed if R.allowed is not None else {e["id"] for e in rows}
    order, again = one_per_line(reader_feed.pinned_order([e for e in home_order(d.get("homepage"), by_id) if e["id"] in allowed and e["id"] not in R.held], R.pins, allowed, R.held))
    top = order[:HOME_N]
    ids = {e["id"] for e in top}
    lines = sorted(d["storylines"], key=lambda s: s["updated_at"] or "", reverse=True)
    on_home = {e.get("storyline_id") for e in top}
    pick = [s for s in lines if (s.get("n_events") or 0) >= 3 and s["id"] not in on_home][:3]
    home = {"v": "home", "rows": [R.row(e) for e in top], "gaps": [r for r in (next((r for r in c if r["i"] not in ids), None) for c in (L, G)) if r],
            "lines": [lines_row(s) for s in pick]}
    lead = line_by_id.get(top[0].get("storyline_id")) if top else None
    if lead and lead["n_events"] >= 4 and R.count(top[0]) >= 20:
        home["lead"] = [{"i": v["id"], "t": v["title"], "h": v.get("title_hi") or "", "w": v["date"]} for v in sorted(lead["events"], key=lambda v: v["date"], reverse=True) if v["id"] != top[0]["id"]][:3]
    more = [e for e in order[HOME_N:] + again if e["id"] not in ids][:FIRST]
    home["more"] = 1 if more else 0
    made["home"] = home
    _write(ui / "home-more.json", {"rows": [R.row(e) for e in more]})
    feed = _feed(R, d, home, order, again, by_id, left, right, lines, lines_row, allowed)
    _write(ui / "feed.json", feed)
    if R.fx["instagram"]:
        made["instagram"] = {"v": "ig", "posts": instagram_posts(R.root, allowed - set(R.held), by_id)}

    # National, International, the 13 sections: the existing ranking first, then the rest of the recent stories, newest first
    def ranked(rs):
        return sorted(sorted(rs, key=lambda e: e.get("published_at") or "", reverse=True), key=lambda e: -(e.get("feed_rank") or 0))
    lists = {"national": ("nat", {}, ranked([e for e in recent if e.get("region") != "World" and e.get("topic") != "Sports"])[:600]),
             "international": ("inl", {}, ranked([e for e in recent if e.get("region") == "World" and e.get("topic") != "Sports"])[:600])}
    secs = {}
    for s in (d.get("sections") or {}).get("sections") or []:
        a = [i for i in s["story_ids"] if i in by_id]
        secs[s["slug"]] = [by_id[i] for i in a + [i for i in s["all_story_ids"] if i not in set(a) and i in by_id]]
    import section_rank
    for key, spec in section_rank.SECTIONS.items():
        sl = key.replace("_", "-")
        lists["section-" + sl] = ("sec", {"sec": sl}, secs.get(sl, []))
    for name, (v, extra, rs) in lists.items():
        R_ = _photo_first([R.row(e) for e in rs])
        tops = []
        for e in rs:
            if e.get("topic") and e["topic"] not in tops:
                tops.append(e["topic"])
        m = {"v": v, **extra, "rows": R_[:FIRST], "n": len(R_), "top": tops[:8]}
        if len(R_) > FIRST:
            m["src"] = ["/data/ui/%s-all.json" % name]
            _write(ui / (name + "-all.json"), {"rows": R_})
        made[name] = m

    # topics: every story ever, newest first. The long tail is cut into fixed blocks counted from the OLDEST story, so a
    # new story changes one block and not all of them (each cycle is committed to git).
    by_topic = {}
    for e in rows:
        if e.get("topic"):
            by_topic.setdefault(e["topic"], []).append(e)
    for name, rs in by_topic.items():
        sl = pages.topic_file(name)
        rs = sorted(rs, key=lambda e: (e.get("published_at") or "", e["id"]), reverse=True)
        old = rs[::-1]
        blocks = [old[i:i + CHUNK] for i in range(0, len(old), CHUNK)]
        for i, b in enumerate(blocks):
            _write(ui / ("topic-%s-%03d.json" % (sl, i)), {"rows": [R.row(e, topic=False) for e in reversed(b)]})
        made["topic-" + sl] = {"v": "topic", "topic": name, "rows": [R.row(e, topic=False) for e in rs[:FIRST]], "n": len(rs),
                               "src": ["/data/ui/topic-%s-%03d.json" % (sl, i) for i in reversed(range(len(blocks)))] if len(rs) > FIRST else []}
    made["sections"] = {"v": "secs", "dir": {k: made["section-" + k]["rows"][0] for k in (x.replace("_", "-") for x in section_rank.SECTIONS) if made["section-" + k]["rows"]},
                        "topics": sorted(by_topic, key=lambda k: -len(by_topic[k])), "counts": {k: len(v) for k, v in by_topic.items()}}
    made["lines"] = {"v": "lines", "rows": [lines_row(s) for s in lines]}
    demo = next((e["id"] for e in top if R.count(e) >= 6 and all((e.get("lean_counts") or {}).get(s) for s in SIDES) and not sensitive(e.get("title"))), None) or (top[0]["id"] if top else None)
    x = d["details"]([demo]).get(demo) if demo else None
    if x:
        x = dict(x, sources=[{k: s.get(k) for k in ("source", "lean", "headline")} for s in (x.get("sources") or [])[:6]])
        made["demo"] = {k: x[k] for k in ("id", "title", "title_hi", "published_at", "lean_counts", "coverage", "total_sources", "sources", "visual", "photo") if x.get(k) is not None}
    for name, m in made.items():
        _write(ui / (name + ".json"), m)

    # one small file per rated publication, with its own recent stories
    seen = {}
    for e in rows[:4000]:
        for n in d["names"].get(e["id"], ()):
            if len(seen.setdefault(n, [])) < 12:
                seen[n].append(e)
    for s in d["sources"]:
        m = {"v": "pub", "pub": s, "rows": [R.row(e) for e in seen.get(s["name"], [])]}
        made["pub:" + s["name"]] = m
        _write(ui / ("pub-%s.json" % pages.topic_file(s["name"])), m)
    return made


def _feed(R, d, home, order, again, by_id, left, right, lines, lines_row, allowed):
    """/data/ui/feed.json, and the stamp of this edition on the homepage itself."""
    now = d.get("now") or datetime.now(timezone.utc)
    sec = (d.get("homepage") or {}).get("sections") or {}
    score = {x["id"]: x["score"] for k in ("world", "india", "hero") for x in sec.get(k) or []}
    gap = [e for e in left[:12] + right[:12] if e["id"] not in score]
    cand = order + again + gap
    f = reader_feed.feed_model([(e, R.row(e)) for e in cand], score, allowed, R.held, now, R.pins)
    f["t"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    # the main story of this edition, the same for every reader: feed.js puts it first before anything that depends on reading history
    f["top"] = next((r["i"] for r in f["rows"] if home["rows"] and r["i"] == home["rows"][0]["i"]), 0)
    f["ld"] = home["rows"][0]["i"] if home.get("lead") else 0
    if home.get("lead"):
        f["lead"] = home["lead"]
    f["lines"] = [lines_row(s) for s in lines if (s.get("n_events") or 0) >= 3][:8]
    got = [reader_feed.when(e.get(k)) for e in cand for k in ("live_at", "created_at") if e.get(k)][:1] and [max(filter(None, (reader_feed.when(e.get("rev_at") or ""), reader_feed.when(e.get("live_at") or e.get("created_at"))))) for e in cand if reader_feed.when(e.get("live_at") or e.get("created_at"))]
    f["s"] = max(got).strftime("%Y-%m-%dT%H:%M:%SZ") if got else ""      # the newest story or real update: what "Edition of" means
    f["c"] = max([r["z"]["c"] * 60000 for r in f["rows"]] or [0])
    f["b"] = hashlib.sha256(json.dumps([[r["i"], r["t"], r.get("rv"), r["p"], r["n"]] for r in f["rows"]] + [f["t"]], ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
    home.update(b=f["b"], s=f["s"], c=f["c"])
    R.edition = {"b": f["b"], "t": f["t"], "s": f["s"], "c": d.get("collected") or "", "v": R.q}
    home["ed"] = R.edition      # so that a page that has just arrived need not ask
    return f


def instagram_posts(root, allowed, by_id):
    """instagram_posts.json holds only posts somebody has confirmed are on Instagram. A post whose story is not on the site now has no link."""
    try:
        posts = json.loads((root / "instagram_posts.json").read_text(encoding="utf-8")).get("posts") or []
    except (OSError, ValueError, AttributeError):
        return []
    out = []
    for p in posts:
        if not isinstance(p, dict) or not isinstance(p.get("story"), int) or p.get("confirmed") is not True or not re.fullmatch(r"\d{4}-\d\d-\d\d", str(p.get("posted_on"))):
            continue
        e = by_id.get(p["story"]) if p["story"] in allowed else None
        o = {"i": p["story"], "on": p["posted_on"] + "T06:30", "state": "live" if e else "gone"}
        if e:
            o.update(t=e.get("title") or "", h=e.get("title_hi") or "")
            for k in ("card", "card_hi"):
                if re.fullmatch(r"/static/[\w./-]+\.(?:jpg|png|webp)", str(p.get(k) or "")) and (root / p[k].lstrip("/")).is_file():
                    o[k] = p[k]
        out.append(o)
    return sorted(out, key=lambda o: o["on"], reverse=True)


def _zip(a, b):
    for i in range(max(len(a), len(b))):
        yield (a[i] if i < len(a) else None, b[i] if i < len(b) else None)


def line_model(s):
    """The same shape client.js makes from /data/storylines/<id>.json."""
    return {"v": "line", "id": s["id"], "t": s["title"], "h": s.get("title_hi") or "", "n": s.get("n_updates") or len(s["events"]), "u": s["updated_at"],
            "e": sorted(({"i": v["id"], "t": v["title"], "h": v.get("title_hi") or "", "w": v["date"]} for v in s["events"]), key=lambda v: v["w"] or "", reverse=True)}


METHOD_D = "How Paksh counts coverage, who rates publications, what AI is and is not used for, and the limits of the method."


def site_pages(R, d, made, crumb):
    """Every page that is not a story: file, title, description, address (None: not for search engines), view, model, data file.
    Titles match title() in views.js, so the tab does not change when the reader comes back to a page."""
    from urllib.parse import quote
    import section_rank
    j = lambda n: "/data/ui/%s.json" % n
    P = lambda file, title, desc, path, view, model=None, api="", **k: dict(k, file=file, title=title, desc=desc, path=path, view=view, model=model or {}, api=api)
    out = [
        P("national.html", "National News | Paksh", "India's news, ranked and compared across publications rated Left, Centre and Right.", "/national", "nat", made["national"], j("national")),
        P("international.html", "International News | Paksh", "World news, ranked and compared across publications rated Left, Centre and Right.", "/international", "inl", made["international"], j("international")),
        P("topics.html", "Sections | Paksh", "Browse Indian and world news by section, with coverage compared across Left, Centre and Right publications.", "/topics", "secs", made["sections"], j("sections")),
        P("all-topics.html", "All Topics | Paksh", "Every topic on Paksh, with the number of stories compared in each.", "/all-topics", "topics", dict(made["sections"], v="topics"), j("sections")),
        P("blindspot.html", "Coverage Gaps | Paksh", "Stories where Paksh detected far more coverage from one side of India's rated publications than the other, with the limits of that measurement.", "/blindspot", "gaps", made["gaps"], j("gaps")),
        P("storylines.html", "Developing Stories | Paksh", "Developing stories: events that Paksh has followed across several days, in order.", "/storylines", "lines", made["lines"], j("lines")),
        P("sources.html", "Publications | Paksh", "The %d publications Paksh rates, with each one's rating, owner, language and the reason for the rating." % len(d["sources"]), "/sources", "pubs", {"sources": d["sources"]}, "/data/sources.json"),
        P("about.html", "About Paksh | Paksh", "What Paksh is: one story, seen through many publications, with what each side of the coverage adds or leaves out.", "/about", "about", {"demo": made.get("demo")}, j("demo")),
        P("method.html", "How Paksh Works: Method | Paksh", METHOD_D, "/method", "how", {"demo": made.get("demo")}, j("demo")),
        P("corrections.html", "Corrections | Paksh", "Report an error in a story, a rating or a translation, and see how Paksh corrects itself.", "/corrections", "corr"),
        P("contact.html", "Contact | Paksh", "Contact Paksh, challenge a rating, or suggest a publication.", "/contact", "contact"),
        P("advertise.html", "Advertise | Paksh", "Write to Paksh about advertising. Advertising never changes story order or comparisons.", "/advertise", "ads"),
        P("privacy.html", "Privacy | Paksh", "What Paksh stores, what it does not, and the choices you have.", "/privacy", "privacy"),
        P("support.html", "Support Paksh | Paksh", "Ways to support Paksh, an independent platform comparing how Indian news is covered.", "/support", "support"),
        P("settings.html", "Settings | Paksh", "Reading and accessibility settings.", None, "settings"),
        P("saved.html", "Saved | Paksh", "Stories saved in this browser.", None, "saved", {"wait": True}),
        P("search.html", "Search | Paksh", "Search every story on Paksh.", None, "search"),
        *([P("instagram.html", "From Instagram | Paksh", "Find the story behind a Paksh post on Instagram by the number on the card.", "/instagram" if made["instagram"]["posts"] else "", "ig", made["instagram"], j("instagram"))] if R.fx["instagram"] else []),
        *([P("retired.html", "Paksh has no reader accounts | Paksh", "Every story on Paksh is open to everyone, without an account.", None, "err", {"code": "retired"}, code="retired")] if R.fx["accounts_retired"] else []),
        P("404.html", "Page not found | Paksh", "This page doesn't exist or is no longer available on Paksh.", None, "err", {"code": "404"}, code="404"),
    ]
    for key, spec in section_rank.SECTIONS.items():
        sl = key.replace("_", "-")
        out.append(P("section/%s.html" % sl, "%s | Paksh" % spec["label"], "Paksh's %s coverage, ranked and compared across India's media, left, centre and right." % spec["label"],
                     "/section/" + sl, "sec", made["section-" + sl], j("section-" + sl)))
    for name in made["sections"]["topics"]:
        enc, sl = quote(name, safe=""), pages.topic_file(name)
        out.append(P("topic/%s.html" % enc, "%s | Paksh" % name, "How India's media \u2014 Left, Centre and Right \u2014 covers %s news, in English and Hindi." % name,
                     "/topic/" + enc, "topic", made["topic-" + sl], j("topic-" + sl), ld=crumb(("Paksh", "/"), ("Topics", "/all-topics"), (name, "/topic/" + enc))))
    for s in d["storylines"]:
        out.append(P("storyline/%s.html" % s["id"], "%s: how it developed | Paksh" % s["title"],
                     "%s: %d linked events from %s to %s, each with its coverage compared across publications." % (s["title"], s["n_events"], (s["start"] or "")[:10], (s["end"] or "")[:10]),
                     "/storyline/" + s["id"], "line", line_model(s), "/data/storylines/%s.json" % s["id"]))
    for s in d["sources"]:
        # stored under /publication/ so that no folder is called /sources, which is itself a page
        out.append(P("publication/%s.html" % pages.topic_file(s["name"]), "%s | Paksh" % s["name"],
                     "How Paksh rates %s (%s), the reason for the rating, and its recent stories." % (s["name"], {"left": "Left", "center": "Centre", "right": "Right"}.get(s.get("lean"), "not rated")),
                     "/sources/" + quote(s["name"], safe=JS_SAFE), "pub", made["pub:" + s["name"]], j("pub-" + pages.topic_file(s["name"]))))
    return out


JS_SAFE = "!'()*-._~"     # what the browser's encodeURIComponent leaves alone


def publication_routes(sources):
    """One exact address per publication. A bracket or an accent may arrive written either way."""
    from urllib.parse import quote
    def pat(name):
        return "".join(re.escape(ch) if re.match(r"[A-Za-z0-9_.~-]", ch) else "(?:%s|%s)" % (re.escape(ch), re.escape(quote(ch, safe=""))) for ch in name)
    return [{"src": "/sources/%s/?$" % pat(s["name"]), "dest": "/publication/%s.html" % pages.topic_file(s["name"]), "check": True} for s in sources]


SEARCH_PRELOAD = '<link rel="preload" href="/data/search-index.json" as="fetch" crossorigin="anonymous"/>\n'
