# 09 Controlled performance tests

The earlier before-and-after figures compared the live site with this PC. They proved nothing and are withdrawn. These replace them.

## Method
Both versions were built from the **same database copy** and served by the **same program** on the same PC to the same browser (Chromium), taking turns inside every round. The browser imitated a slow phone: processor 4 times slower, 1.6 Mbit/s, 150 ms delay. Pictures from news sites were blocked for both. 5 rounds per page. The table gives the middle result, with the slowest in brackets.

"Largest content" is Google's LCP: when the biggest item on screen appears. Target: 2.5 s or less. "Usable" is when the working page has replaced the first text.

## First visit
| Page | Largest content, main | Largest content, new | Usable, main | Usable, new | Download, main | Download, new |
|---|---|---|---|---|---|---|
| Front page | 8.5 s (9.1) | 1.0 s (1.2) | 7.6 s | 3.3 s | 1380 KB | 726 KB |
| Story | 5.4 s (5.8) | 1.1 s (1.2) | 4.8 s | 2.3 s | 1280 KB | 666 KB |
| Coverage gaps | 10.2 s (10.4) | 0.8 s (1.0) | 9.9 s | 3.4 s | 1824 KB | 644 KB |
| Topic | 10.4 s (10.6) | 0.9 s (1.0) | 10.1 s | 2.9 s | 1265 KB | 642 KB |
| Search | 2.1 s (2.3) | 3.6 s (3.7) | 10.2 s | 3.2 s | 1248 KB | 583 KB |

## Repeat visit
| Page | Largest content, main | Largest content, new | Usable, main | Usable, new | Download, main | Download, new |
|---|---|---|---|---|---|---|
| Front page | 4.7 s (5.2) | 0.4 s (0.6) | 4.6 s | 0.9 s | 635 KB | 4 KB |
| Story | 1.2 s (1.5) | 0.4 s (0.8) | 1.1 s | 0.9 s | 98 KB | 4 KB |
| Coverage gaps | 6.8 s (7.1) | 0.4 s (0.5) | 6.8 s | 0.9 s | 1063 KB | 4 KB |
| Topic | 7.4 s (7.7) | 0.4 s (0.6) | 7.4 s | 1.0 s | 635 KB | 4 KB |
| Search | 0.5 s (0.5) | 1.0 s (1.3) | 7.3 s | 0.9 s | 635 KB | 125 KB |

## Reading the figures
- **Main's 2.1 s for search is misleading.** The largest thing on its empty search page was the footer. The results themselves took about 10 s.
- **Search still misses the target on a first visit.** Its results cannot be written into the page beforehand, because they depend on what the reader types.
- **The first text is not yet the working app.** On a slow phone, menus and buttons respond only from the "usable" time.
- **One figure got worse.** On a first visit the front page keeps the processor busy for 2.0 s in total, against 1.2 s on main, because it draws once from its small list and again when the full feed arrives. It is the price of appearing about 7 seconds sooner. A later improvement could load the full feed only when the reader needs it.
- **Switching language got slower.** With the slow-phone processor, the switch takes 0.54 s on the front page (main 0.46 s) and 0.68 s on a story (main 0.42 s). These are middle values of 5; the slowest were 0.64 and 0.78 s. It is the heaviest tap on the site, because every story is redrawn.
- After these runs one small change was made to how a topic's story count is first shown. It loads nothing extra.
- This is a simulation. Real phones, networks and Vercel's servers will differ. Measure again on the live site after deployment.

## What made the difference
1. The front page loads a 51 KB list instead of 624 KB of full feeds. The rest follows afterwards.
2. Topic pages load 60 stories first, and the rest on request.
3. The first HTML now contains the lead story at its final size, so nothing larger replaces it later. This took the front page from 3.7 s to about 1 s.
4. The search page asks for its files immediately. Search went from 4.3 s to about 2.9 s in a direct comparison. In the final test, run when the PC was slower, it was 3.6 s.

## Run it again
Start both builds with `py preview_site.py --port N --site FOLDER`, then:

```powershell
py tools/bench.py new=http://localhost:8101 main=http://localhost:8103 --runs 5
```
