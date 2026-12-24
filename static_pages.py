"""
static_pages.py - the parts of the static build that make each page readable on its own and dates truthful.

Used only by export_static.py. Pure functions: they take rows and return data or HTML. No AI, no network, and
nothing here can change a bias count - coverage numbers are read exactly as stored.
"""
import html as _html
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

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


def utc_z(iso):
    """This project stores naive UTC. Anything read by a search engine must say so."""
    t, _ = parse_when(iso)
    return t.replace(microsecond=0).isoformat() + "+00:00" if t else None


def load_report_dates(conn):
    """{event_id: {url: published}} for every clustered article. One pass, read-only."""
    out = defaultdict(dict)
    for eid, url, pub in conn.execute("SELECT event_id, url, published FROM articles WHERE event_id IS NOT NULL"):
        out[eid][url] = pub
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
        when = parse_when(e.get("published_at") or e.get("created_at"), now)[0]
        if when and now - when <= timedelta(days=2) and e.get("title"):
            rows.append((when, "<url><loc>%s/story/%s</loc><news:news><news:publication><news:name>Paksh</news:name>"
                         "<news:language>en</news:language></news:publication><news:publication_date>%s</news:publication_date>"
                         "<news:title>%s</news:title></news:news></url>" % (site, e["id"], utc_z(when.isoformat()), esc(e["title"]))))
    if not rows:
        return ""
    rows.sort(key=lambda r: r[0], reverse=True)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + "\n".join(r[1] for r in rows[:limit]) + "\n</urlset>\n")


# ------------------------------------------------------------------ search index
def search_index(rows, outlets):
    """Compact rows for in-browser search; a fraction of the full archive. Publications are numbers into `outlets`."""
    pos = {n: i for i, n in enumerate(outlets)}
    out = []
    for e, names in rows:
        lc = e.get("lean_counts") or {}
        out.append([e["id"], e.get("title") or "", e.get("title_hi") or "", e.get("topic") or "", e.get("region") or "",
                    e.get("lang") or "en", (e.get("published_at") or e.get("created_at") or "")[:16],
                    [lc.get("left", 0), lc.get("center", 0), lc.get("right", 0), e.get("international", 0) or 0],
                    sorted(pos[n] for n in names if n in pos)])
    return {"fields": ["id", "title", "title_hi", "topic", "region", "lang", "date", "counts", "outlets"],
            "outlets": list(outlets), "rows": out}


SEARCH_FIRST = 3000


def split_index(index, first=SEARCH_FIRST):
    """Newest rows first, the rest in a second file, so results appear before everything has downloaded."""
    rows = sorted(index["rows"], key=lambda r: r[6], reverse=True)
    return dict(index, rows=rows[:first], older=len(rows) > first), dict(index, rows=rows[first:])


def front_rows(rows, per_region=60):
    """The stories the front page can show (India and World, best-ranked first), plus the newest one for the
    'last updated' line. Counted per language, because the Hindi view shows only stories covered mainly in Hindi. About a tenth of events.json; the app fetches the full feed afterwards."""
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


# ------------------------------------------------------------------ readable HTML
_WRAP = ('<main style="max-width:60rem;margin:0 auto;padding:22px 1.25rem 48px;'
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
            "<li>%s %s</li>" % (link("/source/%s" % s["id"], s["name"]),
                                _SMALL % esc(" · ".join(x for x in (s.get("label"), s.get("owner"), "Hindi" if s.get("language") == "hi" else "") if x)))
            for s in rows)))
    return "".join(out)


def outlet_page(s, recent, n_stories):
    facts = [("Rating", s.get("label")), ("Confidence in the rating", s.get("confidence")),
             ("Status", s.get("review_status")), ("Last reviewed", s.get("last_reviewed")),
             ("Owner", s.get("ownership") or s.get("owner")),
             ("Language", "Hindi" if s.get("language") == "hi" else "English"), ("Website", s.get("website"))]
    body = "<ul>%s</ul>" % "".join("<li><strong>%s:</strong> %s</li>" % (esc(a), esc(b)) for a, b in facts if b)
    blocks = [body]
    if s.get("rationale"):
        blocks.append(section("Why this rating", _P % esc(s["rationale"])))
    if recent:
        blocks.append(section("Recent stories that include %s" % s["name"], story_list(recent)))
    return page_body(esc(s["name"]), ["Ratings describe the publication, not any single article. They are assigned by editors "
                                      "using a published rubric and are never set by AI. %s appears in %d stories on Paksh."
                                      % (esc(s["name"]), n_stories)], *blocks)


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
