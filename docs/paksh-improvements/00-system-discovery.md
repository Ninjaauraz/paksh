# 00 System discovery

Work happened in a separate copy of the project (`C:\paksh_project\paksh-improvements`, branch `paksh-improvements`). The live folder, the live database on `D:\Paksh_Data` and paksh.news were only read.

| Area | What exists |
|---|---|
| Collection | `ingest.py` (RSS), `gdelt_source.py` (GDELT), driven by `live.py` every 3 hours |
| Database | SQLite `paksh.db`: 912,447 articles, 28,958 events, 16,247 publishable stories (copy taken for this work) |
| Grouping | bge-m3 vectors + tuned thresholds in `cluster.py`; `consolidate.py` merges by hand only |
| Writing | `analyze.py`: neutral summary and per-side framing, through a free provider pool with an extractive fallback |
| Lean labels | `sources.py` + `verified_registry.py`, set by editors. 124 rated publications: 20 Left, 86 Centre, 18 Right |
| Site | `export_static.py` writes `_site/`; React 18 self-hosted, one file `static/app.jsx`; Vercel serves it |
| Accounts | Supabase email code sign-in: saved stories, reading history |
| Contact | Formspree |
| Watching | `verify_fresh.py`, `check_scheduled_health.py`, `site_watch.py` (GitHub Action), now `feed_health.py` |

## State found
- The newest build on paksh.news is from 24 Nov 2026. The last five update cycles (24-25 Nov) failed at the final step, and all three Windows scheduled tasks are disabled.
- A finished build was left in `_site.building` in the live folder. It was not touched.
- The last managed backup is from 15 October. Off-machine backup is written but has never been switched on.
- 82 test files existed with no single way to run them safely; by default they resolve to the live database.
