# Modeling Specification

## 1. Modeling philosophy

The project must resist two common failure modes:

1. building an elaborate model before establishing a strong baseline and leakage-safe evaluation;
2. letting market consensus leak into the "independent" model, then rediscovering the market and calling it arbitrage.

The intrinsic and arbitrage systems are separate statistical problems with separate targets and feature allowlists.

## 2. Terminology

- **Intrinsic projection:** football-data-only estimate of a player's fantasy outcome distribution.
- **DraftValue:** league-adjusted intrinsic value, represented primarily through VORP distributions.
- **Fair rank / fair pick:** ordering implied by intrinsic DraftValue for a league preset.
- **Market cost:** observed ADP/rank from verified draft-market data.
- **Realized surplus:** actual season value delivered relative to what is normally delivered at the player's market cost.
- **Tier:** contiguous group of fair-ranked players whose modeled value distributions do not exhibit a stable meaningful break.

## 3. Dataset grain and target horizon

Primary training grain: player-season at a reproducible preseason draft-time anchor.

Positions: QB/RB/WR/TE.

Scoring labels: STD/HALF/PPR generated from one tested scoring engine.

Recommended fantasy horizon:

- 2021+ seasons: NFL Weeks 1–17;
- pre-2021 17-week NFL schedules: Weeks 1–16;
- exclude final NFL regular-season week to reduce meaningless rest/start decisions and align common fantasy championship schedules.

This rule must be applied consistently to labels and documented in model cards.

## 4. Eligibility

### Veterans

Include players who were on an NFL roster/depth universe at the anchor and meet position criteria. Do not require prior-year touches; that would remove breakouts.

### Rookies

Include drafted/UDFA players present in the current roster/player universe. Missing historical NFL stats are expected; rookie features rely more heavily on draft capital, age, combine/athletic data, college-independent public features if permitted, and depth/team context.

### Low-information players

The model may predict them but should emit a quality/confidence flag. Do not silently exclude all unknown players if they are draft-relevant.

> **Phase-2 implementation.** The eligibility rules above are realised as ADR-022's preseason universe: a row exists only when the previous season's roster, the target season's draft class, or a pre-anchor depth snapshot says the player was in the league. Prior-year touches are deliberately not required, so breakouts survive. `load_rosters(Y)` and week-1 weekly rosters are refused — see `docs/DATA_CONTRACTS.md` section 3.1 for why. Low-information rows are not silently dropped: they carry `rookie_flag`, `has_prior_season_stats`, `depth_context_state` and per-family missingness indicators, and the quality report slices coverage by season and position so their share is visible.

## 5. Feature allowlist

Candidate families, all calculated using information available by the anchor:

### Usage/opportunity

- carries/game, targets/game, receptions/game
- target share / rush share if derivable leakage-safely
- red-zone opportunities
- prior snap share
- expected fantasy points/opportunity from ffopportunity
- actual minus expected points
- rolling 1/2/3-year recency-weighted opportunity

### Efficiency

- yards/carry
- yards/target or reception
- catch rate
- TD rate with shrinkage/reversion features
- passing efficiency for QBs
- advanced/NGS/PFR measures only if historically available at the relevant anchor and license permits

### Durability/availability

- previous games played/missed
- career games
- age
- position × age interaction
- prior injury/status summaries only when historical source coverage permits point-in-time reconstruction

### Career/athletic

- experience
- rookie flag
- draft round/pick
- combine measures
- size/athletic composites if transparent and reproducible

### Context

- current team at anchor
- team change flag
- prior team offensive volume/efficiency summaries
- depth-chart rank at anchor — **Phase-0 caveat (2026-08-17):** only available as a true anchor observation for 2025 onward, where depth charts are timestamped daily snapshots. For 2024 and earlier the earliest observation is week 1, which postdates a late-August draft and final roster cuts, so it may not be used as an anchor feature without the documented leakage caveat in ADR-015.
- teammate opportunity vacated using only prior-season/current roster information
- QB/team context features for RB/WR/TE if constructed without market rank

### Missingness indicators

Tree models can often handle missing values, but missingness can itself be informative. Add explicit indicators only where evaluation supports them.

### 5.1 Phase-2 first cut

The built feature set is published in `docs/FEATURE_DICTIONARY.md`, generated from `ffdraft.features.dictionary` with a test asserting the two agree. 102 columns, of which 85 are model inputs, in these families:

| Family | What it carries |
|---|---|
| `production` | Previous-season fantasy points and per-game production. STD and PPR totals are carried explicitly; half-PPR is exactly their mean. |
| `opportunity` | Carries, targets, receptions, pass attempts per game; target and rush share against the player's own teams in the weeks he played; ffopportunity expected points per game. |
| `efficiency` | Yards per carry/target, catch rate, touchdown rates, passing efficiency, actual-minus-expected points. Every one is null below a declared minimum denominator, with a paired `*_denominator_met` indicator. |
| `durability` | Games played, the player's team's games inside the horizon, and the difference. |
| `career` | Experience, rookie flag, age at anchor, position-standardised age, a fixed five-season prior window and recency-weighted 3-season summaries. |
| `draft` | Draft year, round, overall pick, drafted flag, seasons since draft. |
| `athletic` | Height, weight, the six combine drills, and a transparent speed score — never imputed for a player who did not test. |
| `depth` | ADR-018's three states, the observed pre-anchor depth rank (2025+ only) and the lagged prior-season role rank. |
| `team_context` | Previous-season team offensive volume, the team observed at the anchor where one exists, and a team-change flag that is null wherever it cannot be known. |

Two families named in section 5 are **deliberately deferred**, with reasons rather than silence:

- **Vacated-opportunity / teammate features.** Deriving them needs to know who is on the team at the anchor. Before 2025 that is unobservable, so the feature would exist for one labelled season out of twelve and would be perfectly confounded with the era boundary. Revisit once Phase 3 has baselines and more snapshot-era seasons exist.
- **NGS and PFR advanced metrics, and FTN charting.** Not needed for a first cut, and FTN carries a share-alike obligation the project has no reason to take on yet. Revisit only with evidence that the compact set is leaving signal on the table.

Preseason injury state is absent because no nflverse source publishes one at a draft anchor in any season (ADR-011), not because it was overlooked.

## 6. Forbidden intrinsic features

Automated test must reject feature names/lineage matching:

- adp
- ecr
- expert rank
- fantasypros rank/projection
- fantasycalc rank/value
- consensus rank
- market pick/rank
- arbitrage score
- ESPN rostered/started percentage and their changes (ADR-112): `percent_rostered`,
  `percent_started`, `percent_owned`, `espn_ownership`, `rostered_change`, and any column whose
  lineage is `espn_fantasy_ownership`

Do not evade this rule by renaming a market proxy.

> **Phase-2 implementation.** `ffdraft.quality.forbidden` audits both the declared model-input names *and* the columns actually present in the built table, plus each feature's declared source lineage against the registry — so a market-derived column with an innocent name fails too, and a `benchmark_only` source (FantasyPros ECR, ADR-014) can never become an input. The audit runs inside every build and again in `ffdraft validate-historical`, and the leakage suite proves it fires on `market_adp`, `prev1_ecr`, `consensus_rank`, `fantasypros_tier` and `arbitrage_score`.

## 7. Evaluation split

Never random-split player-seasons.

Recommended rolling origin:

```text
Train <= 2017 -> validate 2018
Train <= 2018 -> validate 2019
...
Train <= 2024 -> validate 2025
```

Actual first fold depends on feature availability. Use enough earlier seasons to train responsibly.

Reserve final holdout season(s) from iterative tuning. A reasonable workflow:

- development rolling folds through 2023/2024;
- 2024 as validation depending current date/data quality;
- 2025 as final untouched holdout for 2026 launch if full labels are available and feature source history is reproducible.

Record fold definitions before tuning.

> **Phase-3 implementation.** `ffdraft.modeling.folds` makes a fold data rather than a loop
> variable: the fold table is persisted in every experiment report with its window policy,
> training span, validation season, record counts, feature-set hash and seed. Development
> validation seasons are **2020-2024**, common to both training-window policies so the
> comparison is paired at the row level; 2017-2019 are emitted as W1-only diagnostics and
> may not decide the window, because W2 cannot reproduce them with three training seasons.
>
> **Season 2025 is the sealed final holdout** (ADR-025). It is removed from the modelling
> frame at load time, so a development run does not have the rows at all; the fold generator
> additionally refuses to construct a fold that validates a sealed season. Opening it
> requires an explicit `FinalEvalAuthorization` carrying an exact token, which the CLI only
> accepts from `--final-eval --confirm-final-eval <token> --final-eval-reason <why>`.
> `tests/model/test_folds_and_holdout.py` proves the seal by construction: poisoning every
> 2025 label leaves a development run byte-identical.
>
> Fold isolation is structural. A model implements one method, `fit_predict(train, validate,
> context)`, so there is no fitted object that could outlive a fold and nowhere to keep a
> statistic computed over the whole dataset. Preprocessing, baseline priors, penalty
> selection and residual quantiles are all fitted inside the training window, the last three
> on an inner *chronological* split of it.

## 8. Baselines

At least:

### B0 — prior production baseline

For veterans, prior-season fantasy PPG/total with age/availability shrinkage; rookies assigned position/draft-capital prior.

### B1 — simple regularized model

ElasticNet/linear or simple gradient boosting on compact feature set.

### B2 — simple market-gap baseline for arbitrage

`market_adp - fair_rank`, with no learned parameters beyond optional percentile normalization.

Baseline code remains in repo after better models are promoted.

