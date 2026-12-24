# 13 Accessibility

Aim: WCAG 2.2 AA. **No claim of compliance**: this was an automated and keyboard check, not a full audit with disabled users or a screen reader.

| Check | Result |
|---|---|
| Text contrast, 10 pages, light theme (the only theme) | 0 failures |
| Names on links, buttons, fields | fixed on contact and sign-in |
| Headings in order, one h1 | fixed on front page and settings |
| Dialog: focus enters, stays, Escape closes | passes in Chromium, Firefox, WebKit |
| Smallest target 24 px | buttons and footer links |
| No sideways scrolling, 320 to 1920 px, both languages | passes, 216 combinations per engine |
| Bias shown without relying on colour | counts in text, spoken label on the bar |
| Page language | follows the reader |

Still to do by a person: NVDA and TalkBack read-through in both languages, 200% zoom, Windows high contrast.
