# When an open page asks for news, and what it then does

Paksh itself is updated by `live.py`, a new update starting 180 minutes after the previous one finished. Nothing below makes the
site newer. It only decides when a page that is already open notices a newer edition. Switch: `"freshness"` in `features.json`.

One file is asked for: `/data/edition.json`, about 130 bytes. Only when it names another edition are longer files fetched.

| Situation | When it asks |
|---|---|
| A page is opened | once, 2.5 seconds later |
| It stays open and visible | every 5 minutes (a timer looks each minute whether 5 minutes have passed) |
| In the background, or the phone is locked | never |
| The reader comes back to the tab or the installed app | at once, unless it asked less than a minute ago |
| The connection returns | at once |
| The reader presses "more" or pulls the page down | at once |
| A comparison failed or was interrupted | the same edition again after about 1 minute, then 2, up to 5; at once on return or reconnection |
| Another page of Paksh is opened | nothing extra, unless the page kept from before belongs to an earlier edition |

An edition counts as shown on a page only when everything that page needs was fetched and compared. A failed request, a list
that still belongs to the earlier edition, or a reader who moves on in the middle leaves it open, and it is done later.

What happens then. At the top of the homepage, with nothing touched for 3 seconds: the new page is shown. Anywhere else the
page stays where it is and a small button offers the new stories. A story that is gone (its file answers 404 or 410) is taken
away at once, and the text being read stays at its height. No answer, or an error, is not a withdrawal: the story stays and is asked about again.

Who leads: the edition names one main story (`top` in `/data/ui/feed.json`). It is put first before Coverage Gaps and before
any place that depends on what this reader has seen, so it is the same for everybody who opens that edition. Going Back, or
returning to the middle of a page, shows the page as it was left, and offers the new one.

Checks: `tools/ux/test_lead.js`, and in `tools/ux/test_next.py` the parts `tried_again`, `availability`, `same_lead`, `back_is_exact`.
