# Draft model v2 against v1

Scored 2026-12-23 on points through week 15. **v2 beat v1 on every clause of the protocol.**

| 2026, weeks 1–15 | v1 | v2 | Change | 95% interval |
|---|---|---|---|---|
| Mean error, drafted pool | 50.2 | 45.2 | −5.0 points per player (−10%) | −7.3 to −2.9 |
| Mean error, all 1,074 players | 18.6 | 16.9 | −1.7 (−9%) | −2.2 to −1.1 |
| Pinball loss, all players | 6.66 | 6.10 | −0.56 (−8%) | −0.75 to −0.37 |
| Rank correlation, drafted pool | 0.458 | 0.545 | +0.087 | +0.037 to +0.149 |
| Points scored by the model's own drafted pool | 21,460 | 21,977 | +2.4% | not computed |

The drafted pool is the union of each model's top 24 QB, 60 RB, 72 WR and 24 TE. Errors
and correlations are averaged over the four positions, and everything over the three scoring
presets.

| File | What it is |
|---|---|
| [`PROTOCOL.md`](PROTOCOL.md) | the rules, committed in `70d76ac` before any 2026 result was read |
| `holdout-2026.json` | the 2026 result, in full |
| `development.json` | the 2018–2025 folds v2 was designed on |
| [`models/cards/intrinsic-anchor-blend-v2.md`](../../../models/cards/intrinsic-anchor-blend-v2.md) | the model card, with every position and season |

## Expect less than this next year

On the 2018–2025 folds the same comparison gave 0.4 points per drafted player, not 5.0, and v1 was
the better of the two in 2022 and 2023. 2026 was a good year for what v2 adds: listed starters
beat v1's projections by a wide margin (starting backs averaged 181 PPR points against v1's 139).
2026 proves v2 would have been better **this** season. It does not put a size on next season.

## Checks made after the result

The gain was larger than development suggested, so these looked for an error. None of them changed
the model or the result.

| Question | Answer |
|---|---|
| Did a later input slip in? | The depth chart was observed 2026-09-08 11:56 UTC and the teams on 2026-09-04; the cutoff is 2026-09-09 03:59 UTC |
| Does it depend on last-minute news? | With a depth chart from before 1 September and teams from 28 August, the drafted-pool error still falls by 4.9 |
| Are the actuals right? | They match nflverse's own PPR totals except for return touchdowns, which this project does not score, and one player listed at another position |
| Is it only that 2026 was a high-scoring year? | No. Rescaling each model to the actual total at every position leaves 49.9 against 45.1 |
| Do team-mates make the interval too narrow? | Resampling whole teams gives −7.3 to −2.8 |
| Does it need the depth stage, learned from one season? | No. Without it v2 still passes, with about half the gain: −2.6 |

## Against the market

The Scorecard (ADR-118, a separate branch) grades a draft board by the share of same-position pairs
it ordered correctly, on ADP's own top players, beside ADP. Its grade for v1 in PPR reproduces
exactly here, and v2 was put through the same code:

| Board | Right calls, PPR | ADP on the same pairs | Gap, 95% interval |
|---|---|---|---|
| v1 | 65.3% | 67.7% | −6.8 to +1.5 |
| v2 | 66.4% | 67.7% | −5.5 to +2.8 |

**v2 narrows the gap to ADP by about half and does not close it.** Both verdicts are "too close to
call". By position v2 is slightly ahead of ADP at running back and tight end and behind at receiver
and quarterback, none of it a clear difference. This was computed after the result and is no part
of the gate.

## Reproduce

The commands are in `docs/OPERATIONS.md` §16.17. The predictions' SHA-256 in `PROTOCOL.md` should
match. nflverse may still correct a past week's statistics, which would move the actuals slightly.
