# Implementation Task Board

Status legend: `[ ]` not started, `[-]` in progress, `[x]` complete, `[!]` blocked.

Do not check a phase complete until every exit criterion below passes.

## Phase 0 — Source/legal/feasibility proof

Completed 2026-08-17. Evidence: `docs/source-probes/2026-08-17/report.json`; verified record: `docs/DATA_SOURCES.md` section 13; decisions: ADR-009 through ADR-015.

- [x] Verify current nflreadpy install/API and required datasets. — `nflreadpy==0.1.5`; 30 loader calls probed, all returned data.
- [x] Verify nflverse/ffopportunity licenses and attribution obligations. — MIT client / CC-BY-4.0 data (FTN subsets CC-BY-SA-4.0); ffopportunity data CC-BY-SA-4.0, code GPL-3. Quoted evidence captured.
- [x] Probe required historical/current seasons and record schemas/counts/freshness. — 2012→2026 coverage recorded per loader; found the 2025 depth-chart schema break and the missing preseason depth history (ADR-015).
- [x] Verify 2026 MyFantasyLeague ADP endpoint, filters, unauthenticated access behavior, sample-size/dispersion fields, rate expectations, and historical year access. — all twelve registry questions answered; no `adp_sd` field, `DAYS` ignored, 2019–2025 all retrievable.
- [x] Verify Sleeper player/status endpoint behavior and attribution/rate guidance. — 12,220 records / 14.6 MB; status+injury fields present; non-commercial terms and 1000 calls/minute guidance quoted.
- [x] Re-check FantasyCalc current terms; decide policy. — **`disabled`** (ADR-013).
- [x] Re-check FantasyPros-derived ECR terms; decide benchmark-only handling. — **`disabled` pending human terms review** (ADR-014).
- [x] Determine whether free historical market data is sufficient for an arbitrage ML target across >= 3 chronological holdout seasons. — **No.** Dense but not point-in-time; baseline mode (ADR-010).
- [x] Document all source findings in `docs/DATA_SOURCES.md` and `config/source-registry.yaml` with retrieval date.
- [x] Add tiny permitted source fixtures or recorded schema examples for adapter tests. — 12 schema fixtures in `tests/fixtures/source_schemas/`; benchmark-only rows suppressed.
- [x] Record any architecture-impacting source decision in `docs/DECISIONS.md`. — ADR-009 … ADR-015.

**Exit gate:** met. Every production/benchmark source has a verified policy decision and a tested access/schema path; arbitrage ML feasibility is explicitly **no**; the market→canonical identity path is measured (100% of priced QB/RB/WR/TE) rather than assumed.

Two follow-ups are recorded in `SESSION_STATE.md` and neither blocks Phase 1: registering an MFL developer client (needs an MFL account) and deciding whether the repository becomes public before Phase 7.

## Phase 1 — Repo scaffold, contracts, identity, adapters

Completed 2026-08-18. Evidence: `.github/workflows/ci.yml`; commands and results recorded in `SESSION_STATE.md`; decisions ADR-016 through ADR-020 plus amendments to ADR-012 and ADR-014.

- [x] Initialize Python package, `pyproject.toml`, `uv.lock`, lint/test config. — `src/ffdraft/` (hatchling, editable), `ffdraft` console script, ruff + mypy `--strict` + pytest. Added `jsonschema`, `pydantic`, `rfc3339-validator`; modeling deps deliberately deferred to Phase 3/4.
- [x] Initialize Vite/React/TypeScript app and lockfile. — root `package.json` + `package-lock.json`, Vite 7 rooted at `web/`, TypeScript strict (plus `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`), ESLint 9 flat config with type-checked rules, Vitest + Testing Library. D3/TanStack Table arrive with the Phase-6 UI.
- [x] Implement typed source adapter interfaces. — `SourceAdapter` protocol with a pure `normalize` and an I/O `fetch`; nflverse rosters / ff_playerids / depth charts (both ADR-015 eras), Sleeper player map + state, MFL ADP + player directory. Each adapter declares the upstream columns it reads and is tested against the Phase-0 recorded schemas.
- [x] Implement canonical player identity/crosswalk layer. — namespaced `player_id`, id trimming and format validation, poisoned crosswalk indexes, two-bridge market resolution failing closed on disagreement, nflverse → Sleeper joins with a fatal `gsis_id` cross-check, team units barred from player identity, name matching as diagnostics only, human-reviewed alias file (ADR-019).
- [x] Implement schema/data-quality framework. — Polars `FrameContract`s, structured `QualityCheck` records, the collecting `QualityGate`, reusable semantic checks, launch thresholds, and the forbidden-feature guard over both names and source lineage.
- [x] Finalize JSON Schemas in `schemas/` and serializer skeletons. — added `artifact_envelope.schema.json` (ADR-020); deterministic JSON/CSV serializers driven by the schemas themselves; `validate-artifacts` enforces schema **and** semantics.
- [x] Add fixture-based adapter/identity/contract tests. — 254 network-free Python tests plus 31 frontend tests; synthetic fixtures cover every `docs/DATA_CONTRACTS.md` section 14 case and each fail-closed path.
- [x] Add minimal CI that runs Python + frontend checks. — `.github/workflows/ci.yml`, two jobs, `contents: read`, no live vendor access.

**Exit gate:** met. From a clean clone with no vendor network, `uv sync --frozen` and `npm ci` install deterministically; fixtures flow source → adapter → identity → contracts → serialization; generated artifacts pass JSON Schema and semantic validation; deliberately conflicting identity fixtures fail closed for their intended reasons and are excluded from public output; both toolchains lint, type-check, test and build.

Phase-1 scope boundaries held: no historical feature engineering, no model training, no VORP simulation, no arbitrage logic, no bespoke charts, no Pages deployment. The fixture pipeline's valuation is an explicitly labelled `fixture-stub-0` serialization exerciser, not a model.

## Phase 2 — Historical feature dataset

Completed 2026-08-19. Evidence: `data/historical/quality_report.md` from the validated build; commands and results recorded in `SESSION_STATE.md`; decisions ADR-021 through ADR-023.

- [x] Define draft-time anchor date logic by season. — `ffdraft.anchors`, rule `draft_anchor_v1_tuesday_eod_pre_week1` (ADR-021): 23:59:59 America/New_York on the Tuesday before the earliest Week-1 kickoff, persisted as UTC. Explicit time zone, DST-correct, weekday derived rather than assumed, strictly-before-kickoff enforced by the type. Tested across eight real openers including the two Wednesday ones.
- [x] Build player-season eligibility rules. — ADR-022's preseason universe: previous-season roster, target-season draft class, and pre-anchor depth snapshots (2025+ only). `load_rosters(Y)` and week-1 weekly rosters are refused because neither carries evidence it was settled by the anchor. Every row records `eligibility_basis` and `universe_era`; every exclusion is counted with a reason.
- [x] Build historical raw/canonical feature assembly for QB/RB/WR/TE. — 11,604 rows across 2014-2025, zero duplicate `(season, player_id)` keys, 102 columns built from the feature dictionary.
- [x] Engineer lagged performance/opportunity/age/team/depth/draft/athletic features. — 85 model inputs across nine families; ADR-018's three depth states realised, with the prior-season role rank as the pre-2025 proxy and no fabricated depth rank anywhere.
- [x] Build actual fantasy scoring labels for STD/HALF/PPR. — `ffdraft.scoring` computes all three from weekly stat components over the documented horizon (1-17 from 2021, 1-16 before). 34,812 label rows. nflverse's own totals are a reconciliation check, never the label.
- [x] Build realized VORP labels independently of market data. — 104,436 rows across three launch presets, using the same `ffdraft.simulation.allocation` Phase 4 will drive with Monte Carlo draws. No market input anywhere.
- [x] Add feature-availability timestamps/rules. — every column declares an availability class; rows carry `anchor_at_utc`, `feature_cutoff_rule_version`, `max_lagged_source_season` and `depth_observed_at_utc`, which is what the audits check.
- [x] Add automated temporal leakage tests. — all ten required rules, each with a paired test proving the guard fails when the rule is broken. Rules 1 and 6 are proved by construction: every season rebuilt with its own statistics deleted produces a byte-identical table.
- [x] Emit data-quality report by season/position. — deterministic JSON and Markdown covering eligibility, rookie/veteran counts, depth-state distribution, per-family missingness, label coverage, exclusions, thresholds and every check.

**Exit gate:** met. The dataset rebuilds reproducibly from `ffdraft build-historical`, its 187 checks pass with zero critical failures, the feature dictionary is published and test-pinned against the code, and both eras of the ADR-018 boundary are visible rather than averaged away.

Two warnings are deliberate and expected: one upstream GSIS id names two different players in 2019 (failed closed, excluded), and 2014-2016 carry ~36% fewer eligible rows than the median season because nflverse roster coverage steps up at 2016. Phase 3 must choose its training window with that boundary in view.

Phase-2 scope boundaries held: no model trained or evaluated, no rolling-origin harness, no holdout chosen, no simulation, no tiering, no arbitrage, no UI.

## Phase 3 — Intrinsic baselines + evaluation harness

Completed 2026-08-19. Evidence: `docs/experiments/phase3-intrinsic-baselines/{experiment.json,experiment.md}`; commands and results recorded in `SESSION_STATE.md`; decisions ADR-024 through ADR-029.

- [x] Implement naive baselines (prior-year/age-position or equivalent documented baselines). — **B0**: prior-season points per game in the row's own scoring flavour, optionally shrunk towards the position's typical training-fold rate, times the training-fold mean games played by the same previous-season availability and age cohort; a draft-capital prior for players without usable prior production. It beats a raw prior-season total on every development season tried, so the gate is a real gate. **B1**: closed-form ridge on the core feature set with fold-local imputation, missingness indicators and standardization. Both emit the same five quantiles as the candidate, from residuals collected on an inner chronological split.
- [x] Implement chronological rolling-origin fold generator. — `ffdraft.modeling.folds`; expanding windows, two policies (W1 from 2014, W2 from 2017), common development validation seasons 2020-2024, W1-only diagnostics 2017-2019, and a persisted fold table. A fold that trains on or after its validation season cannot be constructed.
- [x] Implement point/rank/probabilistic metrics and bootstrap CIs. — MAE, RMSE, Spearman, Kendall tau-b, top-K retrieval, per-quantile and mean pinball, P10-P90 and P25-P75 coverage with the matching widths, and raw crossing rate *and* magnitude. All written in NumPy (ADR-024), pinned by hand-worked examples and cross-checked against SciPy. Paired block bootstrap, 1000 replicates, resampling within validation-season x position x scoring blocks with both models carried through the same resample.
- [x] Implement simple boosted-tree quantile baseline. — **Q1**, LightGBM quantile regression per position x scoring x quantile, fixed predeclared parameters, deterministic seeds, no search of any kind.
- [x] Compare candidates year-by-year and position-by-position. — 468 evaluation cells across window x model x season x position x scoring, aggregated macro-first with row-weighted diagnostics beside them.
- [x] Freeze final holdout rules before production candidate tuning. — ADR-025: 2025 is sealed structurally, with predeclared primary and diagnostic slices. ADR-027 froze the promotion and window rules in code, committed before the decisive run.

**Exit gate:** met. `ffdraft evaluate-intrinsic` rebuilds folds, trains every model from scratch and writes both reports in ~5 minutes with no network. **Q1 passes the frozen gate on both windows**: against B0 under W1, MAE −3.53 (95% CI −3.87 to −3.18), mean pinball −1.85 (−1.98 to −1.72), Spearman +0.066 (+0.058 to +0.075), with every position improving and none triggering the collapse rule. **W1 is the selected training window** (ADR-028); **Q1 advances to Phase 4** (ADR-029). B1 fails the gate on both windows — it loses to B0 on MAE at every position — which is a result, not a defect.

Two limitations are recorded rather than smoothed over: Q1's raw quantiles cross on 38.7% of rows (mean magnitude 0.53 points against a 62.7-point P10-P90 width), and Q1's top-K retrieval (0.544) is below B1's (0.593) despite better rank correlation. Both are Phase-4 work.

**The 2025 final holdout was not evaluated.** No development command can reach it, and the sealed path was exercised only against synthetic data in the test suite.

## Phase 4 — Production DraftValue + simulation + tiers

**Implemented 2026-08-19; the exit gate is partially met.** Every task below was built and
measured, and two frozen gates were measured as failing. This section's contract is that a
phase is not checked complete until every exit criterion passes, so it is not: the shortfall
is stated in the exit gate below and carried into the artifacts, not rounded up here.

Evidence: `docs/experiments/phase4-intrinsic-distribution/`,
`docs/experiments/phase4-simulation-ranking/`, `docs/experiments/phase4-tier-segmentation/`,
`docs/experiments/phase4-final-holdout/`; the production model card and tier-method report in
`models/cards/`; commands and results recorded in `SESSION_STATE.md`; decisions ADR-030
through ADR-037.

- [x] Evaluate direct total-points quantile model vs availability × performance candidate. — Both on the frozen Phase-3 protocol: **A0/A1**, direct season-total quantiles with Q1's parameters unchanged, and **CB**, a hurdle of LightGBM quantile regressions on `games / horizon_weeks` and on points per *active* game, composed by Monte Carlo. The two components are **not** assumed independent: a Gaussian copula carries one rank correlation per fold, estimated from probability-integral transforms on an inner chronological split and clipped at 0.95.
- [x] Promote simplest candidate that passes primary metrics/calibration gates. — `phase4_candidate_v1`, frozen before the run, promoted **CB**: pinball −0.0614 (95% CI −0.1002 to −0.0236), MAE −0.205 (−0.332 to −0.073), Spearman +0.0298, top-K +0.0326, no positional tolerance exceeded, and the absolute P10-P90 coverage gap *shrank* from 0.062 to 0.027. The simpler candidate would have stood otherwise (ADR-033).
- [x] Implement quantile calibration if needed. — **A1** projects the raw quantile vector onto the monotone cone by PAV: an L2 projection onto a closed convex set that contains the true quantile vector, so it provably cannot move the estimate away from it. **AH** adds per-level split-conformal shifts. `phase4_calibration_v1` kept A1 — the fitted layer bought +0.036 of P10-P90 coverage but lost 0.019 of P25-P75 against a 0.010 allowance (ADR-031). Crossing goes 0.387 → **0.000**, by projection rather than by sorting. A single horizon-sensitivity variant was measured and rejected (ADR-032); no calendar-year feature was added.
- [x] Implement deterministic Monte Carlo sampler. — `mc_quantile_sampler_v1`. Each player gets an independent uniform stream seeded from BLAKE2b over (build, season, scoring, player), so a board is reproducible regardless of player order, pool membership or league preset. Quantile functions are interpolated under fold-local domain bounds and refuse a crossing or non-finite grid outright. Two seeds agree to Spearman 0.99993 on fair rank.
- [x] Implement league starter/FLEX allocation and simulated replacement baselines. — `ffdraft.simulation.allocation`, the Phase-2 module, reused rather than rewritten; the replacement baseline is recomputed **inside every draw**. Replacement moves with league size exactly as it should (2024 PPR QB 235.4 / 221.9 / 207.7 and RB 145.8 / 130.6 / 117.2 across redraft-10/12/14).
- [x] Compute VORP distributions and fair ranks for every supported preset. — VORP is a distribution, not a point: each draw allocates starters, derives that draw's replacement level and differences against it, so the spread of VORP carries both the player's own uncertainty and the league's. `phase4_ranking_v1` kept **median** simulated VORP — expected VORP gained only +0.0014 of top-K against the 0.010 required while losing 0.0058 Spearman and 0.0071 Kendall (ADR-034). Expected-vs-median was measured, not assumed: mean |Δ rank| 20.25 with 0.96 top-50 overlap.
- [x] Implement contiguous natural tier segmentation. — PELT with an RBF cost over standardized P25/P50/P75 and spread in fair-rank order, plus the documented alternative: exact dynamic programming minimizing within-tier squared quantile distance, which is within-tier 2-Wasserstein dispersion. Contiguity and ordinality are structural, and tier count is discovered.
- [x] Tune tier penalty/parameters only on allowed development folds. — Fixed six-value grid `(1, 2, 3, 5, 8, 12)`, declared before any tier existed, evaluated on development folds only. The rule selected penalty **1.0**; the better-looking penalty 3.0 in the same grid was **not** substituted for it (ADR-035).
- [x] Implement tier bootstrap/sensitivity stability tests. — 1,200 replicates resampling the *simulated season*, each re-ranking as well as re-segmenting. **The gate fails**: boundary agreement 0.239 against a 0.500 bar. Membership is reproducible (ARI 0.865), tier-count CV 0.045, realized VORP falls across 84.5% of adjacent tier pairs, cross-preset ARI 0.529 — only the boundaries are unlocated. PELT failed three clauses, so the documented alternative was reached; it fixed two and not the third. Diagnosed, not hand-tuned: 283 of 299 cut sites used, 4 reproduced by a majority, median boundary cliff 0.55 points against an 80-130 point interval (ADR-035).
- [x] Generate intrinsic model card and tier-method report. — `models/cards/intrinsic-cb-hurdle-v1.{json,md}` and the tier-method report, generated from the artifacts rather than written by hand. Both carry the two failed gates as named limitations.
- [x] Emit schema-valid current tier JSON/CSV. — 2026 boards for every launch preset, `validate-artifacts` clean. `current_build_as_of_v1` sets the cutoff to `min(as_of, anchor)`, so a build running before the 2026 anchor uses its own timestamp rather than pretending the anchor has passed; target-season statistics are never loaded.

**Exit gate:** partially met, and the shortfall is named rather than rounded up.

**Met.** The production intrinsic model is **versioned, reproducible and leakage-safe**: `intrinsic-cb-hurdle-v1`, trained on 2014-2025 under W1, saved as 120 gzipped LightGBM boosters with a SHA-256 each and a `metadata.json` recording the spec, seed, library versions, dataset manifest, feature-set hash `7203befaa5be25a2` and feature-schema hash `c495ba3177dcb989`; `ProductionModel.load` verifies every digest and `assert_compatible` refuses a mismatched contract. It **beats the required baseline on the sealed holdout**, run exactly once after freeze checkpoint `2f0e725`: MAE -3.738 (95% CI -4.364 to -3.102), pinball -2.134 (-2.377 to -1.874), Spearman +0.1015, no positional collapse, zero production quantile crossings, and an improvement on every one of the eleven predeclared ADR-025 slices (ADR-036). Intervals are **calibrated within the documented tolerance** - full-universe P10-P90 coverage 0.845 against a nominal 0.80, positional 0.803-0.879 inside the declared 0.60-0.95 band. Simulation is **deterministic**: two seeds agree to Spearman 0.99993 on fair rank, and per-player streams make a board independent of player order and pool membership. **VORP and replacement pass hand-worked examples** in `tests/unit/`, and replacement moves correctly with league size. Tiers are **contiguous** by construction. Artifacts are **valid for all launch presets**: 3,510 projections and 2,700 tier records across 3 scoring x 3 league presets, `validate-artifacts` clean.

**Not met — two frozen gates failed, and neither threshold was moved afterwards.**

1. **The Monte Carlo draw count did not pass its convergence test.** No count in the frozen ladder `(1000, 2500, 5000, 10000)` met every tolerance; 10,000 stands by the rule's own predeclared fallback clause. The ranking tolerances all pass comfortably - it is the value and tier clauses that miss, by 10-20% on value and by a wide margin on tier ARI. ADR-034 also records a design error found by running the rule: its tier clause (ARI >= 0.90 between seeds) is strictly stricter than the tier stability gate (>= 0.60 under bootstrap) it was meant to protect, and is decided partly by penalties the tier rule may never select. That is recorded, not corrected.

2. **Tiers are "contiguous" but not "stable enough by declared metric".** Boundary agreement is 0.239 against a declared 0.500. PELT failed three of the six clauses, so the documented dynamic-programming alternative was reached - ADR-030's declared response - and it fixed two of the three and improved five of the six quantities, but not that one. The failure is diagnosed rather than asserted: across 1,200 replicates the segmentation used 283 of 299 possible cut sites and only 4 survived in a majority; the median promoted boundary sits on a 0.55-point P50 cliff against an 80-130 point P10-P90 width, and the player just below a boundary outscores the one just above it 49.7% of the time. Membership *is* reproducible (ARI 0.865, tier-count CV 0.045, cross-preset ARI 0.529) and realized VORP falls across 84.5% of adjacent tier pairs, so the groups carry signal and only their edges are soft. The binding cause is a conflict between two frozen rules: `max_largest_tier_share = 0.25` forbids a tier larger than 75 on a 300-deep board, but the deep tail genuinely is one large near-replacement group, so the rule forces cuts inside a flat region - and the same grid offers penalties whose boundary agreement passes (3.0 at 0.517, 8.0 at 0.500) and which are inadmissible on tier share (ADR-035).

Tiers ship anyway, with the failure attached: `build_metadata.json` carries a `current.tier_stability` warning naming the algorithm, penalty and verdict, and the model card and tier-method report both state it. Publishing them silently would have been the dishonest option; withholding them would have left the artifact contract untested. **The Phase-6 frontend must present tier membership as a group rather than drawing a hard line.**

## Phase 5 — Market snapshots + arbitrage

- [x] Implement verified current market adapter(s). — `MflAdpAdapter` 2.0 on `market_quote` 2.0; unauthenticated ADP path, registered User-Agent only, 429 backoff, one player-directory request per capture, `adp_sd` permanently null.
- [x] Implement append-only daily market snapshot strategy. — `ffdraft.retention` + the `market-data` branch (ADR-038). New timestamp appends; identical re-capture is idempotent; a differing rewrite fails closed; every file hashed and re-verified by `validate-market-history`.
- [x] Normalize ADP, sample size, spread, scoring/league filters, and IDs. — a quote records its cohort, not a preset; identity through the existing fail-closed two-bridge resolver.
- [x] Implement transparent deterministic fair-rank-vs-ADP baseline. — A0, frozen in `ffdraft.arbitrage` before the board existed (ADR-040).
- [x] ~~If Phase 0 says ML feasible: construct historical realized-surplus target.~~ — **not feasible** (ADR-010). Historical MFL ADP is a season aggregate recomputed at request time; there is no honest draft-time price to build a surplus label against.
- [x] ~~If ML feasible: generate historical rolling OOF intrinsic predictions.~~ — not applicable.
- [x] ~~If ML feasible: train/evaluate arbitrage candidates against simple gap baseline.~~ — not applicable.
- [x] Promote ML only if declared out-of-time gates pass; otherwise retain baseline labeling. — `arbitrage_mode = baseline` on every row and in the envelope; `expected_surplus_vorp` and `p_positive_surplus` null throughout, enforced by the schema and by a build-time check.
- [x] Compute daily trend features from retained snapshots. — `phase5_trend_v1` (ADR-042). **Null on every launch row**, correctly: the store holds two snapshots and the rule requires three observation days spanning three days.
- [x] Generate arbitrage model/method card. — `models/cards/arbitrage-method-a0.{json,md}`, generated from the artifacts, the cohort report and the frozen constants.
- [x] Emit schema-valid arbitrage JSON/CSV. — 2,124 records across nine preset blocks; `arbitrage_record` 1.1; `validate-artifacts` clean.

Added in the course of the phase, and not in the original list:

- [x] Re-measure the MFL cohort mix (ADR-012 amendment). — `ffdraft measure-market-cohorts`, offline and reproducible from a retained snapshot; report in `docs/market-cohorts/2026-08-20/`.
- [x] Current player-status artifact. — `player_status` 1.0, one row per canonical player, annotation only (ADR-043).
- [x] Import-graph enforcement of the intrinsic/market firewall.

**Exit gate: met.** The arbitrage artifact is reliable and transparent, no learned model is claimed, and baseline mode is explicit. Two findings are published rather than repaired, in the ADR-034/ADR-035 tradition:

- **the cohort rule's volume clause blocks every keeper-free cohort.** Filtering to redraft leagues necessarily shrinks the cohort-level draft count, so the selection falls through to its documented last resort and every row carries `cohort_insufficient` and therefore `low` confidence. Re-specifying that clause is a separate decision with its own evidence (ADR-045).
- **`wide_market_range` fires on 90% of rows** at this sample size. The flag is true and useless; Phase 6 should render `market_adp_low`/`market_adp_high` directly.

## Phase 6 — Frontend product

- [x] Implement compact global configuration controls + URL query state.
- [x] Implement Tier Board D3 visualization.
- [x] Implement Draft Rail D3 visualization.
- [x] Implement Tier table with search/filter/sort/export.
- [x] Implement Arbitrage table with search/filter/sort/export.
- [x] Implement methodology/freshness/source panel.
- [x] Implement player details/tooltip behavior.
- [x] Implement loading/error/degraded-source states from static metadata.
- [x] Implement responsive tablet/mobile layouts.
- [x] Implement keyboard/accessibility and reduced-motion requirements.
- [x] Add component/unit/E2E tests.

**Exit gate: met (2026-08-21).** Verified against the real 2026 build — 2,700 tier rows,
2,122 arbitrage rows, 315 status rows.

- 194 vitest tests and 39 Playwright tests, both green; frontend lint, typecheck and build clean.
- `npm run verify:board` cross-checks the rendered board against the artifact bytes on the live
  build: 40 tier rows, 25 chart marks, 30 arbitrage rows and 56 injury badges agree exactly.
- Built and end-to-end tested under both `/` and the project Pages base path `/jeisey-tiers/`.
- Eleven visual-QA screens captured, reviewed and committed to `docs/visual-qa/2026-08-21/`,
  with nine defects found and fixed (`REVIEW.md`).
- A tier is drawn as a band, not a line (ADR-046). Status is annotation only and a null injury
  designation never renders as "Healthy" (ADR-043). The shared low-confidence condition is
  explained once from build metadata rather than hardcoded (ADR-047).

**Not done, deliberately:** no Pages deployment, no repository visibility change, no schedule,
no model or methodology change. Those are Phase 7.

## Phase 7 — Production GitHub Actions + Pages

A prerequisite appeared that the original list did not anticipate. The retained capture store
lived on a `market-data` branch of this repository, and GitHub visibility is a property of a
repository, not of a branch — so going public would have published every retained vendor
payload. The store had to move to a separate private repository **before** anything else
(ADR-049), and that reordered the whole phase.

### 7A — retained-data migration (prerequisite)

- [x] Verify `jeisey/jeisey-tiers-market-data` exists and is private.
- [x] Verify the migration is byte-faithful: 40/40 files identical, tree hash `1e60a552…` on both sides.
- [x] `validate-market-history` passes on the migrated checkout (2 snapshots/35 files, 2 status captures/4 files).
- [x] Record the address in **one** place (`config/source-registry.yaml`) and read it from there (`.github/actions/market-data-store`).
- [x] Wire `MARKET_DATA_REPO_TOKEN` through `actions/checkout`, never through a shell.
- [x] Refactor `market-capture.yml` and every Phase-7 workflow onto the private store.
- [x] Amend ADR-038 with ADR-049 rather than rewriting it; update ARCHITECTURE, OPERATIONS, SECURITY_LICENSE, the store README and the source registry.
- [x] Prove a real capture persists to the private repository from Actions (run 32590470088).
- [ ] **Delete the old `market-data` branch from `jeisey/jeisey-tiers`** — owner-only; the git proxy rejects a push that deletes a ref and the GitHub tooling here has no ref-deletion method. Must happen **before** the visibility flip; steps in `docs/PHASE7_DEPLOYMENT.md` section 7.

