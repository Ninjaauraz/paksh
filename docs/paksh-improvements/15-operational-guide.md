# 15 Running Paksh yourself

You do not need Claude Code. Open **PowerShell** (Start menu, type PowerShell). Run the first line once, then any command below it.

```powershell
cd C:\paksh_project\paksh
```

| What you want | Command | Publishes? |
|---|---|---|
| Is everything healthy? | `.\paksh.bat status` | no |
| Look at the built site | `.\paksh.bat preview` then open http://localhost:8095 | no |
| Rebuild the site files | `.\paksh.bat export` | no |
| One full update | `.\paksh.bat cycle` | no |
| Keep updating and publishing | `.\paksh.bat live` then type PUBLISH | **yes, every 3 hours** |
| Copy the database safely | `.\paksh.bat backup` | no |
| Run the tests | `.\paksh.bat test` | no |
| Say updates are paused on purpose | `.\paksh.bat pause-notice "reason"` | no |

These commands exist in the live folder only after this branch is merged.

## Starting for the day
1. Plug in the card that holds `D:\Paksh_Data`.
2. `.\paksh.bat status`
3. `.\paksh.bat live`, type PUBLISH, leave the window open.

## Stopping
Press Ctrl+C once in that window and wait for the prompt. Never pull the card out while it runs.

## When something is wrong
| You see | Do this |
|---|---|
| "FAILED" in status | read the reason and advice printed next to it |
| "another job is still running" | wait. If no Paksh window is open, run the command again; a dead lock clears itself |
| Database folder not found | the D: card is missing. Plug it in and retry |
| Summaries look like copied sentences | the AI providers were busy. It recovers by itself |
| Site old but status healthy here | the push failed or was refused. Read the last lines of `live_log.txt`. The next update tries again; never push by hand (docs/OPERATIONS.md) |
| Preview says no finished build | `.\paksh.bat export` first (about 12 to 20 minutes) |

## Every week
`.\paksh.bat backup`, then `.\paksh.bat status`. Every month: read `py data_quality_report.py`.

## New computer
See `RECOVERY.md` and `docs/BACKUP_AND_RESTORE.md`. Settings: `settings.example.env`. Keys: copy `ai_keys.example.env` to `ai_keys.env` and paste your own keys there, nowhere else.
