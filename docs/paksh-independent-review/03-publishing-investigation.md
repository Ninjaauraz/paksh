# 03 Publishing investigation

**Two different things happened, and the first report blurred them.**
1. On 24-25 November four update cycles in a row failed while publishing.
2. At 02:08 on 25 November the updates were stopped by hand. The month without news is this stop.

Whether the failures led to the stop is for the owner to say. Nothing on disk shows it.

## Timeline (Indian time)
| When | What | Evidence | Certainty |
|---|---|---|---|
| 15 Oct 11:17, 20:22, 23:11; 16 Oct 16:01; 11 Nov 23:44; 19 Nov 22:29; 20 Nov 01:25 | The export step failed; each time a later cycle published normally | `live_log.txt`, git history | Confirmed |
| 23-24 Nov | Three normal publishes; last automatic one 24 Nov 02:04 | commits `cdcf596c3e`, `f4872e58dc`, `d47bd9e509` | Confirmed |
| 24 Nov 02:37 | Loop stopped by hand | log line "stopped." | Confirmed |
| 24 Nov 16:46 | Loop started again | log | Confirmed |
| 24 Nov 17:24-17:49 | A build finished and became `_site` | file times | Confirmed |
| 24 Nov 17:53-18:20 | A second export in the same cycle failed | log | Confirmed |
| 24 Nov 19:41, 20:53; 25 Nov 00:22, 02:06 | Four cycles failed | log | Confirmed |
| 25 Nov 02:05:58 | A complete build of 34,206 files was left in `_site.building`, 28 seconds before the last failure was logged | file times | Confirmed |
| same | Windows refused to move the old `_site` aside | `_site`'s own change time is still 24 Nov 17:49:51. A rename updates that time (checked on this PC), so no rename happened | Probable for 02:06; unknown for the three before |
| 25 Nov 02:08:12 | Loop stopped by hand | log line "stopped." | Confirmed |
| 25 Nov 02:18 | The 17:49 build was committed and pushed as "newsfeed" (`ace36d0eaa`) and went live | git, deployment record, live `built_at` 24 Nov 17:37 IST | Confirmed |
| 25 Nov to 24 Dec | Nothing ran. Scheduled tasks have been off since September | no log lines, no new data | Confirmed |

## What is not known
- **Which program held the folder.** Google Drive and Windows Defender were running. Neither is shown to be the cause.
- **The error text.** The old code did not write it down. The branch does.
- **Why the 19:41, 20:53 and 00:22 cycles failed.** The PC slept during that evening, which may have mattered.

## Weaknesses found in the first fix, now corrected
| Weakness | What could have happened | Now |
|---|---|---|
| Power cut during file-by-file publishing | A mixed old and new site, and the next export would have deleted the only previous copy | A marker file is written first. The next export restores the previous site before doing anything else, and both publishing paths refuse to deploy while the marker exists |
| An export started by hand took no job lock | Two exports could write the same folder | Every export takes the lock, or runs under the lock of the job that started it |
| No check for disk space | A half-written build | Refuses to start under 2.5 GB free |

## Tests, run on real files in temporary folders
| Situation | Result | Test |
|---|---|---|
| Destination folder held by a real process | publishes file by file | `test_phase30cg_export_lock` 8 |
| One file held open | fails loudly, live site unchanged, retry works | `test_publish_recovery` 7-9 |
| Process killed half-way | previous site back, byte for byte | `test_publish_recovery` 1-5 |
| Cut off between the two folder moves | previous site moved back | `test_publish_recovery` 6 |
| Failure half-way through file-by-file publishing | previous site restored | `test_phase30cg_export_lock` 9 |
| Second export at the same time | refused in under a second, no waiting | `test_publish_recovery` 12 |
| Export started by the running loop | does not wait for itself | `test_publish_recovery` 13 |
| Low disk space | refused before anything changes | `test_publish_recovery` 11 (free space simulated) |
| Damaged marker | site untouched | `test_publish_recovery` 10 |

The job lock was checked separately with `test_lock_release` and `test_phase25b_pipeline_interlock`.

## Pause or failure
`paksh.bat pause-notice "reason"` records a deliberate pause. `paksh.bat status` then says PAUSED instead of FAILED, and readers see "updates are paused". Without that record an old feed is still reported as a failure.

**Still to be proven:** the recovery has never run against the real 34,000-file site inside the real loop. Watch the first cycle after release.
