# Data Contracts and Canonical Entities

## 1. Contract philosophy

Dataframe columns are APIs. They must be versioned, validated, and documented.

The project has three layers of contracts:

1. **Source-normalized contracts** — adapter-specific outputs.
2. **Canonical/model contracts** — internal typed entities and feature matrices.
3. **Public artifact contracts** — stable browser/export schemas in `schemas/`.

Breaking changes require a schema version bump and migration/update across producers, consumers, fixtures, and docs.

## 2. Canonical player identity

### 2.1 Keys

Preferred primary key:

- `player_id` = canonical internal string, normally `gsis:<gsis_id>` when GSIS exists.

Store crosswalks separately:

- `gsis_id`
- `sleeper_id`
- `mfl_id`
- `espn_id`
- `pfr_id`
- other IDs supplied by nflverse/ffverse

For players lacking GSIS (e.g. certain prospects), create a deterministic provisional internal ID with namespace, never a bare normalized name.

### 2.2 Name fields

- `display_name`
- `first_name`
- `last_name`
- normalized name may be used for resolver candidates only

A normalized-name match is not authoritative without additional disambiguation such as team, position, birth year, college, or known ID map.

### 2.3 Resolver outputs

Every external record gets one status:

- `resolved_exact_id`
- `resolved_crosswalk`
- `resolved_reviewed_alias`
- `ambiguous`
- `unresolved`

Production model/artifact eligibility excludes ambiguous/unresolved records unless a documented non-player entity contract applies.

> **Phase-1 implementation (ADR-019).** `ffdraft.identity` emits a `ResolutionOutcome` per external record carrying the status above plus a machine-readable `reason`, the bridges that agreed or disagreed, name candidates as diagnostics, and quality flags. Three details are load-bearing:
>
> - a non-resolved outcome **cannot** carry a `player_id` — the type rejects it, so a caller can never use a value the resolver refused to stand behind;
> - `resolved_reviewed_alias` comes only from `config/identity-aliases.yaml`, a human-reviewed file. An alias never overrides an id bridge: if the bridges resolve to a different player the record fails closed as `ambiguous` (`alias_conflicts_with_bridge`), so a stale entry cannot outvote live data. Both the production capture (`ffdraft.market.capture.build_snapshot`) and the fixture pipeline load that file by default; between Phase 1 and 2026-08-26 the capture did not, which meant the escape hatch existed everywhere except where snapshots are actually taken (ADR-054). An alias can only target a player the registry already knows — the registry is built from the current roster, so an unrostered player cannot be aliased into existence and fails `alias_target_unknown`;
> - team units (MFL `Def`/`TM*`) are classified as the documented non-player entity contract and reported separately from identity failures, rather than depressing the coverage metric.

## 3. Draft-time anchor

Every historical player-season row has:

- `season`
- `anchor_at_utc`
- `feature_cutoff_rule_version`

Recommended anchor: a consistent date relative to Week 1, such as the Tuesday immediately before the opening game week, matching common final-draft timing. The exact rule must be applied historically without using future knowledge.

Current production inference uses the build timestamp/as-of date and current allowed data.

> **Phase-2 implementation (ADR-021).** The rule is fixed at `draft_anchor_v1_tuesday_eod_pre_week1`: **23:59:59 America/New_York on the Tuesday immediately preceding the earliest Week-1 regular-season kickoff**, persisted as UTC. `ffdraft.anchors` derives it from `load_schedules` — the Week-1 date is published in May, so reading it is preseason context, not an outcome — and refuses to construct an anchor that does not strictly precede the first kickoff. Measured over 2014-2025 the lead time is 1.85 days in every season. The version string travels on every feature row, and changing the rule requires a new version plus a new ADR; in particular it may not be tuned after seeing model performance.

### 3.1 Preseason eligibility (ADR-022)

The row list is itself a leakage surface. A `(season, player_id)` row exists only when pre-anchor evidence says the player was in the league, and the row records which evidence applied in `eligibility_basis`:

| Basis | Evidence | Available |
|---|---|---|
| `prior_season_roster` | on an NFL roster in season Y-1 | every season |
| `draft_class` | selected in the season-Y NFL draft | every season |
| `depth_snapshot_pre_anchor` | on a timestamped depth chart with `observed_at <= anchor` | 2025 onward only (ADR-015) |

`load_rosters(Y)` and `load_rosters_weekly(Y)` week 1 are **not** used. A week-1 roster carries no observation timestamp, so nothing establishes it was settled by the anchor, and letting eventual participation choose the training rows is survivorship bias. Each season also records `universe_era` (`lagged_only` or `snapshot_2025_plus`) so the boundary is filterable rather than hidden.

## 4. Historical feature entity

Logical key:

`(season, player_id, scoring_preset)` if scoring-dependent features are materialized; otherwise `(season, player_id)` with labels generated downstream.

> **Phase-2 implementation (ADR-023).** Three normalized grains rather than one wide table:
>
> | Table | Grain | Contract |
> |---|---|---|
> | `features.parquet` | `(season, player_id)` — scoring-independent | `historical_features` 1.0 |
> | `labels_fantasy.parquet` | `(season, player_id, scoring_preset)` | `historical_fantasy_labels` 1.0 |
> | `labels_vorp.parquet` | `(season, player_id, scoring_preset, league_preset_id)` | `historical_vorp_labels` 1.0 |
>
> Football features do not depend on scoring, and realized replacement value depends on roster construction as well as scoring, so one wide table would repeat every feature nine times to carry two columns that vary. The feature table's columns are generated from `ffdraft.features.dictionary`, published as `docs/FEATURE_DICTIONARY.md`, and a test asserts the two agree. The prior-production columns (`prev1_fantasy_points_std` / `_ppr`) are the deliberate exception to scoring independence: half-PPR is exactly their mean, so two columns serve all three presets.

Core descriptive fields:

```text
season
anchor_at_utc
player_id
display_name
position
team
age_at_anchor
experience_years
rookie_flag
```

Feature families should use explicit prefixes, for example:

```text
prev1_fantasy_ppg
prev2_fantasy_ppg
prev1_targets_pg
prev1_carries_pg
prev1_xfp_pg
prev1_snap_share
career_games
career_points_pg
age_position_z
team_change_flag
depth_rank_at_anchor
draft_round
draft_pick
combine_speed_score
prior_games_missed
```

Do not use cryptic numbered features in model cards.

> **Phase-2 implementation.** The built column set is `docs/FEATURE_DICTIONARY.md`, generated from `ffdraft.features.dictionary` with a test asserting the two agree. The names above are the sketch; the dictionary is the contract.
>
> **Phase-3 model-input view.** A second, narrower contract sits on top of it: `intrinsic_core_v1` in `ffdraft.modeling.features`, the versioned and hashed set of columns a Phase-3 model may consume. It is a strict subset of the Phase-2 model inputs — 78 of 85 — and both its hash and its full included/excluded lists appear in every experiment report and will appear in every promoted model artifact. Two columns named in the sketch above, `team_change_flag` and `depth_rank_at_anchor`, are deliberately **not** in it: they exist only in the 2025 snapshot era, which is the sealed final holdout, so no development fold can validate them (ADR-025, ADR-026). They remain in the dataset as context.

## 5. Label entity

For each scoring preset:

```text
actual_fantasy_points
actual_games_played
actual_points_per_game
actual_vorp
actual_positional_rank
actual_overall_vorp_rank
```

Define fantasy scoring in one module with tests. Do not duplicate scoring formulas across notebooks/model code.

### Fantasy-season horizon

Use a documented fantasy-relevant horizon consistently. Recommended:

- modern 18-week NFL seasons: Weeks 1–17, excluding Week 18;
- older 17-week seasons: Weeks 1–16, excluding final NFL week;

This approximates common fantasy championship timing and prevents historical target drift. If a different horizon materially improves validity, document it as an ADR before changing.

> **Phase-2 implementation.** `ffdraft.scoring` owns the arithmetic and the horizon, and labels are aggregated from **weekly** rows because season-level upstream totals already include the excluded final week. Two consequences are worth stating:
>
> - **nflverse `fantasy_points` is a sanity comparison, never the label.** It covers the full regular season *and* awards six points for return touchdowns, which `config/league-defaults.yaml` does not define. `reconcile_with_upstream` proves the gap is exactly return touchdowns rather than reporting a vague mismatch — across 2014, 2020 and 2024 the residual after accounting for them is zero on every row.
> - **Lagged production features use the same horizon as the label**, so a prior-production baseline compares like with like.

## 6. Current projection contract

Internal projection record should contain:

```text
build_id
model_version
season
as_of_utc
player_id
display_name
team
position
scoring_preset
expected_points
p10_points
p25_points
p50_points
p75_points
p90_points
uncertainty_points
optional expected_games / game quantiles
quality_flags[]
```

Quantiles must be monotonic. Violations are critical.

> **Phase-4 implementation.** `projections.json`/`.csv` carry exactly this record, one row per
> player and scoring preset, with `expected_points` computed from the Monte Carlo draws rather
> than from the quantiles and `uncertainty_points` = `p75_points - p25_points`. Monotonicity is
> guaranteed upstream: the promoted architecture's quantiles are empirical quantiles of one
> sample, and the isotonic projection is applied regardless as a safety net.

## 7. Simulated league value contract

For each supported league preset:

```text
league_preset_id
player_id
expected_vorp
p10_vorp
p25_vorp
p50_vorp
p75_vorp
p90_vorp
fair_rank
position_rank
replacement_baseline_summary
```

`fair_rank` is 1-based, deterministic, and unique after documented tie-breaking.

Suggested tie order:

1. higher expected/median VORP
2. higher P50 points
3. lower uncertainty only if still tied
4. stable `player_id` lexical order

> **Phase-4 implementation.** `ffdraft.simulation.vorp.fair_ranking` implements exactly that
> order, and which statistic occupies step 1 is the frozen decision in ADR-034 rather than a
> per-call choice. `uncertainty` is the interquartile range of simulated VORP. A player whose
> position had no replacement baseline in any draw sorts last and is withheld from the
> published board with a counted quality check, because a null VORP is a statement about the
> league's depth rather than about the player.

## 8. Tier artifact

See `schemas/tier_record.schema.json`.

Required semantic rules beyond JSON Schema:

- `fair_rank >= 1`
- one record per `(build_id, league_preset_id, scoring_preset, player_id)`
- tier index starts at 0 or 1 consistently; public field should expose label and ordinal
- fair ranks strictly unique within preset
- tier ordinals nondecreasing with fair rank
- all members of a tier occupy a contiguous fair-rank interval
- quantiles monotonic
- VORP values finite

> **Phase-4 implementation.** The production build publishes the top 300 fair ranks per
> `(league preset, scoring preset)`, which covers every pick of the deepest launch preset
> (14 teams x 13 roster slots = 182) with headroom while keeping segmentation on the part of
> the board a drafter reads. Tier ordinals are contiguous by construction - the segmentation
> assigns them along the fair-rank-ordered board - so the validator's contiguity rule is a
> check on the serializer rather than on the algorithm. `tier_label` comes from
> `ffdraft.tiers.labels` and is presentation only.

## 9. Market snapshot contract

See `schemas/market_snapshot.schema.json`.

Core fields:

```text
source_id
snapshot_at_utc
source_as_of_utc
season
league_size
scoring_preset
player_id
market_adp
market_rank
sample_size
adp_sd or adp_low/adp_high when available
source_format_detail
quality_flags[]
```

ADP semantics must be standardized: lower pick = more expensive/earlier.

Never combine sources into one synthetic ADP without preserving components and method version.

### 9.1 Retained snapshots (Phase 5)

The *public* market snapshot record above and the *retained* history are different things. Retention is append-only on the `market-data` branch under the layout in `docs/ARCHITECTURE.md` 6.2, and its record shape is the normalized market quote (`market_quote` contract **2.0**) plus its identity outcome, not this artifact schema.

Contract 2.0 replaces `scoring_preset`, `league_size` and `cohort_approximate` with `cohort_id`. A quote belongs to a *cohort request*; whether that cohort is an exact match for a published preset is a per-preset verdict the frozen selection rule reaches later (ADR-039). Making a row claim a preset it did not describe was the failure ADR-012 was written to prevent.

Unresolved and team-unit rows are retained too, with a null `player_id` and their refusal reason. A snapshot is evidence; dropping the rows that did not join would hide the coverage question a later session needs to answer.

## 10. Arbitrage artifact

See `schemas/arbitrage_record.schema.json`.

Core fields:

```text
build_id
league_preset_id
player_id
display_name
position
team
fair_rank
market_adp
market_rank
rank_gap
arbitrage_mode: baseline|ml
arbitrage_score
expected_surplus_vorp|null
p_positive_surplus|null
market_trend|null
confidence
quality_flags[]
```

`rank_gap` convention:

`market_adp - fair_rank`

Positive = model thinks the player is worth taking earlier than the market typically takes him (potential bargain).

### 10.1 Record contract 1.1 (Phase 5)

`arbitrage_record` moves to **1.1**. Record schemas now version independently of the envelope: the envelope's `schema_version` is the bundle version (still 1.0) and `ffdraft.artifacts.RECORD_SCHEMA_VERSIONS` maps each record schema to its own, mirrored in `web/src/data/contracts.ts` and pinned by tests on both sides.

Added fields, all required, all so a row can be judged without a second fetch:

```text
regional_value_gap        ln(market_adp / fair_rank); the A0 draft-region gap (ADR-040)
market_adp_low            minPick; an extreme order statistic, not a standard deviation
market_adp_high           maxPick
market_source_id          which source priced this row
market_cohort_id          which cohort request the price came from
market_cohort_detail      the filters actually sent, plus exact|approximate
market_snapshot_at_utc    when the retained snapshot was taken
```

`market_adp_sd` stays null and the schema now enforces it conditionally: a row whose `market_source_id` is `myfantasyleague_adp` must carry a null, because that source publishes no standard deviation.

`player_status` (1.0) is a new artifact, keyed once per canonical `player_id` and joined in the browser. It is **annotation only**: no field in it participated in producing a projection, a fair rank, a tier or an arbitrage score, and a test proves it by mutating every field and asserting the other artifacts are byte-identical (ADR-043).

`build_metadata` gains three optional blocks — `arbitrage_method_version`, `market` and `player_status` — so a build that produced only the intrinsic board still validates. An arbitrage build **merges** into that file rather than rewriting it, because a rewrite would erase the Phase-4 tier-stability warning (ADR-035).

## 11. Build metadata

See `schemas/build_metadata.schema.json`.

Include:

- `build_id`
- `generated_at_utc`
- `git_sha`
- `season`
- artifact schema versions
- production intrinsic model version
- production arbitrage mode/version
- supported presets
- source status array
- quality-gate summary
- warnings
- methodology version

Frontend freshness UI reads this file; do not hardcode update timestamps in JavaScript.

## 12. Data quality thresholds

Initial launch thresholds; tune only with evidence:

### Identity

- >= 95% of current model-eligible QB/RB/WR/TE players resolve canonically.
- 100% of players included in public top-150 overall output resolve canonically.
- zero ambiguous identities in public output.

### Duplicates

- zero duplicate canonical keys in model/public layers.

### Quantiles

- zero non-monotonic quantile records.

### Missingness

- required public fields: zero missing except explicitly nullable contract fields.
- optional model features may be missing only when the production estimator/pipeline intentionally supports it.

### Ranges

Examples:

- `market_adp > 0`
- ranks > 0
- probabilities in [0, 1]
- arbitrage score in [0, 100]
- games played within season maximum
- age plausible bounds

### 12.1 Phase-2 historical thresholds

The Phase-2 gate's thresholds live in `ffdraft.quality.thresholds` as `HistoricalThresholds`, and every one is printed in the quality report with the reason it sits where it does. Each was set from a measurement on the real 2014-2025 dataset **plus deliberate headroom**, never from what the current build happens to score:

