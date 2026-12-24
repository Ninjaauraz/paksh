# 13 Merge readiness and plan

**The merge has not been performed.** Nothing was pushed or deployed.

## State
| | |
|---|---|
| Live branch | `main` at `ace36d0eaa`, untouched, no uncommitted work |
| This work | branch `paksh-improvements`, folder `C:\paksh_project\paksh-improvements` |
| Conflicts | None expected: `main` has not moved since the branch started. |
| Rating files | `sources.py`, `verified_registry.py`, `cluster.py`, `analyze.py`, `consolidate.py` are identical to main |
| Database change needed | None |
| New settings needed | None. No new account, key or cost |
| Left out of the commits on purpose | the generated `_site` files. They must be rebuilt from the live database |

## Before merging
1. Decide on the nine related stories (07). They go live again with the next export unless held.
2. Look at the site: in `C:\paksh_project\paksh-improvements` run

```powershell
.\paksh.bat preview
```

3. Copy the 24 December backup to a drive that is not in this PC (04).

## Merge (only when you approve)
Close any window running Paksh first.

```powershell
git -C C:\paksh_project\paksh tag before-improvements
```

```powershell
git -C C:\paksh_project\paksh merge --no-ff paksh-improvements
```

Then, in `C:\paksh_project\paksh`:

```powershell
.\paksh.bat test
```

```powershell
.\paksh.bat export
```

```powershell
.\paksh.bat preview
```

Check: front page, one story, Coverage Gaps, search, the Hindi button and both Hindi views, and that `/story/30931` says "This page was never filed".

**Publishing is a separate step and a separate decision.** The first push contains about 34,000 changed files. Push it in parts of about 1,000 files, as before, or it may be refused. Do not start `paksh.bat live` until that push is on the site: it publishes by itself.

## After deployment, check on paksh.news
1. `/story/30931` and one made-up address both answer 404.
2. `/about`, `/source/the_hindu` and a story open directly and after a refresh.
3. The front page shows the pause notice or today's date, whichever is true.
4. Send one real message with the contact form, and sign in once with your own email.
5. `.\paksh.bat status` reports the website healthy.
6. After 24 hours, check the sitemap in Google Search Console.
7. Watch the first live update to its end.

## Undo
Before pushing:

```powershell
git -C C:\paksh_project\paksh reset --keep before-improvements
```

After pushing: in Vercel, open Deployments, choose the previous one, and press Instant Rollback. Then revert the merge commit in Git. **A rollback brings story 30931 back**, because the old version does not know about holds.

The database needs no undo. The old code reads it as before.
