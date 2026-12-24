# 11 Search discoverability

| Item | State |
|---|---|
| Readable text in HTML | front page, stories, topics, sections, publications, storylines, hubs |
| Title, description, canonical | one per page; no two pages share a canonical |
| Unknown addresses | real 404 (`noindex`) |
| Structured data | NewsArticle on stories with timezone dates in order; breadcrumbs elsewhere |
| Sitemap | every address in it opens (over 16,400 checked) |
| News sitemap | new; last two days only; not written while updates are paused |
| Private screens | `noindex` and blocked in robots.txt |
| Language | no hreflang, because there is one address per page (see 09) |
| Address changes | none: every old address still works |

Google's guidance used: [Article markup](https://developers.google.com/search/docs/appearance/structured-data/article) (dates with timezone), [byline dates](https://developers.google.com/search/docs/appearance/publication-dates) (visible and structured dates should agree), [localized versions](https://developers.google.com/search/docs/specialty/international/localized-versions), [spam policies](https://developers.google.com/search/blog/2024/03/core-update-spam-policies). The two-day news sitemap rule was confirmed only through a [community thread quoting Google](https://support.google.com/webmasters/thread/124280332/sitemap-lastmod-and-publication-date?hl=en).

**Risk:** Google treats large volumes of automated pages made mainly to rank as abuse. Paksh pages carry real comparison data, but about 16,000 automated summaries is a real exposure. Nothing here guarantees Google News or Discover.

## Search Console checklist (owner)
1. Confirm paksh.news is verified.
2. After deployment submit `https://paksh.news/sitemap.xml`; add `news-sitemap.xml` once updates are running.
3. Use URL Inspection on the front page, one story, one publication page.
4. Look at Pages > Not indexed after two weeks. A rise in "Not found (404)" is expected: those addresses used to answer 200 wrongly.
