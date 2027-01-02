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
| Show the edition before | `.\paksh.bat publish back` (the next regular update replaces it) |
| Earlier uploads still readable | `.\paksh.bat publish old` (`old --delete` removes them) |

After a restart of the computer: open PowerShell, go to the folder, start the regular updates again. A lock or an upload left from before is
recognised and needs no cleaning. Another host: stop with Ctrl+C, start again with the other name after `live`.

## What happens in an upload

1. Only a committed, complete `_site`; never older than the one on show; never with 3 % fewer stories; never while an update is at work.
2. `build.py`: old stories into bundles, the newest thousands as plain files. Only what changed is packed (Git's fingerprints).
3. `check.py`: every story against the edition in Git, every held story absent, limits. `private_check.py`: nothing private.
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

Each upload stays readable at its own address, a withdrawn story too. Rule: keep the one on show and the one before; remove the rest after each
checked upload; remove the one before as well when it holds a story that is now on hold. `"delete_old": true` in `settings.json` switches it on
(owner only). Story addresses that go through the script lead from an old upload to today's edition.

## Robots

paksh.pages.dev asks all robots to stay away. `AI_RULES` in `build.py` (off) asks the programs that collect texts to train AI to stay away from the
whole site; search engines, link previews and an assistant fetching a page for a reader are not named in it. It is a request, not a lock.
