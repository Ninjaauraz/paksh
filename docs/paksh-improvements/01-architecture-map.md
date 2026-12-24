# 01 Architecture map

```
RSS feeds + GDELT -> ingest.py / gdelt_source.py -> paksh.db (SQLite)
paksh.db -> cluster.py (group) -> analyze.py (summary, framing) -> paksh.db
paksh.db -> export_static.py + static_pages.py -> _site.building -> _site -> git push -> Vercel -> readers
```

| Built file | Used by | Notes |
|---|---|---|
| `data/front.json` (new) | first load of the front page | about 69 KB compressed, one eighth of `events.json` |
| `data/events.json` | feed | newest 1,500 stories, loads after the front page is on screen |
| `data/search-index.json` + `-older.json` (new) | search | newest 3,000 first, the rest behind it; replaces a 5.5 MB download |
| `data/events/<id>.json` | story page | gains `first_report_at` and a date per report |
| `data/topics/<slug>.json`, `data/outlets/<id>.json` (new) | topic and publication pages | |
| `data/freshness.json` | "Last updated", monitoring figures | gains last check, publications heard from, per-language times |
| `story/`, `topic/`, `section/`, `source/` (new), `storyline/` (new), hub pages | readers, search engines | full text in the HTML |
| `app.html` (new) | private screens | marked noindex |

## Rules kept
One vote per publisher; no AI decides lean; static files only; absolute `/data/...` addresses; `<div id="root">` and `<script src="/static/app.js"></script>` remain the exporter's two split markers; English and Hindi everywhere.
React is no longer loaded by separate tags. The build puts the same two pinned files at the start of `app.js`.
