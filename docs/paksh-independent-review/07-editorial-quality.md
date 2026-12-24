# 07 Editorial safeguards

## Story 30931: on hold
Held on your decision, 24 December 2026. The database is unchanged. The hold is one entry in `editorial_holds.json`; the exporter leaves the story out of everything it builds.

**Why it needs a check before release** (179 reports read as a set; the allegations themselves are not repeated here):
1. The summary states a personal matter about a named person as fact. Its sources present it as an allegation.
2. It leaves out the company board's statement, carried by Mint and the Indian Express, that its review found no security risk.
3. It says the board reversed a decision to remove him. Most reports say he resigned.
4. It joins four subjects in one story: company, markets, politics and private life.
5. It is one of at least five overlapping stories on the same event.

**Hold also follows the reports.** If the story is rebuilt under a new number, it stays held when half or more of its reports are the same. The file keeps fingerprints of the links, not the links.

**Covered by the hold:** front page, story page and data, search (new and old), topics, sections, publication pages, coverage gaps, storylines, both sitemaps, RSS, share pictures, and the structured data. Result of the check on the full build: see 10.

### To release it
1. Read the reports, and correct the summary or its grouping.
2. `.\paksh.bat release 30931 "who checked what"`
3. `.\paksh.bat export`, then look at it with `.\paksh.bat preview`.
4. Publish as usual. The release stays recorded in the same file.

A damaged hold file stops the export, so a typing mistake cannot publish a held story.

**The live site still shows story 30931** until you approve a deployment.

## Same matter, not held: your decision
These carry the same allegations. I did not hold them because you named only 30931.
`31154, 30719, 30604, 30796, 31257, 30652, 29506, 29491`

Also **30940**, a story about an official's sentence, which wrongly contains two reports naming a private person from this matter.

I recommend holding all nine: `.\paksh.bat hold 31154 "same matter as 30931"` and so on.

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
