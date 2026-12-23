# Draft model v2 against v1: the protocol

`draft_v2_holdout_v1`. Written and committed before any 2026 regular-season result was read.
The code that enforces it is `src/ffdraft/draft_v2/evaluate.py` (`HOLDOUT_PROTOCOL`).

**Question.** Would `intrinsic-anchor-blend-v2`, available on the evening of 2026-09-08, have
projected the 2026 season better than `intrinsic-cb-hurdle-v1`, the model we drafted with?

| | |
|---|---|
| Baseline | the committed `models/production/intrinsic-cb-hurdle-v1`, trained on 2014–2025 |
| Challenger | `intrinsic-anchor-blend-v2`, trained on the same seasons |
| Information cutoff | the 2026 draft anchor, 23:59:59 ET on 2026-09-08, for both |
| Players | everyone v1 had to project: the anchor-eligible QB, RB, WR and TE. No filter uses anything learned later |
| Actuals | the project's scoring of nflverse weekly statistics, weeks 1–15, the last completed week on 2026-12-23 |
| A player with no statistics | scored zero |
| Projections | both models' season-total quantiles × 15/17 |
| Intervals | 2,000 bootstrap draws of players within position, one draw shared by the three scoring presets |

**v2 beats v1 only if all of this holds.**

1. Over all players, macro MAE and macro mean pinball loss both improve and both 95% intervals
   exclude zero (`phase3_promotion_v1`, the gate v1 itself passed).
2. Macro Spearman falls by no more than 0.010.
3. No position's MAE is more than 3% worse, no position's Spearman more than 0.030 worse, and
   every position's P10–P90 coverage lies in 0.60–0.95.
4. On the drafted pool, macro MAE improves. The pool is the union of each model's own top
   24 QB, 60 RB, 72 WR and 24 TE.

**Reported whichever way they fall, but not part of the decision:** the pool's intervals,
pinball and Spearman; right calls (the Scorecard's measure); points scored by each model's
drafted pool; the value returned by each board's first 100 picks; the same comparison without
the depth-chart stage.

**What a pass does not show.** The intervals resample players inside one season. They do not
say how a different season would have gone. The rolling-origin folds are the only evidence on
that, and v2 was designed on them.

**Fixed before the result.** SHA-256 of `holdout-predictions.csv`, both models' season-total
quantiles for all 1,074 players in each of the three presets, before scaling:
`2f203c82efbac61a2476a176823229b2a35d1e6eaa6c722282cf6bb19518e719`

**The result is final.** v2 is not adjusted and re-scored on 2026.
