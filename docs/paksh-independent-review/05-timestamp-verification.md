# 05 Story dates

Checked on a copy of the database: 16,223 stories that can be published.

## What was wrong
`published_at`, the time readers see, was empty for **12,488** stories. The cause is one missing column: when a story is recounted or re-analysed, `database.get_event_articles()` did not read the reports' publication time, so the new analysis was saved with no date. This was still happening: 3,614 of the 7,455 stories re-analysed since 25 September have it. It is fixed at the source, so new cycles will store the date.

## What the recovered dates are
| Stories | Result |
|---|---|
| 12,331 | exact time recovered from their reports |
| 149 | day only, because the reports give no time |
| 8 | no linked reports, so no date. The page says the date is not known. None is invented |

The date is worked out **at export** from the reports. The database is not changed. Checked with two complete, separate exports: all 16,222 story pages and data files came out identical, dates included. Only 14 files differed: news feeds, freshness, page order and similar lists that depend on the time of the build.

## Which time means what
| Name | Meaning | Where it is used |
|---|---|---|
| `first_report_at` | publication time of the earliest report | `datePublished`, news sitemap |
| `published_at` | publication time of the newest report | the time on cards and pages, ordering, `dateModified`, sitemap `lastmod` |
| `fetched_at` | when Paksh collected a report | upper limit for that report's date; never shown as news time |
| `created_at` | when Paksh made or last re-made the story | never shown as news time |
| `built_at` | when the site was exported | "site built" line only |

There is no reliable stored "last material update", so the site does not claim one. `published_at` means "newest report" and nothing more.

## Two further errors found and fixed
1. **Future dates.** 4,562 reports in 1,128 stories claimed a publication time later than the moment Paksh collected them (735 by under 5.6 hours, which looks like Indian time labelled as UTC; 1,515 by more than a day). A report's date is now never later than its collection time.
2. **Structured data used Paksh's own processing time** as the publication date. It now uses the reports.

About 240 oddly written dates cannot be read and are ignored. All stored times are UTC and are shown in Indian time.

## Cross-check
Of 3,735 stories that already had a stored date, the recalculated one matches in 3,733.