| Threshold | Bound | Observed | Basis |
|---|---:|---:|---|
| canonical key coverage | >= 1.0 | 1.0 | The universe is assembled only from GSIS-keyed sources, so anything less is a construction bug. |
| duplicate `(season, player_id)` | 0 | 0 | Named by the Phase-2 exit gate. |
| `age_at_anchor` coverage | >= 0.93 | 0.967 (worst season 0.925) | The gap is 380 deep fringe roster entries for whom no nflverse source publishes a birth date. |
| snap-count bridge coverage | >= 0.90 | 0.998 (0.977 before ADR-108) | Snap counts are keyed by `pfr_id` and must cross an id space; this is the identity join that can genuinely fail. Most of the old 2.3% gap was punctuated PFR ids refused as malformed (ADR-108). |
| ffopportunity coverage | >= 0.80 (warning) | 0.954 | ffopportunity models only plays it can attribute, so some gaps are legitimate. |
| label coverage | >= 1.0 | 1.0 | A missing label is a join failure; a player who did not play scores zero. |
| season row-count tolerance | <= 0.35 of median (warning) | fires on 2014-2016 | Wide enough for a genuine era change, narrow enough to catch a truncated source. |

A **fixture profile** (`HistoricalThresholds.fixture()`) loosens the statistical thresholds for the deliberately adversarial synthetic fixtures, which are far too small for a production coverage rate to mean anything — the same reasoning Phase 1 recorded for `FIXTURE_IDENTITY_COVERAGE_MINIMUM`. The structural thresholds (canonical key, duplicates, label coverage) do not relax at all, and a test asserts the fixture profile is strictly looser than production on exactly the statistical ones.

### 12.2 Semantic and domain checks

Structural checks catch a column that disappears. `ffdraft.quality.semantic` adds the layer that catches a column that keeps its name, its dtype and its plausibility while its *meaning* changes: categorical-domain validation for positions, teams, depth states and scoring presets; `[0, 1]` bounds on every share and rate; non-negativity on counting statistics; plausible ranges on draft round, combine forty and depth rank; derived-ratio minimum denominators; season/week consistency; impossible age/experience/draft combinations; per-column missingness budgets; per-season row-count anomalies; and informational per-season/per-position distribution summaries. A fixture in which every column exists, every dtype is right and every *value* violates its contract proves the class is detectable.

## 13. Contract versioning

Use semantic-ish integer strings for data contracts, e.g. `1.0`.

Public artifact top level or metadata must state schema version. Frontend rejects an unsupported major version with a clear error instead of attempting best-effort rendering.

### 13.1 The artifact envelope (ADR-020)

Every records-bearing artifact is wrapped in the envelope described by `schemas/artifact_envelope.schema.json`:

```json
{
  "schema_version": "1.0",
  "artifact": "tiers",
  "record_schema": "tier_record",
  "build_id": "...",
  "generated_at_utc": "2026-08-18T12:00:00Z",
  "record_count": 32,
  "arbitrage_mode": "baseline",
  "records": [ ... ]
}
```

The record schemas in `schemas/` are unchanged — they describe one record and the envelope wraps them. Validation is therefore two steps: the envelope against its own schema, then every record against its record schema. Keeping the version outside the records is what lets a frontend reject an unsupported major version before parsing a single record.

`build_metadata.json` is a bare object rather than an envelope: it *is* the metadata, and it carries its own `schema_version`.

### 13.1.1 Source contract changes in Phase 2

Two Phase-1 source contracts changed when historical data exposed grains the 2026-only fixtures could not:

- **`nflverse_roster` 1.0 -> 1.1.** The primary key gains `team`. A player traded mid-season appears once per club, which is not a duplicate: 99 such rows in 2014 and 125 in 2015. Consumers that want one row per player must now say which one they want.
- **`ffopportunity_expected_points` 1.0 -> 1.1.** The primary key gains `position`. A two-way player can receive one expected-points row per position in the same week, and summing the split attributions would double-count a single set of opportunities; `expected_points_by_season` reduces to one row per player-week by taking the largest attribution, with the position name breaking ties.

Separately, `load_draft_picks` and `load_combine` publish Pro Football Reference team abbreviations (`GNB`, `LVR`, `SDG`) while everything else speaks nflverse's (`GB`, `LV`, `LAC`). `ffdraft.contracts.enums.normalize_team_code` maps them, and a domain check over `team_at_anchor` and `prev1_team` catches anything outside the league vocabulary — two abbreviations in one column being exactly the semantic drift section 12.2 exists to notice.

### 13.2 Serialization rules

- **Column order is the schema's property order.** The CSV serializer reads it out of the JSON Schema rather than restating it, so JSON and CSV cannot drift and a reordering is a visible schema edit.
- **Row order is the artifact's declared total ordering**, always ending in `player_id`. Identical inputs therefore produce byte-identical files, which is what `docs/ARCHITECTURE.md` section 13 means by reproducible.
- **Arrays render as `|`-joined values in CSV**; nulls render as an empty cell; booleans as `true`/`false`.
- **Nothing is written until it validates.** A failed check leaves the previous artifacts in place (`docs/OPERATIONS.md` section 8).

## 14. Fixtures

Commit compact, hand-reviewable fixtures representing:

- normal veteran
- rookie/prospect
- player changing teams
- same/similar names collision
- missing optional advanced metric
- ambiguous external player mapping
- stale source metadata
- market player missing from intrinsic output
- intrinsic player missing market ADP
- extreme/late ADP
- legitimate single-player S tier

Fixtures must be synthetic or permitted excerpts small enough to comply with source terms.

> **Phase-2 fixture set.** `tests/fixtures/historical/` carries synthetic nflverse-shaped source rows for two target seasons — 2024 in the lagged-only era and 2025 in the snapshot era — read through the real adapters so the integration test exercises the production code path without a network. Its README names which invented player carries which case, including the identity collision, the undrafted rookie visible only on a pre-anchor depth chart, the player with no birth date anywhere, and the eligible player who records nothing all season.

> **Phase-1 fixture set.** `tests/fixtures/pipeline/` carries every case above, entirely synthetic, with a table in its README naming which player or record carries which case. `tests/fixtures/pipeline/collisions/` holds deliberately broken identity inputs used only by the fail-closed tests. `tests/fixtures/artifacts/` holds the committed golden output of the fixture pipeline; the frontend tests read it, so the TypeScript types and the Python serializers are checked against the same bytes. Regenerate it with `uv run ffdraft build-fixture-artifacts --out tests/fixtures/artifacts --git-sha 0000000`.

---

## 15. Phase-10 contracts — multi-source market, surface universe, trend series

Added 2026-09-02. Decisions: ADR-062 through ADR-066. Every field below is populated from a
measured source contract recorded in `docs/DATA_SOURCES.md` section 16.

### 15.1 `market_quote` 3.0 — one row shape, three sources, no lost semantics

Contract 2.0 could describe one source. 3.0 describes three without pretending they measure
the same thing. Nine columns are new, and each exists because two sources disagree about
something 2.0 could not express.

| Column | Why it exists |
|---|---|
| `market_signal_type` | `adp` \| `ecr`. An observed price and an expert opinion are different measurements. This is the column that makes "ECR never masquerades as ADP" checkable rather than aspirational: aggregates filter on it and tests assert it. |
| `scoring_preset` | The cohort's **observed** scoring, or null when the request does not constrain it. |
| `league_size` | The cohort's **observed** league size, or null. FFC accepts `teams=` and ignores it, so its value is always null; MyFantasyLeague's is null unless the selection rule found an *exact* cohort. Both nulls are refusals to claim, not gaps. |
| `aggregation_window_type` | `rolling` \| `season_cumulative` \| `not_applicable` \| `unknown`. FFC aggregates seven days; MyFantasyLeague aggregates the season. Showing them side by side without this would invite the reader to average them (Release 2 guardrail 2.3). |
| `aggregation_window_days` | The bound, when the source publishes one. Never guessed. |
| `adp_sd` | A **genuine** per-player standard deviation, which FFC publishes and MyFantasyLeague does not. Never filled from `min_pick`/`max_pick`. |
| `consensus_rank_mean` / `_min` / `_max` / `_sd` | An expert panel's dispersion, measured in **ranks**. Writing it into the pick-denominated columns would put a rank spread under a draft-pick label. |
| `source_display_name` / `source_team` | As published. Linkage input and a review diagnostic. |

Two decisions worth stating explicitly:

- **`average_pick` keeps its name.** The roadmap's field list calls it `market_adp`, and it
  is that quantity, but a season of retained snapshots in the private store use
  `average_pick` and the trend window reads them. Renaming would have made every historical
  capture unreadable to buy a tidier column name. The public artifact's field *is* called
  `market_adp`; the mapping is one hop and is stated here.
- **`market_signal_type` joins the primary key**, which is now
  `(source_id, season, cohort_id, market_signal_type, external_player_id)`. FantasyPros
  serves ADP and ECR for the same season and cohort; without it the two would collide.

`average_pick` is nullable in 3.0 because an ECR row has no average pick. `market_rank`
carries the ECR value on those rows.

### 15.2 `sleeper_behavior_snapshot` 1.0 — waiver behaviour is not a price

An add count has no pick number, no cohort, no scoring preset and no dispersion. Overloading
it onto `market_quote` would leave two thirds of the row null and would eventually see it
charted on an ADP axis, so it has its own contract.

```text
source_id  behavior_type(add|drop)  external_player_id  count
lookback_hours  request_limit  snapshot_at_utc  quality_flags
```

`lookback_hours` and `request_limit` record **the request**. Sleeper's response carries no
envelope and no timestamp at all, so without them a retained count is uninterpretable later.
Both were measured as honoured on 2026-09-02.

Nothing consumes these in Phase 10. They are retained so Phase 12 inherits real history.

### 15.3 `arbitrage_record` 1.2 — additive over 1.1

Every 1.1 field keeps its exact meaning and its MyFantasyLeague provenance, so a Release 1
consumer reading by name finds what it read before (Release 2 guardrail 2.1). Five fields are
new:

| Field | Contract |
|---|---|
| `markets[]` | One independent comparison per **ADP** source. `market_signal_type` is `const: "adp"`. Each entry carries its own price, gap, dispersion, window, cohort and snapshot time, so every published number is reconstructable from its components. |
| `expert_consensus` | The ranking. `market_signal_type` is `const: "ecr"`, and its gap field is named **`ecr_gap`**, never `rank_gap` — a caller reaching for the wrong one gets an error rather than a plausible number. |
| `cross_market` | ADP-only. `market_adp_min/max/median`, `market_disagreement_range`, `cheapest_market_source`, `most_expensive_market_source`, `sources_available`. |
| `surface_reasons[]` | Why the row is visible. Minimum one entry; a closed vocabulary. |
| `outside_tier_board` | True when market relevance surfaced him from beyond the tier depth. Such a row carries a real fair rank and **no tier**. |

**`market_adp_median` is a summary, not a canonical price.** The sources describe different
populations over different windows, so a median across them carries a caveat. Promoting it
would require its own frozen methodology version first (roadmap 10.4). The number worth
reading beside it is `market_disagreement_range`, which is null — not zero — when only one
market priced the player: zero would claim the markets agree when only one of them spoke.

**Per-source schema conditionals** enforce what the sources actually publish: a
`myfantasyleague_adp` entry must have a null `market_adp_sd`, and a
`fantasyfootballcalculator_adp` entry must have a null `league_size`.

**CSV.** An artifact whose record nests declares a *projection* rather than inheriting the
schema's field order: a cell holds a scalar, and `str()` on an array of comparisons produces a
Python repr. The arbitrage projection names the source and the signal in every column —
`ffc_adp` beside `mfl_adp` — so no reader has to infer which market a number came from.
Columns are declared rather than derived from whichever sources happen to be enabled today,
so the header stays stable and a golden CSV stays worth diffing.

Declared is not the same as *unconditional*. The four `fantasypros_ecr*` columns were declared
and never filled, because FantasyPros publishes nothing at the provisioned API tier (ADR-064);
they shipped empty and are removed (ADR-067). A column is a promise that something fills it,
and the rule the frontend now enforces structurally — render a market-dependent column only
when some row has a value — applies here by judgement: add the columns back with the data, not
before it.

### 15.4 The surface universe — three concepts that used to be one number

Release 1 published `board.head(300)`. Phase 10 separates:

1. **Intrinsic/model universe** — every eligible QB/RB/WR/TE the model can value. Market-blind.
2. **Tier segmentation universe** — the contiguous fair-ranked prefix tiers run over.
   Versioned: `phase4_tier_depth_v1` (300) is retained so a Release 1 board stays
   reproducible; `phase10_tier_depth_v2` supersedes it.
3. **Public surface universe** — who is searchable and displayable.

**The invariant:** a market signal may change *whether a player is surfaced*; it may never
change his projection, VORP, fair rank or tier.

`surface_reasons[]` vocabulary — deliberately larger than draft mode needs, because Phase 12
must surface a mid-season role change and a contract that changes shape mid-season is a
contract nobody trusts:

```text
intrinsic_top_tier_depth        market_top300_mfl_adp        sleeper_trending_add
market_top300_ffc_adp           current_roster_relevant      sleeper_trending_drop
market_top300_fantasypros_adp   current_depth_promotion
market_top300_fantasypros_ecr
```

A source with no declared reason **raises**: a surfaced player nobody can explain later is
worse than an error.

**The coverage gate is `100%` of resolved top-market rows, and it is critical.** A warning is
effectively what the old design had — nothing looked, so nothing complained. Identity-
unresolved source rows are counted **separately** and never enter the denominator, because
folding them in is precisely how a coverage number stays at 100% while players go missing.

"Top 300" is a ceiling, not an expectation. FFC's entire published population is 221–264 rows
with a deepest ADP of 201.1, so for that source it means the whole source. The rule asks for
the top of each market, not for a market to have 300 rows.

### 15.5 `market_trend_series` 1.0 — the chart's data, published

```text
schema_version  build_id  market_source_id  scoring_preset  league_preset_id
player_id  cohort_id  window_days  market_trend  points[{observed_at, market_adp}]
```

**The browser never calls a vendor for chart history.** The series is generated at build time
from the append-only snapshot store the trend was already computed over, and fetched like
every other `/data/*.json`. A frontend test asserts the bundle's fetch list contains no vendor
host. That property is what makes a static architecture viable here at all.

`market_trend` repeats the scalar the arbitrage row carries **for that source**, from the same
points, so a consumer of this artifact alone can render the summary without a join. The scalar
remains authoritative for sorting, CSV and the accessible summary; the chart draws the history
that produced it.

**One record per market, per player, per block.** A player both markets price has two records
— his FFC history with its own cohort, points and slope, and his MyFantasyLeague history with
its own. There is no `cross` record and there will not be one: a cross-market ADP history would
be a line no capture produced, and the frontend's cross view overlays the real series instead
(ADR-081). A record naming `cross` fails `market_trend_series.synthetic_source`.

**Scoped to the published row of the market that priced him.** Not to the tier depth — so a
market-surfaced exception keeps its chart (ADR-063) — and not to the whole board either: the
trailing window is seven days wide, so it holds players a source priced on Tuesday and dropped
by Friday, and charting those would put a history under a card that says it has no current
price for him.

**Three agreements are enforced across artifacts**, per source, by
`cross_artifact.trend_series_agreement`:

| | |
|---|---|
| every series names a market that priced that player on that board | `trend_series_without_a_market` |
| its `market_trend` is that market's own slope | `trend_scalar_disagreement` |
| its newest point is that market's published `market_adp` | `trend_series_latest_price` |

The third is what keeps "Latest 33.6" on the chart and the ADP readout beside it from being
different numbers. `points` must also ascend by `observed_at` and must not be empty.