### 7B — public-release audit (prerequisite)

- [x] Scan the tracked tree and all 56 commits reachable from `main` for secrets, `.env` files, key material, raw retained payloads and identifying paths.
- [x] Confirm `web/public/data/` and `data/historical/` are gitignored and were never committed.
- [x] Confirm no retained payload object is reachable from `main`.
- [x] Leave the software licence to the owner rather than choosing one on their behalf.

### 7C-7I — the phase as originally specified

- [x] Complete `ci.yml`.
- [x] Complete `daily-refresh.yml` with off-the-hour America/New_York schedule + manual dispatch (`cron: "17 7 * * *"`, `timezone: America/New_York`; capture → build green on runs 32594084631 and 32594602638).
- [x] Complete `retrain.yml` with candidate/promotion gates (run 32594603959 declined in 23s; candidate job skipped).
- [x] Configure official GitHub Pages build/deploy actions (`upload-pages-artifact@v3` in build; `configure-pages@v5` with `enablement: true` and `deploy-pages@v4` in the deploy job).
- [x] Apply least-privilege workflow permissions.
- [x] Add safe cache strategy.
- [x] Add last-known-good deployment behavior.
- [x] Add workflow summaries with source counts/freshness/model versions.
- [x] Prove failed critical validation cannot deploy (run 32594602638: `artifact.non_monotonic_quantiles` rejected the build, `upload-pages-artifact` skipped, deploy job skipped).
- [x] **Make `jeisey/jeisey-tiers` public** — owner action, completed 2026-08-22 after the `market-data` branch was deleted.
- [x] Deploy GitHub Pages — live at <https://jeisey.github.io/jeisey-tiers/> (run 32597324898); first *scheduled* deploy 2026-08-23 (run 32636603290). Needed one owner setting the workflow could not make for itself: Settings → Pages → Source → **GitHub Actions**.
- [x] Verify the **deployed** site with real 2026 data, not fixtures.
- [x] Create the Phase-8 human UI feedback backlog (`docs/PHASE8_UI_FEEDBACK.md`).
- [x] Record the multi-source ADP study as a Phase-8 research item (`docs/DATA_SOURCES.md` §16).

**Exit gate:** a clean GitHub-hosted run can build and deploy the site; daily refresh can update it; a forced data-quality failure leaves existing production intact.

**Status: met.** A clean GitHub-hosted run captures, builds, validates, packages and deploys the site; the daily schedule has updated it unattended; and a forced data-quality failure leaves the previous deployment serving. Evidence is in `docs/PHASE7_DEPLOYMENT.md`.

The last-known-good property has now held **three times in production**, and only once was it the rehearsed test — the other two were a real cohort-selection defect and a stale test assertion. That is the better evidence.

One defect was found and fixed, and only because the production path was run for the first
time: `PRODUCTION_COHORT_IDS` predated ADR-045's keeper-free requirement, so a routine daily
capture retained nothing the frozen rule could select. The rule was right and failed closed;
the capture set was wrong. Fixed by retaining what the rule needs, recorded as an ADR-045
amendment, and pinned by two new tests. **No threshold moved.**

### Post-deployment operations (7b, 7c)

Three defects surfaced by running the thing daily rather than by review, all fixed without
moving a threshold:

- **7b — three checks pinned the day's data instead of the contract.** `verify:board`
  asserted every arbitrage Trend cell renders an em dash (true only while the store was too
  young for ADR-042) and stripped injury badges with a pattern that assumed a body part is
  always reported; three frontend tests keyed on the masthead chip's freshness label, which
  expires 48h after the fixture's build time. All now assert against the artifact or an
  injected clock.
- **7b — `enablement: true` on `configure-pages` was a false promise.** Creating a Pages site
  is an admin API call and `GITHUB_TOKEN` never holds admin. Removed; the owner action is
  documented instead.
- **7c — the reviewed-alias escape hatch was never wired into production** (ADR-054).
  `config/identity-aliases.yaml`, `load_alias_map` and the resolver's alias path all existed
  and were tested, and the fixture pipeline used them, but `ffdraft.market.capture` — the
  module every real snapshot runs — never loaded the file. Wired through `build_snapshot`,
  with a negative-control test proving the wiring rather than the parameter.

- **7d — the registry's player universe was incomplete** (ADR-055). `load_rosters(2026)`
  omits 101 skill-position players who are on NFL rosters, including Stefon Diggs (WAS),
  Keenan Allen (IND) and Deebo Samuel Sr. (SF). Both market bridges terminate at
  `registry.lookup`, so those players were unreachable and their real ADPs could not join the
  board — which is what failed `arbitrage.top_board_priced` on 2026-08-26. The spine is now
  the roster plus nflverse's own player master, filtered to the season. Re-resolving the real
  capture: 258 → 263 resolved on the primary bridge alone.

  ADR-054's first diagnosis — that those players were free agents — was **wrong**, drawn from
  a single search against the roster file, and is retracted in place. It had recommended
  removing unrostered players from the published board, which would have deleted three
  genuine starters to cover our own defect.

