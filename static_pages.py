"""
static_pages.py - the parts of the static build that make each page readable on its own and dates truthful.

Used only by export_static.py. Pure functions: they take rows and return data or HTML. No AI, no network, and
nothing here can change a bias count - coverage numbers are read exactly as stored.
"""
import html as _html
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, unquote

esc = lambda x: _html.escape(str(x if x is not None else ""), quote=True)
SIDES = (("left", "Left"), ("center", "Centre"), ("right", "Right"))
GENERIC_IMAGE_MIN = 4       # the same picture on this many stories is a publication's logo, not a news photo


# ------------------------------------------------------------------ dates
def parse_when(raw, now=None):
    """Article dates come as ISO-8601 (RSS) or YYYYMMDD (GDELT). -> (naive UTC datetime, date_only) or (None, False).
    A date in the future is a feed error and is clamped to now, as analyze.py already does."""
    raw = (raw or "").strip()
    if not raw:
        return None, False
    date_only = bool(re.fullmatch(r"\d{8}", raw))
    try:
        t = datetime.strptime(raw, "%Y%m%d") if date_only else datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None, False
    if t.tzinfo:
        t = t.astimezone(timezone.utc).replace(tzinfo=None)
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    return min(t, now), date_only


_FAR = datetime(9999, 1, 1)


def utc_z(iso):
    """This project stores naive UTC. Anything read by a search engine must say so."""
    t, _ = parse_when(iso)
    return t.replace(microsecond=0).isoformat() + "+00:00" if t else None


def load_report_dates(conn, shots=None):
    """{event_id: {url: published}} for every clustered article. One pass, read-only.
    A report cannot have been published after Paksh collected it. About 1 in 50 feeds says so (an Indian clock time
    labelled UTC, or a scheduled post), so the collection time is the upper limit. That limit is stored, which keeps
    the result the same on every export; limiting to "now" would let such a date creep forward.
    `shots`, when given, is filled in the same pass: {event_id: [(publication, photograph address)]}."""
    out = defaultdict(dict)
    for eid, url, pub, got, name, img in conn.execute("SELECT event_id, url, published, fetched_at, source, image_url FROM articles WHERE event_id IS NOT NULL"):
        if img and shots is not None:
            shots.setdefault(eid, []).append((name, img))
        if pub and got:
            t, only = parse_when(pub, _FAR)
            g, _ = parse_when(got, _FAR)
            if t and g and t > g:
                pub = g.strftime("%Y%m%d") if only else g.isoformat()
        out[eid][url] = pub
    return out


PHOTO_MAX_STORIES = 7     # a picture on this many stories is a publication's own graphic, not news photography
NOT_A_PHOTO = re.compile(r"/logo/|og-image|default[-_./]|default\d|/default/|/undefined$|\.m3u8|\.svg|social_strip|navbharat-times\.jpg|Business_Standard_1_", re.I)
AI_NAME = re.compile(r"(?<![a-z])ai[-_ ]?(?:generated|image|images|gen|art|photo)(?![a-z])|generated[-_ ]?(?:by|with|using)[-_ ]?ai|chat-?gpt[-_ ]?image|gemini[-_ ]?generated|dall[-_.]?e(?![a-z])|midjourney|stable[-_ ]?diffusion|openai[-_ ]?image|grok[-_ ]?(?:image|generated)|(?<![a-z])firefly[-_ ]?(?:image|generated|gemini|[0-9a-f]{6})|leonardo[-_ ]?ai|ideogram|nano[-_ ]?banana|copilot[-_ ]?(?:image|[0-9]{8})", re.I)
NO_HOTLINK = ("ndtvimg.com",)     # answers 403 to every other site: the reader would see an empty box


def good_photo(url):
    """An address a reader's browser can load at a useful size, or ''."""
    url = str(url or "")
    host = url.split("/")[2].split(":")[0] if url.startswith("https://") and url.count("/") > 2 else ""
    if not host or NOT_A_PHOTO.search(url) or AI_NAME.search(unquote(url)) or any(host == h or host.endswith("." + h) for h in NO_HOTLINK):
        return ""
    return re.sub(r"^(https://ichef\.bbci\.co\.uk/ace/(?:standard|ws))/\d+/", r"\1/1024/", url)      # the BBC's feed names its smallest size


