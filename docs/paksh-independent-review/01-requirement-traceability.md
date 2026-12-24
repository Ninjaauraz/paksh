# 01 Requirement traceability

Status words are the ones in the brief. "Local" means proven on this computer, not on paksh.news.

| Requirement | Where | Evidence and tests | Status | Outstanding |
|---|---|---|---|---|
| Bias bar counts distinct publishers; AI never sets a rating | `analyze.py`, `sources.py` (both unchanged from main) | `test_browser`, `test_static_pages`, no diff in rating files | VERIFIED | |
| Publishing survives a refused, cut-off or repeated attempt | `export_static.py` | `test_publish_recovery` (17), `test_phase30cg_export_lock` | PARTIALLY VERIFIED | First real cycle must be watched |
| Failed and paused feeds are told apart | `feed_health.py`, `paksh.bat` | `test_feed_health`, 03 | VERIFIED | |
| One job at a time | `runlocked.py` | `test_lock_release`, `test_phase25b_pipeline_interlock`, `test_publish_recovery` 12-15 | VERIFIED | |
| Fresh backup, restored | `backup_db.py`, `tools/restore_test.py` | 04 | VERIFIED | |
| Backup off this PC | `offsite_backup.py` | 25 checks against a stand-in server | BLOCKED | Needs your storage account |
| Honest story dates | `static_pages.py`, `database.py` | `test_static_pages`, 05 | VERIFIED | |
| 31 pairs reviewed | `tests/data/story_pairs.json` | 06 | VERIFIED | Mixed stories remain |
| Story 30931 withheld | `editorial.py`, `editorial_holds.json` | `test_editorial`, full-build scan (10) | VERIFIED locally | Still live until deployed |
| Review flags for sensitive stories | `editorial.py` | `test_editorial` 9-15 | PARTIALLY VERIFIED | Word rules, English only |
| Two Hindi views | `static/app.jsx` | `test_browser`, 08 | VERIFIED | Native editor's reading |
| 61 mixed-script headlines | `hindi_text.py`, `hindi_corrections.json` | `test_editorial` 16-21 | VERIFIED | Native editor's reading |
| Damaged Hindi summaries | `hindi_text.py` | 7 of 133 repaired | PARTIALLY VERIFIED | 126 need rewriting |
| Fast on a phone | `front.json`, topic files, search files | `tools/bench.py`, 09 | PARTIALLY VERIFIED | Four of five pages meet 2.5 s; search is 3.6 s |
| Search in both languages | `static/app.jsx` | `tools/search_check.py`, `test_search_client_side`, 11 | VERIFIED | Hindi names of publications |
| 124 publication pages | `static_pages.py` | `tools/audit_site.py`, 10 | VERIFIED | |
| Sitemap, real 404, structured data | `export_static.py` | `tools/audit_site.py`, `test_static_pages`, 10 | VERIFIED locally | Check on the live host |
| Sign-in, saved, follows, Lens, preferences | `static/app.jsx` | `test_accounts` 1-19 with a stand-in service | PARTIALLY VERIFIED | Real email code not tested |
| Contact form | `static/app.jsx` | `test_accounts` 20-23 with a stand-in service | PARTIALLY VERIFIED | One real message by you |
| Contact and corrections addresses | `contact_settings.json` | `test_static_pages`, `test_accounts` 24 | BLOCKED | Mailboxes not confirmed |
| Consent before analytics | `static/app.jsx` | `test_browser` | VERIFIED | |
| Comparison cards, share fallback | `static/app.jsx` | `test_browser`, `test_accounts` 25 | VERIFIED | Real phone share menu not tested |
| Works in Chromium, Firefox, Safari's engine | `static/` | `test_browser` in each, 11 | VERIFIED | Real iPhone not tested |
| Phone, tablet, desktop in both languages | `static/` | 12 | VERIFIED | |
| Advertising or marketing | | excluded by the brief | NOT APPLICABLE | |
| Hindi pages with their own addresses | | 08 | NOT IMPLEMENTED | Owner decision |
| Cleaning 10,015 orphan reports | | needs a live database change | NOT IMPLEMENTED | Owner decision |
