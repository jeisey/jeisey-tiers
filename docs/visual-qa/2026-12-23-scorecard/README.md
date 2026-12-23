# Scorecard (ADR-118), 2026-12-23

Full-page captures at 2× of a local production build over real 2026 data through week 15
(`build-current`, `build-arbitrage`, `build-ros`, `build-scorecard`, `package-site-data`, `vite build`).

| file | what to look at |
|---|---|
| `01-in-season-1280.png` | the measure, the summary line, the dumbbell, the week panels, the table |
| `02-in-season-768.png` | nine tabs on one row beside the row count |
| `03-in-season-600.png` | the narrowest width at which the nine tabs still fit |
| `04-in-season-390.png` | rows stacked, short simple-rule labels, the table in its own scroll box |
| `05-draft-mode-1280.png` | the tab in draft mode, where the final grades stay after week 17 |

No page scrolls sideways at 1280, 768, 600, 390 or 320px. Mark positions, label containment and the
tab row are asserted in `web/tests/e2e/scorecard.spec.ts` and `startsit.spec.ts`.