# Publications whose pictures are shown without being looked at first: in the check of 31 Dec 2026 (547 pictures of the newest
# 1,500 stories, seen one by one) theirs were news photographs, with single exceptions that are in photos_blocked.txt.
# Other publications use AI-made pictures more often, nearly always without a label a program can read, so a picture of
# theirs is shown only when it is in photos_checked.txt. This says nothing about their reporting and does not touch lean labels.
PHOTO_PUBLICATIONS = frozenset("""The Hindu|The Hindu BusinessLine|The Indian Express|Hindustan Times|Deccan Chronicle|The Tribune|LiveLaw
|BBC News|The Guardian|Channel News Asia|France 24|The Japan Times|The Independent|Le Monde|Global News (Canada)|ABC Australia|Metro (UK)|The New York Times
|Fortune|TIME|Forbes|Financial Times|Al Jazeera English|Sky News|The Atlantic|Deutsche Welle|NBC News|CNN|NPR|The Globe and Mail|The Sydney Morning Herald
|The Age|SBS|Anadolu Ajansi""".replace("\n", "").split("|"))


def photo_list(root, name):
    """Addresses in photos_blocked.txt (never shown) or photos_checked.txt (looked at and fine), one a line. Filled by tools/ux/check_photos.py."""
    try:
        return {x.split()[0] for x in (root / name).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")}
    except OSError:
        return set()


def choose_photos(events, shots, blocked=(), checked=()):
    """{event_id: {"u": address, "by": publication}}: the story's own photograph, else one from another of its reports.
    Publications' logos, default graphics and AI-made pictures are not used. Nothing is copied or stored."""
    blocked, checked = frozenset(blocked), frozenset(checked)
    used = Counter(u for rows in shots.values() for u in {u for _n, u in rows})
    out = {}
    for e in events:
        rows, own = shots.get(e["id"], []), e.get("image_url")
        for name, url in sorted(rows, key=lambda r: r[1] != own):
            u = good_photo(url)
            if u and not {u, url} & blocked and (name in PHOTO_PUBLICATIONS or {u, url} & checked) and used[url] < PHOTO_MAX_STORIES:
                out[e["id"]] = {"u": u, "by": name}
                break
    return out


def report_span(dates, now=None):
    """(first, latest) report time as naive-UTC ISO, from {url: published}. A date-only value is midnight, so it
    may set `first`, but it only sets `latest` when no report carries a real time."""
    timed, dated = [], []
    for raw in (dates or {}).values():
        t, only = parse_when(raw, now)
        if t:
            (dated if only else timed).append(t)
    if not timed and not dated:
        return None, None
    return min(timed + dated).isoformat(), max(timed or dated).isoformat()


def add_report_dates(full, dates):
    """Per-report `published` on each source of a story (used by the reader's date filter and order)."""
    for s in full.get("sources") or []:
        t, only = parse_when((dates or {}).get(s.get("url")))
        if t:
            s["published"] = t.strftime("%Y-%m-%d") if only else t.strftime("%Y-%m-%dT%H:%M")


def drop_repeated_reports(sources):
    """The same publication with the same headline listed twice is one report. Keeps the first."""
    seen, out = set(), []
    for s in sources or []:
        k = (s.get("source"), re.sub(r"\W+", " ", (s.get("headline") or "").lower()).strip())
        if k[1] and k in seen:
            continue
        seen.add(k)
        out.append(s)
    return out


def generic_images(events, minimum=GENERIC_IMAGE_MIN):
    n = Counter(e.get("image_url") for e in events if e.get("image_url"))
    return {u for u, c in n.items() if c >= minimum}


# ------------------------------------------------------------------ feed status shown to readers
def feed_status(conn, events, voting_names, sample=40000):
    """What Paksh can honestly say about its own monitoring: which publications delivered in the last active day.
    Lets the site say "not detected among the N we heard from" instead of implying complete coverage."""
    rows = conn.execute("SELECT source, language, fetched_at FROM articles ORDER BY id DESC LIMIT ?", (sample,)).fetchall()
    times = [(s, l, parse_when(f)[0]) for s, l, f in rows]
    newest = max((t for _s, _l, t in times if t), default=None)
    out = {"last_checked_at": newest.isoformat() if newest else "", "rated_publications": len(voting_names),
           "rated_publications_active": 0, "by_language": {}}
    if newest:
        day = {s for s, _l, t in times if t and t > newest - timedelta(hours=24)}
        out["rated_publications_active"] = len(day & set(voting_names))
        for lang in ("en", "hi"):
            t = [x for _s, l, x in times if l == lang and x]
            if t:
                out["by_language"][lang] = max(t).isoformat()
    latest = [e.get("published_at") for e in events[:1500] if e.get("published_at")]
    out["newest_report_at"] = max(latest) if latest else ""
    return out


def news_sitemap(site, events, now, limit=1000):
    """Google's news sitemap lists only the last two days. Returns "" when nothing is that new (updates paused),
    and the exporter then writes no file, because an empty news sitemap is reported as an error."""
    rows = []
    for e in events:
        # the first report, so a month-old story with one new report is not offered to Google as new
        when = parse_when(e.get("first_report_at"), now)[0]
        if when and now - when <= timedelta(days=2) and e.get("title"):
            rows.append((when, "<url><loc>%s/story/%s</loc><news:news><news:publication><news:name>Paksh</news:name>"
                         "<news:language>en</news:language></news:publication><news:publication_date>%s</news:publication_date>"
                         "<news:title>%s</news:title></news:news></url>" % (site, e["id"], utc_z(when.isoformat()), esc(e["title"]))))
    if not rows:
        return ""
    rows.sort(key=lambda r: r[0], reverse=True)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + "\n".join(r[1] for r in rows[:limit]) + "\n</urlset>\n")


