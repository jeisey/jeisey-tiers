# Data Sources, Rights, and Feasibility Gates

**Important:** Sections 1–12 are the original research decisions as of 2026-08-12. **Phase-0 live verification was completed on 2026-08-17; section 13 is the authoritative verified record** and supersedes any earlier statement it contradicts. Machine-readable evidence lives in `docs/source-probes/2026-08-17/report.json`, regenerable with `uv run python scripts/source_probe.py`. Re-verify before each launch: web pages and APIs change.

## 1. Source policy states

Every source is assigned one of:

- `production_allowed` — verified for the intended non-commercial public project and technically stable enough.
- `allowed_optional` — permitted/useful but product must not fail without it.
- `benchmark_only` — may be used for internal model comparison but not serialized to public artifacts.
- `verify_before_use` — promising, but exact endpoint/rights/history must be proved in Phase 0.
- `disabled` — do not access in production.
- `paid_optional` — not required; documents what additional value paid access could unlock.

## 2. Research-backed source matrix

The "initial policy" column below is the pre-verification research position, kept for provenance. **Section 13.1 holds the verified policy that governs implementation.**

| Source | Initial policy | Cost | Intended role | Important facts / caveats |
|---|---|---:|---|---|
| nflverse / nflreadpy | `production_allowed` pending live smoke | Free | historical/current football feature backbone | nflreadpy exposes player stats, rosters, depth charts, draft/combine, IDs, FantasyPros-derived rankings, ffopportunity and more. Majority of nflverse data is broadly CC-BY 4.0; FTN-derived data carries CC-BY-SA obligations. |
| ffopportunity | `production_allowed` pending live smoke | Free | expected opportunity / expected fantasy points features | Models/precomputed expected-points data are CC-BY-SA 4.0; R package code is GPL. Data quantifies average expected points given play situations/opportunities. |
| MyFantasyLeague API / ADP | `verify_before_use` | Free/public developer API historically | primary current/historical market ADP | MFL publicly encourages third-party API use, but Phase 0 must prove the exact 2026 ADP endpoint, filters, historical-year behavior, rate expectations, terms, and fields before dependency. |
| Sleeper API | `production_allowed` pending live smoke | Free, no auth for documented endpoints | current player map, status/injury sanity, optional trend | Official docs expose NFL player map and trending add/drop endpoints; player map need not be fetched more than daily. Trending data requests attribution. |
| FantasyCalc | `allowed_optional` only if exact access method is permitted | Free for non-commercial reuse under current terms | secondary market signal / corroboration | Current terms state FantasyCalc owns its data and permits non-commercial website use subject to policy. Re-check before use and especially before monetization. Do not assume an undocumented API is sanctioned merely because it is reachable. CSV/download or explicitly allowed mechanism preferred. |
| FantasyPros-derived ECR via dynastyprocess/nflreadpy | `benchmark_only` unless rights are re-cleared | Free access path exists | benchmark Boris/ECR-like consensus | nflreadpy can load FantasyPros-derived rankings, but ownership/terms are separate from nflverse code. Never expose raw benchmark data publicly unless current terms clearly permit redistribution. |
| SportsDataIO | `paid_optional` | Commercial agreement | reliable injuries/depth/news/projections/odds | Commercial NFL product provides maintained injuries, depth charts, projections, news, odds and support/SLA. Not necessary for V1. |

## 3. Primary nflverse fields/datasets to investigate

The implementation agent should favor loader functions rather than hardcoded GitHub release URLs where practical.

Candidate loaders include:

- `load_player_stats`
- `load_pbp` only if feature needs justify data volume
- `load_rosters` / player master
- `load_depth_charts`
- `load_combine`
- `load_draft_picks`
- `load_nextgen_stats`
- `load_pfr_advstats` where license/source reliability fits
- `load_snap_counts`
- `load_ff_playerids`
- `load_ff_opportunity`
- `load_ff_rankings` for benchmark-only ECR if approved

### Known update behavior worth designing around

At research time nflverse documents:

- rosters: daily around 7 AM UTC;
- depth charts: daily around 7 AM UTC year-round;
- Next Gen player stats: nightly around 3–5 AM ET in season;
- PFR advanced stats: daily around 7 AM UTC during season;
- player/team stats and PBP: nightly after game days;
- nflverse injury source died after 2024 and had no 2025 feed at the documented time.

This supports a daily pre-draft refresh but makes a second current injury/status source necessary.

> **Phase-0 correction (2026-08-17):** the last bullet is wrong. `load_injuries(2025)` returns 6,068 rows; the loader simply refuses seasons after 2025. The real gap is different and larger: injury rows are weekly in-season reports, so **no** season provides an injury report at a preseason draft anchor. Observed depth-chart refreshes for 2026 land at roughly 07:25–08:25 UTC daily, consistent with the cadence above. See section 13.2, 13.3 and ADR-011.

> **In-season correction (2026-09-15, ADR-083).** The cadence above is the *publishing*
> schedule, and it understates how often the underlying release asset is rewritten once the
> season is under way. An nflverse-data asset is replaced by delete-then-upload, so each
> rewrite is a window in which the download URL can answer 5xx. Measured on 2026-09-15, the
> morning after week 1 completed: `players.parquet` last modified 13:05 UTC,
> `roster_2026.parquet` 12:40 UTC and `depth_charts_2026.parquet` 12:39 UTC — three rewrites
> inside one hour — against `combine.parquet`, unchanged since March. The daily refresh runs
> at 11:2x UTC, inside that churn, and on that morning it lost the whole production publish to
> one 500 on `players.parquet` that served correctly minutes later. nflverse downloads
> therefore carry a bounded retry budget, declared in `config/source-registry.yaml` under the
> nflreadpy entry's `client_settings.retry` and applied by `ffdraft.sources.nflverse_http`:
> 4 retries with 0s/2s/4s/8s backoff on 429 and 5xx, and **never** on 404, because a
> per-season file that has not been published yet answers 404 legitimately and a file that
> has moved should say so immediately. Since 2026-12-01 the budget also covers a 200 whose body
> is not a complete parquet file (both refreshes that day were lost to one) and a connection
> dropped while the body was being read.

## 4. ffopportunity usage

Potential feature families:

- expected fantasy points per week/season
- expected rushing/receiving TD opportunity
- actual minus expected fantasy points
- expected points per opportunity
- rolling prior-season opportunity efficiency

Temporal rule: only aggregate prior seasons/weeks that would have been known at the draft-time anchor for the target season.

Do not accidentally use current-season expected points when constructing preseason historical training rows.

## 5. MyFantasyLeague Phase-0 probe

The coding agent must write a small, reproducible `source_probe` rather than validating manually in a browser only.

Verify:

1. exact current ADP export endpoint for 2026;
2. JSON/XML parameter options;
3. league size parameter;
4. scoring parameter(s) or how scoring cohorts are represented;
5. mock vs real draft controls if available;
6. minimum/maximum draft date or time-window controls;
7. player ID field and crosswalk coverage;
8. ADP mean/median and min/max/std/sample-size fields;
9. historical year endpoints for at least 2019–2025;
10. whether historical responses remain reproducible later;
11. documented request/rate expectations;
12. current terms/licensing appropriate to a public non-commercial derived-data site.

Save only small schema fixtures on main. Do not commit a full vendor dataset until rights/storage strategy is documented.

> **Phase-0 result (2026-08-17):** all twelve items were probed by `scripts/source_probe.py`; the answers are in section 13.5. Items to note: there is no standard-deviation field (8), there is no working date-window control (6), the export exposes no `gsis_id` (7), and XML/JSON are both available with JSON selected via `JSON=1` (2). Schema fixtures are committed under `tests/fixtures/source_schemas/`.

