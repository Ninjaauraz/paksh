# 19 Going back

> **Read [16-safe-rollback.md](../paksh-independent-review/16-safe-rollback.md) first.** Going back to a version from before 24 December 2026 makes the ten held stories public again.

There are no database changes to undo.

**Fastest, website only:** Vercel dashboard > project > Deployments > the last good one > "Promote to Production". Readers get the old site within a minute or so.

**Then the code:** GitHub Desktop > History > right-click the merge > "Revert changes in commit" > push. This adds a new commit; it erases nothing.

**One part only:** each of these can be reverted alone: `static/app.jsx` with `static/index.html`; `export_static.py` with `static_pages.py`; `live.py`; `site_watch.py` with its workflow file. The app falls back to `events.json` and the archive when the new small files are missing.
`static/index.html` and `export_static.py` must always be reverted together: the scripts moved from one to the other.

After any rollback: `.\paksh.bat export`, `.\paksh.bat preview`, then push.
