# Model card: `intrinsic-anchor-blend-v2`

Card `anchor_blend_model_card_v1`, written by `python -m ffdraft.draft_v2 card` from the committed
reports and the artifact. No number is typed by hand.

**Status:** shadow. The site still serves `intrinsic-cb-hurdle-v1`; see ADR-119 for what
must happen before v2 serves the 2027 draft.

## Use

The distribution of a player's season fantasy points, before the season, for redraft
drafts. It must never read ADP, expert ranks, market values or betting lines (ADR-002),
and it is not a weekly, rest-of-season, dynasty or betting model.

## What it is

| | |
|---|---|
| Training seasons | 2014–2025 |
| Feature set | `intrinsic_anchor_v2` (`914000e88b540086`): v1's 78 inputs, 12 on the team at the draft, 5 on last season's final roster status, 5 derived rates |
| Stage 1 | 5 members averaged: v1's hurdle architecture (weight 0.5) and seed-bagged direct-total models |
| Stage 2 | depth-chart correction fitted on out-of-fold predictions for 2025 (3312 rows) |

## The 2026 holdout

Protocol `draft_v2_holdout_v1`, committed before any 2026 result was read. Points through week 15; both models' projections × 0.882.

**Passed every clause.**

### Every eligible player

| Metric | v1 | v2 | Change | 95% interval |
|---|---|---|---|---|
| MAE | 18.585 | 16.929 | -1.655 | [-2.211, -1.089] |
| Mean pinball | 6.661 | 6.101 | -0.560 | [-0.754, -0.374] |
| Spearman | 0.757 | 0.763 | +0.005 | [-0.012, +0.021] |

| Position | v1 MAE | v2 MAE | v1 Spearman | v2 Spearman | v2 P10–P90 coverage |
|---|---|---|---|---|---|
| QB | 29.69 | 26.65 | 0.667 | 0.679 | 0.756 |
| RB | 20.36 | 19.01 | 0.761 | 0.763 | 0.790 |
| TE | 10.38 | 8.91 | 0.793 | 0.801 | 0.817 |
| WR | 13.91 | 13.15 | 0.808 | 0.807 | 0.853 |

### The drafted pool (615 player-preset rows)

| Metric | v1 | v2 | Change | 95% interval |
|---|---|---|---|---|
| MAE | 50.191 | 45.164 | -5.027 | [-7.328, -2.853] |
| Mean pinball | 17.243 | 15.840 | -1.403 | [-2.058, -0.833] |
| Spearman | 0.458 | 0.545 | +0.087 | [+0.037, +0.149] |

| Position | v1 MAE | v2 MAE | v1 Spearman | v2 Spearman | v2 P10–P90 coverage |
|---|---|---|---|---|---|
| QB | 79.65 | 71.56 | 0.177 | 0.245 | 0.667 |
| RB | 53.46 | 49.01 | 0.544 | 0.623 | 0.706 |
| TE | 26.20 | 20.63 | 0.587 | 0.774 | 0.851 |
| WR | 41.46 | 39.46 | 0.523 | 0.539 | 0.757 |

| Measure (reported, not part of the gate) | v1 | v2 |
|---|---|---|
| Right calls on the drafted pool | 68.2% | 70.6% |
| Points scored by each model's drafted pool | 21,460 | 21,977 |
| Value returned by the first 100 picks | 3,532 | 3,597 |
| Share of the actual top players found | 72.1% | 76.8% |

Without the depth stage, drafted-pool MAE is 47.907 against v1's 50.517.

## Development folds

Stage 1 only, trained on the seasons before each fold. v2 was designed on these seasons,
so they are optimistic; they are here for how it varies from year to year.

### Every eligible player

| Metric | v1 | v2 | Change | 95% interval |
|---|---|---|---|---|
| MAE | 21.940 | 21.617 | -0.323 | [-0.471, -0.175] |
| Mean pinball | 8.096 | 7.900 | -0.197 | [-0.243, -0.154] |
| Spearman | 0.739 | 0.741 | +0.003 | [-0.003, +0.007] |

| Season | v1 MAE | v2 MAE | v1 pinball | v2 pinball | v1 Spearman | v2 Spearman |
|---|---|---|---|---|---|---|
| 2018 | 23.21 | 23.11 | 8.65 | 8.44 | 0.679 | 0.676 |
| 2019 | 22.09 | 21.95 | 8.40 | 8.23 | 0.712 | 0.699 |
| 2020 | 21.05 | 20.74 | 7.88 | 7.71 | 0.754 | 0.747 |
| 2021 | 22.93 | 22.71 | 8.44 | 8.30 | 0.721 | 0.725 |
| 2022 | 22.19 | 22.21 | 8.05 | 7.88 | 0.736 | 0.757 |
| 2023 | 21.92 | 21.77 | 8.13 | 8.01 | 0.756 | 0.767 |
| 2024 | 21.79 | 20.55 | 7.95 | 7.56 | 0.774 | 0.780 |
| 2025 | 20.34 | 19.89 | 7.27 | 7.07 | 0.779 | 0.780 |

### The drafted pool

| Metric | v1 | v2 | Change | 95% interval |
|---|---|---|---|---|
| MAE | 54.211 | 53.768 | -0.442 | [-0.984, +0.103] |
| Mean pinball | 19.363 | 19.168 | -0.194 | [-0.317, -0.068] |
| Spearman | 0.438 | 0.460 | +0.022 | [+0.006, +0.037] |

| Season | v1 MAE | v2 MAE | v1 pinball | v2 pinball | v1 Spearman | v2 Spearman |
|---|---|---|---|---|---|---|
| 2018 | 54.15 | 53.64 | 19.95 | 19.73 | 0.390 | 0.405 |
| 2019 | 55.01 | 54.63 | 19.99 | 19.79 | 0.444 | 0.469 |
| 2020 | 52.21 | 51.13 | 19.10 | 18.91 | 0.461 | 0.490 |
| 2021 | 58.11 | 57.33 | 20.80 | 20.51 | 0.423 | 0.437 |
| 2022 | 50.44 | 51.47 | 17.43 | 17.44 | 0.542 | 0.584 |
| 2023 | 54.65 | 55.33 | 19.15 | 19.47 | 0.464 | 0.466 |
| 2024 | 52.90 | 51.73 | 18.85 | 18.43 | 0.432 | 0.474 |
| 2025 | 56.21 | 54.90 | 19.63 | 19.08 | 0.348 | 0.352 |

| Measure (reported, not part of the gate) | v1 | v2 |
|---|---|---|
| Right calls on the drafted pool | 67.9% | 68.8% |
| Points scored by each model's drafted pool | 23,285 | 23,577 |
| Value returned by the first 100 picks | 3,246 | 3,223 |
| Share of the actual top players found | 70.0% | 71.2% |

## Limits

- One holdout season. Its intervals describe which players the season held, not how
  another season would go.
- The 2026 season was scored through week 15, not to the end.
- The depth stage was learned from the only finished season with an anchor-time depth
  chart.
- Teams at the draft exist from 2020 on; earlier training rows carry them as missing.
- Undrafted rookies usually have no team in the evidence, because the source has not yet
  given them an id.
- Players are independent of their team-mates in everything downstream, as in v1.