> **Phase-3 implementation.** `ffdraft.modeling.baselines`.
>
> **B0 — naive prior production.** For a veteran with usable prior production: prior-season
> points per game in the row's own scoring flavour (STD and PPR are carried explicitly;
> half-PPR is their mean), optionally shrunk towards the position's typical training-fold
> rate, times the training-fold mean games played by players in the same previous-season
> availability cohort and age cohort. For a player without usable prior production —
> rookies, and veterans whose previous season produced no qualifying stat line — the
> training-fold mean season total for his draft-capital bucket. Every statistic is estimated
> on training rows only; the shrinkage weight is chosen from a four-value predeclared grid
> on an inner chronological split of the training window.
>
> B0 is deliberately a **strong** naive baseline. The obvious alternative, last season's
> point total, is beaten by it on every development season tried, because games played last
> season is itself an availability signal and conditioning the multiplier on it uses that
> signal honestly. A baseline chosen to be easy to beat would make the promotion gate
> meaningless.
>
> **B1 — simple regularized model.** Closed-form ridge on the Phase-3 core feature set, with
> training-fold median imputation, an explicit missingness indicator per imputed column, and
> training-fold standardization. The penalty comes from a five-value predeclared grid chosen
> on the same inner chronological split. Its job is to say whether nonlinear boosting is
> buying anything over an ordinary regularized model.
>
> **Baseline uncertainty.** Neither baseline is given a fabricated fixed-width interval.
> Both emit the same five quantiles as the candidate, built from residuals collected on the
> inner chronological split — fit on the earlier training seasons, residuals from the latest
> one or two — stratified by predicted level where a stratum has at least 100 rows and
> pooled otherwise. No validation-season row influences its own predictive interval.

## 9. Intrinsic candidate model family

Initial preferred candidate: position-specific LightGBM quantile regression.

Why:

- handles nonlinear tabular relationships and missingness well;
- fast enough for public GitHub Actions;
- supports quantile objectives;
- interpretable enough via feature importance/SHAP offline if desired;
- compact artifacts.

Do not assume it wins. Compare to baselines.

### 9.1 Candidate A — direct total-points quantiles

For each position × scoring preset, predict P10/P25/P50/P75/P90 (or minimal P10/P50/P90 first) of fantasy-season points.

Advantages:

- simple
- injury/role uncertainty implicitly present in historical target
- easy to validate

Disadvantages:

- blends availability and performance
- quantile crossing possible
- injuries may dominate noise

> **Phase-3 implementation.** `ffdraft.modeling.candidates` implements Candidate A as **Q1**:
> LightGBM quantile regression, one booster per position x scoring preset x quantile, over
> P10/P25/P50/P75/P90, predicting the season point total directly. The configuration is
> fixed and predeclared for the whole phase — 250 rounds, learning rate 0.05, 15 leaves, a
> 30-row leaf minimum, feature and row subsampling, L2 of 1.0 — with no search of any kind:
> no grid, no Optuna, no early stopping against a validation season, no feature-selection
> loop. Determinism is enforced rather than hoped for: one thread, LightGBM's
> `deterministic` and `force_row_wise` modes, and every seed derived from the experiment seed
> plus the group identity. Missing values reach LightGBM as NaN and are handled natively,
> which is why the nullable Phase-2 columns were never imputed upstream.

### 9.2 Candidate B — availability × performance

Two components:

1. availability distribution / expected games active;
2. conditional points-per-active-game or usage/performance distribution.

Monte Carlo combines them.

Potentially more interpretable and responsive to current status, but only promote if it improves out-of-time probabilistic/rank metrics enough to justify complexity.

> **Phase-4 implementation, and the promotion (ADR-033).** `ffdraft.modeling.candidates`
> implements Candidate B as **CB**, and it is the production model. Two LightGBM quantile
> components over the same `intrinsic_core_v1` features: **availability**, modelled as the
> rate `games / fantasy_horizon_weeks` so 16- and 17-week seasons are comparable inside one
> training window, and **conditional performance**, fantasy points per *active* game, fitted
> only on training rows with at least one game because the ratio is undefined for the others.
> The composition is `games x points-per-game` with zero games scoring exactly zero and
> nothing clipped from below - this project's scoring presets make a negative season total
> genuinely possible, and 92 occur in the historical dataset.
>
> The two components are **not** sampled independently. A Gaussian copula couples them
> through one correlation per position x scoring preset, estimated inside the fold on an
> inner chronological split from probability-integral transforms of both components. The
> fitted value is positive in all sixty development groups (median 0.323), so independence
> would have been a measurably wrong assumption rather than a harmless simplification. The
> parameter necessarily describes players who played, since points per game does not exist
> for the rest; that extrapolation is stated in the model card.
>
> Why the separation earns its complexity here: 44% of eligible player-seasons record zero
> games, so a direct-total model spends much of its capacity on an availability question
> dressed as a scoring question. Against the calibrated direct model, CB improves MAE,
> pinball, Spearman and top-K retrieval with every paired interval excluding zero.

### 9.3 Optional ensemble

A simple average/stack of candidates is allowed only if learned/tuned entirely inside training folds and materially improves holdouts. Avoid model zoo behavior.

## 10. Quantile calibration

Raw quantile models must be checked for:

- crossing
- empirical coverage
- position/year calibration

Minimum fixes:

- sort/postprocess quantiles if tiny crossing occurs, but track crossing rate;
- use conformal or empirical residual calibration if interval coverage is materially off;
- calibration parameters must be learned on allowed validation/calibration folds, not final holdout.

Public model card reports target vs empirical interval coverage.

> **Phase-3 implementation.** Crossing is *measured*, not assumed away. Every experiment
> reports the raw row-level crossing rate and the mean crossing magnitude in fantasy points
> before any repair, alongside empirical P10-P90 and P25-P75 coverage and the corresponding
> mean interval widths. Coverage is never reported without width: an interval wide enough to
> swallow every observation is uninformative, not calibrated. The only post-processing Phase
> 3 applies is a deterministic sort of each row's quantiles, which is the minimum needed for
> pinball loss and coverage to be well defined; the rate it repairs is reported separately.
> Conformal or residual calibration belongs to Phase 4 and must be fitted on allowed
> development folds, never on the sealed holdout.

## 11. Monte Carlo

Goal: translate per-player predictive uncertainty into league-relative value uncertainty.

Initial simulations: 10,000 draws per supported scoring/preset unless performance tests justify a lower deterministic count. 5,000 may be sufficient; choose based on convergence tests.

### Sampling

If the production model emits quantiles rather than a parametric distribution:

- construct a monotone piecewise quantile function;
- sample uniform `u` and interpolate between supported quantiles;
- handle tails conservatively using documented bounded extrapolation or fitted simple tail assumptions;
- truncate impossible negative fantasy totals where appropriate by position/scoring.

Do not pretend players are independent if future work adds correlations, but V1 may use independent player draws for tractability. Document this limitation.

### Determinism

Seed is derived from model version + league preset + build ID or fixed production seed. Re-running the same inputs must reproduce outputs within exact/tight tolerance.

> **Phase-4 implementation.** `ffdraft.simulation.sampler` builds a monotone piecewise-linear
> quantile function per player and refuses to be constructed from a crossing grid - repair
> happens upstream, so the sampler can assume monotonicity rather than silently sorting.
> Interior points interpolate linearly between the two bracketing levels; exterior points
> continue the slope of the nearest interior segment and clamp to domain bounds derived from
> the **training** range alone (5% of the range below the observed minimum, 15% above the
> maximum - asymmetric because records fall upward far more often than a season collapses
> below the worst ever seen). One formula covers interior and tail because the segment index
> is clipped rather than special-cased, so there is no discontinuity at P10 or P90.
>
> Each player's uniform stream is derived from the model version, the simulation version, the
> scoring preset, the build id and **his own id**, so a player's draws do not change when
> another player enters or leaves the pool. The league preset is deliberately *absent* from
> the seed material: the same simulated seasons are re-allocated under every roster shape, so
> a preset-to-preset difference in VORP is a scarcity difference rather than Monte Carlo
> noise. Player draws are independent; V1 models no teammate or game-script correlation, and
> section 23 states that limitation publicly.

## 12. Replacement allocation

For every simulation and league preset:

1. sort QBs by sampled fantasy points and fill all mandatory QB starting slots;
2. fill mandatory RB/WR/TE starting slots;
3. allocate FLEX slots globally to the highest remaining eligible RB/WR/TE players;
4. for each position, define replacement baseline as the highest-scoring eligible player not consumed by the starter/FLEX allocation;
5. player VORP = sampled fantasy points - sampled positional replacement baseline.

A player not projected above replacement can have negative VORP.

This produces position-aware scarcity without market ADP.

> **Phase-2 implementation.** The algorithm lives in `ffdraft.simulation.allocation`, independent of where the points came from: Phase 2 feeds it a player's **actual** season total to build realized-VORP labels, and Phase 4 will feed it one Monte Carlo draw per player. There is one implementation, so the realized label and the simulated value cannot disagree about what a league starts. Ties break on `player_id` ascending, making an allocation a pure function of its inputs, and a position whose pool is entirely consumed by starting slots gets a null replacement rather than an invented zero.

> **Phase-4 implementation.** `ffdraft.simulation.vorp` is the draw loop around that one
> algorithm, and it adds nothing to it. Every draw hands a whole sampled season to
> `allocate_starters` and subtracts *that draw's* replacement baseline from *that draw's*
> points. **Replacement is resampled with everyone else**, which is the entire point:
> subtracting one fixed baseline from every quantile would make VORP a shifted copy of
> points and would understate uncertainty exactly where scarcity is uncertain. A draw where
> the top backs collapse is a draw where replacement is low and the survivors are worth more.
>
> A player whose position had no replacement baseline in any draw gets a null VORP, and the
> production build withholds him from the published board with a counted quality check rather
> than shipping an invented zero. With a production-sized pool that never fires.