> **Phase-8 re-probe (2026-08-31):** re-run on a GitHub-hosted runner fourteen days later ([33412957744](https://github.com/jeisey/jeisey-tiers/actions/runs/33412957744)); evidence under `docs/source-probes/2026-08-31/`. Same status counts as the baseline — 78 `ok`, 1 `http_error` (`rights_mfl_terms`, 404), 1 `loader_error` (`nflverse_injuries_2026`, "Season must be between 2009 and 2025"). Twelve recorded schemas were refreshed: **no column added, no column removed, one dtype change** (`nflverse_ff_playerids.pff_id`, `String` → `Int64`, unused by this project). Everything else is sample statistics. Notable movements: Sleeper's `season_type` flipped `pre` → `regular`, Sleeper `injury_status` coverage rose 5.1% → 6.5%, and the 2026 roster file grew 2,930 → 3,197 rows while its distinct-position count fell 12 → 11. Read column by column in `docs/PHASE8_OPERATIONS_AUDIT.md` section 3.4.

### ML feasibility decision

Set `arbitrage_ml_historical_feasible=true` only if the project can construct sufficiently dense, point-in-time market-cost data for multiple historical seasons with stable player identity and scoring context.

A useful minimum target is >= 3 chronological holdout seasons after creating earlier train seasons. If that cannot be met honestly, use deterministic arbitrage baseline mode and begin accumulating daily snapshots for future learned models.

> **Phase-0 decision (2026-08-17): `arbitrage_ml_historical_feasible = false`.** Volume is sufficient but the data is not point-in-time, so baseline mode ships. Evidence and the revisit rule are in section 13.8 and ADR-010.

## 6. Sleeper Phase-0 probe

Verify:

- `players/nfl` or filtered active-player endpoint;
- fields for player ID, full name, team, fantasy positions, active status, injury status/body part/notes if currently exposed;
- update behavior;
- mapping to `ff_playerids`/GSIS;
- trending endpoint attribution if used.

Sleeper data is a current-state supplement, not the historical statistical backbone.

## 7. FantasyCalc gate

Current research finding: FantasyCalc's terms state its data is copyrighted by FantasyCalc and allow other websites to use it for non-commercial purposes under the policy; commercial use requires express permission.

Therefore:

- V1 may use it only if the site remains non-commercial and the Phase-0 agent confirms the exact retrieval mechanism is permitted.
- Prefer a published CSV/download mechanism over reverse-engineering a private endpoint.
- Attribution should be explicit even if the terms do not require a specific string.
- If ads, sponsorship, paid features, affiliate monetization, or commercial licensing are introduced, disable FantasyCalc ingestion until written permission/updated legal decision is recorded.

It must remain optional; MFL/another verified market source should carry the critical arbitrage path.

> **Phase-0 decision (2026-08-17): `disabled` for V1.** `https://fantasycalc.com/terms-of-usage` returns 113,878 bytes of client-rendered HTML containing none of the terms text in the served markup, so the policy cannot be verified programmatically, and no published CSV/download or documented public API was found. The gate above requires a *permitted, documented* mechanism; none exists, so no FantasyCalc access happens at all. `robots.txt` is permissive, but that is not a licence. See ADR-013.

## 8. FantasyPros/ECR gate

This system uses ECR only as a potential benchmark.

Rules:

- no ECR in intrinsic features;
- no ECR required to render the production site;
- no raw ECR public artifact unless rights explicitly permit it;
- benchmark metrics may be published only if that use is allowed and does not leak the underlying proprietary dataset.

If terms are unclear, disable the benchmark and compare against public naive/market baselines instead.

> **Phase-0 decision (2026-08-17): `disabled` pending human terms review — superseded on 2026-08-18 by the owner decision immediately below; retained as the record of why the gate existed.** The data is reachable (`load_ff_rankings(type="draft")` → 5,849 rows), but the dynastyprocess mirror that serves it publishes no licence or terms statement, and `https://www.fantasypros.com/terms-of-use/` returns 215,237 bytes of client-rendered HTML with no terms text in the served markup. That is "unclear", so this section's own rule applies. Consensus comparison for V1 therefore uses the verified public MFL ADP plus naive baselines. Revisit needs a human to read the FantasyPros terms and record the decision here. See ADR-014.

> **Owner decision (2026-08-18): `benchmark_only`.** The project owner manually reviewed the current FantasyPros terms and approved use for this non-commercial project. The registry policy moves `disabled` → `benchmark_only`, and `load_ff_rankings(type="draft")` may be used as an **internal** comparison benchmark. The four rules at the top of this section are unchanged and remain binding: no ECR in intrinsic features, no ECR needed to render the site, **no raw ECR in any public artifact**, and published benchmark metrics only where that publication is itself permitted. Two additions make the boundary machine-checkable — `draftvalue_input` and `public_redistribution` are recorded as forbidden roles, and `redistribution_permitted: false` is explicit. Approval to compare is not approval to republish, and the probe keeps suppressing benchmark-only rows from reports and fixtures. The source also carries `non_commercial_only: true`, so it now sits inside the `docs/SECURITY_LICENSE.md` section 10 boundary alongside Sleeper. See ADR-014 as amended 2026-08-18.

## 9. Paid optional sources

### SportsDataIO

Value unlocked:

- maintained injury feed
- year-round depth charts
- weekly projections baseline
- news
- odds / implied team environments
- SLA/support
- fewer brittle public-source failures

Why not V1:

- recurring commercial cost
- project goal is to prove capability with free/public data
- core modeling can be built from nflverse + a verified market source

### Other paid/proprietary data

PFF-style route/coverage/grade data could add signal, but licensing/redistribution and cost make it inappropriate as a V1 dependency. Add only behind an adapter after a separate rights/ROI decision.

## 10. Source failure hierarchy

### Intrinsic critical

nflverse core historical/current inputs fail or are materially stale:

- **stop intrinsic refresh**;
- do not deploy a new Tier artifact;
- keep last-known-good site.

A transient HTTP failure is not one of these. A 429 or 5xx on an nflverse download is
retried inside the adapter (ADR-083) and only becomes a source failure once the budget is
spent; a 404 is a source failure on the first answer.

Optional advanced feature source fails:

- allow fallback only if production model was trained to tolerate its absence or a predeclared missing-value path exists;
- record degradation in metadata.

### Market critical

Primary market ADP fails:

- Tier Board may still be independently refreshed;
- Arbitrage must either remain last-known-good with a stale badge or be disabled for that build;
- do not substitute an unverified source.

Secondary market source fails:

- continue primary market path;
- set warning.

## 11. Source metadata contract

Each ingestion batch records:

```text
source_id
retrieved_at_utc
source_data_as_of_utc (if supplied/derivable)
source_schema_version (internal adapter version)
record_count
content_hash (when practical)
status
warning_codes
license_policy_version
```

## 12. Research references for Phase-0 verification

The source registry contains exact URLs. The most important research pages used to seed this specification are:

- nflreadpy documentation and GitHub README/license
- nflverse data update schedule
- ffopportunity documentation/license
- Sleeper official API docs
- MyFantasyLeague Developer API page / current API docs
- FantasyCalc redraft rankings and Terms of Use
- SportsDataIO NFL developer/workflow pages
- GitHub Actions/Pages official docs

Do not treat this list as a substitute for live Phase-0 validation.

---

## 13. Phase-0 verification record — retrieved 2026-08-17 (authoritative)

Every number and quotation below comes from `docs/source-probes/2026-08-17/report.json`, produced by `scripts/source_probe.py` on a GitHub-hosted runner (`nflreadpy==0.1.5`, `polars==1.43.2`, `requests==2.34.2`, Python 3.12.13). Re-run the probe to regenerate it. Where a claim in sections 1–12 conflicts with this section, this section wins.

### 13.1 Verified policy decisions

| Source | Verified policy | Basis |
|---|---|---|
| nflverse via `nflreadpy` | `production_allowed` | All 30 probed loader calls returned data. Code MIT; data CC-BY-4.0 with FTN subsets CC-BY-SA-4.0. |
| ffopportunity via `load_ff_opportunity` | `production_allowed` | 2019/2024/2025 all return weekly expected-points rows. Data CC-BY-SA-4.0, package code GPL-3. |
| MyFantasyLeague ADP export | `production_allowed` (obligations in 13.5) | `TYPE=adp` works for 2019–2026; published rules permit free reuse "in almost any way" with a forbidden-use list we do not touch. |
| Sleeper API | `production_allowed`, **non-commercial only** | Documented endpoints work; docs state free for non-commercial use, commercial use requires licensing. |
| FantasyCalc | `disabled` for V1 | No documented public API or published download, and the terms page is client-rendered so its text cannot be verified programmatically. See ADR-013. |
| FantasyPros-derived ECR via dynastyprocess | `benchmark_only` (2026-08-18) | Reachable (5,849 rows). Phase 0 disabled it because terms were unread, not because a prohibition was measured; the owner completed the terms review on 2026-08-18 and approved internal benchmark use for this non-commercial project. Redistribution still forbidden. See ADR-014 as amended. |
| SportsDataIO | `paid_optional` (unchanged) | Not probed; no V1 dependency. |

### 13.2 nflverse coverage actually observed

| Loader | Probed seasons → rows |
|---|---|
| `load_players` | 25,040 (gsis master, includes draft/PFR/ESPN/PFF ids) |
| `load_ff_playerids` | 12,472 (`mfl_id` 100%, `gsis_id` 64%, `sleeper_id` 51%, `espn_id` 65%) |
| `load_player_stats(summary_level="reg")` | 2012→1,811; 2019→1,889; 2024→1,997; 2025→2,020 |
| `load_player_stats(summary_level="week")` | 2025→19,422 |
| `load_rosters` | 2012→2,120; 2019→3,114; 2025→3,137; **2026→2,930** |
| `load_rosters_weekly` | 2019→51,632; 2025→46,849 |
| `load_depth_charts` | 2019→36,308; 2024→37,312; **2025→554,215; 2026→442,872** (schema break, see 13.3) |
| `load_snap_counts` | 2019→23,862; 2025→26,612 |
| `load_ff_opportunity(stat_type="weekly")` | 2019→5,633; 2024→6,005; 2025→6,054 |
| `load_injuries` | 2019→5,392; 2024→6,215; **2025→6,068**; 2026 → `ValueError: Season must be between 2009 and 2025` |
| `load_draft_picks` / `load_combine` | 12,927 / 8,968 (all seasons, single file each) |
| `load_nextgen_stats(receiving)` / `load_pfr_advstats(rec, season)` | 2025→1,402 / 531 |
| `load_ftn_charting` | 2025→47,316 (**CC-BY-SA**; avoid unless a feature justifies the share-alike obligation) |
| `load_schedules` | 2026→272 rows, weeks 1–18, `game_type=REG` only |

Season-level `load_player_stats` carries every component the scoring engine needs (`passing_yards`, `passing_tds`, `receptions`, `receiving_yards`, `rushing_tds`, fumbles, 2-point conversions, …), so STD/HALF/PPR can be computed in-house rather than trusting the upstream `fantasy_points` columns.

Downloads come from `github.com/nflverse/nflverse-data/releases/download/`, `github.com/dynastyprocess/data/raw/master/files/`, `github.com/ffverse/ffopportunity/releases/download/` and `github.com/nflverse/espnscrapeR-data/raw/master/data/`. Any egress allowlist must cover all four.

**Two corrections to earlier assumptions.** The nflverse injury feed did *not* die after 2024 — 2025 returns 6,068 rows. But `load_injuries` is capped at 2025 by the installed library and injury rows are weekly in-season reports (weeks 1–22), so **there is no injury report for a preseason draft anchor from nflverse at all**, in any season. That is a different problem from the one the spec anticipated, and it is why ADR-011 exists.

### 13.3 The 2025 depth-chart schema break (Phase-2 critical)

| | ≤ 2024 | 2025 onward |
|---|---|---|
| Grain | one row per team/week/position slot | one row per **timestamped snapshot** |
| Key columns | `season, club_code, week, game_type, depth_team, depth_position, gsis_id, position` | `dt, team, gsis_id, espn_id, pos_grp, pos_abb, pos_rank, pos_slot, player_name` |
| Earliest observation | week 1 (no week 0, no preseason) | 2025-08-03 (2025), 2026-03-22 (2026) |
| Snapshot count | 21–22 weeks | 221 (2025), 150 (2026 to date) |

Consequences the adapter and feature builder must honour:

- Two normalisation paths are required; a single schema assumption will silently produce nulls (ADR-015).
- **2025 onward supports a true point-in-time depth chart**: pick the latest snapshot with `dt <= anchor`. The 2026 series is refreshed daily at roughly 07:25–08:25 UTC; the latest snapshot observed on 2026-08-17 held 3,257 rows across all 32 teams, 924 of them QB/RB/WR/TE with `gsis_id` missing on only 1.4%.
- **2024 and earlier cannot supply a preseason depth rank.** The earliest available row is week 1, which is published *after* a late-August draft and after final roster cuts, so using it as an "anchor" feature would leak. Phase 2 must either derive anchor depth from prior-season usage plus roster status, or declare the week-1 proxy and its leakage risk explicitly in the feature dictionary.

### 13.4 Current-season anchor inputs (2026)

- `load_rosters(2026)`: 2,930 rows, `status` ACT 2,852 / RES 36 / E14 28 / RET 11 / CUT 3. For the 915 QB/RB/WR/TE rows, `gsis_id` is 100% present, `depth_chart_position` 100% present, `sleeper_id` 82% present, `espn_id` 84% present.
- `nflreadpy.get_current_season()` returns **2025** while `get_current_season(roster=True)` returns **2026** and `get_current_week()` returns 22. **Do not derive the draft-target season from `get_current_season()`** — in August it still points at the prior season. Sleeper's `/v1/state/nfl` independently reports `season=2026, season_type="pre", week=2, season_start_date=2026-08-06`, and the pipeline should take the target season from configuration cross-checked against these two.

### 13.5 MyFantasyLeague — verified contract

Endpoint: `https://api.myfantasyleague.com/{YEAR}/export?TYPE=adp&JSON=1`. No authentication. `APIKEY` exists but is only for access-restricted league calls, not this export.

Response: `{"adp": {"version", "encoding", "timestamp", "totalDrafts", "totalPicks", "player": [...]}}`. Each player row carries exactly `id, rank, averagePick, minPick, maxPick, draftsSelectedIn, draftSelPct` — all as strings.

- **There is no standard-deviation field.** `market_snapshot.adp_sd` must stay null; dispersion comes from `minPick`/`maxPick` (`adp_low`/`adp_high`) and sample size from `draftsSelectedIn`.
- `timestamp` is the response generation time, not a data-as-of time. `source_as_of_utc` cannot be recovered for historical years.
- 2026 unfiltered: 367 priced players, `totalDrafts=410`, `averagePick` 2.57–218.41.

Filter behaviour (2026 unless noted):

| Request | Rows | Reading |
|---|---:|---|
| no filters | 367 | baseline |
| `IS_PPR=1` | 370 | honoured |
| `IS_PPR=0` | 229 | honoured; standard scoring is much thinner |
| `FCOUNT=12` | 356 | honoured |
| `FCOUNT=10` | 325 | honoured |
| `FCOUNT=14` | 242 | honoured |
| `IS_PPR=0&FCOUNT=10` | **2** | cohort intersections collapse — see ADR-012 |
| `IS_MOCK=0&IS_KEEPER=N` | 383 (`totalDrafts=101`) | honoured |
| `CUTOFF=5` | 367 | accepted, no effect at this threshold |
| `DAYS=14`, `DAYS=1` | 367, 367 | **ignored** — identical to unfiltered |

Historical years (unfiltered, retrieved 2026-08-17): 2019→445 rows / 15,850 drafts; 2020→442; 2021→397; 2022→391; 2023→416; 2024→413; 2025→362 / 7,185 drafts.

Player database: `TYPE=players&DETAILS=1&JSON=1` → 2,600 records. **No `gsis_id`.** `espn_id` 82.1%, `nfl_id` 3.4%, plus `stats_id`, `stats_global_id`, `sportsdata_id`, `cbs_id`, `rotowire_id`, `rotoworld_id`, `fleaflicker_id`. The export also contains non-player rows (e.g. `id=0151`, `name="Bills, Buffalo"`, `position="TMWR"`) that must be filtered out.

**Published obligations** (quoted from `api.myfantasyleague.com/2026/api_info`, "General Rules and Terms of Service"): access "is provided free to anyone to use in almost any way", with these uses forbidden — "Harvesting league and/or user data", "Looking for loop holes or other ways to cheat or circumvent league rules", "Overloading or disrupting the MFL service", "Collecting user information without their per[mission]". None applies to reading the public ADP aggregate. Additionally:

- "Starting in 2020 we will be monitoring and restricting usage of the API" and clients should "include the User-Agent you chose in the Client Registration on all API requests". **Closed 2026-08-18:** the project owner registered an MFL developer client and provisioned `MFL_API_CLIENT_NAME`, `MFL_API_USERNAME`, `MFL_API_PASSWORD` and `MFL_API_USER_AGENT` as GitHub repository secrets. The adapter reads the *names* from the environment and transmits only the User-Agent; the public ADP export stays unauthenticated, and a missing secret degrades to the descriptive contact User-Agent with an `unregistered_user_agent` warning rather than failing. Official 2026 documentation: `https://www41.myfantasyleague.com/2026/api_info`. See ADR-017.
- Over-limit requests are throttled and "return a 429 'Too Many Requests' HTTP status code" — the adapter must handle 429 with backoff, not retry blindly.
- "our player database is only changed once a day, so your application should request that info no more than once a day" — cache the player export daily.
- `robots.txt` on the API host disallows only `/fflnetdynamic*/` league directories, not `/{YEAR}/export`. `https://www.myfantasyleague.com/terms.html` does not exist (404); the developer page above is the operative statement.

#### Phase-5 additions (measured 2026-08-20, from retained snapshots)

The cohort mix was re-measured at the start of Phase 5, as the ADR-012 amendment required. It is reproducible offline: `ffdraft measure-market-cohorts` reads a retained snapshot rather than the network, so the report can be regenerated and diffed against the evidence commit. Full tables in `docs/market-cohorts/`.

**Aggregate volume has barely moved** since 2026-08-17: 426 drafts unfiltered against 410, and 360 priced rows against 367. Exact scoring × league-size intersections remain thin or empty (`IS_PPR=0&FCOUNT=14` returns **zero** rows), so ADR-012's finding stands.

**`IS_MOCK=0` is inert on this data.** It returns 426 drafts — byte-for-byte the unfiltered result. There are no mock drafts in the 2026 aggregate.

**`IS_KEEPER=N` returns 125 drafts, and the other 301 are the problem.** 2026 rookies are priced three to five times earlier in the aggregate than in the keeper-free cohort, while established veterans do not move at all:

| player | unfiltered | `IS_KEEPER=N` |
|---|---:|---:|
| Ty Simpson | 35.6 | 162.3 |
| Emmett Johnson | 50.4 | 193.1 |
| Chris Bell | 39.9 | 187.9 |
| Eli Stowers | 28.2 | 131.6 |
| Bijan Robinson | 2.5 | 2.6 |
| Amon-Ra St. Brown | 9.8 | 10.5 |

That is the signature of **dynasty rookie drafts** inside the aggregate: only rookies are selectable in one, so a rookie's `averagePick` there is a pick number in a rookie-only draft rather than a redraft ADP. A redraft board may therefore only be priced by an `IS_KEEPER=N` cohort (ADR-045).

**Identity coverage depends on which population you count.** Over the whole priced payload it is ~87%; over the QB/RB/WR/TE rows the board is made of, it is **98.2–98.5%**. MFL also prices kickers, team defences and IDP, none of which this project models. The launch identity threshold is defined over model-eligible players (`docs/DATA_CONTRACTS.md` 12), so that is the population the cohort rule counts.

**Per-player sample size is the statistic that matters.** Cohort-level `totalDrafts` can be inflated by drafts that touched a handful of players; `draftsSelectedIn` answers the direct question. Medians over the priced top-150: unfiltered 141, `IS_PPR=1` 129, `IS_KEEPER=N` **105**, `FCOUNT=12` 62, `FCOUNT=14` 7.

### 13.6 Sleeper — verified contract

- `/v1/state/nfl` → season/week/season_type/season_start_date (see 13.4).
- `/v1/players/nfl` → 12,220 records, **14.6 MB**, `player_id` 100%. Crosswalk: `sportradar_id` 94.7%, `espn_id` 55.1%, `gsis_id` only **31.9%** (31.4% among active QB/RB/WR/TE). Therefore **join nflverse → Sleeper on `sleeper_id` (82% present on current skill rosters), never Sleeper → gsis on Sleeper's own field.**
- Status/injury fields present and usable: `status`, `injury_status` (populated on 5.1% of rows, i.e. only currently affected players), `injury_body_part`, `injury_notes`, `injury_start_date`, `practice_participation`, `practice_description`, `depth_chart_order`, `depth_chart_position`, `team_changed_at`, `search_rank`.
- **Data hygiene:** observed `gsis_id` values carry a leading space (e.g. `" 00-0035057"`). The identity layer must trim and validate id formats and fail closed on malformed values.
- `/v1/players/nfl/trending/add?lookback_hours=24&limit=25` → 25 `{player_id, count}` rows.
- Published terms (quoted from `docs.sleeper.com`): "The Sleeper API is a read-only HTTP API that is free to use for non-commercial purposes… For commercial use of the Sleeper API, please reach out to us directly to discuss licensing. No API Token is necessary". Rate guidance: "stay under 1000 API calls per minute, otherwise, you risk being IP-blocked". Attribution: "Please give attribution to Sleeper you are using our trending data." `robots.txt` contains no active restrictions.
- **This puts Sleeper inside the non-commercial boundary of `docs/SECURITY_LICENSE.md` section 10**, alongside FantasyCalc. Monetising the site requires re-clearing Sleeper, not just FantasyCalc.

**Phase-5 observations (2026-08-20, live capture).** Of 315 players on the published 2026 board, **309 matched** through `sleeper_id` and one failed the `gsis_id` cross-check closed (Sleeper reported an id belonging to a different canonical player; that record carries no Sleeper annotation, and the player whose id was falsely claimed keeps his own). 61 board players carry an `injury_status` and 13 carry `injury_notes`.

`injury_start_date`, `practice_participation` and `practice_description` are published as **keys with null values** across the whole preseason payload — the Phase-0 recorded schema shows the same (`dtype: NoneType`). The adapter normalizes all three because Sleeper declares them and they populate in season; a healthy player legitimately has none, so all three are nullable and are never fabricated (ADR-043).

### 13.7 Market → canonical identity is proven without name matching

Measured on the 367 priced 2026 players, using two independent id bridges:

| Metric | Result |
|---|---|
| `mfl_id` → `load_ff_playerids()` → `gsis_id` | 350 / 367 |
| MFL `espn_id` → `load_rosters(2026).espn_id` → `gsis_id` | 331 / 367 |
| resolved by either bridge | 350 / 367 = **95.4%** |
| **QB/RB/WR/TE only** | **287 / 287 = 100%** |
| top-100 by market rank | 100 / 100 |
| bridges both resolve and **agree** | 331 |
| bridges both resolve and **disagree** | **0** |
| unresolved rows | 17, all MFL `position="Def"` team units, none modelled in V1 |

This satisfies the PRD section 21 identity criterion for the market join and means ADR-005 is achievable as specified. Two independent bridges with zero disagreement also give Phase 1 a cheap cross-check: resolve both ways, accept on agreement, and fail closed when they differ. Phase 1 implements exactly that (ADR-019). Note the dependency asymmetry — `mfl_id` exists only in the dynastyprocess crosswalk (which publishes no licence), whereas the `espn_id` path is entirely nflverse-native, so the `espn_id` bridge is the more durable primary and the crosswalk is the higher-coverage secondary.

### 13.8 Arbitrage ML feasibility: **no** — launch in baseline mode

Historical volume is not the binding constraint; point-in-time reconstruction is.

- Seven historical seasons each price 362–445 players, which is enough rows.
- But the export returns a **season-long aggregate recomputed at request time**, and the day-window filter is ignored: `DAYS=30` against 2019 returned byte-identical coverage to the unfiltered request (445 rows, `totalDrafts=15850`). Draft-type filters do still work on historical years (`IS_MOCK=0&IS_KEEPER=N` → 384 rows / 6,885 drafts), but excluding mocks says nothing about *when* a price was set.
- So a 2019 "market cost" includes drafts held during and after the 2019 season, by which time the season's outcomes were partly known. Training a learned surplus target on that cost would embed target-season information in the feature the model is supposed to be exploiting.

Therefore `arbitrage_ml_historical_feasible = false` and V1 ships the deterministic fair-rank-vs-ADP baseline, exactly as ADR-003 anticipated. Revisit only from **our own** append-only daily snapshots (ADR-006): at least three draft seasons of retained point-in-time snapshots are needed before an out-of-time promotion gate can be honest.

### 13.9 Attribution strings to ship in the UI methodology panel

- Player, roster, depth-chart, stat, draft and combine data from **nflverse** (`nflreadpy`, MIT; data broadly CC-BY-4.0, FTN-derived subsets CC-BY-SA-4.0).
- Expected fantasy points from **ffopportunity** (ffverse), expected-points data **CC-BY-SA-4.0** — derived artifacts inherit share-alike obligations.
- Market ADP from **MyFantasyLeague.com** public developer API.
- Current player status/injury context from the **Sleeper** API (non-commercial use).

---

## 14. Phase-2 source observations — 2026-08-19

Verified while building the historical modelling dataset over target seasons 2014-2025. These are measurements on the same nflverse release the Phase-0 record describes, made through the loaders Phase 2 added; they extend section 13 rather than superseding it. Recorded schemas for the new loaders live in `tests/fixtures/source_schemas/`, captured by `scripts/capture_source_schemas.py` in the Phase-0 format.

### 14.1 New loaders in production use

| Loader | Grain | Notes |
|---|---|---|
| `load_player_stats(summary_level="week")` | player-week | Carries every scorable component. **The weekly grain is mandatory, not preferred:** the season-level loader has already summed the excluded final NFL week into its totals, so it cannot produce this project's label. |
| `load_snap_counts(season)` | player-game | Keyed by `pfr_player_id`, not GSIS. **2012 returns an empty file**; 2013 is the first season with rows, which is why 2014 is the first target season — it is the first whose *previous* season has snap data. |
| `load_schedules()` | game | Supplies the Week-1 kickoff the anchor is derived from. `gametime` is Eastern regardless of venue. |
| `load_draft_picks()` | player | Draft-time facts **plus career outcomes** (games, approximate value, Pro Bowls, career statistics). Those are post-draft knowledge and are excluded at the contract boundary. |
| `load_combine()` | player | Keyed by `pfr_id`. Heights arrive as `"6-2"`. |
| `load_players()` | player | Biographical facts only. Its `status`, `latest_team`, `last_season` and `years_of_experience` describe the player *today* and are excluded from the contract. |
| `load_ff_opportunity(stat_type="weekly")` | player-week | `season` arrives as a string and `week` as a float. Covers weeks 1-22, so the horizon filter is required. |

### 14.2 Coverage and grain findings that changed the implementation

- **nflverse roster coverage steps up at 2016.** Seasonal roster rows: 2013 → 2,137; 2014 → 2,153; 2015 → 2,190; **2016 → 3,061**; 2017 → 3,082; stable near 3,100 thereafter. Because the previous season's roster is the eligibility spine, target seasons 2014-2016 carry ~670 eligible QB/RB/WR/TE rows against ~1,050 from 2017 onward. This is a real era boundary in the source, it is reported as a row-count warning rather than smoothed away, and Phase 3 must choose its training window with it in view.
- **The 2016 roster leaves `years_exp` null on 510 rows.** Treating an absent experience count as zero would have declared 247 established players rookies in 2017. Experience is therefore allowed to be null, and rookie status is derived from evidence of prior existence instead.
- **A seasonal roster's grain is `(season, gsis_id, team)`.** A player traded mid-season appears once per club — 99 rows in 2014, 125 in 2015. The roster contract's key was corrected to match (1.0 → 1.1).
- **One upstream identity collision exists in the window.** `00-0035718` appears on the 2019 roster twice, once as Isaiah Searight and once as Quinnen Williams. ADR-019's poisoned-key rule applies: the id is barred from the universe entirely and the exclusion is counted. Detected by comparing normalised names per id, so a punctuation or suffix difference does not read as a collision.
- **`load_players` keys about a quarter of its rows by an ESB identifier**, not a GSIS one (6,081 of 25,046 look like `ABB498348`). Id hygiene correctly refuses them. The remaining master also misses roughly seventy skill-position players a season, so birth dates fall back to season rosters — safe because a birth date is time-invariant.
- **ffopportunity can emit one row per position for the same player-week.** `00-0028079` appears in 2013 as both TE and OLB. Summing the split attributions would double-count one set of opportunities, so the contract's key gained `position` (1.0 → 1.1) and the aggregate takes the largest attribution.
- **Draft picks and combine rows speak Pro Football Reference abbreviations** (`GNB`, `KAN`, `LVR`, `NOR`, `NWE`, `SDG`, `SFO`, `STL`, `TAM`, `OAK`) while rosters, statistics and depth charts speak nflverse's. They are mapped onto the nflverse vocabulary, and a domain check catches anything outside it.
- **nflverse's `fantasy_points` awards six points for a return touchdown**; `config/league-defaults.yaml` declares no return-touchdown rule. Across 2014, 2020 and 2024 that is the *entire* difference between our standard scoring and theirs — 31, 18 and 19 rows respectively, all exactly six points, with zero residual once return touchdowns are accounted for. The reconciliation check proves that rather than reporting a vague mismatch, so a genuine component change would still surface.

### 14.3 Sources deliberately not used in Phase 2

- **`load_ftn_charting`** — not approved as a Phase-2 feature source. Its CC-BY-SA obligation is not worth taking on for a first cut, and the compact set above is sufficient.
- **NGS and PFR advanced statistics** — available, but their historical availability, coverage and incremental value are unproven. Revisit only with Phase-3 evidence.
- **`load_injuries`** — unchanged from ADR-011: injury rows are weekly in-season reports, so no season provides one at a preseason anchor.
- **Any market or expert source** — ADR-002. The forbidden-feature audit runs over the built feature matrix, not just over a list.

---

## 15. Phase-4 source observations — 2026-08-19

Phase 4 adds one source *use*, not one source: the target season's own nflverse roster, read
at build time as current-status metadata.

### 15.1 The current roster is a status source, not an eligibility source

ADR-022 refuses `load_rosters(Y)` as evidence for the *historical* eligible universe, because
a season roster carries no observation timestamp and nothing establishes that a given row
predated the draft anchor. Current inference asks a different question. A build running now
is fetching the roster now, so "this is true at the build timestamp" is precisely what it
knows, and ADR-011 already names nflverse rosters as a current-status source. The current
build therefore reads it, and uses it for exactly two things: a player the roster records as
retired is removed from the published board, and every other status becomes a quality flag.
It reaches no model input.

### 15.2 Verified for target season 2026 — retrieved 2026-08-19

| Loader | Observation |
|---|---|
| `load_schedules()` | 16 Week-1 regular-season games; earliest kickoff **2026-09-09**, a Wednesday. ADR-021 derives the anchor weekday rather than subtracting two days, which is why this season is safe. |
| `load_rosters(2026)` | 2,930 rows. `status`: ACT 2,852, RES 36, E14 28, **RET 11**, CUT 3. |
| `load_depth_charts(2026)` | 449,396 timestamped rows carrying `dt`, so the ADR-022 snapshot eligibility basis is available for 2026 as it was for 2025. |
| `load_draft_picks()` | 257 rows for the 2026 draft class. |

The build's information cutoff is `min(build timestamp, season anchor)`. On 2026-08-19 that
is the build timestamp, roughly twenty days before the 2026 anchor, and the row records the
rule version `current_build_as_of_v1` so its provenance says which bound applied.

### 15.3 Still not used

Unchanged from section 14.3, plus one addition: **Sleeper's player map is not read by the
current build.** ADR-011 lists it as a current-status source and it remains available, but the
nflverse roster already answers the only question the board asks of current status — is this
person a retired player — without a second identity bridge or a 14.6 MB daily fetch. Phase 5
revisits it when the market join needs Sleeper's identifiers anyway.

## 16. Phase-8 research item — a multi-source fantasy market-price study

**Status: recorded, not started. Phase 7 changed nothing about production pricing.**

MyFantasyLeague remains the **sole** production price source for the V1 deployment. This
section exists so that a Phase-8 session inherits the question with its evidence attached
rather than rediscovering it, and so that nobody adds a second price source casually.

### The question

MFL's aggregate is real drafts and it is free, but it has three properties this project has
measured and cannot fix from inside it: exact scoring × league-size intersections are thin
(ADR-012), the aggregate mixes draft formats so a keeper-free cohort is the only honest
redraft price (ADR-045), and the resulting keeper-free cohort fails the frozen cohort-level
sufficiency bar at 125 drafts against 300, which is why every 2026 arbitrage row reads `low`
confidence (ADR-041).

So: **would a cleaner semantic ADP layer price the board better than MFL alone?** That is
the study. It is not "add FantasyPros".

### What the evidence already says, so it is not re-derived

**nflverse / nflreadpy — no global fantasy ADP feed.** The fantasy loaders expose
FantasyPros-derived rankings/ECR (`load_ff_rankings`), which is a *ranking*, is
`benchmark_only` here, and is not an ADP. There is no verified nflverse global mock-draft or
draft-event feed. `load_draft_picks` is the **NFL** draft — real teams selecting real
players in April. It is not a fantasy draft and must never be treated as one.

**Sleeper — no verified global endpoint.** The official API exposes drafts belonging to a
known user, a known league or a known draft id. There is no currently verified official
endpoint returning all Sleeper drafts or a platform-wide ADP aggregate. Reaching one would
mean crawling the user/league graph, which Phase 7 explicitly does not do and which no future
phase may start without answering all of:

- legal and terms review (Sleeper is non-commercial-only and already binds what this site
  publishes, `docs/SECURITY_LICENSE.md` section 10);
- a discoverability and sampling design — which leagues, found how, and what population do
  they represent;
- representation-bias analysis, because a crawlable league is not a random league;
- rate-limit design against the documented 1000 calls/minute;
- duplicate-league and duplicate-user protection, since one league reachable by two paths
  would silently double-weight its picks.

**FantasyPros — a real candidate, and a genuine policy change.** FantasyPros publishes
multi-platform fantasy ADP products including platform-specific sources such as Sleeper. The
owner completed the non-commercial terms review in Phase 5, and current repository policy
still treats FantasyPros-derived data as **`benchmark_only`**: internal comparison allowed,
redistribution and DraftValue use forbidden (ADR-014 as amended).

Moving FantasyPros from `benchmark_only` to a production `market_price` role is a **new
architecture and source-policy decision**. Permission to compare is not permission to
republish. It needs its own ADR and its own evidence — it is not a configuration change, and
this section does not pre-approve it.

### What the study must evaluate, per candidate source

Acquisition mechanism and API; current pricing and access requirements; **redistribution
rights for public output**, which is the clause most likely to be decisive; scoring
semantics; redraft versus dynasty semantics; mock versus real-draft population; sample
freshness; source-specific timestamps (and whether the source publishes a data-as-of time at
all, which MFL does not); overlap and double-counting against sources already in use;
availability of canonical player identifiers; and league-size compatibility.

### If more than one source is ever approved

**Do not average the numbers.** A future architecture normalizes to source-specific *quotes*
first — source, cohort, scoring, league-size semantics, draft type, retrieved time, player,
ADP/rank, sample support, quality metadata — which is the shape `market_quote` 2.0 already
has, and only then defines a versioned consensus method over them.

Plausible methods include a median source ADP, reliability-weighted aggregation, or showing
platform prices separately beside a consensus. **The formula must be frozen before anyone
looks at which players it makes look best**, exactly as the Phase-4 and Phase-5 rules were
(ADR-030, ADR-039). Choosing a composite after seeing its board is the trap the whole
freeze-first discipline exists to avoid.

None of this is implemented, and none of it may change current A0 scores as a side effect.

---

## 16. Phase-10 verification record — retrieved 2026-09-02 (authoritative for the new sources)

Every number in this section was measured on a GitHub runner across four probe passes. The
development sandbox's egress policy denies all four vendor hosts, unchanged since ADR-009, so
the runner is where the question can be asked at all. Full transcripts and the workflow-run
links are in `docs/source-probes/2026-09-02/phase10-report.md`; the decisions are ADR-060
through ADR-066; the machine-readable dispositions are in `config/source-registry.yaml`.

Scripts: `scripts/probe_ffc.py`, `scripts/probe_fantasypros.py`,
`scripts/probe_sleeper_trending.py`, driven by `.github/workflows/source-probe-phase10.yml`.
Nothing was retained, no player rows were printed beyond redacted schema descriptions, and
the FantasyPros key was never emitted — every printed line passes a guard that suppresses any
line containing it.

### 16.1 Fantasy Football Calculator — **production ADP source** (ADR-062)

```text
GET https://fantasyfootballcalculator.com/api/v1/adp/{format}?teams=12&year=2026&position=all

status: "Success"
meta:    type, teams, rounds, total_drafts, start_date, end_date
players[]: player_id (int) name position team adp (float) adp_formatted
           times_drafted (int) high (int) low (int) stdev (float) bye (int)
```

Every field is 100% populated. `player_id` is present on 221/221 rows and fully distinct.

**`teams` is accepted and ignored.** Per-player `adp` and `times_drafted` across 8/10/12/14:

| Format | 8 vs 10 | 8 vs 12 | 8 vs 14 | Shared rows |
|---|---|---|---|---|
| standard | byte-identical | byte-identical | byte-identical | 221 |
| ppr | byte-identical | byte-identical | byte-identical | 264 |
| half-ppr | byte-identical | byte-identical | byte-identical | 233 |

Zero rows differ in any of the nine comparisons. ADR-056's finding is reproduced rather than
overturned, `league_size` is null on every FFC quote, and a semantic check fails the build if
a row ever claims one.

**Cohorts, depth and volume.**

| Format | Rows | Core QB/RB/WR/TE | Deepest ADP | `meta.total_drafts` |
|---|---|---|---|---|
| standard | 221 | 186 | 172.6 | 1,794 |
| half-ppr | 233 | — | 188.6 | 3,142 |
| ppr | 264 | — | 201.1 | 8,007 |

Position mix on `standard`: `{DEF: 17, PK: 18, QB: 24, RB: 60, TE: 20, WR: 82}`.
`times_drafted` ranges 5 → 3,482 depending on cohort.

**FFC's entire population is smaller than 300.** "FFC top 300" therefore means the whole of
FFC. The surface rule asks for the top of each market, not for a market to have 300 rows.

**The window is bounded and recent.** `meta.start_date` `2026-08-26`, `meta.end_date`
`2026-09-02` — seven days. MyFantasyLeague aggregates the season to date. Both are called
"ADP" and they are different measurements; the quote carries `aggregation_window_type` and
the UI prints it beside the market selector.

**Dispersion is two fields.** `stdev` is a genuine per-player standard deviation, 221/221
populated, range 0.60–31.90. `high`/`low` are extreme order statistics that widen with sample
size. They occupy `adp_sd` and `min_pick`/`max_pick`. FFC's own table reads "High" for the
*earliest* pick — the smaller number — so the adapter orders the pair numerically rather than
trusting the label, and counts the observed orientation into the manifest as evidence.

**No data-as-of instant.** The window is two dates. `source_as_of_utc` stays null; promoting a
date to a timestamp would manufacture precision.

**The CSV path is not a CSV.** `/adp/csv/{fmt}.csv` returned `content-type: text/html` and a
`<pre>` header row, and takes no `year`. The JSON path is the reproducible one.

**Identity: 222/222, 100.000%.** FFC's `player_id` bridges to nothing outside FFC, so the join
is a one-time reviewable linkage (ADR-061). Measured against the live population over the
union of all three cohorts:

```text
source rows        270  (48 non-core PK/DEF, excluded)
relevant rows      222
accepted           222   (100.000%)
quarantined          0
gate >= 90%          PASS
top-300 unresolved   0
accepted by method   {resolved_exact_name_position: 222}
```

Every accepted row matched by *exact* normalized name and position; the fuzzy path was not
needed once against this population. The alias file is
`config/market-aliases/fantasyfootballcalculator_adp.yaml`, the report and the (empty)
quarantine are under `docs/source-probes/2026-09-02/fantasyfootballcalculator_adp-linkage/`.

### 16.2 FantasyPros — **implemented, retained, and NOT published** (ADR-064)

This is a failed Phase-10 exit criterion, recorded rather than rounded up.

```text
GET https://api.fantasypros.com/public/v2/json/nfl/2026/consensus-rankings
    ?position={QB|RB|WR|TE|FLX|ALL}&scoring={STD|HALF|PPR}&type=draft&week=0
x-api-key: <secret, backend only>
```

`position=ALL` returns `400 Invalid Position` **unless** `type=draft&week=0` accompany it. The
vendor's own valid list: `QB, RB, WR, TE, K, OP, FLX, DST, IDP, DL, LB, DB, TK, TQB, TRB,
TWR, TTE, TOL, HC, P`.

**The response is capped at ten rows, and the cap is the key's tier.** Eight widening attempts
on `position=ALL&scoring=HALF`, all returning ten rows, `count=1777`, `limit=10`,
`public_api_limited=true`, `tier=free`, and the same first player:

`limit=300` · `limit=100` · `limit=25` · `offset=10` · `start=10` · `page=2` ·
`max_results=300` · `ranks=1-300`

No parameter widens the window and none advances it. No rate-limit, quota or tier headers are
returned; the envelope is the only account. Per-position calls widen the population to the top
ten of each: **40 distinct players** across QB/RB/WR/TE, against a documented `count` of 407
receivers and 225 tight ends alone.

**There is no ADP available to this key.** `/json/nfl/2026/adp` → `403 Missing Authentication
Token`. `type=adp` on the consensus endpoint → `200` with the ECR row shape and no ADP-like
field. `/json/nfl/2026/rankings` is a player *catalogue* whose `rank` field is a dict of
availability counts, not per-player values.

**The ECR itself is real and correctly scoped.** `rank_ecr` 1..10 with real names,
`rank_ave`/`rank_min`/`rank_max`/`rank_std` carrying the expert dispersion, `total_experts`
93–109, `last_updated` `"9/02"` (a month and a day, no year, no time — retained as evidence,
never promoted to `source_as_of_utc`). The scoring axis genuinely reorders:

```text
STD   RB: Jahmyr Gibbs, Bijan Robinson, Jonathan Taylor, James Cook III
HALF  RB: Jahmyr Gibbs, Bijan Robinson, Jonathan Taylor, Christian McCaffrey
PPR   RB: Jahmyr Gibbs, Bijan Robinson, Christian McCaffrey, Jonathan Taylor
```

**Identity: two id bridges, no linkage needed.** Over the 40 reachable core rows:

| Field | Populated | Distinct | Resolves through the registry |
|---|---|---|---|
| `player_yahoo_id` | 40/40 | 40 | **36/40** via `IdNamespace.YAHOO` |
| `sportsdata_id` | 40/40 | 40 | **40/40** via `IdNamespace.SPORTRADAR` |
| `cbs_player_id` | 40/40 | 40 | not indexed by this project |

**Budget.** 50 requests/day (half the vendor's stated 100, per roadmap 10.1.3), one request
per second, enforced in code by `RequestBudget`, with a deterministic 12-request call plan
(4 positions × 3 scoring cohorts). The key is read from `FANTASYPROS_API_KEY` in Actions,
sent as `x-api-key` and never as a query string, and never printed, serialized or cached.

**Revisit when** a key's responses omit `public_api_limited` (or set it false) and `count`
equals the rows delivered. `FantasyProsEcrAdapter.semantic_checks` tests that on every
capture; enabling the source is then a one-line change.

### 16.3 Sleeper — player map re-measured, trending verified (ADR-060, ADR-062)

```text
GET https://api.sleeper.app/v1/players/nfl
status 200   bytes = 14,651,318 (13.97 MiB)   records = 12,226   elapsed ~1.2s
```

Phase 0 recorded 12,220 records / 14,640,182 bytes. The payload moved by 11 KB and six records
in a year, which is why the roadmap treats size as an operational fact rather than a schema
contract. The **once-per-day maximum** is the rule that matters and is unchanged.

Identity coverage over the 4,041 QB/RB/WR/TE records: `player_id` 1.000, `sportradar_id`
0.948, `yahoo_id` 0.559, `espn_id` 0.547, `gsis_id` 0.312, `search_rank` 0.974.

**`search_rank` is not ADP.** It is populated on 97.4% of core records and is recorded here
only so its presence is on the record and cannot be rediscovered as an opportunity. Roadmap
10.1.4 forbids using it as pseudo-ADP.

**Trending add and drop.**

```text
GET /v1/players/nfl/trending/{add|drop}?lookback_hours={h}&limit={n}
```

Both return a **bare JSON list** of `{count: int, player_id: str}` — no envelope, no
timestamp, no metadata of any kind. That is exactly why the retained snapshot records the
request parameters: without them the counts are uninterpretable later.

- `add`, 24h/25: 25 rows, counts 17,793 → 259,065.
- `drop`, 24h/25: 25 rows, counts 13,815 → 63,840.
- `limit` honoured exactly: 5 → 5, 25 → 25, 100 → 100.
- `lookback_hours` honoured: 6h vs 24h share 24 of 25 ids; 6h vs 72h share 22 of 25.

Nothing consumes these yet, and that is the point: Phase 12 needs history that already exists
when the season starts, and a feed first captured in week 3 can only describe week 3 onward.

### 16.4 ESPN — still disabled

Not probed and not built on. There is no verified sanctioned public production route that
meets this project's reliability and policy standard (roadmap 10.1.5). Unchanged.

> **Superseded 2026-10-17 for one narrow purpose** — ESPN's public roster and start
> percentages — by section 23 and ADR-112. Every other ESPN quantity is still excluded.

## 17. ESPN player headshots — 2026-09-16 (ADR-087)

**ESPN is not a data source here and its policy state is unchanged: `disabled`.** What was
added is an *image reference*, and the distinction is the whole record.

> **Amended 2026-10-17 (ADR-112, section 23).** ESPN is now `allowed_optional` for its public
> roster and start percentages only. The headshot reference below is unchanged, and "what is
> not used" now reads: every ESPN ranking, projection, ADP, auction value and stat.

| | |
|---|---|
| What is used | the public headshot at `https://a.espncdn.com/i/headshots/nfl/players/full/{espn_id}.png` |
| What is not used | every ESPN ranking, projection, ADP, ownership figure and API endpoint |
| Who fetches it | the visitor's browser, on opening a player card — never the pipeline, never a runner |
| Where the mapping comes from | nflverse `espn_id` (CC-BY 4.0), this project's primary market identity bridge since ADR-019 |
| What is stored | nothing. No image is committed, built into an artifact, or served from this site |
| Attribution | the Data view's "Sources and attribution" section, live |
| Terms | reviewed by the project owner: public and freely accessible with attribution |

**Verified against the 2026 roster, 2026-09-16.** `Jahmyr Gibbs` → `gsis:00-0039139` →
`espn_id 4429795`, which is the id in the address the owner supplied. Coverage over core
positions: **793 of 925 rows (85.7%)**; over rows nflverse reports as active, **494 of 499
(99.0%)**. The 132 unbridged rows are `CUT` (63), `DEV` (47), `RES` (13), `RET` (3), `EXE` (1)
and `ACT` (5) — practice-squad and cut players a fantasy board does not publish.

**No ESPN endpoint was called to build this.** The owner suggested an ad-hoc mapping exercise
against ESPN's public API or a community wrapper; none was needed, because `espn_id` was
already normalized off the nflverse roster, already cross-checked against the `ff_playerids`
mirror with any disagreeing row rejected whole, and already carried on every `CanonicalPlayer`.
Adding a scrape would have introduced a second, unreviewed identity path for a decorative
field — and `AGENTS.md` section 6 is specifically about not doing that.

**The `ff_playerids` mirror is not leaned on here.** It publishes no licence
(`ff_playerids_unlicensed_mirror`), and Phase 10 recorded that the licensing question it raises
was never reached because coverage was sufficient without it. The same holds: the roster alone
carries the bridge for 99% of active players, so nothing about this feature depends on the
mirror.

**If the addresses ever stop resolving**, the product degrades to a monogram on every card and
nothing else changes. There is no coverage gate and deliberately so (ADR-087): a check that
could stop a deploy over a missing picture could take the whole board down for a cosmetic
reason.

## 18. In-season signal layer — probed 2026-09-22 (ADR-091)

**Nothing new is downloaded.** Both signal artifacts (`player_usage.json`,
`team_matchups.json`) are arithmetic over feeds every in-season build already retrieves; what
changed is which of their columns are read, and that each newly read column is declared as
*context* rather than required (§18.3). Probed live against the 2026 release assets, weeks 1–2
complete.

### 18.1 What was measured

| feed | rows | finding that shaped the build |
|---|---|---|
| `load_player_stats` (week) | 2,225 | `target_share` recomputed as the player's targets over the team's targets in the same rows matches nflverse's column exactly. nflverse's `air_yards_share` does **not** — up to 9 points apart on the same rows, a different denominator — so `air_yards_share` is computed here from `receiving_air_yards` over the team's, the same way as target share, and nflverse's column is not read. `passing_epa` and `sacks_suffered` are populated for every passer row. |
| `load_snap_counts` | 2,994 | `offense_pct` is the snap share. 6 of 818 skill-position rows fail the `pfr_id` → `gsis_id` bridge; those players publish a **null** snap share for that week (never 0), and the card draws the week as "played, no value". |
| `load_schedules` | 272 (REG) | `spread_line` and `total_line` are posted for **weeks 3–4 only** at week 2 — about two weeks ahead. `away_rest`, `home_rest`, `roof` and `location` are populated for **every** future game. `temp` and `wind` are **null for every unplayed game** (they are recorded after kickoff), so weather is not published. |
| `load_injuries` | 433 (2026) | The 2026 file is live. The source registry's "the loader refuses seasons after 2025" was true of the Phase-0 library and is stale now; corrected in `config/source-registry.yaml`. Not used: its point-in-time behaviour is unprobed (AGENTS §7), and Sleeper already carries current status. |

**Sign convention, verified two ways.** nflverse's `spread_line` is positive when the **home**
team is favoured — the opposite of the sportsbook display convention. The nflreadr dictionary
says so ("a positive number means the home team was favored"), and on the probed file the sign
agrees with the moneyline favourite on **31 of 31** lined, unplayed games (the moneylines were
read for this check only; no code reads them). `team_expected_margin` re-expresses it from each team's own side —
positive means that team is favoured — and the implied scores are
`(total ± margin) / 2`. A neutral-site game keeps nflverse's nominal home/away and is flagged.

### 18.2 Provenance of the lines

nflverse does not state which sportsbook, or which consensus, its schedule lines come from: the
nflreadr data dictionary and `nfldata`'s `DATASETS.md` were both checked on 2026-09-22 and are
silent. The lines arrive under nflverse's CC-BY 4.0 statement and are attributed to nflverse.
This project publishes the **spread and total only** — no moneyline, no odds price, no
book-by-book quote — inside a JSON artifact with no CSV companion, with the retrieval timestamp
beside every line (`lines_retrieved_at_utc`). Whether the underlying provider's terms add
anything is recorded as a residual rights question (`schedule_lines_context_only` in the
registry), not a blocker; the incident procedure in `docs/SECURITY_LICENSE.md` §12 applies if
it is ever answered the other way, and the build degrades cleanly (§18.3).

### 18.3 Context columns and degradation

`BaseSourceAdapter.context_source_columns` names upstream columns that are read **only** into
published context:

| adapter | context columns | contract |
|---|---|---|
| weekly stats | `passing_epa`, `sacks_suffered` | `WEEKLY_STATS_CONTRACT` 1.1 |
| schedules | `location`, `away_rest`, `home_rest`, `roof`, `spread_line`, `total_line` | `SCHEDULE_CONTRACT` 1.1 |

A missing context column is a **warning** (`source_schema.missing_context_columns`) that nulls
the fields it feeds; a missing required column is still critical. A failure anywhere in the
signal layer is caught and reported as `ros.player_usage_failed` / `ros.team_matchups_failed`,
and the boards publish without the two artifacts — the site renders the card and Pick of the
Week without the role and next-game blocks, which `verify:board` checks on a dedicated
`in-season-no-signals` build.

### 18.4 What stays out

- **ffopportunity** — no field of either artifact derives from it. Its expected points are
  CC-BY-SA 4.0 and publishing a derived per-player figure is the open ADR-086 decision; the
  build metadata carries `expected_points_statement` saying so. Touchdown share and air-yards
  share were taken as the next-best readings.
- **FTN charting** (CC-BY-SA), **ESPN QBR**, **FantasyPros/ECR**, and paid charting (PFF,
  Fantasy Points, SIS) — out of scope for this layer.
- **Play-by-play** — red-zone and goal-line opportunity need it; not built for one metric.

## 19. Weekly start/sit inputs — probed 2026-09-30 (ADR-096)

**One new read, no new source.** Every input comes from nflverse through `nflreadpy`, already
`production_allowed`. What changed is *role*: the schedule's total and spread become an input
to one decision-layer model (never to the intrinsic or rest-of-season models, never a board),
and the injury report is read for the first time, as printed context and a measured base rate,
never as a model input. `config/source-registry.yaml` records both roles
(`weekly_decision_model_input`, `injury_report_context`).

### 19.1 What was measured

| feed | rows | finding that shaped the build |
|---|---|---|
| `load_schedules` 2017–2025 | every REG game | every historical game carries a total and spread (the training set has them on all 155,634 rows), so the model cannot project a game without one: such a game is `lines_pending`, never projected with a missing line the model would read as zero |
| `load_schedules` 2026, week 4 | 16 games | lines posted for every game on 2026-09-30. `roof` is **null for a future game under a retractable roof** (DAL @ HOU): it is recorded after kickoff. The model input takes the stadium's recorded state from its latest earlier home game; the published `roof` stays null |
| `load_injuries` 2026 | 744 | weeks 1–3: 182, 251, 301 rows, of which 61, 105, 119 carry a game designation. Week 4 on a Wednesday: 10 rows, practice participation only, no designation yet (designations arrive Thursday to Friday). Weeks 1–2 total 433, identical to the 2026-09-22 probe |
| `load_injuries` 2017–2025 | per season | the base rates: among designated QB/RB/WR/TE players in scored weeks, Questionable appeared 64.1% of 3,497 reports, Doubtful 1.25% of 400, Out 0.08% of 2,640 |

All nine columns `ffdraft.weekly.injuries` reads (`INJURY_REQUIRED_COLUMNS`) are present in
the live file; a missing one is `InjurySchemaError`, which the build turns into the warning
`ros.injury_report_unavailable` and publishes projections without designations.

### 19.2 Point in time

The file carries no timestamp of its own, so a report is stamped with its retrieval time
(`injuries_retrieved_at_utc`). Whether a completed week's rows are revised later was unprobed
here beyond the unchanged week 1–2 count above; §20.3 records the probe ADR-099 made before
the report became a (shadow) model input.

### 19.3 Attribution and redistribution

The lines keep ADR-091's treatment: spread and total only, no moneyline or odds price, JSON
with no CSV companion, attributed to nflverse with a retrieval time. The designation,
practice participation and primary injury are the league's public report as nflverse
publishes it (CC-BY 4.0), printed per player for the week being projected.

## 20. Game-day context sources — probed 2026-10-01 (ADR-099)

Three questions had to be answered from evidence before the weekly v2 freeze: where each game
is played and whether weather reaches its field, what the two forecast providers publish and
on what terms, and whether the injury report is point in time. The sandbox's egress policy
denies every host involved except GitHub, so — as for Phase 0 (ADR-009) — a runner probe
(`scripts/weather_probe.py`, `.github/workflows/source-probe-weather.yml`) gathered the
evidence and committed it to `docs/source-probes/2026-10-01/weather/`; the injury probes ran
locally against nflverse's GitHub release (`docs/source-probes/2026-10-01/injuries/`).

### 20.1 The venue registry (`config/venues.yaml`, `venues_v2`)

| evidence file | what it holds |
|---|---|
| `venues.json` | for each stadium id the 2017–2026 schedule prints: the English Wikipedia article (title, revision id and time, its coordinates), the linked Wikidata item and its P625 coordinate, and every sentence of the article naming a roof |
| `venue_resolution.json` | the two venues the first pass could not place (below), every schedule stadium *name*'s redirect target and Wikidata item, the infobox `roof` field and roof lines of the article wikitext for the venues nflverse's history cannot settle, and both providers' terms pages (§20.2) |
| `roof_documents.json` (`--phases roofs`) | for the two venues the articles above did not settle, every roof paragraph **whole** from the English and French Wikipedia roof sections and from the architects', builders' and stadium sites' own pages, each with status, final URL and body digest |
| `tests/fixtures/weekly/schedule_stadiums.csv` | every (season, stadium id, stadium name) the schedule prints, with the roof values nflverse recorded |

* **Coordinates** are Wikidata P625 (CC0), rounded to four decimals; they agree with the
  article's own coordinates within 0.3 km everywhere. `tests/unit/test_venue_registry.py`
  checks every entry against the evidence files.
* **Two venues needed resolving.** "Nissan Stadium" is now a disambiguation page (the Titans'
  2027 building has its own article); the 1999 stadium is "Nissan Stadium (Nashville)",
  which "LP Field" and "Adelphia Coliseum" redirect to. "Highmark Stadium" now describes
  Buffalo's 2026 building; the 2017–2025 stadium is "Ralph Wilson Stadium", which "New Era
  Field", "Bills Stadium" and "Rich Stadium" redirect to, and whose lead records it was named
  Highmark Stadium 2021–2025. The registry therefore has two Buffalo entries split by season.
* **Names beat ids.** The 2026 file files Jacksonville's London game under `JAX00` and names
  "Tottenham Hotspur Stadium"; Munich appears as `GER00` (2022, 2024) and `MUN01` ("FC Bayern
  Munich Stadium", 2026) for one building; Houston is "Reliant Stadium" again in 2026; Azteca
  is "Estadio Banorte". Every one of these resolves to exactly one entry, by test.
* **Roof type is the venue's fixed type**, from nflverse's recorded roof history (2017–2025,
  written after kickoff: `outdoors`, `dome`, `open`/`closed`) where the NFL has played there,
  and the article's infobox `roof` field or roof sentences otherwise. Frankfurt and the
  Bernabéu are `retractable` (infobox); Wembley is `open` (infobox "Partially retractable",
  "does not completely enclose it", eleven recorded `outdoors` games).
* **The Melbourne Cricket Ground and the Stade de France are `open`** (`venues_v2`). `venues_v1`
  left both `unverified`: the first probe kept 300-character lines, which cut the Stade de
  France's roof paragraph at "It was designed to easily p…", and the MCG article names roofs
  over stands only. `roof_documents.json` settles both, and each quotation in the registry's
  provenance is checked against it verbatim by test:
  * MCG: COX Architecture, architects of the Northern Stand, "The MCG is a ‘big sky’
    stadium … where climate and weather add interest to the idiosyncrasy and strategy of game
    play"; AusStadiums "Arena roof No"; *The Age* (2025-09-24) "Any move to put a roof over the
    Melbourne Cricket Ground could cost an estimated $6 billion";
  * Stade de France: English Wikipedia (rev 1375923585) "designed to easily protect the 80,000
    spectators without covering the playing field"; French Wikipedia (rev 239899809) "il
    protège les spectateurs sans couvrir l’aire de jeu"; Terraplas "the pitch itself remains
    uncovered". What is "partially retractable" is the lower stand.

  `unverified` stays a registry value for the next venue the evidence cannot settle; such a
  venue fails closed (no roof type, no weather).
* **nflverse's roof label is wrong for three 2026 games abroad**, all open to the sky: the MCG
  (week 1, still `dome` after the game, beside a recorded 57 °F and 4 mph wind), the Stade de
  France (week 7) and the Allianz Arena (`MUN01`, week 10, against two recorded `outdoors`
  games at that building). So wherever a game's venue has a **verified fixed roof** (`open` or
  `dome`) that the schedule's value contradicts or omits, the venue's label is published
  (`team_matchups.roof`, `weekly_projections` `game.roof`) and v1 reads it at serving
  (`ffdraft.weekly.venues.published_roof`, ADR-099); a retractable, unverified or unresolved
  venue keeps the schedule's value. `weekly_context`'s `roof.recorded` stays the schedule's
  own value, so the correction is visible. Over 2017–2025 the rule changes nothing: all 247
  recorded (stadium-season, roof) values at fixed-roof venues already agree
  (`tests/unit/test_weekly_context.py`), and a scan of every 2017–2026 regular-season game
  found exactly these three disagreements.

### 20.2 Forecast providers

| | NWS (`nws_api`) | Open-Meteo (`open_meteo`) |
|---|---|---|
| used for | U.S. venues | every other venue; the forecast archive |
| request | `/points/{lat},{lon}` → `forecastGridData` + `forecastHourly`, resolved every fetch (the grid for a point can change) | `/v1/forecast?hourly=temperature_2m,wind_speed_10m,wind_gusts_10m,precipitation,precipitation_probability&timezone=GMT&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch` |
| units | per layer `uom`: `wmoUnit:degC`, `km_h-1`, `percent`, `mm`; converted, and an unknown unit refuses | as requested (°F, mph, inch, %) |
| time | ISO-8601 `validTime` intervals (start/duration); `updateTime` per product (grid and hourly differ by hours) | hourly instants in GMT |
| horizon observed | about 7.5 days (grid); a kickoff past it is `out_of_range` | 16 days |
| terms (read 2026-10-01) | "open data, free to use for any purpose"; a User-Agent identifying the application is required; the rate limit is unpublished | free API **non-commercial only**, under 10,000 calls a day, 5,000 an hour, 600 a minute; data CC BY 4.0, **attribution required** |

The capture (`ffdraft capture-forecasts`) fetches once per venue per refresh, only venues with
a game in the next eight days and not under a fixed dome — three NWS requests per U.S. venue
(about 30 a refresh) and one Open-Meteo request per international venue (rarely more than
two), far inside both providers' limits even with the news-reactive slots. Open-Meteo values carry
"Weather data by Open-Meteo.com (CC BY 4.0)" wherever the page shows them, and the Data
view lists both providers.

**The forecast archive is not the serving forecast.** Open-Meteo's Historical Forecast API
stitches "the first hours of each successive model run" (from 2021/2022; it "closely tracks
actual conditions"); its Previous Runs API gives each variable "at a fixed lead-time offset"
of 1–7 days, "most models archived from January 2024"; ERA5 is a reanalysis — historical
actual weather, never a forecast. Serving in the U.S. reads NWS's gridded forecast, which
blends different models. The probe reached 371 games of 2024–2025 (newest first, a
25-minute budget) and recorded all three at the kickoff hour; `scripts/weather_error_model.py`
measures the forecast-versus-recorded error from it (289 open-air games with recorded
weather), which `weather_training_parity_v1` uses (docs/MODELING.md §35.3).

| forecast vs game book | wind (mph) | temperature (°F) |
|---|---|---|
| short lead (Historical Forecast) | corr 0.774, MAE 2.31 | corr 0.992, MAE 1.77 |
| day before (Previous Runs, **used**) | corr 0.781, MAE 2.15, residual SD 2.72 | corr 0.983, MAE 2.52, residual SD 3.37 |
| two days before | corr 0.709, MAE 2.37 | corr 0.980, MAE 2.73 |
| ERA5 reanalysis | corr 0.757, MAE 2.25 | corr 0.988, MAE 1.95 |

Precipitation: the game book named precipitation for 18 of 289 open-air games; a short-lead
probability of at least 50% hit 9 of them (0.50, Wilson 95% 0.29–0.71) and flagged 10 of the
271 others (0.037, 0.020–0.067). Eighteen positives is a small sample, and the report says so.

### 20.3 The injury report, point in time (`injury_report_pit_v1`)

| evidence | finding |
|---|---|
| `archive_pit.json` (`scripts/injury_archive_pit.py`) | 2017–2024 files carry `date_modified` per row: **24 of 44,356** rows were last modified after their team's kickoff that week (2018: 2, 2019: 5, 2020: 13, 2021: 3, 2024: 1; at most 38 hours after). 2025 and 2026 files carry **no timestamp** |
| `injuries_2026_T0.json`, `_T1.json`, `_T0_vs_T1.json` (`scripts/injury_pit_probe.py`) | two captures of the 2026 file 1.5 hours apart: byte-identical (same SHA-256 and `Last-Modified`); weeks 1–4 identical by row digest |

What this establishes: for 2017–2024 the archived rows are, with 24 exceptions, the rows as
they stood before kickoff, so training on them is point in time to that tolerance. What it
does not: 2025 and 2026 have no archival evidence, and two same-day captures say nothing
about revisions days later. So the report is a **shadow** input (weekly-startsit-v2's
`lineup` and `defense` families) and published context, never a production model input, and
every refresh now retains a capture (`gameday/nflverse_injuries`, rows plus per-week and
per-row content digests) so that `ffdraft injury-pit-report` can show, row by row, whether a
completed week was ever revised.

### 20.4 Starters, from snap counts

Depth charts changed schema in 2025 and have no pre-2025 draft-time history (ADR-015), so a
"starter" is defined from snap counts, which exist with the same meaning for every season:
`lagged_starters_v1` (docs/MODELING.md §35.2). nflverse's snap-count file gains two context
columns for it, `defense_snaps` and `defense_pct` (`SNAP_COUNTS_CONTRACT` 1.1), and the
schedule contract gains `stadium_id`, `stadium`, `temp` and `wind` (`SCHEDULE_CONTRACT` 1.2).


## 21. Employment evidence and play-by-play — 2026-10-06 (ADR-102, ADR-103)

**Sleeper `team` as current employment evidence.** Already captured daily by `capture-status`
(`/v1/players/nfl`, non-commercial terms, attribution unchanged). ADR-102 reads its `team` and
`status` fields for players the current-season nflverse roster does not list (or lists `CUT`),
only when the capture is at most 48 hours older than the build, and only through an
nflverse-first `sleeper_id` join with Sleeper's own `gsis_id` cross-checked. The previous
season's nflverse roster (already loaded for the preseason universe) supplies identity only. On
2026-10-06: 213 core players on the 2025/2026 rosters had no Sleeper club with status `Active`;
6 had a Sleeper club and no active 2026 roster row (Mixon `SEA` among them, one day after the
reported signing). The nflverse player master's `latest_team`/`last_season` are not employment
evidence.

**`load_pbp` (nflverse play-by-play, CC-BY-4.0 like the rest of nflverse-data; the FTN subsets
are not read).** Field meanings verified against nflreadr's dictionary source
(`data-raw/dictionary_pbp.csv`, retrieved 2026-10-06): `fixed_drive` ("manually created drive
number"), `play_type` (`pass` includes sacks, `run` includes scrambles, `qb_kneel`, `qb_spike`,
`no_play` for timeouts and penalties), `rush_attempt`, `pass_attempt` (includes sacks), `sack`,
`qb_scramble`, `two_point_attempt`, `aborted_play`, `special_teams_play`, `play_deleted`,
`rusher_player_id`, `receiver_player_id` (GSIS ids), `yardline_100`, `season_type`. Measured on
2024: 49,492 rows; 20,007 pass and 15,043 run plays; 148 two-point and 114 aborted plays among
them; 1,133 scrambles (all `run`, QB as rusher); 1,392 sacks (all `pass`, no receiver); 767
non-sack passes with no identified receiver; no special-teams fakes; `play_deleted` 0
throughout; posteam and `fixed_drive` never null on scrimmage plays. Twenty columns are read
through the cached, retrying loader (`nflverse_loaders`) and reduced at once; raw play-by-play
is never committed or served. A missing column is a refusal (`drive_plays`), and any failure
withholds the drive-breadth blocks only. ADR-104 reads `qb_scramble` as well, to count a
quarterback's designed runs (a rush it does not flag). Measured 2026-10-06: never null on a
regular-season rush attempt in 2020–2024 or 2026; scrambles 863 / 910 / 905 / 1,035 / 1,062
(2020–2024) and 243 of 3,421 rush attempts in 2026 weeks 1–4.

## 22. Skill Tree sources — probed 2026-10-14 (ADR-107)

Everything here is read through the cached, retrying loader (`nflverse_loaders`) during
`build-ros`, reduced at once to per-player aggregates, and published only as those aggregates;
no raw row is committed or served. The evidence, dictionaries and reconciliations are in
`docs/experiments/skill-tree-2026-10-14/` (`README.md`, `sources.md`, `report.md`).

**Weekly player stats and snap counts** — the frames every in-season build already loads (the
weekly adapter now also keeps `receiving_yards_after_catch`). Official totals are summed over a
player's games; `passing_cpoe` is a per-week mean and is never pooled (CPOE comes from
play-by-play). Snap counts are keyed by PFR id and bridged to GSIS through nflverse's own pairs
(fail closed); team snaps per game are the highest-share player's snaps ÷ share.

**Play-by-play** — loaded once per build and shared with drive breadth (ADR-103/104), with the
extra columns the tree needs (`epa`, `cpoe`, `air_yards`, `receiving_yards`, `rushing_yards`,
`complete_pass`). Reconciled 2023–2026 for every player: dropbacks = attempts + sacks, targets
= official targets, non-kneel carries = carries − kneels. Every completed REG game through the
cutoff must be present, else the play-by-play readings are withheld for the build. 2026 weeks
1–5: 13,054 skill plays.

**Next Gen Stats** (`load_nextgen_stats`, passing / rushing / receiving; new adapters
`NflverseNextGen*Adapter`, contract `NEXTGEN_STATS_CONTRACT`, recorded live schemas in
`tests/fixtures/source_schemas/nflverse_nextgen_*_2026.schema.json`). Week 0 is the
season-to-date summary for NGS's qualifying population; weekly rows cover qualifying weeks only
and are never summed. Read only when the file's REG weeks end exactly at the cutoff and a
player's NGS volume is within one of his official volume. Columns read: time to throw, rush
yards over expected per attempt, separation, cushion, YAC above expectation. Licensing: no
NGS-specific licence; nflverse's broadly CC-BY 4.0 data with the NFL as owner, attributed "NFL
Next Gen Stats via nflverse"; `NGS_PUBLISHED` removes the readings. Optional: any failure marks
the NGS readings unavailable and nothing else.

**Combine** (`load_combine`, already loaded by the feature pipeline). The raw file supplies every
tester since 2000 for the same-position percentile; a player's time is linked by PFR id → GSIS
only. Historical, dated, never called speed.

**Not used** (EDA §4): `load_participation` (refuses 2026; FTN-supplied after the season, CC-BY-SA
4.0) — so no per-route metric; FTN charting (CC-BY-SA, ADR-086); PFR advanced stats (terms not
reviewed); NGS CPOE and aggressiveness (a second CPOE model; niche).

**Identity gap, resolved (ADR-108).** A PFR id keeps a name's punctuation: D.J. Moore is
`MoorD.00`, and `. ' - _` occur in 232 player-master ids. `normalize_id` used to refuse them, so
those players' snap rows never bridged and the tree published "not covered". It accepts them
since 2026-10-15. The registry entry `known_issues.pfr_id_with_period_refused` records the
measured effect on model inputs and outputs. A snap share can still read "not covered" when
no snap row exists or an id has no single GSIS match (a bridge conflict fails closed).

## 23. ESPN roster and start percentages — probed 2026-10-17 (ADR-112)

Machine-readable evidence: `docs/source-probes/2026-10-17/espn-ownership/report.json` and
`summary.md`, regenerable with `uv run python scripts/probe_espn_ownership.py`. Registry entry:
`espn_fantasy_ownership` (`allowed_optional`, non-commercial only).

### 23.1 The route, and why this one

| | global `/seasons/{y}/players` | league default `/seasons/{y}/segments/0/leaguedefaults/3` |
|---|---|---|
| `X-Fantasy-Filter` | **contents ignored** — any filter returns all 11,618 players | honoured: `limit`, `sortPercOwned`, stats and rank filters; invalid values answer 400 |
| Universe | 2,675 rows with ownership (IDP included) | 1,052 (QB/RB/WR/TE/K/DST) = the global list's set for those positions, 0 value disagreements |
| Count header | 0 when any filter is sent | `X-Fantasy-Filter-Player-Count: 1052` = rows returned |
| `players_wl` view | `percentOwned` only | `percentOwned` only |
| `kona_player_info`, stats and ranks filtered | 45 MB decoded (not trimmable) | **463 kB wire / 2.5 MB decoded**, both percentages on all 962 core rows |

The adapter uses the right-hand column with
`{"players":{"limit":2000,"sortPercOwned":{...},"filterStatsForSourceIds":{"value":[99]},"filterRanksForScoringPeriodIds":{"value":[99]}}}`.
`99` is a value no stat source or period has, which makes ESPN drop those arrays server side.
League defaults 1, 3, 5 and 6 are identical, and 2 and 4 answer 404.

### 23.2 Fields and semantics

| field | measured | treatment |
|---|---|---|
| `percentOwned` | 0–100, two decimals; 0.0–99.93; 128 core rows at 0.0 | `percent_rostered`; 0 is a valid reading |
| `percentStarted` | present on 962/962; 0.0–99.75; never above `percentOwned` | `percent_started`; **denominator and week not stated by ESPN** |
| `scoringPeriodId` request param | 0, 1, 5, 6, 7, omitted → byte-identical ownership | not sent; none claimed |
| season `currentScoringPeriod.id` | 6 on 2026-10-17 | recorded as "the period ESPN reported as current at retrieval" |
| `date` | epoch ms per player; :30-past cadence; 31 rows > 24 h old | `source_updated_at_utc`, kept apart from our retrieval time; freshness is judged on retrieval |
| `percentChange` | −1.91 to 11.35, window unstated | retained privately, published nowhere |
| `leagueType` | 0 on every row | compared across baseline and current; a change makes the pair `incomparable` |
| ADP, auction value, draft ranks, projections, stats, outlooks | present | discarded in the adapter |

### 23.3 Identity

Against nflverse 2026 + 2025 rosters (1,254 registry players), 885 of the 962 core ESPN rows
resolve through the verified `espn_id` crosswalk. **Every row rostered ≥ 1% resolves (268/268).**
The 77 rows that do not are all under 1%, and none is ambiguous. Joins run from the canonical
board player to ESPN, never the reverse, and never by name. A shared `espn_id` is poisoned in
the registry and both players fail closed.

### 23.4 Rights and the owner decision

Reachability is not licence. ESPN links the Disney Terms of Use (last updated 2024-05-24):

* §2.A and §3.G: personal, noncommercial use only.
* §2.B.x: no access, monitoring, copying or extraction "using a robot, spider, script, or other
  automated means", and no data mining or web scraping.
* §2.A: "no right to reproduce, distribute, communicate to the public".

There is no sanctioned public API, and the API host's `robots.txt` answers 403. **On 2026-10-17
the project owner reviewed these clauses and chose to enable the capture and public display for
this non-commercial project, with attribution.** That is recorded as an owner decision and not
as clearance. The obligations this project keeps:

* one retrieval per America/New_York day;
* a descriptive User-Agent;
* no cookies, login or league ids;
* bounded transfers;
* attribution on every surface that shows a percentage and in the Data view;
* a statement that the numbers describe ESPN leagues;
* no server-side CSV of ESPN values;
* the full universe kept in the private store only.

### 23.5 Cost and cadence

| measure | value |
|---|---:|
| requests per capture | 2 |
| bytes on the wire / decoded | 463,301 / 2,490,153 |
| request duration | 0.68–1.12 s |
| peak RSS (process) / import-only baseline | 178.5 / 144.5 MB |
| retained per day | 20,962 B gzipped rows + 2.3 kB manifest |
| reuse | a valid same-day capture is reused without a request |

ESPN's CloudFront answers `cache-control: max-age=300` or `max-age=5` and varies on
`x-fantasy-filter`.


## 24. Sleeper trending feeds — coverage probed 2026-10-21 (ADR-114)

Probe: `scripts/probe_sleeper_trending_coverage.py`; evidence (aggregates only, no player rows)
in `docs/source-probes/2026-10-21/sleeper-trending-coverage/`. Official documentation
(`https://docs.sleeper.com/#trending-players`) lists two parameters — `lookback_hours`
(default 24) and `limit` (default 25) — and no pagination, season, position or per-player
add/drop route.

### 24.1 What was measured

* **A 100-row ceiling.** `limit` 101, 250, 500, 1000 and 5000 each returned exactly 100 distinct
  ids — the same id set as `limit=100` — on both `trending/add` and `trending/drop`. Every
  `lookback_hours` from 1 to 168 is honoured (different counts and floors) and also capped at 100.
* **A descending top-N list.** Responses are sorted by count, and `limit=25` is an exact prefix of
  the `limit=100` order on both feeds. That is the evidence behind reading an absence as *at most
  the smallest count present* (the feed's floor). Ties at the floor may be cut, so the bound is
  inclusive.
* **No hidden pagination.** `offset`, `page`, `skip`, `start`, `cursor`, `after`, `position`,
  `season`, `week`, `order`, `sort` and `min_count` all answered HTTP 200 and none changed the
  returned population against baselines fetched before and after (baseline drift 0 ids).
* **Our universe.** The configured-season identity spine (nflverse 2026 + 2025 rosters, the
  builds' own registry) has 987 QB/RB/WR/TE with a verified `sleeper_id`, 212 without one and 0
  ambiguous. On the probe's snapshot the add feed observed 83 of them, the drop feed 77, both 29
  (2.9%), neither 856. 17 add rows and 23 drop rows reached no canonical player (kickers,
  defences and unmapped ids).
* **Retained history.** 76 captures from 2026-09-10 to 2026-10-21, all `limit=100` over 24 h:
  8,864 of 12,032 player-snapshot rows (73.7%) appear in only one feed.

### 24.2 Decision

Complete daily add and drop counts for the player universe are **not obtainable** from any
documented route, and none is implemented or claimed. The trending route has no season selector,
so its population is Sleeper's whole platform, not 2026 leagues alone. The product keeps the
documented 24-hour `limit=100` request, and publishes each side's observability (ADR-114):
observed, outside the top 100 (with the floor as a labelled upper bound), no or ambiguous Sleeper
id, stale, or unavailable. A net is exact only with both sides observed. Different windows are
never combined, retained snapshots are never re-read as calendar-day totals, and old captures are
read under the same rule, because they made the same 100-row request.

### 24.3 The traced example

The 2026-10-17T11:24:45Z capture (private retained store) carried Tyler Allgeier at 549,030 adds
and not in the drop feed, whose smallest count was 17,444. The board published his drops as 0 and
his net as +549,030. Under ADR-114 the same bytes read: drops outside Sleeper's top 100, at most
17,444; net at least +531,586.

## 25. Insights inputs — 2026-10-27 (ADR-116)

No new source and no new request. Insights (`ffdraft.insights`) reads, inside the same in-season
build, sources every other in-season artifact already reads, under roles recorded in
`config/source-registry.yaml` (`inseason_insights_context`):

* **nflverse** weekly player stats and snap counts (appearances, points per preset, receptions,
  yards, touchdowns, team totals from the same rows) and the season's play-by-play reduced by
  `drive_plays` (drive breadth's reduction) to per-player and per-team red-zone (yardline ≤ 20) and
  inside-five (≤ 5) carries and targets. Red-zone counts are published only when every scheduled
  team-week through the cutoff is present in play-by-play; otherwise none are. CC-BY 4.0,
  attributed on every story and exported image that cites them. No raw row is published.
* **ESPN** rostered % (ADR-112's published readings for Opportunity Board players): printed for a
  story's subject and used as the upside family's roster ceiling. Only an `observed` reading is a
  number; every other state is unknown, never 0%. Attribution and "ESPN leagues, not yours" travel
  with every story and image that shows one (the ADR-112 owner decision's obligations).
* The weekly start/sit model's published distributions and explanations, the weekly context's
  listed absences (the league's official report), and the Opportunity Board's roster code and
  employment reading (the build-time pre-screen) — all published artifacts of the same build.

Not read: Sleeper adds and drops (no story needs a crowd signal; a low ESPN share does not require
the crowd to have started adding), ffopportunity expected points (ADR-086), participation/routes
(unavailable for 2026), Next Gen Stats.

## 26. Retained schedule lines — 2026-11-06 (ADR-117)

No new source. The weekly start/sit model reads nflverse's posted total and spread for the one
game it projects (§18, ADR-096), and a game without them is `lines_pending`. On 2026-11-06 that
rule cost a whole slate: `nflverse/nfldata`'s automated update at 11:45:17Z (`63cbbc1`) emptied
the odds columns (moneylines, `spread_line`, spread odds, `total_line`, over/under odds) of all
14 unplayed week-9 games while the completed Thursday game kept its lines, and the update at
11:55:20Z (`13d8e46`) restored them. The refresh at 12:32Z read the `nflverse-data` schedules
release built from the blank state (through the build's day-keyed cache) and published 1,437
`lines_pending` records. The three builds before it (Nov 4, Nov 5 12:31Z and 22:53Z) lined 30 of
30 teams. Traced in the `nfldata` history (`data/games.csv`, every commit from 2026-11-05T20:35Z
to 18:15Z on Nov 6, week-9 unplayed games lined per commit: 15/15 … 14/14, **0/14** at 11:45:17Z,
14/14 from 11:55:20Z); the two states are committed as
`tests/fixtures/weekly/schedule_lines_2026w09.json`.

**What is retained.** `ffdraft capture-schedule-lines` (daily-refresh capture job, before every
in-season build, never a gate) downloads the schedule fresh — not through the build's cache — and
retains under `gameday/schedule_lines/<season>/<key>/` one row per REG game kicking off within 15
days: `game_id`, `season`, `week`, `home_team`, `away_team`, `kickoff_utc`,
`kickoff_time_published`, `spread_line`, `total_line` (null when nflverse posted none, so the store
records when the source had no line), with the capture time as the snapshot key and per-week
counts in the manifest. No moneyline or odds price is retained, as none is published (§18.2). The
store is private (ADR-049); the capture is re-hashed by `validate-market-history`.

**How it is used.** `pregame_line_reuse_v1` (ADR-117 §3): only for the serving build's target
week, and only for a game whose schedule row lacks a line — the newest retained observation of the
same game with both lines, observed before kickoff, at or before the build, at most 48 h old. Every
published game says `line_source` (`schedule` · `retained` · none) and when the lines were
observed. Training and evaluation rows never pass through it; a retained observation is pregame by
construction, never a closing line.

**Rights.** Unchanged: nflverse CC-BY 4.0, attributed; spread and total only; the residual
question about the upstream book stays recorded as `schedule_lines_context_only`.


## 27. The team a player was on at a past draft (2026-12-23, ADR-119)

**The gap.** nflverse has no roster before 2025 that says when it was observed, and its week-1
files postdate the draft (ADR-018, ADR-022). So v1 does not know a free agent changed teams.

**The source.** `files/db_playerids.csv` in `github.com/dynastyprocess/data`, which
`load_ff_playerids` already reads. It is rewritten weekly and lists each player's current team.
Its Git history keeps every version with the time it was committed. For 2020–2026,
`config/anchor-team-snapshots.yaml` pins the last such commit before that season's draft anchor
by hash, time and SHA-256. The loader refuses a commit after the anchor or a changed file.

**Verified 2026-12-23.** All seven commits precede their anchors by about five days. Of the
skill players eligible in each season 2021–2025, 84–94% have a team or free-agent entry; 2020
has 76%. Every drafted rookie of 2020–2025 is matched, by draft slot, with no disagreement
where the file also has his `gsis_id`.

**Rights.** The repository's `LICENSE` is GPL-3.0, which corrects the earlier note that the
mirror states no licence. Nothing from the file is committed or served; only the seven columns
in the registry entry are read. FantasyPros ranks sit in *other* files of the repository and
remain `benchmark_only` (ADR-014).

**Rejected for the same job.** nflverse week-1 rosters and depth charts (after the draft), and
any `latest` file with no commit time.
