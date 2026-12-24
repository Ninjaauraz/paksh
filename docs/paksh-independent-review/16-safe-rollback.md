# 16 Going back to the old version without republishing held stories

## The problem
The website is a set of finished files. An older deployment contains every story that was public on its day, and the old program does not know about holds. **Every deployment made before 24 December 2026 contains all ten held stories.** Vercel's Instant Rollback to one of them would make them public at once.

A technically working old version is therefore not a safe one.

## The prepared answer
| | |
|---|---|
| Branch | `rollback-with-holds` (local only) |
| Folder | `C:\paksh_project\paksh-rollback` |
| Contents | The old version exactly as it was at `ace36d0eaa`, plus the hold list and about 20 lines in `database.py` that obey it |
| Finished website | `C:\paksh_project\paksh-rollback\_site` |

**Tested on 24 December 2026** with the database copy: the build finished with 16,237 stories, and `hold_check.py` found none of the ten held stories in any file. The same check on the old version *without* the hold list found all ten, so the check does work. The front page, a story, Coverage Gaps, search, a topic, a publication, the sitemap and the news feed all open. The ten story addresses answer 404.

The old version answers other unknown addresses with its front page instead of a 404. That is how it always behaved, and it shows nothing from a held story.

It is a full step back: it also loses the faster pages, the real report dates, the two Hindi views and the safer publishing.

## When you need it
Vercel only publishes the `_site` folder. So going back means replacing that folder, not undoing code. Each command changes files on this PC only, until the last step.

1. Stop the live loop, if it is running.
2. Bring the newest hold list into the old version:

```powershell
Copy-Item C:\paksh_project\paksh\editorial_holds.json C:\paksh_project\paksh-rollback\editorial_holds.json
```

3. Build the old version again, so it has the latest news and the latest holds. This reads the live database:

```powershell
cd C:\paksh_project\paksh-rollback
```

```powershell
py export_static.py
```

4. Prove it is safe. It must say "not found anywhere" for every story:

```powershell
py tools\hold_check.py
```

5. Look at it. Open http://localhost:8099, and press Ctrl+C in the window when done:

```powershell
py C:\paksh_project\paksh\preview_site.py --port 8099 --site C:\paksh_project\paksh-rollback\_site
```

6. Only with a decision to publish: copy that `_site` over the one in `C:\paksh_project\paksh`, commit it, and push.

```powershell
robocopy C:\paksh_project\paksh-rollback\_site C:\paksh_project\paksh\_site /MIR
```

7. On paksh.news, open the address of every held story. Each must say it does not exist.

**Do not start `paksh.bat live` after a rollback.** It would publish the new version again at its next cycle.

## Later rollbacks
A deployment is safe to return to only if no story was put on hold after it was made. If one was, use the steps above. To check any finished website folder:

```powershell
py tools\hold_check.py FOLDER
```

## Undoing only the local merge
Nothing was pushed, so this returns main to its state before the merge. **It also removes the ten holds from the program**, so do not publish from it.

```powershell
git -C C:\paksh_project\paksh reset --keep before-improvements
```

## Remaining gaps
- If `editorial_holds.json` is deleted, the program treats it as "no holds". A damaged file stops the export, but a missing one does not. Step 4 stops with an error in that case, so never skip it.
- Search engines and archives may keep copies of pages that were public earlier. Removing those is a separate request to each service.
- The old pages also remain in the Git history on GitHub.