### Superflex future extension

Would require joint QB/RB/WR/TE slot optimization. Do not fake superflex by reusing 1QB replacement ranks.

## 13. Fair ranking

Primary fair rank = descending expected or median simulated VORP. Pick one before final evaluation; preferred initial default is **median VORP** for robustness, while expected VORP remains visible.

Tie break is deterministic per `DATA_CONTRACTS.md`.

Do not bake upside preference into rank. Ceiling/floor are displayed separately.

> **Phase-4 implementation (ADR-034).** The choice was settled by measurement rather than
> preference, under a rule frozen before the evidence existed. Both statistics were scored
> against the realized VORP labels Phase 2 built, over the full eligible universe of every
> development season and every scoring x league preset. The rule allowed expected VORP to win
> only by materially improving top-K retrieval - the part of the board a draft sheet is
> mostly about, and the part ADR-029 recorded as Q1's weakness - without deteriorating global
> rank correlation or collapsing a position. The selected statistic, its evidence and the
> tie-break that applied are in `docs/experiments/phase4-simulation-ranking/`.

## 14. Natural tier segmentation

### 14.1 Requirement

Tiers are contiguous in fair-rank order. Number of tiers is not preselected.

### 14.2 Initial candidate: change-point segmentation

For each position or overall board (depending view), create a rank-ordered feature matrix from simulated VORP summaries, e.g. standardized:

```text
p25_vorp
p50_vorp
p75_vorp
uncertainty = p75 - p25
```

Run a contiguous change-point algorithm such as `ruptures.Pelt(model="rbf")`.

Penalty is a hyperparameter trained/tuned on development seasons according to stability + utility criteria, not visual preference.

### 14.3 Alternative candidate

Dynamic programming segmentation minimizing within-tier distribution distance (e.g. Wasserstein/quantile dispersion) plus a per-tier complexity penalty.

Implement only if the simpler PELT candidate proves unstable/unintuitive under measured tests.

> **Phase-4 implementation.** `ffdraft.tiers.dynamic` implements it, and the study reaches it
> **only** when a frozen rule refuses PELT - either no penalty in the grid is admissible or
> the promoted one fails the stability gate. Both attempts are recorded in the report, so an
> escalation is visible rather than inferred.
>
> The two algorithms optimize different things, which is the point. PELT with an RBF cost
> finds where the *kernel mean* of the feature vector changes. This one minimizes within-tier
> squared quantile distance, and because the L2 distance between two quantile functions on a
> common level grid is the 2-Wasserstein distance between the distributions, that is
> minimizing within-tier Wasserstein dispersion directly - the phrase this section uses.
>
> Three implementation choices: the solution is **exact** (contiguous segmentation with an
> additive per-segment cost is a shortest path, solved by dynamic programming in O(n^2) with
> prefix sums, which removes "a local optimum" from the list of things a boundary could be);
> it uses **three quantiles rather than four features**, because the interquartile spread the
> PELT candidate also passes *is* P75 - P25 and would be counted twice under an L2 cost; and
> its cost is **normalized per feature**, so a penalty means roughly the same thing under
> both algorithms and the frozen grid stays interpretable across them.

### 14.4 Boundary diagnostics

For each adjacent boundary compute diagnostics such as:

- P50 VORP cliff
- standardized effect size
- distribution overlap / probability lower player exceeds upper player
- bootstrap boundary frequency

These can power an explainable tooltip later.

### 14.5 Stability test

Bootstrap/re-simulate model outputs and rerun segmentation. Track:

- boundary frequency by rank interval;
- adjusted Rand index or equivalent membership similarity;
- singleton rate;
- average tier count.

Tier algorithm promotion requires a declared stability threshold chosen during development and documented in the tier method card. Avoid inventing an arbitrary threshold in code without evaluation.

> **Phase-4 measurement (ADR-035).** The thresholds were declared in `phase4_tier_stability_v1`
> before any tier existed, and the promoted segmentation **fails** one of the six. The
> failure is specific and worth reading carefully, because it is not "the algorithm is
> wrong":
>
> | Quantity | Bar | Measured |
> |---|---|---|
> | bootstrap adjusted Rand | >= 0.60 | 0.865 |
> | boundary agreement | >= 0.50 | **0.239** |
> | singleton rate | <= 0.20 | 0.040 |
> | tier-count CV | <= 0.25 | 0.045 |
> | monotonic tier pairs | >= 0.80 | 0.845 |
> | cross-preset ARI | >= 0.50 | 0.529 |
>
> **Membership is reproducible; boundaries are not located.** Over 1,200 replicates the
> segmentation used 283 of 299 possible cut sites at least once and only 4 survived in a
> majority. The median promoted boundary sits on a 0.55-point P50 cliff against a 80-130
> point P10-P90 width, and the median probability that the player below a boundary outscores
> the player above it is 0.497 - a coin flip.
>
> The cause is a conflict between two frozen rules rather than a property of either
> algorithm. `max_largest_tier_share = 0.25` forbids any tier holding more than a quarter of
> a 300-deep board, but the deep tail of that board genuinely is one large near-replacement
> group; the rule therefore forces cuts inside a flat region, which is exactly what a
> bootstrap cannot reproduce. The same grid offers penalties whose boundary agreement passes
> (3.0 at 0.517, 8.0 at 0.500) and both are inadmissible on largest tier share. Neither
> threshold was moved after the fact; the remedy is a new rule version with its own evidence.

> **Phase-4 implementation (ADR-035).** `ffdraft.tiers` implements the PELT candidate on the
> rank-ordered matrix of standardized P25, P50, P75 and interquartile spread of simulated
> VORP, with `min_size=1` so a genuinely isolated top player may stand alone. The penalty
> comes from a fixed six-value grid declared before any of it ran; there is no search outside
> the grid and no extra value added after seeing the diagnostics.
>
> **The bootstrap resamples simulated seasons, not players.** Tiers are a function of the
> Monte Carlo VORP distribution, so the honest question is how much of the board is a
> property of the model rather than of these particular draws. Each replicate resamples draw
> indices with replacement, recomputes every player's VORP summary, **re-ranks** the board and
> re-segments it - holding the fair ranks fixed would flatter every boundary, because the
> ranking comes from the same draws.
>
> Every boundary carries diagnostics computed identically for boundary and non-boundary
> adjacent pairs - the P50 cliff, a standardized effect size, and the probability the lower
> player outscores the higher one under a transparent normal proxy - which is what makes
> "this boundary separates more than a typical pair inside a tier" a ratio rather than an
> impression. Thresholds, results and the promoted penalty are in
> `docs/experiments/phase4-tier-segmentation/` and `models/cards/tier-method.md`.

## 15. Tier labels

Ordinal 0 -> `S`, 1 -> `A`, 2 -> `B`, etc.

If the board requires more segments than comfortable letter labels, maintain semantic tier ordinal in data and allow UI labels such as `Late 1`, `Late 2` after `F`. Do not merge statistically distinct tiers solely to keep a meme-style alphabet.

> **Phase-4 implementation.** `ffdraft.tiers.labels` maps ordinal 0-6 to `S` through `F` and
> everything deeper to `Late 1`, `Late 2` and so on. The ordinal is the data and the letter is
> presentation: nothing downstream computes with a letter, and a letter carries no claim
> beyond "the segmentation put a break above this group".

## 15.1 Phase-5 status: A0 only, and what it is

Sections 16 and 17 describe the **learned** arbitrage design. None of it is built, and ADR-010 says why on measured source evidence: MyFantasyLeague's historical export is a season-long aggregate recomputed at request time, so a historical "market cost" embeds drafts held after the season's outcomes were partly known. There is no honest realized-surplus label to fit against, and there will not be one until at least three draft seasons of this project's own point-in-time snapshots exist.

What ships is **A0**, frozen in `ffdraft.arbitrage` (ADR-040):

```text
rank_gap           = market_adp - fair_rank            # positive = bargain
regional_value_gap = ln(market_adp / fair_rank)        # same sign, region-normalized
arbitrage_score    = midpoint percentile of regional_value_gap, within one preset block
```

Fair rank is the promoted median simulated VORP (ADR-034). **Tier ordinals and tier edges are not inputs**: the tier stability gate failed (ADR-035) and fair rank did not, so the failed quantity does not propagate into the arbitrage score, and tier instability is deliberately *not* turned into an arbitrage confidence penalty.

`expected_surplus_vorp` and `p_positive_surplus` are null on every row and are not approximated. `confidence` is a data-quality rubric, not a probability (ADR-041). `market_trend` is a trailing seven-day slope over retained snapshots and is null until three observation days spanning three days exist (ADR-042).

## 15.2 Historical injury features: a 2027 refresh candidate, not a Phase-5 addition

Integrating Sleeper's current injury data (ADR-043) makes an adjacent idea tempting: nflverse publishes historical weekly injury reports, so the intrinsic model could learn from prior-season injury history. It probably should, eventually. It must not now.

Adding the family would require a new feature-set version, a full historical feature rebuild, a new rolling evaluation, a new candidate comparison — and a **new final holdout**. The 2025 holdout was evaluated once and is spent (ADR-036). There is no untouched season left to promote a new feature set against in 2026, and promoting one without a holdout would abandon the discipline that makes every other number in this project mean something.

A future refresh may investigate, only where each can be reconstructed leakage-safely against the draft anchor and the licensing and semantics still hold:

- prior-season injury-report weeks;
- repeated limited/DNP practice patterns;
- prior-season games missed by injury category;
- recurring body-part or injury-category signals.

`intrinsic_core_v1` is unchanged, no `intrinsic_core_v2` exists, and `intrinsic-cb-hurdle-v1` was not retrained. **The current Sleeper annotations are not a substitute for model features**: they describe today, the model has never seen them, and a reader looking at an injury badge beside a fair rank is looking at two independent things (ADR-044).

## 16. Arbitrage target construction

### 16.1 Market cost curve

For each historical season/scoring/league cohort, estimate the typical **realized actual VORP** delivered by a player selected at market pick `p`.

Use a robust smooth/monotonic curve fitted only on training seasons/fold-allowed data. Candidate methods:

- isotonic regression after appropriate transformation;
- monotonic spline;
- rolling/LOESS with monotonic enforcement.

The relationship must generally decline with later draft cost; enforce/diagnose this rather than allowing noisy upward market-value curves.

### 16.2 Realized surplus label

For player i:

`surplus_i = actual_vorp_i - market_expected_actual_vorp(adp_i)`

This means a late-round 40-VORP season can be excellent if that draft slot normally produces little value, while an early first-round 40-VORP season may be a disappointment.

### 16.3 Fold isolation

When evaluating season Y:

- market expected-value curve is fitted without Y outcomes;
- intrinsic fair rank/DraftValue for Y is generated by an intrinsic model trained without Y outcomes;
- any arbitrage feature normalization is learned without Y.

## 17. Arbitrage features

Allowed:

- intrinsic fair rank
- intrinsic expected/median VORP and quantiles
- intrinsic uncertainty
- position
- age/rookie/context features already allowed intrinsically
- market ADP/rank
- ADP spread/sample size
- fair-rank minus market gap
- daily/weekly ADP movement computed from retained historical snapshots
- cross-source market divergence if optional source is legally allowed

Avoid raw expert rank unless benchmark/feature use is explicitly legally approved and a separate experiment proves value. The preferred production arbitrage system should work without FantasyPros.

## 18. Arbitrage candidate models

### A0 — deterministic baseline

Primary score ingredients:

- positive `market_adp - fair_rank` gap
- normalized by draft region (a 12-pick gap at pick 15 differs from pick 150)
- discount low-sample/high-dispersion ADP
- optional trend signal

Output percentile 0–100.

This is launchable if historical ML data is insufficient.

### A1 — continuous surplus regressor

LightGBM or similarly simple tabular model predicting realized surplus VORP.

### A2 — positive-surplus classifier

Predict `P(surplus > 0)` and calibrate probability.

Could be paired with A1 but only if extra output adds user value and validation supports it.

## 19. Arbitrage promotion gate

An ML model is promoted only if it improves on deterministic A0 in multiple chronological holdouts.

Predeclare a primary metric combination, for example:

- higher Spearman/IC on realized surplus in >= 2/3 latest holdouts; and
- higher top-decile realized-surplus uplift; and
- no severe calibration failure if probability is exposed.

Do not define a fake universal numeric threshold before seeing scale. Define the rule structure first, then freeze actual thresholds before final holdout.

If the learned model loses, ship A0 and keep collecting data.

## 20. Fair pick vs ADP presentation

`fair_rank` is the intrinsic rank. It is not necessarily a literal recommended draft slot if the user can wait and exploit market availability.

Therefore the UI should distinguish:

- **Fair Rank:** where the player belongs by intrinsic value.
- **Market ADP:** where drafts typically take him.
- **Value Gap:** difference.
- **Take-by / availability guidance:** optional future derived metric; do not invent it without a validated availability model based on actual pick distributions.

## 21. Model confidence

Do not expose fake precision from an arbitrary 0.83 "confidence" score.

Confidence can be derived from transparent data/model diagnostics, e.g.:

- predictive interval width percentile
- training-domain distance / rookie/low-sample flag
- source completeness
- ensemble disagreement if an ensemble exists

Public confidence label may be `high/medium/low` with methodology, or a normalized score if calibrated. It must have a defined meaning.

> **Phase-4 implementation.** The tier artifact publishes `uncertainty` = the interquartile
> range of simulated VORP (`p75_vorp - p25_vorp`), which is a width in fantasy points with a
> stated meaning rather than a manufactured 0-100 score. Data-quality context travels
> separately in `quality_flags`: `rookie`, `no_prior_season_stats`, `no_depth_context`,
> `no_current_roster_entry` and the current roster status codes. Nothing here is a learned
> confidence, and no single number pretends to combine them.

## 22. Model cards

Every promoted intrinsic/arbitrage model needs a Markdown + JSON card with:

- purpose
- version
- training window
- data sources
- features and forbidden features
- target
- fold definitions
- hyperparameters
- primary/secondary metrics
- year/position slices
- calibration
- known limitations
- fairness not relevant in human-demographic sense, but data coverage/rookie/position biases must be discussed
- artifact hash
- code SHA
- promotion decision

> **Phase-4 implementation.** `ffdraft model-card` generates `models/cards/intrinsic-<version>.{md,json}`
> and `models/cards/tier-method.{md,json}` from the committed experiment reports and the model
> artifact. They are generated rather than written, for the same reason
> `docs/FEATURE_DICTIONARY.md` is: a number in a card that no command produces is a number
> that can drift.

## 23. Important limitations to state publicly

- fantasy outcomes have substantial injury/role randomness;
- independent-player Monte Carlo omits teammate/team correlations in V1;
- current free injury history may be incomplete after nflverse source changes;
- rookie projections are lower-information;
- ADP sources may represent specific platforms/league cohorts rather than all fantasy players;
- model rank is decision support, not certainty.

> **Phase-4 additions, all measured rather than asserted.**
>
> - **There is no preseason injury feature, in any season.** No nflverse source publishes an
>   injury report at a draft anchor (ADR-011), so a player entering the season hurt looks
>   healthy to this model. This is a coverage gap in the sources, not an oversight.
> - **The 2021 horizon boundary was measured and left in place.** A horizon-normalized target
>   was built and rejected (ADR-032); season totals still sit on a ~6% different scale either
>   side of 2021.
> - **Pooled interval coverage overstates the interval width** because the promoted model
>   represents "never plays" as a genuine atom at zero. Coverage is reported split by whether
>   the player appeared in a game.
> - **The availability/performance dependence is estimated on active players only**, because
>   points per game is undefined for the rest, and extrapolated to everyone.
> - **Tier boundaries move between builds.** How much is measured by bootstrap and published;
>   deep boundaries are far less stable than the top of the board.
> - **Current roster status is metadata, never signal.** It can annotate a published row or
>   remove a retired player from the board, but it cannot move a prediction: it has no
>   development-era support and could not be validated.

---

# Part II — The rest-of-season model (`intrinsic-ros-v1`, Phase 11)

Sections 1-23 describe the **preseason** intrinsic model. Everything below describes a
second, separately trained and separately validated model that answers a different question:

> From the end of the current NFL week, what is this player's distribution of fantasy value
> over the remaining fantasy season?

The two models share the scoring engine, the simulation machinery, the metric definitions
and the Phase-2 feature table. They share no target, no fold definition and no promotion
rule, because "how many points will this player score this season" and "how many points are
left in this season" have different information environments and different failure modes.
`intrinsic-cb-hurdle-v1` is untouched by everything below.

## 24. Rest-of-season grain and cutoff

One row per `season × through_week × player_id × scoring_preset`.

The cutoff rule is `ros_cutoff_v1` (`ffdraft.ros.cutoff`):

> A snapshot **through week N** of season Y may use every completed regular-season week
> `1..N` of season Y and every season strictly before Y, and nothing else. It predicts weeks
> `N+1` through the fantasy horizon's last week of season Y.

Three consequences, each a decision rather than an inevitability:

- **The horizon is the project's existing one, unchanged** (section 3). A rest-of-season
  label that included the excluded final NFL week would be a different quantity from the
  preseason label it has to be comparable with.
- **`through_week = 0` is deliberately absent.** That snapshot is the preseason board, and
  the preseason board is `intrinsic-cb-hurdle-v1`'s job.
- **The last modelled snapshot is `last_week - 1`.** A snapshot through the final scored week
  has an empty remaining horizon and no label to learn from.

Fifteen snapshots per pre-2021 season, sixteen from 2021 on.

**Operational counterpart.** A production week-N snapshot may only be built once the upstream
weekly release covering week N exists. The rule says week N is *available*, not that week N
has been played.

## 25. Rest-of-season universe

The universe at a cutoff is the union of two populations that are both observable at that
cutoff:

1. the season's leakage-safe **preseason eligible universe** (section 4);
2. everyone with at least one scored appearance in weeks `1..N`.

The second half is what stops a mid-season arrival from being invisible until the following
August. The first is what stops the dataset from containing only players who worked out: a
preseason-universe player who never appears keeps a row with a zero label, for exactly the
survivorship reason section 4 gives.

The rule is a **cutoff** rule, not a season rule. A player outside the preseason universe
exists in the dataset only from the snapshot that first observes him; emitting a week-3 row
for a player who signs in week 9 would put the fact of his arrival into a snapshot taken six
weeks before it (ADR-068).

## 26. Rest-of-season targets

Three quantities per snapshot, all summed over weeks strictly after the cutoff:

| column | meaning |
|---|---|
| `actual_remaining_games` | appearances after the cutoff — the availability half |
| `actual_remaining_ppg` | fantasy points per remaining appearance, null when there are none |
| `actual_remaining_points` | their product, and what a rest-of-season board is ranked on |
| `remaining_horizon_weeks` | scored calendar weeks after the cutoff, byes included |

