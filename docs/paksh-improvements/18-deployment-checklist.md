# 18 Deployment checklist

Nothing here has been done. Each step needs the owner.

1. `.\paksh.bat backup` in the live folder (the last managed backup is from 15 October).
2. Read story 30931 and decide whether it stays.
3. Merge branch `paksh-improvements` into `main` in GitHub Desktop. Do not push yet.
4. `.\paksh.bat export`, then `.\paksh.bat preview`.
5. In the preview check: front page; a story; refresh that story; the counts; Hindi; a phone-width window; Coverage Gaps; search; `/no-such-page` shows "not found".
6. Push in GitHub Desktop. Generated pages change in bulk this time, so push the site files in batches of about 1,000 if GitHub refuses.
7. When Vercel is done, repeat step 5 on paksh.news, then `.\paksh.bat status`.
8. If updates stay paused, set the GitHub repository variable `PAKSH_FEED_PAUSED` to 1.
9. Search Console steps in 11.

Do not resume `live` until step 7 looks right.
