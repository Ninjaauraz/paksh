# 16 Testing results

All tests used a copy of the database, with AI keys removed. Nothing touched live data.

| Run | Result |
|---|---|
| Before any change, no database copy | 82 files: 70 passed, 12 failed |
| Same, with a database copy | 3 failed: two had expired dates, one tested the computer itself |
| Full suite on the final code | **87 files, 87 passed, 0 failed, 130 s** |
| Reader journey in Chromium, Firefox, WebKit | passed in all three |
| Final export from the final code | finished without error; page checks and all three browsers passed on it |

New files: `test_browser.py`, `test_reader_ui.py`, `test_static_pages.py`, `test_feed_health.py`, `test_lock_release.py`, plus the runner `run_tests.py`.

Older tests changed because the behaviour changed on purpose: search source, Support button, story note wording, the 404 rule, form label, story export lock. Each still tests the rule, not just the new text.

## One failure worth knowing about
A later full run gave 85 of 86: `test_launch_path_hardening` failed on a lock file. It was an old, real fault, not chance (P1-13). After the fix that test passed 16 times in a row.

## Skipped inside passing files
Six files skip checks that need a running Supabase database table or local Ollama: `test_phase22`, `test_phase27`, `test_phase43`, `test_phase6a`, `test_phase6b`, `test_pdi`. Those checks were **not** run. Supabase answered 404 for those tables.

## Faults the new tests or the review caught in my own work
- Exporter crash from a name clash.
- Search and conditional page-title code that would have failed at run time.
- Safari dialog keyboard handling.
- Monitoring figure counted 69 publications instead of 124.
- The small front-page file ignored Hindi.
- "Widely covered" on a two-vote story.
- An invented policy sentence on the Support page, removed.

## Not tested
Real sign-in, real form submission, the live site with this code, screen readers, real phones, interaction delay, load testing (excluded by the brief).
