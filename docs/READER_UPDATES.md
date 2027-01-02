# When an open page asks for news, and what it then does

Paksh itself is updated by `live.py`, a new update starting 180 minutes after the previous one finished. Nothing below makes the
site newer. It only decides when a page that is already open notices a newer edition. Switch: `"freshness"` in `features.json`.

Every request counts at the host, so as few as possible. One file is asked for: `/data/edition.json`, about 130 bytes. Only when it names
another edition are longer files fetched. All open tabs share one answer (`paksh:ed` in the browser's storage: the time and the edition, nothing about the reader).

| Situation | When it asks |
|---|---|
| A page has just come from the host | not at all: the page itself is the answer, and the homepage names its edition |
| A page comes from the browser's own store (Back after closing, a restored tab) | once, 2.5 seconds later, if the last answer is older than 15 minutes |
| It stays open and visible | every 15 minutes (a timer looks each minute, without a request, whether they have passed) |
| In the background, offline, or the phone is locked | never |
| The reader comes back, or the connection returns | only if the last answer is older than 15 minutes |
| The host answered with an error | again after 15, then 30, then every 60 minutes |
| The request never reached the host | the same, but at once when the connection returns, and on return after a minute |
| The reader presses "more" or pulls the page down | at once |
| A comparison failed or was interrupted | the same edition again, by the same rule |

Which stories still exist is read from `/data/ui/live.json` (the newest 3,000 numbers; older ones in `live-older.json`, fetched only when such a
story is on the page). The export writes both from the story files that are really there. Only a story missing in them is asked about at its own
address, and only 404 or 410 from there takes it away. So a withdrawn story leaves an open page at the next check, at most about 15 minutes after publication;
a page opened or reloaded after publication never shows it.

An edition counts as shown on a page only when everything that page needs was fetched and compared. A failed request, a list
that still belongs to the earlier edition, or a reader who moves on in the middle leaves it open, and it is done later.

What happens then. At the top of the homepage, with nothing touched for 3 seconds: the new page is shown. Anywhere else the
page stays where it is and a small button offers the new stories. A story that is gone (its file answers 404 or 410) is taken
away at once, and the text being read stays at its height. No answer, or an error, is not a withdrawal: the story stays and is asked about again.

Who leads: the edition names one main story (`top` in `/data/ui/feed.json`). It is put first before Coverage Gaps and before
any place that depends on what this reader has seen, so it is the same for everybody who opens that edition. Going Back, or
returning to the middle of a page, shows the page as it was left, and offers the new one.

Checks: `tools/ux/test_lead.js`, and in `tools/ux/test_next.py` the parts `few_requests`, `tried_again`, `availability`, `same_lead`, `back_is_exact`.
