# 03 Issue register

P0 stops the product, P1 misleads or blocks readers, P2 harms quality, P3 polish.
Status: Fixed (on the branch, not live), Partial, Deferred, Blocked, Kept.

| ID | P | Issue and evidence | Part | Cause | Change | Checked by | Risk | Status |
|---|---|---|---|---|---|---|---|---|
| P0-1 | P0 | Four update cycles in a row failed on 24-25 Nov (the month-long gap after that was a deliberate pause) | `export_static.py` | Windows refused the final folder swap; holder not proven | copy into place when refused; log child output | `test_phase30cg_export_lock` | low | Fixed; first live run still to be watched |
| P1-13 | P1 | Job lock could crash a job or be left behind when another process was reading it, so the always-on loop could wait for itself | `runlocked.py` | Windows refuses to delete an open file; one place crashed, another ignored it | retry up to 2 s, warn if still refused | `test_lock_release`, `test_launch_path_hardening` 16 times | low | Fixed |
| P1-1 | P1 | "Today" and "most covered today" on month-old news | front page | label ignored dates | Indian-day rules, pause notice | `test_reader_ui`, `test_browser` | low | Fixed |
| P1-2 | P1 | Nobody told that updates had failed | operations | no single health check | `feed_health.py`, `paksh.bat status`, pause mode | `test_feed_health` | low | Fixed |
| P1-3 | P1 | 12,509 stories had no publication date; time shown was Paksh's own | exporter | older analysis paths | filled from reports at export | `test_static_pages` | low | Fixed |
| P1-4 | P1 | Unknown addresses answered 200 | hosting rules | catch-all rewrite | real 404 page | `test_static_pages` | medium: check live | Fixed |
| P1-5 | P1 | Front page HTML had no news in it | exporter | app-only page | headlines, links and text in HTML | `test_static_pages` | low | Fixed |
| P1-6 | P1 | "Not covering: Left" sounded like proof | Coverage Gaps | wording | detected wording, five states, limits | `test_reader_ui` | low | Fixed |
| P1-7 | P1 | Reports, publications and votes were mixed | story | counted articles | four named numbers | `test_reader_ui` | low | Fixed |
| P1-8 | P1 | One missing data file blanked the site | app | all-or-nothing load | only the feed is essential; retry | `test_browser` | low | Fixed |
| P1-9 | P1 | Setup screen covered the first visit | app | opened by itself | one dismissible line | `test_browser` | low | Fixed |
| P1-10 | P1 | Source icons from google.com revealed which story was open | app | outside favicons | initials | `test_reader_ui` | none | Fixed |
| P1-11 | P1 | Only local, old backup (15 Oct) | operations | off-machine step never done | documented | n/a | n/a | Blocked: needs owner's storage account |
| P1-12 | P1 | Story 30931 repeats serious allegations about a named person | content | source reports | flagged | n/a | reputational | Owner decision |
| P2-1 | P2 | All reports listed at once, no filters | story | | 12 at a time, five filters | `test_browser` | low | Fixed |
| P2-2 | P2 | Search downloaded 5.5 MB and did not rank | search | full archive | compact index, ranking, filters | `test_search_client_side`, `test_reader_ui` | low | Fixed |
| P2-3 | P2 | Slow first load on phones | app | whole feed first, scripts blocked text | `front.json`, page text stays visible | `tools/measure_pages.py` | medium | Fixed; see 12 for what misses target |
| P2-4 | P2 | Empty ad frames; ad consent with no ads | app | | removed | `test_browser` | none | Fixed |
| P2-5 | P2 | Low-contrast grey text | styles | | darker text, bar colours unchanged | contrast check, 0 failures on 10 pages | none | Fixed |
| P2-6 | P2 | Dialogs could not be used by keyboard, worst in Safari | app | no focus handling | focus kept inside, Escape closes | `test_browser` in three engines | low | Fixed |
| P2-7 | P2 | `<html lang>` always "en" | app | | follows language | `test_browser` | none | Fixed |
| P2-8 | P2 | Form fields and search had no accessible name | app | | named | page check | none | Fixed |
| P2-9 | P2 | Logos used as story pictures; repeated reports; empty headlines | exporter | feeds | ignored or dropped at export | `test_static_pages` | low | Fixed |
| P2-10 | P2 | Near-duplicate stories (31 pairs) | grouping | thresholds | folded on Coverage Gaps | `test_reader_ui` | | Partial by choice, see 07 |
| P2-11 | P2 | No publication pages | sources | | 124 pages from real data | `test_static_pages` | low | Fixed |
| P2-12 | P2 | Placeholder corrections address | contact | | removed; form is used | `test_reader_ui` | none | Partial: owner to give an address |
| P2-13 | P2 | Tests could reach the live database | tests | default folder | `run_tests.py` isolates every test | runner | none | Fixed |
| P2-14 | P2 | Hindi is not separately indexable | SEO | one address | documented | | | Deferred: owner decision |
| P3-1 | P3 | Large empty frame when the lead has no picture | front page | | no frame, or thin band | screenshots | none | Fixed |
| P3-2 | P3 | Small tap targets (15px) | header, footer | | 24px minimum | page check | none | Fixed |
| P3-3 | P3 | Two "new here" boxes | front page | | one at a time | screenshots | none | Fixed |
| P3-4 | P3 | Orphan article rows (10,015), 15 empty events | database | old rebuilds | reported only | | | Deferred |
| P3-6 | P3 | "Widely covered" shown on a story with two votes | front page | label had no minimum | needs five votes, otherwise "Lead story" | `test_reader_ui` | none | Fixed |
| P2-15 | P2 | 61 Hindi headlines contain letters of another script | writing step | AI provider slip | listed by `data_quality_report.py` | report | needs rewriting by the provider or a person | Deferred |
| P2-16 | P2 | Hindi view hides stories covered mainly in English | app | June decision | stated on Coverage Gaps | n/a | editorial | Owner decision |
| P3-5 | P3 | README described an old setup | docs | | corrected start section | read through | none | Fixed |

Kept because it is already strong: one-vote-per-publisher arithmetic, editor-set ratings, static hosting, security headers, consent-gated analytics, job interlock, balanced sampling for framing, share-card generator.
