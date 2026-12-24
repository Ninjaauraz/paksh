# 05 Feed health

`.\paksh.bat status` answers two questions: is this computer producing news, and is paksh.news healthy.

`feed_health.py` checks collection, grouping, writing, building, publishing, number of publications heard from, and time since the last success. It only reads. Limits are in `feed_health_config.json`. Results: HEALTHY, DELAYED, FAILED, PAUSED.

`site_watch.py` checks the public site from outside. A deliberate pause is recorded with `.\paksh.bat pause-notice "reason"`; for the GitHub check, set the repository variable `PAKSH_FEED_PAUSED` to 1.

## What it found
FAILED: five unfinished cycles in a row on 24-25 Nov (four failed, the fifth was stopped by hand). Publications heard from: 176 against a usual 187 or so.

## Why publishing stopped
*Corrected 24 Dec after the independent review (see `docs/paksh-independent-review/03-publishing-investigation.md`).* Two separate things happened. On 24-25 November four update cycles in a row failed while publishing; Windows refusing the final folder swap is the strong inference for the last one, the program holding the folder is **not proven**. Then, at 02:08 on 25 November, the owner stopped the updates by hand. **The month without news is that stop, not the folder problem.** The exporter now copies into the existing folder when Windows refuses the swap, tested against a real Windows folder lock.

## What readers see during a gap
The last good data stays up. The page says "Latest available coverage", gives the time of the newest report in IST, and says updates are paused or delayed. "Today" wording appears only for stories from the current Indian calendar day.

## Coming back after a pause
Run `.\paksh.bat cycle` first, look at it with `.\paksh.bat preview`, then `.\paksh.bat live`. RSS feeds only hold recent items, so days missed during a long pause may stay thin.
