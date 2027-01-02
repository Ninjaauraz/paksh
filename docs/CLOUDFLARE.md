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
5. It asks the website for the edition, four pages and every held story. Otherwise: exit 2 and `LOOK AT IT` in the status.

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