**A null `market_trend` beside a non-empty `points` array is normal and is not a gap.**
`phase5_trend_v1` needs three observation days spanning three days; a source captured for two
days has real observations and no estimable slope, and the two states are published separately
on purpose. The chart draws the points; the scalar reads `collecting`.

No CSV: a row per point would be a different artifact from the one a reader asked to export,
and the scalar is already in the arbitrage CSV where a spreadsheet wants it.

### 15.6 Identity for a source with no bridge

`AGENTS.md` section 6 forbids a production join that depends solely on normalized names. FFC
publishes an internal `player_id` that maps to nothing outside FFC, so the join is split:

- the **proposal** is name-derived, runs once, and writes a file a person can read;
- the **production join** is an exact id lookup against that file.

`config/market-aliases/<source_id>.yaml` holds generated aliases with a header recording the
rule version, the date and the coverage. `config/identity-aliases.yaml` — the human-reviewed
file — is loaded **last and wins**: a machine's reading of a name must not overwrite a
person's decision about a player.

The frozen rule is `phase10_linkage_v1`: block on position exactly, never block on team,
accept an exact normalized match when collision-free, accept a fuzzy match only above score
92 **and** margin 6, quarantine everything else with a reason, and surface the top-300 tail
separately from the aggregate. The continuation gate is 90%; the measured 2026-09-02 result
was 222/222.

---

## 16. Phase-12 contracts — the in-season bundle

### 16.1 Two bundles, not one build

The draft bundle and the in-season bundle are produced by **different models at different
cutoffs on different cadences**. They therefore carry different build ids, are validated
independently, and are described by two metadata files:

```text
build_metadata.json        the draft bundle: tiers, arbitrage, projections, status, trend
ros_build_metadata.json    the in-season bundle: ros_tiers, inseason_opportunity
```

A directory holding either bundle alone is a legitimate shape, and so is one holding both.
`validate-artifacts` validates whichever are present and compares a build id only *within* a
bundle: a site legitimately serves a Tuesday draft board beside a Monday rest-of-season one,
and a validator that insisted otherwise would be enforcing a fiction.

### 16.2 `ros_tier_record` — rest of season, and never the preseason quantity

Every value-bearing field is named `ros_*`, and none of them is the preseason field of the
same shape. A rest-of-season fair rank comes from a different model (`intrinsic-ros-v1`), over
a different horizon (the weeks that are left), against a different replacement baseline — the
best player nobody **rosters**, not the best nobody starts (ADR-071).

The naming *is* the guard. A reader who sees `fair_rank` is entitled to assume it is the draft
one, so this record never uses that name, and the frontend column headers do not either.

| field | meaning |
|---|---|
| `through_week` | the cutoff. Weeks 1..N of this season are the only in-season evidence behind every number in the row (`ros_cutoff_v1`). |
| `ros_fair_rank`, `ros_position_rank` | the published rest-of-season order. |
| `ros_tier`, `ros_tier_label` | a **band**, not a line (ADR-074). Null for a surfaced player, who has a fair rank and no tier rather than a fabricated one. |
| `ros_expected_vorp`, `ros_vorp_p10..p90` | remaining value above the in-season replacement baseline. |
| `ros_expected_points`, `ros_points_p10/p50/p90` | remaining fantasy points in the row's own scoring preset. |
| `ros_expected_games` | expected remaining appearances, from the availability half of the hurdle over the same draws the points came from. |
| `preseason_fair_rank`, `fair_rank_change` | the draft board's rank and the difference. A difference between **two models' orderings**, labelled as such wherever it is shown. Null when no draft board was supplied. |
| `current_status` | annotation. Joined after every value exists, from a registry the model path never touches (ADR-043). |

### 16.3 The long-absence disclosure contract (ADR-076)

Six clauses, and they are properties of the **data** rather than of a renderer, so a surface
cannot publish the flag without the sentences that qualify it:

1. `long_absence` is a machine-readable per-row flag, set by exactly the condition the
   Phase-11 cohort is defined by: `has_played_this_season` **and**
   `consecutive_weeks_missed >= 3`. `ros.long_absence_definition` asserts both directions —
   a flag set without the condition and a condition without the flag are both critical.
2. `weeks_since_last_game` is published beside it, so the claim is checkable rather than
   asserted.
3. `ros_build_metadata.disclosures.long_absence_statement` says, in the artifact, that the
   estimate uses **no injury or practice-report information** and infers absence from
   appearances alone. `uses_injury_information` is a schema `const: false`, because it is a
   property of the model rather than an observation about a build.
4. The honest phrasing is "has not appeared for N weeks". Nothing in the artifact or the
   interface presents the flag as a status, a designation or medical knowledge.
5. It is never encoded by colour alone: the badge carries a glyph, the week count as text and
   a full sentence for assistive technology before it carries a colour.
6. `long_absence_ordering_weakness` publishes the measured weakness — Spearman **0.311**
   within this cohort against **0.797** on the full universe — beside the rows it applies to,
   not in a document a reader has to go and find.

`ros_build_metadata.long_absence_count` checks the disclosed count against the published rows,
so the two cannot drift.

### 16.4 `inseason_opportunity_record` — behaviour beside value, never mixed into it

The rule this record exists to make checkable:

> Behaviour may decide whether a player is **surfaced**. It may never change his projection,
> his remaining VORP, his fair rank, or his tier.

Every intrinsic column is **copied** from the `ros_tiers` row for the same player. Nothing in
the opportunity build computes an intrinsic value, so nothing in it can modify one — and
`cross_artifact.intrinsic_firewall` compares all eight copied fields over the published bytes
(`ros_vorp_p50` joined the seven in contract 1.1, ADR-097). This is the market-firewall audit
in its in-season form.

**Contract 1.1 (ADR-097).** `ros_vorp_p50` — the median remaining VORP, the statistic the
rest-of-season rank orders by — is required (number, or null only where the ROS row has none),
and the board draws and sorts by it. A **surfaced** row (`outside_tier_board: true`) copies
every value from the untruncated board the model valued him on; the build raises rather than
defaulting a missing one, and `opportunity.surfaced_row_outranks_the_board` fails a surfaced
row whose fair rank, position rank or median VORP would place him inside the published depth.

What the behaviour columns are, exactly:

- `add_count` / `drop_count` are **counts of transactions** inside `behavior_lookback_hours`,
  which is the window **requested**: Sleeper publishes no window and no observation time of
  its own, so `behavior_snapshot_at_utc` is a retrieval time and is recorded as one.
- `net_add_count` is the one difference the board takes, and it is legitimate for a narrow
  reason: both sides are the same unit, over the same window, from the same feed, at the same
  moment.
- `add_rank` / `drop_rank` order **the feed itself**. They are not draft ranks and are never
  differenced against `ros_fair_rank`: two orderings of different populations by different
  criteria have no meaningful difference, and one would look like an edge.
- `behavior_available: false` means the columns are **null, not zero**. A zero claims nobody
  added him; null says we do not know, which is the true statement.

There is no combined score on this board. A single number mixing a rank and a count would
imply a common unit the product does not have.

### 16.5 Season state and freshness, on the artifact

`ros_build_metadata` carries the two derived rules so a board can be read against them:

- `season_state` — `season_state_v1`'s verdict: the state, the product mode, the completed
  week and when the answer next changes. Derived from the NFL schedule, never from a date.
- `source_freshness` — `ros_source_freshness_v1`'s verdict: the deepest week whose upstream
  data is complete, the schedule's completed week, and the first week that blocked a deeper
  cutoff. The two are different questions and the artifact reports both.

`simulation` carries the frozen parameters **with their verdicts**: 10,000 draws marked as a
declared fallback rather than a converged count, and a tier stability gate marked `fail`
(ADR-074). A board that reported the parameters without the verdicts would overstate them.

### 16.6 `build_metadata.season_state` — the season, on the artifact that always exists

`ros_build_metadata` only exists when a rest-of-season board does. That is the right shape for
the board's own provenance and the wrong shape for the *season*, because a season has two
windows in which it has started and no board exists: between the first kickoff and the first
published week, and after the last scored week (ADR-079).

The **draft** build runs in every state, so its metadata carries the block:

| field | meaning |
|---|---|
| `rule_version` | `season_state_v1` |
| `state` | `preseason_draft` / `regular_season` / `fantasy_postseason` / `season_complete` |
| `product_mode` | `draft` / `in_season` |
| `completed_week` | the deepest week whose games are over; 0 before any |
| `latest_snapshot_week` | the deepest cutoff the rule permits, or `null` |
| `ros_board_expected` | whether a rest-of-season board should exist **right now** |
| `note` | the build's own sentence about why this is the state |

`ros_board_expected` is the field a reader should use, and it is **not** "has the season
started". The frontend renders `note` verbatim rather than composing a sentence of its own, so
the page cannot describe a state the build did not report.

The block is optional: a build older than ADR-079 carries none, and a page that finds none
says only which boards it holds. It is deliberately a block on an existing artifact rather
than a `season_state.json` of its own — a second file would be a second schema, a second
fetch, a second 404 path and a second way for two published files to disagree about one
season.

### 16.7 `build_metadata.information_cutoff` — the instant the draft board describes (ADR-094)

`build-current` writes the cutoff it applied, because the market stages that run after it are
offline and have no schedule of their own:

| field | meaning |
|---|---|
| `rule_version` | `current_build_as_of_v1` before the anchor, `draft_anchor_v1_tuesday_eod_pre_week1` after it |
| `cutoff_at_utc` | `min(build time, season draft anchor)` |
| `season_anchor_at_utc` | the season's draft anchor |
| `anchor_binds` | true once the cutoff is the anchor |

When `anchor_binds` is true, `measure-market-cohorts` and `build-arbitrage` read every market at
the newest snapshot retrieved at or before `cutoff_at_utc`, and `build_metadata.market` records
`cutoff_rule_version` (`draft_market_at_board_cutoff_v1`) and `read_at_or_before_utc` (null
before the anchor). Optional: a build without the block is priced from the newest snapshot, as
before.

## 17. The portrait contract — 2026-09-16 (ADR-087)

`player_headshots` (`player_headshot_record` 1.0) is a new artifact, keyed once per canonical
`player_id` and joined in the browser. Additive: no existing record schema moved, no published
number changed, and a bundle without it is a complete bundle.

| field | meaning |
|---|---|
| `player_id` | the canonical key, as everywhere else |
| `provider` | `espn`. An **enum of one** — adding a second is a rights decision (`docs/SECURITY_LICENSE.md` section 8), not a config change |
| `provider_player_id` | the provider's athlete id, from the identity registry's crosswalk. Numeric, never a name |
| `image_url` | the exact address the browser will request |

**It is decoration, which is one step weaker than `player_status`'s annotation.** A status is
at least a measurement of something; a portrait is a measurement of nothing. No field here may
enter a projection, a VORP, a fair rank, a tier or an arbitrage score, be sorted on, or be
exported.

**`image_url` is deliberately redundant with `provider_player_id`.** Publishing the resolved
address rather than assembling it in the browser makes the one host this page may reach a
property the build validates. Three independent checks read it, and the third is the one that
matters most:

| check | catches |
|---|---|
| the schema's `pattern` | any address that is not this host and this path shape |
| `artifact.headshot_foreign_host` | the same, surviving a schema edit |
| `artifact.headshot_url_disagrees_with_id` | a row carrying one player's id beside another player's picture |

**Population and direction.** Rows exist for players the tier board publishes — the same scope
and the same reason as `player_status`: a row nobody can open is payload the browser downloads
for nothing. `cross_artifact.headshot_player_not_in_tiers` enforces one direction only. A
board row with **no** portrait is ordinary and is reported as coverage, never as a failure; a
portrait with no board row is an identity mistake and is critical. That asymmetry is the
contract, not an oversight.

**No CSV.** A column of image addresses is not a fantasy-football quantity, and an export is
what a reader opens in a spreadsheet.

**`build_metadata` gains an optional `player_headshots` block** naming the provider, the host
and the coverage the build achieved, so the Data view can state what opening a card costs
without hardcoding it. Absent-or-null is valid, as for `market` and `player_status`.

### 17.1 One population over every card surface — 2026-11-06 (ADR-117)

The population and direction above are superseded. **`portrait_population_v1`** is the union of
the card surfaces the build published: `tiers`, `arbitrage`, `ros_tiers`, `inseason_opportunity`,
`weekly_projections`, `season_actuals` and `insights`. `build-current` writes the set over the tier
board; in season `build-ros` rewrites it last over every surface, under its own build id. The file
belongs to the bundle whose build id it carries **and** whose metadata describes it.

Bridges: the roster crosswalk; for a registry player the roster gives no ESPN id, nflverse's
player master by exact GSIS id, refused if any other roster or master row holds that ESPN id. An
ESPN id held by two players is refused for both. `player_headshot_record` stays 1.0.

**Metadata** — the same block in `build_metadata.player_headshots` and (new)
`ros_build_metadata.player_headshots`: `provider`, `host`, `source_ids`, `population`
(`rule_version` `portrait_population_v1`, `surfaces_read`, `players`), `published_players` (=
`population.players`), `resolved`, `coverage` (crosswalk coverage — a row exists — never whether
the image loads), `by_surface` and `by_position` (`players`, `resolved`), `unresolved_reasons`
(`not_in_identity_registry`, `no_espn_id`, `invalid_espn_id`, `ambiguous_espn_id`) and `bridges`
(`nflverse_roster`, `nflverse_player_master`). A block without `population` is the old tier-board
denominator. Additive; both metadata schemas stay 1.0.

