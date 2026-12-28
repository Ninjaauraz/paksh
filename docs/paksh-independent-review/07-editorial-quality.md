# 07 Editorial safeguards

## Ten stories withheld by editorial decision
Since 24 December 2026, on the owner's decision: 30931, 31154, 30719, 30604, 30796, 31257, 30652, 29506, 29491 and 30940. The database is unchanged. Each hold is one entry in `editorial_holds.json`; the exporter leaves the story out of everything it builds.

**The reasons are kept in a private editorial record outside this repository.** Read it before releasing anything. This repository is public: when you hold or release a story, write only "Editorial decision" as the text, and put the reason in the private record.

**A hold also follows the reports.** If a story is rebuilt under a new number, it stays held when half or more of its reports, and at least three, are the same. The file keeps fingerprints of the links, not the links. 30652 has only 2 reports, so check for it by hand after a regrouping.

**Covered by a hold:** front page, story page and data, search (new and old), topics, sections, publication pages, coverage gaps, storylines, both sitemaps, RSS, share pictures, and the structured data. Result of the check on the full build: see 10.

### To release one story
1. Read the private record and the reports, and correct what it names.
2. `.\paksh.bat release <number> "Editorial decision"`, and enter who checked what in the private record.
3. `.\paksh.bat export`, then look at it with `.\paksh.bat preview`.
4. Publish as usual. The release stays recorded in the same file.

Release one at a time. Releasing one story does not release the others. A damaged hold file stops the export, so a typing mistake cannot publish a held story.

## Review list for everything else
`.\paksh.bat review` lists recent stories an editor should read first. It changes nothing and hides nothing. In the last 14 days of data, 141 of 1,533 stories meet at least one rule:

| Rule | Stories |
|---|---|
| Alleged crime | 127 |
| Allegation about a person's private conduct | 14 |
| Differing casualty figures | 8 |
| Reports say "alleged", the summary does not | 6 |
| A minor in a crime story | 5 |
| Suicide, sexual violence or health of a private person | 4 |

The six where the summary dropped "alleged" are the most useful to read first: 31055, 30922, 30663, 29926, 29623, 29497.

**Limits:** these are word rules in English. They miss things and flag harmless ones (30847 is an example). They do not judge truth.

## What readers now see
- When the text itself speaks of an allegation: "This story includes allegations. An allegation is not a finding of guilt, and Paksh has not verified it. Read the original reports below."
- When reports give different casualty figures: "The reports give different casualty figures. They may have changed over time, so check the newest reports below."

Both are in English and Hindi. The wording is provisional and yours to approve.
