# 09 Hindi and English review

- Page language follows the reader (`<html lang>`), in this order: `?lang=` in the link, saved choice, Hindi browser, English.
- Shared links carry `?lang=hi` when the page is being read in Hindi. Numbers, filters, notices, share cards and errors exist in both languages.
- Search ignores nukta and accent differences.
- 1 Hindi title of 16,247 has no Hindi script (15554); 61 have letters of another script inside a word (for example 31357). Run `py data_quality_report.py` for the list.

## For a native Hindi editor to decide
I did not change these; they are editorial.

| Term | In use | Alternative |
|---|---|---|
| Left | वाम | वामपंथी |
| Centre | केंद्र (can also mean the central government) | मध्यमार्गी |
| Right | दक्षिण (can also mean south) | दक्षिणपंथी |
| Coverage gap | see Coverage Gaps page | |

Please also read: the welcome line, the paused notice, the numbers sentence on a story, the gap sentence, the consent line and the filter labels.

## Limit
Search engines see the English page. `?lang=hi` is the same address with a setting, so Hindi text is not separately indexed. Google recommends separate addresses per language; that would double about 16,000 pages, so it is left as an owner decision.
