# 15 Local merge record

Done on 24 December 2026 on this PC only, with the owner's approval. **Nothing was pushed, published or deployed.**

| | |
|---|---|
| Main before | `ace36d0eaa978e507333f97af7ab69e7bf837e3f` |
| Reviewed work | `c55dd7280d0a9c83947dd22346d9f566f5168f5e` (branch `paksh-improvements`, kept) |
| Restore point | tag `before-improvements`, 08:22:04 IST |
| Merge | `8ac71539f2`, 08:22:06 IST, no conflicts. Its content is identical to the reviewed commit |
| Nine more holds | `e4e1567eae`, a separate commit |
| Safe rollback version | branch `rollback-with-holds`, `8db81879af` (16) |
| Files changed by the merge | 162: 136 new, 26 changed, none deleted |
| Rating, grouping and AI-analysis files | Unchanged |

## Checks before the merge
Main had not moved and had no unsaved work. No database, key or generated website file was in the changes. There are no Git hooks, the three Paksh scheduled tasks are disabled, and no Paksh job was running. The backup's SHA-256 was recalculated and matches the one in 04.

## Checks after the merge
Tested in a fresh folder made from main, with a copy of the database and without your AI keys, so nothing could be charged.

| Check | Result |
|---|---|
| Full build | 16,213 stories: the reviewed 16,222 minus the nine new holds |
| Tests | 90 files, 2,330 checks, all passed. 23 not run, for the reasons in 11 |
| Browsers | 45 of 45 in Chromium, Firefox and Safari's engine |
| Page audit | 16,399 addresses, no problems |
| Ten held stories | Not found in any of 34,358 files |
| Feed health command | Works. It correctly reports that no news has arrived since 25 November |
| Compared with the reviewed build | No regression. 221 of about 34,000 files differ: lists and counts without the nine stories, and build times. Three storylines disappeared because they depended on held stories, and seven more stories got a share card. `styles.css` differs only in invisible line endings |
| Second full build | Finished with the same 16,213 stories. The ten held stories were again not found anywhere |

**Two hiccups, both explained.** Five test files first failed because the fresh folder had no finished website yet, and passed once it did. Safari's engine ran out of time drawing share cards while another browser test was running, and passed alone.

## Before any deployment
**The `_site` folder inside main is still the old website and contains the held stories.** It must be rebuilt before anything is pushed (13).

## Look at the merged website
```powershell
py C:\paksh_project\paksh\preview_site.py --port 8110 --site C:\paksh_project\paksh-merged-check\_site
```

Open http://localhost:8110. Press Ctrl+C in the window to stop. `.\paksh.bat preview` in the main folder shows the old website until you rebuild it.

## Folders added
`C:\paksh_project\paksh-merged-check` (this test) and `C:\paksh_project\paksh-rollback` (16).
