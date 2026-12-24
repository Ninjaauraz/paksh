# 04 Backup and restore

**A fresh backup was taken and restored successfully on 24 December 2026.**

| | |
|---|---|
| Backup | `D:\Paksh_Data\backups\daily\paksh_backup_20261224_062317.db` |
| Taken with | `py backup_db.py --keep 100` (the project's own tool; 100 so that no older backup was deleted) |
| Finished copying | 24 Dec 2026, 06:34 IST |
| Tool's own check | `BACKUP OK`, integrity ok, 28,958 stories, 912,447 articles |
| Size | 3,710,058,496 bytes |
| SHA-256 | `ac809e0b843a13818086c60a293ebbfb6d8392138c626939a959b0d6d930c59d` |
| In Git | No. `*.db` is ignored and the file is outside the repository |

The live database was only read. Its size and time are unchanged (3,710,058,496 bytes, 25 Nov 01:26). Reading it made SQLite create two helper files beside it, `paksh.db-shm` and an empty `paksh.db-wal`. They are normal and hold no unsaved news.

## Restore test
The backup was copied to an empty temporary folder on drive C and compared with the live database.

| Check | Result |
|---|---|
| Copy identical, byte for byte | yes (110 s) |
| SQLite integrity check on the restored file | ok (32 s) |
| Broken database links (foreign keys) | 0 |
| Schema and 36 indexes | identical |
| Row counts in all 21 tables | identical: 912,447 articles, 28,958 stories, 449,251 meaning-vectors |
| 112 stories compared field by field (newest 40 and a spread over all years) | identical |
| Their 680 reports, field by field | identical |
| Publications with grouped reports | 394 in both |
| Newest collection time | 24 Nov 2026 19:11 UTC in both |

Both files contain 10,015 reports that point to stories which no longer exist. This is old and already listed as P3-4. The backup is faithful to it.

## How to restore for real
1. Stop everything: close the window running `paksh.bat live`.
2. Check the backup first, into an empty folder:

```powershell
py tools\restore_test.py D:\Paksh_Data\backups\daily\paksh_backup_20261224_062317.db C:\paksh_restore_check
```

3. It must end with `RESTORE TEST PASSED`. Do not continue otherwise.
4. Rename the current `D:\Paksh_Data\database\paksh.db` to `paksh_before_restore.db`. Do not delete it. If files ending in `-wal` or `-shm` are beside it, rename those too.
5. Copy `C:\paksh_restore_check\paksh.db` to `D:\Paksh_Data\database\paksh.db`.
6. Run `.\paksh.bat status`, then `.\paksh.bat export`, then `.\paksh.bat preview`.

## What this does not protect against
- **Loss of the card.** The database and all its backups are on the same SD card, D:. One failure loses both. This is the largest remaining risk to the archive.
- **Someone holding the card.** D: is formatted exFAT, which has no per-user permissions. The database holds news and analysis only: no reader accounts, passwords or keys. Reader accounts are at Supabase and are not in this backup.
- An older file, `paksh_backup_20260924_073003.db`, is empty (0 bytes). It is a failed backup and useless for a restore. It was left in place.
- `paksh.bat backup` keeps the newest five and deletes older ones. D: had 15 GB free after this backup, room for about four more.

## Copy outside this computer: ready, not switched on
`offsite_backup.py` compresses and encrypts on this PC, uploads to any S3-type storage, checks the copy, and can restore it. Its 25 checks pass against a stand-in server. **Nothing has been uploaded.** It needs from you:
1. A storage account and bucket, and a key limited to that bucket.
2. A file `%LOCALAPPDATA%\Paksh\offsite_backup.env`, outside the repository. The top of `offsite_backup.py` lists the exact lines.
3. A long passphrase, also kept somewhere other than this PC. Without it the copy cannot be opened.

Then `py offsite_backup.py --check` tests the connection without sending data. Prices change, so check the provider's page before choosing.

A free alternative today: copy the backup file above to a USB drive kept elsewhere, then run `tools\restore_test.py` on that copy.
