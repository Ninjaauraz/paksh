# 02 Independent findings

## The 36 earlier findings, checked again
"Holds" means the claim was true and the change works. "Qualified" means the claim was too strong or the change was incomplete.

| ID | Result | What the second look showed |
|---|---|---|
| P0-1 Publishing | **Qualified** | Mixed a technical failure with a deliberate pause. The first fix could also leave a mixed site after a power cut. Both corrected (03) |
| P1-13 Job lock | Holds | Exports started by hand still took no lock. Corrected |
| P1-1 "Today" on old news | Holds | |
| P1-2 No health check | Holds | Now also reports a half-finished publish |
| P1-3 Missing dates | **Qualified** | It repaired the output, not the cause, which was still creating undated stories. Future dates were also shown. Both corrected (05) |
| P1-4 Real 404 | Holds locally | Must be checked on the live host |
| P1-5 Front page readable | Holds | |
| P1-6 Coverage-gap wording | Holds | |
| P1-7 Four named numbers | Holds | |
| P1-8 One missing file | Holds | |
| P1-9 Setup screen | Holds | |
| P1-10 Outside icons | Holds | |
| P1-11 Old backup | **Now done** | Fresh backup taken and restored (04). A copy off this PC still needs your account |
| P1-12 Story 30931 | **Now done** | On hold. Eight sister stories need your decision (07) |
| P2-1 Long report lists | Holds | |
| P2-2 Search | **Qualified** | Any punctuation in a query ("U.S. tariffs, India!") gave no results; publication names were not found. Both corrected (11) |
| P2-3 Slow phones | **Qualified** | The earlier before-and-after figures compared the live site with this PC, so they prove nothing. Re-measured fairly (09) |
| P2-4 Empty ad frames | Holds | |
| P2-5 Contrast | Holds | |
| P2-6 Dialog keyboard use | Holds | |
| P2-7 Page language | Holds | |
| P2-8 Field names | Holds | |
| P2-9 Logos, repeats | Holds | |
| P2-10 31 pairs | **Now reviewed** | One by one (06). No rule changed |
| P2-11 Publication pages | Holds | 124 pages, checked by content (10) |
| P2-12 Placeholder address | Holds | Addresses now appear only once confirmed |
| P2-13 Test isolation | **Qualified** | Four test files still made read-only calls to the real account service. Now cut off (11) |
| P2-14 Hindi addresses | Deferred | Needs your decision (08) |
| P2-15 61 Hindi headlines | **Now done** | 59 corrected, 2 shown in English (08) |
| P2-16 Hindi hides stories | **Now done** | Two views, as you decided (08) |
| P3-1, P3-2, P3-3 | Hold | |
| P3-4 Orphan rows | Deferred | Harmless to readers. Removing them means changing the live database, which was not allowed |
| P3-5, P3-6 | Hold | |

## New problems found in this review
| # | Severity | Problem | State |
|---|---|---|---|
| N1 | High | Power cut during publishing could destroy the only good copy of the site | Fixed |
| N2 | High | Re-analysing a story erased its date | Fixed |
| N3 | Medium | 4,562 reports dated later than their collection | Fixed at export |
| N4 | Medium | Search engines were given Paksh's processing time as the publication date | Fixed |
| N5 | Medium | Hand-started exports could overlap with the loop | Fixed |
| N6 | Medium | Search failed on punctuation | Fixed |
| N7 | Medium | Topic pages downloaded the whole topic, up to 7.5 MB (1.2 MB or more compressed) | Fixed: newest 60 first, rest on request |
| N8 | Medium | Story 30940 contains two unrelated reports naming a private person | Owner decision (07) |
| N9 | Medium | 11 of the 31 look-alike pairs involve stories that mix several events | Open (06) |
| N10 | Low | 126 Hindi summaries still have damaged words | Open (08) |
| N12 | Medium | Story pages had no links to the original reports in their first HTML, only inside JavaScript | Fixed: up to 8, one per publication |
| N13 | Low | Stories whose reports carry no date were given Paksh's processing date in structured data | Fixed: no date is claimed |
| N14 | Low | Saved, Account and Lens pages used buttons instead of real links | Fixed |
| N15 | Low | Hindi Coverage Gaps described the old rule; search said "no stories" while still loading | Fixed (12) |
| N16 | Low | A failed topic picture left a large empty box | Fixed (12) |
| N17 | Low | A topic briefly showed the wrong number of stories while opening | Fixed |
| N18 | Low | Front page keeps a slow phone's processor busier, and language switching is slower than on main | Open, measured in 09 |
| N11 | Low | A 0-byte failed backup from 24 September sits among the good ones | Left in place |
