# Counting visits, and the private desk (UX-005)

Nothing in this folder is part of the public site, and nothing in it has been switched on, installed or deployed.
The site is built without the counting code while `"analytics"` in `features.json` is `false`.

## The parts

| Part | File | Where it would run |
|---|---|---|
| What the browser sends | `static/ui/count.js` | the reader's browser, only after a yes |
| What may be counted, and the arithmetic | `core.js` | the collector, the desk and the tests use this same file |
| Collector | `collect.js`, `edge/count/index.ts` | a Supabase Edge Function (proposed) |
| Totals | `migrations/001_desk.sql` (`002_undo.sql` removes them) | new tables in the existing Supabase project (proposed) |
| The six views | `summary.js`, `founder.js`, `desk.js`, `*.css` | this computer |
| The desk's server and sign-in | `server.js`, `health.js` | this computer, `127.0.0.1` only |
| The plan of the homepage comparison | `experiment.json` | read by the desk |

Why the desk runs on this computer: the website is a static export and cannot keep a secret or check who is asking. Here the
sign-in is checked by the server, other devices cannot reach it, and it costs nothing. The online collector can only add; it cannot be read.

## Looking at the desk

    node founder/server.js

The first start asks for a passphrase of 12 characters or more. It is kept only as a salted hash in `founder/private/`, which Git
ignores. Then open http://127.0.0.1:8799. Forgotten: `node founder/server.js --passphrase`. Until counting is on, reader figures say
"Not available". Money is entered by hand:

    node founder/server.js --money 2027-01-31 hosting "Vercel" 0

`estimated` at the end marks an estimate.

## What is never collected

A lasting identifier, name, address, searched words, which side or publication leaning somebody reads, exact place, or two stories
in one message. The collector refuses every field that is not on the list in `core.js`, and keeps no address, browser name or time of day.
A message carries a random number made for that message only. It is kept three days so that a repeat is not counted twice.

Like every web request, a message passes through Supabase's servers, whose own short technical logs contain the address. This code neither reads nor stores it.

## What each figure means

| Figure | Exactly |
|---|---|
| Reader | one browser that allowed counting and can remember. Two devices are two readers; a cleared browser is new again. Not a verified person |
| Daily active | browsers whose first page of that India day (from midnight, UTC+5:30) was counted |
| Weekly, monthly active | different browsers in the 7 or 30 complete days to the end of the period. Each is counted on its first day in the window |
| New, returning | first counted day on that browser; every later day |
| Visit | reading until 30 quiet minutes or midnight in India, shared by all tabs |
| Reading time | seconds with the page visible and something done in the last 30 seconds; the middle visit, in steps of 15 s, one hour at most |
| Read to the end | the end of the article was on the screen and it was in use for 10 seconds or more |
| Left early | left within 10 seconds of use and not read to the end |
| D1, D7, D30 | new readers of a day who were seen again exactly 1, 7 or 30 days later. Only days whose later day is over |
| By source | the source of the first counted visit on that browser. WhatsApp and some apps often hide it; it is then "direct" |
| Activation | 3 stories opened within the first 7 days |
| Share pressed | a button was pressed. It does not show that anything was sent |
| Share confirmed | the phone reported that the share window finished. Many never report |
| Installs | only where the browser confirms it. iPhone, iPad and Safari do not |
| Opened from the icon | the site was started in its own window. Not the same as an install |
| Wall, Focus | everybody starts in Wall, so "visits in Wall" is not a preference. "Chose themselves" and "still using it on a later day" are shown separately |
| Coverage Gap visits | visits that opened the Coverage Gaps page |
| Speed | 75th percentile of the first page of a visit |

Shares from fewer than 50 are not shown. Missing days are missing, never zero, and averages leave them out. Counts older than the first day of
counting do not exist and are not invented. Kept for 400 days (one story 120, one publication 200), then deleted.

Known limits: a message is lost when a browser is closed offline and not opened again within three days, or when its storage is cleared. Anybody
can send false messages to an open collector; it accepts at most 60,000 a day, only well-formed ones and only from paksh.news pages (a program can
pretend to be one). Automated browsers that say so are left out. The founder and the team are left out by not allowing counting on their own devices.

## Switching it on (each step needs the owner's word)

1. Privacy: have the English and Hindi text read by somebody qualified (see "Needs outside review" in the UX-005 handover).
2. Run `migrations/001_desk.sql` in the Supabase project. It adds four tables and four functions and touches no earlier table.
3. Deploy `edge/count/index.ts` as the function `count`, with "verify JWT" off, and set `COUNT_ON` to `yes`.
4. In `features.json`: `"analytics": true` and `"count_url": "https://PROJECT.supabase.co/functions/v1/count"`. Export and publish.
5. Here: `founder/private/store.json` with `{"url": "https://PROJECT.supabase.co", "key_env": "PAKSH_DESK_KEY"}` and the server key in that
   environment variable. Never in a file or a chat.

Switching it off: set `COUNT_ON` to `no` (at once, for everybody), then `"analytics": false` and export.

## The homepage comparison

Off. `experiment.json` holds the plan: 90% varying, 10% stable, 28 days, two main outcomes and the smallest numbers that allow a result.
It starts only with `"analytics": true`, `"experiment": true` and `"experiment_ends"` in `features.json`, and a `"start"` in the plan. Both groups get new
stories, corrections, holds and withdrawals at the same time. The desk shows no result before the last day, and none at all below the smallest numbers.

## Tests

    node founder/test_core.js
    py founder/test_end_to_end.py http://127.0.0.1:PORT
