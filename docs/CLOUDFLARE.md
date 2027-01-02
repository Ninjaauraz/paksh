# Paksh on Cloudflare Pages

Project `paksh`, free plan. Addresses: paksh.pages.dev (test address, kept out of search engines) and www.paksh.news. Everything below works
from an ordinary PowerShell window; Claude Code and Codex are not needed. Programs: `tools/cloudflare/`. Work folder outside Git:
`C:\paksh_project\paksh-cloudflare` (Wrangler, the built folder, `publish.log`, `state.json`, `settings.json`).

## Commands (in C:\paksh_project\paksh)

| What | Command |
|---|---|
| Sign in, once | `.\paksh.bat publish signin` |
| Regular updates every 3 hours | `.\paksh.bat live cloudflare` (`live both`: also Vercel; `live`: Vercel only, as before) |
| The same without the question | `py live.py --deploy --every 180 --host cloudflare` |
| One update | `py live.py --once --deploy --host cloudflare` |
| Put the last finished edition on the website | `.\paksh.bat publish go` |
| Check it without sending | `.\paksh.bat publish` |
| What is shown, what waits | `.\paksh.bat publish status` |
| Look again at what is shown, send nothing | `.\paksh.bat publish verify` (puts the record here right only when all is good) |
| Publish an approved change of the program, or a correction, at once | `.\paksh.bat approve-release` (only for the program), then `.\paksh.bat publish release` |
| Show the edition before | `.\paksh.bat publish back` (see "Going back"; the next regular update replaces it) |
| Earlier uploads still readable, and which should go | `.\paksh.bat publish old` (`old --delete` removes those, only when the owner has allowed it) |

After a restart of the computer: open PowerShell, go to the folder, start the regular updates again. A lock or an upload left from before is
recognised and needs no cleaning. Another host: stop with Ctrl+C, start again with the other name after `live`.

## Who decides what may go out

`publish_guard.py`, the same rules as for GitHub, asked by `live.py` before the commit and again by `publish.py` before the upload. "Public now" is
the edition Cloudflare itself shows (`/data/host.json`), not GitHub and not a note on this computer. It must be a commit of this history with the
same build time; no answer means nothing is published. Ordinary updates need no permission. Stopped until the owner approves: any change of the
program since the edition on show. Stopped always: a held story anywhere, a hold that vanished without a release entry, a site changed after
its export, keys or private traces, a check that cannot run. `.holds-known.json` (only here, only numbers) remembers every hold that was in force.

## Going back

`publish back` never brings back a held story or a blocked picture. Stories that left the website or whose words were changed since are taken out of
the earlier edition first: page, data, share card. Its lists still name them, so it stops and says how many; `publish back --names` shows it all the
same. Nearly every update loses 10 to 32 stories, so this is the normal case. Better, when there are 20 minutes: put the fault right (`git revert`), approve,
`publish release`. After going back across a change of the program the regular updates wait for a new approval.

## What happens in an upload

1. Only a committed, complete `_site`; never older than the one on show; never with 3 % fewer stories; never while an update is at work.
2. `build.py`: old stories into bundles, the newest thousands as plain files. Only what changed is packed (Git's fingerprints).
3. `check.py`: every story and every other file against the edition in Git, nothing missing, nothing besides, every held story absent, limits.
   `private_check.py`: nothing private. The folder is sealed before these checks (names, sizes, times) and looked at again before and after sending.
4. Wrangler sends what Cloudflare does not have yet. Cloudflare switches in one step, so a visitor never gets half an edition.
   Three attempts, 30 and 120 seconds apart; before each it looks whether the last one did arrive. Then it waits for the next update.
5. It asks the website (about 45 questions): the edition, the newest, a middle and the oldest story, the newest also on www, every held story on
   both, the last story that left the site, and the upload's own address. A page that fails is asked again after 5, 10, 20 and 30 seconds; a held
   story that answers is a fault at once. Every failed answer is in `publish.log` with time, status and Cloudflare's own number (CF-Ray).
   What is still wrong then: exit 2 and `LOOK AT IT` in the status. The regular updates go on.

## What stops new editions, and how you notice

`.\paksh.bat publish status` says whether the regular updates run, when the next one comes and what is on show. Nothing sends a message by itself.

| What happens | What the programs do | What you do |
|---|---|---|
| Window closed, Ctrl+C, computer restarted | nothing more is published; the website stays as it is | start the regular updates again |
| Laptop asleep | no update meanwhile; a minute after waking up the update that is due (cut off in the middle of one: that one fails, the next comes after 3 hours) | nothing |
| Started a second time by mistake | the second window says NOT STARTED and ends | nothing |
| No internet, Cloudflare not reachable | three attempts, then the next update; the edition before stays | nothing |
| Upload cut off | the edition before stays; the next update sends the rest | nothing, or `publish go` |
| Cloudflare wants a new sign-in | one attempt, `publish.log` says so; the same at every update until you sign in | `publish signin`, then `publish go` |
| A fault in a check before the upload | nothing is sent | read `publish status` |
| LOOK AT IT after an upload | the new edition is on show; the next update comes as usual | `publish verify`; still wrong: `publish back` |

A correction or a hold needs a new edition (regular update, or `.\paksh.bat export`, then a commit, as live.py does it) and reaches readers with
the next upload; browsers ask again each time. With `--host cloudflare` the edition is committed here and not pushed to GitHub.

## Limits and growth

20,000 files, 25 MiB a file, 100,000 script requests a day (reset 05:30 IST). `build.plan()` keeps the files under 17,000: the newest three thousands
are plain and roll on; bundles take 32, 64, 128 ... numbers when more than 5,000 would be needed. Tested up to 1,000,000 stories.
Real limits, in order: the sitemap (50,000 addresses a file, about 49,700 stories), then `data/topics/*-all.json` and the sitemap file (25 MiB), then
the time the computer needs for a build.

## Earlier uploads

Each upload stays readable at its own address. `publish old` lists them and says what should happen to each: **keep** the one on show and at most one
more in which nothing was withdrawn or corrected since; **remove** every one that shows a held story, a blocked picture, a story that left or changed
words; **ask** when its edition is not known here. Which one is on show is asked from Cloudflare; if that is not clear, nothing is removed. Removing needs
`"delete_old": true` in `settings.json`, which is the owner's word; then it also happens after each good upload. Going back does not need old
uploads: two editions are kept on this computer.

## Robots

paksh.pages.dev asks all robots to stay away. `AI_RULES` in `build.py` (off) asks the programs that collect texts to train AI to stay away from the
whole site; search engines, link previews and an assistant fetching a page for a reader are not named in it. It is a request, not a lock.
