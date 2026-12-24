# 06 Data quality audit

Tool: `py data_quality_report.py` (reads only). Base: 16,247 publishable stories. Nothing was deleted, merged or re-rated.

| Finding | Count | Examples | Handling |
|---|---|---|---|
| Empty headline | 24 | | hidden at export |
| No stored publication date | 12,509 | | filled at export from the reports (12,480) |
| No picture | 8,362 | | no frame shown on the lead |
| Outlet logo used as a story picture | 105 stories, 11 pictures | | ignored at export |
| Same report listed twice in a story | 101 of the newest 1,500 | | repeat dropped at export |
| Hindi title without Hindi script | 1 | 15554 | owner review |
| English title in Hindi script | 1 | 9487 | owner review |
| Hindi headline with foreign letters inside a word | 61 | 31357, 31107, 31149, 30491 | owner review; a translation slip by the AI provider |
| Identical headlines | 63 | | report only |
| Near-duplicate stories | 31 pairs, 32 stories | Nvidia CEO 31154, 30931, 30796, 30719, 30604, 31257; Rahul Gandhi 30094/29737; Cyclone Akvan 30189/29736; Kal Bhairav 31175/30633 | folded together on Coverage Gaps only |
| Very large story | 2 | 30931 (179 reports, 66 publications), 30100 | report only |
| Articles pointing at a missing event | 10,015 | | report only, invisible to readers |
| Events with no articles | 15 | | report only |
| Summary says details were not provided | 366 | | kept: it is honest |

**Needs the owner's eyes:** story 30931 repeats serious personal allegations about a named person. The summary comes from the collected reports, but it should be read by a person before the site is promoted.
