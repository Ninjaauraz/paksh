# OPERATIONS.md - what watches Paksh, and what to do when it complains

Paksh is a static site published from one Windows PC (see `PAKSH_EXECUTION_STATUS.md`). Nothing
runs on a server, so "monitoring" means: is the PC producing fresh data, is it reaching GitHub/
Vercel, and does the published site look right to a reader.

## What already watches it

| Signal | Tool | Where it shows | Catches |
|---|---|---|---|
| Ingest ran but produced nothing / stale catalogue / commit never pushed | `verify_fresh.py` (`snapshot`, `check`, `deploy-check`) in the scheduled `.bat` chains | `PAKSH_STALE_ALERT.txt` on the Desktop (OneDrive mirrors it to your phone), exit code red in Task Scheduler | dead feeds, failed push (DNS), stuck pipeline |
| A scheduled task never started or crashed | `check_scheduled_health.py`, end of `reframe_scheduled.bat` | `PAKSH_SCHEDULE_ALERT.txt` | machine asleep at 00:30/05:30/07:30 |
| Two jobs writing `paksh.db` at once | `runlocked.py` interlock | `refresh_log.txt` / `reframe_log.txt` ("SKIPPED ... still running") | overlap between `live.py` and scheduled jobs |
| DB copy made and its contents checked | `backup_db.py` at the end of `reframe_scheduled.bat` (that Windows task is switched off since December 2026: today a person starts it) | `backup_log.txt`; a failed backup turns the job's exit code red | data loss (same-disk only - see below) |
| DB copy OFF this machine, encrypted (**none exists yet**) | `offsite_backup.py --run` (only once its config file exists; see `docs/BACKUP_AND_RESTORE.md`) | `reframe_log.txt`; a failed upload turns the job's exit code red | disk loss, theft, ransomware |
| **Published site alive and fresh, from outside the PC** | `site_watch.py` via `.github/workflows/site-watch.yml`, every 3h | GitHub emails the repo owner when a run fails | PC off/offline, deploy stuck, empty/broken data, sitemap gone |

Run any check by hand: `py site_watch.py`, `py verify_fresh.py check`, `py check_scheduled_health.py`.

Public freshness marker: `https://paksh.news/data/freshness.json` -> `built_at` (last deployed build),
`newest_event_at` (newest story), `event_count`. All times are UTC.

## Failure classes -> first action

| Alert | Likely cause | First action |
|---|---|---|
| `STALE BUILD` (site_watch) | PC off, no network, push failing, pipeline hung | Check the PC is on; read the tail of `autopush_log.txt` and `refresh_log.txt`; `py verify_fresh.py deploy-check` |
| `STALE NEWS` | feeds returned nothing / ingest failing | `py ingest.py` by hand and read the errors |
| `PUSH FAILED ... LOCAL ONLY` in `autopush_log.txt` | DNS/network outage at push time | Re-run `py safe_autopush.py nightly` once the network is back (nothing is lost; the commit is local) |
| `SKIPPED ... 'live' still running` | `live.py` holds the lock | Expected; only a problem if it repeats and the site goes stale |
| `BACKUP FAILED` | disk full / DB locked | Free disk (C: is ~95% full), then `py backup_db.py`. Nothing is deleted by it; which old copy may go is the owner's word |
| `OFFSITE BACKUP FAILED` | credentials/network/bucket problem | `py offsite_backup.py --check`; see `docs/BACKUP_AND_RESTORE.md` |

## Known gaps (deliberately not built)

- **Off-machine backup is built but not yet active.** `offsite_backup.py` (encrypted; its
  restoring was tried only against a server imitated on this PC) needs one manual step from the owner - a bucket + credentials file, see `docs/BACKUP_AND_RESTORE.md`. Until
  then `backups/` protects against corruption but NOT disk loss. About 10 GB of old unmanaged
  `paksh.db.bak*` / `paksh.db.pre_phase*` files sit in the project root; nothing deletes them automatically.
- **Single publisher.** One PC ingests, analyses, exports and pushes. If it is down the site keeps
  serving the last build (it does not break); `site_watch.py` will report it as stale.
- **No error reporting from readers' browsers.** Client-side JS errors are not collected. Vercel Web
  Analytics (consent-gated, cookieless) is the only browser-side signal.

## Safety checks (SEC-001, January 2027)

| Command | What it does |
|---|---|
| `.\paksh.bat security --online` | routine check: space, copies, holds, keys, changed program, headers, certificate, domain. Reads only |
| `.\paksh.bat backup` | a new checked copy of the database; deletes nothing |
| `.\paksh.bat backup status` | what is known about every copy, and how it is known |
| `.\paksh.bat essentials E:` | encrypted file with the unpublished Paksh branches, program text, lists and records (only what is on its list) |
| `.\paksh.bat approve-release` | the owner lets exactly the present program go public, once, within 24 hours |

**What the words mean.** *plausible*: looks complete from outside. *verified*: the whole file passed its check on the date shown. *restored*: it was
also copied back and compared, on the date and computer shown. Nothing else says that a copy can be restored. *Nothing stands against
publishing* means: the checks in `publish_guard.py` found nothing in that minute. It is no statement about the news itself.

### What the loop publishes by itself, and what not
Ordinary updates need no permission: a new website built by the unchanged public program, with the present editors' lists. More blocked
pictures, quiet stories or holds need none either. Everything else waits for the owner: program, settings (`features.json`), instructions,
merges, and a line taken out of a list. `live.py` asks `publish_guard.py` before each commit and each push; when it refuses, `live_log.txt`
says `NOT PUBLISHED` and why, and the website stays as it was. The same rules hold for Cloudflare (`docs/CLOUDFLARE.md`). Also refused: a host that
does not say what it shows, the public hold list not readable, a hold
that vanished, a held story anywhere in the site, a site that is unfinished, changed after its export or built from another program.

### Releasing a change of the program (the only way)
1. Everything reviewed; the owner has said "publish". Enough space: `.\paksh.bat security`.
2. `.\paksh.bat backup`, and wait for `BACKUP OK`.
3. After a finished update press Ctrl+C in the loop's window. Nothing may run: `.\paksh.bat status`.
4. Merge the branch into `main` on this computer. **Do not push.**
5. `.\paksh.bat approve-release`. Read the list of commits; type PUBLISH.
6. `.\paksh.bat publish release`: one export, all checks, one upload to Cloudflare. So readers never see half a release.
   (For Vercel instead: `py publish_guard.py approve vercel`, then `py live.py --publish`.)
7. Look at www.paksh.news. Then start the loop again: `.\paksh.bat live cloudflare`, and watch one whole update.

An approval is for that version on top of what Cloudflare shows at that moment. Any later commit, a day gone by, or its use ends it.
Never push by hand or from GitHub Desktop: that goes past every check here.
**Going back:** first a switch in `features.json`; otherwise `git revert` on `main` (for a merge: `git revert -m 1 COMMIT`). Then steps 5 to 7.
Never an old `_site` and never Vercel's Instant Rollback: they bring back withdrawn stories and uncorrected texts.

Findings, recovery and incident guides: `C:\paksh_project\paksh-coordination\evidence\SEC-001`.