# ------------------------------------------------------------------ contact addresses
def verified_contacts(path):
    """{"general": address, "corrections": address}, only those someone has confirmed receive mail."""
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for k in ("general", "corrections"):
        c = cfg.get(k) or {}
        if re.fullmatch(r"\d{4}-\d\d-\d\d", c.get("verified_on") or "") and re.fullmatch(r"[^@\s<>\"]+@[^@\s<>\"]+\.[a-z]+", c.get("address") or ""):
            out[k] = c["address"]
    return out


# ------------------------------------------------------------------ search index
def search_index(rows, outlets):
    """Compact rows for in-browser search; a fraction of the full archive. Publications are numbers into `outlets`."""
    pos = {n: i for i, n in enumerate(outlets)}
    out = []
    for e, names in rows:
        lc = e.get("lean_counts") or {}
        out.append([e["id"], e.get("title") or "", e.get("title_hi") or "", e.get("topic") or "", e.get("region") or "",
                    e.get("lang") or "en", (e.get("published_at") or "")[:16],
                    [lc.get("left", 0), lc.get("center", 0), lc.get("right", 0), e.get("international", 0) or 0],
                    sorted(pos[n] for n in names if n in pos)])
    return {"fields": ["id", "title", "title_hi", "topic", "region", "lang", "date", "counts", "outlets"],
            "outlets": list(outlets), "rows": out}


SEARCH_FIRST = 1000
TOPIC_FIRST = 60


def split_index(index, first=SEARCH_FIRST):
    """Newest rows first, the rest in a second file, so results appear before everything has downloaded."""
    rows = sorted(index["rows"], key=lambda r: r[6], reverse=True)
    return dict(index, rows=rows[:first], older=len(rows) > first), dict(index, rows=rows[first:])


def front_rows(rows, per_region=30):
    """The stories the front page can show (India and World, best-ranked first), plus the newest one for the
    'last updated' line. Counted per language, so both Hindi views (all stories, Hindi-language media) are complete. About a tenth of events.json; the app fetches the full feed afterwards."""
    keep = {}
    for lang in ("en", "hi"):
        mine = [r for r in rows if (r.get("lang") or "en") == lang]
        for world in (False, True):
            pool = [r for r in mine if (r.get("region") == "World") == world and r.get("topic") != "Sports"]
            for r in sorted(pool, key=lambda r: -(r.get("feed_rank") or 0))[:per_region]:
                keep[r["id"]] = r
        newest = max(mine, key=lambda r: r.get("published_at") or r.get("created_at") or "", default=None)
        if newest:
            keep[newest["id"]] = newest
    return list(keep.values())


def front_gaps(blindspots, per_side=6):
    """The few coverage gaps the front page can show, with the totals, so it need not download the gaps file."""
    out = {"aggregate": blindspots.get("aggregate") or {}}
    for side in ("left_heavier", "right_heavier"):
        rows, keep = blindspots.get(side) or [], []
        for lang in ("en", "hi"):
            for world in (False, True):
                keep += [r for r in rows if (r.get("lang") or "en") == lang and (r.get("region") == "World") == world][:per_side]
        ids = {r["id"] for r in keep}
        out[side] = [r for r in rows if r["id"] in ids]          # keep the exporter's own order
    return out


