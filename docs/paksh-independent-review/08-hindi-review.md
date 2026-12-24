# 08 Hindi

## Two views, as you decided
| Button | Shows | Rule |
|---|---|---|
| सभी खबरें (default) | every story, with its Hindi headline and summary | none |
| हिंदी मीडिया | stories reported mainly in Hindi | most of the story's reports are in Hindi (`srclang` = hi) |

- The buttons are on the front page, topics, sections and Coverage Gaps when the site is in Hindi.
- The choice is remembered, and a link can carry it: `?lang=hi&feed=hindi-media`.
- Nothing suggests the reports are translated. Each story page says in which language its reports are, for example that they are mostly in English and the summary is Paksh's.
- No paid or automatic translation was added.

| In the newest 1,500 stories | |
|---|---|
| Mainly English reports | 1,313 |
| Mainly Hindi reports | 187 |

Before this change a Hindi reader saw only the 187. In the whole archive 2,564 stories are mainly Hindi.

**When Hindi text is missing**, the English is shown with "(अंग्रेज़ी में)": 1 story has no Hindi summary, 25 have no Hindi framing and 12 have part of it. All are old.

## Terms in use (provisional, for a native editor)
वामपंथी · मध्यमार्गी · दक्षिणपंथी · कवरेज का अंतर · मूल रिपोर्टें · समाचार स्रोत · कार्यप्रणाली · अंतरराष्ट्रीय · राष्ट्रीय · कवरेज की तुलना करें · नवीनतम उपलब्ध खबरें

## The 61 mixed-script headlines
All 61 were real damage: letters of another script inside a Hindi word. Correct uses such as RBI, 5G or IPO were not touched.

| Result | Headlines |
|---|---|
| Corrected by hand, checked against the English headline and reports | 59 |
| Actually in Bengali (24179, 15554): shown in English with a label | 2 |

The corrections are in `hindi_corrections.json` with the before and after text. Each applies only if the stored headline is still exactly the one reviewed, so a rewritten headline is never overwritten. The database is unchanged.

**Summaries:** 133 have the same damage. Seven were only missing a space and are repaired at export. **126 are still damaged** and need rewriting. They are listed by `py data_quality_report.py`.

## Still open
- A native Hindi editor should read the 59 corrections, the terms and the new notes. I am not one.
- Hindi has no web addresses of its own, so search engines index the English page. Separate addresses would double the 16,000 pages and need your decision.
- The English view still hides stories reported mainly in Hindi. That rule is unchanged.