A player who never plays again scores **zero, not null** — the same rule, and the same
reason, as the preseason label.

**The split reconciles.** `points_to_date + actual_remaining_points` equals the season total
`ffdraft.scoring.engine` produces for the same player, checked as a *critical* build check
rather than asserted. The two paths share the panel but not the arithmetic, so a
cumulative-window bug shows up as a failed check rather than as a plausible-looking number.

## 27. Rest-of-season features

`ros_features_v1` (`ffdraft.ros.dictionary`), built in two blocks.

**The preseason block is inherited, not re-derived.** Every column of Phase 3's frozen
`intrinsic_core_v1` selection is a Phase-11 input under exactly its Phase-2 declaration.
Those columns are built from evidence dated before the season's draft anchor, so they are
available at every in-season cutoff by construction. Their leakage argument, their
forbidden-feature audit and their source lineage carry over unchanged.

**The in-season block is new**, and every column of it is a cumulative or windowed read of
weeks at or before the cutoff, in six families:

| family | examples |
|---|---|
| `cutoff` | `through_week`, `remaining_horizon_weeks`, `season_share_remaining` |
| `in_season_availability` | `games_share_to_date`, `weeks_since_last_game`, `consecutive_weeks_missed`, `team_remaining_scheduled_games` |
| `in_season_production` | `ppg_to_date`, `points_per_week_to_date`, `ppg_last3`, `ppg_trend`, `points_sd_to_date` |
| `in_season_opportunity` | `target_share_to_date`, `snap_pct_mean_to_date`, `snap_pct_trend`, `expected_points_per_game_to_date` |
| `in_season_efficiency` | `yards_per_target_to_date`, `catch_rate_to_date`, `td_per_opportunity_to_date` |
| `in_season_team_context` | `team_points_per_game_to_date`, `team_pass_rate_to_date`, `team_changed_in_season` |

Three implementation decisions worth stating:

- **Team context accumulates over the weeks the player actually played.** A share is his
  volume over his team's volume *in the same games*, so a player who missed six weeks is
  compared against the six games he was there for.
- **Rate features have declared minimum denominators.** Below the floor the column is null,
  and null reaches LightGBM as "unknown" rather than as a made-up mean.
- **`points_per_week_to_date` deliberately collapses availability and rate**, because the
  two are not independent and a model given only the conditional rate would systematically
  overrate a player who has missed half the season.

### 27.1 Forbidden in-season features

The intrinsic firewall (section 6) is unchanged and is audited by the same
`audit_intrinsic_feature_names` over the Phase-11 input list. In addition:

- **No injury or practice-report status.** nflverse publishes weekly injury reports, but this
  repository has never ingested them, has no measured historical coverage for them and has no
  production capture path for them. Admitting them on the strength of "the current data
  exists" is exactly what roadmap 11.3 forbids. `weeks_since_last_game`,
  `consecutive_weeks_missed` and `games_share_to_date` are the football-only proxies, and the
  gap is recorded rather than papered over (ADR-070).
- **No depth-chart or roster snapshot**, for the same reason: no historical point-in-time
  parity below 2025.
- **No ESPN roster or start percentage** (ADR-112). They are crowd expectation, which section 6
  forbids, and they have no point-in-time history before 2026-10-17. The rest-of-season and
  weekly models read none, and `tests/contract/test_architecture_boundary.py` proves no
  value-producing module can import them.
- **No recent-form window or breakout category** (ADR-113). They are descriptive summaries for
  the Opportunity Board, published after every model has run; no model reads them, no model
  changed to produce them, and the same boundary test proves no value-producing module can
  import `ffdraft.signals.recent`.

## 28. Rest-of-season evaluation protocol

`ros_folds_v1`. Chronological and season-blocked: every fold trains on seasons strictly
before the season it is scored on, and the split is by season alone. Weekly snapshots are
never split across years — a player contributes sixteen highly correlated rows to a season,
so a random split would measure interpolation rather than forecasting.

- **Training window:** from 2017, inherited from Phase 3's measured W2 decision (section 7)
  rather than re-litigated.
- **Development validation seasons:** 2020-2024, expanding window, minimum three training
  seasons.
- **Sealed season:** 2025, behind its own confirmation token (ADR-069).