def first_rows(rows, first=TOPIC_FIRST):
    """The newest stories of a topic, enough for its opening screen in every language view."""
    rows = sorted(rows, key=lambda r: r.get("published_at") or "", reverse=True)
    ids = {r["id"] for r in rows[:first]}
    for lang in ("en", "hi"):
        ids |= {r["id"] for r in [r for r in rows if (r.get("lang") or "en") == lang][:first // 2]}
    return [r for r in rows if r["id"] in ids]


# ------------------------------------------------------------------ readable HTML
_WRAP = ('<main style="max-width:60rem;margin:0 auto;padding:22px 1rem 48px;'
         "font-family:'Source Serif 4',Georgia,serif;color:#26241E\">%s</main>")
_H1 = ('<h1 style="font:600 30px/1.18 \'Source Serif 4\',Georgia,serif;letter-spacing:-.014em;margin:.5em 0 .4em;'
       'color:#15140F">%s</h1>')
_H2 = '<h2 style="font:600 19px/1.3 \'Source Serif 4\',Georgia,serif;margin:1.6em 0 .4em;color:#15140F">%s</h2>'
_P = '<p style="font:400 16px/1.6 \'Source Serif 4\',Georgia,serif;max-width:44rem;margin:0 0 1em">%s</p>'
_SMALL = '<span style="font:500 12px/1.5 \'IBM Plex Sans\',system-ui,sans-serif;color:#6B6557">%s</span>'
NAV = (("/", "Home"), ("/topics", "Sections"), ("/blindspot", "Coverage gaps"), ("/storylines", "Developing stories"),
       ("/sources", "Publications and ratings"), ("/about", "How Paksh works"), ("/search", "Search"),
       ("/contact", "Contact and corrections"), ("/privacy", "Privacy"))


def link(href, text):
    return '<a href="%s" style="color:#15140F">%s</a>' % (esc(href), esc(text))


def nav_html():
    return ('<nav aria-label="Paksh" style="font:500 13px/2 \'IBM Plex Sans\',system-ui,sans-serif">%s</nav>'
            % " &middot; ".join(link(h, t) for h, t in NAV))


def counts_text(e):
    lc = e.get("lean_counts") or {}
    n = sum(lc.get(k, 0) for k, _ in SIDES)
    return "%d rated publications: %s" % (n, ", ".join("%s %d" % (label, lc.get(k, 0)) for k, label in SIDES))


def lead_story(e, size=36, leading=1.04):
    """The first story, as large as the app shows it, so the page does not visibly change when the app starts."""
    return ('<article style="padding:4px 0 18px"><h2 style="font:600 %dpx/%s \'Source Serif 4\',Georgia,serif;letter-spacing:-.018em;margin:.3em 0 .4em">%s</h2>%s%s</article>'
            % (size, leading, link("/story/%s" % e["id"], e.get("title") or ""), _P % esc(e.get("summary") or ""),
               _SMALL % ("%s &middot; %s" % (esc(e.get("topic") or ""), esc(counts_text(e))))))


def front_order(rows, skip_topics=("Sports",), n=30):
    """The front page's own order (see homeOne in app.jsx): Indian stories by feed_rank, newest first among equals."""
    rows = [r for r in rows if (r.get("lang") or "en") == "en" and r.get("region") != "World" and r.get("topic") not in skip_topics]
    rows = sorted(rows, key=lambda r: r.get("published_at") or "", reverse=True)
    return sorted(rows, key=lambda r: -(r.get("feed_rank") or 0))[:n]


def story_list(rows):
    return "<ol style=\"list-style:none;margin:0;padding:0\">%s</ol>" % "".join(
        '<li style="padding:12px 0;border-top:1px solid #D8D3C6"><h3 style="font:600 18px/1.3 \'Source Serif 4\',Georgia,serif;margin:0 0 2px">%s</h3>%s</li>'
        % (link("/story/%s" % e["id"], e.get("title") or ""),
           _SMALL % ("%s &middot; %s" % (esc(e.get("topic") or ""), esc(counts_text(e)))))
        for e in rows)


def page_body(h1, intro, *blocks):
    """The text of one page, for readers and crawlers that see it before (or without) JavaScript."""
    return _WRAP % ("".join([nav_html(), _H1 % h1] + [_P % p for p in intro] + list(blocks)))


def section(title, inner):
    return _H2 % esc(title) + inner


def sources_table(sources):
    out = []
    for k, label in SIDES:
        rows = [s for s in sources if s.get("lean") == k]
        out.append(section("%s (%d)" % (label, len(rows)), "<ul>%s</ul>" % "".join(
            "<li><strong>%s</strong> %s%s</li>" % (esc(s["name"]),
                                _SMALL % esc(" · ".join(x for x in (s.get("label"), s.get("owner"), "Hindi" if s.get("language") == "hi" else "") if x)),
                                _P % esc(s["rationale"]) if s.get("rationale") else "")
            for s in rows)))
    return "".join(out)


def breadcrumb(site, *trail):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": site + p} for i, (n, p) in enumerate(trail)]}


def set_body(shell, body, extra_ld=None):
    """Put `body` where the loading skeleton is, keeping the two markers everything else depends on."""
    import json
    if extra_ld:
        ld = json.dumps(extra_ld, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        shell = shell.replace("</head>", '<script type="application/ld+json">%s</script>\n</head>' % ld, 1)
    head, rest = shell.split('<div id="root">', 1)
    _, tail = rest.split('<script src="/static/app.js"></script>', 1)
    return head + '<div id="root">' + body + '</div>\n<script src="/static/app.js"></script>' + tail


def topic_file(name):
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def story_path_quote(s):
    return quote(str(s), safe="")
