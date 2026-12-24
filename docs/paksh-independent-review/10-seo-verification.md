# 10 Search engine readiness

`py tools/audit_site.py` opens every address in the sitemap through the same routing rules Vercel uses and reads the page itself, not just its status code. Everything here was checked on this computer, not on paksh.news.

## Result on the final build
| Check | Result |
|---|---|
| Addresses in the sitemap | 16,411, none repeated: 16,222 stories, 124 publications, 32 storylines, 13 sections, 10 topics, 10 other pages |
| Missing title, description, canonical address, main heading or language | 0 |
| Broken structured data, near-empty pages | 0 |
| Story pages without links to original reports | 0 |
| Repeated descriptions | 0 |
| Repeated titles | 28 titles over 56 pages (see limits) |
| Story pages missing from the sitemap, or the reverse | 0 |
| Story 30931 found anywhere | No |

## The questions in the brief
| Question | Answer |
|---|---|
| Are the 124 publication pages real? | Yes. Each has its own title, description, rating, ownership, story count and links to recent stories |
| Do sitemap addresses lead to the right content? | Yes, all of them, checked by content |
| Do wrong addresses answer 404? | Yes, with a page asking search engines not to list it. The old site answered 200 for some |
| Is the withheld story anywhere? | No: not in its page, lists, search files, topics, publication pages, sitemaps, feeds or cards |
| Are private screens hidden? | Yes. Sign-in, account, saved and settings are marked "do not list" and are not in the sitemap |
| Will it work on Vercel? | The generated rules are the ones tested here. The live host itself still needs the checks in 13 |

## Fixed in this review
- **Story pages had no links to the original reports in the page search engines first receive.** They were only added by JavaScript. Each page now lists up to 8, one per publication.
- Eight stories whose reports carry no date no longer claim one. The other dates are the first and latest report, never Paksh's processing time.
- The front page and topic pages now start with the same lead story the app shows, so readers and search engines see the same thing.

## Known limits
- 56 pages share a title with one other page. Some are a topic and a section with the same name, such as "Economy | Paksh". The rest are stories with identical headlines (06).
- Hindi has no addresses of its own, so search engines see the English version (08).
- Many report links go through Google News, because that is the address the feed supplied.
- Google News inclusion and rankings are Google's decision and cannot be promised.