**The evaluation cell is one week's board** — `season × through_week × position ×
scoring_preset`. Within one week's board every row is a different player, which is the unit a
fantasy decision is actually made over and which keeps the paired bootstrap from resampling
the same player sixteen times as if the repeats were independent (ADR-072). Macro means
across cells then weight a week in September the same as a week in December.

## 29. Rest-of-season baselines

Four, all implemented and all reported (roadmap 11.4):

| id | definition |
|---|---|
| `R0` | Release 1's preseason expectation for the same player-season, prorated by the share of the scored horizon still ahead. The expectation is Phase 3's B0, refitted inside each ROS fold. |
| `R1` | Points per appearance so far × an expected remaining-games count built from the player's own appearance rate and his team's remaining schedule. |
| `R2` | `w·R0 + (1-w)·R1` with `w = k/(k + games_to_date)`; `k` chosen inside the fold from a predeclared grid on an inner chronological split. |
| `R3` | The training-fold mean of remaining points within `(position, games-played band, remaining-weeks band)`. Knows nothing about the individual player. |

All four emit the same five quantiles, from out-of-sample training residuals on an inner
chronological split. Giving a baseline a fabricated fixed-width interval would make the
probabilistic comparison meaningless.

**The comparator is chosen by rule, not by taste.** The declared baseline with the lowest
development macro pinball loss becomes the one the candidate must beat; ties resolve on macro
MAE, then on declaration order. That removes the only incentive a gate author has to pick a
weak comparator, and it was decided before any of the four had been measured.

## 30. The rest-of-season candidate

`RC1` (`rc1_ros_hurdle_v1`) — remaining availability × conditional remaining performance,
composed by Monte Carlo through a Gaussian copula. It is the **only** candidate: building a
second architecture before the first has cleared the declared baselines would be optimizing
for interest rather than for evidence.

The separation is even more clearly right here than it was preseason: **53.7% of modelled
snapshot rows have zero remaining games**, because a rest-of-season universe is full of
players who will not appear again.

| component | target | fitted on |
|---|---|---|
| availability | `actual_remaining_games / remaining_horizon_weeks` | every training row |
| performance | fantasy points per remaining appearance | training rows with ≥ 1 remaining game |

Modelling the availability *rate* rather than the count is what keeps a sixteen-week horizon
and a one-week horizon comparable inside one training window; at prediction time it is
multiplied back by the row's own remaining horizon and rounded to whole games.

**Nothing is tuned.** Q1's predeclared LightGBM configuration is reused unchanged — no grid,
no early stopping, no feature-selection loop. The one parameter that differs is the thread
count, and it is a speed setting rather than a modelling choice: LightGBM's `deterministic`
and `force_row_wise` modes make a multi-threaded fit bit-identical to a single-threaded one,
which a test asserts rather than assumes.

**Monte Carlo stream keys include the cutoff.** A player appears at every snapshot of his
season; keying the draws on `player_id` alone would give week 4 and week 5 the same uniforms
and make their Monte Carlo error perfectly correlated.

## 31. Rest-of-season promotion gate

`ros_promotion_v1`, frozen and committed before the comparison ran.

1. **Probabilistic improvement is mandatory.** Lower macro mean pinball loss than the primary
   baseline, with the paired bootstrap 95% interval entirely below zero.
2. **Point accuracy may not deteriorate materially.** Macro MAE at most 1% worse. Not
   required to improve.
3. **Ranking stays competitive.** Macro Spearman may fall by at most 0.010.
4. **No hidden cohort collapse.** For every position and every predeclared cohort with at
   least 200 rows: MAE at most 5% worse, Spearman at most 0.030 worse, P10-P90 coverage
   inside [0.60, 0.95].

### 31.1 `ros_promotion_v2` — the successor, and why v1's clause 4 was mis-specified

`ros_promotion_v1` above is retained verbatim, still evaluated and still reported. `RC1` failed
it. What follows does not repeal that.

**A P10-P90 interval covers 80% of outcomes only for a continuous target.** With `F` the true
predictive CDF and `F⁻¹(u) = inf{y : F(y) ≥ u}` the generalized inverse a quantile model
reports, a perfectly calibrated closed interval covers `F(F⁻¹(0.90)) − F(F⁻¹(0.10)−)`:

- continuous `F` → exactly 0.80;
- an atom of mass `p ≥ 0.10` at zero, `Y` bounded below by it → exactly **0.90**, however large
  the atom;
- an atom of mass `p ≥ 0.90` → both quantiles are zero, the interval is a **point**, coverage is
  `p`, which can exceed 0.95.

The rest-of-season target is 56.8% zeros overall and 88.5% on the zero-current-games cohort, so
the third case is not hypothetical. **A perfectly calibrated forecaster with an interval of
width zero fails v1's ceiling** — the clause refuses the narrowest possible correct interval.

The climatological reference (`ffdraft.ros.reference`) measures the same thing empirically: the
coverage a calibrated forecaster that knows the evaluation cell and the cohort but nothing about
the player attains, computed from outcomes alone. Across the twenty-two development cohorts it
is **0.843-0.926** — never near 0.80, and 0.926 on the cohort v1 refused `RC1` for.

**v2 keeps the intent and moves it onto quantities that survive an atom.** Clauses 1-3 are
unchanged. Clause 4 becomes five sub-clauses:

| | clause | change |
|---|---|---|
| 4a | cohort MAE at most 5% worse | unchanged from v1 |
| 4b | cohort Spearman at most 0.030 worse | unchanged from v1 |
| 4c | cohort mean **pinball loss** at most 5% worse | **new** — proper, atom-safe, the local analogue of clause 1 |
| 4d | interval fails only if wider than **both** the baseline's **and** climatology's | **replaces** the coverage ceiling |
| 4e | coverage within **±0.15 of the cohort's attainable coverage** | **replaces** the absolute band |

Pinball loss is proper and is defined for a mixed discrete–continuous target, so 4c is the
clause that actually detects a distributionally worse forecast — and, because pinball punishes
both over- and under-wide intervals, it is also the real safeguard against a lazily wide model.
4d is a backstop for the pathological case: "so wide it says nothing" means *wider than knowing
nothing*, and climatology is what knowing nothing looks like. An atom makes a calibrated
interval **narrower**, so 4d cannot be tripped by what tripped v1.

**4e is not a loosening.** Its tolerance is v1's own upper allowance (0.95 − 0.80) applied to
both sides, which tightens the under-coverage allowance from 0.20 to 0.15. On a continuous
cohort the reference is 0.80 and 4e reduces to `[0.65, 0.95]`. A test asserts that a cohort
covering 0.62 passes v1 and **fails** v2.

ADR-075 has the full argument; ADR-077 records the production decision it led to.

The twelve required cohorts are roadmap 11.3's own edge-case list — rookies, veterans, 0/1-2/3+
current-season games, players returning from a long absence, mid-season team changes,
in-season arrivals, high-draft-capital underperformers, high-capital rookies, early/mid/late
season phase, and the widest decile of the frozen baseline's own interval — so "we did not
check the returning-from-injury cohort" cannot happen by omission.

## 32. Rest-of-season value above replacement

Public naming is deliberately distinct from the preseason board's: `ros_fair_rank`,
`ros_expected_vorp`, `ros_vorp_p25/p50/p75`, `ros_tier`. A reader who sees `fair_rank` is
entitled to assume it is the draft one.

The draw loop, the sampler, the per-player seeding and the fair-ranking tie-break are
Release 1's (sections 11-13), called with a different **replacement interpretation**:

| rule | meaning |
|---|---|
| `fresh_allocation` | the best player nobody *starts*, after allocating the whole board into the league's starting slots — Release 1's preseason rule, i.e. draft opportunity cost |
| `rostered_depth` | the best player nobody *rosters*, after the starting slots and `teams × bench` bench places are filled — i.e. waiver opportunity cost |

The bench is filled by **surplus over the starting-slot baseline**, not by raw points.
Filling it by points would hoard quarterbacks, whose raw totals dwarf every other position
and whose marginal value over a freely available quarterback is almost nothing.

`ros_replacement_v1` decides between them: the in-season interpretation is used unless the
two are indistinguishable on the published board, in which case Release 1's rule is retained
for continuity. The measured outcome is in ADR-071 and in
`docs/experiments/phase11-ros-value/`.

Convergence (`phase4_convergence_v1`), tier-penalty selection (`phase4_tier_v1`) and tier
stability (`phase4_tier_stability_v1`) are the frozen Release 1 rules, reused unchanged: they
are pure functions of measured evidence stated on quantities a reader of the board sees, so
reusing them holds the rest-of-season board to the same bar as the draft board rather than to
a bar invented for it.

## 33. Rest-of-season explainability

`ros_attribution_v1` (`ffdraft.ros.attribution`) produces exact TreeSHAP contributions for
each component separately:

```text
availability_top_positive_contributors[]
availability_top_negative_contributors[]
performance_top_positive_contributors[]
performance_top_negative_contributors[]
```

This is **engineering observability, not a product surface**. Nothing here is published to
the frontend; it exists so an engineer looking at a ranking that seems wrong can see which
features moved availability and which moved performance, instead of guessing from raw feature
values. A ranking pathology is nearly always one component or the other, and pooling them
would hide which.

The contributions of one row sum, with the base value, to exactly the booster's own
prediction — asserted by a test, because a summation identity that silently stops holding is
how an attribution becomes decorative.

## 34. The weekly start/sit model (`weekly-startsit-v1`, ADR-096)

A decision-layer model, not a third intrinsic model. It answers one question, "what will he
score in his next game, given that he plays", as a distribution, so the Start/Sit tab can
compare two to four players at the reader's own matchup margin. It reads the rest-of-season
snapshot and the week's game, including the sportsbook total and spread. Nothing upstream reads
it (§27.1 still binds both intrinsic models; `tests/leakage/test_weekly_firewall.py`).

The model card is generated: `models/cards/weekly-startsit-v1.{md,json}`
(`uv run ffdraft weekly-model-card`). This section states the design; the card carries the
numbers.

### 34.1 Frozen before evidence

Everything a comparison could be shopped over is in `src/ffdraft/weekly/frozen.py`, committed
(`4f62112`) before the development run that reads it: target, features, parameters (350
rounds, learning rate 0.03, 15 leaves, minimum 200 rows per leaf, seed 20260930), quantile
levels, tail rule, baselines, decision pools, promotion rule and the sealed season. Its
configuration hash (`692c1886548cde7f`) is checked at artifact load, so a change to any of them
is a new model, not a refit.

### 34.2 Grain, target and features

- **Grain** — `season × target_week × player_id × scoring_preset`, for QB/RB/WR/TE: one row per
  rest-of-season snapshot whose player appeared in the next scored week (155,634 rows,
  2017–2025).
- **Target** (`next_game_points_given_appearance_v1`) — the next week's fantasy points for
  players who appeared in it (a stats row or an offensive snap). A missed game is not a zero
  here: availability is a separate question, which the page answers with the official report
  and its measured appearance rate.
- **Features** — the rest-of-season snapshot's features at the cutoff (form, role,
  availability, offence, track record), plus **game** (total, this team's margin and implied
  points, home, rest advantage, roof) and **opponent** (allowed points to the position through
  the cutoff, shrunk toward the league over 4 games, with its prior-season value and games).
  Opponent sums are integer hundredths, so the dataset is byte-reproducible (ADR-096).

### 34.3 Evaluation (`weekly_promotion_v1`)

Rolling origin: each season 2020–2024 is predicted by a model trained from 2017 to the season
before, with conformal offsets from the last training season. Baselines, fitted on the same
folds: **B0** season-to-date rate, **B1** last-three form, **B2** a shrunk rate scaled by the
implied team total (B2 already reads Vegas, so the candidate has to beat the market's own
signal, not ignore it).

Primary metrics, declared before the run:

- **pinball loss**, macro-averaged over position × preset cells — the distribution;
- **pairwise start/sit accuracy** over every same-position pair in each week's decision pool
  (top QB 24, RB 48, WR 60, TE 24 by B0), with a week-clustered bootstrap interval on the gain
  over the best baseline — the decision the page makes;
- **pairwise Brier** of the head-to-head probability — the number the page prints;
- **coverage** of the P10–P90 (0.75–0.85) and P25–P75 (0.45–0.55) bands.

The sealed 2025 season was scored with its own token and a recorded reason; the results, and
why it was scored twice, are in ADR-096.

### 34.4 From quantiles to a decision (`quantile_distribution_v1`)

Seven quantiles become a distribution by linear interpolation of the inverse CDF, with a lower
tail one adjacent-segment wide and an upper tail two wide (weekly points are right-skewed), read
at 200 midpoints. Then:

- P(A > B) — every grid point of A against B's grid, ties half: exact for the discretised
  pair, and the probability the pairwise Brier scored;
- P(win the week) — `mean Φ((μ + x) / σ)` over the player's grid, `μ` the reader's margin from
  every other slot, `σ` the measured margin uncertainty (§34.5);
- the **flip margin** — where two players' P(win) cross, by bisection;
- same-game pairs through a Gaussian copula at the measured ρ; three or four players through a
  fixed Halton point set, so P(top of the set) is the same on every reload.

The Python half (`ffdraft.weekly.distribution`) scored the evaluation; the TypeScript half
(`web/src/data/startsit.ts`) is held to a golden vector the Python half writes.

### 34.5 Published measurements

Each is measured, none assumed; all come from out-of-fold predictions or from outcomes, and
travel on the build metadata:

- **margin σ** — the variance of starters' actual points around the out-of-fold median, by
  position, summed over a standard lineup (QB, 2 RB, 2 WR, TE, 2 FLEX) for both sides. Kickers
  and defences are not modelled, so the true uncertainty is slightly larger, and the page says
  so;
- **same-game correlation** — Spearman correlation of teammates' (by position pair) and
  opponents' probability-integral transforms, converted to the copula's ρ by `2 sin(πr/6)`;
- **startable thresholds** — per league size, preset and position, the points of the last
  starter when every roster fills its lineup from that week's actual scores, before 2025;
- **designation appearance rates** — among QB/RB/WR/TE players the official report designated
  for a game, the share who appeared in it, within scored weeks.

### 34.6 Serving rules

- A player whose team is on **bye** publishes as `bye`.
- A game already **kicked off** stays published, marked, and is locked on the page.
- A game **without a posted line** publishes as `lines_pending`, with no distribution. Every
  training row had a line, so the model reads a missing line as a zero-point total; imputing a
  line would invent a market number. `test_the_committed_model_reads_a_missing_line_as_zero`
  pins that reason.
- An **unannounced retractable roof** (recorded only after kickoff) takes the home stadium's
  state from its latest earlier home game this season; with none it stays missing and reads
  as open air. The effect is small (roof on vs off: median 0, 95th percentile 0.40 points on
  2025 rows) and it never fires on history, where every roof is recorded.
- A **verified fixed roof wins** (ADR-099 amendment). Where the game's venue in the registry is
  `open` or `dome` and the schedule's roof contradicts or omits it, `game_indoors` follows the
  venue. nflverse files three open-air 2026 games abroad as `dome`: the MCG, the Stade de
  France and Munich. Training passes no registry, and the rule changes no 2017–2025 value
  (247 recorded stadium-season roofs at fixed-roof venues agree), so serving reads what
  training read for open-air venues abroad. `weekly_context.roof_agreement` holds it.
- The **explanation** is grouped TreeSHAP by feature family, plus baseline, calibration and
  rearrangement terms, and it sums to the published median (`weekly.driver_account_closes`).

### 34.7 Refit

Once a season, after the last scored week, to add a season; never in season; never in a
workflow (`test_the_refresh_never_fits_or_scores_the_weekly_model`). The commands are in
`docs/OPERATIONS.md` §16.7.

## 35. The game-day context layer and `weekly-startsit-v2` (ADR-099)

v1 (§34) reads a player's role, form and track record, his offence, the opposing defence's
allowed points and the game's sportsbook lines. v2 asks whether three more things improve the
week: **weather at kickoff**, **his offence's health** and **the opposing defence's health**.
Each is a candidate *family* that must earn its place over v1 by a rule frozen before the
evidence. Vegas lines already price much of weather and of a key injury, so "no
incremental value" is a live outcome and is reported as such. Nothing upstream reads any of
it (§27.1; `tests/leakage/test_weekly_firewall.py`; the forbidden-feature guard refuses every
v2 name).

### 35.1 Frozen before evidence

`src/ffdraft/weekly/frozen_v2.py`, committed as `f62f849` (2026-10-01 17:46 UTC) before the
development run, with the venue registry, the measured forecast-error map and the evaluation
code: families, five variants (`v1`, `v1+weather`, `v1+lineup`, `v1+defense`, `v1+all`),
baselines (v1 refitted per fold, B0–B2), development folds 2020–2024, 2025 as previously
examined evidence, the decision cutoff, `weather_training_parity_v1`,
`weekly_family_selection_v1`, the prospective holdout and `weekly_promotion_v2`. Every
variant's configuration hash includes the weather map's digest (`d574a22a8b59a078`); the
all-family spec hashes to `2450ff6a238cb902`. v1's hash is unchanged (`692c1886548cde7f`).

### 35.2 His offence's and the opposing defence's health (`lagged_starters_v1`)

* **Starters** are lagged and snap-based: per team and group, the players with the highest
  mean snap share over the team's last three games through the cutoff (a missed game is
  zero), with a floor of 0.30 — OL five (T, G, C, OL, OT, OG), QB one, CB three (CB, DB), S two
  (S, FS, SS, SAF), DL four (DE, DT, NT, DL). A player who arrives after the cutoff cannot be
  a starter (`test_the_future_cannot_reach_a_starter`).
* **The report** is the target week's: `Out`/`Doubtful` count as confirmed absences,
  `Questionable` as uncertain, separately. A team whose report carries no game status at all
  is `null` on every input — unknown, not healthy — at training and serving alike (97–99% of
  historical team-weeks carry one).
* **Inputs.** `lineup`: OL starters out, OL questionable, QB out, the recent (last three
  games) share of the team's targets and carries held by ruled-out teammates, and of targets
  by questionable ones, his own share excluded. `defense`: CB, S and DL starters out; DBs and
  DL questionable.

### 35.3 Weather, and train/serve parity (`weather_training_parity_v1`)

* **Venue** from the registry (`config/venues.yaml`, docs/DATA_SOURCES.md §20.1), by stadium
  name first. `wx_roof_type` is 0 open, 1 retractable, 2 dome, `null` unresolved or
  `unverified` (no venue is `unverified` since `venues_v2`).
* **Weather only where it reaches the field.** Open-air games carry wind (mph), temperature
  (°F) and "precipitation expected"; dome games carry none (nothing reaches the field) and
  retractable-roof games carry none (the state is announced on game day; an earlier
  closed-roof game is not evidence about this one). Training and serving follow the same rule.
* **Serving** reads the newest retained forecast at the kickoff hour (NWS in the U.S.,
  Open-Meteo elsewhere). It is `null` when the capture is missing, older than 12 hours at the
  refresh, does not cover the kickoff, is more than 168 hours out, or is implausible (wind
  outside 0–60 mph, temperature outside −30–120 °F). Precipitation expected is a probability
  of at least 50%.
* **Training** cannot read a pregame forecast: none was archived for 2017–2025 at the kickoff
  hour. It reads the game book's recorded kickoff weather, `A`, and replaces it with what a
  forecast would have said, `a + b·A + e`. The map was measured on 289 open-air games of
  2024–2025, using day-before forecasts against the recorded values:
  * wind: `a = 1.96`, `b = 0.783`, residual SD 2.72 mph;
  * temperature: `a = −1.60`, `b = 1.018`, residual SD 3.37 °F;
  * `e` is a residual drawn from the measured pool by a hash of the game id;
  * recorded precipitation becomes "expected" with probability 0.50 when the game book names
    it, and 0.037 when it does not.

  Historical *actual* weather would overstate how much a forecast knows; this map trains on
  the noise serving will see. The day-before lead bounds the serving lead (at most ~14 hours)
  from above.
* **Coverage** (dataset build 2026-10-01): of 155,634 v1 rows, all resolve to a venue, 107,196
  are open air and 99,765 carry weather (the rest had no recorded wind or temperature);
  precipitation is expected on 7,017.

### 35.4 Every serve-time unknown is `null`

v1 had to refuse games without a line because training never saw one missing (§34.6). v2's
inputs are missing by design at some refreshes, and training contains the same `null`s, so
LightGBM routes them down its learned missing-value branch. `tests/unit/test_weekly_shadow.py`
holds serving to it:

* an all-`null` input row still yields a finite, ordered distribution;
* `null` predicts exactly as NaN and differently from zero;
* no forecast, a stale forecast, a dome, an unverified venue and a missing report each give
  `null` with a stated reason;
* a fresh `ok` forecast is the only path to a number.

### 35.5 Development comparison (`weekly_family_selection_v1`)

The variants use v1's rows, folds, decision pools, pairs and metrics. Each family is compared
with v1 refitted on the same folds. It is selected only if all of these hold:

* its pooled macro pinball is lower than v1's;
* the week-clustered bootstrap 95% interval of the row-level difference is above zero;
* it wins at least four of the five folds;
* the decision is not worse than v1's by more than 0.002 pairwise accuracy or 0.001 pairwise
  Brier.

If more than one family is selected, their union must pass the same test; otherwise v2 takes
the single best family. If none is selected, v2 is rejected at development and no artifact is
fitted. A selected v2 must also pass `weekly_promotion_v1`'s development clauses against
B0–B2.

2025 is scored with models trained through 2024 and printed, not used for any decision. The
report also prints a diagnostic: pinball on the rows where a family has something to say
(wind ≥ 15 mph, a starter out, and so on). It decides nothing.

The results are in `docs/experiments/weekly-startsit-v2/experiment.{json,md}` and §35.8.

### 35.6 Prospective holdout and promotion (`weekly_promotion_v2`)

v2's untouched holdout is the 2026 games that kick off after the freeze, scored only from
shadow records a production refresh retained **before** kickoff, using the last record per
player, preset and game (`ffdraft.weekly.prospective`). Records are never backfilled. The
minimum evidence is 8 complete weeks, 6,000 rows and 40,000 decision-pool pairs. Until it is
met, the evaluation reports counts and **insufficient evidence**.

There are at most two looks, each behind the token `PROSPECTIVE-WEEKLY-V2-2026`: a 99%
interval when the minimum is first met, and a 95% interval after the last scored week.

The looks are taken on schedule, by the weekly job `weekly-v2-prospective.yml`
(`prospective_looks_v1`, `ffdraft.weekly.prospective.due_look`; docs/OPERATIONS.md §16.9):

* **First look:** when the minimum is first met and the season is not over.
* **Final look:** once every horizon week is complete, unless the first look was decisive.
  A `promote` or `reject` at the 99% interim boundary ends the evaluation;
  `insufficient_evidence` leaves it to the final look. A minimum first met only after the
  season is over is the final look alone.
* **A complete week** (`outcomes_complete_v1`): every game kicked off more than six hours ago,
  and nflverse's weekly stats and snap counts both carry every team that played.
* **The ledger:** each look is recorded in the private store with the rows it judged before
  its verdict is shown, and a recorded look is never taken again.

The outcomes:

* **promote** — v2's pinball is below v1's with the interval above zero, its P10–P90 coverage
  is in 0.75–0.85, and Brier and accuracy are not worse;
* **reject** — the interval is entirely below zero, or coverage is outside 0.70–0.90, or Brier
  is worse by more than 0.005;
* **insufficient evidence** — anything else, which is not a rejection.

`tests/unit/test_weekly_prospective.py` exercises all three outcomes.

### 35.7 "Why this week" (`typical_week_shapley_v1`)

The published explanation answers "why is this week different from his usual week" at the
floor (P10), the median (P50) and the ceiling (P90).

* **The typical week** — the same model and the same player row, with the game inputs
  replaced by a weighted background of at most four reference games:
  * home and away at even weight;
  * indoors weighted by his team's share of completed home games under a closed roof or dome;
  * his team's mean total, margin and implied points over its completed games, shrunk toward
    the league by three games (the league itself when the team has none);
  * equal rest;
  * a league-average opposing defence.

  It uses only pregame information and is deterministic.
* **The account** is exact weighted baseline Shapley over the game groups (lines, venue,
  rest, roof, opponent), at every published level:
  `typical + Σ terms + calibration + rearrangement = published quantile`. It closes to
  7×10⁻¹⁵ in floating point and at two decimals as published
  (`weekly.explanation_account_closes`). Calibration is zero because both sides carry the
  same conformal offset; rearrangement is the change made by monotone sorting.
* **The page** shows a points chip only for a group whose published term at that exact level
  is at least 0.05. Everything v1 does not read is context without points. If v2 is promoted,
  its families join the groups the account splits by; until then the forecast and the injury
  report are context.

### 35.8 Evidence

ADR-099 carries the full table. In short: **his offence's health is selected** (Δ macro
pinball +0.0037, 95% interval [0.0030, 0.0052], 5 of 5 folds, accuracy +0.0014, Brier
−0.0007), mostly through running backs. **Weather and the opposing defence's health add
nothing measurable** over v1, which already reads the lines. v1 refitted per fold reproduces
its own committed report exactly. 2025 is consistent: 1.0941 vs 1.0970. v2 = v1 + `lineup`,
in shadow (`24933c290a50a74c`, byte-identical refits), awaiting the prospective holdout.

## 36. Trade targets: package arithmetic over the rest-of-season board (ADR-100)

The Trade tab is a **downstream decision tool, not a model**. It fits nothing, reads only one
block of `ros_tiers` (one build, one cutoff, the reader's scoring and league size) and changes
no published number. Nothing upstream reads it. The full rule is ADR-100; this section is its
modelling content.

### 36.1 Units

* **Value** = `ros_expected_vorp`: expected points above the rostered-depth replacement level
  (ADR-071), over the remaining scored weeks (through week 17; NFL week 18 excluded). It is the
  cross-position currency because raw points favour quarterbacks. Projected points are summed
  only as supporting text.
* **Expectations add** exactly, whatever the dependence: a package's value is the sum of its
  members' published values. **Percentiles do not add**, and neither do ranks or tiers.
* Summed VORP is **asset value**. Two players in two roster spots are not one starter; the tab
  shows each package's best single asset and its roster-spot change, and adds no premium.

### 36.2 Comparable pool, then preference

A package qualifies when its value is within ±r% of the outgoing value (r ∈ {10, 20, 35, 50},
default 20, a UX setting), each member carries ≥ 15% of its value, every member is eligible
(positive value, fully priced, and available under the ADR-101 policy — no reserve list, release or season-ending reading, and no long absence unless the reader opts in to players expected back), and its count and
composition match. Outgoing value ≤ 0 has no band and no search. The pool is then ranked by
expected value, P90 or P10 (the preset); the band never moves with the preset.

### 36.3 Package floor and ceiling (`ros_package_quantiles_v1`)

For one player, the published P10/P90. For two or three:

1. each marginal is the piecewise-linear quantile function through the five published VORP
   quantiles, with tail knots extended by 1.56× the adjacent segment (the factor at which a
   linear tail has a Gaussian's conditional tail mean) and one tail moved so the
   reconstruction's mean equals the published expectation;
2. members are independent — the production sampler draws each player's points from his own
   stream; the shared per-draw replacement level is the only cross-player link, and next-game
   correlations are not imported;
3. mean, variance and third central moment of each marginal are exact for the
   reconstruction; cumulants add; the package quantile is one-term Cornish–Fisher with
   skewness clamped to ±2.

**Evidence** (`web/tests/trade.test.ts` against `web/tests/fixtures/trade-simulation.json`,
generated by `scripts/trade_package_fixture.py` through `simulate_vorp` with
`allocate_with_bench`, 4,000 draws, 300 synthetic players, 160 pairs and 160 triples):

| package | mean \|error\| P10 | mean \|error\| P90 | max \|error\| | mean P10–P90 width | summing P90s instead |
|---|---|---|---|---|---|
| pairs, joint draws | 0.97 | 0.71 | 4.43 | 94.8 | 18.7 |
| triples, joint draws | 1.20 | 0.98 | 5.50 | 116.7 | 40.3 |
| pairs, independent draws | 0.97 | 0.67 | 3.48 | 94.9 | 18.7 |
| triples, independent draws | 1.21 | 0.90 | 3.85 | 116.6 | 40.5 |

The joint and independent columns barely differ, so ignoring the shared replacement level
costs little; the remaining error is reconstruction and expansion, with a small downward bias
at P10 (about −1). Ordering packages by ceiling agrees with the draws on more than 97% of
pairs. This is **software and approximation evidence on a synthetic league**, not a
calibration study: no claim is made that a package's P10–P90 covers 80% of real outcomes. A
historical check on development folds was judged not practical here — the rest-of-season
out-of-fold predictions are not retained, and producing them would mean re-running the model
evaluation, which this downstream feature must not do.

### 36.4 Search

Exact: pairs and triples are generated in value order with binary-searched ranges, so the cost
is the number of qualifying packages plus `O(n²)` index work. On small universes it matches
brute force exactly (identical qualifying count and identical top 200, every shape, preset,
range and composition), so ranking recall is 100%; the only approximation is §36.3's.

## 37. How the served models are graded in season (`right_calls_v1`, ADR-118)

Not a modelling metric. The Scorecard reports, daily, how often each served ranking put two players
at a position the right way round, beside a simple rule on the same pairs. Sections 1–36 keep their
own metrics: selection, calibration and promotion never read it.

* **Pairs.** Same position, scoring preset and week, from the simple rule's top 24 QB, 48 RB, 60 WR
  and 24 TE. Outcomes level to the cent are dropped; a level ranking scores half. `ALL` pools the
  positions' pairs, so receivers and backs weigh most.
* **Outcomes.** Draft: points from week 1 through the graded week, zero when absent. Rest of season:
  points in every finished week after the board's cutoff, zero when absent. Start/Sit: that game's
  points, for players who appeared (`appearances`, the weekly model's own rule).
* **Rankings.** Draft: the published `redraft-12` fair rank against the draft-anchor ADP. Rest of
  season: the frozen artifact replayed at each cutoff, by median remaining points (the published rank
  is simulated VORP; the two agree on about 99% of graded pairs). Start/Sit: the median of the last
  retained `weekly-startsit-v1` row built before the player's kickoff, one per player and week.
* **Interval.** 1,000 seeded draws of player weights within position, applied to both sides of every
  pair and every week, so a player's whole season moves together. It covers which players were
  drawn, not which season: one season is one draft.
* **Weekly points are noisy.** With perfect knowledge of every player's true mean, a pairwise hit
  rate is still far below 100%, so the simple rule's rate is the reference, not perfection.

## 38. Draft model v2: `intrinsic-anchor-blend-v2` (ADR-119)

A shadow candidate for the 2027 draft. The site serves v1 until it is promoted. Code:
`src/ffdraft/draft_v2/`. Numbers: `models/cards/intrinsic-anchor-blend-v2.md`.

### 38.1 Features, `intrinsic_anchor_v2`

v1's 78 inputs unchanged, plus 22. Every one is known at the draft anchor.

| Group | What it holds | Where it comes from |
|---|---|---|
| Team at the draft (12) | whether he is signed or changed teams; his rank and share of his position room; the room's other players, the quarterback and what departed players leave behind, all in last seasons' expected points; the team's last-season volume | the last commit of `db_playerids.csv` before the anchor, pinned by digest in `config/anchor-team-snapshots.yaml`, 2020 on |
| Last roster status (5) | active, reserve, practice squad, cut or retired at the end of last season | nflverse season rosters, season − 1 |
| Derived (5) | points and expected points per game over three seasons, weighted 5/4/3 and shrunk toward zero; log draft slot; squared distance from age 26; inverse of last season's role rank | v1's own sources |

**No later file may fill an id.** August files usually list drafted rookies without a
`gsis_id`. Taking the id from a later file is a leak: only players who lasted have one there.
Rookies are matched by draft slot instead, and other gaps only from earlier files.

### 38.2 Stage 1: two views averaged

Half the weight is v1's availability × performance hurdle on the v2 features. The other half
is four direct season-total quantile models that differ only in seed. Quantiles are averaged
level by level, which cannot make them cross.

### 38.3 Stage 2: the depth chart

Depth charts observed at the anchor exist from 2025 only (ADR-018). One season cannot teach a
boosted tree a column that is empty in every other row, so stage 2 is a small regression: per
position and preset, an intercept and slope for each depth slot (QB 2, RB 4, TE 3, WR 6, then
everyone else) on the square-root scale, fitted to the median by iteratively reweighted least
squares with a ridge penalty of 5. It learns from **out-of-fold** stage-1 predictions and
moves all five quantiles by the median's shift. Before 2025 it does nothing.

It learns differences between slots, not how a position scored that year. Each training
season's level (its starters' median residual, relative to their projections) is removed first,
because it does not carry over: over the 2018–2025 folds its year-to-year correlation is
between −0.42 and 0.19 by position. Without this step 2025's strong running-back year would
have raised every 2026 running back.

### 38.4 Tried and dropped

On the 2018–2025 folds: replacing the hurdle with a direct model alone (worse order), bagging
the hurdle (no gain), a linear quantile member (much worse on draftable players), more lagged
statistics (no gain), and preseason win totals (no gain, and forbidden as a market proxy).

### 38.5 Evaluation

`docs/experiments/draft-v2-2026-12-23/PROTOCOL.md`. Intervals resample players, with one draw
shared by the three scoring presets. The earlier `paired_bootstrap` draws each preset
separately, as if one player were three, so its intervals are too narrow.
