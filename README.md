# पक्ष · Paksh

**See every side of India's news.** Paksh is a Ground News-style media
transparency platform built for India. It reads the same news event across many
outlets — English and Hindi — and shows how each side of the spectrum
(**Left · Centre · Right**) covers it: a neutral bullet brief, a bias
distribution, how each side framed it, and the **Blindspots** — stories one side
is barely covering, so you never miss what the other side is (or isn't) saying.

Runs on free tiers. Summaries come from a pool of free providers, with a plain extract as fallback.

## Where things live (for developers)

The Python files in the project **root** are the pipeline: data flows
`ingest.py` → `cluster.py` → `analyze.py` → `export_static.py` (which builds the static
site into `_site/`). Shared modules that everything imports — `database.py`, `sources.py`
(the editorial outlet + lean roster), `feeds.py`, `lean_scoring.py` — also live in root and
must stay there. The always-on loop is `live.py`; nightly jobs run via the `*_scheduled.bat`
files. **Read `CLAUDE.md` first** — it holds the architecture, the hard invariants, and a
fragile coupling between `static/index.html` and `export_static.py`. Run-by-hand tools are
documented in **`MAINTENANCE.md`**. The front-end lives in `static/` (self-hosted React in
`static/vendor/`, no CDN). Obsolete one-off scripts sit in **`archive/`** and are not used.

## What's inside (V2)

- **Top Stories feed** — image cards with a dominant-lean callout ("67% Centre · 9 sources") and a bias bar.
- **Blindspot feed** — stories one side is barely covering (the "burst your bubble" view).
- **Topic filters** — Politics, Economy, International, Sports, and more.
- **The Prism (per story)** — neutral brief, bias breakdown, a Left/Centre/Right toggle, per-outlet framing, notable language, divergence & omissions.
- **English + Hindi** — clustered together by event.

## Run it (Windows, PowerShell)
```powershell
.\paksh.bat help
```
`status`, `preview`, `export`, `backup`, `test` and `cycle` never publish. `live` publishes every 3 hours and asks first.
Full guide: [docs/paksh-improvements/15-operational-guide.md](docs/paksh-improvements/15-operational-guide.md).

First time on a computer: `py -m pip install -r requirements.txt`, install Node.js, copy `ai_keys.example.env` to
`ai_keys.env` and paste your keys there. Tests in a real browser also need `py -m pip install playwright` and
`py -m playwright install`; without them those tests say SKIPPED.

## How it works
```
ingest.py    →   cluster.py + analyze.py       →   export_static.py
(RSS + GDELT)    (group, brief, topic,              (writes the static site in _site/,
                  per-side framing. Lean from        served by Vercel)
                  YOUR sources.py, not the AI.)
        \             |                              /
         \            v                             /
          ------>   paksh.db (SQLite)  <-----------
```
Blindspots and dominant lean are computed from the lean of each publisher
covering a story — pure maths, not AI opinion.

## Where "lean" comes from (important)
Lean is a property of the publisher, set by YOU in `sources.py` — never guessed
by the AI. Shipped values are placeholders reflecting commonly-cited perceptions;
they're contested. Review them and ground them in citable sources before
publishing. Note: US-style Left/Centre/Right maps imperfectly onto India.

## Make it yours
- Outlets & lean: `sources.py`
- Cost cap & model: `MAX_EVENTS_PER_RUN` / `MODEL` in `analyze.py`
- Blindspot thresholds: `compute_blindspot()` in `database.py`
- Topics: `TOPICS` in `analyze.py`

## Cost
Gemini free tier ~1,500 requests/day — far more than Paksh uses. (Free tier may
use prompts for training; fine for public news text.)

---
Built step by step. Run it, break it, change it — that's how you learn it.