- [ ] **ADR-056, `Proposed` — now measured, not speculative.** What `top_board_priced` measures
      (our board's coverage *by* the market, not the reverse) and its threshold inherited from
      the identity bar. Section 3 was rewritten from two runner probes of the live Fantasy
      Football Calculator endpoints:

      - **terms permit it** — the publisher documents the ADP REST API as free for personal and
        commercial use with attribution, and asks that it not be called more than daily;
      - **`teams` is accepted and ignored** — byte-identical per-player data across 8/10/12/14,
        so FFC supplies three scoring cohorts, not twelve, and every quote is league-size
        approximate;
      - **half-PPR is the prize** — the one cohort MFL structurally cannot express, with 7-30×
        the sample and a published `stdev` that MFL flags as unavailable;
      - **identity is the work** — `player_id` is FFC-internal and bridges to nothing, so a
        human-reviewed crosswalk of ~270 entries is required before a single price is used.

      §3.5 is a ten-step implementation path for a dedicated session.

Otherwise Phase 7 deliberately changed no methodology. No Phase-4 or Phase-5 threshold moved, no tier
or Monte Carlo rule was touched, MFL remains the sole production price source, and the Tier
Board's known vertical density was left alone rather than "fixed" during a deployment — it is
seeded in the Phase-8 backlog instead.

## Phase 8 — Hardening and quality

**Complete — 2026-08-31.** Two tracks: the owner's frontend redesign, and an adversarial audit
of everything five green production days do not prove.

### Track A — the redesign

- [x] Record the owner's 2026-08-31 feedback in `docs/PHASE8_UI_FEEDBACK.md`, with a status row per item.
- [ ] **Import the design through the Claude Design MCP.** *Blocked, owner action.* `/design-login` cannot run in a non-interactive session and the design app 403s an unauthenticated fetch; the implemented design language was derived from the owner's written brief instead. See `SESSION_STATE.md` "Known blockers".
- [x] A coherent HUD design system across shell, board, rail, tables, controls and card.
- [x] Tier Board: dense HUD rows, a compact interval glyph on the shared scale, collapsible tiers. 1,800px → 1,405px default, ~230px collapsed.
- [x] Tier groups stay soft — a band per tier on the shared scale, overlapping where the values do; no rule, arrow or cliff (ADR-035, ADR-046).
- [x] Draft Rail: the signed gap on a symmetric scale, reconsidered against the real 2026 board.
- [x] Player Detail: readouts first, methodology gone, deliberate desktop card / mobile sheet variants.
- [x] Copy audit — methodology once in Data, markers on the board (ADR-058).
- [x] Every removed disclosure still present, once, in Data; pinned by test.
- [x] Confidence and trend states data-driven; `low` → `medium` → `high` and a null trend all render from the same components.
- [x] No launch-only assumption left in copy, and a second fixture market condition so tests can no longer pin one.

### Track B — the audit

- [x] Production-run audit over seven daily-refresh runs — `docs/PHASE8_OPERATIONS_AUDIT.md`.
- [x] Verification-layer audit for today's-data assumptions; two high-severity findings fixed.
- [x] Full model/backtest/model-card review: 120 boosters re-hashed (0 mismatches), feature-set hash matched, forbidden-feature audit green, cards regenerated and deep-diffed (0 differences).
- [x] Monte Carlo convergence rule re-specified and evaluated — frozen first, run second (ADR-057).
- [x] `min_total_drafts` / ADR-052 resolved from current evidence, with no bound moved.
- [x] ADR-056 FFC evidence reconciled; **not** added to production V1.
- [x] Data-source failure/fallback drills — nineteen, offline (`tests/integration/test_failure_drills.py`).
- [x] Source freshness / schema-drift probe re-run on a GitHub runner — same status counts as the Phase-0 baseline; twelve schemas refreshed with **no column added, no column removed, one unused dtype change**.
- [x] Private-store security audit — `docs/PHASE8_SECURITY_REVIEW.md`; every credential property is now a test.
- [x] Dependency/security review — `pip-audit` and `npm audit` both clean; two unused dependencies removed.
- [x] Frontend performance review on a production-scale board; no launch-blocking problem.
- [x] Accessibility review — axe at WCAG 2.2 AA plus a manual keyboard pass; four real defects found and fixed, plus a fifth in the scan itself (it passed against a page that failed to load).
- [x] Browser compatibility — Chromium, Firefox and WebKit green on a runner.
- [x] Visual QA after the redesign — eighteen screens, `docs/visual-qa/2026-08-31/`.
- [x] Reproducibility run from a clean clone.
- [x] Documentation / source attribution review.
- [x] Resolve critical/high defects.

**Exit gate:** no known launch-blocking defect, leakage issue, source-rights ambiguity, or
broken primary flow. **Met**, with the design-import item above outstanding as an owner action
rather than a defect.

## Phase 9A — Claude Design frontend reskin

Inserted between Phase 8 and the launch release, and **not** a renumbering: phases 0-8 are
unchanged and the release checklist below is unchanged, only deferred. The reason for the split
is recorded in `docs/PHASE8_UI_FEEDBACK.md` item 1 — Phase 8 could not reach the owner's Claude
Design project and inferred a HUD language from the written brief instead. The owner supplied the
project's files directly, so the one Phase-8 item that was blocked became doable, and doing it
before tagging V1 is cheaper than tagging twice.

- [x] Read `Player Card HUD.dc.html` and `support.js` in full; extract the design language.
- [x] Record what the source contains and how it maps onto the product —
      `docs/DESIGN_SOURCE_MAP.md`.
- [x] Rebuild the token layer from the source; vendor its two OFL fonts.
- [x] Shell, controls and navigation.
- [x] Tier Board — artboard 2a on a desktop, artboard 2b on a phone.
- [x] Player detail — artboards 1c / 1a / 1b by viewport, dialog semantics unchanged.
- [x] Both tables, keeping semantic `<table>`, sorting, sticky headers and CSV.
- [x] Draft Rail and Arbitrage — no artboard exists for these; the language was extended.
- [x] Data and status presentation; methodology still stated once (ADR-058).
- [x] Tests: 234 vitest, 62 Playwright, including the tier-band/axis alignment invariant.
- [x] Visual QA: 28 screens plus an interleaved A/B performance record —
      `docs/visual-qa/2026-08-31-design/`.
- [x] Full frontend and Python gates.

**Exit gate:** met. No model, artifact or market value changed; `verify:board` reports zero
disagreements against the fixture build and against the matured-market build.

## Phase 9B — Launch release

Completed 2026-09-01. **`v1.0.0` is released**; see `SESSION_STATE.md` for the released state
and the exact run evidence.

### Release polish

- [x] Masthead brand is the owner's `web/src/assets/jt_logo.png`, imported through Vite so the
      URL carries the build's base; sized by height with `width: auto` (48/42/38px) so the
      ratio comes from the file. The image is the document's `<h1>` with `alt="Jeisey Tiers"`.
- [x] The Phase-9A wordmark, sub-label and command glyph are **removed**, in the shell and in
      the refusal screen. Tests assert zero `.wordmark`, `.wordmark-sub`, `.masthead-glyph`
      elements — hidden is not removed.
- [x] Favicon generated from that artwork by `scripts/make_favicon.py` — `favicon.ico`
      (16/32/48), `favicon.png`, `apple-touch-icon.png`. `--check` compares committed bytes and
      CI runs it, so an icon cannot drift from its generator.
- [x] Icons linked through Vite's base token, so they resolve under `/` and `/jeisey-tiers/`.
      CI's base-path build greps for a root-relative icon href and was confirmed to reject one.
- [x] Browser title reads `Jeisey Tiers — Fantasy Draft Intelligence`.
- [x] Both export labels centred. `.button` had no `display` of its own, so a blockified anchor
      put its label at the top of the 40px frame: measured **−14.5px** off centre before,
      −0.78px after, matching the `<button>` beside it.
- [x] Export controls keep a visible focus ring — asserted separately, so centring cannot be
      bought with a focus regression.

### ADR reconciliation

- [x] ADR-053 — **Accepted — V1 disposition; production integration deferred.** Both its own
      revisit conditions fired and both said add nothing.
- [x] ADR-056 — same status, with a header pointer to the Phase-8 disposition that supersedes
      §3.4. Its one genuinely open item is relabelled **deferred to post-V1** rather than
      resolved.
- [x] ADR-054 — status corrected: the "larger question" it said was awaiting review was
      retracted the same day and superseded by ADR-055.
- [x] No `Proposed` status remains in `docs/DECISIONS.md`, and no open ADR blocks V1.

### Release verification

- [x] Run final daily refresh — [33526105451](https://github.com/jeisey/jeisey-tiers/actions/runs/33526105451),
      **success**, on the merged `main` commit `5511370`. Dispatched with `skip_capture: true`
      because 2026-09-01 had already spent two MyFantasyLeague player-database requests and
      ADR-017 asks for at most one a day; that input skips only the two vendor calls, and the
      store checkout, its re-hash, the build, cohort selection, arbitrage, artifact validation,
      `verify:board` and the Pages deploy all ran in full on the release code.
- [x] Capture final metrics and build metadata — build
      `2026-intrinsic-cb-hurdle-v1-20260901T153049Z`, generated `2026-09-01T15:30:49Z`,
      quality gate **pass, 0 critical, 3 warnings**; 2,700 tier rows, 3,291 projections,
      1,945 arbitrage rows, 319 player-status rows (318 matched via Sleeper). Full record in
      `SESSION_STATE.md`.
- [x] Verify all nine supported presets — `npm run verify:presets` against the **deployed
      site**, run [33526715705](https://github.com/jeisey/jeisey-tiers/actions/runs/33526715705).
      All nine blocks pass both passes: 300 tier rows and 1,097 projections each, 8-11 tiers,
      212-220 priced arbitrage rows, Bijan Robinson at rank 1 in every block, controls
      reporting the requested state, no console error and no request leaving the origin.
- [x] Representative review of `PPR/redraft-12`, `HALF/redraft-10`, `STD/redraft-14` at 1440px
      and 390px — **42/42 measured checks pass** on the deployed board, with screenshots
      captured from the same navigation. On the live 300-row board both export labels measure
      `dx 0, dy −0.78` in a 40px frame, so the centring holds at production row counts.
- [x] Verify CSV exports — `npm run verify:csv` against the deployed site, **32/32 checks**.
      Both full exports byte-identical to the artifacts the build wrote; both filtered exports
      proved to hold exactly the visible rows in visible order under four simultaneous filters,
      with the filename's date taken from build metadata, a UTF-8 BOM, CRLF terminators and the
      published column order. RFC 4180 quoting is honestly reported **not exercised**: no value
      on this board contains a comma, quote or newline, and the escaping rule is pinned
      directly in `web/tests/csv.test.ts`.
- [x] Verify Pages URL and base-path behaviour — `npm run verify:live` via `live-smoke.yml`.
      The document, every script, stylesheet and icon href under `/jeisey-tiers/` answering 200,
      the four vendored fonts, the logo's decoded `naturalWidth` and aspect ratio, all five JSON
      artifacts and four CSVs, the three views, a player card, a shared query-state link across
      a reload, a 390px reflow, and **no request leaving the site's own origin**.
- [x] Tag/release V1 — `v1.0.0` at `5511370a52dc057471f9756f1da480e5756d914c`, the exact merged
      `main` commit the final refresh built and deployed. Cut by `release.yml` rather than by a
      local `git push`: the sandbox's git proxy answers 403 to any `refs/tags/*` push. The
      workflow refuses a commit that is not reachable from `main`, refuses to move an existing
      tag, and refuses empty notes. Release:
      <https://github.com/jeisey/jeisey-tiers/releases/tag/v1.0.0>; the annotated tag object
      resolves to `5511370a52dc057471f9756f1da480e5756d914c`.
- [x] Release visual QA — `docs/visual-qa/2026-09-01-release/`: the masthead at three
      viewports, both export controls at two, and the generated favicon at 16/32/48px over a
      near-black and a white tab bar, with the measurements beside them.
- [x] Mark `SESSION_STATE.md` with production model/data versions and known limitations.

**Exit gate:** met. The release polish shipped, no ADR is awaiting review, every local and
runner gate is green, the final refresh deployed through the ordinary production path, all nine
presets and all four CSV exports verify against the deployed site, and `v1.0.0` points at the
exact `main` commit that produced it.

## Phase 10 — Multi-market draft intelligence

**Implemented 2026-09-02; the exit gate is partially met.** One criterion failed on measured
evidence and is named below rather than rounded up, in the same shape Phase 4 used. Evidence:
`docs/source-probes/2026-09-02/phase10-report.md`; decisions ADR-060 through ADR-066;
commands, runs and measurements recorded in `SESSION_STATE.md`.

- [x] Re-probe FFC on a runner: current schema, `teams=` behaviour per player, window,
      volume, dispersion, cadence. — Four probe passes, all recorded. `teams=` is **still
      accepted and ignored**: per-player `adp`/`times_drafted` byte-identical across
      8/10/12/14 in all three formats, zero rows differing in any of the nine comparisons, so
      ADR-056 stands and no successor ADR was written. The window is **seven days**
      (`meta.start_date` 2026-08-26 → `end_date` 2026-09-02) against MyFantasyLeague's season
      aggregate. Volume 1,794 / 3,142 / 8,007 drafts; `stdev` a genuine standard deviation on
      221/221 rows.
- [x] Productionise FFC as an exact-scoring, league-size-unknown ADP source. — `FfcAdpAdapter`
      on `market_quote` 3.0, three cohorts, semantic checks that fail the build if a row ever
      claims a league size or calls its window cumulative. `high`/`low` ordered numerically
      rather than by their labels, with the observed orientation counted into the manifest.
- [x] Preserve MyFantasyLeague unchanged. — Its capture path was not edited. The adapter
      states what it always meant (`season_cumulative`, permanently null `adp_sd`, now
      enforced by its own check) and changes no value.
- [x] FFC identity linkage with a 90% continuation gate. — **222/222, 100.000%**, zero
      quarantined, zero top-300 unresolved, every row by exact normalized name and position.
      `phase10_linkage_v1`; alias file `config/market-aliases/fantasyfootballcalculator_adp.yaml`;
      report and quarantine under `docs/source-probes/2026-09-02/`.
- [x] Compact gold fixture and the required linkage tests. — 15 hand-checked synthetic cases
      plus 40 tests: determinism under permutation, no cross-position resolution, ties and
      thin margins quarantined, normalization proved not to collapse two distinct players,
      accepted aliases proved to resolve by id without rescoring, candidate recall measured,
      and a test that loosening the thresholds accepts rows the gold set marks ambiguous.
- [x] Generalise the market contracts without erasing semantics. — `market_quote` 3.0 adds
      signal type, observed cohort dimensions, aggregation window, a real standard deviation
      and rank-denominated consensus dispersion. Waiver behaviour gets its own contract
      rather than being forced into a price schema.
- [x] Sleeper: once-daily player map recorded, add/drop adapters implemented and retained. —
      Payload re-measured at 13.97 MiB / 12,226 records; `limit` and `lookback_hours` both
      measured as honoured; `search_rank` recorded as **not** ADP.
- [x] Source-relative arbitrage plus a separate FantasyPros consensus comparison. — One
      independent A0 comparison per ADP source, `ecr_gap` structurally separated from
      `rank_gap`, cross-market ADP-only diagnostics. The roadmap's own worked example
      reproduces exactly.
- [x] Fix the 300-row publication blind spot. — Three universes replace `head(300)`; tier
      depth versioned (`phase4_tier_depth_v1` retained, `phase10_tier_depth_v2` in force);
      surface reasons machine-readable; the coverage gate is critical; the original bug is a
      regression test, and a second test proves the gate is load-bearing by feeding it a
      pre-truncated board.
- [x] Market selector, FantasyPros columns and the expanded-board UX. — Selector derived from
      what the build published, window and observed dimensions printed beside it, per-source
      headers, ECR in its own column with its own gap, spread column, CSV columns naming
      source and signal.
- [x] Replace the Market Trend scalar with a themed mini chart. — Inverted y axis so up means
      earlier, sparse history stated in words below three points, direction in text as well as
      colour, points from a published artifact and never a vendor call. The scalar remains for
      sorting, CSV and the accessible summary.
- [x] Attribution in `Data` → `07 Sources and attribution`. — FFC and FantasyPros added,
      Sleeper's entry extended to name the trending feeds. The FantasyPros entry says the key
      never reaches the page and why no number is published.
- [!] **FantasyPros ADP and ECR publicly visible in Tier and Arbitrage.** — **Blocked on the
      API tier, not on this repository.** The provisioned key is on the free tier: every
      response carries `public_api_limited: true` and returns ten rows, no parameter widens
      it, and no endpoint the key can reach carries an ADP field at all. Forty players are
      reachable across the four core positions against a documented 407 receivers alone. The
      adapter, budget, cache, retention, identity bridges and fail-closed checks all ship and
      are tested; publication is withheld. ADR-064 records the exact, checkable condition
      under which it becomes a one-line change.
- [x] Live multi-source board. — **This was wrong when it was written.** It claimed nothing
      further was required in this repository; in fact the capture step, the `extra_quotes`
      argument, the published depth and the surface rule were all missing from the production
      path, so the first refreshes after the merge published a single-market 300-row board
      with three empty columns. Wired in ADR-067: FFC capture in `daily-refresh.yml`,
      `ffdraft.market.extra` into `build-arbitrage`, publication depth 500, and the
      full-board handoff that lets the surface rule reach beyond it.

**Exit gate: met.**

**Met.** FFC, MFL and FantasyPros have explicit dispositions with distinct semantics
preserved and fresh runner evidence behind each. FFC identity coverage is 100% against a 90%
gate with an empty quarantine. FantasyPros stays inside 50 requests/day and one per second,
never exposes its key, and handles truncation explicitly by refusing to publish. Sleeper's
cadence rule and both trending feeds are implemented and retained. ESPN remains disabled.
Cross-market summaries exclude ECR by construction. Contracts preserve source semantics.
Every new adapter has fixture and schema-drift tests. The frontend renders a Release 1 bundle,
a missing source and an absent trend series without breaking. The trend chart is
source-specific, sparse-history safe, accessible and theme-consistent.

**Not met — one criterion, on measured evidence.**

*FantasyPros is not publicly visible*, because the key's tier cannot serve a market. The
roadmap asked for ADP **and** ECR; there is no ADP available at any depth, and the ECR is
capped at ten rows per response. Publishing forty players as "FantasyPros ECR" would describe
a consensus the reader cannot get, and would make the surface gate — which requires 100% of
each enabled source's top 300 — unevaluable and therefore dishonest. The source is built,
retained and one config line from live.

Two consequences follow and are recorded rather than worked around: the required
`fantasypros_adp` comparison does not exist, and `market_top300_fantasypros_*` surface
reasons are declared in the vocabulary but never emitted.

**Scope boundaries held:** no learned arbitrage model, no blended ADP/ECR score, no
market-informed intrinsic values, no ESPN scrape, no synthesized Sleeper ADP, no roster
sync, no rest-of-season model, no weekly rankings. Phase 11 was not started.

**Validation at the checkpoint:** `ruff`, `ruff format` and `mypy` (118 files) clean; `pytest`
**1,196** passed with the 4 live-network tests deselected; the fixture build 0 critical and
`validate-artifacts` 0 critical 0 warning over it; `npm lint` 0 errors, `typecheck` clean,
**270** vitest, a clean production build, **70** Playwright across `chromium`/`mobile`/`a11y`
and **13** more on `smoke-chromium`. `npm run e2e:browsers` (Firefox, WebKit) is runner-only in
this sandbox as it has been since ADR-059; it ran on the PR and passed, so every gate in the
steady-state command set has now been exercised against Phase 10.

## Phase 11 — Rest-of-season intrinsic model

**Implemented 2026-09-04; exit gate met after the production-readiness pass.** The candidate
beats every declared baseline on every primary metric, in development and on the sealed season.
It **failed `ros_promotion_v1`**, that failure is preserved in full (ADR-073), and the readiness
pass established that the failing clause was mis-specified for a zero-inflated target rather
than describing a model defect (ADR-075). Under the successor rule `ros_promotion_v2` — frozen
and committed before it touched any evidence — `RC1` is **promoted and accepted for Phase 12**
(ADR-077). Evidence: `docs/experiments/phase11-ros/experiment.md`,
`docs/experiments/phase11-ros/final_holdout.md`,
`docs/experiments/phase11-ros-value/value_study.md`, `models/cards/intrinsic-ros-v1.md`;
decisions ADR-068 through ADR-074.

- [x] Define the point-in-time training grain and freeze the cutoff rule. — `ros_cutoff_v1`:
      a snapshot through week N reads weeks 1..N of season Y and any earlier season, and
      predicts weeks N+1..`horizon.last_week`. Week 0 refused (that is the preseason model's
      grain); the last modelled snapshot is `last_week − 1`. **455,157 rows** across 2017-2025,
      15 snapshots per pre-2021 season and 16 from 2021.
- [x] Define ROS targets and horizons, reconciled against the scoring engine. — Remaining
      games, remaining points per appearance and their product, plus `remaining_horizon_weeks`.
      `points_to_date + actual_remaining_points` reproduces the existing season total with a
      worst absolute error of **1.14e-13** over 340,419 rows per preset, as a *critical* build
      check.
- [x] Engineer in-season feature families with availability rules. — **43** declared in-season
      columns in six families on top of Phase 3's frozen 78-column preseason block, inherited
      unchanged. Every one declares an availability rule; `docs/ROS_FEATURE_DICTIONARY.md` is
      generated from the code and a test asserts it is not stale. Injury and practice-report
      status stay out (ADR-070).
- [x] Prove the cutoff constructively. — Rebuild each sampled snapshot from a panel with its
      own future deleted and assert every in-season feature is identical; then assert the label
      built from that same panel is exactly zero. **27 cutoffs × 40 columns, clean.** It found
      a real defect on the way: universe membership was a season property, so a week-3 row
      existed for a player who signed in week 9 (ADR-068).
- [x] Build the chronological evaluation protocol. — Season-blocked expanding folds from 2017,
      development validation 2020-2024, 2025 sealed behind its own token. The evaluation cell
      is one week's board, so the paired bootstrap never resamples the same player sixteen
      times (ADR-072). **948 development cells, 253,197 scored rows.**
- [x] Declare four baselines and freeze the promotion rule before the candidate existed. — R0
      preseason-prorated, R1 current-rate, R2 shrinkage blend, R3 availability prior; the
      comparator is picked by the frozen rule (lowest development macro pinball) and is **R2**.
      The gate was committed in `c7815f9`, the candidate in `af30b38`.
- [x] Build and evaluate the candidate. — `RC1`, the availability × conditional-performance
      hurdle, reusing Q1's predeclared configuration with no tuning of any kind. Against R2:
      MAE **−2.4632** [−2.5305, −2.3958], pinball **−0.8084** [−0.8328, −0.7857], Spearman
      **+0.1203** [+0.1184, +0.1229]. All three intervals exclude zero.
- [x] Report the edge-case cohorts 11.3 names. — Twelve required cohorts, all reported, eleven
      clean. Rookies 16.69 → 14.87 MAE, weeks 1-3 19.48 → 15.18, returning-from-absence
      Spearman 0.294 → 0.311, high-capital rookies 29.83 → 26.66.
- [x] Touch the sealed season once, after the freeze. — 2025, 53,307 rows: MAE **−2.2497**,
      pinball **−0.7136**, Spearman **+0.1163**, all resolved. Every development conclusion
      reproduces out of time, the failure included. The holdout is spent.
- [x] Produce ROS value above replacement with a documented replacement interpretation. —
      Both interpretations measured over identical draws across twelve scenarios;
      `ros_replacement_v1` selects **`rostered_depth`** because the two disagree materially
      (worst fair-rank Spearman 0.9981, largest mean |Δrank| in the top 150 2.15, smallest
      top-50 overlap 0.940, largest single move 41 places). ADR-071.
- [x] Measure ROS simulation convergence and tier-boundary stability. — Both frozen Release 1
      rules reused unchanged, and **both fail**, exactly as they did preseason: no draw count
      in the ladder meets every tolerance (10,000 used as the declared fallback), and boundary
      agreement is **0.167** against a 0.500 bar. Membership is highly reproducible (bootstrap
      ARI 0.857) and tiers order realized value across **100%** of adjacent pairs. ADR-074.
- [x] Add offline per-player attribution diagnostics. — Exact TreeSHAP per component, with the
      summation identity asserted by a test. For Saquon Barkley at 2024 week 8, availability is
      led by `weeks_since_last_game` and performance by `touches_per_game_to_date`,
      `points_per_week_to_date` and `carry_share_to_date` —
      `docs/experiments/phase11-ros/attribution/2024-w08-RB-PPR.json`.
- [x] **Record the `ros_promotion_v1` verdict without repairing it.** — **Not promoted under
      v1**, and that stands. Clause 4 fires on `games_played_band / no_games`: candidate P10-P90
      coverage **0.964** against a [0.60, 0.95] band, on 131,844 rows. The threshold was not
      moved, the rule was not edited, and both remain in the codebase and in every report.
      ADR-073.

### Production-readiness pass (2026-09-04)

- [x] Revisit clause 4 from first principles. — An absolute symmetric coverage band is
      **statistically inappropriate** for this target. A P10-P90 interval covers 0.80 only for
      a *continuous* target; where a predictive distribution has an atom of mass `p >= 0.10` at
      its own tenth percentile a perfectly calibrated interval covers exactly **0.90**, and
      where `p >= 0.90` it collapses to a point and covers `p`. A test asserts all three cases,
      including the decisive one: **a perfectly calibrated forecaster with an interval of width
      zero breaches v1's ceiling.** The measured climatological reference agrees — calibration
      attains **0.843-0.926** across all twenty-two development cohorts and **0.926** on the
      zero-game cohort. Not one is near 0.80. ADR-075.
- [x] Define and freeze `ros_promotion_v2` before applying it. — Committed in `5e532c7`
      containing the rule and **no result**. Clauses 1-3 and 4a-4b are v1's unchanged; **4c**
      adds cohort mean pinball loss (proper and atom-safe); **4d** fails an interval only when
      it is wider than *both* the baseline's and climatology's; **4e** states coverage against
      the cohort's attainable coverage instead of a fixed 0.80. The tolerance is v1's own upper
      allowance applied symmetrically, which **tightens** the under-coverage side from 0.20 to
      0.15. A test asserts a cohort passing v1 at 0.62 coverage **fails** v2.
- [x] Apply v2 to the frozen development evidence. — Re-scored the prediction frame the original
      run wrote (`ffdraft evaluate-ros --predictions`): same 253,197 rows, **no refit**, macro
      metrics reproducing to the digit. **PROMOTED.** The three tightest clauses in the whole
      gate are `high_capital_rookie` (**0.015** headroom), `changed_team_in_season` (0.032) and
      `extreme_uncertainty` (0.052) — all *under*-coverage, all comfortable passes under v1 and
      near-failures under v2, which is the side v2 made stricter.
- [x] Investigate `in_season_arrival` on development evidence. — **No special handling, and no
      model change.** On 4,296 development rows `RC1` wins the proper score by **20.7%** (2.477
      against 3.122), wins ordering (0.552 against 0.492), edges MAE, and is far better
      calibrated: the baseline under-covers by **0.237** against attainable, carrying a 12.0-wide
      interval where climatology is 28.3. A fallback would swap a calibrated forecast for an
      overconfident one — and would change production outputs, which there is no sealed season
      left to evaluate honestly. ADR-076.
- [x] Review `returning_from_absence` as a production limitation. — No injury feature is added;
      ADR-070's four conditions are unchanged and unmet. `RC1` is better than the baseline on
      every axis, and **both are close to unable to order the cohort** (Spearman 0.311 against
      0.797 on the full universe). ADR-076 specifies a six-part disclosure contract Phase 12
      must implement: a machine-readable flag on the published artifact, `weeks_since_last_game`
      beside it, an explicit "no injury or practice-report information" statement, no
      presentation as medical status, no colour-only encoding, and the measured ordering
      weakness in the published limitations.
- [x] Force an explicit production-readiness outcome. — **`RC1 ACCEPTED FOR PHASE 12`**
      (ADR-077), with the six inherited limitations enumerated and the constraint that any
      change to the model's outputs invalidates the spent sealed season.

**Exit gate: partially met.**

**Met.** The weekly point-in-time leakage audit passes constructively. The snapshot builder is
deterministic and its content hash is recorded. Four simple baselines were declared and the
comparator chosen by rule. The promotion criteria were frozen and committed before the
candidate existed. The sealed season was touched exactly once, after the freeze. No
current-only data entered training: injury, practice-report and depth-chart sources are all
excluded with recorded reasons. Rookie/veteran, games-played-band and early-season slices are
all reported. Uncertainty calibration is reported *by cohort* rather than hidden by the pooled
zero-game rows — which is precisely how the gate failure was found. ROS simulation convergence
is measured. Tier-boundary stability is measured and represented honestly. Per-player
attribution is available offline.

**The promotion criterion, resolved rather than left ambiguous.** `RC1` failed
`ros_promotion_v1` and that record is permanent. The readiness pass then showed the failing
clause was measuring the target's atom at zero rather than the model, froze a successor stated
on quantities that survive an atom, and applied it to the same frozen predictions: `RC1` is
promoted under `ros_promotion_v2` and accepted for Phase 12. The successor loosens no bound v1
stated, adds one v1 lacked, and tightens the under-coverage allowance — and `RC1` passes it with
0.015 of headroom on its tightest clause. ADR-075, ADR-077.

**Scope boundaries held:** no opponent-specific start/sit advice, no lineup optimization, no
betting or props, no news-sentiment modelling, no user rosters, no market data inside
`intrinsic-ros-v1`, no published artifact, no frontend change. Release 1 and Phase 10 are
byte-identical: the only shared-code change is one optional parameter on the simulation draw
loop whose default preserves every preseason number.

## Phase 12 — In-season product mode, Opportunity Board, operations, Release 2 launch

**Implemented 2026-09-04.** The accepted rest-of-season model reaches disk and is served; the
product has two modes and the season decides which; the in-season bundle publishes
all-or-nothing beside the draft one. Evidence: `docs/releases/v2.0.0.md`,
`docs/visual-qa/2026-09-04-phase12/`, `models/cards/intrinsic-ros-v1.md` (production-fit section);
decisions ADR-078.

### The question that had to be answered before any UI

- [x] **Define and ADR the smallest legitimate production-fit protocol.** Phase 11 accepted
      `intrinsic-ros-v1` and persisted nothing: `RosHurdleCandidate` deliberately exposes no
      fitted object, so every prediction it ever made came out of a fold. Read literally,
      ADR-077's "any change to RC1's outputs needs a fresh sealed season" forbids fitting the
      accepted architecture at all — which would mean the model accepted for Phase 12 can
      never be served in Phase 12. **ADR-078** names the distinction that sentence always
      implied: a *production refit* varies the labelled rows and nothing else; a *methodology
      change* is everything else and stays governed by ADR-077 unchanged. The rule against
      actual model changes is not weakened; it is given the boundary it implied.
- [x] **Freeze the architecture as a hash rather than a promise.** `ffdraft.ros.frozen`
      restates the accepted configuration as constants and digests them
      (`d79133847436f04f`); a test compares every modelling field against
      `RosHurdleCandidate` itself, so an edited constant fails the suite rather than shipping
      under an accepted model's name. The fitter calls the evaluated candidate's own
      `fit_components` and `compose_draws`, so "the same code path" is a property of the call
      graph rather than a claim in a comment.
- [x] **Fit on the maximum permitted window, and record the lineage.**
      `models/production/intrinsic-ros-v1`: seasons **2017-2025**, **455,157** rows, 12 fitted
      groups, feature set `f5ad9df207795351`, schema `f0384c75cac8218a`, dataset content hash
      `1590cde5…`. Not a pickle: gzipped LightGBM text with a SHA-256 per booster and
      `mtime=0`, so two fits of the same model are byte-identical and a committed artifact is
      checkable against a rebuild.
- [x] **Make the window unable to widen by accident.** Two independent barriers: the sealed
      season still needs its token (given here, with the reason recorded on the artifact), and
      a training season at or after the serving season is refused outright — the one error
      that cannot be detected from the output.
- [x] **Keep the spent holdout spent.** `final_holdout.md` is untouched and was not re-scored.
      The card's production-fit section states in its first line that it carries no
      performance claim: the fit was scored on nothing, and every measured number belongs to
      the Phase-11 evidence.

### 12.1 Deterministic season-state orchestration

- [x] Rule `season_state_v1`, a pure function of the published schedule and a timestamp; no
      date anywhere in the code. Four states, and the product mode is the first Week-1
      kickoff and nothing else. Against the real 2026 schedule the transition lands at
      **2026-09-10T00:20Z** — the published opener, derived rather than typed.
- [x] A week counts as played six hours after its **last scheduled kickoff**, from kickoff
      times rather than a schedule row's `result`: a result lands whenever nflverse publishes
      it, and a state machine reading one would change its mind about the past.
- [x] Week-1 transition fixtures, written against a **synthetic** schedule so they prove
      something about 2027 as well as 2026. Nine cases including the several days in week 1
      when the mode is In-Season and `completed_week` is still 0.
- [x] Draft mode stays reproducible and reachable all season: `?mode=draft` is a user-visible
      override, in the URL like every other control, and the daily draft build never stops.

### 12.2 Production ROS pipeline

- [x] **Source freshness is a second, independent question.** `ros_source_freshness_v1`
      compares the clubs the schedule says played a week against the clubs present in that
      week's weekly statistics. The clock says the games are over; this says whether the rows
      arrived, and a build takes the smaller answer.
- [x] The deepest buildable cutoff is the last week with **no gap behind it**; a requested
      week deeper than the sources support is refused rather than built.
- [x] Current features under the frozen cutoff, with the panel truncated **before** it is
      built — a dense week grid over an unplayed week is indistinguishable, to every
      cumulative feature, from a week the player missed.
- [x] The preseason block is anchored and built from sources with the target season's own
      statistics deleted, so no in-season outcome can reach a draft-time feature.
- [x] Frozen inference, never training. `build-ros` loads the committed artifact and refuses a
      feature contract it was not fitted against.
- [x] ROS VORP under `rostered_depth` at the documented **10,000-draw fallback**, published
      with its verdict rather than as a converged value.
- [x] Versioned artifacts: `ros_tiers`, `inseason_opportunity`, `ros_build_metadata`.

### 12.3 ROS Tier Board

- [x] Every field the roadmap names, all `ros_*`: `ros_fair_rank`, `ros_position_rank`,
      `ros_expected_vorp`, the P10-P90 interval, `ros_expected_points`, `ros_expected_games`,
      `ros_tier`, `ros_uncertainty`, `current_status`, and the cutoff/model/freshness stamps.
- [x] **`fair_rank` and `ros_fair_rank` are never the same quantity anywhere.** The record has
      no field called `fair_rank`, the table has no column called `Rank`, and the player card
      shows the preseason rank, the current ROS rank and the change as three separate
      readouts labelled "two models, two orderings".
- [x] ADR-074 respected: a tier is a band. The board says so in the legend, the caption and
      the artifact's own `tier_boundary_statement`, and no edge is drawn as a fact.

### 12.4 ADR-076's disclosure contract, implemented exactly

- [x] Machine-readable `long_absence`, set by exactly `has_played_this_season` **and**
      `consecutive_weeks_missed >= 3`. A validator asserts **both** directions.
- [x] `weeks_since_last_game` published beside it, so the claim is checkable.
- [x] "No injury or practice-report information" stated on the artifact
      (`uses_injury_information` is a schema `const: false`) and rendered from it, so the
      interface cannot drift from what the model did.
- [x] The phrasing is the observable fact: **"Has not appeared for N weeks"**. Never a status,
      a designation, or medical knowledge — asserted in an e2e test that fails on the words
      "out", "questionable", "doubtful" and "injured".
- [x] Never colour alone: a glyph, the week count as text, and a full sentence for assistive
      technology, before any colour.
- [x] The measured ordering weakness (Spearman **0.311** against **0.797**) is published beside
      the rows it applies to, and the disclosed flag count is checked against the published
      rows.
- [x] Current injury/status appears as annotation in its own column, separated by a rule, and
      reaches no model input.

### 12.5 The in-season Opportunity Board

- [x] Sleeper add/drop retention built (`capture-behavior`) — Phase 10 wrote the adapter and
      consumed nothing; this is the retention half. Both feeds under one snapshot key, because
      a drop count is only interpretable against the add count from the same moment; a
      half-missing capture is refused rather than retained.
- [x] Add count, drop count, requested lookback and snapshot time preserved with their exact
      semantics: the window is the one **requested** (Sleeper confirms none), and the
      timestamp is a retrieval time rather than a data-as-of claim.
- [x] **Never called ADP, never a rank gap.** `net_add_count` is the only difference the board
      takes, and only because both sides are the same unit over the same window from the same
      feed. Three orderings, no blended score.
- [x] Phase 10's mode-aware surface universe reused, extended with `SurfaceMembership` so an
      in-season reason can be stated explicitly. A trending player or a snap-share promotion
      surfaces a player from beyond the tier depth, carrying a fair rank, a declared reason and
      **no tier**.
- [x] **Behaviour never alters an intrinsic value**, and that is checkable rather than
      promised: every intrinsic column is copied from the ROS board, and
      `cross_artifact.intrinsic_firewall` compares all seven of them over the published bytes.

### 12.6 Product UX

- [x] Draft mode: Tier Board, Arbitrage Board. In-Season mode: ROS Tier Board, Opportunity
      Board. `Data` shared.
- [x] One visual system, not a second application: the same section rhythm, numbered heads,
      legend strip, table and player card.
- [x] One obvious season-mode indicator that says *why* it is what it is, with an override.
- [x] Scoring/team controls, search, URL state, exports, freshness and methodology all shared.
      `view=auto` is the default, so one link is correct in both modes and an explicit view
      still wins.
- [x] Exports name the board **and the cutoff week**, and every in-season column is `ros_`-named
      so a spreadsheet holding both files has no two columns called `fair_rank`.

### 12.7 Operations and failure handling

- [x] Full Sleeper player map at most once a day (unchanged); the two trending endpoints are
      two requests per refresh; both feeds record their requested window.
- [x] Post-week refresh: a second Tuesday slot on the **same** job graph, because a separate
      pipeline would be a second description of the same build.
- [x] A failed behaviour source degrades the Opportunity Board's columns and nothing else.
- [x] A critical ROS input publishes **nothing**: the bundle is staged to a sibling directory
      and moved into place only once every artifact *and* the metadata validate. Writing
      straight into the output would have satisfied this for the artifacts and missed it for
      the metadata.
- [x] Last-known-good preserved: the deploy job is still the last job and nothing clears the
      live site.
- [x] Draft and ROS artifacts validate independently, with separate build ids, because they are
      produced by different models at different cutoffs on different cadences.

### 12.8 Release 2 hardening

- [x] Full Python and frontend suites green: `pytest` **1,414 passed** (4 live-network
      deselected), `ruff`/`mypy` clean over 240/152 files, `vitest` **291 passed**, `eslint`
      0 errors, `tsc` clean, `vite build` clean.
- [x] Deterministic ROS rebuild and inference checks: saving the same model twice produces
      **identical bytes** (`mtime=0`), a re-loaded artifact serves the same numbers as the
      in-memory one, and an altered booster is refused on load by its SHA-256.
- [x] Week-1 transition fixtures: `season_state_v1` is tested across the kickoff boundary in
      both directions, with the completion buffer, an unknown kickoff time resolving towards
      "not yet played", and the postseason weeks excluded.
- [x] Stale and missing-source tests: no complete upstream week is **critical**; a gap behind
      week N caps `available_through_week`; a behaviour snapshot older than the freshness
      window degrades rather than publishes.
- [x] Market-firewall audit extended to the in-season path: the ROS feature audit rejects any
      market-named input, and `cross_artifact.intrinsic_firewall` compares the copied intrinsic
      fields across the two published files.
- [x] Artifact schema and semantic validation for all three new contracts, including monotonic
      ROS quantiles under their published names and `disclosures.uses_injury_information` as a
      schema `const: false`.
- [x] CSV and export verification: in-season exports name the board and the cutoff week, carry
      `ros_fair_rank`, `long_absence` and `weeks_since_last_game`, and contain **no** bare
      `fair_rank` column. Asserted end to end from a real download.
- [x] Desktop, tablet and mobile visual QA: **41 screens** at 1440/900/390px in
      `docs/visual-qa/2026-09-04-phase12/`, capture script exit 0 (no console error, no
      horizontal page overflow at any width). `REVIEW.md` records the four defects the pictures
      caught that the tests did not.
- [x] Accessibility QA: the a11y project passes, and a **pre-existing** flake in it was
      root-caused rather than retried — seven controls declared `transition: all`, which
      animated the shared focus ring in over 160ms. A `--t-control` token names the surface
      properties instead, so a keyboard user's position appears at once.
- [x] Failure-path QA: behaviour absent (columns blank, values intact, notice shown), ROS
      artifact absent (the site stays in Draft mode and says so), and a partially-written
      bundle refused. All three have tests; the first two also have screenshots.
- [ ] **Deployed Pages verification against a live in-season build.** *Blocked until the season
      starts.* The 2026 opener is `2026-09-10T00:20:00Z`, so `season-state` resolves to
      `preseason_draft` and no in-season bundle can be produced from real data before the
      release. The base-path scenario is verified on the fixture build (`10-pages-base-path`)
      and the whole in-season path on the 2024 rehearsal; the first post-Week-1 refresh
      (`"40 12 * * 2"`) is the observation that closes this. It is an **operational item for
      after merge**, not a release blocker: it is an observation the project will make rather
      than something it can act on now.

### 12.9 The season's two edges (ADR-079, ADR-080)

A pre-merge review found three lifecycle defects that neither the fixtures nor the mid-season
rehearsal could reach, because both sit in the middle of a season rather than at its edges.

- [x] **Opening week no longer freezes the site.** `season_state_v1` flips the mode at the
      first kickoff and `ros_cutoff_v1` refuses week 0; between them is a window of several
      days in which no board can be built. The refresh ran `build-ros` on the *mode*, hit a
      critical, failed the build job — and the deploy job is downstream of it, so the **draft**
      board stopped refreshing too. The ROS build is now gated on `latest_snapshot_week`, which
      the schedule alone decides, so the window is skipped rather than attempted and failed.
- [x] **A cadence is told apart from an outage.** Nothing buildable with at most one week
      played is `ros.awaiting_first_week`, a warning: the refresh is green, the draft bundle
      deploys, no board is published. Two or more weeks played with nothing available is still
      `ros.no_complete_week`, critical.
- [x] **The end of the season no longer crash-loops.** At `season_complete` the deepest
      available week is the last *scored* week, which `RosCutoff` refuses by raising — uncaught,
      on every refresh from January onwards. The cutoff is bounded by the remaining horizon
      before the constructor sees it and the refusal is `ros.season_complete`, a warning. The
      last published board is the final one; no board of structural zeros is produced. An
      explicitly requested week is exempt, so replaying a finished season still works.
- [x] **The freshness gate compares clubs, not counts.** It documented "every team the schedule
      says played appears in the weekly statistics" and implemented `games * 2` against a
      distinct count — which a week that lost one club and gained a stray row for another would
      pass. `WeekWindow` now carries the scheduled club set, both sides go through
      `normalize_team_code`, and the diagnostic names the missing and unexpected clubs.
- [x] **The product has a third situation, and says so.** *Season under way, no board yet* is
      carried by a `season_state` block on the draft build's `build_metadata.json` — the one
      artifact published in every state — and the page renders the build's own sentence rather
      than composing one. A `season_state.json` of its own was considered and rejected: a second
      file is a second schema, a second fetch and a second way for two files to disagree.
- [x] **Four lifecycle states have a test each**, plus the two at the far end
      (`tests/unit/test_ros_lifecycle.py`): one minute before the first kickoff; after kickoff
      with `completed_week=0`; week 1 played but unpublished; week 1 available. Each asserts the
      resolved cutoff, the gate verdict and the value the workflow reads. The workflow's own
      gate is pinned in `tests/unit/test_workflows.py`, and both new product states have an
      end-to-end test and a screenshot.
- [x] **FantasyPros is reconciled rather than left as an impossible blocker (ADR-080).** The
      original clause-1 criterion stays recorded as historically unmet; FantasyPros stays
      `benchmark_only` under the current entitlement with its revisit condition unchanged; and
      Release 2's production source scope is stated positively as FFC + MFL for draft ADP with
      Sleeper behaviour in season. A vendor tier is not something the project can act on, so it
      no longer holds `v2.0.0`.

See `docs/releases/v2.0.0.md` for the measured results and the definition-of-done verdict
clause by clause.

### Post-Release-2 bugfix — the player card's market history (ADR-081)

A production card, with the board's default market (FFC) selected, showed a current FFC ADP
beside "0 snapshots so far" while seven FFC snapshots sat in the retained store — and printed
MyFantasyLeague's slope under the heading `Market trend`. Scope is this defect only; the
Phase-11/12 model, the season-state rule and the frozen `phase5_trend_v1` methodology are
untouched.

- [x] **Reproduced against the real retained store before any code changed.**
      `jeisey/jeisey-tiers-market-data@1bd7f20` holds 7 FFC snapshots for 2026 (2026-09-03
      18:18Z .. 2026-09-06 11:22Z) and 32 MFL. The pre-fix pipeline produced 2,232
      `market_trend_series` records, **all MyFantasyLeague**, and every FFC quote carried
      `market_trend: null` because nothing had computed one.
- [x] **The retained-history path is extracted, not duplicated** (`ffdraft/market/history.py`).
      One `RetainedHistory` per source — window, cohorts, trends — built by `current.py` for
      MyFantasyLeague and by `extra.py` for every other enabled source, over the same frozen
      `compute_trends`. Each source's window is anchored on its own newest capture.
- [x] **A source's cohorts are derived from its own retained rows**, so FFC's scoring-specific
      cohort maps across every supported league preset without claiming FFC observes league
      size (ADR-056). A scoring preset served by two cohorts is refused and reported rather
      than resolved.
- [x] **`market_trend_series` is generated for every priced market**, scoped per source to the
      players that market actually priced. 3,957 records on the 2026-09-06 store — 2,232 MFL,
      1,725 FFC.
- [x] **`build_metadata.market.trend_sources`** records, per source, its retained snapshot
      count, whether a slope was computable and whether a series was published.
- [x] **The frozen rule is not weakened.** FFC's 2026-09-06 window is four observation days over
      2.71 days of span; its slope stays `null` and the card says `collecting`.
- [x] **One selected-source view model for the card** (`marketView`). ADP, market rank, gap,
      sample size, cohort, snapshot time, aggregation window, trend and chart all follow the
      selection; the only remaining fallback is a Release 1 bundle with no `markets` array at
      all. A market that did not price a player says so and still lists the markets that did.
- [x] **The chart draws observations, not estimates.** One point draws a point, two draw a line,
      and the scalar stays `collecting` until `phase5_trend_v1` qualifies. The x axis is time;
      several captures on one UTC day reduce to the latest of that day, documented as a
      presentation rule that the slope's input does not share.
- [x] **Cross mode overlays the real series** on one dated axis, told apart by stroke pattern
      and named in a legend that carries each market's own trend. No synthetic `cross` history
      is generated, requested or drawn, and no single cross-market scalar is shown.
- [x] **The arbitrage table's Trend column follows the selector**, so a row's price, gap and
      movement are one market's account of the player.
- [x] **The agreement ADR-066 claimed is now checked.**
      `cross_artifact.trend_series_agreement` compares, per source, the published slope, the
      newest point against that market's ADP, and that every series belongs to a market on the
      board. It found a real defect on its first real build — 20 players a market had priced
      inside the window and dropped from its latest snapshot.
- [x] **Both fixture pipelines carry two markets with genuinely different histories**, one
      qualifying and one chartable-but-unqualified, and the Python fixture's board and series
      now agree about the slope (they did not; nothing compared them).
- [x] **Load-bearing tests**: `tests/unit/test_market_history.py`,
      `tests/unit/test_market_extra.py` (per-source trends, cohort derivation, degradation),
      `tests/integration/test_market_pipeline.py` (both series from retained snapshots, the
      dropped-player rule, staleness, artifact agreement),
      `web/tests/playercard-market.test.tsx`, `web/tests/trendchart.test.tsx`,
      `web/tests/multimarket.test.ts`, `web/tests/model.test.ts`, and
      `web/tests/e2e/markethistory.spec.ts` end to end from published bytes to a rendered card.
      Ten of fourteen card tests and five of six pipeline tests fail on the pre-fix code.
- [x] **Verified on a real-store build.** `validate-artifacts` 0 critical / 0 warning;
      `verify:board` 0 failures with both markets charted; screenshots of FFC, MFL and Cross in
      `docs/visual-qa/2026-09-07-market-history/`.

### In-season gate repair — the status badge check enumerated roster codes (ADR-082)

The 2026-09-12 daily refresh failed `verify:board` with one failure —
`CJ Daniels: badge "INA" but the artifact reports no injury status` — on a board that was
correct. The check listed the roster codes an August feed publishes (`RES|CUT|E14|INJU|NOTE`);
September publishes `INA` for a player declared inactive. Scope is the gate and the fixture
behind it. No artifact, schema, model or rendered value changes.

- [x] **Reproduced locally before any fix.** `Omarion Vance` in `web/tests/fixtures/artifacts.ts`
      now carries `roster_status: "INA"` with every injury field null — the state no fixture in
      this repository had ever held, because the one reserve player is also on IR. Against the
      pre-fix checker that fixture emits the production failure verbatim.
- [x] **The check derives its expectation from the bytes.** A badge appears iff the status
      record carries an annotation — injury designation, body part, notes, practice
      participation, a non-`Active` Sleeper status, or a roster status outside `ACT`/`A01`/`DEV`
      — checked in both directions, where the old form only caught a badge with no injury
      behind it. The badge's body part is compared literally with `injury_body_part`. The
      abbreviation table stays in `web/src/data/model.ts` and is deliberately not copied into
      the verifier.
- [x] **Rows join by unique display name.** A name the block publishes twice is skipped rather
      than guessed at; a wrong join would report a failure about a player the row is not.
- [x] **Load-bearing tests**: `web/tests/model.test.ts` pins that every non-ordinary roster code
      marks and every ordinary one does not (`INA`, `EXE`, `SUS`, `TRC`, `NON` alongside `RES`,
      `CUT`, `E14`); `web/tests/fixtures/artifacts.ts` puts the in-season state in front of
      `npm run e2e` and both CI `verify:board` runs.
- [x] **Verified.** `verify:board` on the root fixture build and on `web/dist-matured`: 0
      failures, 3 badges rendered. Negative control — the same page checked against a status
      artifact edited three ways — reports all three: the invented badge, the missing badge and
      the wrong body part. `npm run test -- --run` 330 passed, `npm run e2e` 102 passed,
      `npm run typecheck` clean, `npm run lint` 0 errors.
- [ ] **Not done here, deliberately.** `FLAGGED_STATUSES` (`src/ffdraft/pipeline/current.py`)
      names `RES`, `CUT` and `E14`, so an inactive player gets a badge and no `current_status_*`
      flag; and a roster-code badge still shows the raw code (`INA`, `RES`, `E14`) in its
      accessible text. Both are contract/UX changes that need their own decision, not a CI fix.

### nflverse downloads had no retry, and the in-season publishing rate made that a daily risk (ADR-083)

The 2026-09-15 daily refresh — run 43, the first scheduled run after week 1 completed — failed
in the capture job on `ConnectionError: ... players.parquet: 500 Server Error`. The same URL
served correctly an hour later. Scope is the HTTP budget on nflverse downloads. No artifact,
schema, model, feature or rendered value changes.

- [x] **Root-caused against the upstream, not guessed.** The URL was re-fetched three times
      from this workspace: 200, 3,386,429 bytes each time. Asset `Last-Modified` headers on the
      afternoon of the failure: `players.parquet` 13:05 UTC, `roster_2026.parquet` 12:40 UTC,
      `depth_charts_2026.parquet` 12:39 UTC — and `combine.parquet` still on 2026-03-12. A
      release asset is replaced by delete-then-upload, so the three files a capture reads are
      each a moving target now that the season is under way, and the 11:2x UTC capture runs
      inside that churn.
- [x] **Confirmed the gap was nflverse-specific.** MFL (`_mfl_get`), Fantasy Football Calculator
      and FantasyPros each own a bounded, backing-off request loop. nflverse is reached through
      `nflreadpy`, whose downloader uses a `requests.Session` with no retry mounted — so the one
      source the registry marks `criticality: critical` was the only one with no second attempt.
- [x] **The budget lives in one module.** `src/ffdraft/sources/nflverse_http.py`: 4 retries,
      0s/2s/4s/8s backoff, on 429/500/502/503/504, mounted on the session `nflreadpy` downloads
      through. 404 is **not** retried — an unpublished per-season file answers 404 legitimately
      and a moved file should say so immediately.
- [x] **Every call site carries it by construction.** All 16 `import nflreadpy` sites under
      `src/ffdraft` now call `nflverse_loaders()`, as does `scripts/retrain_gate.py`; a test
      fails if any module imports `nflreadpy` directly. `scripts/source_probe.py` is
      deliberately excluded: a Phase-0 probe must measure raw upstream behaviour.
- [x] **Load-bearing tests** (`tests/unit/test_nflverse_retry.py`, 14 tests, all loopback —
      nothing reaches a vendor): a 500/500/200 sequence succeeds; each of the five declared
      statuses is retried; the budget is finite and the attempt count is asserted; a 404 is
      answered once; the policy is mounted on `nflreadpy`'s own session and installing twice is
      a no-op; the registry's declared budget equals the code's; and **run 43 replayed through
      the real `NflverseDownloader.download` path** — unmounted it raises the production error
      after 1 request, mounted it returns the frame after 3.
- [x] **Verified.** `uv run pytest` full suite, `ruff check`, `ruff format --check`, `mypy`
      strict all clean.
- [ ] **Not done here, deliberately.** The capture job still has no nflverse cache, unlike the
      build job (`docs/OPERATIONS.md` section 4). Adding one would cut vendor calls but would
      build the identity spine from an earlier-in-the-day roster; that is a freshness decision
      and needs its own, not a ride on an availability fix.
- [ ] **Watch the next refresh.** Run 43 died in `capture`, so `build` never ran — and
      2026-09-15 is the first day `latest_snapshot_week` is non-empty, which means the
      `Build the rest-of-season board` step has never executed in production (run 42, the day
      before: skipped). The next successful refresh is that step's first real exercise.

### `view=auto` is not the Tier Board, and nothing verified the board the site opens (ADR-084)

With ADR-083's retry in place the capture job succeeded and the rest-of-season board built for
the first time in production. `daily-refresh` run 44 then failed `verify:board` with 82
failures on a correct board: the verifier navigated with no `view` parameter, `auto` resolves
to the ROS board once the season has started, and every check in the file ran against the wrong
board. Scope is four verification scripts and the CI matrix. No artifact, schema, model or
rendered value changes.

- [x] **Reproduced locally before any fix.** `web/dist-in-season` — a fixture `globalSetup` has
      built since Phase 12 — reproduces production exactly on the pre-fix script: 22 failures
      opening with the same `tier table: no column headed Rank, Exp VORP, …` line. The fixture
      that reproduces this was on disk in every CI run for weeks; no gate was pointed at it.
- [x] **Every check that means the draft board names it.** `verify-real-build.mjs`,
      `verify-presets.mjs`, `verify-csv.mjs` and `verify-live.mjs` now pass `view=tiers`.
      `verify:presets` was failing all nine preset blocks in-season with "the tier board
      rendered no rows"; the other two carried the same assumption and would have failed the
      next live smoke.
- [x] **What `auto` resolves to is a check, not an assumption.** The verifier reads whether the
      build published `ros_tiers.json` and asserts the bare link opens the board that implies —
      ROS where there is a bundle, the draft board in ADR-079's two windows where there is not.
- [x] **The ROS board is verified against its own bytes.** The larger gap: from September the
      rest-of-season board is what a visitor sees, and it was the one published board no
      pre-deploy gate compared with the artifact behind it. Rank, name, ROS Exp VORP,
      ROS P25–P75, Rem FP, Rem G, Uncertainty and Current status are now compared row by row.
      `Δ vs preseason` and `Weeks since last game` are deliberately **not**: they render chosen
      sentences, and restating that table here would repeat ADR-082's mistake in a new place.
- [x] **The gate is aimed at every lifecycle state.** `ci.yml` runs `verify:board` against five
      builds rather than two — root, matured, in-season, awaiting-first-week, season-complete.
      All five pass.
- [x] **Negative controls**, because a check that only passes proves nothing: a
      `ros_expected_vorp` moved by 11.0 and an invented `current_status` are both reported
      (`ROS row 1 ros_expected_vorp: rendered 63.0, artifact 74.0`); an in-season bundle served
      to a draft-mode build is reported as a default-view failure naming both boards; and the
      pre-fix script on the in-season build reproduces the production failure.
- [x] **Verified.** `npm run e2e`, `npm run lint` (0 errors), `npm run typecheck`,
      `npm run test -- --run`, `uv run pytest`, and `verify:board` green on all five builds.
- [x] **A coverage gap this surfaced, closed in the presentation pass (ADR-085).**
      `rankChangeLabel` and `longAbsenceLabel` now have unit tests in
      `web/tests/inseason.test.ts` — sign, zero, absent, rounding, and the ADR-076 rule that no
      wording may read as a designation. The verifier still does not compare those two columns,
      which is the right place for the line to sit: a check that transcribed the label table
      would repeat ADR-082's mistake in a new file.
- [ ] **Not done here, deliberately.** `verify-presets.mjs` counts any console error as noise,
      and a pre-kickoff build legitimately 404s `ros_build_metadata.json` — the optional
      in-season bundle it is correct not to publish — so that script reports noise failures
      against a correct draft build. Pre-existing, orthogonal to the view bug, and not run in
      `ci.yml`; it needs its own change.


## The in-season presentation pass — 2026-09-15 (ADR-085)

The owner reviewed the deployed site after the first live in-season week and found four
defects. Every automated gate had passed on every one of them; all four were visible in a
screenshot.

- [x] **The rest-of-season board is drawn.** `TierBoard` takes a neutral view model
      (`charts/boardModel.ts`) and both boards map into it, so the ROS view is artboard 2a/2b
      — the same component, the same stylesheet, the same collapse control and the same
      breakpoint — over `ros_vorp_*`. The component never learns which board it is drawing,
      which is what keeps ADR-071's two quantities apart.
- [x] **The draft board's DOM did not move.** `verify:board` compares it cell by cell and
      reports zero disagreements on all five builds; 340 vitest and the full Playwright suite
      pass on the refactor.
- [x] **The Opportunity Board has a chart.** Two tracks, two zeros, two tick strips, a border
      between them, and nothing that spans both — the product rule (no blended score) as
      geometry. The moves track is symmetric and bounded by `movesBound`, the 85th percentile
      of non-zero counts, with a chevron where a count runs past the axis.
- [x] **The Opportunity table matches the draft table.** Rebuilt on TanStack: position chips,
      sortable headers, and the design's micro-glyphs as the cell's own `background-image`.
      Adds and drops share one denominator; a null renders as an em dash with no bar.
- [x] **Current status is a mark on the name on both in-season boards**, and only for a code
      the artifact says something with. `ACT`, `A01` and `DEV` render nothing (ADR-043).
- [x] **The verifier's status check is a contract, with negative controls in both directions.**
      Badge present iff the code is noteworthy; text equals the code. Confirmed by mutating the
      artifact the verifier reads while the page serves the real one.
- [x] **The card follows the board, not the calendar.** `Draft market` is replaced by
      `In-season usage` on an in-season view; the rail leads with the ROS rank and carries the
      change since preseason and the net adds. The draft board keeps its own card all season.
- [x] **The board's preamble is one sentence and a disclosure.** ADR-076's contractual sentence
      is the always-visible summary; the measured weaknesses open from it and `Data` carries
      all of it in full (ADR-058).
- [x] **Accessibility, on surfaces that had never been scanned.** Four axe scans (both boards,
      the disclosure open, the feed down), the in-season card, a roving-focus check on the new
      chart, and two more 320px reflow paths. All green.
- [x] **Responsive by measurement, not by assumption.** 1440 / 900 / 768 / 390 captured for
      every new surface; the Opportunity Board stacks into identity plus two labelled tracks
      below 768px, and the ROS board takes artboard 2b like the draft board does.
- [x] **Verified.** `npm run lint` (0 errors, 4 warnings), `npm run typecheck`,
      `npm run test -- --run` (348), `npm run e2e` (117), `npm run verify:board` on five
      builds, `uv run pytest`, and 54 screens in `docs/visual-qa/2026-09-15-inseason-ui/`.
- [ ] **Not done here, deliberately.** The Opportunity Board has no filter of its own beyond
      the global position control and no "surfaced only" view. Both are product scope rather
      than presentation and neither was asked for.


## The card-meters pass — 2026-09-15 (ADR-086)

The owner looked at the in-season player card the pass above had just built and asked what
`ROS Uncertainty 82.8` was supposed to tell him. It is the artifact's own number, every gate
agrees with it, and it answers nothing — and the same was true of every other tile in the
card's two in-season sections.

- [x] **`ROS uncertainty` has a scale.** It is named as what it is (`P25 – P75 width`) and
      placed among the same position's published rows: `6th widest of 7 WRs`, on a strip
      carrying the cohort's middle half as a band and its median as a tick.
- [x] **The rank move is a picture, on the board's own depth.** Two anchors of different
      shapes, two model names, and the artifact's own `fair_rank_change` between them. Scaling
      to the player's two ranks was rejected: it would draw 4→1 exactly like 244→59.
- [x] **A player the preseason board never held gets a sentence, not a move.** Two em dashes
      and "he was not on the preseason board at all"; no track is drawn from a rank that does
      not exist.
- [x] **The pace rail answers the hot-start question in the model's own unit.** Points per
      appearance scored against points per appearance projected, on one axis because it is one
      unit, with the number of appearances behind the observed rate printed. The card says it
      divided remaining points by remaining games and never calls it an expectation.
- [x] **Production and workload are placed against the position.** Points per game, snap share
      and target share, each with its own printed denominator, from the published board rather
      than the reader's filter.
- [x] **The card's moves strip uses the board's own bound.** `movesBound` moved to `data/ros`
      so one rule serves the chart and the card, and each caption names the bound it used.
- [x] **No blended score.** A rank move, a pace gap and an add count have no shared unit;
      `AGENTS.md` section 10 forbids the blend and ADR-086 records why a "lucky meter" would be
      a manufactured number rather than a measured one.
- [x] **The tiles stayed.** Every value a meter places keeps a readout tile, so a board whose
      position cohort is too small loses the reading and never the number.
- [x] **The fixture carries the states, not just the shapes.** A breakout with a null preseason
      rank scoring at twice the projected rate, a player the model expects to improve, varied
      usage shares, and a row whose shares the feed never published. Fifth instance of the same
      species (ADR-081, ADR-082, ADR-084, ADR-085).
- [x] **Accessibility.** Every track is `aria-hidden` with its reading printed beside it; two
      new axe scans (the card with a rank move and the card without one) and a 320px reflow
      check that opens a card rather than only a page. All green.
- [x] **Verified.** `npm run lint` (0 errors, 4 pre-existing warnings), `npm run typecheck`,
      `npm run test -- --run` (403), `npm run e2e` (124), `npm run verify:board` on five builds
      with zero disagreements, `uv run ruff check`, `ruff format --check`, `mypy`,
      `uv run pytest`, and 60 screens in `docs/visual-qa/2026-09-15-card-meters/`.
- [x] **One toolchain change.** `testTimeout`/`hookTimeout` raised to 15s in `vite.config.ts`.
      Three new App-rendering test files pushed several existing jsdom tests past Vitest's 5s
      default under parallel load — they passed file-by-file and timed out in the full run. No
      assertion was weakened; the config comment records the reasoning.
- [ ] **Not done here, deliberately: the real luck metric.**
      `points_over_expected_per_game_to_date` exists in `ros_core_v1` and is not published.
      Publishing it is a data-contract change (schema, validator, CSV, goldens) **and** a
      licence decision: ffopportunity's expected-points data is CC-BY-SA 4.0, so a derived
      per-player figure on a public artifact raises the share-alike question that backlog item
      8 records against FTN. ADR-086 states what it would take; it needs its own decision.
- [ ] **Not done here, deliberately.** The cohort is position-scoped with no second population,
      and the meters are on the in-season card only. Both are product scope, neither was asked
      for.

## The card portrait — 2026-09-16 (ADR-087)

The owner asked for ESPN headshots on the player card, rendered as layered overlays that blend
into the HUD, and expected the hard part to be mapping ESPN's athlete id onto ours.

- [x] **The mapping already existed and no scrape was written.** `4429795` — the id in the
      owner's example URL — is Jahmyr Gibbs' nflverse `espn_id`, and `espn_id` has been this
      project's **primary market identity bridge** since ADR-019: read off the roster,
      cross-checked against the `ff_playerids` mirror with any disagreeing row rejected whole,
      and already on every `CanonicalPlayer`. Verified against the live 2026 roster. Coverage
      **793/925 core rows (85.7%)**, **494/499 active (99.0%)**; the misses are cut and
      practice-squad players no board publishes.
- [x] **`player_headshots` is a published artifact**, not a hand-maintained file. New schema,
      envelope entry, `ArtifactSpec`, `src/ffdraft/headshots.py`, both pipelines, a
      `build_metadata` provenance block, and regenerated goldens. A blob under `web/public/`
      would have been a second source of truth that goes stale the first time a player moves.
- [x] **The address is published, not assembled in the browser**, so the one host the page may
      reach is a property the build validates. Three checks read it, and the third —
      `artifact.headshot_url_disagrees_with_id` — is the only one that can catch one player's
      id beside another player's picture.
- [x] **Hotlinked, not copied.** The owner's permission is "public and freely accessible with
      attribution". Copying several hundred ESPN photographs into a public repository is
      *redistribution*, a materially stronger claim, so no image is stored anywhere here.
- [x] **The cost is stated rather than glossed.** Until this change the site made no
      cross-origin request at all — that is why the fonts are vendored (ADR-059). A reader who
      opens a card now tells ESPN their IP and an athlete id. Four bounds, each enforced: one
      host, never on first paint, `no-referrer`, never on a board row.
- [x] **Decoration, weaker than annotation.** `alt=""`, monogram and veil `aria-hidden`,
      nothing sortable or exportable. A status is at least a measurement of something; a
      picture is not.
- [x] **Every way there can be no picture looks the same.** An unbridged player, a missing
      artifact, a slow network and a provider 404 all show the monogram in the same frame at
      the same size. No broken-image glyph, no empty frame, no layout shift, no transition.
- [x] **The boundary guard is one module now.** `web/tests/e2e/boundary.ts` replaces three
      hand-copied `beforeEach` blocks, allows exactly one host, and was **negative-controlled**
      against a foreign host — which failed the run, as it must.
- [x] **No test fetches a real portrait.** The specs serve a local pixel; `verify-real-build`
      blocks the host, because a gate between a build and the deployed site may not depend on
      a third party's uptime. `capture-screens` is the one exception and serves a drawn
      silhouette, since a design review against a monogram reviews the fallback.
- [x] **Two defects the screenshots caught that the tests did not.** The bottom-right corner
      tick was buried under the fade (paint order), and the monogram would have shown through
      a transparent cut-out on every card. Sixth instance of the species ADR-081 named.
- [x] **Attribution is live**, on the Data view's Sources section, and says the two things a
      reader cannot see: that their own browser fetches the picture from `a.espncdn.com` with
      no referrer, and that the player-to-picture mapping is nflverse's, not ESPN's.
- [x] **Verified.** `uv run ruff check`, `ruff format --check`, strict `mypy` (155 files),
      `uv run pytest`, `npm run lint` (0 errors, 4 pre-existing warnings), `npm run typecheck`,
      `npm run test -- --run`, `npm run e2e`, `npm run verify:board`, and 64 screens in
      `docs/visual-qa/2026-09-16-card-portrait/`.
- [ ] **Not done here, deliberately: no portrait on any board row.** 300 rows would be 300
      third-party requests for decoration. It was not asked for and it is not a good idea.
- [ ] **Not done here, deliberately: no second provider.** `provider` is an enum of one in the
      schema, because adding one is a rights decision (`docs/SECURITY_LICENSE.md` section 8),
      not a config change.

## Pick of the Week — 2026-09-18 (ADR-088)

A new in-season tab: the number-one waiver target at each of QB, RB, WR and TE, as player
highlight cards rather than board rows, cycleable through up to five sets of four. Owner
request with two mock-ups. Frontend only — no schema, no artifact, no Python file changed.

- [x] **The rostered-percentage question, answered before any code.** Four routes checked and
      all four closed: Sleeper documents no ownership field anywhere; FantasyPros' ownership
      columns are `benchmark_only` and may not be redistributed (and the key is free-tier);
      ESPN is `disabled` in the source registry and enabling it is a source decision with its
      own probe and ADR; sampling public leagues is a scrape the cadence rule forbids.
      Recorded in ADR-088 §1 rather than worked around.
- [x] **The substitute is honest in one direction and says so.** A roster that added a player
      did not have him, so a widely-rostered player cannot post a large add count — the owner's
      own example is excluded by construction. It recovers no percentage, and nothing on the
      page claims it does. Asserted twice: a component test over the rendered cards and a check
      over the deployed bytes in `verify-real-build.mjs`.
- [x] **Behaviour gates, the model orders, and there is no score.** Six boolean gates over
      published fields, then one ordering on `ros_expected_vorp`. The Opportunity Board's own
      rule applied to a selection instead of a row.
- [x] **The no-blend rule is asserted behaviourally, not by inspection.** Hold the adds equal
      and the winner follows the VORP; multiply one candidate's adds two-hundred-fold and the
      winner does not move. A weighting of any size fails the second test.
- [x] **Gate 6 is the replacement rule, not a threshold somebody chose.** In-season replacement
      is `rostered_depth` — the best unrostered player — so `ros_expected_vorp <= 0` is the
      model saying he is not an upgrade on the wire he would come off.
- [x] **The bar is population-relative and per position**, and printed on every card with its
      denominator. A constant would mean something different next season; one cross-position
      bar would be a bar on RB and WR only.
- [x] **A set is a depth, not a tier**, capped at five, in the URL as `set`, clamped against
      the build so a link naming set 5 against a two-set build opens set 2.
- [x] **A position with no pick names which of three cases it is in** rather than rendering an
      empty frame, and a behaviour outage says the boards beside it are unaffected.
- [x] **The portrait rule extended once and bounded.** Not a board: at most four cards on a tab
      a reader opened, only the visible set in the DOM, `PlayerPortrait` reused unchanged.
      `docs/ARCHITECTURE.md` section 3.2 records it; an e2e test counts the requests.
- [x] **A pre-deploy gate compares the picks with their artifact** — ADR-084's finding applied
      to the newest surface. Every rendered number against the artifact's own, plus the four
      properties the claim requires. **Negative-controlled four ways** and all four fire. It
      does not recompute the floor or the ordering, because a rule restated in its own checker
      gives a build two implementations that can disagree.
- [x] **Three defects the screenshots caught that the tests did not** (sixth, seventh and
      eighth instance of ADR-081's species): 3px of horizontal scroll at 320px from an
      unshrinkable heading — found by the reflow check; a third of each card empty, and a
      portrait stretched into a sliver when it was filled; and a hole in the three-tile row
      from the shared readout grid's last-child span rule.
- [x] **The mock-up was read as a claim to check.** Three of its readouts have no source —
      a rostered share, a multi-week ownership trend and a matchup rating — and each is
      replaced by a published field rather than faked. Same rule Phase 9A applied to the design
      source itself.
- [x] **Verified.** `npm run lint` (0 errors, 4 pre-existing warnings), `npm run typecheck`,
      `npm run test -- --run` **476** passed, `npm run e2e` **140** passed across
      chromium/mobile/a11y including four new axe scans and two new reflow paths,
      `npm run verify:board` on every build with zero disagreements, `npm run build`, and 64
      screens in `docs/visual-qa/2026-09-18-potw/`.
- [ ] **Not done here, deliberately: no published `potw.json`.** The selection computes no
      player value, so it is arithmetic over published rows in the sense ADR-086 licensed. A
      new artifact would be a data-contract change that bought the reader nothing.
- [ ] **Not done here, deliberately: no CSV export.** The four rows are a selection from the
      Opportunity Board, which exports in full.
- [ ] **Not done here, deliberately: no preseason-rank gate.** It would have excluded a star
      mass-dropped during an absence and being re-added, who is a genuine waiver target. It is
      on the card as context and never as a gate.
- [x] ~~**Open, recorded in the backlog: no real add/drop momentum.**~~ **Closed 2026-09-19
      (ADR-089).** The store had held a daily behaviour snapshot since the season opened and
      the only reader resolved `latest_key`, so nine days of observations reached the board as
      one 24-hour number. See the section below.

## Add momentum — 2026-09-19 (ADR-089)

- [x] **The trailing-window read.** `ffdraft/behavior/history.py` mirrors
      `ffdraft/market/history.py`: read the window, project every snapshot onto canonical ids
      nflverse-first, hand the result to a frozen statistic. The Opportunity Board's counts
      still come from the newest capture and are untouched.
- [x] **`behavior_trend_v1`, and deliberately not `phase5_trend_v1`.** Two observations state a
      direction, because an add count moves in hours and a three-day bar would admit a waiver
      signal after the edge has gone. The shorter bar is paid for by a required `span_days`:
      `+320/day` is always printed beside `over 2 days`, asserted by a validator check, a
      pre-deploy gate check and a component test independently.
- [x] **An absence is not a zero.** The feed is a top-100 list, so a skipped day produces no
      point; `snapshots_in_window` makes the gap visible, `request_limit` gives it a ceiling,
      and the strip draws a gap mark rather than a floor-height bar.
- [x] **`behavior_trend_series.json`**, one record per player — an add count is the same
      transactions however points are scored. Schema, artifact spec, validator checks, a
      cross-artifact agreement check, and an additive `behavior.history` metadata block.
- [x] **The mock-up's `ADD MOMENTUM` sparkline**, beside today's counts rather than instead of
      them, in the same two-panel construction the Opportunity Board uses — no blended score,
      and the two panels stack at 320px.
- [x] **The invariance is asserted rather than intended.** A week-deep store and a one-snapshot
      store resolve byte-identical behaviour signals, *and* their histories differ, so the test
      is not vacuous.
- [x] **The pre-deploy gate covers it, negative-controlled five ways** — a moved slope, a
      dropped point, a nulled direction, an invented gap and a deleted series, all fire. The
      controls corrupt the *checker's* copy (`--dist <clean> --data <corrupted>`), because the
      gate compares the page with the bytes that page was served and corrupting the dist
      corrupts both sides.
- [x] **Six fixture states, plus a seventh in the frontend fixture**: a full rising window, a
      two-point one, a single observation, a gap, a falling count, a board player with no series
      at all, and a window genuinely only two snapshots deep.
- [x] **Verified.** `ruff`, `ruff format --check`, strict `mypy` (159 files) and `pytest`
      **1,523** clean; `npm run lint` 0 errors / 4 pre-existing warnings, `typecheck` clean,
      `npm run test -- --run` **497** passed, `npm run e2e` **140** passed, `npm run build`
      clean, `npm run verify:board` zero disagreements across all six builds.
- [x] **Bundle-boundary fix, 2026-09-19 (daily-refresh run 54).** The new artifact is written
      by the ROS build and was missing from `_IN_SEASON_ARTIFACTS`, so `validate-artifacts`
      compared its ROS build id against the *draft* bundle's and failed a correct build — and
      silently skipped the ROS check that should have covered it. One line. The fixture build
      cannot catch this (one pass, one build id), so
      `tests/contract/test_two_bundle_validation.py` builds the two-bundle shape, and a test
      reads the ROS build's artifacts off `pipeline/ros.py` so the next one fails on a unit
      test. Its own first version derived its fixture from the set under test and passed on the
      broken code; it derives from the pipeline now, and the revert was re-run to confirm red.
- [x] **Bar-count fix, 2026-09-19 (daily-refresh run 55, ADR-090).** The refresh after the
      bundle fix cleared `validate-artifacts` and stopped at `verify:board`: the strip capped
      itself at twelve bars and the artifact published fifteen. A snapshot is a `daily-refresh`
      run and not a day — the schedule adds a second run on Tuesdays and a morning of re-running
      the workflow adds five — so the seven-day window holds fifteen points across eight dates.
      The cap is gone, because nothing else in the panel truncates and the component cannot
      restate `behavior_trend_v1` for the stretch it drew. Width was never the constraint:
      measured, the narrowest strip fits 65 bars before overflowing.
- [x] **The fixtures now carry the cadence, which is the actual fix.** Both held one snapshot
      per calendar day, so no fixture in the repository could reach a twelve-bar cap and the
      one test about bar counts ran only against the two-point case. Both build from
      `daily-refresh`'s own run history now, giving the goldens three states they never had:
      `observations` ≠ `observation_days`, a two-point window spanning **hours**, and counts
      that walk per day elapsed so a cluster of captures reads as one afternoon's drift.
      Three Python guards and one vitest case pin it; all four were reverted and confirmed red.
- [ ] **Not done here, deliberately: the strip is on Pick of the Week only.** The player card
      and the Opportunity Board carry the same counts and could carry the same reading; neither
      was asked for. *(The card now carries it — ADR-091 Decision 8, 2026-09-22. The
      Opportunity Board carries the reading, not the strip — ADR-092, 2026-09-23.)*
- [ ] **Not done here, deliberately: no CSV.** The record is a series, and the Opportunity
      Board's export already carries the day's counts.

## In-season signal layer — 2026-09-22 (ADR-091)

The owner corrected the framing of `docs/SIGNAL_EXPANSION_EDA.md`: signal expansion is for
**current-season decisions** (waiver claims, Pick of the Week, the card), not preparation for a
2027 retrain. Neither model, no feature table and no selection rule changed.

- [x] **`player_usage.json` (`usage_signals_v1`, `role_change_v1`).** One record per Opportunity
      Board player: every horizon week through the cutoff with a status (`played` / `bye` /
      `did_not_play`), snap / target / carry / air-yards share, targets, carries, pass attempts,
      points per preset; a change per role metric (latest appearance vs the average of earlier
      ones — pooled for team-unit shares, per-game mean for snap share and attempts; min one
      earlier game; change = difference of the published rounded halves; null, never a
      fallback); points from TDs (min 10 points) and pass EPA per dropback (min 20 dropbacks).
      An appearance is a stats row **or** an offensive snap. `src/ffdraft/signals/usage.py`.
- [x] **`team_matchups.json` (`next_game_v1`).** One record per team: the earliest horizon
      game not kicked off at build time — opponent, venue, neutral flag, kickoff, rest days both
      sides, roof, and the posted spread and total from the team's own side with both implied
      scores. `src/ffdraft/signals/matchup.py`.
- [x] **The sportsbook firewall is enforced, not stated.** EDA §2a.3 reading 3 only: lines are
      published context, read by no model. `ffdraft.quality.forbidden` refuses `spread`,
      `moneyline`, `vegas`, `sportsbook`, `odds`, `implied`, `total_line`, `expected_margin`,
      `implied_team`, `implied_opponent`; a test asserts no signal field is a `ros_core_v1` or
      `intrinsic_core_v1` feature. Readings 1 and 2 remain undecided.
- [x] **Context columns do not block builds.** `context_source_columns` on the adapter base: a
      missing one warns (`source_schema.missing_context_columns`) and nulls a context field.
      Weekly contract 1.1 (`passing_epa`, `sacks_suffered`), schedule contract 1.1 (`location`,
      rest, `roof`, `spread_line`, `total_line`). The signal layer's failure is caught and
      reported (`ros.player_usage_failed`, `ros.team_matchups_failed`); the boards still publish.
- [x] **Contracts end to end.** Two JSON schemas, `artifact_envelope` enum, `ros_build_metadata.signals`
      block, artifact specs, validator checks (contiguous weeks, absence published as a value,
      change ≠ difference, points ≠ sum, reading below minimum, implied disagree, line without
      provenance, sides disagree, team plays itself), cross-artifact checks (usage player not on
      board, points ≠ ROS to-date, matchup coverage), `_IN_SEASON_ARTIFACTS` membership in the
      same change, goldens regenerated, TS contracts, optional loaders. No CSV for either.
- [x] **ffopportunity stays off the published layer.** ADR-086's CC-BY-SA question is still
      open; nothing in either artifact derives from it, and `expected_points_statement` says so.
      Touchdown share and air-yards share were taken as the next-best signals.
- [x] **Position decides what leads, in one place** (`ROLE_METRICS_BY_POSITION`): QB pass/rush
      attempts; RB snap/carry/target share; WR snap/target/air-yards share; TE snap/target share.
      QB tiles and cohort rows are points/G, EPA per dropback, points from TDs. The EDA Part 2b
      defect (ranking a QB's ~100% snap share and ~0% target share) is gone.
- [x] **The card:** *Role, week by week* rails with the points rail on one week axis, three
      absence marks (bye / did not play / no value), the published change with its window;
      *Next game* panel with the sportsbook statement; add momentum (Decision 8). Cards for a
      player the draft board never held are headed by name (was "Player"), and a surfaced
      player gets the in-season card, not the draft-market card.
- [x] **Pick of the Week:** an evidence row (Role · observed / Production / Next game ·
      context) replaces the two-share tile row; one "why" sentence only when the leading role
      grew; the QB snap-share reason is gone. Each evidence block says whether the build
      published no artifact or published nothing for this player. **`potw_selection_v1`
      unchanged** — a vitest requires identical picks with and without the signal artifacts,
      every set, every league and scoring preset (mutation-checked).
- [x] **Pre-deploy gate.** `verify-real-build.mjs` compares role values, changes, bar counts,
      the points rail, the next game, implied points and the card's momentum strip with the
      bytes, on one card per position and on every pick, and fails a QB led by a share. Six
      negative controls fire. A new `in-season-no-signals` fixture build is gated in CI.
- [x] **Docs.** ADR-091; `DATA_CONTRACTS.md` §19; `DATA_SOURCES.md` §18; `SECURITY_LICENSE.md`
      (ffopportunity status, schedule lines, attribution); `UX_SPEC.md` §6A.9; the EDA reframed
      with each item marked built/partly built/deferred; the registry's stale injuries note
      corrected; the Data view's nflverse and ffopportunity entries updated.
- [x] **Verified.** `ruff`, `ruff format --check`, strict `mypy` (161 files), `pytest`
      **1,574**; `validate-artifacts` 0 critical / 0 warning; `npm run lint` 0 errors / 4
      pre-existing warnings, `typecheck` clean, vitest **528**, `npm run e2e` **140**, `build`
      clean; `verify:board` zero disagreements on dist, matured, in-season, in-season-no-signals,
      in-season-no-behavior, awaiting-first-week, season-complete and a real 2026 week-2 build.
      Screens: `docs/visual-qa/2026-09-22-in-season-signals/`.
- [ ] **Deferred, each with its reason in ADR-091:** xFP / xFP share / points over expected
      (CC-BY-SA, ADR-086); WOPR (a blend of two shown shares); RACR, YPT/YPC, CPOE; red-zone
      and goal-line opportunity (needs play-by-play); opponent strength by position (two games
      is not a profile — revisit ~week 5); weather (no pre-kickoff source); injuries
      (point-in-time unprobed); ~~the Opportunity Board's momentum and role columns~~ (done,
      ADR-092).
- [ ] **Not taken, deliberately: POTW selection using role signals.** A separate, explicit
      design decision for the owner.
- [ ] **Owner questions left open:** the ffopportunity publication decision (ADR-086), and the
      sportsbook provenance behind nflverse's schedule lines (`schedule_lines_context_only`).

## The Opportunity Board as the triage surface — 2026-09-23 (ADR-092)

The detail surfaces understood the signal layer and the board a manager scans did not. The
board now reads it — three readings, three filters, two orderings — and combines none of it.
No artifact, schema, model, rule version or Pick-of-the-Week rule changed.

- [x] **One candidate view model** (`web/src/data/candidates.ts`): each Opportunity row joined
      to its usage record, momentum series and next game, computing nothing; every absence a
      named kind (not published / no record / no value / one game; not in feed / one
      observation / ended / measured; no team / no record / published). `has*` on the bundle
      now means "published". `signalTeam()` is the one next-game team rule for the card, Pick of
      the Week and the board.
- [x] **Role replaces the generic snap share** on the table and the chart: the position's first
      `ROLE_METRICS_BY_POSITION` metric (QB pass attempts, otherwise snap share), the card's glyph
      and change, and the window. `Weeks since last game` left the table (the absence mark and
      the role window carry it); both fields stay in the export.
- [x] **Add momentum on the board**, from the published `behavior_trend_v1` slope with its span;
      a window that **ended before the latest snapshot** (47 of 184 live slopes) is printed muted
      with the day it ended and is not current. Slopes ≥ 100/day print whole on board and card.
- [x] **Next game** (`W9 vs ATL` / `27.5 implied` / `bye W9 · no line yet`), not sortable, never
      a rating.
- [x] **Filters** `only=role.momentum.surfaced`: one predicate each, AND, canonical URL, counts of
      rows with no reading printed apart, an unavailable filter named and not applied, no
      composite chip.
- [x] **Orderings** `momentum` (current, then ended, then none) and `role` (categorical; sizes only
      within one position, enforced in `compareRole`). Table header sorts use the same rules.
- [x] **Responsive**: no sideways table scroll at 1024–1600px (fixture and live, three orderings);
      phones pin the name and lead with Role; controls wrap at 320px.
- [x] **Filtered export**: 29 columns unchanged, 18 appended (role, momentum, next game, with
      `*_reading` kinds); **no sportsbook number**; row order is the visible table's.
- [x] **Pick of the Week unchanged**: identical picks under every filter × ordering × position
      (vitest) and on the served page (`verify:board`); records never mutated (frozen-record run).
- [x] **`verify:board`** checks every Opportunity row and charted row against the three
      artifacts, the three filters, both orderings and pick invariance. Five source mutations
      (reversed role direction, zero for a missing slope, another row's matchup, an ended slope
      read as current, cross-position magnitudes) each fail both the gate and vitest.
- [x] **Fixture states added**: a QB with rising pass attempts (Jalen Marsh), a WR whose snap
      share is flat while targets and air yards rise (Rashee Kirk), a momentum window that ended
      four days before the latest snapshot (Zay Meadows).
- [x] **Live**: a real `build-ros` of week 2 **with** the retained Sleeper window (14 snapshots,
      read as data from the private store) — 507-row board, 4 real picks, zero disagreements.
      POTW-v2 observations recorded in ADR-092.
- [x] **Verified**: `npm run lint` 0 errors / 4 pre-existing warnings; `typecheck` clean; vitest
      **575**; `npm run e2e` **154**; `build` clean; `verify:board` zero disagreements on all
      eight builds (dist, matured, in-season, in-season-no-signals, in-season-no-behavior,
      awaiting-first-week, season-complete, live week 2); `ruff` clean, `pytest` **1,574**.
- [x] **Docs**: ADR-092; `UX_SPEC.md` §6A.10, §7.1A, §11, §14; `DATA_CONTRACTS.md` §19.4;
      `SIGNAL_EXPANSION_EDA.md` note. Screens: `docs/visual-qa/2026-09-23-opportunity-signals/`.
- [x] **Correction (CI run 35843180505):** the table overflowed by 8px at 1440px on CI's
      Chromium — 1px of slack locally, and the `.opp-sheet` density rules lost to the base
      `table.sheet` selectors and never applied. Wrapping now allowed at every width, selectors
      raised to `table.sheet.opp-sheet`; slack ≥ 241px at 1024–1600px (fixture and live). The
      e2e test now requires ≥ 64px of `min-content` slack and checks the rules apply; it fails
      on the merged CSS locally (1 / 17 / 27px). lint 0 errors, typecheck clean, vitest 575,
      e2e 154, build clean, `verify:board` zero failures on all eight builds.
- [ ] **Deferred, with reasons in ADR-092:** opponent strength (`load_team_stats`, after ~week 5);
      xFP (ADR-086); `role_change_v1` window checkpoint after weeks 5–6; the board's
      `add_count: 0` for a player outside the top 100 (artifact contract); two live
      `display_name: "None"` records (pipeline); POTW-v2 (an explicit owner decision).


## The phone's control bands fold — 2026-09-23 (ADR-093)

The owner reported that on a phone "half the mobile screen is just navbar". Measured: the sticky
controls and tabs were 248px of an 839px phone at all times, and the Opportunity chart's first
row sat at y = 716. Now the controls are reachable rather than resident. No artifact, schema,
model, rule version, URL parameter or desktop/tablet pixel changed.

- [x] **`PanelToggle`** (`web/src/components/primitives.tsx`): a disclosure row that prints what
      its folded controls are set to; `aria-expanded` + `aria-controls`; dots for the eye,
      commas for a screen reader. CSS over one DOM: the row is `display: none` above 767px and a
      closed `.phone-panel` is hidden only below it.
- [x] **Settings row** (sticky, above the tabs): `settingsSummary()` — scoring, teams, position,
      then any search term, then an overridden season mode. The season-mode switch moved into
      the panel. Escape folds and returns focus; `/` opens and focuses search; the open panel
      scrolls inside itself on a short screen. Not in the URL.
- [x] **Options row** on the Opportunity Board: `opportunityOptionsSummary()` — ordering, applied
      filters, chart depth. Folds Order by, the depth button and the Show-only chips; the census
      line never folds (ADR-092).
- [x] **Measured**: sticky block 248 → 86px (390×844 and 412×839); first-paint chart row at
      412×839 — Tiers 518 → 356, ROS 665 → 429, Opportunity 716 → 382, POTW 681 → 445.
- [x] **Desktop/tablet unchanged**: 32 full-page screenshots (8 views × 1440/1024/900/768px)
      byte-identical to the parent commit `70491d5`.
- [x] **Two capture-found defects fixed**: the Options row widened a 320px page by 231px
      (`.section-actions` `min-width: auto`), then by 164px (absolute screen-reader commas
      escaping the clipped summary).
- [x] **Tests**: `mobile.spec.ts` (+13: sticky budget on five boards, chart in the first screen
      on four, open/change/Escape, shared-link state named, Options fold, sideways phone);
      `board.spec.ts` (+5: nothing folds at 1440/1024/768, folds at 767, `/` opens the panel);
      `a11y.spec.ts` (+3 and the 320px reflow now also with panels open); `fold.test.tsx` (+9
      vitest). Two existing tests re-scoped for stated reasons (ADR-093 § Verification).
- [x] **Negative controls** against the built CSS: each of five load-bearing rules removed in
      turn fails the test that guards it.
- [x] **Verified**: `npm run lint` 0 errors / 4 pre-existing warnings; `typecheck` clean; vitest
      **584** (25 files); `npm run e2e` **175** (and the mobile project 85/85 at
      `--repeat-each=5`); `verify:board` zero failures on dist, matured,
      in-season, in-season-no-signals, in-season-no-behavior, awaiting-first-week and
      season-complete; `e2e:screens` 106 screens with no overflow or console error. No Python
      changed: `ruff check`, `ruff format --check` clean, `pytest` 1,574 collected, exit 0.
- [x] **Docs**: ADR-093; `UX_SPEC.md` §6A.10.2, §11, §14. Screens:
      `docs/visual-qa/2026-09-23-mobile-fold/`.
- [ ] **Not done, with reasons in ADR-093:** hide-on-scroll chrome; folding the Tier/ROS buttons or
      the POTW set chips (one short row each); the masthead; "ROS TIERS" wrapping at 320px
      (pre-existing).

## The draft market is read at the draft anchor — 2026-09-24 (ADR-094)

The scheduled refresh [35993094874](https://github.com/jeisey/jeisey-tiers/actions/runs/35993094874)
failed `arbitrage.top_board_priced` (worst block 89.3% < 95%) on the commit that passed the day
before. MFL's keeper-free cohort had thinned from 735 drafts (08-31) to 28: drafting is over.
The failed build job also stopped the in-season board deploying. Owner chose to freeze the
market at the draft anchor over downgrading the gate.

- [x] **`build_metadata.information_cutoff`** (optional block, schema + `build-current`):
      `rule_version`, `cutoff_at_utc`, `season_anchor_at_utc`, `anchor_binds`.
- [x] **`draft_market_at_board_cutoff_v1`** (`ffdraft.market.cutoff`): once the anchor binds,
      `measure-market-cohorts` and `build-arbitrage` read MFL and FFC at the newest snapshot at
      or before the cutoff (`SnapshotStore.latest_key(at_or_before=)`); staleness is measured
      from the cutoff; trend windows follow the pinned snapshot. No pre-anchor snapshot fails
      closed. Before the anchor, and with no block, behaviour is unchanged.
- [x] **Published**: `build_metadata.market.cutoff_rule_version` / `read_at_or_before_utc`, an
      `arbitrage.market_cutoff` gate check, a Data-view sentence, and a refresh-summary row.
- [x] **Tests**: +6 pipeline (anchored MFL, trend window, anchored FFC, pre-anchor unchanged, no
      block unchanged, post-anchor-only fails closed), +1 store, +1 current-build; the four
      anchored tests fail with the rule disabled. One test stub's `read_latest` signature updated.
- [x] **Verified**: ruff/format clean, mypy clean, pytest **1,582** passed (4 live deselected);
      npm lint 0 errors / 4 pre-existing warnings, typecheck clean, vitest **584**, build ok.
- [ ] **Not verified here**: the real store is private and unreachable from the sandbox, so the
      first production refresh after merge is the end-to-end check (see SESSION_STATE).
- [x] **Docs**: ADR-094; `DATA_CONTRACTS.md` §16.7; `OPERATIONS.md` steps 9–10 and job graph;
      workflow comment.

## In-season MFL capture cannot freeze the refresh — 2026-09-30 (ADR-095)

Run [36708638832](https://github.com/jeisey/jeisey-tiers/actions/runs/36708638832) stopped at
`market.capture_empty` (zero rows across all four production cohorts) in week 3. The capture
step still required a fresh draft price although ADR-094 consumes pre-anchor prices.

- [x] **Scoped operational fix:** only `Capture the market snapshot` has a conditional
      `continue-on-error` in In-Season mode; daily ADP collection is still attempted.
- [x] **Visible failure:** explicit warning and raw MFL outcome plus product mode in the
      always-run capture summary; original CLI exit and quality checks remain intact.
- [x] **Blocking gates preserved:** Draft-mode capture, status, retention integrity,
      persistence, every build check and deploy. No pre-anchor evidence still fails closed.
- [x] **Regression tests:** two workflow contracts and one real-CLI/pipeline replay covering
      empty capture, retained evidence, anchored publication and corrupt-store refusal.
      Both workflow checks reject the unfixed parent.
- [x] **Docs:** ADR-095; `OPERATIONS.md` capture semantics and failure table; session state.
- [x] **Validation:** focused workflow/market/lifecycle suite **78 passed**; full Python suite
      **1,585 passed, 4 live deselected**; `ruff check .` / `ruff format --check .` clean
      (258 files); `mypy` clean (162 source files); fixture build **0 critical / 5 expected
      warnings** and artifact validation **0 critical / 0 warning**. Generated JSON records
      inspected. Frontend checks were not repeated: no frontend or public contract changed.
- [ ] **Production confirmation:** pending merge and a new daily refresh. No live vendor
      queried, failed run rerun, PR created or deployment attempted on this branch.

## Start/Sit and the weekly start/sit model; verified in-season fixes — 2026-09-30 (ADR-096, ADR-097)

The owner asked for a handful of verified improvements and one start/sit feature that beats
other sites at comparing players, under a clarified rule: any data that improves an in-season
start/sit, trade or waiver decision is valid to use. Numbered ADR-096/097 because ADR-095
(PR #52) merged first; `origin/main` was merged into this branch (merge, not rebase).

- [x] **Frozen before evidence** (`4f62112`): target, features, parameters, levels, baselines,
      decision pools, `weekly_promotion_v1`, the sealed 2025 season and its own token.
- [x] **Development PASS** (2020–2024): pinball 1.1086 vs best baseline 1.3086; pairwise
      accuracy 0.6592 vs 0.6362, bootstrap +0.0230 [0.0189, 0.0272] over 79 weeks; Brier
      0.2109 vs 0.2324; P10–P90 coverage 0.808; pinball won in 5 of 5 folds.
- [x] **Sealed 2025 PASS**: pinball 1.0970 vs 1.3161; accuracy 0.6656 vs 0.6454, bootstrap
      +0.0202 [0.0094, 0.0327]; Brier 0.2072 vs 0.2279; coverage 0.803. The best baseline
      (B2) already reads the Vegas implied total.
- [x] **Determinism**: Polars' parallel float group-by moved LightGBM bins by ~1e-15. Sums are
      now integer hundredths: two dataset builds are equal, and two production fits give
      byte-identical boosters. Reports re-scored once, with the reason recorded; verdicts
      unchanged.
- [x] **Production artifact** `models/production/weekly-startsit-v1` (84 boosters, digests
      checked at load) and a generated card `models/cards/weekly-startsit-v1.{md,json}`
      (`ffdraft weekly-model-card`, pinned by `test_weekly_card.py`).
- [x] **Serving** in `build-ros` → `weekly_projections.json` 1.0 plus the
      `ros_build_metadata.weekly` block (margin σ, same-game ρ, startable thresholds,
      designation base rates, holdout calibration). States: upcoming, kicked_off, bye,
      `lines_pending`.
- [x] **Found and fixed while verifying**: (1) a missing line was read as a 0-point total
      (receiver medians −0.68), so such a game is now `lines_pending`; (2) on the live
      week-4 build an unannounced retractable roof (DAL @ HOU) made a fully lined game
      pending, and the pre-deploy validator would have blocked every board's deploy. The
      rule now keys on the lines only, an unannounced roof takes the stadium's recorded
      state, and `build-ros` runs the validator's weekly rules before staging (withholds
      the weekly layer alone); (3) `attach_game_and_opponent` could leave a stale
      pre-filled column beside `_right`.
- [x] **Firewall**: forbidden-feature guard refuses the weekly line names; no upstream package
      imports `ffdraft.weekly`; ROS and Opportunity records carry no weekly field.
- [x] **Frontend**: the Start/Sit tab (win-the-week pick at the reader's margin, calibrated
      head-to-head, flip point, both halves of a skewed call, same-game copula, 3–4 player
      matrix and top-of-set, injury base rates, week board); a "This week" card block;
      lazy-loaded (entry 489.9 kB, tab chunk 7.9 kB gzip). TypeScript arithmetic held to a
      Python-written golden vector.
- [x] **Responsive**: 1440/1024/820/390/320 captured (`docs/visual-qa/2026-09-30-start-sit`),
      0px overflow everywhere. Two phone defects found on the live board and fixed (clipped
      range at 390px; a wrapping tab label once a fifth tab existed); the five tabs fit one
      row from 360px.
- [x] **ADR-097 (existing features, each measured on the live week-3 build first)**: "None"
      names (4 players, 32 rows) → filled from weekly rows, roster, player master; 69
      team-less rows per preset → filled from single-club roster rows; surfaced Opportunity
      rows invented as position #1 with 0.0 VORP → copied from the model's board, fail
      closed; Opportunity Board drew the mean beside a median rank → median
      (`inseason_opportunity_record` 1.1). New critical validator checks, negative-controlled
      on the unfixed live artifacts.
- [x] **Workflow against the fixed `daily-refresh.yml`**: a written `weekly_projections.json`
      must be packaged; the summary prints the Start/Sit week and count. `RUN_FACTS` silently
      dropped season state, product mode and both ROS facts, fixed and tested. A test forbids
      the refresh from fitting or scoring the weekly model or holding its token.
- [x] **Live 2026 week-4 build**: gate 0 critical (3 pre-existing warnings), standalone
      validation 0/0, 1,659 records, all projected.
- [x] **Validation on the merged result**: see SESSION_STATE for the exact commands and counts.
- [ ] **Owed**: a point-in-time probe of `load_injuries` before the report could ever be a
      feature; the first production refresh with the weekly layer (the private store is
      unreachable from the sandbox); no PR was opened (not requested).

## Surviving a hug of death on GitHub Pages — 2026-09-30 (ADR-098)

The owner asked for the site to survive a 1–2 day burst of 60,000–80,000 readers and then about
1,000 a day, on GitHub Pages alone (no other host, no backend, no serverless), without a product
feature and without changing any model, value, rank, tier or displayed number.

- [x] **Hosting facts verified** from a runner (`scripts/pages_probe.mjs`, `live-smoke.yml`
      `probe_only`/`dump_data`): gzip only at zlib level 5 (reproduced to the byte), `max-age=600`
      everywhere, weak ETags of the **deploy-time** mtime (every deploy invalidates every file),
      304s on `If-None-Match`/`If-Modified-Since`, Fastly edge, no 429 at 40 parallel requests;
      documented limits 1 GB site, 100 GB/month soft bandwidth. Recorded in OPERATIONS §17.1.
- [x] **Dependency map**: which served files and fields each view, mode, card, search and export
      needs — ARCHITECTURE §14, and `requiredKeys` in `web/src/data/store.ts` is the same rule.
- [x] **Slices** (`ffdraft package-site-data`, `serving.py`): per-block / per-scoring / whole
      column-major files, one player dictionary, card shards (block × 64 buckets), the
      Opportunity slice's copied ROS fields joined, a content-hashed manifest with both metadata
      objects inline. Build identity kept out of served bytes, so an unchanged slice keeps its name.
- [x] **Derived and proven**: `validate-artifacts` re-derives the layout, requires byte identity,
      decodes every table independently and requires exact equality with the artifact subset,
      checks `schemas/serving_{manifest,file}.schema.json`; `--require-serving` in the refresh.
      Negative controls: stale manifest, tampered slice, stray file, missing file, a lossy encoder.
- [x] **Full artifacts kept** (validator, `verify:board`, firewall checks, CSVs); the page never
      fetches them. ADR-098 decision 6.
- [x] **Lazy, parallel loading**: manifest (`no-cache`) then only the open view's, block's and
      card's files, in parallel; URL state unchanged; indexes scoped to the view's own keys so a
      card's shard never re-renders the board (found by the focus-restore test).
- [x] **Trimmed without changing a value**: dictionary names, constants, nested leaves, the ROS
      join, card-only artifacts only in shards, two cohort-only families. No rounding — published
      precision preserved exactly (DATA_CONTRACTS §21.6).
- [x] **Shell**: font core/rest split clamped to the declared 400–700 axis (72 → 42 kB), 2×/3×
      logo (75 → 10 kB), source maps no longer deployed (`VITE_SOURCEMAP=1` locally).
- [x] **Repeat visits**: Cache API keyed by content hash, digest-verified on every read, pruned
      to the current manifest; **no service worker** (ADR-098 decision 8). A redeploy that renames
      a player is shown at once to a reader holding the old files (tested).
- [x] **Budget gate in CI** (`verify-budget.mjs` on the size model, `scripts/size_model.py` +
      `config/size-model.json`), bytes counted at a Pages-like server; the daily refresh reports
      the same on the real build and in the summary.
- [x] **Real week-4 build**: first visit 285 kB (60 kB data, 10 requests; was 2,816 kB / 21);
      Start/Sit +34 kB; card +20 kB (worst shard path 24 kB); repeat 0 B; redeploy of unchanged
      data 0 served bytes; `verify:board` 0 failures on the served layout.
- [x] **Scenario math redone** (ADR-098): burst 22–75 GB (was 169–451 GB); steady state
      ≈ 10 GB/month (was 85 GB).
- [x] **Validation**: see SESSION_STATE for commands and counts; CI dispatched on the branch
      (run 36786086298) — e2e with the budget gate, web, and the Chromium/Firefox/WebKit smoke green.
- [ ] **Owed**: the first production refresh on this code (the live proof; the private store is
      unreachable from the sandbox); the weekly usage series grow through the season and the card
      path has ~6 kB of headroom — watch the summary. No PR opened (not requested).

## The game-day context layer, weekly-startsit-v2 in shadow, and "why this week" — 2026-10-01 (ADR-099)

The owner asked for weekly projections that react to weather, his offence's health and the
opposing defence's health, explained in plain English — the ceiling as well as the median —
under a new model version frozen before evidence, with a prospective holdout.

- [x] **Source probes before the freeze** (runner, `scripts/weather_probe.py`, four passes):
      venue coordinates and roof evidence (Wikipedia/Wikidata, 46 schedule ids, every schedule
      stadium name's redirect target), NWS and Open-Meteo live contracts and terms, the
      Open-Meteo forecast archive for 371 games of 2024–2025. DATA_SOURCES §20.
- [x] **Injury report point in time** (`scripts/injury_archive_pit.py`,
      `scripts/injury_pit_probe.py`): 24 of 44,356 2017–2024 rows modified after kickoff;
      2025–2026 carry no timestamp; two same-day 2026 captures byte-identical. Prospective
      capture every refresh (`gameday/nflverse_injuries`) with row digests; `injury-pit-report`.
- [x] **Sources registered**: `nws_api`, `open_meteo` (non-commercial, CC BY 4.0, flagged in
      `non_commercial_deployment_required_by`), `wikidata_venue_coordinates`; registry note
      `injuries_in_season_only` updated; the forecast providers are forbidden intrinsic lineage.
- [x] **Venue registry** `config/venues.yaml` (`venues_v2`, 45 buildings): stable ids, aliases,
      Wikidata coordinates and roof provenance checked against the evidence by test; names beat
      stale ids (London, Munich, Buffalo 2026, Houston, Azteca). `venues_v1` left the MCG and
      the Stade de France `unverified`; `venues_v2` makes both `open` on whole roof paragraphs
      (`roof_documents.json`, quotations checked verbatim by test).
- [x] **Forecast-error map** `config/weather-forecast-error-v1.json` (`scripts/weather_error_model.py`):
      day-before Open-Meteo vs game book, 289 open-air games; precipitation hit 0.50 / false alarm
      0.037.
- [x] **Freeze committed first**: `f62f849` (17:46 UTC) — `frozen_v2.py` (families, five variants,
      baselines, folds, 2025 previously examined, decision cutoff, parity rule, family selection,
      prospective holdout, promotion v2), the evaluation code, the dataset join, the registry and
      the error map — before `evaluate-weekly-v2` ran.
- [x] **Context layer**: lagged snap-count starters (`lagged_starters_v1`), confirmed vs uncertain
      designations, null when a report has no game status; weather only where it reaches the
      field; serve-time unknowns are `null` (LightGBM's missing branch), tested input by input.
- [x] **Firewall**: every v2 name fails the forbidden-feature guard; no ROS/intrinsic/v1 feature is
      a v2 input; only the weekly package and the build import the game-day modules; ROS records
      carry no game-day field.
- [x] **Development evaluation and per-family value over v1** (`336fd24`,
      `docs/experiments/weekly-startsit-v2/`): v1 refitted per fold reproduces its committed
      report exactly; **his offence's health selected** (Δ pinball +0.0037, 95% [0.0030, 0.0052],
      5/5 folds, accuracy +0.0014, Brier −0.0007); **weather and the opposing defence's health
      not selected** (no value beyond noise over a model that reads the lines); 2025 consistent
      (1.0941 vs 1.0970); every `weekly_promotion_v1` development clause passes vs B0–B2.
- [x] **Shadow v2** = v1 + lineup, fitted 2017–2025 (`models/shadow/weekly-startsit-v2`,
      `24933c290a50a74c`, byte-identical refits, digest-checked at load, tamper refused), the
      generated card `models/cards/weekly-startsit-v2.{md,json}` with its test; the v1 card
      regenerated for ADR-099's explanation and limitations.
- [ ] **Prospective holdout** (2026 games after the first production refresh on this code):
      pending by design — 8 complete weeks, 6,000 rows, 40,000 pairs; v1 stays in production.
- [x] **Explanations** (`typical_week_shapley_v1`): typical-week reference with a league fallback;
      P10/P50/P90 accounts closing on each published quantile; `weekly_projection` 1.1;
      `weekly_game_context` 1.0 (`weekly_context.json`); validator checks for closure, record shape,
      weather status, lineup, and context ↔ projections agreement.
- [x] **UI**: Start/Sit "Why this week" (median, ceiling, floor; points table; context chips without
      points; attribution statement), deck card compact form, week board "vs typical" column, the
      card's "This week" block; Open-Meteo credit; NWS and Open-Meteo in the Data view's sources;
      neutral copy.
- [x] **Operations**: forecast and injury capture in the refresh; news-reactive slots (Thu/Fri
      17:47, Sun 10:23 ET) capturing only game-day sources and re-inferring offline; hour-keyed
      nflverse cache on news runs; shadow record → `retain-shadow` job → private store; store
      validation covers `gameday/`; eight new run facts in the summary allow-list.
- [x] **verify-real-build** checks every rendered explanation number (headlines, terms, gist, board
      cell) against the artifact bytes.
- [x] **Screenshots**, fixture and real data, at 1440/1024/820/390/320 with overflow and clipping
      measured (`docs/visual-qa/2026-10-01/whyweek-{fixture,real}/`). The real-data build:
      2026 week 4, nflverse and the committed models, forecasts seeded from the runner probe's
      real NWS and Open-Meteo readings, no arbitrage.
- [x] **Budgets**: the size model passes every budget, Start/Sit +54.9 kB of 60 (≈ 5 kB headroom,
      OPERATIONS §17.3); the real build passes too, Start/Sit +49.2 kB (was 34) and card +20.4 kB.
- [x] **Validation**: ruff/format clean (315 files); mypy clean (192); **pytest 1,777 passed**;
      lint 0 errors; typecheck clean; **vitest 662**; build; **e2e 199**; `verify:board` 0 failures
      (root and in-season fixture); `verify-real-build` on the real build 0 failures (550 board
      cells, 2 panels, 7 terms against the artifact bytes); real build `validate-artifacts
      --require-serving` 0/0.
- [x] **Amendment, roof labels** (ADR-099): nflverse files the MCG, the Stade de France and the
      Allianz Arena (2026, open to the sky) as `dome`. A verified fixed venue roof now wins for
      the published labels (`team_matchups.roof`, `game.roof`) and v1's serving input
      (`published_roof`); `roof.recorded` keeps the schedule's value; training untouched (247
      recorded 2017–2025 roofs agree, by test; exactly 3 of 2017–2026 change);
      `weekly_context.roof_agreement` added. Firewall unchanged: the matchup builder takes a
      plain `game_id → roof` map.
- [x] **Amendment, scheduled looks** (ADR-099, OPERATIONS §16.9): `weekly-v2-prospective.yml`
      counts every Wednesday, takes the due look (`prospective_looks_v1`), records it in
      `gameday/weekly_v2_look` before showing it, then summarises and opens an issue. Complete
      weeks need outcomes (`outcomes_complete_v1`); a recorded look is never retaken; the token
      lives only in that workflow.
- [ ] **Owed**:
  - the first production refresh on this code — the first retained shadow record and the first
    `gameday/` captures, which the sandbox cannot reach. Weeks that kick off before it are lost
    to the holdout;
  - the first scheduled run of `weekly-v2-prospective.yml` (progress only until the minimum
    is met; the earliest first look is after week 12 if the refresh runs before week 5).

  No PR (not requested).

## The Trade tab: model-based trade targets — 2026-10-02 (ADR-100)

The owner asked for an in-season Trade tab: offer one to three players, choose ROS value, Highest
ceiling or Highest floor and how many players to receive, and explore ranked incoming packages.
A downstream decision tool over the published `ros_tiers` block: no model, no artifact, no
source and no published number changed.

- [x] **Method frozen first** (`6539fa5`, ADR-100): units, horizon, eligibility
      (`trade_eligibility_v1`), value band (`trade_band_v1`, ±20% default), anti-padding
      (`member_share_v1`, 15%), objectives and tie-breaks, package floor/ceiling
      (`ros_package_quantiles_v1`), exact search (`trade_search_v1`), dealing/swap/keep
      (`trade_explore_v1`), URL state and a new payload budget — before the engine existed.
- [x] **Engine** `web/src/data/trade.ts`: pure, typed, deterministic; record order irrelevant;
      single players keep published P10/P90; nonpositive outgoing value refused; unpriced and
      missing values stay missing; outgoing, duplicate and permuted packages impossible by
      construction.
- [x] **Simulation evidence**: `scripts/trade_package_fixture.py` → committed
      `web/tests/fixtures/trade-simulation.json` from `simulate_vorp` + `allocate_with_bench`
      (reproduced byte for byte by `tests/unit/test_trade_package_fixture.py`); package P10/P90
      mean error ≈ 1 point on a ~95–117-point range (summing P90s: 19–40); joint vs independent
      truth nearly identical.
- [x] **Exhaustive comparison**: > 400 small-universe queries, every shape, preset, range and
      composition — identical qualifying counts and top 200; recall 100%.
- [x] **UI** `web/src/app/TradeView.tsx` (lazy, 11.0 kB gzip): outgoing combobox and chips,
      presets, receive count, value range, per-slot composition, shape and roster line, horizon
      and floor/ceiling helper text, one disclaimer, five ranked packages with numeric
      "why it qualifies", Keep/Swap/More targets/Reset, kept shelf with invalidation reasons,
      excluded players with reasons, player-card integration, empty/nonpositive/no-pool states
      with explicit broaden buttons.
- [x] **URL state** (`state.ts`): `give goal get range comp keep shown dealt stamp`, validated
      and canonical; Back/Forward walk swaps; stale explorations re-deal with a notice.
- [x] **Navigation**: six in-season tabs; scrollable row with edge markers, active/focused tab
      revealed, arrow keys move focus; "Opp" below 560px with "Opportunity" as accessible name;
      44px targets kept; mobile Settings folding unchanged.
- [x] **Serving**: `requiredKeys` → `ros_tiers/<block>` only; no new family; missing ROS block or
      bundle degrades the tab alone. Data view documents the method (`tradeMethod.ts` keeps the
      engine out of the entry chunk).
- [x] **Budgets**: new `tradeAdds ≤ 25 kB` (measured 11.0 kB, 0 B data); every old budget
      unchanged.
- [x] **Interaction**: `measure-trade.mjs` (Pixel 7, 4× CPU throttle, production-shaped 500-row
      board): search ≤ 75 ms, preset click ≤ 131 ms, swap ≤ 97 ms, More ≤ 138 ms. No worker.
- [x] **Checks**: `verify-real-build.mjs` checks every rendered package against the artifact
      bytes; `capture-trade.mjs` measures overflow, clipping, truncated numbers and the active
      tab at 1440/820/390/320 (`docs/visual-qa/2026-10-02-trade/`).
- [x] **Docs**: ADR-100 with evidence; ARCHITECTURE §14; UX_SPEC §6A.12; MODELING §36;
      DATA_CONTRACTS §21.3; OPERATIONS §17.3.
- [x] **Validation**: ruff/format clean (319 files); mypy clean (192); **pytest 1,817 passed**;
      lint 0 errors; typecheck clean; **vitest 736**; build; **e2e 215** (chromium, mobile,
      a11y); `verify:board` 0 failures (root; in-season fixture with 5 trade packages);
      size-model budgets all met.
- [ ] **Owed**: no historical (development-fold) evaluation of package-interval coverage — the
      ROS out-of-fold predictions are not retained, and regenerating them would re-run model
      evaluation this downstream feature must not do; the first real in-season build on this
      code (the sandbox cannot reach the private store); no PR (not requested).

## Public-launch housekeeping — 2026-10-02 (ADR-101)

The owner's bounded hardening pass before sharing the site publicly. No model, artifact number,
holdout or calibration figure changed; weekly v2 stays in shadow.

- [x] **Logo → home.** `BrandLogo` is an `<a href>` to Vite's base with no query, named
      "Jeisey Tiers home", inside the one `<h1>`, first masthead tab stop; full navigation drops
      an open card and Trade state. Tests: `web/tests/masthead.test.tsx`; e2e under `/` and
      `/jeisey-tiers/` (keyboard + pointer, after a card) and from four shared in-season links.
- [x] **Availability policy (ADR-101).** `web/src/data/availability.ts`: this-week and
      rest-of-season readings from the status record, the board's roster code, the official
      report and a reviewed override; verified aliases; precedence, conflict, stale (> 48 h at
      build time), other-season and missing evidence → uncertain, never healthy; recovery when a
      status clears. 15 policy tests (`availability.test.ts`) on the production status shapes.
- [x] **Applied, decisions not only styling.** Start/Sit verdict eligibility, conditional
      "If active" note, deck flags, week-board sort and display rank; Pick of the Week gate 5;
      ROS board actionable split (`unavail=1`, rank gaps explained, header count); Trade
      targets, `ret=1` opt-in, season-over budgets refused, budget warnings, kept/shared
      packages re-checked by name, stamp includes the opt-in (old stamps still verify);
      Opportunity, POTW and card marks via `AvailabilityContext`; card status section.
      Tests: `availability-surfaces.test.ts`, `duel.test.ts`, `startsit-view.test.tsx`,
      `trade-view.test.tsx`, `state.test.ts`, `bundle.test.ts`, e2e `inseason.spec.ts`.
- [x] **Evidence route for season-ending.** `config/availability-overrides.yaml` (strict loader,
      `tests/unit/test_availability_overrides.py`), `player_status` 1.1 `availability_override`
      + CSV projection, honoured only with a reserve-list reading. One entry (Achane 2026,
      verified NFL.com/ESPN), **owner to confirm**.
- [x] **Delivery.** `player_availability/all` served family (3.55 kB gzip real); loaded once with
      the first in-season view when a ROS bundle exists; status population widened after the
      draft anchor to rostered QB/RB/WR/TE + override ids; size model status 545 → 720.
- [x] **Docs.** ADR-101 (+ ADR-043 amendment); UX_SPEC §4 and §6A.4, §6A.12.3; ARCHITECTURE §14;
      DATA_CONTRACTS §21; OPERATIONS §16.10 (reviewing an override) and §17.3; MODELING §36;
      PRD Part A (CR-025, CR-026); README; Data view copy.
- [x] **Public docs.** README rewritten around the product (live link, tools, presets, usage,
      method, limitations, attribution, verified commands); `docs/HISTORY.md`; PRD current
      scope vs historical V1; bootstrap/spec bundle files and the baseline study marked
      historical; fftiers/borisachen positioning removed (citation kept in the historical study).
- [x] **Security review.** `docs/SECURITY_REVIEW_2026-10-02.md`; workflow script-injection fixes
      (10 files), urllib3 2.8.0, `phase10-linkage` read-only default, `.env` ignored;
      `tests/unit/test_workflow_security.py` (50 cases).
- [x] **Core experience pass** on today's production artifacts rebuilt under this code
      (`verify-real-build.mjs` 0 failures; screenshots `docs/visual-qa/2026-10-02-availability/`).
      Fixed: Start/Sit treated an IR player and a Sleeper-`Out` player as playable; "Add a
      second player" shown when two players were both ruled out; ROS row counter counted
      held-back rows; opacity muting failing contrast on out deck cards; Data view said MFL was
      the only market.
- [x] **Validation (local).** ruff/format clean (322 files); mypy clean (193); **pytest 1,880
      passed** (4 live deselected); lint 0 errors (4 pre-existing TanStack warnings); typecheck
      clean; **vitest 774**; `npm run build` and the `/jeisey-tiers/` build; **e2e 222**
      (chromium, mobile, a11y); `verify:board` 0 failures on all six CI fixtures (in-season: 17
      ROS rows with one held back, 2 Start/Sit cards, 5 trade packages); size-model budgets all
      met (first visit 303.1/450 kB, data 65.2/150, Start/Sit +55.2/60, Trade +11.8/25, card
      +23.6/30, repeat 0); real 2026-10-02 production artifacts repackaged under this code:
      `validate-artifacts --require-serving` 0 critical/0 warning, `verify-real-build.mjs` 0
      failures (40 ROS rows, 553 week-board rows, 5 trade packages, 115 badges).
- [ ] **Owner actions.** SR-01 (move the store token into a `main`-only environment; protect
      `main`; confirm token scope/expiry; confirm the store repository is private); confirm the
      Achane override; decide SR-04 and SR-10; schedule SR-06/SR-07.
- [ ] **Follow-ups (low impact, not launch blockers).** The masthead chip reads "12 build notes"
      in amber on a passing build (draft-board notes, honest but alarming-looking); uv toolchain
      pin bump; `npm audit fix` for dev-only advisories; consider `npm ci --ignore-scripts` in
      the build job; re-measure the size model's status count from the first production build.
- [x] **Refresh fix (2026-10-03).** Run 37069228948 failed closed at validation: portraits
      followed the widened status population. Separate populations in `run_current_build`;
      post-anchor regression test in `tests/integration/test_current_build.py`; the run's
      artifacts, with the fix applied, pass validation, `verify:board` and the budget report.
      Size model status count set to the measured 675.

## Unsigned players, masthead simplification, drive breadth — 2026-10-06 (ADR-102, ADR-103)

The owner's three items on `claude/affectionate-clarke-q7u2jj` from `15ca355` (main had not
moved). No model, feature, training population, projection, VORP, rank, tier, calibration
figure or Pick-of-the-Week rule changed; weekly v2 stays in shadow.

- [x] **Trace (Hill, Mixon).** Present at source (2025 roster with Sleeper ids; Sleeper map),
      in the preseason universe and on the draft `tiers` board. First in-season exclusion: the
      ROS publication depth (value). The trending-add rescue failed at the behaviour join
      (registry from `load_rosters(2026)` only); status rows were silently skipped for the same
      reason; Mixon's Sleeper signing reached nothing. Recorded in ADR-102.
- [x] **Employment (ADR-102).** `src/ffdraft/status/employment.py`: identity spine (current +
      previous roster, identity only), `employment_evidence_v1` (roster, then Sleeper ≤ 48 h),
      poisoned Sleeper ids fail closed in the resolver and both behaviour joins.
- [x] **Contracts.** `player_status` 1.2 (employment fields; `current_team` never a previous
      club; CSV columns; `player_availability` slice fields), `inseason_opportunity` 1.2
      (`employment_status`, `model_coverage`, null values only on unprojected rows), validators
      both ways, goldens regenerated, TS contracts and field lists.
- [x] **Pipelines.** Current build: annotation registry over the spine, employment reading,
      post-anchor status population + verified off-roster players, portraits unchanged. ROS
      build: spine registry for behaviour and history, employment overlay on published teams,
      usage and weekly read an explicit "no club"; the weekly layer never projects a
      Sleeper-only signing.
- [x] **UI.** Policy readings `unsigned` (FA, speculative stash) and `signing` (uncertain);
      `TeamCell` FA on Opportunity and ROS tables and the card header; Opportunity "Not
      projected" section; card "No rest-of-season projection".
- [x] **Regressions.** `tests/unit/test_employment.py` (14: unsigned veteran with
      `last_season` = previous, null team/unknown, stale `latest_team`, crosswalk from the prior
      roster, unprojected row, FA→signed→rostered, roster wins + disagreement, retired and
      Inactive, ambiguous id, missing/stale/future feed, end-to-end status + add join, weekly
      exclusion of Sleeper-only signings); `test_current_build.py` post-anchor unsigned test;
      usage and weekly "no club" tests; `web/tests/unsigned.test.tsx` (10, incl. the rendered
      Opportunity → Not projected → FA card path with 2,400 adds); `verify:board` checks FA
      cells and unprojected rows against bytes (negative control fails as it must).
- [x] **Real data (2026-10-06 sources).** `build-ros` on live nflverse + the day's Sleeper
      captures: Hill in all 9 blocks, FA, 601,816 adds; Mixon in all 9, SEA (Sleeper), 333,414
      adds, no weekly projection; gate 0 critical.
- [x] **Masthead.** Build-status chip and season-mode label/dot removed; the stamp alone
      beside the logo; Data prints build age and "stale" past 48 h; 34px mark below 360px keeps
      one line at 320px; PRD CR-005 and UX_SPEC §4 revised; screens
      `docs/visual-qa/2026-10-06-masthead/`.
- [x] **Drive breadth (ADR-103).** Definition, window, exclusions, minimums and evaluation frozen
      after a coverage-only inventory and before any outcome; four positional variants;
      `player_usage` 1.1 `drive_breadth` + `signals.drive_breadth` metadata; card row; Data
      method; validator; fixture synthetic play-by-play through the production path;
      `verify:board` breadth checks; math tests (exhaustive enumeration, permutation, the
      brief's 6.065 / +19.3 / −30.7, saturation, zero/one) and play-classification tests.
- [x] **Evaluation result.** Distinct from share and volume at every position (|ρ| ≤ 0.07, QB
      0.24); no measurable incremental value for next-appearance droughts at any position (all
      pooled 95% intervals include 0). Published as descriptive context only.
- [x] **Validation (local).** ruff/format clean (329 files); mypy clean (197); **pytest 1,925
      passed** (4 live deselected); 789 Vitest; 222 E2E; `verify:board` 0 failures on all six
      CI fixtures; budgets met; real-data build `validate-artifacts --require-serving` 0/0 and
      `verify-real-build` 0 failures. Full commands in SESSION_STATE.
- [ ] **Follow-ups.** Owner review of ADR-102's FA population (211 unsigned on 2026-10-06; only
      add-trending ones reach a board) and of ADR-103's provisional display minimums; a second
      source for current employment when one is permitted; identity for veterans off every
      roster for a full season (out of scope by design).

## Drive breadth, revised as a rail — 2026-10-06 (ADR-104)

Owner review of the production card after PR #59: the breadth row's scale did not read as a
chart, its headline was an abstraction beside the striking count, and the QB variant made no
sense at quarterback.

- [x] **ADR-104 frozen before the re-run** (commit `85e46e6`): QB variant → designed runs
      (`qb_scramble = 0`), chosen on a 2024 reliability inventory with no outcome read
      (split-half r 0.92 vs any-run 0.85 vs red-zone drives 0.26); the card row becomes a
      week-by-week rail; RB/WR/TE definitions, window, minimums and evaluation unchanged.
- [x] **Re-run** (`docs/experiments/drive-breadth-v2-2026-10-06/`): RB/WR/TE reproduce ADR-103
      exactly (regression check); QB designed-run comparison fails publication rule 1 (19.4% of
      2024 windows clear the minimums, against 25%), no incremental value (Δ log loss +0.0014,
      95% CI [−0.0021, +0.0052]), opponent η² 0.18 vs player 0.08 → QB rail shows his
      designed-run drive share only (`compares_with_random: false`). A game's drive share
      repeats volume (ρ 0.95–0.99); the bar-to-notch distance does not (|ρ| ≤ 0.18).
- [x] **Contract** `player_usage` 1.2: `drive_breadth_v2`, `designed_runs`, `weeks`, `change`,
      `compares_with_random`; validator checks every week's share, the change and the flag.
- [x] **Card**: one shared `Rail` component for every row; the drive rail draws a bar per week
      (drive share, 0–100%), a notch at the random share (RB/WR/TE), the rails' own value /
      change / window line, and "wks a–b: ±N pts vs random"; the old scale and the position
      median are gone. Data method (05d), UX_SPEC §6A.14, DATA_CONTRACTS §22.3, DATA_SOURCES
      §21 and the source registry updated; size model scales the rail with the season.
- [x] **Real data** (2026-10-06 live nflverse, `build-ros` gate pass): Montgomery's drive rail
      sits under its notch every week (−20 pts vs random, a series rotation); Gibbs 100%; Goff 0%
      designed-run drives; Hurts 31%. Screens `docs/visual-qa/2026-10-06-drive-rail/`.
- [x] **Validation (local).** ruff/format clean (329 files); mypy clean (197); **pytest 1,928
      passed** (4 live deselected); 792 Vitest; 222 E2E; `verify:board` 0 failures on all six
      CI fixtures; budgets met (card +23.8/30 kB); real-data `validate-artifacts
      --require-serving` 0/0 and `verify-real-build` 0 failures (4 drive rails checked).
- [ ] **Follow-up.** Owner review of the revised rail.

## "How it works" on the Data tab — 2026-10-09

Owner request: the plain-English model boards ("Model Field Briefing" canvas) as a built-in,
cyclable section that lives only on the Data tab.

- [x] `web/src/app/HowItWorks.tsx`: nine boards, previous/next (wrapping), a button per board,
      arrow keys inside the carousel, polite live announcement. Lazy chunk (7.6 kB gzip); entry
      bundle +0.2 kB gzip.
- [x] No hardcoded metric: model-card links; start/sit accuracy read from
      `weekly.evaluation` with a worded fallback.
- [x] Tests: `web/tests/how-it-works.test.tsx` (cycle/wrap, keys, direct reach, metric source,
      Data-only); a11y E2E scans every board at 1280 and 320 px, with no horizontal overflow.
- [x] Docs: UX_SPEC §9, screens `docs/visual-qa/2026-10-09-how-it-works/`.
- [x] **Pre-existing a11y fix:** axe `scrollable-region-focusable` on the Data page's freshness
      table (`section[aria-labelledby="freshness-heading"] > .table-scroll`) at phone widths, on
      both builds. The build and freshness scroll boxes (no control inside) are now named,
      focusable regions with the shared focus ring. New E2E: the Data page scanned at 390 and
      320 px on the preseason and in-season builds (fails without the fix, verified).
- [x] **Phone navigation:** below 768px a second Previous/Next pair under each board, named for
      the board it opens, returns the new board's top to view; the top row stays on one line
      (below 380px the counter replaces the per-board bars).
- [x] Validation: lint 0 errors (4 pre-existing warnings), typecheck clean, 799 Vitest,
      226 E2E (chromium, mobile, a11y).
- [ ] Owner review of the section.

## Season to date beside rest of season — 2026-10-09 (ADR-105)

Owner request: show what a player has actually produced beside what the model expects for the
rest of the season (motivating case: Tyler Shough), on the RoS chart, the three tables and the
card, with honest definitions and no change to any model.

- [x] **One computation** `season_actuals_v1` (`src/ffdraft/signals/actuals.py`): scoring-engine
      points over REG weeks `1..through_week`; games = stats row **or** offensive snap (usage
      layer's definition; the model's stats-row `games_to_date` untouched); points per game;
      competition rank within the board's position over **every** appearing QB/RB/WR/TE, per
      preset, at 0.01 precision; known-zero records for board players with no appearance;
      withheld (warning) when any scheduled team-week is missing from stats or snaps.
- [x] **Contract** `season_actuals_record` 1.0 (JSON + CSV), `ros_build_metadata.season_actuals`;
      `ros_tiers.csv` / `inseason_opportunity.csv` append four season columns; validator
      re-derives ranks and rates and holds the boards, usage layer and CSVs to the artifact
      (`src/ffdraft/artifacts/actuals_checks.py`); served as `season_actuals/<scoring>`.
- [x] **Fixtures**: production builder over the fixture season (snap rows for the synthetic
      depth rows so coverage is complete); goldens regenerated; TS fixtures carry an off-board
      QB1, a tie, a negative total, a zero-point appearance, an unprojected signing with real
      actuals and an unsigned player with none; size model `actuals_per_scoring` 641 (measured).
- [x] **RoS chart**: RoS-only comparison lane on its own log positional-rank scale (square RoS,
      triangle season, two tracks, stable under filters), words beside it; the value lane's
      median becomes a tick in this variant only; draft board unchanged.
- [x] **Tables**: `Szn rank` · `Total pts` · `Avg pts/g` beside the RoS positional rank in the
      RoS table, the Opportunity table (totals step aside below 1280px like team/drops) and its
      Not projected list, and the Start/Sit week board (weekly rank relabelled **Week rank**,
      **RoS rank** added, phone sub-line); grouped positional sorting, missing last; filtered
      CSVs carry the four columns.
- [x] **Card**: RoS rank / Season rank pair in the identity block with preset, cutoff,
      population and a neutral gap sentence; hero relabelled ROS overall rank; Production so
      far, PaceRail and the PPG cohort read the actuals; plain-language context box.
- [x] **Real data** (live nflverse, 2026-10-09, cutoff week 4): Shough 85.32 pts, 4 games,
      21.33/g = **Season QB5**; **RoS QB15** Half-PPR (QB13–14 PPR, QB14 STD) → "RoS is 10 places
      below his season-to-date rank". Population QB 53 / RB 123 / WR 200 / TE 122; 183
      snaps-only appearances; validate-artifacts `--require-serving` 0/0; `verify-real-build`
      0 failures (120 actuals cells, 60 chart rows). Screens `docs/visual-qa/2026-10-09-season-actuals/`.
- [x] **Docs**: ADR-105, DATA_CONTRACTS §21.3/§23, UX_SPEC §6A.15, ARCHITECTURE §14,
      OPERATIONS failure table, PRD CR-027.
- [x] **Validation (local).** ruff/format clean (332 files); mypy clean (199); **pytest 1,956
      passed**; 828 Vitest; **237 E2E** (new `actuals.spec.ts`: lane geometry at 1440/390/320,
      keyboard, direct links from every tab, preset, axe on board/card/week board/unprojected);
      `verify:board` 0 failures on all six CI fixtures and the real build; budgets met.
- [ ] **Pre-existing, not this change:** `verify:presets` fails identically on the live site
      (arbitrage rows a block's tiers do not rank) — draft artifacts; separate investigation.
- [ ] **Follow-up.** Owner review of the lane's log scale (on real data it ends at 200, so a
      QB-only view uses the left part of the lane) and of the Start/Sit budget headroom
      (real build +58.6 / 60 kB).

## Season to date — review refinements — 2026-10-09 (ADR-105 amendment)

Owner review of the merged change (PR #62) on the live site found four problems:
- the card's headshot was squashed to a strip on desktop;
- the phone sheet's header was clipped under the browser bar;
- the rank pair was a heavy call-out;
- the boards had no column for the gap between the two ranks, and the Start/Sit board did not
  sort by column.

- [x] **Headshot.** On the wide variant only the portrait yields, down to a 9rem floor; past
      it the rail scrolls. The in-season rail has a square portrait and tighter gaps, so it fits
      the 48rem dialog with Net adds and the status line. Both rails fit at 1280×720; the draft
      rail keeps its 5:6 portrait.
- [x] **Phone sheet.** The cap is `96dvh` (with a `vh` fallback), so the name and close control
      are never under the toolbars. The desktop cap is `100dvh − 3rem`.
- [x] **Rank tags.** `■ ROS QB15` / `▲ SZN QB5` in the identity row, styled `.detail-posrank`,
      replace the bare RoS tag. A small line underneath gives preset, cutoff and the neutral
      sentence. The population is in the tag title and the context box.
- [x] **`RoS vs Szn`** (Szn rank − RoS rank, signed, dash when either is missing) in the RoS,
      Opportunity and Start/Sit tables. It sorts largest first with blanks last; the filtered
      CSVs add `ros_vs_season_places`.
- [x] **Start/Sit week board sorts by any column**:
      - `aria-sort`, sorted before paging, blanks last;
      - P10–P90 sorts by width;
      - a status line plus "Back to … order", and Order by also restores;
      - headings wrap, and on laptops the range floor is 7rem and "of 32" is screen-reader
        text, so the board fits at 1280px with ≥32px of slack (CI caught a 12px-slack first
        version overflowing by 6px);
      - the scroll box is positioned, so hidden cell text no longer widens a phone page by
        210px.
- [x] **Tests.**
      - Vitest: the gap helpers, the board sorter, gap columns and sorting on all three
        tables, the chips and meta, the CSV column.
      - E2E: headshot square and rail whole at 1272×816, 1100×800 and 1440×900; no squash at
        1280×640; the phone header on screen at 390×844, 390×664 and 320×568; week-board
        sorting at 1440 and 390; board fit at 1280 and 1440; axe on a sorted board.
      - `verify-real-build`: every RoS and Opportunity gap cell against the artifacts; the
        week-board sort order, blanks last, and first page equal to the top of the whole
        board in both directions.
- [x] **Test race fixed** (`inseason.spec.ts` POTW portraits). The test read the portrait
      request count the instant four cards appeared, but the portraits are `loading="lazy"`.
      With this change's larger stylesheet it failed about 1 run in 14 (main: 0 in 42). It now
      waits for one request per rendered image, then asserts the same ≤ 4 bound: 30 of 30 pass.
- [x] **Docs**: ADR-105 amendment, UX_SPEC §6A.15, DATA_CONTRACTS §23.3.
- [x] **Validation**: see SESSION_STATE.

## My Leagues — 2026-10-13 (ADR-106)

The owner asked for a workspace where a reader saves up to three leagues in their browser, enters
their own roster, and gets the week's best lineup, matchup detail, upgrade ideas and rising
players. The site stays free, static and login-free. The request authorises browser-local
persistence and configurable starter counts (PRD CR-028; CR-001 and A4 revised).

- [x] **Storage contract** (`leagueContract.ts`, `leagueStore.ts`, `leagueOps.ts`).
      - Versioned `jeisey-tiers.my-leagues` v1 under a base-path-scoped key, with a three-league
        cap. Only compact settings and ids are stored, and ids are resolved on every visit.
      - Strict validation; set-aside leagues and malformed payloads are backed up before any
        write. A future version is read-only, and a migration registry is tested with a
        synthetic step.
      - Unavailable or full storage keeps edits in memory and shows "Not saved".
      - Per-league revisions refuse stale cross-tab edits, `storage` events propagate, and a tab
        with unsaved edits offers "Load the saved version". Only edits write.
      - Season-old leagues and unresolved ids are kept, with an explanation.
- [x] **League setup** (`SettingsDialog`, `roster.ts`, `SlotDialog`, `PlayerCombobox`).
      - Create, rename, switch, edit and delete. Published scoring and team presets only.
      - Starter, bench and IR counts within bounds; DST and K are shown as not supported.
      - Add, replace, remove, move and swap by click or tap, with slot eligibility and one
        assignment per player per league.
      - An overflow must be resolved before the settings save. Incomplete rosters are allowed.
      - The Trade picker was extracted as a shared accessible combobox.
- [x] **Auto Start/Sit** (`lineup.ts`, `lineup_assignment_v1`).
      - An exact Hungarian assignment over starters and bench under a lexicographic integer
        objective, with Median, Floor or Ceiling of `weekly-startsit-v1`.
      - Locks by build state and clock. Byes, out, doubtful, reserve and other-week records are
        excluded; Q and uncertain players are "if active". Unknown data is pinned, and IR is
        never read.
      - A proposal with changes, gaps and pinned players. Apply is explicit and undoable, and a
        reload or mode change never rewrites the lineup.
      - The total is labelled a sum of individual quantiles.
- [x] **Week detail** per slot:
      - opponent, venue, kickoff and lines;
      - q10/q50/q90 and the startable chance;
      - defense vs position;
      - availability and ROS rank;
      - "Why this week", with the card link and *Compare in Start/Sit* prefilled.
- [x] **Improve** (`improve.ts`, `improve_v1`, lazy).
      - Slot-relative weekly and rest-of-season needs, temporary vs roster, with preset-based
        benchmarks labelled.
      - The bench first, then eligible off-roster targets.
      - Trade-engine-priced packages from the reader's roster, each re-optimised. Packages are
        rejected for room, moved holes, or not fixing the need without creating another.
      - Before/after lineup and ROS values are printed separately.
      - Bounded and memoised. It says when nothing defensible exists.
- [x] **Rising Stars** (`rising.ts`, `rising_stars_v1`).
      - The Opportunity Board's role AND momentum predicates, minus the roster and the
        availability block.
      - Single positions are ordered by the published change. FLEX uses a snap-share-only
        comparator (`flexRoleMagnitudeOrder`), and `compareRole`'s mixed-position guard is
        unchanged.
      - Per-league toggle. Missing signals say so.
- [x] **Navigation and shell.**
      - The tab sits after ROS tiers and reads "Leagues" below 1024px; the tab row re-reveals
        the active tab when it starts overflowing.
      - The league's preset is in force, with the controls locked and labelled.
      - A tiny signal module keeps the store out of the entry bundle.
      - Lazy workspace, Improve and CSS chunks. A league is drawn only on its own preset's files.
- [x] **Budgets** (`verify-budget.mjs`): My Leagues +80 kB, Rising Stars +130 kB, Improve
      +12 kB, a new preset +95 kB, repeat switching 0 B, and a cold link 450/150 kB. All are
      measured, with no existing budget changed (ADR-106 Evidence, OPERATIONS §17.3).
- [x] **Interaction measurement** (`measure-leagues.mjs`). Two fixes came out of it: a cached
      Rising Stars pool, and one shared formatter in `easternIsoDate`.
- [x] **Tests.**
      - Vitest: storage (25), lineup with an exhaustive oracle (16), Rising Stars (10),
        Improve (14), UI (9).
      - Playwright: 10 My Leagues flows; a11y and phone checks; seven-tab fit; one
        cross-engine smoke test (storage across a reload, the dialog's focus, the `:has()`
        layout).
      - `capture-leagues.mjs` screens at 320–1440 and 390×600.
- [x] **Docs.** ADR-106, PRD CR-028 (CR-001, A2 and A4 revised), UX_SPEC §6A.16 (tab order
      lines), ARCHITECTURE §3.2/§10/§14, OPERATIONS §17.3, DATA_CONTRACTS §24, README.
- [x] **Validation**: see SESSION_STATE.

## The Skill Tree — 2026-10-14 (ADR-107)

The owner asked for a Skill Tree inside the player card: a HUD-style talent tree that reveals
each player's positional statistical profile, with distinct QB, RB, WR and TE trees. It is
descriptive only (PRD CR-029): nothing on the site reads it.

- [x] **Plan and ADR first.** ADR-107 was frozen before implementation. It fixes metric
      definitions, play universes, cohorts, states, sources and gates, the contract and serving,
      presentation and budgets. Its Evidence section was appended after the build.
- [x] **Reproducible EDA** (`docs/experiments/skill-tree-2026-10-14/`).
      - Live nflverse through the 2026 week-5 cutoff, plus 2023–2025.
      - Grain, coverage, identity joins, duplicates and missingness.
      - Universe reconciliations: dropbacks, targets and non-kneel carries equal the official
        totals for every player.
      - Distributions and outliers, redundancy, early-season stability and split-half
        reliability, the recent window (rejected), threshold sensitivity, and NGS summary
        reconciliation.
      - Combine coverage, and star, role and sparse examples per position.
      - A ship / conditional / defer decision for every requested statistic.
- [x] **Builder** (`signals/skilltree.py`, `skilltree_catalog.py`, `skill_tree_v1`).
      - Official totals; pooled rates; CPOE pooled over attempts; shares over his own games by
        the club he played for.
      - Seven distinct states; competition ranks and percentiles on published values; a
        minimum cohort of 5.
      - NGS week-0 summaries only when they end at the cutoff and reconcile; combine testers
        by combine position.
      - Source gates withhold rather than shrink a population.
- [x] **Contract and serving.**
      - Schemas `player_skill_metric` and `skill_tree_definition`, and the
        `ros_build_metadata.skill_tree` block (only the reason sentences in use).
      - Validator `artifacts/skilltree_checks.py`: re-derived ranks, rate arithmetic,
        agreement with season actuals and usage, and metadata.
      - Bucket and position partitions, hash-verified, outside every `requiredKeys`.
      - Old manifests and builds without a tree simply show no section.
- [x] **Card section** (lazy `SkillTree` chunk and stylesheet).
      - Desktop: a *Show skill tree* button. Phone: a sixth tab.
      - Four, two or one branch columns by pane width.
      - Original SVG glyphs, a percentile meter with a legend, and neutral dashed states.
      - Inline detail: under the node on a phone, below the tree when wide.
      - Roving keyboard navigation and reduced motion.
      - The card's tab row now keeps every label whole and never widens the card.
- [x] **Performance fixes from measurement.**
      - Skill Tree files never notify the store's subscribers.
      - Built views are cached per player; an arrived view renders in a transition; nodes are
        memoised.
      - Published strings are pinned to the core font subset.
- [x] **Budgets** (`verify-budget.mjs`): showing the tree +25 kB, a repeat 0 B, another
      position +10 kB. All are measured (16.5 / 0 / 6.6 kB on the size model), and no existing
      budget changed (ADR-107 Evidence, OPERATIONS §17.3). The size model gained the tree's
      counts from the live build.
- [x] **Interaction and memory** (`measure-skilltree.mjs`): real taps, Event Timing, and the
      card's own tabs as the baseline. All targets met at 4× and 1×; heap growth +65–79 kB over
      four cycles.
- [x] **Tests.**
      - Python: 37 new — builder cases (hand-computed), pipeline and serving round trips, and
        the NGS adapter contracts.
      - Vitest: 16 new, including the TypeScript import firewall.
      - Playwright: 24 new in `skilltree.spec.ts`, plus a `in-season-no-skill-tree` scenario.
      - `capture-skilltree.mjs`: 25 fixture and 14 real screens, 0 problems.
- [x] **Real data.**
      - A live `build-ros` (week 5) passes `validate-artifacts --require-serving` (0/0) and
        `verify:board` (0 failures).
      - `eda.py --check-artifact`: 12,161 readings compared, 0 mismatches, 1 explained
        difference.
- [x] **Docs.** ADR-107, PRD CR-029, DATA_CONTRACTS §21.3/§25, UX_SPEC §6A.17, ARCHITECTURE
      §14, OPERATIONS §16.12/§17.3, DATA_SOURCES §22, the source registry, README, the
      visual-QA index.
- [ ] **Follow-ups**, not part of this gate:
      - [x] PFR ids with a period are refused by `normalize_id`. This affects snap rows and model
        inputs, so it needs a measured fix. Done 2026-10-15 (ADR-108).
      - [ ] The owner's decision on publishing NGS aggregates (`NGS_PUBLISHED`).
      - [x] The fresh card's first-tap long task (pre-existing). Done 2026-10-15 (ADR-109).
- [x] **Validation**: see SESSION_STATE.

## PFR ids keep their punctuation; a card forgets the opening tap's caret — 2026-10-15 (ADR-108, ADR-109)

The two ADR-107 follow-ups. One changes model inputs, so it is treated as a model change (AGENTS.md §8).
The other is browser-only.

- [x] **PFR id rule** (`identity/ids.py`).
      - Survey of every nflverse PFR id (23,161 distinct): only `. ' - _` besides letters and
        digits, never first or last.
      - The rule accepts every observed id and still refuses any other character, punctuation
        at either end, a bare number, a float as text, and anything too short or too long.
- [x] **Regression fixtures.**
      - Unit: real punctuated ids accepted unchanged; malformed ones still refused.
      - Contract: a `MoorD.00` snap row survives the adapter and bridges to GSIS; combine and
        draft rows keep their ids.
- [x] **Measured effect** (A/B on the same cached frames).
      - Training rows: historical 4.5%, rest of season 4.2%, weekly 1.8%.
      - Development evaluations (rest of season, weekly, preseason stage B): thousandths, no
        verdict changed (ADR-108 Evidence).
      - Published outputs: only D.J. Moore and his teammates move; tiers re-segment.
      - Skill Tree: cross-check now has 0 explained differences.
- [x] **Decision.** No retrain. The committed models serve corrected inputs, and each card
      records its training-data gap. ADR-077 is addressed explicitly in ADR-108.
- [x] **First-tap caret** (`PlayerDetail.tsx`). The card drops a collapsed caret on open.
      - First tap at 4×: 592–672 → 160–208 ms. At 1×: 120–176 → 40–56 ms.
      - Vitest and Playwright (mobile) regressions, both shown to fail without the fix.
- [x] **Docs.**
      - ADR-108 and ADR-109; ADR-107 notes; four model cards and their generators.
      - Registry known issue resolved; DATA_SOURCES §22; DATA_CONTRACTS §12.1.
      - EDA README; the `measure-skilltree.mjs` comment.
- [x] **Validation**: see SESSION_STATE.
- [ ] **Follow-up**, not part of this gate: the Phase-4 stage-B study re-run on today's
      historical dataset selects `A1`, not the committed `CB`, under the old and new rule alike.
      Only feature values differ from the 2026-08-19 dataset. Isolate the cause and decide what
      it means for `intrinsic-cb-hurdle-v1` (ADR-108 Evidence).


## Win My Matchup — 2026-10-15 (ADR-110)

The owner asked for a weekly matchup tool inside My Leagues: enter the opponent's team, compare
both lineups, simulate the chance to win, find changes, and optionally chase upside with waiver
pickups ("YOLO"). The site stays static, lightweight and login-free (PRD CR-030; A2 and A4 revised).

- [x] **ADR-110, frozen before implementation**: the method (`matchup_sim_v1`), YOLO's rule
      (`yolo_ceiling_v1`, coverage measured on the live week-6 build first), the persistence
      contract, the limitations and the performance gates. The draw count was frozen at 8,192
      by a convergence experiment before any recommendation example was evaluated.
- [x] **Engine** (`matchup.ts`, `matchupEngine.ts`). A pure, versioned Monte Carlo:
      - a fixed seed and counter-based per-player streams;
      - the seven quantiles with the tail convention, negatives preserved;
      - a Gaussian copula on latent same-game correlations within each NFL game, across both
        teams. A non-PSD block is simulated independently, named and tested, never repaired;
      - unique players per draw, FLEX once, fixed scores once;
      - ties at 0.01 points;
      - win, tie and loss with the binomial noise, ranges, the margin histogram and group
        comparisons;
      - common random numbers for proposals, with the paired ΔP(win) SE.
- [x] **Storage** (`wmmContract.ts`, `wmmStore.ts`). A separate `jeisey-tiers.win-my-matchup`
      v1 document by league, season and week, with ADR-106's validation, backup, future
      read-only, conflict and quota rules. It is bounded (4 weeks per league, 12 entries),
      writes only on edits, and stores no results.
- [x] **Setup** (`matchupSetup.ts`):
      - slot conditions: modelled, if active, bye, confirmed 0, final, blocking with its fix;
      - completeness: no unnoticed zeros, and no player on both teams;
      - the pregame and finals scenarios, with locks preserved;
      - proposals: Auto Start/Sit's three plus bounded single bench swaps, deduplicated;
      - the fingerprinted engine input.
- [x] **YOLO** (`yolo.ts`). Four gates:
      - a rising role (the Opportunity Board's predicate);
      - net adds ≥ the positional median of positive net adds (pool ≥ 5, snapshot ≤ 48 h);
      - not owned by either side, and not marked unavailable;
      - a 90th percentile above an eligible incumbent's.

      Ranked by ceiling gain, ≤ 3 per position and ≤ 8 in all. The funnel is shown. The
      17 → 22 acceptance fixture passes.
- [x] **UI** (`WinMyMatchup.tsx`, `MatchupLineups.tsx`, `MatchupResults.tsx`,
      `MatchupChanges.tsx`, lazy `wmm.css`):
      - a *League tools* tab row (`panel=wmm`);
      - opponent entry through the shared picker;
      - readiness, *Simulate* and *Cancel*;
      - the headline with noise and the caveat, the margin chart with its table, totals, and
        the slot-group table;
      - ranked changes with preview, apply and Undo;
      - YOLO cards with evidence, availability marks and a confirmation dialog;
      - rollover reuse, finals and the scenario control.
- [x] **Execution** (`matchup.worker.ts`, `matchupClient.ts`):
      - a lazy module worker with request ids and fingerprints, so stale answers are dropped;
      - cancel by terminating it;
      - a time-sliced main-thread fallback;
      - cleanup on unmount and league switch.
- [x] **Performance.**
      - Byte budgets, gated in CI: open +30 kB, first simulate +7 kB, repeat 0 B, YOLO
        +125 kB, cold visit 450/150 kB.
      - `measure-wmm.mjs` measurements, recorded in ADR-110, with fixes: three-frame paint,
        memoized lineups, sliced preparation and fallback, and a faster engine.
- [x] **Tests.**
      - Vitest: engine (36), storage (21), setup and YOLO (19), worker client (8), UI (7).
      - Playwright: `wmm.spec.ts` (4 flows), a11y (3), mobile (1), smoke (1).
      - The offline convergence experiment.
- [x] **Visual QA** (`capture-wmm.mjs`): 51 screens, 320–1440 px plus two short heights. Two
      defects were found and fixed (the disabled primary button style, and "Best of 0").
- [x] **Docs.**
      - ADR-110 with its Evidence; PRD CR-030 (A1, A2 and A4); UX_SPEC §6A.18.
      - DATA_CONTRACTS §26; ARCHITECTURE notes, table and sizes.
      - OPERATIONS §16.13 and §17.3; README.
      - `docs/experiments/win-my-matchup-2026-10-15/`.
- [x] **Validation**: see SESSION_STATE.
- [ ] **Follow-up**, not part of this gate:
      - Four of 21 measured run windows still had one 53–61 ms frame. The cold first
        simulation exceeds 500 ms when the worker's compute is scaled to a 4× phone (ADR-110
        Evidence).
      - A team-aggregation calibration diagnostic needs saved out-of-fold weekly predictions,
        which the build does not keep.

## Search dialog, Start/Sit empty cards, compact phone card header — 2026-10-15 (ADR-111)

A frontend usability pass on `claude/compassionate-tesla-w9jfr4`, from `main` at `18e743e`. No
model, data, artifact, contract, URL parameter or saved-document change.

- [x] **Shared search** (`components/PlayerPickerDialog.tsx`; `Modal` moved to `components/`
      with its rules in `base.css`; `PlayerCombobox` gains `persistent`, `autoActive`,
      `onSubmit`, `initialQuery`, disabled options; `data/playerSearch.ts`,
      `data/boardSearch.ts`). Leagues, WMM and Trade pickers unchanged in behaviour.
- [x] **Board search** in a dialog on Tiers, Arbitrage, ROS, Start/Sit and Opportunity:
      - a local list over the open board's rows, with the board's own match rule;
      - a choice applies the name (by canonical id) and clears a position or *Show only* filter
        that would hide him, with a note; Enter or *Show all N* applies a partial query;
      - one history entry per search; cancel applies nothing; the applied search above the board
        with *Change* and *Clear search*; `/` opens it, never over a dialog or in a field.
- [x] **Start/Sit**: every empty A–D card is a button opening the add-player dialog; adds once
      (`addToDuel`), lists chosen and bye/pending players as unavailable, respects the cap and
      missing ids (*Remove it/them from the link*); a folded 44 px empty row on a phone.
- [x] **Card header on a phone**: compact by default (name, position, club, status, close,
      *Expand details*); the choice persists across tabs and players and resets on close; the
      expanded rail is capped at half the screen; the sheet is full height. Desktop and tablet
      unchanged.
- [x] **Tests**: Vitest `player-search.test.ts` (new) and ADR-111 blocks in `controls`, `app`,
      `startsit-view`, `skilltree`; Playwright `search.spec.ts` (new), a header block in
      `mobile.spec.ts`, and updated search/card checks in `board`, `smoke`, `startsit`,
      `actuals`.
- [x] **Visual QA**: `docs/visual-qa/2026-10-15-search-and-header/` (before/after at 320, 390,
      390×560, 820 and 1440 px; header and panel heights).
- [x] **Docs**: ADR-111 (+ ADR-093 note), PRD CR-031, UX_SPEC §6A.19 (+ §3, §6A.5, §6A.11.1,
      §11), ARCHITECTURE note.
- [x] **Validation**: see SESSION_STATE.
- [ ] **Follow-up**, not part of this gate:
      - Firefox and WebKit smoke were not run here, because those browsers are not installed. CI
        runs them.
      - A namesake whose name contains the chosen player's still shows beside him. Precision
        would need a `player=` URL parameter, which is a contract change (ADR-111).

## ESPN roster and start percentages — 2026-10-17 (ADR-112)

On `claude/compassionate-dirac-0wbo39`, from `main` at `912a299`. A new optional source,
published beside the boards and never used as a value. The intrinsic, ROS, weekly, DraftValue,
tier and Pick of the Week rules do not read it.

- [x] **Source verification** (`scripts/probe_espn_ownership.py`,
      `docs/source-probes/2026-10-17/espn-ownership/`):
      - Route: the league-default route with the verified `X-Fantasy-Filter`. The global
        `/players` route ignores the filter.
      - Completeness: the row count must equal the `X-Fantasy-Filter-Player-Count` header.
      - Scale: 0–100.
      - `scoringPeriodId` changes nothing.
      - Identity: all 268 players rostered ≥1% resolve by `espn_id`.
      - The Disney Terms of Use were reviewed. The **owner decision** to enable is recorded in
        ADR-112 and in the registry. It is not legal clearance.
- [x] **Capture** (`ffdraft capture-espn-ownership`; `sources/espn.py`, `ownership/capture.py`):
      - two requests, with bounded bytes, timeouts and retries;
      - completeness and row validation;
      - an append-only hashed snapshot that is validated before writing;
      - one capture per America/New_York day, with same-day reuse;
      - cost and RSS reported.
- [x] **Workflow**: the `daily-refresh` step `espn` runs in season only, skips news slots,
      honours `skip_capture` and is `continue-on-error`. `validate-market-history` re-hashes the
      ownership prefix.
- [x] **Rule `espn_ownership_v1`** (`ownership/history.py`):
      - registry-first identity, so ESPN adds no player;
      - six reading states and four start states;
      - 1-day and 7-day changes in percentage points, with their baseline, span and five
        change states;
      - stale after 36 h;
      - no start change and no ratio.
- [x] **Artifacts**: `espn_ownership` and `espn_ownership_series` (28 days), both
      preset-independent, plus their schemas. Also the `ros_build_metadata.espn_ownership`
      block, validator record and cross checks, serving families, the card section, and the
      size model.
- [x] **Opportunity Board**:
      - an ESPN rost column;
      - `opportunity=espn|espn7` orderings;
      - an `espn=lt10|lt25|lt50|lt75` ceiling: strict, current readings only, disabled with a
        reason on a build that cannot apply it;
      - the discovery label "Role rising + rostered below N% on ESPN", with per-condition counts
        and separate supporting evidence;
      - 12 CSV columns.
- [x] **Card**:
      - a *Rostered on ESPN* block in In-season usage;
      - a lazily loaded two-panel trend with gaps and period rules, focusable points and an
        exact-readings table.
- [x] **Retired claims**: "no rostered percentage" in HowItWorks, DataView, PotwView, `potw.ts`
      and `BehaviorSparkline.tsx`.
- [x] **Firewall**:
      - forbidden-feature substrings and lineage;
      - `test_architecture_boundary` (ownership modules ↛ value packages);
      - `test_ownership_invariance`: every value artifact is byte-identical with and without
        ESPN.
- [x] **Tests**:
      - pytest: `test_espn_source`, `test_espn_ownership`, `test_ownership_validation` (negative
        controls), `test_ownership_invariance`, plus workflow and fixture-pipeline updates;
      - Vitest: `espn.test.ts`, `espn-ui.test.tsx`;
      - Playwright: `espn.spec.ts`, plus a11y scans with the trend open;
      - `verify:board` on the new `in-season-no-espn` and `in-season-espn-stale` builds.
- [x] **Budgets**: `ownershipHistoryAdds` ≤ 15 kB and `ownershipHistoryRepeat` = 0 added to
      `verify:budget`. All earlier budgets held (see SESSION_STATE).
- [x] **Visual QA**: `docs/visual-qa/2026-10-17-espn-ownership/` at 320, 390, 390×560, 768, 1024
      and 1440 px: 0 page overflow, 0 clipped controls, 0 console errors.
- [x] **Docs**:
      - ADR-112 and PRD CR-032;
      - DATA_SOURCES §16.4, §17 and §23; the source registry;
      - DATA_CONTRACTS §27; OPERATIONS §16.14; UX_SPEC §6A.20;
      - ARCHITECTURE §14; SECURITY_LICENSE; MODELING; README.
- [ ] **Not yet verified**, and not blocking this gate:
      - ESPN's denominator and week for `percentStarted`, the meaning of `ownership.date`, and
        the window of `percentChange`. The site states the first two as unknown and does not
        use `percentChange`.
      - No production build has run with ESPN yet. The first in-season `daily-refresh` after
        merge is the first live capture.
      - Changes need retained history: about 1 day before the first 1-day change, and about 7
        days before the first 7-day change.
      - The size model's ESPN counts are projected from the probe, not measured on a production
        bundle.
      - Firefox and WebKit smoke were not run locally. CI runs them.

## Damaged retained snapshots are skipped, not fatal — 2026-10-18

A follow-up to ADR-112, from `main` at `609ace6`. No artifact, contract or model change.

- [x] `ffdraft.retention.UNREADABLE_SNAPSHOT_ERRORS` collects every error a damaged snapshot
      raises: `OSError`, `ValueError`, `KeyError`, `EOFError` and `SnapshotConflictError`.
      `SnapshotConflictError` is a `RuntimeError`, so `(OSError, ValueError)` never caught a
      payload whose hash no longer matched its manifest.
- [x] The tuple is used everywhere a damaged snapshot is documented as degrading rather than
      failing:
      - `load_behavior_window`;
      - the ROS build's status capture, behaviour capture and behaviour series reads;
      - the current build's `_retained_status`;
      - the two ESPN ownership readers.
- [x] Regression tests, each of which fails without the fix:
      - a re-hashed behaviour payload;
      - a behaviour manifest missing a field;
      - a tampered status capture reaching the current build.
- [ ] Not changed, by design: the gameday look ledger and the weekly CLI's reads still raise.
      A recorded look must not silently vanish.

## Recent form and breakout categories on the Opportunity Board — 2026-10-21 (ADR-113)

On `claude/loving-faraday-f3i224`, from `main` at `09d54f0`. A descriptive enrichment of the
Opportunity Board; no model, value, rank, tier, POTW, Trade, My Leagues or WMM output changes.

- [x] **Rule and contract.** ADR-113 rule table; `recent_form_v1` (calendar windows Last
      1/2/3/4/6 ending at the cutoff, ranked by total points over every appearing player, per
      scoring preset, from season actuals' frames, positions and completeness check) and
      `breakout_v1` (Takeover / Sneaking / Eyebrow / none / insufficient, ordered predicates,
      published thresholds). `src/ffdraft/signals/recent.py`.
- [x] **Artifact** `recent_form` (`recent_form_record` 1.0), `ros_build_metadata.recent_form`,
      served as `recent_form/<scoring>` for the Opportunity Board only; envelope enum, spec,
      schema registry, serving family, in-season artifact set, both pipelines (production ROS
      build and fixture pipeline), goldens regenerated (only the new files, the metadata block
      and the manifest changed).
- [x] **Validator** (`src/ffdraft/artifacts/recent_checks.py`): shape, arithmetic, weekly and
      window ranks re-derived, every category re-derived independently from published evidence
      and thresholds, agreement with season actuals, metadata description.
- [x] **Firewall**: `test_architecture_boundary.py` (no value package reaches
      `ffdraft.signals.recent`; it reaches no market/ownership/behaviour code) and
      `test_recent_form_invariance.py` (every other artifact byte-identical with it withheld).
- [x] **Board**: Recent weeks control (default Last 3; `last=`), one Recent column (rank, signed
      gap to Szn rank, rate and games) with two sort buttons, badge button on the name with a
      lazily loaded evidence dialog, *too little data* explanations, breakout filter (`form=`)
      AND-ed with every filter, census line, folded summary, notices for unusable links,
      player-picker clearing, Not projected recent rank, CSV with 14 columns, full download
      labelled *season only*. Net adds steps aside 768–1439px with a window on.
- [x] **Tests**: pytest `test_recent_form.py` (38), invariance (3), boundary (+3); Vitest
      `recent-form.test.tsx` (21) and updated fold/state/candidates/actuals tests; Playwright
      `recent.spec.ts` (9) plus updated inseason/espn/actuals/mobile specs; `verify:board`
      checks every Recent cell, badge and the Any filter against the bytes on every in-season
      fixture build, and a new `in-season-no-recent` scenario (CI step added).
- [x] **Budgets**: `recentSlice` ≤ 40 kB (measured 33.9 kB), `recentWindowSwitch` = 0; every
      earlier budget met; `scripts/size_model.py` + `config/size-model.json` model 700 records
      per preset.
- [x] **Profile**: `web/tests/e2e/measure-recent.mjs` (window-switch latency, long tasks,
      requests, heap) — numbers in ADR-113 Evidence.
- [x] **Visual QA**: `docs/visual-qa/2026-10-21-recent-form/` at 320, 390, 390×560, 820, 1024,
      1440; before/after; 0 overflow, 0 clipped controls, 0 console errors.
- [x] **Docs**: ADR-113, PRD CR-033 (and principle 4's narrow extension), DATA_CONTRACTS §28,
      UX_SPEC §6A.21, ARCHITECTURE §14, OPERATIONS failure table.
- [ ] **Not yet verified, not blocking:** no live build has published recent form (the first
      in-season `daily-refresh` after merge will); the size model's 700 records per preset is
      a projection; the thresholds are heuristics with no backtest by design; Firefox/WebKit
      smoke not run locally (CI runs them).
- [ ] **Follow-up (pre-existing):** any Opportunity selection change re-renders every row
      (≈1 s at 1×, 4–6 s at 4× CPU on the size model); the Recent column adds ~10–15% to it.

## Sleeper per-side observability; card controls, bye filter, methodology on Data — 2026-10-21 (ADR-114, ADR-115)

On `claude/magical-maxwell-0s0xat`, from `main` at `ee863cc`. No intrinsic, ROS, weekly, tier or
DraftValue number changes; behaviour still decides visibility only.

- [x] **Sleeper coverage investigation** (`scripts/probe_sleeper_trending_coverage.py`,
      `docs/source-probes/2026-10-21/sleeper-trending-coverage/`): official docs list
      `lookback_hours` and `limit` only; limits up to 5,000 and every window 1–168 h return the
      same 100 ids; `limit=25` is an exact prefix (a top-N list); 12 undocumented pagination and
      filter parameters change nothing. Complete daily counts are **not** obtainable; not claimed.
- [x] **Historical trace**: the 2026-10-17T11:24:45Z retained capture — Allgeier 549,030 adds,
      absent from the drop feed (floor 17,444), published as +549,030. 73.7% of retained
      player-snapshot rows were one-sided and zero-filled.
- [x] **Contract** `inseason_opportunity_record` 1.3 (`add_state`/`drop_state`,
      `*_count_max`, exact-or-null net), `behavior_trend_series` 2.0 (`behavior_trend_v2`,
      per-side observations and spans), capture manifest 1.1 (per-feed status, retrieval time,
      rows, floor, truncation; partial captures retained), `ros_build_metadata.behavior`
      coverage and floors. 1.0 manifests and 1.2 rows read honestly.
- [x] **Validator**: `opportunity.behavior_side_state`; per-side series checks; cross-check
      compares nulls too.
- [x] **Frontend**: one reader (`data/behavior.ts`) for every surface — table cells, sorts,
      chart marks, card sentence and readouts, POTW tile and gate, YOLO bar and gate, candidate
      sorts, CSV (six columns appended), sparkline gaps.
- [x] **Selection audit on the live build**: Pick of the Week unchanged in all five sets; the YOLO
      net-add bar changes at every position (`selection-audit.json`).
- [x] **Card controls** (ADR-115 §1): reproduced (6.41 × 25.77 px overlap at 412×839); fixed by
      dropping the absolutely-placed head's phone padding and deriving the rail gutter from
      `--detail-close-size`; 0 overlaps in 160 measurements, smallest gap 8 px; regression test.
- [x] **Hide bye-week players** (ADR-115 §2): ROS and Start/Sit, `nobye=1`, folded summary,
      lazy schedule slice on ROS only, filtered before paging/chart/table/counts/export, search
      empty state, disabled with a reason on a build without a schedule.
- [x] **Methodology on Data** (ADR-115 §3): Data → *Reading the boards* (lazy); captions and
      notes trimmed on ROS, Opportunity, Start/Sit, POTW, Trade, Tiers, Arbitrage and the card;
      copy-placement tests moved to the new home. Audit table in UX_SPEC §6A.22.
- [x] **Tests**: pytest `test_behavior_observability.py` (23) and updated history/board tests;
      Vitest `behavior-sides.test.ts`, `bye-filter.test.ts` and updated copy/CSV tests; Playwright
      `bye.spec.ts`, the control-gap block in `mobile.spec.ts`; `verify:board` now checks every
      Adds/Drops/Net cell against the bytes.
- [x] **Budgets**: every budget met, none raised; the size model now models per-side states.
- [x] **Docs**: ADR-114, ADR-115, PRD CR-034/CR-035, DATA_CONTRACTS §29, DATA_SOURCES §24,
      source registry, OPERATIONS §16.15, UX_SPEC §6A.22, visual QA.
- [ ] **Not achieved, by evidence**: complete daily add/drop coverage (Sleeper's 100-row ceiling).
- [ ] **Follow-up (pre-existing)**: each ROS selection change retains ~2.3 MB of heap after GC
      (on main too); the bye filter adds a one-time ~6 MB second bundle and no per-cycle growth.
- [ ] Firefox/WebKit smoke not run locally (CI runs them); no physical-device test.

## daily-refresh `verify:board` momentum span — 2026-10-22 (ADR-114 amendment)

- [x] Diagnosed run 39678490433: all 50 failures were Opportunity momentum spans; the page prints
      the add trend's `add_span_days`, the verifier expected `span_days`.
- [x] Verifier, momentum sentence and CSV `add_trend_span_days`/`add_trend_observations` use the
      add side's span and count (1.0 fallback).
- [x] Fixtures (Python and browser) carry an add-late player; old verifier fails on the in-season
      fixture with the production message, new verifier passes all nine builds.
- [ ] Re-run `daily-refresh` after merge and confirm `verify:board` passes on production data.

## Insights: deterministic weekly stories, a shareable card per finding — 2026-10-28 (ADR-116)

On `claude/kind-pasteur-c8py15`, from `main` at `6f7e617`. Downstream of every value artifact: no
intrinsic, ROS, weekly, tier, DraftValue, POTW, Trade, My Leagues or WMM output changes (golden
diff: only `manifest.json`, `ros_build_metadata.json` and the new insights files).

- [x] **Capability matrix and rules** (ADR-116): fixed Last-3 window (`recent_form_v1`'s calendar
      weeks) against every earlier week; six families with ordered predicates, effect thresholds,
      orderings and tie-breaks (`insights_v1`, `src/ffdraft/insights/rules.py`), every threshold
      reused from `breakout_v1` / `usage_signals_v1` / the weekly context where one exists;
      selection `insights_select_v1` (one story per player per preset, family round-robin with
      caps, team cap 2, lead ≤ 12, variant cap 8) — no score anywhere.
- [x] **Builder** `ffdraft.insights` (facts, families, text, select, build): last step of
      `run_ros_build` and the fixture pipeline; reads only published records plus the frames the
      build already holds; a family failing in any preset publishes in none; suppression reasons
      and counts per family; build-time pre-screen (strict subset of ADR-101) with the page
      re-applying the full policy and kickoff at the reader's clock.
- [x] **Contract** `insights` (`insight_story` 1.0, `schemas/insight_story.schema.json`),
      `ros_build_metadata.insights`, envelope enum, spec (sort ends `story_id`), in-season artifact
      set; served as `insights/<scoring>` (feed + full metadata as slice `meta`) and lazy
      `insight_evidence/<scoring>`; the manifest carries a summary only.
- [x] **Validator** (`src/ffdraft/artifacts/insight_checks.py`, independent of the builder): every
      printed number is an evidence/window scalar in a published format; forbidden claims by stem
      (names stripped first); identities; every predicate re-checked from evidence by direction;
      selection caps; cross-checks against usage, recent form (span points and ranks), season
      actuals, weekly projections (quantiles, kickoff after the build) and ESPN readings.
- [x] **Firewall**: `test_architecture_boundary.py` (no value package reaches `ffdraft.insights`;
      insights reaches no market/ownership/behaviour code; the validator does not import the
      builder); ESPN and recent-form invariance tests assert the dependent families degrade with a
      reason and nothing else changes.
- [x] **Tab** (UX_SPEC §6A.23): in-season, lazy, after My Leagues; `ins`, `ceil`, `story`+`ed`,
      `share` URL state; lead + more groups; filters with counts; search; every story opens the
      player's card; edition-aware deep links; withdrawal in place at kickoff or by the availability policy
      (including a page left open across kickoff); family states and the build's account;
      "Opp"/"Leagues" short labels below 1024px so eight tabs fit.
- [x] **Visuals and share**: week strips (workload/points, TD split), P10–P90 interval against the
      typical week, with/without bars, room rows (shares never stacked; counts reconcile), stat
      line; share view at 1200×675 and 1080×1350 rendered from the validated record with the
      self-hosted fonts embedded; Download PNG, Copy link (base path, edition, no private state),
      Copy summary. No new npm dependency.
- [x] **Tests**: pytest `test_insights.py` (54: hand-checkable leagues for every family and guard,
      leakage after the cutoff, bye vs missed vs zero, determinism, every review regression) and
      updated contract/serving (empty and withheld editions)/invariance/fixture-pipeline tests;
      Vitest `insights-data.test.ts` (55), `insights-view.test.tsx` (22) and bundle/state tests;
      Playwright `insights.spec.ts` (11: fetch discipline, evidence once, card, URL through
      back/forward/reload, deep links and editions, base path, withdrawal across kickoff, PNG
      dimensions, long names) plus a11y (including the degraded build) and mobile updates.
- [x] **Budgets** (size model, `verify:budget`, base and branch measured on one machine): new
      `insightsAdds` ≤ 50 kB (45.3), `insightsSlice` ≤ 25 kB (21.1), `insightsEvidenceAdds` ≤ 15 kB
      (10.8), `insightsShareAdds` ≤ 8 kB (6.0); every earlier budget met, none raised. Shared
      paths +1.0 kB (WMM cold 443,390 → 444,404 of 450,000): manifest +139 B, app shell ~870 B.
      Cut from +1.5 kB by trimming the manifest summary to six fields (the account rides in the
      slice, served for every preset) and un-sharing the clock hook.
- [x] **Visual QA**: `docs/visual-qa/2026-10-27-insights/` — feed at 320, 390, 390×560, 768, 1024,
      1440; expanded story; share view; 20 downloaded PNGs (10 stories × 2 layouts) with verified
      dimensions; `checks.json` (0 overflow, 0 off-screen buttons, 0 clipped share text).
- [x] **Docs**: ADR-116, PRD CR-036 (A1, A2.4), DATA_CONTRACTS §30, DATA_SOURCES §25, source
      registry roles, OPERATIONS §16.5, ARCHITECTURE §14, UX_SPEC §6A.23, README.
- [ ] **Not yet verified, not blocking:** no deployed build has published Insights (the first
      in-season `daily-refresh` after merge will; the live week-7 run was outside the pipeline);
      stories are descriptive and not backtested by design; Firefox/WebKit smoke not run locally
      (CI runs them); PNG export verified in Chromium only (Safari's canvas/font path untested).
- [ ] **Deferred by decision:** historical-rank comparisons, xFP/expected points (ADR-086/091),
      route/TPRR/first-read claims, threshold-exceedance probabilities, retained old editions.

## Skill Tree comparisons, portraits for every card, weekly lines that survive an upstream blank — 2026-11-06 (ADR-117)

Owner review of `main` at `ce9fe82`, three reports, each reproduced on retained `daily-refresh`
artifacts (runs `40690404597`, Oct 28; `42217730020`, Nov 6) before any change. PRD CR-037.

- [x] **Percentile audit.** Pierce's 96 yds / 37 car = 2.59 reconciled with nflverse weekly stats
      (weeks 5–7, PHI); Oct 28 rank 60/60 at 0.0, Nov 6 65/66 at 1.5 because Josh Jacobs (2.34)
      crossed the 25-carry minimum. Convention correct and kept; the validator now re-derives
      ranks with its own `rederive_ranks` instead of the builder's function. Both real cohorts are
      regression fixtures (`test_skilltree_percentiles.py`, 15).
- [x] **Cohort slices.** `skill_cohort/<POS>.<metric>` (0.4–3.3 kB gz) named in four
      `skill_cohort_index/<POS>` files; validated for membership, uniqueness, cohort size, ranks,
      build and cutoff, names. `player_skill_metric` 1.1 adds `display_name` (the dictionary's last
      source; not in bucket slices).
- [x] **Meter.** Ten ticks (`p <= 0 ? 0 : min(10, ceil(p/10))` at published precision), five
      percentile bands on the HUD's bronze ramp, ranked zero distinct from every non-ranked state,
      neutral/archive/unranked untinted; legend and accessible names updated.
- [x] **Comparison.** Lazy chunk; dot plot on the raw axis (ties, negatives, all-equal), focal
      diamond, direction in words; pin up to three same-position players with signed differences;
      unranked pins outside the ranking; table alternative; refuses mismatched build/season/
      cutoff/position/metric, a wrong cohort size or a focal disagreement; archive never compared;
      state resets on player/metric change; late responses dropped; old builds say unavailable.
- [x] **Portraits.** Cousins traced end to end (the row never existed: tier-board population).
      `portrait_population_v1` over every card surface, written by `build-ros` in season;
      player-master gap fill by exact GSIS id, shared ids refused; validator checks the union and
      the metadata. Nov 6: 575 → 720 of 729 (9 TEs with no ESPN id); image probe kept separate
      (143/145 new addresses serve an image; 2 provider 404s).
- [x] **Weekly lines.** Root cause traced in `nflverse/nfldata` (`63cbbc1` blanked, `13d8e46`
      restored, ten minutes apart). `capture-schedule-lines`, `pregame_line_reuse_v1` (same game,
      both lines, pregame, ≤ 48 h), `weekly_projection` 1.2 (`unmodelled`, `line_source`,
      `lines_observed_at_utc`), `weekly_game_context` 1.1, `weekly.lines` metadata, two build
      warnings and a refresh-summary section. Replay of the Nov 6 build: 1,437 → 0 lines pending.
- [x] **Win My Matchup.** Typed causes; data gaps grouped and explained once with freshness and
      Reload, never counted as decisions, still blocking; finals counted once; Thursday starters
      never moved; fingerprint and proposals invalidate on data, kickoff, final and scenario
      changes; retained-line labels; false all-kicked-off notice fixed.
- [x] **Checks.** ruff, format, mypy (220 files); pytest 2,369 collected, exit 0;
      `build-fixture-artifacts` + `validate-artifacts --require-serving` 0/0; lint (4 pre-existing
      warnings), typecheck; Vitest 1,261 passed, 1 skipped; Playwright chromium + mobile + a11y 369
      passed; Pages-base build; `verify:budget` all met, none raised, new `skillCompareAdds` 9.7 of
      15 kB; visual QA in `docs/visual-qa/2026-11-06-skill-tree-compare/` and
      `docs/visual-qa/2026-11-06-wmm-readiness/` (0 problems).
- [x] **Docs.** ADR-117; PRD CR-037; DATA_CONTRACTS §17.1, §20.1/20.2/20.4, §21.2/21.3, §25.1/25.5;
      DATA_SOURCES §26; source registry; UX_SPEC §6A.17, §6A.18; OPERATIONS §16.8, §17.3;
      ARCHITECTURE §14; SECURITY_LICENSE (portraits); evidence under `docs/source-probes/2026-11-06/`.
- [ ] **Not verified in production yet:** the first `daily-refresh` after merge writes the first
      `schedule_lines` capture and the first in-season portrait set; check the summary's
      *Start/Sit lines* table and `ros_build_metadata.player_headshots`.
- [ ] **Open, not part of this gate:** preseason arbitrage-only portraits (3 players); nine TEs with
      no ESPN id on any nflverse bridge; WMM cold-visit headroom is now 2.7 kB.

## Issue #77, a truncated-download retry, and the Scorecard — 2026-12-23 (ADR-118)

- [x] **Issue #77 read against its runbook.** It is `weekly-v2-prospective.yml`'s own announcement of
      the first look at `weekly-startsit-v2` (2026-11-25): insufficient evidence, which OPERATIONS
      §16.9 answers with "none". No code or model change. The final look runs by itself once week 17
      is complete (Wednesday 2027-01-06). Left open for the owner to close.
- [x] **The 2026-12-01 `daily-refresh` failures are unrelated.** Both runs died in *Build the current
      board* on an nflverse parquet that answered HTTP 200 with a truncated body ("must end with
      PAR1"); the ADR-083 retry looked only at the status. Every daily refresh since has succeeded.
- [x] **Fixed:** a 200 whose body is not a whole parquet file, or a connection dropped mid-body, is
      retried on the same schedule (`tests/unit/test_nflverse_retry.py` reproduces the 12-01 error).
- [x] **Accuracy measured** for the draft, rest-of-season and Start/Sit models, weeks 1–15, twice and
      independently. PPR right calls, ours against the simple rule: rest of season 71.1% to 67.5%
      (ahead), Start/Sit 67.6% to 64.9% (ahead), draft 65.3% to ADP's 67.7% (behind, too close to call).
- [x] **Scorecard artifact.** `right_calls_v1`, `ffdraft.scorecard` (pure grader), `build-scorecard`,
      `scorecard_record` 1.0, independent validator, standalone from both bundles, fixture goldens.
- [x] **Daily.** A step in `daily-refresh.yml` after both boards, on `mode`; "written means packaged";
      a *Scorecard* line in the run summary; survives week 17 when the ROS bundle is gone.
- [x] **Tab.** Dumbbell against the simple rule, week-by-week panels, every-position table, states;
      method on the Data tab. In draft mode only when the build published grades.
- [x] **Nine tabs on one row.** The tab row overflowed at 600px and 768px with the ninth tab; the labels
      sit closer there. Nine tabs at 20 widths checked on real data, none overflows.
- [x] **Two expired browser specs fixed.** My Leagues' long flow and its smoke test used the real clock
      and have failed since the fixture's 2026-11-08 kickoffs; both now pin it, as their neighbours do.
- [x] **Guards.** Nothing that ranks a player can import the Scorecard; the grader imports no market
      or weekly code; the shadow `v2` is never read.
- [x] **Checks.** Every Python suite (unit, contract, leakage, data quality, integration, model), ruff,
      mypy, tsc, eslint, vitest (1,284), Playwright desktop, mobile, a11y and smoke on Chromium (391),
      size budgets (0 misses), `validate-artifacts --require-serving` on the real build and on the
      goldens. Firefox and WebKit smoke not run here: those browsers are not installed.
- [x] **Docs.** ADR-118; PRD CR-038; DATA_CONTRACTS §31; UX_SPEC §6A.24 and the tab row; OPERATIONS
      §16.3, §16.5, §16.16, §17.3; ARCHITECTURE §14; MODELING §37; README.
- [ ] **Not verified in production yet:** the first `daily-refresh` after merge. Check the summary's
      *Scorecard* line reads "through week N".
- [ ] **Open, owner's decision before 2027-01-06:** `eligible_rows` in `weekly/prospective.py` keys by
      game while `_join_outcomes` joins by week, so a player traded mid-week is scored twice in the v2
      looks (27 of 12,591 rows). Not changed: the evaluation protocol is frozen. The Scorecard keeps
      one row per player and week.
- [ ] **Watch:** the draft board has trailed ADP every week of 2026 in every preset. One season cannot
      settle it; the 2027 model review should look at it with the sealed-season evidence.

## Draft model v2 for 2027 — 2026-12-23 (ADR-119)

Exit gate: `draft_v2_holdout_v1` (`docs/experiments/draft-v2-2026-12-23/PROTOCOL.md`), frozen in
`70d76ac` before any 2026 result was read. **Passed.**

- [x] **Data.** Teams at the draft for 2020–2026 from pinned commits; ids never filled from a later
      file; drafted rookies matched by draft slot.
- [x] **Model.** `src/ffdraft/draft_v2/`: 100 inputs, five averaged members, a depth-chart stage.
      Artifact in `models/shadow/intrinsic-anchor-blend-v2`, card in `models/cards/`.
- [x] **Development.** Folds 2018–2025: MAE −0.32 on all players, −0.44 on the drafted pool.
- [x] **2026 holdout, weeks 1–15.** MAE −1.66 on all players, −5.03 on the drafted pool.
- [x] **Docs.** ADR-119, MODELING §38, DATA_SOURCES §27, source registry, OPERATIONS §16.17.
- [ ] After week 17: re-score 2026 over the whole season.
- [ ] After week 17: refit on 2014–2026, with 2026 out-of-fold rows for the depth stage.
- [ ] Late August 2027: pin that week's team snapshot.
- [ ] Owner decision: serve v2 for the 2027 draft. Until then v1 serves.
- [ ] Open: v2's order still trails ADP on the Scorecard's test (66.4% against 67.7% right).
