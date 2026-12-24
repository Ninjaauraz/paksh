# 12 Visual review

46 pictures from a real browser (Chromium) are in [screenshots](screenshots/): 15 page types at phone (390 px), tablet (820 px) and desktop (1440 px), plus the comparison card on a phone. I looked at the front page, story, gaps, search, publication, topic, storyline, contact, privacy, sign-in and 404 pages, in English and, where it applies, Hindi.

Automatic checks on all 45 page views: nothing wider than the screen, exactly one main heading, no picture without a text alternative, no script errors. `test_browser` also checks 12 widths from 320 to 1920 px in both languages.

## Found by looking, and fixed
| Problem | Fix |
|---|---|
| Hindi Coverage Gaps still said only Hindi-media stories are shown | Sentence removed |
| Search said "No stories match" while older stories were still loading | Says it is searching until they have arrived |
| A topic's lead picture that failed to load left a very large empty box | Shrinks to a thin band |
| Hindi heading for "latest available coverage" was not your term | Now नवीनतम उपलब्ध खबरें |
| "खबर" was spelt two ways | One spelling |
| Stories on the Saved, Account and Lens pages were not real links | Now open in a new tab like any link |

## Seen and left
- Pictures come from the publishers' own servers. Some refuse, so a few stories show a plain band instead.
- The date "34d ago" is correct: updates have been paused since 25 November.
- The visit-counting question covers the lower part of a phone screen until answered.

**Not checked:** a physical phone, a screen reader, or the signed-in pages by eye (they were tested by script).