**Validator.** `cross_artifact.headshot_player_outside_card_surfaces` (critical; the union is
recomputed from the files, never read from metadata) replaces `headshot_player_not_in_tiers`;
`artifact.headshot_provider_id_shared` (critical); `cross_artifact.headshot_metadata_disagrees`
(critical: the owning block's rows, population and per-surface counts re-derived from the files);
`headshot_metadata_missing` (warning); `headshot_metadata_agrees`, `headshot_population_scope`
(surfaces published after the portrait set, e.g. a preseason arbitrage-only player),
`headshot_metadata_superseded` and `headshot_population_not_rederivable` (informational). Still no
coverage floor: a missing portrait never fails a build.


---

## 18. The momentum contract — 2026-09-19 (ADR-089)

### 18.1 `behavior_trend_series` 1.0 — the retained add/drop window, published

The append-only store has held a Sleeper add/drop snapshot under `behavior/` since the season
opened, and until this contract existed the only reader resolved `latest_key` — so the whole
history reached the published board as a single 24-hour number per player. This is the artifact
that publishes the window, so the in-season momentum sparkline needs no vendor call, exactly as
`market_trend_series` does for ADP history.

**A snapshot is a refresh run, not a day** (ADR-090). One `daily-refresh` run writes one
snapshot; the schedule fires once most mornings and twice on Tuesdays, and a `workflow_dispatch`
re-run adds another, so the seven-day window routinely holds **fifteen** points across eight
calendar dates and several of them can share an afternoon. Consumers must read `observations`
as a count of snapshots and `observation_days` as the count of distinct dates — they are
different numbers and neither is the window length. `behavior_trend_v1` fits on elapsed days and
not on sample index, so the published slope does not move when the capture cadence does.

| | |
|---|---|
| File | `behavior_trend_series.json` — **no CSV** |
| Key | `(build_id, player_id)` |
| Sort | `player_id` |
| Grain | **one record per player**, not per preset |
| Universe | players the Opportunity Board publishes |
| Rule | `behavior_trend_v1` |

**Keyed by player alone, deliberately.** An add count is the same set of transactions however
points are scored. `inseason_opportunity` already deduplicates its role columns across presets
for the same reason, and a per-preset copy of this artifact would be nine identical histories.

**No CSV, for the same reason `market_trend_series` has none.** The record is a series; a row
per point would be a different artifact from the one a reader asked to export, and the
Opportunity Board's CSV already carries the day's counts, which is what a spreadsheet wants.

### 18.2 The two fields that make a short window honest

`behavior_trend_v1` states a direction from as few as **two** observations, where
`phase5_trend_v1` requires three observation days spanning three days. That is a deliberate
divergence, not a relaxation: an ADP moves slowly and an add count moves in hours, and a
waiver edge is gone by the time a three-day bar admits it. The price of the shorter bar is
paid by two required fields:

- **`span_days`** — elapsed days between the first and last point. A slope presented without
  the span it was measured over is the defect this rule exists to prevent, and no surface may
  print one. `behavior_trend_series.span_disagrees_with_points` fails a record whose span does
  not describe its own points, and `verify-real-build.mjs` fails a rendered `/day` figure with
  no span text beside it.
- **`observations`** — always the length of `points`. It exists so a reader can compare it with
  `snapshots_in_window`; if it could drift from the array beside it that comparison would mean
  nothing, and `behavior_trend_series.observation_count_disagrees` fails a record where it does.
  A renderer draws one mark per **published point** and never a subset: `verify-real-build.mjs`
  compares the two, and it is the check that failed the 2026-09-19 refresh when the momentum
  strip capped itself at twelve bars (ADR-090). `points` has no upper bound in the schema, by
  design — the window is bounded in time, never in samples.

`behavior_trend_series.trend_without_two_points` fails any record carrying a direction with
fewer than two points. A single observation publishes `add_trend: null`, `net_trend: null` and
a `single_observation` quality flag.

### 18.3 An absence is not a zero

Sleeper's trending endpoints return the 100 most-added players and nothing else, so a player
outside that list on a given day has a count somewhere in `[0, the smallest count that did
appear]` — **unknown, not zero**. The contract encodes that in three places:

- a snapshot that did not carry the player produces **no point**;
- `snapshots_in_window` counts every retained snapshot in the window regardless, so
  `snapshots_in_window - observations` is the number of days he was outside the feed;
- `request_limit` is published, so that difference has a stated ceiling.

Records where the two disagree carry `sparse_feed_coverage`.
`behavior_trend_series.more_points_than_snapshots` fails the impossible direction.

**One zero is correct and the code distinguishes it.** A player can be in the top 100 adds and
outside the top 100 drops — the feed *did* report on him that day — so the union is taken per
capture rather than per feed, and the missing half is a zero.

### 18.4 Sign, and why it is not the market's

`add_trend` is the plain OLS slope of `add_count` on days elapsed, in transactions per day.
**Positive means rising.** `phase5_trend_v1` negates its slope because a falling ADP means a
player is getting more expensive; there is no such inversion here, and "fixing" this to match
the market module would invert every reading on the page.

### 18.5 Agreement with the board beside it

`cross_artifact.behavior_series_player_not_on_board` fails a series naming a player the
Opportunity Board does not publish. The reverse is **not** a finding — a board row with no
series is the ordinary state for a player the feed has never carried — and is reported as
coverage.

`cross_artifact.behavior_series_latest_count` compares the series' newest point with the
board's own behaviour columns **where they describe the same instant**, so the sparkline's
final bar and the `Adds (24h)` readout beside it can never be different numbers. Where the
instants differ the player was outside the feed on the latest snapshot, which is legitimate
and is skipped rather than failed.

### 18.6 Degradation, at three levels

The behaviour feed is optional by construction (ADR-079); a history over it is optional again;
and a series for a given player is optional a third time. An unreadable store, an empty window
or a registry that cannot be built each produce a **warning** and no artifact, and both
in-season boards publish exactly as they would have. `ros_build_metadata.behavior.history` is
null in that case, and the page renders the absence as a sentence rather than an empty panel.

## 19. The signal-layer contracts — 2026-09-22 (ADR-091)

Two in-season artifacts, both **observed context**: neither is a model input, neither reads a
model output, and neither can move a projection, VORP, rank, tier, Pick of the Week selection or
add count. Both are written by `run_ros_build`, carry the ROS bundle's build id, and are members
of `_IN_SEASON_ARTIFACTS`. Neither has a CSV (19.4).

### 19.1 `player_usage` 1.0 — observed role and production, week by week

One record per player on the Opportunity Board, keyed `(build_id, player_id)`, sorted by
`player_id`. Rule `usage_signals_v1`. Source: nflverse weekly player rows and snap counts
(CC-BY 4.0). **Nothing is derived from ffopportunity** (19.5).

| field | meaning |
|---|---|
| `team` | the team `team_matchups` is read for: the player's single current roster team, else the team of his latest appearance |
| `appearances` | weeks with status `played` |
| `weeks[]` | one entry per fantasy-horizon week 1..`through_week`, in order |
| `weeks[].status` | `played` (a stats row **or** an offensive snap), `bye` (his team had no game), `did_not_play` |
| `weeks[].snap_share` | share of team offensive snaps; null when no snap row bridged to him |
| `weeks[].target_share`, `carry_share`, `air_yards_share` | his total over his team's total in that game, both from the weekly player rows (not nflverse's own `air_yards_share`, whose denominator differs); null when the team total is not positive |
| `weeks[].targets`, `carries`, `pass_attempts` | counts; zero on a snaps-only week, which is an observation |
| `weeks[].fantasy_points` | `{STD, HALF, PPR}` by this project's scoring engine |
| `role_changes.{metric}` | `role_change_v1` per metric (19.2), or null when his latest game has no value for it |
| `fantasy_points_to_date` | `{STD, HALF, PPR}`, the sum of the weekly points |
| `touchdown_points_share` | `{STD, HALF, PPR}` points from passing/rushing/receiving TDs over points to date; null below 10 points; may exceed 1 when turnovers subtracted points |
| `dropbacks` | pass attempts plus sacks over weeks nflverse published an EPA for |
| `pass_epa_per_dropback` | nflverse passing EPA (attempts and sacks) over `dropbacks`; null below 20 |

**Every metric is null unless the week is `played`.** A zero where he did not play would read as
a role; the validator fails `player_usage.absence_published_as_a_value`.

### 19.2 `role_change_v1`

`{latest_week, latest, earlier, earlier_games, change}` for each of `snap_share`,
`target_share`, `carry_share`, `air_yards_share`, `pass_attempts`, `carries`.

- **window** — latest appearance at or before the cutoff, against every earlier appearance;
- **averaging** — pooled for target, carry and air-yards share; a per-game mean for snap share
  and attempts;
- **minimum** — one earlier appearance with the metric defined; otherwise `earlier` and
  `change` are null and `latest` still publishes;
- **sign** — `change = latest − earlier`, computed from the two *published, rounded* halves;
  positive is a bigger role;
- **missing** — a metric undefined in the latest game makes the whole entry null. The rule never
  reaches back to an older game.

Shares round to three decimals (0.1 point), counts to two.

### 19.3 `team_matchup` 1.0 — each team's next game, as context

One record per team with a game left in the horizon, keyed `(build_id, team)`, sorted by `team`
(the one artifact whose tie-break is not `player_id`). Rule `next_game_v1`: the earliest
regular-season game in the fantasy horizon whose scheduled kickoff is after the build timestamp.

| field | meaning |
|---|---|
| `opponent`, `home_away`, `neutral_site`, `kickoff_utc`, `week`, `game_id` | the game |
| `team_rest_days`, `opponent_rest_days` | from the schedule; null where it publishes none |
| `roof` | the schedule's roof, except where the game's venue has a verified fixed roof (`open`/`dome`, `config/venues.yaml`) that the schedule contradicts or omits: then the venue's (`outdoors`/`dome`; ADR-099 amendment, nflverse files open-air stadiums abroad as `dome`). Null where neither has one |
| `total_line` | posted game total; null until posted (about two weeks ahead) |
| `team_expected_margin` | the posted spread from **this team's** side: positive = favoured. Re-expressed once from nflverse's home-oriented `spread_line`; a null is never a pick'em |
| `implied_team_points`, `implied_opponent_points` | `(total ± margin) / 2`; null unless both lines are posted |
| `upcoming_bye_weeks` | horizon weeks after the cutoff with no game for this team |
| `lines_source_id`, `lines_retrieved_at_utc` | `nflreadpy` and the schedule's retrieval time, present exactly when a line is |

**Context only.** The sportsbook fields are a market quantity AGENTS.md §8 forbids as an
intrinsic feature; `ffdraft.quality.forbidden` refuses any feature named for them. Validator:
`team_matchups.implied_points_disagree`, `.line_without_provenance`, `.sides_disagree` (the two
teams of a game must have opposite venues and margins and one total — the check that catches a
spread read the wrong way round) and `.team_plays_itself`.

### 19.4 Cross-artifact agreement, degradation, and why no CSV

- `cross_artifact.usage_player_not_on_board` (critical): every usage record names an
  Opportunity Board player.
- `cross_artifact.usage_points_disagree_with_ros` (critical): weekly points sum to the ROS
  board's `points_to_date` for the same player and preset, within 0.05.
- `cross_artifact.usage_matchup_coverage` (informational): usage teams without a published game.
- **Degradation.** Either builder failing is a warning (`ros.player_usage_failed`,
  `ros.team_matchups_failed`) that withholds that artifact; every board publishes unchanged. The
  frontend says which absence it is in — no record for him, no artifact, no game for his team.
- **No CSV.** `player_usage` is a series; `team_matchups` is sportsbook lines whose upstream book
  nflverse does not document, and a downloadable table of them is a redistribution step with no
  reason to take it.
- **The Opportunity Board's filtered export (ADR-092)** is a client-side file, not an artifact:
  it appends a flattened one-row summary of the role, momentum and next-game readings to its 29
  unchanged columns — the leading role metric's `role_change_v1` fields, the series' slope,
  span, observations, snapshots and last observation time, and the next game's week, opponent,
  venue and a bye before it — with `*_reading` columns naming which absence an empty cell is.
  It carries **no spread, total or implied points**, for the reason above.

### 19.5 What is deliberately absent

No expected fantasy points, xFP share or points over expected: ffopportunity is CC-BY-SA 4.0 and
the publication decision is open (ADR-086). `ros_build_metadata.signals.expected_points_statement`
says so on the artifact.

### 19.6 `ros_build_metadata.signals` and the source-contract changes

`ros_build_metadata` gains an optional, additive `signals` block: the usage rule and its
minimums, record counts, `lines_source_id`, `lines_retrieved_at_utc`, `lines_posted_teams`,
`sportsbook_context_statement` and `expected_points_statement`.

`nflverse_weekly_player_stats` 1.1 adds `passing_epa`, `sacks_suffered`; `nflverse_schedule` 1.1
adds `location`, `away_rest`, `home_rest`, `roof`, `spread_line`, `total_line`. All are
**context columns** (`BaseSourceAdapter.context_source_columns`): read only into published
context, their absence a warning rather than a critical, and never a feature input.

## 20. The weekly start/sit contracts — 2026-09-30 (ADR-096, ADR-097)

Optional members of the in-season bundle: `weekly_projections.json` and the
`ros_build_metadata.weekly` block are written together or not at all, and their absence removes
the Start/Sit tab's content and nothing else.

### 20.1 `weekly_projection` 1.2 — one player's next game, as a distribution

One record per Opportunity Board player × scoring preset, keyed `(build_id, scoring_preset,
player_id)`. JSON only: a seven-quantile distribution and a ten-part account are not rows a
spreadsheet reader can use, and the lines inside it follow ADR-091's no-CSV rule.

