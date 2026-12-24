# 11 Functional testing

Tests ran against a **copy** of the database, with the AI keys removed and the real account service cut off. No real message was sent and no real reader record was touched.

## Totals
| | |
|---|---|
| Test files | 90: 90 passed, 0 failed |
| Individual checks | 2,330 passed, 0 failed |
| Not run | 23 (below) |
| Browser journey (`test_browser`, 45 checks) | Passes in Chromium, Firefox and WebKit, the engine behind Safari |

Four of the 90 files report one overall result instead of separate checks, so they add nothing to the 2,330. Firefox and WebKit repeats are not counted either.

**Failures on the way.** The first run on the finished site failed 2 browser checks. One was a real, small fault: a topic briefly showed the wrong number of stories (10 instead of 2,736). The app was fixed. The other was the test reading the page while older stories were still loading, so the test now waits. WebKit also timed out once while other heavy jobs were running, and passed alone.

| New or extended test | Checks |
|---|---|
| `test_publish_recovery.py`: refused, cut-off and overlapping publishing | 17 |
| `test_editorial.py`: holds, review flags, Hindi repair | 24 |
| `test_accounts.py`: accounts, saved stories, contact form | 28 |
| `test_static_pages.py`: dates, addresses, sitemap, 404 | 40 |
| `test_browser.py`: the reader's journey | 45 |

## Checks that did not run, and why
| Checks | Why | Does it matter? |
|---|---|---|
| Checks of the old online story database (`test_phase6a`, `6b`, `22`, `27`, `43`) | Its tables were removed when that design was dropped. The site no longer uses it | No. NOT APPLICABLE |
| Meaning-comparison check in `test_pdi` (R17) | Needs the bge-m3 model on this PC. The local model folder is empty, and the paid route was not allowed | A little. BLOCKED: the live loop uses Cloudflare for this step |

Two other lines containing "SKIPPED" are the job lock doing its job inside a test. They are passes.

## Search
26 searches in a real browser, 13 per language. All answered correctly, in roughly 0.36 to 0.5 seconds including the short wait after typing.

| Kind | English example | Results |
|---|---|---|
| Exact headline | Man Arrested in Goa with... | 1, the right one |
| Person | Rahul Gandhi | 81 |
| Publication | The Hindu | Both Hindu publications, plus stories |
| Topic | cricket | 212 |
| Punctuation | U.S. tariffs, India! | 1 (0 before the fix) |
| Number | 5.25% | 2 |
| Nonsense | zzqxv | 0, with a clear message |

Two limits remain. Every word must appear, so "supreme court verdict bail" finds nothing. Publications are found by their English names only, so "दैनिक भास्कर" finds nothing.

## Accounts, saved stories and contact form
`test_accounts.py` replaces the account and form services with stand-ins and follows one reader through a whole visit.

| Area | Checked | Result |
|---|---|---|
| Sign-in | One code requested, wrong code explained, return to the same story, still signed in after refresh, expired session renews | Pass |
| Saved and follows | Stored under that reader only, listed, removed one at a time | Pass |
| Reading Lens | Opens from the reader's own history | Pass |
| Preferences | Text size and language saved without overwriting each other | Pass |
| Service down | The news still opens | Pass |
| Sign-out | Session removed, no account calls afterwards | Pass |
| Contact form | Empty or wrong input not sent, correct message sent once, a failure never shown as success | Pass |
| Share fallback | The card can be downloaded when the browser has no share menu | Pass |

**Not proven:** the real sign-in email arriving, a real message arriving in your inbox, and a real phone's share menu.

## Run it again
```powershell
.\paksh.bat test
```
