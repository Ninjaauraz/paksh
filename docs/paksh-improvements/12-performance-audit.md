# 12 Performance

Tool: `py tools/measure_pages.py <address> <folder>`, Chromium. Phone figures use a simulated 4G line (1.6 Mbit/s, 150 ms) and a 4x slower processor.

**Read this with care:** "before" is the public site; "after" is the same kind of page from this computer. The simulated line makes them roughly comparable for phones. Desktop "after" times have no real network in them, so ignore the desktop time gain and use only size and shift. One run each; phone home varied between 4.1 and 4.5 s across runs. Measure again after deployment.

| Page | Largest paint before | after | Layout shift before | after | Downloaded KB before | after |
|---|---|---|---|---|---|---|
| mobile/home | 8.4 s | 4.5 s | 0.032 | 0.078 | 1099 | 1384 |
| mobile/story | 5.6 s | 0.7 s | 0.078 | 0.036 | 2033 | 468 |
| mobile/gaps | 10.3 s | 0.7 s | 0.041 | 0.018 | 1968 | 606 |
| mobile/sources | 7.5 s | 0.7 s | 0.346 | 0.034 | 1105 | 522 |
| mobile/search | 1.7 s | 6.1 s | 0.097 | 0.021 | 1209 | 2957 |
| mobile/topic | 13.2 s | 5.0 s | 0.363 | 0.022 | 1437 | 2575 |
| desktop/home | 4.4 s | 0.3 s | 0.239 | 0.006 | 2209 | 1384 |
| desktop/story | 0.6 s | 0.3 s | 0.001 | 0.007 | 2042 | 4174 |
| desktop/gaps | 1.2 s | 0.4 s | 0.917 | 0.012 | 1968 | 1981 |
| desktop/sources | 0.8 s | 0.1 s | 0.367 | 0.002 | 1225 | 1239 |
| desktop/search | 2.6 s | 0.5 s | 0.239 | 0.017 | 7326 | 2792 |
| desktop/topic | 2.6 s | 0.4 s | 0.238 | 0.0 | 6794 | 2575 |

**Phone search looks slower but is not a like-for-like figure.** The "before" page was still an empty frame when measuring stopped (910 px tall, 154 elements); results had not arrived. The "after" page had 30 results on screen (4,993 px, 626 elements). It still misses the target.

Targets: largest paint 2.5 s, layout shift 0.1, interaction delay 200 ms.

- **Met:** layout shift on all 12 measurements; phone largest paint on story, gaps and sources.
- **Missed on a slow phone:** home, topic and search. On home the lead is an outside publisher's photo, or text that waits for the feed. Search still has to fetch its index (277 KB). A few figures include the full feed, which now loads after the page is on screen.
- **Not measured:** interaction delay needs real visitors. Main-thread blocking stood at 84 to 331 ms on the simulated phone.

What changed: page text stays on screen until the app is ready; `front.json` (69 KB) instead of `events.json` (533 KB) for the first view; scripts no longer block text; search index in two parts instead of a 5.5 MB archive; lead photo loads first; no cache-busting; no server probe on the public site.
