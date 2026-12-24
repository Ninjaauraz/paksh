# 17 Remaining limitations

## Needs the owner
1. **Story 30931** (and its five near-duplicates) carries serious allegations about a named person. Read it before going live.
2. **Hindi view shows only stories covered mainly in Hindi** (187 of the newest 1,500), a decision from June. Every story already has a Hindi headline and summary, so Hindi readers could see all of them. The Coverage Gaps page now says this openly; the rule itself was not changed.
3. **Hindi words for Left, Centre, Right**, and a native read-through (09).
4. **Off-machine backup** needs a storage account. The last managed local backup is from 15 October.
5. **A corrections address** and who answers it. Today only the form exists.
6. Separate Hindi addresses for search engines (09).
7. Merge, push, deployment (18).

## Not proven
- What held the `_site` folder on 24-25 Nov. The new code survives it, but the first live cycles should be watched.
- Speed figures for "after" come from this computer, not the public site. Measure again after deployment.
- The 404 rules follow Vercel's documented routing and pass a local copy of it. Check `/no-such-page` on the live site.
- Hidden sign-in, saved stories and the contact form were not submitted: that would have sent real data.
- No screen reader, no real phones.

## Known weak spots
- One Windows computer and one memory card run everything.
- Two rated publications deliver nothing: Daily Thanthi, Divya Bhaskar.
- Some publishers block their pictures from being shown on other sites. The frame then shrinks or disappears.
- The Sources page draws all 124 publications at once (about 4,650 elements).
- Six near-duplicate Nvidia stories and other pairs remain separate stories (07).
- README and older documents besides the start section were not rewritten.