| field | meaning |
|---|---|
| `through_week`, `target_week` | the snapshot cutoff, and the week projected: always `through_week + 1` |
| `team` | the current roster club when the roster names exactly one, else the club of his latest appearance — a trade moves the game |
| `model_version` | `weekly-startsit-v1` |
| `game_state` | `upcoming`; `kicked_off` (kept for the record, locked on the page); `bye` (no `game`, `quantiles`, `drivers` or `opponent`); `lines_pending` (the game and `opponent`, no `quantiles` or `drivers`: the model was never trained without a posted line); `unmodelled` (1.2, ADR-117: the game has both lines and `opponent` is published, but the model returned no finite quantile — no `quantiles`, `drivers` or `explanation`) |
| `game` | `game_id`, `opponent`, `home_away`, `neutral_site`, `kickoff_utc`, `roof` (null while a retractable roof is unannounced; a verified fixed venue roof replaces a contradicting schedule value, as in `team_matchups`), `total_line`, `team_margin` (this team's side, positive = favoured), `team_points` (implied); lines null until posted, never a pick'em; (1.2, ADR-117) `line_source` — `schedule` (the nflverse schedule the build read), `retained` (that schedule had none and the build reused the newest retained pregame observation of the same game, `pregame_line_reuse_v1`) or null exactly when `total_line` is — and `lines_observed_at_utc` (the build's schedule retrieval, or the capture's) |
| `quantiles` | `q05` … `q95`: next-game points **given that he plays**, non-decreasing |
| `drivers` | `baseline`, the seven families `form` `role` `availability` `offense` `game` `opponent` `prior`, `calibration`, `rearrangement`: points that sum to `q50` (rearrangement absorbs rounding) |
| `opponent` | the defence's allowed points to his position through the cutoff: `allowed_ppg` (shrunk over 4 games), `league_ppg`, `index`, `rank` of `defenses`, `games` |
| `injury` | the official report for `target_week`: `designation` (`Out`/`Doubtful`/`Questionable`/null), `practice_status`, `primary_injury`. Printed beside the projection; **the production model does not read it** (the shadow v2 may, ADR-099) |
| `explanation` (1.1) | present exactly when `quantiles` is: for `q10`, `q50`, `q90`, an account `{typical, terms: {lines, home, rest, roof, opponent}, calibration, rearrangement}` in points, two decimals (`typical_week_shapley_v1`, docs/MODELING.md §35.7). `typical` is the same model's reading of the same player in his typical week; each term is the exact weighted Shapley share of one game input group; `typical + Σ terms + calibration + rearrangement` equals the published quantile |

Validator: `weekly.quantiles_monotonic`, `weekly.driver_account_closes` (within 0.011),
`weekly.explanation_account_closes` (every level, within 0.011), `weekly.record_shape` (the
blocks agree with `game_state`; `explanation` iff `quantiles`) and
`cross_artifact.weekly_projection_unpublished` (every projected player is on the Opportunity
Board, at its cutoff) — all critical. 1.1 is additive: a 1.0 reader ignores `explanation`.
1.2 (ADR-117) adds `unmodelled` and the two provenance fields; `weekly.record_shape` also requires
`line_source` to be null exactly when the total is, an observation time exactly when there is a
source, and a `retained` observation strictly before kickoff, and
`cross_artifact.weekly_context_mismatch` requires the context to print each game's lines and
provenance exactly as the projection read them. A 1.1 reader treats `unmodelled` like
`lines_pending` (no distribution) and ignores the new fields.

### 20.2 `ros_build_metadata.weekly` — what the page computes with

Additive and optional. Everything the Start/Sit tab needs beyond the records, each a published
measurement rather than a constant in page code:

- `model_version`, `candidate_version`, `configuration_hash`, `training_seasons`, `fitted_at_utc`;
- `through_week`, `target_week`, and the counts `records`, `upcoming`, `kicked_off`, `bye`,
  `lines_pending` and (ADR-117) `unmodelled`;
- `lines` (ADR-117) — where the target week's lines came from: `rule_version`
  (`pregame_line_reuse_v1`), `max_age_hours` (48), `schedule_retrieved_at_utc`, `target_games`,
  `from_schedule`, `from_retained`, `unlined`, `unlined_game_ids`, `retained` (`game_id`,
  `observed_at_utc` of each reused observation) and `captures_read` (the retained
  `schedule_lines` keys inside the window); null in builds before ADR-117;
- `quantile_levels` and `distribution_rule` (`quantile_distribution_v1`: tail factors 1 and 2,
  a 200-point grid) — the rule the evaluation scored and the page reproduces, held together by
  a shared golden vector (`tests/fixtures/weekly/distribution_golden.json`);
- `families` — the display label of each driver family;
- `margin[preset].margin_sd_by_slot` — the matchup margin's measured uncertainty by slot;
- `correlation.pairs` — same-game correlation by position pair (`teammates:QB-WR`,
  `opponents:any`), with the pair counts;
- `startable[league][preset][position]` — the points a startable week takes;
- `injury_base_rates` — per designation, how many reports and how many of those players
  appeared (`designation_appearance_rate_v1`, 2017–2025);
- `evaluation` — both verdicts, the sealed-season accuracy, Brier and coverage, and its
  calibration table, which the verdict line prints beside every head-to-head;
- `injuries_retrieved_at_utc`, and `statement`: what the model reads and what reads it;
- `explanation` (ADR-099) — `rule` (`typical_week_shapley_v1`), the explained `levels`, the
  input `groups` with their labels, `reference_shrink_games` (3), how the `reference` is
  built, and the `statement` that keeps an attribution from reading as a measured cause;
- `context` — what `weekly_context.json` was built from: the forecast capture used and its
  time, weather statuses by count, report rows and teams whose report is final, listed
  players, unresolved venues; null when the context was withheld;
- `shadow` — the private `weekly-startsit-v2` shadow record's summary: `status`
  (`absent`/`shadow`/`failed`), `rows`, `pregame`, `with_v2`, `configuration_hash`. The rows
  themselves go to the private store (`gameday/weekly_shadow`), never to the site.

### 20.3 Identity on every published row (ADR-097)

Not a new field: a rule over every artifact with a `display_name`. It may never be a
placeholder (`None`, `null`, `NaN`, empty or blank; `artifact.placeholder_display_name`,
critical). The build fills a missing name from this season's weekly rows, then the roster, then
the player master, and falls back to the player id, which the validator reports as a warning
(`artifact.id_as_display_name`).

### 20.4 `weekly_game_context` 1.1 — the game-day facts beside a projection (ADR-099)

`weekly_context.json`: one record per team with a game in `target_week`, keyed `(build_id,
team)`. JSON only. Written with the weekly layer and withheld with it; its own failure
(`ros.weekly_context_failed`, a warning) withholds only it.

| field | meaning |
|---|---|
| `team`, `game_id`, `opponent`, `home_away`, `neutral_site`, `kickoff_utc` | the game |
| `context_rule_version` | `weekly_gameday_context_v1` |
| `venue` | the registry venue the game resolves to (`venue_id`, `name`, `country`, `roof_type` ∈ open/retractable/dome/unverified, `latitude`, `longitude`), or null when it resolves to none or to two |
| `roof` | `recorded` (the schedule's own value, uncorrected: null until a retractable roof's state is recorded, and nflverse's `dome` for an open-air venue abroad stays visible here), `model_indoors` (what v1 reads: the venue's verified fixed roof where there is one), `assumed_from_last_home_game` (true when v1's value was carried from the stadium's last home game, ADR-096) |
| `weather` | `status` (`ok`, `roof_unknown`, `indoors`, `unavailable`, `stale`, `out_of_range`, `implausible`, `no_venue`), `provider` (`nws`/`open_meteo`), `wind_mph`, `gust_mph`, `temp_f`, `precip_probability`, `precip_in`, `short_forecast`, `valid_from_utc`, `valid_to_utc`, `provider_updated_utc`, `retrieved_at_utc`. Numbers only when `ok` (open air) or `roof_unknown` (outside conditions at a retractable or unverified venue); otherwise null |
| `lineup` | `report_available`, `report_final` (the team's report carries at least one game status), `listed`: each lagged starter (OL, QB, CB, S, DL) or notable skill player (≥ 10% of targets or 20% of carries over the last three games) with a game designation — `player_id`, `name`, `position`, `role` (`OL2`, …), `group`, `starter_rank`, `snap_share`, `target_share`, `carry_share`, `designation`, `practice_status`, `primary_injury` |
| `typical` | the game half of every player's typical week on this team: `games`, `total_line`, `team_margin`, `team_points` (shrunk team means of posted lines over completed games), `home_share`, `indoors_share` |
| `this_week` | the game inputs v1 reads this week: `total_line`, `team_margin`, `team_points`, `is_home`, `rest_advantage`, `indoors`, and (1.1, ADR-117) `line_source` and `lines_observed_at_utc` exactly as the projection's `game` block carries them |

Validator `weekly_context_checks` (critical): both sides of every game present and agreeing on
the game; `weather` carries numbers only in `ok`/`roof_unknown`, an `ok` reading has wind,
temperature and a retrieval time, a dome is always `indoors`, a retractable or unverified venue
is never `ok`; a listed player always carries a designation and is listed only on a final
report; implied points agree with total and margin; and `weekly_context.roof_agreement`:
`roof.model_indoors` equals `this_week.indoors`, and at a venue whose roof is `open` (`dome`)
it is 0 (1).

**Source contracts and the retained store.** Two normalized contracts gain context columns
that nothing intrinsic reads: `SCHEDULE_CONTRACT` 1.2 adds `stadium_id`, `stadium`, `temp`
and `wind` (the last two null until a game is played), and `SNAP_COUNTS_CONTRACT` 1.1 adds
`defense_snaps` and `defense_pct` (lagged defensive starters). The private store gains a
`gameday/<source_id>/<season>/<YYYY-MM-DDTHH-MM-SSZ>/` layout, append-only and
content-hashed like `market/` and `status/`: `weather_forecast` (one row per upcoming game,
the kickoff-hour reading with provider, update, valid and retrieval times and status),
`nflverse_injuries` (the season's report at the refresh, with per-week and per-row content
digests in the manifest, `injury_report_pit_v1`), `weekly_shadow` (the build's paired
v1/v2 quantiles and every v2 input) and `weekly_v2_look` (one capture per prospective look
taken: the scored rows it judged, and `details.look`/`details.verdict`; written by
`weekly-v2-prospective.yml` before the verdict is shown, at most one per look, and two of one
look refuse to read). `validate-market-history` re-hashes all four.

## 21. The served layout — `serving_v1` (ADR-098)

The artifacts in sections 8–20 are the contract. The site no longer downloads them: it reads a
**derivation** of them, laid out for one reader looking at one block of one view. Everything in
this section is produced by `ffdraft package-site-data` (`src/ffdraft/artifacts/serving.py`),
read by `web/src/data/serving.ts` and `store.ts`, and described by
`schemas/serving_manifest.schema.json` and `schemas/serving_file.schema.json`.

### 21.1 Derived, never a second source of truth

Every served file is a pure function of the artifacts and metadata beside it.
`validate-artifacts` re-derives the whole layout and requires the manifest and every served file
to be **byte-identical** to the derivation, then decodes every table with an independent decoder
and requires every decoded record to serialize exactly as its source record (field order, JSON
types and float representation included). `--require-serving` makes a missing manifest critical,
and the daily refresh runs with it. A served file that is not exactly its subset cannot be
deployed. The browser decoder is pinned to the Python encoder by `web/tests/serving.test.ts`,
which decodes files the encoder wrote (`tests/fixtures/artifacts/serve/`).

The full artifacts stay published at their old URLs, unchanged: the validator, `verify:board`,
the cross-artifact firewall checks and the CSV exports read them.

### 21.2 The manifest — `data/manifest.json`

The one URL whose content changes without its name changing; the page fetches it with
`cache: "no-cache"`.

| field | meaning |
|---|---|
| `format`, `version` | `serving_v1`, `1.0`. The page refuses an unknown format or major version, as it refuses an artifact envelope (section 13) |
| `card_buckets` | how many player buckets card shards are split into (64) |
| `artifacts` | source artifact → its envelope without `records`. `schema_version` is checked before any slice of it is read; `build_id` is restored into records (21.4) |
| `build_metadata`, `ros_build_metadata` | the two metadata files, verbatim; the second only when an in-season bundle was published |
| `files` | served key → the first 16 hex digits of the file's SHA-256 |

A key is `players`, `<family>/<partition>` or `card/<league>.<scoring>/<bucket>`, and the file is
served at `data/serve/<key>.<hash>.json`. Since the name carries the hash, the bytes at a URL
never change.

**Indexed families (ADR-117).** A family with many small, rarely read files is not named in the
manifest. Its files are named, by hash, in one small index per partition prefix —
`skill_cohort_index/<POS>` → `{family: "skill_cohort_index", indexes: "skill_cohort", partition,
files: {"<POS>.<metric_id>": hash}}` — which the manifest names; each file is served at
`data/serve/<indexes>/<key>.<hash>.json` and verified against the index's hash. The validator
re-derives every index and every indexed file like any other, and the page's cache pruner keeps
the files a cached index of the current deploy names.

### 21.3 Families

| family | source | partition | fields |
|---|---|---|---|
| `tiers`, `arbitrage`, `ros_tiers` | same | block | all |
| `inseason_opportunity` | same | block | all; copied ROS fields joined (21.4) |
| `inseason_opportunity_cohort` | `inseason_opportunity` | block | `league_preset_id`, `scoring_preset`, `player_id`, `position`, `add_count`, `drop_count`, `snap_share_last3`, `target_share_last3` |
| `weekly_projections` | same | scoring | all |
| `weekly_context` | same | whole | all (ADR-099; read with the Start/Sit tab and a card's "This week" block) |
| `player_status`, `team_matchups`, `behavior_trend_series`, `player_headshots`, `player_usage` | same | whole | all |
| `player_usage_cohort` | `player_usage` | whole | `player_id`, `position`, `touchdown_points_share`, `pass_epa_per_dropback` |
| `player_availability` (ADR-101) | `player_status` | whole | `season`, `player_id`, `roster_status`, `sleeper_status`, `injury_status`, `injury_body_part`, `observed_at_utc`, `quality_flags`, `availability_override`, and (ADR-102) `current_team`, `employment_status`, `employment_source` |
| `season_actuals` (ADR-105) | same | scoring | `season`, `through_week`, `scoring_preset`, `player_id`, `position`, `games_played`, `points`, `points_per_game`, `season_position_rank` (no names: every player a page shows already has one from his board row) |
| `skill_tree` (ADR-107) | `player_skill_tree` | bucket (the card's FNV-1a, `skill_tree/NN`) | all (§25) |
| `skill_tree_definitions` (ADR-107) | same | position (`skill_tree_definitions/QB`…) | all (§25) |
| `skill_cohort` (ADR-117, indexed) | `player_skill_tree`, readings with a value (`ranked`, `below_minimum`, `small_cohort`) and no `source_season` | position × metric (`skill_cohort/RB.yards_per_carry`…) | `build_id`, `season`, `through_week`, `player_id`, `position`, `metric_id`, `state`, `value`, `numerator`, `denominator`, `rank`, `percentile`, `cohort_size`, `games` (§25.5) |
| `skill_cohort_index` (ADR-117) | the `skill_cohort` files | position | the files' hashes |
| `players` | every artifact with names (the boards first; `player_skill_tree` last, ADR-117, so every Skill Tree cohort member has a name) | whole | `player_id` → `display_name` |
| `card` | tiers, arbitrage, market trend series (block); projections, weekly projections (scoring); player status, headshots, usage, behaviour series (whole); ROS, Opportunity (block) | block × bucket | every field of every row of those artifacts whose player falls in the bucket |

`projections` and `market_trend_series` are served only inside card shards: nothing but a card
reads them. A player's bucket is FNV-1a (32-bit) over the UTF-8 bytes of `player_id`, modulo
`card_buckets`; the Python and TypeScript implementations share a test vector.

**`player_status` 1.1 (ADR-101).** Additive `availability_override`: null, or the reviewed
season-ending entry from `config/availability-overrides.yaml` in force for the build —
`{horizon: "season", summary, source_urls[], reviewed_at, expires_at}`. Its CSV columns are
`availability_override_horizon`, `_summary`, `_source_urls`, `_reviewed_at` and `_expires_at`
(`PLAYER_STATUS_CSV_COLUMNS`). The field is evidence for the browser's availability policy and
never a model input; after the draft anchor the artifact's population is every rostered
QB/RB/WR/TE (practice squad, released and retired excepted), plus the draft board, plus any
override id. Status joins every other artifact by canonical `player_id`; the draft and ROS
builds' `build_id`s legitimately differ and are never compared.

The Trade tab (ADR-100) adds **no family and no field**: it reads `ros_tiers/<block>` — every
value it needs (`ros_expected_vorp`, the five VORP quantiles, `ros_expected_points`,
`remaining_horizon_weeks`, `long_absence`, `current_status`) is already in that slice. Its
outputs are computed in the browser and never published, so they have no artifact contract;
their method is versioned in the ADR (`trade_targets_v1`, `ros_package_quantiles_v1`) and its
URL state in docs/UX_SPEC.md §6A.12.3.

### 21.4 A table

A slice is one table; a card shard is one table per artifact under `sections`. A table is
column-major and decodes to records by these rules, in this order:

| key | rule |
|---|---|
| `count`, `fields` | the number of records, and every field in the source record's order |
| `absent` | field → rows that **do not carry the key at all** (distinct from a null) |
| `nested` | field → the key tree every row's object shares; each leaf is the column or constant `<field>.<key>…` |
| `constants` | field or leaf path → the one value every row holds |
| `envelope` | fields every row takes from the manifest's envelope of the source artifact (`build_id`) — so an unchanged slice keeps its hash across builds |
| `names` | the field (`display_name`) every row takes from `players` by `player_id`; present only when every row agrees with the dictionary |
| `columns` | field or leaf path → one value per row |
| `join` | rows marked `1` in `rows` take every listed field from the row of the same player in the named family's table of the same partition |

The Opportunity join lists every field the two artifacts share except keys, identity and each
side's own constants and flags. A row joins only if all of them are equal to its ROS row;
otherwise it carries its own. The `cross_artifact.intrinsic_firewall` check still runs on the
full artifacts, and 21.1's decode proof makes it hold for the served values too.

### 21.5 Caching and freshness

The page keeps every served file it reads in the Cache API and re-verifies its digest on every
read; a mismatch drops the copy (cached) or fails the request (network). Only the current
manifest decides which files are current, so a file from an older deploy is never shown after a
newer manifest has been read. Files the manifest no longer names are pruned. There is no service
worker.

### 21.6 Precision policy — published precision, preserved exactly

The served layout rounds nothing. Every number is the artifact's own double, written with the
same shortest round-trip representation, and 21.1's byte-exact decode enforces it. The table
records what that precision is and what the page prints, so a future change can see the margin:

| artifact | fields | published | printed |
|---|---|---|---|
| `tiers`, `projections` | VORP and point quantiles, expected points, uncertainty | ≤ 4 dp | 1 dp |
| `ros_tiers`, `inseason_opportunity` | ROS VORP and point quantiles, expected points and games, uncertainty | ≤ 4 dp | 1 dp |
| `ros_tiers` | points to date | ≤ 2 dp | 1 dp |
| `inseason_opportunity` | `snap_share_last3`, `target_share_last3` | full double (≤ 19 dp) | whole percent; the view's CSV export writes the value itself |
| `weekly_projections` | quantiles, drivers, explanation accounts, implied points / lines, opponent index | 2 dp / 1 dp / 3 dp | 1 dp, signed 1 dp |
| `weekly_context` | lines / implied points, shares, forecast values | 1–2 dp, ≤ 4 dp, 1 dp | 1 dp, whole percent, whole mph and °F |
| `arbitrage` | ADP, rank gap, score / trend / regional value gap | 2 dp / 4 dp / 6 dp | 1 dp, signed 1 dp |
| `player_usage` | shares, points, counts, touchdown share, EPA; `drive_breadth` gap / expected drives / weekly and change shares | 2–4 dp; 1 dp / 3 dp / 3 dp | whole percent, 1 dp, integers, 2 dp; whole percent and signed whole points (`+4 pts`, `level`) / 1 dp in the sentence |
| `behavior_trend_series` | span, add and net trend | 4 dp | "over N days/hours", 1 dp or whole per day |
| `market_trend_series` | point ADP, trend | 2 dp, 4 dp | 1 dp |
| `team_matchups` | lines, implied points | 1 dp, 2 dp | 1 dp |

Rounding the two full-precision shares was measured and declined: every budget is met without it,
and rounding would change the Opportunity view's CSV export and could create ties inside a card's
cohort percentile — both changes to what a reader sees.


## 22. Employment and drive breadth — 2026-10-06 (ADR-102, ADR-103, ADR-104)

### 22.1 `player_status` 1.2 — who employs him now

Additive. `employment_status` is `signed | unsigned | retired | unknown` (null when the build
computed no reading), `employment_source` is `nflverse_roster | sleeper` (null when unknown),
`employment_observed_at_utc` is when the deciding source was observed (the build time for the
roster file, the capture time for Sleeper). Rule `employment_evidence_v1`: the current-season
roster with a code other than `CUT`/`RET`; then `RET`; then, off the roster or `CUT`, a Sleeper
record ≤ 48 h old joined nflverse-first (a club → signed, no club and `Active` → unsigned);
otherwise unknown. **`current_team` is the employing club or null — never a previous club.**
The CSV appends the three columns. Validator `player_status.employment_inconsistent`: unsigned
or retired with a club, signed without one, a reading without a source (or a source without a
reading), unsigned on anything but Sleeper evidence.

After the draft anchor the status population adds verified off-roster players (unsigned, and
signings only Sleeper reports). Identity for them comes from the previous season's roster as
identity only (`identity_spine`). Portraits follow their own population (ADR-117, §17.1): every
card surface, not the status population.

### 22.2 `inseason_opportunity_record` 1.2 — model coverage

Additive `employment_status` (as above) and `model_coverage`: `projected` — every intrinsic
column the model's, copied as before — or `unprojected`: a verified off-roster player who clears
the 500-add surface bar and has no board row. On an unprojected row `ros_fair_rank`,
`ros_position_rank`, `ros_expected_vorp`, `ros_vorp_p50`, `ros_expected_points`,
`ros_expected_games`, `ros_uncertainty` and `ros_tier` are null (the schema now admits null
for the first four; nothing else may be null). Validator
`opportunity.unprojected_row_carries_a_value`: an unprojected row carries any value, is not a
declared surfaced row, has no verified employment, or is unsigned with a team; a projected row
lacks a value. The surfaced-rank check skips unprojected rows; the cross-artifact firewall
check is unchanged (an unprojected row is an absent-from-`ros_tiers` surfaced row). The browser
keeps unprojected rows apart (`UnprojectedRecord`): no ordering, chart or filter meets one.

### 22.3 `player_usage` 1.2 — `drive_breadth`

Optional block (1.1 added it, ADR-103; 1.2 is `drive_breadth_v2`, ADR-104), null when
play-by-play was unavailable or the position has no variant:

| field | meaning |
|---|---|
| `method_version` | `drive_breadth_v2` |
| `metric` | `designed_runs` (QB) · `backfield` (RB) · `targets` (WR) · `open_field_targets` (TE) |
| `window_rule` | 4 — his latest completed appearances |
| `appearances`, `first_week`, `last_week` | the window actually used (played weeks ≤ the cutoff) |
| `eligible_drives` | Σ D — team drives with an eligible slot in those games |
| `reached_drives` | Σ A — drives holding at least one of his opportunities |
| `expected_drives` | Σ E — the uniform-allocation reference, computed per game (3 dp) |
| `opportunities` | Σ K |
| `breadth_gap_pp` | `100 × (Σ A − Σ E) / Σ D`, 1 dp; null when Σ D = 0 |
| `displayable`, `withheld_reason` | the provisional display rule (≥ 3 appearances, ≥ 20 drives, ≥ 6 opportunities) and the first minimum missed |
| `compares_with_random` | whether the card compares him with random (notch and gap line): false for QB, whose designed-run comparison failed the publication rule (ADR-104) |
| `weeks` | the rail: one entry per played week ≤ the cutoff with play-by-play — `week`, `eligible_drives` (D), `reached_drives` (A), `drive_share` (A / D, 3 dp), `expected_share` (E / D, 3 dp); shares null when D = 0 |
| `change` | `role_change_v1` on `drive_share` (the rails' shape): latest appearance against every earlier one, pooled (Σ A / Σ D), 3 dp; null when his latest appearance has no play-by-play or no eligible drive |

Validator `player_usage.drive_breadth_arithmetic` recomputes the gap from the counts (±0.06),
re-applies the minimums, refuses counts out of range, checks every week's share against its own
counts and that only played weeks appear, that the change starts from its own latest week and
is the difference of its own halves, and that `compares_with_random` matches the metric.
`ros_build_metadata.signals.drive_breadth` carries `method_version`, `status`
(`published | unavailable`), the window and minimums, each position's displayed quartiles on
this build (`position_reference`, no longer printed on the card) and the statement printed in
the Data view. Play-by-play itself never reaches the browser.

## 23. Season-to-date actuals — 2026-10-09 (ADR-105)

### 23.1 `season_actuals_record` 1.0 — `season_actuals.json` / `.csv`

One record per player per scoring preset, `season_actuals_v1`. Sorted by `scoring_preset`,
`position`, `season_position_rank` (nulls last), `player_id`. Observed facts, read by no model.

| field | meaning |
|---|---|
| `through_week` | the board's cutoff; only REG weeks `1..through_week` inside the fantasy horizon count |
| `scoring_preset` | STD / HALF / PPR; a rank can change with the preset, never with league size |
| `player_id`, `display_name` | canonical `gsis:` id; a traded player is one record |
| `position` | the standing he is ranked in: the RoS snapshot's position, then the identity registry's, then box score, then snap row |
| `games_played` | weeks with a weekly stats row **or** ≥ 1 offensive snap (the usage layer's appearance). Byes and missed weeks are not games. The model's `games_to_date` counts stats rows only |
| `points` | scoring-engine total, rounded to 0.01 (exact for every declared rule); zero and negative totals are legitimate; 0 with 0 games = no appearance |
| `points_per_game` | `round(points / games_played, 2)`; null exactly when `games_played` is 0 |
| `season_position_rank` | competition rank (1, 2, 2, 4) of `points` among every player at the position with `games_played ≥ 1`; null exactly when `games_played` is 0 |

**Population.** Every QB/RB/WR/TE with an appearance through the cutoff, whichever board
publishes him (or none), plus every RoS/Opportunity/weekly board player with no appearance (a
known zero). Snap rows without a canonical id are excluded and counted.

**Validator.** `season_actuals.records_consistent` re-derives every rate and every rank from the
artifact's own rows and requires one position and one games count per player across presets;
`season_actuals.agrees_with_boards` requires a record for every board player, the board's
position, `points` within 0.0051 of `ros_tiers.points_to_date` and of the usage layer's
`fantasy_points_to_date`, `games_played` equal to the usage layer's `appearances` and at least
the model's stats-row games; `ros_build_metadata.season_actuals` must describe the artifact
(status, record count, cutoff, per-position population).

### 23.2 `ros_build_metadata.season_actuals`

`rule` (`version`, `points_decimals`, `rank_method`, `scoring_engine_version`), `status`
(`published | withheld`), `withheld_reason`, `season`, `through_week`, `weeks`, `horizon`,
`scoring_presets`, `definitions` (the sentences every surface prints: `appearance`, `points`,
`points_per_game`, `season_rank`, `comparison`, `model_difference`), `records`, `population`
(ranked players per position — the denominator of a season rank) and `coverage`
(`weeks_checked`, `scheduled_team_weeks`, `weekly_stats_missing_team_weeks`,
`snap_counts_missing_team_weeks`, `snap_only_appearances`, `unbridged_snap_rows`). Optional and
additive; absent, null or `withheld` all mean "actuals unavailable" to the page.

**Withholding.** If any scheduled team-week through the cutoff is missing from the weekly rows
or the snap counts, no record is published and `status` is `withheld` with the missing clubs
named: a rank over a silently smaller population is the failure this contract exists to refuse.

### 23.3 The in-season CSVs

`ros_tiers.csv` and `inseason_opportunity.csv` append, after every schema column,
`season_position_rank`, `season_points`, `season_games_played`, `season_points_per_game`,
joined from `season_actuals.json` by `(scoring_preset, player_id)` — empty when the build
published none for him. The JSON records are unchanged. `artifact.csv_header_mismatch` expects
the appended header and `artifact.csv_actuals_agree` proves the cells copy the artifact. The
browser's filtered RoS and Opportunity exports append the same four names with the same values,
then `ros_vs_season_places`: `season_position_rank` minus the row's `ros_position_rank`
(positive when the RoS rank is the better place), empty when either is missing. It is the
tables' `RoS vs Szn` column. The full CSVs do not repeat it, since they carry both ranks.

## 24. Saved leagues in the browser — `jeisey-tiers.my-leagues` v1 (ADR-106)

This is not a published artifact. Nothing in the build writes it, and no schema in `schemas/`
covers it. It is the one document the site keeps in the reader's own browser, and it is versioned
like an artifact, because a later build must read what an earlier one saved. The code is
`web/src/data/leagueContract.ts`. Its tests are in `web/tests/leagues-storage.test.ts`.

* **Key.** `localStorage["jeisey-tiers:my-leagues@<base path>"]`, plus `…:backup` for a
  payload set aside: `{savedAt, reason, raw}`.
* **Document.** `{format: "jeisey-tiers.my-leagues", version: 1, revision, activeId, leagues}`.
  `revision` counts writes, and `activeId` names the league the last tab opened.
* **League.** `{id, name, season, scoring, teams, slots, roster, prefs, rev, updatedAt}`:

  | field | values |
  |---|---|
  | `id` | `lg-` plus 4–16 lowercase letters or digits, unique |
  | `name` | text, read back trimmed to at most 40 characters ("League" when empty) |
  | `season` | an integer from 2000 to 2100 |
  | `scoring` | `std`, `half` or `ppr` |
  | `teams` | 10, 12 or 14 |
  | `slots` | a count per group within ADR-106's bounds: QB 1–2, RB 1–4, WR 1–4, TE 0–2, FLEX 0–3, BN 0–10, IR 0–4 |
  | `roster` | per group, an array of exactly `slots[group]` entries, each a canonical player id or `null` |
  | `prefs` | `{risingStars: boolean, mode: "q50" \| "q10" \| "q90"}` (defaulted when absent) |
  | `rev` | a non-negative integer, raised on every write of that league (0 when absent) |
  | `updatedAt` | the time of that write, as an ISO 8601 string (kept as text, empty when absent) |
* **Roster ids.**
  * The id pattern is `namespace:value`, with team units (`dst:`) refused.
  * No id may appear twice in one league; the same id in two leagues is allowed.
  * No name, projection, value or status is stored. Every one is read from the current build by
    id on each visit.
* **Reading.** There are at most 3 leagues, and validation is strict. A league that fails is set
  aside with its problem and its raw payload backed up, never repaired by guessing. Four results:
  * **empty**;
  * **ok**;
  * **future** — a `version` above 1. The page is read-only, and nothing is ever written over it;
  * **malformed** — not JSON, the wrong `format`, or not a document.

  Migrations are a registry keyed by the version they upgrade from. Version 1 has none.
* **Writing.** Only on a reader's edit. The store re-reads the key first and refuses an edit to a
  league whose `rev` has moved since that edit was made.
* **Never.** The document is never sent over the network, never placed in a URL, and never read
  by the build.

## 25. The Skill Tree — 2026-10-14 (ADR-107)

Descriptive enrichment, read by nothing: no model, board, rank, tier or decision imports or
reads these artifacts (an import firewall test enforces it in Python and TypeScript). Built by
`ffdraft.signals.skilltree` (`skill_tree_v1`) during `build-ros`, after every board, from the
frames the build already loaded; scoring- and league-independent, so published once.

### 25.1 `player_skill_metric` 1.1 — `player_skill_tree.json`

One record per player per metric of his position's tree, plus one `appearances` record per
population player; a player with no appearance has only that record. Sorted by `position`,
`player_id`, `metric_id`; keyed by `build_id`, `player_id`, `metric_id`. No CSV.

| field | meaning |
|---|---|
| `season`, `through_week` | the board's season and cutoff: REG weeks `1..through_week` only |
| `player_id`, `position` | canonical `gsis:` id; the board's position (as `season_actuals_v1` assigns it), which picks the tree and the cohort |
| `display_name` (1.1, ADR-117) | his name by `season_actuals`' rule (the boards', then the identity registry's, then his latest box-score or snap row's); the served dictionary takes it last, and the bucket slices leave it out. `player_skill_tree.actuals_disagree` holds it equal to `season_actuals.display_name` |
| `metric_id` | a metric in `skill_tree_definitions` for that position, or `appearances` |
| `state` | `ranked` · `below_minimum` · `small_cohort` · `no_opportunity` · `not_covered` · `unavailable` · `no_appearances` (presence record only) |
| `value` | the published reading, rounded to the definition's `decimals`; null exactly for `no_opportunity`, `not_covered`, `unavailable` |
| `numerator`, `denominator` | the pooled sample (integers, or three places for EPA and yards); null where the definition has none |
| `rank`, `percentile`, `cohort_size` | competition rank and percentile among the metric's position cohort, computed on published values; non-null exactly when `state` is `ranked` |
| `games` | his appearances (a weekly stats row or an offensive snap) — equal to `season_actuals.games_played` |
| `source_season` | the combine year for `combine_forty`, else null |
| `reason` | why a reading is not covered or unavailable (a code with a sentence in the metadata), or `tested_as:<POS>` for a combine time ranked among another combine position |

A zero is a value (`0` targets is `ranked`), never a missing reading; a missing reading is never
0. Percentile = 100 × (players strictly behind + (ties − 1) / 2) ÷ (cohort − 1); a cohort below
5 publishes values and no ranks.

### 25.2 `skill_tree_definition` 1.0 — `skill_tree_definitions.json`

One record per position × metric: `role` (`presence`, `node`, `detail`, `archive`), `branch_id`,
`branch_label`, `branch_order`, `order`, `parent_metric_id`, `label`, `short_label`, `kind`
(`volume`, `share`, `rate`, `context`), `direction` (`higher`, `lower`, `neutral`), `unit`,
`decimals`, `source_id`, `source_label`, `source_fields`, `formula`, `numerator_label`,
`denominator_label`, `minimum`, `minimum_unit`, `cohort_rule`, `definition`, `interpretation`,
`limitations`, `window` and this build's `source_status`. Every word the card prints about a
metric comes from here; every published string is in the site's core font subset (a test
holds it), so opening a detail never downloads a second font file.

### 25.3 `ros_build_metadata.skill_tree`

`method_version`, `status` (`published` · `failed`), `season`, `through_week`, `window`,
`records`, `players`, `players_without_appearance`, `population` (appearing players per
position), `minimum_cohort`, `ngs_published`, `sources` (per source: `status`, `reason`, and
file-level detail — play-by-play plays, Next Gen Stats last week and summary rows per file,
combine testers per combine position), `diagnostics` (games without a snap row, players on two
clubs, unbridged snap rows, NGS volume mismatches, NGS-covered and combine-linked players),
`reasons` (the sentence for each reason code **this build uses**, and no other: the manifest
carries the block on every first visit) and `statement`. Optional and additive: absent or null
means the build published no tree and the card has no Skill tree section.

### 25.4 Validator and gates

`artifacts/skilltree_checks.py`, wired into `validate-artifacts`, critical on failure:
`player_skill_tree.state_inconsistent` (each state's value, sample, rank and reason fields),
`.duplicate_reading`, `.undefined_metric` (a definition for every reading, none outside its
position's tree), `.incomplete_tree` (an appearing player has every metric of his tree),
`.rank_rederivation` (every rank, percentile and cohort size re-derived from the artifact's own
rows), `.rate_arithmetic` (a rate equals numerator ÷ denominator at its published precision),
`.actuals_disagree` (`games` and position equal to `season_actuals`), `.usage_disagree`
(targets, carries and attempts equal to `player_usage`), `.half_published` (both artifacts or
neither), `skill_tree_definitions.inconsistent`, and `ros_build_metadata.skill_tree_mismatch` /
`_undescribed` (status, record count, cutoff, population, and a sentence for every published
reason). Source gates (ADR-107): a scheduled
team-week missing from the weekly stats or snap counts, or a completed game missing from
play-by-play, makes that source's readings `unavailable` for the build; Next Gen Stats is used
only when its REG weeks end exactly at the cutoff and a player's NGS volume is within one of his
official volume. A builder failure publishes no tree and a warning; every board is unaffected.

### 25.5 Serving

`skill_tree/<bucket>` and `skill_tree_definitions/<position>` are content-addressed slices like
every other (§21), hash-verified and cached by the page. Neither is in a card shard or in any
view's `requiredKeys`: opening a card fetches none of them. Showing the tree fetches one
definitions file and one bucket shard; the page re-renders nothing else when they arrive (the
store's Skill Tree families do not notify its subscribers).

**Comparison cohorts (ADR-117).** `skill_cohort/<POS>.<metric_id>` is one metric's whole positional
cohort — every reading of that position and metric with a value, ranked or not — named in the
position's `skill_cohort_index/<POS>` (§21.2). Opening a KPI comparison fetches that index and the
one slice; nothing else, never on tree open. Archive readings are not served: a combine time ranks
among historical testers, whose rows the build does not publish. Members are named through the
player dictionary (`player_skill_tree`'s own `display_name` its lowest-precedence source). The
serving validator requires
each slice to be exactly the tree's cohort readings for its position and metric, players unique,
one build and cutoff (the tree's), each ranked row's `cohort_size` the ranked count, ranks and
percentiles re-derived by the validator's own `rederive_ranks` (not the builder's function), and a
dictionary name for every member.

**Percentile audit (ADR-117).** The convention above is unchanged and implemented correctly; the
rank re-derivation in `player_skill_tree.rank_rederivation` now uses `rederive_ranks` (pairwise
counts over published decimals, exact rationals, agreement within half a published unit), so the
builder's `percentile_ranks` no longer checks itself. Regression fixtures: the published RB yards-
per-carry cohorts of 2026-10-28 (Pierce 60th of 60, 0.0) and 2026-11-06 (65th of 66, 1.5).

## 26. Win My Matchup's entered opponents — `jeisey-tiers.win-my-matchup` v1 (ADR-110)

This is not a published artifact either. It is the second document the site keeps in the
reader's browser, separate from §24 so that neither contract migrates the other. The code is
`web/src/data/wmmContract.ts` and `wmmStore.ts`, tested in `web/tests/wmm-storage.test.ts`.

* **Key.** `localStorage["jeisey-tiers:win-my-matchup@<base path>"]`, plus `…:backup`
  (`{savedAt, reason, raw}`), as §24.
* **Document.** `{format: "jeisey-tiers.win-my-matchup", version: 1, revision, entries, prefs}`.
  `prefs` maps a league id to `{yolo: boolean}`, for at most 6 leagues; YOLO is off when absent.
* **Entry.** One per league, season and week:
  `{leagueId, season, week, opponent, confirmedEmpty, countZero, finals, marks, rev, updatedAt}`.

  | field | values |
  |---|---|
  | `leagueId` | a §24 league id |
  | `season` · `week` | integers, 2000–2100 · 1–25 |
  | `opponent` | `{name, starters, others}`. `name` is text of at most 40 characters. `starters` has, per starter group (QB, RB, WR, TE, FLEX), an array within §24's slot bounds, each entry a canonical id or `null`. `others` is the bench and IR: at most 14 ids, used only to exclude known-owned players |
  | `confirmedEmpty` | `{mine, theirs}`: slot keys such as `TE:0` or `FLEX:1` that the reader chose to leave empty, scoring 0 |
  | `countZero` | at most 30 ids the reader chose to count as 0 if started (out, doubtful or unavailable) |
  | `finals` | at most 30 `id → points` pairs: confirmed final fantasy points, \|points\| ≤ 100, kept to two decimals |
  | `marks` | at most 24 `id → "available" \| "unavailable"` pairs: waiver availability the reader checked in their own league |
  | `rev` · `updatedAt` | as §24 |

  No id may appear twice in one entry's opponent. Names, projections, results and win
  probabilities are never stored.
* **Bounds.** Each league keeps its four latest weeks and the document its twelve latest
  entries, newest first by season, week and `updatedAt`, so whatever is dropped is the oldest.
* **Reading.** The same four results as §24: empty, ok, future (read-only) and malformed (backed
  up). An entry that fails validation, or repeats another's league-season-week key, is set aside
  with its problem, never repaired. Migrations are keyed by the version they upgrade from;
  version 1 has none.
* **Writing.** Only on a reader's edit, with §24's revision check. Opening the tab, simulating or
  changing weeks writes nothing. An untouched week creates no entry. *Reuse that opponent's
  lineup* copies the opponent only, never confirmations, finals or marks.
* **Never.** The document is never sent over the network, never placed in a URL, and never read
  by the build.
* **URL.** The only shared state is `panel=wmm`, appended to `PARAM_ORDER` after every older
  parameter. It selects the tool inside My Leagues, and `lineup` is the default and is omitted.
  An older link without it opens the Lineup tool, as before.

## 27. ESPN roster and start percentages — 2026-10-17 (ADR-112)

Two in-season artifacts and one metadata block, written by `run_ros_build` after the
Opportunity Board (`src/ffdraft/ownership/publish.py`). Both are preset-independent (one record
per player), carry no CSV, and are read by no model. Schemas:
`schemas/espn_ownership_record.schema.json` and `schemas/espn_ownership_series.schema.json`,
both 1.0.

### 27.1 `espn_ownership.json` — the latest reading (`espn_ownership_v1`)

One record per Opportunity Board player, so that an absence is a stated state rather than a
missing row read as zero.

| field | meaning |
|---|---|
| `player_id`, `position`, `espn_id` | the canonical player and his verified registry `espn_id` (null when none) |
| `reading_state` | `observed` · `stale` · `not_published` · `invalid` · `no_espn_id` · `ambiguous_espn_id` |
| `observed_at_utc` | **our** retrieval instant of the capture the reading came from |
| `espn_updated_at_utc` | ESPN's own `ownership.date` stamp; meaning not stated by ESPN |
| `espn_current_period` | the scoring period ESPN reported as current at retrieval: context, not the week counted |
| `percent_rostered` | percent of ESPN leagues, 0–100; non-null exactly when `observed` or `stale` |
| `start_state`, `percent_started` | independent of the roster reading; `not_published` is unknown, never 0 |
| `rostered_change_1d`, `rostered_change_7d` | `{state, change_pp, baseline_percent_rostered, baseline_observed_at_utc, span_hours}` |

**Definitions.**

* *Stale.* The newest capture is more than 36 h older than the build. Its values are published
  as-is under `stale` and pass no filter.
* *Change.* `percent_rostered − baseline_percent_rostered`, in **percentage points** rounded to
  2 decimals. The baseline is the retained capture whose age before the latest lies inside
  18–30 h (1-day) or 156–180 h (7-day) and is nearest 24 h / 168 h, the earlier one on a tie.
* *Change states.*
  * `measured`
  * `no_current_reading`: no current roster reading.
  * `insufficient_history`: no capture inside the window.
  * `no_baseline_reading`: the baseline capture did not carry him.
  * `incomparable`: the league type changed.
* *Never published.* No start-share change, no started-among-rostered ratio, no roster-minus-start
  gap, no relative growth, and no blend with a Sleeper count or a model value.

### 27.2 `espn_ownership_series.json` — the bounded history

One record per board player with at least one retained point inside the trailing 28 days
(one season). It carries `window_days`, `captures_in_window` (every retained capture in the
window, whether or not it carried him), `observations` (`= len(points)`), `span_hours`, and
`points[]`. Each point is `{observed_at_utc, espn_updated_at_utc, espn_current_period,
percent_rostered, percent_started}`.

* There is one point per retained capture that carried him, with strictly ascending instants.
* A day with no capture, or a capture without him, produces **no point**. A reused capture is
  never duplicated.
* A change of `espn_current_period` between consecutive points is a week boundary.

### 27.3 `ros_build_metadata.espn_ownership`

`{rule_version, status, reason, source_id, rule, latest_snapshot_key, latest_observed_at_utc,
latest_age_hours, stale, espn_current_period, captures_in_window, capture_times_utc,
skipped_captures, baseline_1d_observed_at_utc, baseline_7d_observed_at_utc, espn_universe_rows,
espn_rows_matched, espn_rows_not_on_board, players, series_players, reading_states,
start_states, change_states, attribution, population_statement, start_context_statement}`.

`status` is one of:

* `published`: both artifacts were written.
* `unavailable`: no capture in the window, no store, or no registry. Neither artifact is written.
* `failed`: the step raised. Neither artifact is written.

Absent or null is an older bundle. The page then shows no ESPN reading, and it disables the
ESPN filter with a sentence saying why.

### 27.4 Validation

* **Per artifact** (`src/ffdraft/artifacts/ownership_checks.py`):
  * a state agrees with its values;
  * a change is exactly the difference;
  * a span lies inside its window and matches its instants;
  * no instant postdates the envelope;
  * a series ascends with unique instants, counts its points, and stays inside 28 days.
* **Across artifacts:** ESPN players equal the Opportunity Board's, and each series' newest point
  is the summary's capture with the same values.
* Each check is negative-controlled in `tests/contract/test_ownership_validation.py`.

### 27.5 Serving and export

* `espn_ownership/all` is read by the Opportunity view. The record also rides in each card
  shard.
* `espn_ownership_series/NN` is split by the card's FNV-1a bucket, never required by a view or a
  card open, and fetched on activation of the card's In-season usage section.
* The Opportunity filtered CSV appends `espn_reading`, `espn_percent_rostered`,
  `espn_start_reading`, `espn_percent_started`, `espn_rostered_change_7d_pp`,
  `espn_rostered_change_7d_reading`, `espn_rostered_change_7d_since_utc`,
  `espn_rostered_change_7d_span_hours`, `espn_rostered_change_1d_pp`,
  `espn_rostered_change_1d_reading`, `espn_observed_at_utc` and `espn_current_period` after
  every earlier column.
* URL state: `espn=lt10|lt25|lt50|lt75` (All omitted), and `opportunity=espn|espn7`.

### 27.6 The private retained capture

`ownership/espn_fantasy_ownership/{season}/{YYYY-MM-DDTHH-MM-SSZ}/` holds
`ownership.normalized.json.gz` (canonical JSON, `mtime=0`) and `manifest.json`. The manifest
records:

* the request (URL, view, league default, filter, `scoring_period_requested: null`, ESPN's
  count header, rows, wire and decoded bytes, duration, attempts);
* `espn_current_period`;
* coverage;
* the range of ESPN's stamps;
* the content hash and row count;
* the adapter and policy versions;
* the git sha;
* the retrieval instant.

Rows are `{source_id, external_player_id, position_id, full_name (diagnostics only),
percent_rostered, percent_started, espn_percent_change, league_type, source_updated_at_utc,
snapshot_at_utc, quality_flags}`.

## 28. Recent form and breakout categories — 2026-10-21 (ADR-113)

### 28.1 `recent_form_record` 1.0 — `recent_form.json`

One record per player per scoring preset, `recent_form_v1` + `breakout_v1`. Sorted by
`scoring_preset`, `position`, `player_id`. Observed facts and fixed thresholds; read by no model.
No CSV (the Opportunity Board's filtered export writes the selected window).

| field | meaning |
|---|---|
| `through_week`, `season` | the board's cutoff; identical to `season_actuals` |
| `scoring_preset`, `player_id`, `display_name`, `position` | `position` is season actuals' — the standing he is ranked in |
| `season_rank` | `season_actuals.season_position_rank` for the same preset, copied so a category re-derives from the record alone |
| `span_status` | one letter per `ros_build_metadata.recent_form.span_weeks` entry (the last ≤ 6 completed weeks): `P` played (stats row or offensive snap — zero and negative games included), `B` his team had no game, `D` his team played and he did not appear. A week's team is his own that week, else his latest club before it, else his next |
| `span_points` | points each span week, 0.01 precise; null exactly when not `P` |
| `span_ranks` | weekly positional competition rank among every player at the position who appeared that week; null exactly when not `P` |
| `windows."1"…"6"` | for Last 1, 2, 3, 4, 6: `games`, `points` (0 with 0 games), `points_per_game` (null with 0 games), `rank` (competition rank of `points` among every player at the position with a game in the window; null with 0 games), `prior_games` (his appearances before the window's first week), `breakout` |
| `windows.*.breakout` | `category` (`takeover`, `sneaking`, `eyebrow`, `none`, `insufficient`), `reason` (the deciding predicate, ADR-113 rule table), `games` (evidence weeks, ascending), `streak` (consecutive strong appearances from the latest, capped at 3; null if not examined), `role` (each of the position's measures over the evidence games of the last role check: `metric`, `games`, `level`, `baseline`, `baseline_games`, `passed` = `substantial` / `increase` / null; null when no role check was needed) |

**Population.** Every QB/RB/WR/TE with an appearance in the span, plus every RoS/Opportunity/weekly
board player that season actuals publishes (a board player with no appearance in the span has
`games` 0 and no rank in every window).

**Validator.** `recent_form.shape` (span arrays align with the status; a window has a rank and rate
exactly when it has a game), `recent_form.arithmetic` (a window's games and points are the span
weeks it covers), `recent_form.rank_not_rederivable` (every weekly and window rank is the
competition rank of the published points over the published population),
`recent_form.category_not_rederivable` (from `ros_build_metadata`: every category and reason
re-derived, independently of the builder, from the record's evidence and the published
thresholds), `recent_form.disagrees_with_season_actuals` (same position and season rank; while
the span is the whole season, the six-week totals equal the season totals) and
`ros_build_metadata.recent_form_mismatch` (status, record count, cutoff, span length and per-window
population describe the artifact).

### 28.2 `ros_build_metadata.recent_form`

`rule` (`version` `recent_form_v1`, `windows`, `default_window` 3, `points_decimals`,
`rank_method`, `scoring_engine_version`), `breakout_rule` (`version` `breakout_v1`, `bands`,
`min_gain_places`, `min_gain_percent`, `min_prior_games`, `max_missed_after_latest`,
`takeover_games`, `sneaking_games`, and per position the `measures` with `averaging`,
`substantial`, `emerging`, `increase`), `status` (`published | withheld`), `withheld_reason`,
`season`, `through_week`, `span_weeks`, `windows` (each window's `requested`, `first_week`,
`last_week`, `weeks` — the real calendar span), `scoring_presets`, `definitions` (the sentences
the page prints), `records`, `population` (window → position → players ranked) and `categories`
(preset → window → category → records). Optional and additive; absent, null or `withheld` all
mean "recent form unavailable" to the page. Withheld whenever season actuals are.

### 28.3 Serving and export

Served as family `recent_form`, partitioned by scoring preset, every field but `schema_version`
and `display_name`. Fetched by the Opportunity Board only; no other view and no card shard
carries it. One slice serves every window, so a window switch reads the cached slice.

The Opportunity Board's filtered CSV appends, after every earlier column: `recent_window`
(`1`–`6`, or `season` with every other recent cell empty), `recent_first_week`,
`recent_last_week`, `recent_weeks`, `recent_position_rank`, `recent_points`,
`recent_games_played`, `recent_points_per_game`, `recent_vs_season_places` (season rank minus
recent rank, positive when the recent rank is better), `breakout_category` (`unavailable` when no
record), `breakout_reason`, `breakout_rule_version`, `breakout_games_weeks` (`6|7|8`) and
`breakout_role_passed` (`snap_share:substantial|target_share:increase`). The prebuilt
`inseason_opportunity.csv` carries no recent window; the page labels it *season only*.

## 29. Sleeper adds and drops, one side at a time — 2026-10-21 (ADR-114)

### 29.1 `inseason_opportunity_record` 1.3

| Field | Type | Meaning |
|---|---|---|
| `add_state`, `drop_state` | enum, required | `observed`, `not_in_feed`, `no_sleeper_id`, `ambiguous_sleeper_id`, `stale`, `unavailable` — how each Sleeper feed saw the player, independently |
| `add_count`, `drop_count` | integer \| null | Non-null **exactly** when that side is `observed` (a real zero is a count). Null — never 0 — otherwise |
| `add_count_max`, `drop_count_max` | integer \| null | Set **only** for `not_in_feed`: the feed's smallest count, an inclusive upper bound (each feed is a descending top-N list). One value per side per board, never above an observed count |
| `net_add_count` | integer \| null | Exact only: both sides `observed`. A one-sided net is a bound a consumer derives and labels (`≥ adds − drop_count_max`, `≤ add_count_max − drops`) |
| `add_rank`, `drop_rank` | integer \| null | Only for an observed side |
| `behavior_request_limit` | integer | The request; Sleeper caps each feed at 100 whatever is asked |

A 1.2 row has no states and wrote 0 for an absence; the page reads its 0-with-no-feed-rank as
`not_in_feed` with no bound. The validator check `opportunity.behavior_side_state` enforces every
rule in the table.

### 29.2 `behavior_trend_series` 2.0 (`behavior_trend_v2`)

* A point exists when **either** feed carried the player; `add_count`, `drop_count` and
  `net_add_count` are each nullable, and `net_add_count` is non-null only with both sides.
* New required fields: `add_observations`, `add_span_days` (the series `add_trend` is fitted over)
  and `net_observations`, `net_span_days` (`net_trend`'s). `observations` and `span_days` still
  describe all points. A slope needs two points of its own series.
* New flag: `one_sided_points`. `single_observation` now means fewer than two observed add counts.

### 29.3 Behaviour capture manifest 1.1 (private store)

Adds `coverage_rule` (`sleeper_top_n_v1`), `feed_ceiling` (100) and `feeds.{add,drop}` with
`status` (`ok` / `failed` / `empty`), `retrieved_at_utc`, `rows`, `floor`, `truncated` and
`error`. Retained rows are unchanged. A 1.0 manifest reads as both feeds `ok` at
`observed_at_utc`, with floors derived from its rows.

### 29.4 `ros_build_metadata.behavior`

Adds `coverage_rule`, `feed_ceiling`, `add_available`, `drop_available`, `add_feed_floor`,
`drop_feed_floor`, `add_retrieved_at_utc`, `drop_retrieved_at_utc`, and `coverage`
(`players`, `add_states`, `drop_states`, `net_exact`, over distinct published players). The
history block adds `players_with_net_trend` and `players_with_one_sided_points`.

### 29.5 CSV

The filtered Opportunity export keeps every earlier column in place — `add_count`, `drop_count`
and `net_add_count` are now blank, never 0, for an unobserved side or an inexact net — and
appends `add_state`, `drop_state`, `add_count_at_most`, `drop_count_at_most`,
`net_add_at_least`, `net_add_at_most`.

## 30. Insights — 2026-10-27 (ADR-116)

### 30.1 `insight_story` 1.0 — `insights.json`

One record per story per scoring preset, `insights_v1` + `insights_select_v1`. Sorted by
`scoring_preset`, `family`, `variant`, `family_rank`, `story_id`. Downstream only: read by no
model, value, rank, tier or decision tool. No CSV (a story is prose, a chart and its evidence;
every number it prints is already in its own artifact). Independent of league size.

| field | meaning |
|---|---|
| `season`, `through_week` | the completed-week cutoff every observed number covers; no partial current-week result is read |
| `target_week` | the upcoming week a `this_week` or `stash` story is about (the weekly projections' target week); null otherwise |
| `edition` | `{season}w{through_week:02d}`; shared links carry it |
| `scoring_preset`, `scoring_dependent` | false when nothing in the story depends on scoring (role battles): the story is then identical in every preset (validated) |
| `story_id` | `{family short}-{subject}`: `upside-`, `opening-`, `volume-`, `streak-`, `role-`, `pace-`; the subject is the player's GSIS digits, the absent teammate's for an opening, or `{team}-{room}` for a role battle. Unique per preset |
| `family`, `variant` | ADR-116's rule table: `volume_vs_results` (`lagging`, `shrinking`), `weekly_upside` (`ceiling`), `opportunity_opening` (`prospective`, `observed`), `role_battle` (`backfield`, `receiving`), `streak_watch` (`breakout`, `production_without_role`, `quiet_role_growth`), `pace_perspective` (`per_game_hidden`, `overlooked`) |
| `horizon` | `this_week` (withdrawn at kickoff), `stash` (his team is on a bye in the target week), `role_watch`, `season_view` |
| `nature` | `fact` (one striking observation) or `thesis` (several observations combined into a cautious reading) |
| `lead_rank`, `family_rank` | position in the lead (1–12) or null; order within the family's variant group |
| `player_id`, `display_name`, `position`, `team` | the focal player — always one a card can open |
| `headline`, `dek`, `facts[]`, `counterpoint`, `caveat` | template text from the evidence. `facts[]` (2–4) carry `label`, `value` and `basis` (`observed` nflverse statistic, `model` published model output, `market` ESPN). The dek is the editorial reading; the counterpoint is null unless a rule finds one; the caveat is always printed |
| `window` | `label`, `first_week`, `last_week`, `weeks`, `baseline_first_week`, `baseline_last_week`; null for a season stat line |
| `kickoff_utc` | the target-week kickoff of a `this_week` story (after the build, validated); null otherwise |
| `espn_rostered`, `ceiling_ranks`, `injury`, `opponent`, `home_away` | copies of `evidence.espn_rostered`, `evidence.ceiling_ranks` (upside only) and `evidence.injury`, `evidence.opponent`, `evidence.home_away` (`this_week` only) for the feed slice, which carries no evidence (validated equal) |
| `chart` | one of `week_strip` (per season week: `status` P/B/D, `in_window`, `points`, `td_points`, `opportunity`, `share`, `rank` — numbers only on `P`; `opportunity_label`, `share_label`, `band`), `interval` (`q10`, `q50`, `q90` and the typical week's), `with_without` (`metric` target/carry/pass share, `absent` {share, games, per_game, reason}, `rows` with `share_with`, `games_with`, `share_without`, `games_without`, `latest_share`), `room` (`room`, `metric`, `team_count`, `team_games`, `team_red_zone`, `team_inside_five`, `rows` with window/baseline games, snap shares, `count`, `share` = count / team_count, `share_baseline`, `red_zone`, `inside_five`), `stat_line` (`games`, `team_games`, `points`, `points_per_game`, `pace_17`, `ppg_rank`, `total_rank`, `cohort_size`, `cohort_min_games`) |
| `evidence` | the exact values the text and chart print, with numerators, denominators, ranks, cohort sizes and the thresholds they were compared with; keys per family below |
| `qualification[]` | every predicate the story passed, in rule order: `rule`, `label`, `value`, `threshold`, `passed` (always true) |
| `also_qualifies` | this player's other qualifying story ids, suppressed by one story per player |
| `sources` | `nflverse_player_stats`, `nflverse_snap_counts`, `nflverse_pbp`, `nflverse_schedule`, `nflverse_injuries`, `weekly_startsit_v1`, `espn_fantasy_ownership` — what this story read |
| `source_times` | `espn_observed_at_utc`, `lines_retrieved_at_utc`, `injury_report_final` where the story reads them |

**Evidence keys.** `volume_vs_results`: window/baseline games and opportunities a game,
`workload_rank`, `production_rank`, `cohort_size`, `gap_places`, `required_gap_places`, window
points, touchdown points and touchdowns, `share_metric` with the pooled `window_share` and its
numerator and denominator, `baseline_share`, yards per opportunity and the cohort median,
red-zone opportunities and the team's (null without complete play-by-play), snap shares,
`espn_rostered`. `weekly_upside`: quantiles and the typical week's, `matchup_delta_q90`,
`terms_q90`, `espn_rostered`, `ceiling`, `ceiling_level` (90), `ceiling_rank`, `eligible`,
`ceiling_ranks`, `eligible_counts`, the role reading (`role_metric`, `role_level`,
`role_baseline`, `role_passed`, `role_bar`, `role_weeks`), `injury`, opponent and kickoff.
`opportunity_opening`: the absent player's share, games, per-game count (targets, carries or
pass attempts, by room), reason, designation and missed weeks; the club's games without him
(`team_games_without`) and the focal player's own (`games_without`), his shares with and without
him, his window share, thresholds, opponent, home/away and kickoff when it is this week. `role_battle`: team counts and games, the riser's count, shares, rise, games and snap
share, the next player's count, an absent member when one explains part of the shift.
`streak_watch`: category, reason, window and season ranks, band, streak, window points and
touchdown share, the role measure's level and baseline. `pace_perspective`: games, team games,
missed games, points, points a game, pace, ranks, cohort, `espn_rostered`.

**Validator** (`ffdraft.artifacts.insight_checks`, independent of the builder):
`insights.text_number_not_in_evidence`, `insights.forbidden_claim`, `insights.identity`
(edition, window arithmetic, horizon ⇔ kickoff, interval order, strip sums equal the window
totals, B/D weeks carry no numbers, room shares are count / team count, pace is points a game ×
17, the feed copies equal the evidence, each family's threshold, and **every qualification
predicate re-checked against its threshold** by a per-rule direction table — an unknown rule
fails). The number rule licenses only the story's own evidence scalars and window, never chart
series; it proves a printed number is one of the story's values, not that it is used in the
right sentence, which the templates own. The forbidden-claim check strips player names first
and matches stems with any ending ("routes", "overdue", "expected-points"). `insights.selection` (lead
ranks 1..n ≤ 12, one story per player and per id per preset, team and family caps, a
scoring-independent story identical across presets), `insights.disagrees_with_sources` (strip
points equal the usage series; strip ranks equal recent form's span ranks; pace totals and
ranks equal season actuals; categories equal recent form's; quantiles and kickoffs equal the
weekly projections; every this-week kickoff equals its projection's; strip points equal recent
form's span points; ESPN shares equal the observed readings; every subject has a usage record)
and `ros_build_metadata.insights_mismatch` (status, cutoff, counts, family states, every kickoff
after the build).

### 30.2 `ros_build_metadata.insights`

`status` (`published | withheld`), `withheld_reason`, `rule_version` `insights_v1`,
`selection_rule_version` `insights_select_v1`, `edition`, `season`, `through_week`,
`target_week`, `generated_at_utc`, `window` (first and last week, weeks, baseline weeks),
`rule` (every `InsightRule` constant, including the pre-screen lists), `selection` (`lead_max`,
`family_order`, `family_caps`, `team_cap`, `one_story_per_player`), `families` (per family:
`status` `published | empty | unavailable`, `reason`, and per preset `qualified` and
`published`, plus `suppressed` by reason: `duplicate_player`, `variant_cap`, `prescreen`,
`below_top_per_ceiling`, `missed_latest_game`, `subject_unavailable`, `game_not_upcoming`,
`absence_before_window`, `absent_changed_team`),
`sources` (per source `state` `available | partial | unavailable` and `detail`: nflverse player
stats, play-by-play, season actuals, recent form, weekly projections, the official injury
report, ESPN), `counts` (per preset stories and lead), `definitions`, `limitations` and
`unsupported` (claims deliberately not made, with the reason). Optional and additive; absent or
null means "Insights unavailable" to the page.

### 30.3 Serving

Two families from the one artifact, each partitioned by scoring preset:

* `insights/<scoring>` — every field except `schema_version`, `evidence`, `qualification` and
  `also_qualifies`; names from the player dictionary; plus the whole
  `ros_build_metadata.insights` block as the file's top-level `meta`. Fetched by the Insights tab
  only. A published edition serves this slice for **every** scoring preset in
  `ros_build_metadata.insights.counts`, with zero rows when no story qualified, so the tab always
  has the full account (family states and reasons included). The manifest's inline
  `ros_build_metadata.insights` keeps only `status`, `withheld_reason`, `edition`,
  `through_week`, `target_week` and `generated_at_utc` — enough to tell "not published" and
  "withheld" apart (a withheld edition serves no slice) — so a visit that never opens the tab
  pays ~20 bytes (gzip) for the block.
* `insight_evidence/<scoring>` — `scoring_preset`, `story_id`, `player_id`, `evidence`,
  `qualification`, `also_qualifies`. Fetched only when a reader expands a story's evidence.

No other view and no card shard carries either.

## 31. Scorecard — 2026-12-23 (ADR-118)

### 31.1 `scorecard_record` 1.0 — `scorecard.json`

One record per scoring preset, model (`draft`, `ros`, `start_sit`) and position (`ALL`, `QB`, `RB`,
`WR`, `TE`) under `right_calls_v1`. Sorted by `scoring_preset`, `model`, `position`. It names no
player. **No CSV.** Observed accuracy of rankings already published; no model reads it.

* `season`, `through_week` — the last finished week graded; every week from 1 to it is over.
* `yardstick` — the simple rule: `adp` (draft), `season_points` (ros), `season_average` (start_sit).
* `pool_size` — players graded per week: the simple rule's top 24 QB, 48 RB, 60 WR, 24 TE; `ALL` is
  the sum over the positions graded. A bound, since fewer can qualify.
* `calls` — pairs graded, ties in the outcome excluded. For `ros` and `start_sit` the sum of `weeks`;
  for `draft`, one ranking, the last week's season-to-date count.
* `right_calls`, `yardstick_right_calls` — pairs each had the right way round; a level pair is half.
* `right_rate`, `yardstick_rate`, `gap` — those counts over `calls`, to 0.0001.
* `gap_low`, `gap_high` — the 95% interval of `gap` over 1,000 seeded re-draws of the players.
* `verdict` — `ahead` when `gap_low > 0`, `behind` when `gap_high < 0`, else `too_close`; always
  `too_close` under 100 calls.
* `weeks` — per graded week, the counts and rates. `draft`: season to date after that week. `ros`: the
  board made after that week, on everything since. `start_sit`: that week's games.

A record exists only where at least one pair was decided. A model with no graded week has none.

### 31.2 A standalone artifact

It carries its own build id (`2026w15-scorecard-<stamp>`) and belongs to neither the draft nor the
in-season bundle: `validate-artifacts` accepts it beside either, and it is published after week 17
with the draft bundle alone. Absent means "no grades yet" to the page.

### 31.3 Validation

`scorecard.arithmetic` (critical): rates, gap and verdict follow from the counts; totals follow from
`weeks`; `ALL` is the sum of the positions; pool, simple rule and week order are the declared ones; no
week exceeds its pool's pairs. `scorecard.disagrees_with_sources` (critical): the draft grade is
re-derived from the published `arbitrage.json` and `season_actuals.json` when both cover the same week.
The checks restate the rule's constants and do not import the grader.

### 31.4 Serving

`scorecard/<scoring>` — every field except `schema_version`, about 5 kB gzip at season's end. Fetched
by the Scorecard tab only.
