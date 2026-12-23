# Session State

This file is durable cross-session state for coding agents. Keep it concise and factual.

## Current phase

**Draft model v2 for 2027 — 2026-12-23 (ADR-119).** On `claude/adoring-turing-aoseqh` from `main` at
`311c6d0`. Nothing served changes.

* **Result.** `intrinsic-anchor-blend-v2` passed `draft_v2_holdout_v1` on 2026 weeks 1–15: drafted
  pool MAE 50.2 → 45.2, all players 18.6 → 16.9, both intervals clear of zero. The 2018–2025 folds
  show a much smaller gain (0.4 on the pool); expect that, not 5.0. It still trails ADP's order.
* **2026 is spent.** Do not tune anything against it. It may train the 2027 refit once week 17 is
  final.
* **Traps found.** Filling a missing GSIS id from a later `db_playerids.csv` leaks who lasted.
  `paired_bootstrap` counts a player once per scoring preset; use
  `draft_v2.evaluate.clustered_bootstrap`. A position's scoring level in one season does not carry
  over to the next, so the depth stage removes it.
* **The Scorecard** (ADR-118) merged to `main` the same day and is merged here.
* **Next gate:** owner review, then the steps in OPERATIONS §16.17.

## Previous phase

**Issue #77, a truncated-download retry, and the Scorecard — 2026-12-23 (ADR-118, PRD CR-038).** On
`claude/hopeful-newton-7z3m51` from `main` at `311c6d0`.

* **Issue #77** is the automatic announcement of `weekly-startsit-v2`'s first look: insufficient
  evidence, no action (OPERATIONS §16.9). Unrelated to the two failed refreshes of 2026-12-01, which
  read truncated nflverse parquet served as HTTP 200; `sources/nflverse_http.py` now retries those.
* **Scorecard.** A tab and a daily `build-scorecard` step. One measure (`right_calls_v1`): of two
  players at a position, did the higher-ranked one score more; always beside a simple rule on the
  same pairs. Weeks 1–15 PPR: rest of season 71.1 v 67.5 (ahead), Start/Sit 67.6 v 64.9 (ahead),
  draft 65.3 v ADP 67.7 (too close to call, and behind in every week and preset so far).
* **Facts for the next session.**
  * `scorecard.json` belongs to **neither bundle** (`validate.py` `_STANDALONE_ARTIFACTS`), because the
    final grades arrive after week 17, when only the draft bundle is built.
  * Past ROS boards are not retained; the build replays the frozen model at each cutoff and refuses to
    grade it if the newest replay does not match the published board.
  * **Never grade `v2` or use a grade to change a model.** Tests hold both.
  * The size model carries a 17-week scorecard; WMM cold-visit headroom is 2.3 kB.
* **Next gate:** owner review; after merge, check the first refresh's *Scorecard* summary line.
  Before 2027-01-06, decide on the traded-player double count in `weekly/prospective.py` (TASKS).

Validation of this pass (local, `PLAYWRIGHT_CHROMIUM_EXECUTABLE` set):

```
pytest (unit, contract, leakage, data_quality, integration, model)   all pass
ruff check / format --check · mypy                                   clean
tsc · eslint                                                         clean (4 pre-existing warnings)
vitest                                                               1,284 passed, 1 skipped
playwright chromium + mobile + a11y + smoke-chromium                 391 passed
verify:budget on the size model                                      0 failures; Scorecard 11.8 of 15 kB
build-scorecard, package-site-data, validate-artifacts (real data)   pass, 0 critical, 0 warning
not run: smoke-firefox, smoke-webkit (browsers not installed here); a production daily-refresh
```

Previous pass: **Skill Tree comparisons, portraits for every card, weekly lines that survive an upstream blank —
2026-11-06 (ADR-117, PRD CR-037).** On `claude/dreamy-curie-6z2zv4` from `main` at `ce9fe82`.
Three owner reports, each reproduced on retained artifacts (runs `40690404597`, `42217730020`).

* **Weekly lines (root cause).** `nflverse/nfldata` `63cbbc1` (2026-11-06T11:45:17Z) blanked the
  odds of all 14 unplayed week-9 games; `13d8e46` restored them ten minutes later; the 12:32Z
  refresh read the blank release and published 1,437 `lines_pending`. Fix: `capture-schedule-lines`
  (capture job, fresh download) + `pregame_line_reuse_v1` (same game, both lines, pregame, ≤ 48 h),
  provenance on every game (`weekly_projection` 1.2, `weekly_game_context` 1.1,
  `ros_build_metadata.weekly.lines`), `unmodelled` published instead of dropped, two build
  warnings and a *Start/Sit lines* summary section. Replay (live nflverse, blank re-applied, one
  capture): 0 `lines_pending`, all 15 games projected in every preset.
* **WMM.** Data gaps (typed causes) are explained once with freshness and Reload, never counted as
  decisions, still block Simulate; finals once; locks; fingerprint/proposals invalidate correctly.
* **Skill Tree.** Pierce reconciled (96/37 = 2.59; Oct 28 60/60 → 0.0; Nov 6 65/66 → 1.5 after
  Jacobs qualified). Convention kept; validator re-derives ranks independently. Ten-tick banded
  meter; lazy comparison over `skill_cohort/<POS>.<metric>` slices named by four per-position
  indexes; `player_skill_metric` 1.1 `display_name` names members no board publishes.
* **Portraits.** `portrait_population_v1` over every card surface (rewritten by `build-ros` in
  season); player-master gap fill by GSIS id; validator checks the union. Nov 6: 575 → 720 of 729;
  merged-code replay on Nov 7 data: 719 of 728, Cousins covered, all 553 weekly players covered.
* **Payload** (size model, all met, none raised): first visit +985 B; card +134 B; tree 18.2/25 kB;
  WMM cold 447.3/450 kB (headroom 2.7 kB); new comparison 9.7/15 kB, repeat 0 B.
* **Facts for the next session.**
  * Agents ran in worktrees; the three branches (`worktree-agent-*`) are merged here. Remove the
    `.claude/worktrees/` directories before any repo-wide lint (ESLint scans them and runs out of
    a 2 GB heap).
  * The size model ranks cloned Skill Tree cohorts (`_rank_skill_cohorts`); without it the
    comparison correctly refuses to draw and `verify:budget` times out.
  * Replay tooling: `docs/source-probes/2026-11-06/weekly-lines/replay_nov6.py` (needs network).
  * Browser fixtures: `WeeklyFixtureMode` (`normal`, `friday`, `outage`) and the e2e scenario
    `in-season-lines-outage`.
* **Next gate:** owner review; after merge, the first in-season `daily-refresh` writes the first
  `schedule_lines` capture and in-season portrait set — check the summary's lines table and
  `ros_build_metadata.player_headshots`.

Validation of this pass (local, Chromium 1243 via `PLAYWRIGHT_CHROMIUM_EXECUTABLE`):

```
uv run ruff check . ; ruff format --check . ; mypy   # clean; 220 source files
uv run pytest                                        # 2,369 collected, exit 0
build-fixture-artifacts + validate-artifacts         # pass 0/0; goldens regenerated
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 1,261 passed, 1 skipped
playwright chromium + mobile + a11y                  # 369 passed
npm run e2e:size-model && verify:budget              # all met (numbers above)
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok
visual QA captures (tree, compare, WMM readiness)    # 0 problems
```

Previous pass: **Insights: deterministic weekly stories, one shareable card per finding — 2026-10-28 (ADR-116,
PRD CR-036).** On `claude/kind-pasteur-c8py15` from `main` at `6f7e617`. An in-season tab that
answers "is my disappointing starter still getting the ball; who has a real route to a big week at
low roster share; whose role just opened; is that streak backed by usage; what does the season look
like per game?" — as stories built from published evidence, never a score.

* **Rules.** `insights_v1`: fixed Last-3 window (recent form's calendar weeks W−2..W) against every
  earlier week; six families — `volume_vs_results` (lagging, shrinking), `weekly_upside` (ceiling
  under 50/25/10% ESPN rostered, ordered by P90 then P50), `opportunity_opening` (prospective,
  observed; backfield, receiving and passing rooms — a QB change is the passing room),
  `role_battle` (backfield, receiving; scoring-independent), `streak_watch` (breakout,
  production_without_role, quiet_role_growth), `pace_perspective` (per_game_hidden, overlooked).
  Thresholds reuse `breakout_v1` / `usage_signals_v1` / weekly-context constants (table in
  ADR-116). `insights_select_v1`: one story per player per preset, family round-robin with caps
  3/2/3/2/2/1, team cap 2, lead ≤ 12, variant cap 8.
* **Artifact** `insights` (`insight_story` 1.0) built last in `run_ros_build`; downstream only
  (boundary test, golden diff limited to the manifest, ROS metadata and the new files). Served as
  `insights/<scoring>` (feed + full account as `meta`, every preset, empty when nothing qualified)
  and lazy `insight_evidence/<scoring>`; the manifest keeps a six-field summary.
* **Validator** `insight_checks.py` (independent of the builder): printed numbers ⊆ evidence,
  forbidden-claim stems, per-predicate re-checks, selection caps, cross-checks against usage,
  recent form, actuals, weekly projections (kickoff after the build) and ESPN.
* **Time.** Build-time pre-screen (Out/Doubtful, reserve lists, unsigned) is a strict subset of
  ADR-101; the page re-applies the full policy and kickoff at the reader's clock (30 s tick) and
  withdraws a story in place, including on a page left open across kickoff.
* **Degradation.** Actuals or usage missing → withheld; ESPN or projections missing →
  `weekly_upside` unavailable; recent form missing → `streak_watch` unavailable; incomplete
  play-by-play → red-zone counts withheld, never partial. Each family states its reason.
* **Page.** Tab after My Leagues (`Opp`/`Leagues` short below 1024px); `ins`, `ceil`, `story`+`ed`,
  `share` URL state; search; story → player card; share view at 1200×675 / 1080×1350 rendered
  from the record with embedded self-hosted fonts; Download PNG, Copy link, Copy summary.
* **Real data** (live week-7 slices + 2026 nflverse frames, outside the pipeline, not committed):
  226 stories (PPR 72, HALF 75, STD 79), 12 lead each, every family published, all checks pass.
* **Payload** (size model, base and branch on one machine, all budgets met, none raised): first
  visit 346,628 → 347,634 B; WMM cold 443,390 → 444,404 of 450,000 (headroom 6,610 → 5,596);
  Insights tab +45.3 kB (50), feed slice 21.1 kB (25), evidence 10.8 kB (15), share 6.0 kB (8).
  The +1.0 kB shared cost is the manifest (+139 B) and the app shell (~870 B: tab, URL params,
  loader) — cut from +1.5 kB; nothing else is left to move without touching other tabs.
* **Facts for the next session.**
  * Real-data replay: decode the deployed slices and load nflverse frames through the adapters,
    then call `ffdraft.insights.build_insights(...)` directly (nothing in the repo automates it).
  * The browser fixture (`web/tests/fixtures/insights.ts`) has modes `present`, `absent`,
    `withheld`, `empty`, `degraded`; the in-season e2e build adds `in-season-insights-degraded`.
  * Visual QA: `node docs/visual-qa/2026-10-27-insights/capture.mjs` after `npm run e2e:build`.
* **Next gate:** owner review; after merge, the first in-season `daily-refresh` publishes the first
  real Insights — check `ros_build_metadata.insights` (families, counts) and the served sizes.

Validation of this pass (local, Chromium from `/opt/pw-browsers`):

```
uv run ruff check . ; ruff format --check . ; mypy   # clean; 367 files; 219 source files
uv run pytest                                        # 2,284 passed, 4 deselected (live)
build-fixture-artifacts + validate-artifacts         # pass; goldens regenerated (manifest only)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 1,203 passed, 1 skipped
playwright chromium + mobile + a11y + smoke-chromium # 378 passed
npm run e2e:size-model && verify:budget              # all met (numbers above)
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok
visual QA capture                                    # 0 overflow, 0 clipped, 20 exports exact size
```

**Fix: daily-refresh `verify:board` momentum span — 2026-10-22 (ADR-114 amendment).** Run
39678490433 failed on 50 Opportunity rows: the page prints the add trend over `add_span_days`
(series 2.0), the verifier expected `span_days`. Verifier, momentum sentence and the two CSV
add-trend columns now use the add side's span/count; both fixtures carry an add-late player
(index/seed 5) so the in-season fixture reproduces it. **Next gate:** merge, re-run
`daily-refresh`, confirm `verify:board` and the first 1.1 manifest.

**Sleeper per-side observability; card controls, bye filter, methodology on Data — 2026-10-21
(ADR-114, ADR-115, PRD CR-034/CR-035).** On `claude/magical-maxwell-0s0xat` from `main` at
`ee863cc`.

* **Sleeper.** Each trending feed is a descending top-100 list — a measured ceiling (limits to
  5,000, windows 1–168 h, 12 undocumented parameters: no change). Complete counts are not
  obtainable and not claimed. Every side is now `observed` / `not_in_feed` (floor as a labelled
  bound) / `no_sleeper_id` / `ambiguous_sleeper_id` / `stale` / `unavailable`; a net is exact only
  with both sides, else `≥ +N` / `≤ −N` or a dash. Contracts: opportunity 1.3, series 2.0
  (`behavior_trend_v2`), capture manifest 1.1 (partial captures kept). Traced the owner's case:
  2026-10-17T11:24:45Z, Allgeier 549,030 adds, drops absent (floor 17,444), shown +549,030.
  73.7% of retained player-snapshot rows had been one-sided and zero-filled.
* **Audit (live build).** Pick of the Week unchanged in all five sets; YOLO net-add bars changed
  at every position (`docs/source-probes/2026-10-21/sleeper-trending-coverage/selection-audit.json`).
* **Card.** The phone head's leftover padding pushed ✕ 12px into the rail gutter (6.41 × 25.77 px
  overlap). Padding 0; gutter = `--space-3 + --detail-close-size + --space-2`. 0/160 overlaps.
* **Bye filter.** `nobye=1` on ROS and Start/Sit; ROS fetches `team_matchups/all` only while on.
* **Copy.** Board methodology moved to Data → *Reading the boards* (lazy `BoardGuide.tsx`).
* **Payload (size model, main → branch).** First visit 345.7 → 346.8 kB; WMM cold 442.4 → 443.5
  of 450 kB (6.5 kB headroom); card +24.3 → +25.0 kB; Rising Stars 120.7 → 127.7 of 130 kB (the
  size model now models per-side nulls instead of zeroing 70% of counts — on the live series
  contract 2.0 is ~2.6 kB *smaller*); YOLO 112.5 → 114.7 of 125 kB. No budget changed.
* **Profile (4× CPU, Pixel 7, size model).** ROS bye toggle max 3.9 s vs the Position control's
  3.9–7.1 s on the same board (pre-existing ROS re-render cost); Start/Sit ≤ 0.26 s. 1 request on
  first ROS enable, 0 after. Heap: ROS +2.3 MB per selection change on main *and* branch
  (pre-existing; follow-up suggested); bye filter adds one ~6 MB bundle, no per-cycle growth.
* **Facts for the next session.**
  * The private store is `jeisey/jeisey-tiers-market-data` (sparse-clone `behavior/` to trace).
  * The browser fixture (`web/tests/fixtures/artifacts.ts`) is 1.3/2.0: rank 16 (Jalen Marsh) is
    add-only, rank 18 (Jaylin Lane) is in neither; SF and PHI are week 9 byes.
  * `verify-real-build.mjs` re-derives Adds/Drops/Net text from states and floors, and the
    momentum span from `add_span_days ?? span_days`.
* **Next gate:** owner review; after merge the first in-season `daily-refresh` writes the first
  1.1 manifest — check `ros_build_metadata.behavior.coverage`.

Validation of this pass (local, Chromium 141.0.7390.37):

```
uv run ruff check . ; ruff format --check . ; mypy   # clean; 358 files; 211 source files
uv run pytest                                        # 2,209 passed, exit 0 (live deselected)
build-fixture-artifacts + validate-artifacts         # pass; goldens regenerated, deterministic
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 1,118 passed, 1 skipped
playwright chromium + mobile + a11y + smoke-chromium # 361 passed
verify:board on nine fixture builds                  # 0 failures; 57 behaviour cells checked
npm run e2e:size-model && verify:budget              # all met
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok
```

**Recent form and breakout categories — 2026-10-21 (ADR-113, PRD CR-033).** On
`claude/loving-faraday-f3i224` from `main` at `09d54f0`. The Opportunity Board answers "whose
recent production and role beat his season rank — sustained, or one big game?"

* **Rules.** `recent_form_v1`: Last 1/2/3/4/6 completed calendar weeks ending at the cutoff (the
  same weeks for everyone; shorter early in the season, stated), ranked by total points over
  every appearing QB/RB/WR/TE, per preset, from season actuals' frames, positions and
  completeness check (withheld with them). `breakout_v1`: gates in order — a game in the window;
  recent rank in band (QB/TE ≤ 12, RB/WR ≤ 24); ≥ 2 games before the window; better than season
  rank by ≥ 3 places and ≥ 30%; no missed team game after the latest appearance; latest game a
  top-band weekly finish. Takeover = 3 consecutive strong appearances + role; Sneaking = 2 +
  role; Eyebrow = latest strong. Role per position (ADR-113 table); missing role facts →
  `insufficient`, never a weaker badge. Heuristic, versioned, published in metadata.
* **Artifact** `recent_form` (`recent_form_record` 1.0) + `ros_build_metadata.recent_form`;
  served `recent_form/<scoring>`, Opportunity only. The validator re-derives every rank and
  category. No other artifact changes (golden diff, invariance test).
* **UI.** `last=` (default 3) and `form=` URL params; one Recent column (`TE3 +12`, `9.5/g · 3g`)
  with Rank and ±Szn sort buttons; badge button on the name → lazy evidence dialog; census line;
  14 CSV columns; full CSV labelled *season only*. Net adds steps aside 768–1439px with a window
  on (slack 99/117/82 px at 1024/1280/1440).
* **Payload.** First visit 339.9 → 345.7 kB (+4.2 kB JS, +1.0 kB manifest); Opportunity +33.9 kB
  slice (budget 40 kB); window switch 0 B; WMM cold 442.4/450 (8 kB headroom left).
* **Facts for the next session.**
  * The browser fixture's twelve off-board TE peers (`FIXTURE_TE_PEERS`) give TE Zach Ertz a
    genuine Takeover in PPR; they moved his season rank TE3 → TE15 in PPR, which is why two
    RoS-vs-Szn sort expectations now name Ertz.
  * The table's sort state drops a sort on a column that disappears (Season lens).
  * Pre-existing: any Opportunity selection change re-renders every row (~1 s at 1×, 4–6 s at
    4× on the size model); this change adds ~10–15% to it.
* **Next gate:** owner review of the PR; after merge, the first in-season `daily-refresh` is the
  first live recent-form build — check `ros_build_metadata.recent_form.status` and categories.

Validation of this pass (local):

```
uv run ruff check . ; ruff format --check . ; mypy   # clean; 356 files formatted; 211 source files
uv run pytest                                        # 2,185 collected, exit 0 (4 live deselected)
build-fixture-artifacts + validate-artifacts --require-serving  # pass; goldens deterministic
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 1,095 passed, 1 skipped
playwright chromium + mobile + a11y + smoke-chromium # 352 passed
verify:board on nine fixture builds (incl. in-season-no-recent)  # 0 failures
npm run e2e:size-model && verify:budget              # all met
measure-recent.mjs (1x, 4x)                          # ADR-113 Evidence
docs/visual-qa/2026-10-21-recent-form/capture.mjs    # 0 overflow, 0 clipped, 0 console errors
```

**ESPN roster and start percentages — 2026-10-17 (ADR-112, PRD CR-032).** On
`claude/compassionate-dirac-0wbo39` from `main` at `912a299`.

The site now publishes ESPN's public roster and start percentages. They are optional context
and never a value.

The firewall:

* The intrinsic, ROS, weekly, DraftValue and tier models, and Pick of the Week, do not read
  them.
* `test_ownership_invariance` proves every value artifact is byte-identical with and without
  ESPN.
* The forbidden-feature guard refuses ESPN's field names and lineage.

* **Owner decision.** The Disney Terms of Use (§2.A, §2.B.x, §3.G) restrict automated access
  and redistribution. On 2026-10-17 the owner chose to enable the capture and display for this
  non-commercial project, with attribution. ADR-112 and `config/source-registry.yaml` record
  this as an **owner decision, not legal clearance**. The registry names the revisit
  conditions.
* **Source facts, verified** (`docs/source-probes/2026-10-17/espn-ownership/`).
  * Route: the league-default route `…/segments/0/leaguedefaults/3?view=kona_player_info` with
    the verified `X-Fantasy-Filter`. The global `/players` route ignores the filter (45 MB).
  * Completeness: rows equal the `X-Fantasy-Filter-Player-Count` header (1,052) and stay below
    the limit.
  * Size: 463 kB on the wire, 2.5 MB decoded, 962 QB/RB/WR/TE rows. Scale 0–100.
  * `scoringPeriodId` changes nothing.
  * Identity: 885 of 962 resolve by `espn_id`. All 268 rows rostered ≥1% resolve, and none is
    ambiguous.
* **Unverified, stated on the site.**
  * `percentStarted`: its denominator and which week's lineups it counts.
  * `ownership.date`: what it means.
  * `percentChange`: its window. It is not used; changes are computed from retained captures.
* **Capture.** `ffdraft capture-espn-ownership`, the `daily-refresh` step `espn`.
  * It runs in season only, never on a news slot, honours `skip_capture`, and is
    `continue-on-error`.
  * It makes two requests, with bounded bytes, retries and timeouts. A capture is refused when
    its rows differ from ESPN's own count.
  * The snapshot is append-only and hashed, under `ownership/espn_fantasy_ownership/{season}/`
    in the private store.
  * There is one capture per America/New_York day, with same-day reuse.
  * Cost: 1.2 s, peak RSS 178.5 MB (144.5 MB import baseline), 21 kB retained per day.
* **Rule `espn_ownership_v1`** (`ownership/history.py`).
  * Identity goes from board player to registry `espn_id`; ESPN adds no player.
  * Reading states: observed, stale (>36 h), not_published, invalid, no_espn_id,
    ambiguous_espn_id.
  * Start states: observed, not_published, invalid, no_reading.
  * 1-day and 7-day changes are in percentage points. Baselines are taken from the 18–30 h and
    156–180 h windows, and the change carries its baseline value, time and actual span.
  * Change states: measured, no_current_reading, insufficient_history, no_baseline_reading,
    incomparable.
  * There is no start-share change and no ratio.
* **Artifacts.** `espn_ownership` and `espn_ownership_series`: 28 days, lazy, served in the card
  bucket, schemas 1.0. Plus `ros_build_metadata.espn_ownership`.
* **UI.**
  * Opportunity Board:
    * an ESPN rost column;
    * `opportunity=espn|espn7`;
    * a strict `espn=lt10|lt25|lt50|lt75` ceiling, disabled with a reason when the build
      cannot apply it;
    * "Role rising + rostered below N% on ESPN";
    * 12 CSV columns.
  * Card: a *Rostered on ESPN* block in In-season usage, with a lazy two-panel trend and exact
    readings.
  * Two columns now hide on Opportunity to make room: season totals below 1440 px, and
    ROS-vs-season below 1280 px.
* **Next gate:**
  * owner review of the PR;
  * after merge, the first in-season `daily-refresh` is the first live capture;
  * the 1-day change appears about a day later, and the 7-day change about a week later;
  * check the run summary's ESPN row and `ros_build_metadata.espn_ownership.status`.

Validation of this pass (local):

```
uv run ruff check . ; ruff format --check . ; mypy   # clean; 352 files formatted; 209 source files
uv run pytest                                        # 2,123 passed, 4 live deselected
build-fixture-artifacts + validate-artifacts         # pass; goldens regenerated and deterministic
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing TanStack warnings); clean
npm run test -- --run                                # 1,070 passed, 1 skipped (54 files)
playwright chromium + mobile + a11y + smoke-chromium # 343 passed
verify:board on the eight CI fixture builds          # 0 failures; 19 ESPN cells on each ESPN build
npm run e2e:size-model && verify:budget              # all met (below)
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok
docs/visual-qa/2026-10-17-espn-ownership/capture.mjs # 0 overflow, 0 clipped, 0 console errors
```

The 4 live tests are opt-in. When run by hand, the MFL current-ADP live test failed; that
source is untouched here.

Budgets, main → branch (size model):

| Measure | main | branch | budget |
|---|---|---|---|
| First visit, total | 331.2 kB | 339.9 kB | 450 kB |
| First visit, data | 76.0 kB | 77.9 kB | 150 kB |
| Card open | +23.9 kB | +24.3 kB | 30 kB |
| ESPN history activation (new) | — | +4.96 kB (2.57 data + 2.39 chart code) | 15 kB |
| ESPN history repeat (new) | — | 0 B | 0 B |
| Opportunity view | +121.7 kB | +135.3 kB (ESPN slice 13.6 kB) | not budgeted |
| WMM cold visit | 428.0 kB | 436.6 kB | 450 kB |
| My Leagues cold visit | 401.7 kB | 410.3 kB | 450 kB |

The size model's ESPN counts (510 readings, 470 series, 28 points) are projected from the
probe, not measured on a production bundle.

* **Facts for the next session.**
  * `SnapshotConflictError` is a `RuntimeError`. Every reader that promises to skip or degrade
    on a damaged snapshot catches `ffdraft.retention.UNREADABLE_SNAPSHOT_ERRORS` (`OSError`,
    `ValueError`, `KeyError`, `EOFError`, `SnapshotConflictError`). The gap the behaviour
    window, the ROS build's status/behaviour reads and the current build's status read had is
    closed (2026-10-18). The gameday look ledger still raises on purpose.
  * A CSV column containing "line" trips the sportsbook guard, which is why the column is
    `…_since_utc`, not `…_baseline_utc`.
  * The ESPN cell's detail line uses no-break spaces. `white-space: nowrap` spans raised the
    table's minimum width and broke the 64 px slack test.

**Search dialog, Start/Sit empty cards, compact phone card header — 2026-10-15 (ADR-111, PRD
CR-031).** On `claude/compassionate-tesla-w9jfr4` from `main` at `18e743e` (WMM merged). A
frontend usability pass. No model, data, artifact, contract, URL parameter, saved league or WMM
document changed.

* **Search.** One component: `components/PlayerPickerDialog.tsx`, which is `Modal` (moved to
  `components/`; its CSS is now in `base.css`) around `PlayerCombobox`. The control strip's box
  became a *Search players* trigger, shown only on Tiers, Arbitrage, ROS, Start/Sit and
  Opportunity.
  * The dialog lists the open board's rows with the boards' own `matchesSearch`
    (`data/playerSearch.ts`, `data/boardSearch.ts`).
  * Choosing a player applies his name and clears a filter that would hide him, with a note.
    Enter or *Show all* applies a partial query. Each is one `pushState`.
  * `/` opens the dialog. The old debounce and the `flushSync` panel reveal are gone.
* **Start/Sit.** Empty cards are buttons that open the same dialog and append the player once
  (`addToDuel`). A link's unprojected ids that hold the cap disable the card and can be removed
  on request.
* **Card on a phone.** The header opens compact behind *Expand details*. The choice persists
  across tabs and resets on close. The sheet is full height, and the expanded rail is capped at
  50dvh. Measured tab panel: 390×560 went from 134 to 345 px, 320×640 from 147 to 422 px, and
  390×844 from 401 to 617 px. Tablet and desktop are unchanged.
* **Superseded.** Tests that asserted the verdict row or the rank pair on a phone's first screen
  now expand first. The ADR-093 `/` behaviour is amended.

**Next gate:** owner review of the PR. Firefox and WebKit smoke were not run locally (those
browsers are not installed here); CI's browser job runs them.

Validation of this pass (local):

```
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 1,041 passed, 1 skipped (52 files; 1 new)
playwright chromium + mobile + a11y + smoke-chromium # 328 passed (search.spec.ts new; mobile header block new)
verify:board on the six CI fixture builds            # 0 failures each
npm run e2e:size-model && verify:budget (gating)     # all met; first visit 331.2/450 kB (+3.8), data 76.0/150, Start/Sit +56.4/60, card +23.9/30, My Leagues +70.5/80, WMM open +26.3/30
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok; asset URLs under /jeisey-tiers/, no root leak
docs/visual-qa/2026-10-15-search-and-header/capture.mjs  # before (main) and after: 0 overflow, 0 console errors
```

* **Facts for the next session.**
  * `npm run build` overwrites `web/dist` with the given base path. Run `npm run e2e:build`
    again before `E2E_SKIP_BUILD=1` Playwright runs.
  * In this sandbox, set `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/opt/pw-browsers/chromium`. The pinned
    headless shell is not installed.
  * Playwright counts generated `::before` text in an accessible name. The search trigger's
    glyph is a hidden span for that reason.

**Win My Matchup — 2026-10-15 (ADR-110, PRD CR-030).** On `claude/amazing-noether-3xlr6s` from
`main` at `83089c4`. It is a tool inside My Leagues, beside *Lineup* (`panel=wmm`).

* **How it works.** The reader enters the week's opponent by id, then presses *Simulate*.
  * A lazy module worker runs `matchup_sim_v1`: 8,192 seeded draws of the published quantiles,
    with a Gaussian copula on the latent same-game correlations within each NFL game.
  * It shows win, tie and loss with the simulation's noise, the margin chart and table, totals,
    and QB/RB/WR/TE/FLEX group comparisons.
  * *Evaluate* ranks Auto Start/Sit's proposals and single bench swaps by win chance, on common
    random numbers.
  * YOLO (`yolo_ceiling_v1`, opt-in per league) lists potential pickups, availability
    unverified, that pass four gates: a rising role, net adds ≥ the positional median, unowned,
    and a q90 above an incumbent's.
  * Pickups and changes apply only on request, atomically, with Undo.
* **Storage.** Inputs live in a separate `jeisey-tiers.win-my-matchup` v1 document
  (DATA_CONTRACTS §26). Results are never stored.
* **Not calibrated.** The figures are scenario probabilities. No out-of-fold weekly predictions
  are saved, so a team-aggregation diagnostic was not possible. DST and K are not modelled.
* **Performance (ADR-110 Evidence).** `measure-wmm.mjs`, Pixel 7 at 4×, 15 starters a side,
  three runs:
  * Every target holds as measured: simulate 166–418 ms, evaluate 252–296 ms, cancel
    42–78 ms, pick ≤ 193 ms, heap +115–140 kB, 0 workers after a switch.
  * **CDP throttling does not reach a dedicated worker.** With the worker's compute scaled to
    4×, the cold first simulation is 584–754 ms, a miss.
  * Four of 21 run windows had one long task of 53–61 ms, a miss (before the fixes, 74–117 ms
    in most).
  * Byte budgets are gated in CI and all are met.

**Next gate:** owner review. No PR was opened (none was requested). Follow-ups are in TASKS.

Validation of this pass (local):

```
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 1,022 passed, 1 skipped (51 files; convergence is offline)
npm run e2e                                          # 300 passed (chromium, mobile, a11y)
playwright --project=smoke-chromium                  # 15 passed
verify:board on the six CI fixture builds            # 0 failures each
npm run e2e:size-model && verify:budget (gating)     # all met; WMM open 26.3 kB, simulate 5.4, repeat 0, YOLO 112.5, cold 425.6/122.0; first visit 327.4 kB
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok; WinMyMatchup 24.2 kB gzip, worker 12.4 kB raw, engine (fallback only) 4.7 kB gzip
uv run ruff check . ; ruff format --check ; mypy     # clean (scripts/size_model.py changed)
uv run pytest                                        # exit 0, 2,030 collected (4 live deselected)
build-fixture-artifacts + validate-artifacts         # pass, 0 critical
measure-wmm.mjs ×3 (size model, 4×)                  # ADR-110 Evidence table
matchup-convergence (offline, live 2026-10-15 build) # identical statistics after the engine work; 8,192 draws = 23 ms
capture-wmm.mjs                                      # 51 screens, 0 problems, 0 console errors
```

* **Facts for the next session.**
  * Prettier is not this repo's formatter. Running it rewrites whole files; ESLint is the
    check.
  * `npm run build` writes `web/dist` with the given base path. Playwright's `globalSetup`
    rebuilds every fixture site anyway.
  * The convergence experiment takes about 5 minutes. It yields once per matchup, so Vitest's
    worker RPC does not time out.
  * The YOLO rule's coverage numbers come from the live week-6 build
    (`docs/experiments/win-my-matchup-2026-10-15/`).

**PFR ids keep their punctuation; a card forgets the opening tap's caret — 2026-10-15 (ADR-108,
ADR-109).** On `claude/brave-einstein-tjmbj8`, restarted from `main` at `88709a2` (PR #65
merged). These are the two ADR-107 follow-ups.

* **ADR-108 (a model-input change, AGENTS.md §8).** `identity.ids._PFR_RE` now accepts the
  punctuation PFR keeps from a name (`. ' - _`, never first or last). Every one of the 23,161
  nflverse PFR ids passes unchanged, and everything else is still refused.
  * Measured A/B on the same cached frames. Training rows changed: historical 4.5%, rest of
    season 4.2%, weekly 1.8%. Snap-bridge coverage 0.9774 → 0.9980.
  * Development folds, A against B: rest of season, weekly and the preseason stage-B study all
    move by thousandths, and no verdict changes (ADR-108 table). Published outputs: only D.J.
    Moore and five Bears teammates move, and tiers re-segment.
  * Decision: no retrain. The committed models serve the corrected inputs. Each card (and its
    generator) states the training-data gap, and ADR-077 is answered explicitly.
* **ADR-109 (browser-only).** `PlayerDetail` drops a collapsed caret right after `showModal()`.
  The opening tap's caret made Chromium re-canonicalise across ~37k nodes on the first tap
  inside the card. First tap at 4×: 592–672 → 160–208 ms.

**Next gate:** owner review of the PR. The `NGS_PUBLISHED` decision (ADR-107) is still open.

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean
uv run mypy                                          # clean, 203 source files
tests/unit/test_identity_ids.py + tests/contract/test_source_adapters.py   # 125 passed
build-fixture-artifacts                              # byte-identical to tests/fixtures/artifacts
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 930 vitest (45 files; 1 new)
playwright --project=mobile mobile.spec.ts           # 23 passed (1 new; fails on the pre-fix build)
measure-skilltree.mjs (4×, 1×; before = main 88709a2) # ADR-109 table; all targets met in all four runs
A/B builds (build-historical, build-ros-dataset, build-weekly-dataset, build-current, build-ros)
eda.py --check-artifact (build B)                    # 12,162 compared, 0 mismatches, 0 explained
uv run pytest                                        # 2,030 passed (21 new; live deselected)
npm run e2e                                          # 291 passed (chromium, mobile, a11y; 1 new)
npm run e2e:size-model && verify:budget (gating)     # all met; first visit 327.0 kB, card +23.9, tree +16.5, switch +6.6 (unchanged)
verify:board (in-season fixture)                     # 0 failures
evaluate-ros / evaluate-weekly / evaluate-distribution, A vs B (development folds only)   # ADR-108 table
```

* **Re-running the Phase-4 stage-B study on today's data selects `A1`, not `CB`**, on both
  rules alike. Seed, rules, feature set, labels and row counts are identical; only
  `features.parquet` values differ from the 2026-08-19 dataset. The cause (nflverse revisions or
  builder changes since `4e2fb4b`) is not isolated. Recorded in ADR-108 as a separate
  investigation; the production model is still `intrinsic-cb-hurdle-v1`.
* **Long CPU jobs here:** `evaluate-ros` takes about 25 min alone (RC1 pins LightGBM to 4
  threads), and two concurrent LightGBM jobs on 4 cores spin-wait each other to a crawl. Run them
  one at a time, detached (`setsid nohup`), because a background task is stopped at 2 h.

**The Skill Tree — 2026-10-14 (ADR-107, PRD CR-029).** On `claude/brave-einstein-tjmbj8` from
`main` at `f207378` (PR #64 merged). A descriptive in-season card section: each QB/RB/WR/TE's
season through the board's cutoff as a position-specific tree of statistics (4 branches, 13–14
nodes), each node one statistic with its sample and, when qualified, its percentile among
qualified players at his position. No model, feature, projection, VORP, rank, tier, Start/Sit,
trade, POTW, Improve or Rising Stars output changed. The fixture build's other artifacts are
byte-identical, and an import firewall keeps every model and decision module away from it.

* **Evidence.** `docs/experiments/skill-tree-2026-10-14/` holds the EDA (`eda.py`, `report.*`,
  `sources.md`), a decision for every requested statistic, and `artifact_check.json` (every
  reading of a live build re-derived independently: 12,161 compared, 0 mismatches).
* **Python.**
  * `signals/skilltree_catalog.py` (trees, definitions, minimums) and `signals/skilltree.py`
    (`skill_tree_v1`).
  * `sources/nextgen.py` (three NGS adapters, `NEXTGEN_STATS_CONTRACT`).
  * `artifacts/skilltree_checks.py` (validator).
  * Serving partitions `bucket` and `position`, and schemas `player_skill_metric` 1.0 and
    `skill_tree_definition` 1.0.
  * `pipeline/ros.py` loads play-by-play once (drive breadth and the tree share it) and the raw
    combine file. A builder failure publishes neither artifact (`ros.skill_tree_failed`).
* **Frontend.**
  * `data/skilltree.ts` (view model) and `app/SkillTree.tsx` + `skillTreeGlyphs.tsx` +
    `styles/skilltree.css` (the lazy chunk).
  * `DataStore.skillTreeSource` (outside `requiredKeys`; its families never notify the store's
    subscribers).
  * `PlayerDetail` gains a "Show skill tree" button on desktop and a sixth tab on a phone.
* **Docs.** ADR-107 (+ Evidence), PRD CR-029, DATA_CONTRACTS §21.3/§25, UX_SPEC §6A.17,
  ARCHITECTURE §14, OPERATIONS §16.12/§17.3, DATA_SOURCES §22, the source registry (role,
  probes, three known issues), README, `docs/visual-qa/2026-10-14-skill-tree/`.

**Next gate (then):** owner review, including two owner decisions recorded in ADR-107:
* publishing Next Gen Stats aggregates (one constant, `NGS_PUBLISHED`, removes them): still open;
* the PFR-id follow-up: done in ADR-108.

PR #65 merged, and the daily refresh ran on it.

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 340 files
uv run mypy                                          # clean, 203 source files
uv run pytest                                        # 2,009 passed (4 live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 929 vitest (45 files)
npm run e2e                                          # 290 passed (chromium, mobile, a11y; 24 new in skilltree.spec.ts)
npm run verify:board (6 CI fixtures)                 # 0 failures each
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok; entry 170.7 kB gzip, SkillTree 7.5 kB + 2.5 kB CSS (lazy)
npm run e2e:size-model && verify-budget (gating)     # all met: tree +16.5/25 kB, repeat 0/0, switch +6.6/10;
                                                     # card +23.9/30 (unchanged), first visit 327.0/450 (+2.5)
node web/tests/e2e/measure-skilltree.mjs (4×, 1×)    # all targets met (ADR-107 Evidence table)
node web/tests/e2e/capture-skilltree.mjs             # fixture 25 screens, real 14 screens, 0 problems
# Real data: build-ros on live nflverse 2026-10-14 (cutoff week 5) + the live draft artifacts:
build-ros                                            # gate pass (0 critical, 4 known warnings); 12,161 readings, 646 players
validate-artifacts --require-serving                 # 0 critical, 0 warning
eda.py --check-artifact                              # 12,161 compared, 0 mismatches, 1 explained (D.J. Moore PFR id)
verify:board (real site, /jeisey-tiers/)             # 0 failures
verify:budget (real, report-only)                    # tree +16.6, switch +7.6, repeat 0, card +23.6 kB; all met
```

Facts a later session should not re-derive:

* **PFR ids keep a name's punctuation** (`MoorD.00`, `St.BEq00`, `O'ShJa00`, `Ya-SRo00`,
  `Cox_Mi20`). The id rule accepts `. ' - _` inside an id since ADR-108. Before that, 232
  player-master ids and 5,770 snap rows were refused. The committed models were trained on data
  with that gap; their next refits train on corrected data.
* **The core font subset matters.** A detail that printed `÷` downloaded `exo2-latin-rest`
  mid-tap, which took 2 s on a 4× phone. Every published Skill Tree string is pinned to the core
  subset by a test.
* **`store.ensure` notifies every subscriber,** and a notification re-renders the whole board.
  Families nothing subscribes to (`QUIET_FAMILIES`) must stay quiet.
* **Measuring taps on this board:** Playwright's role engine walks all ~37,000 nodes per query
  and ran for most of a second inside the timed window. `measure-skilltree.mjs` resolves the
  target first, taps raw coordinates, polls `querySelector` once a frame, and reads Event
  Timing. **The first tap in a freshly opened card** used to cost a ~0.6–0.75 s long task at 4×.
  The cause was the opening tap's collapsed caret, which Chromium re-canonicalised across the
  whole board on the next tap. `PlayerDetail` drops it on open (ADR-109). `user-select: none`
  does not help, because the caret is already placed.
* **Vite must run from the repo root** (`vite.config.ts` lives there; `--outDir dist-realsite`
  lands in `web/`). From `web/` it silently builds with base `/`.
* **Real-site captures:** a deep board player is reachable with `?search=<name>`; click the
  visible match (`.and(page.locator(":visible"))`).

**My Leagues — 2026-10-13 (ADR-106).** On `claude/elegant-newton-6ykeio` from `main` at
`cd24ec1`. Browser-only work: no Python, model, artifact, schema, served file or published
value changed. The request authorised browser-local persistence and configurable starter counts
(PRD CR-028; CR-001 and A4 revised).

* **Workspace.** An in-season tab after ROS tiers (`view=myleagues`, short label "Leagues"
  below 1024px), holding up to three saved leagues.
  * **Storage.** `leagueContract.ts` and `leagueStore.ts` under
    `jeisey-tiers:my-leagues@<base>`. DATA_CONTRACTS §24 is the contract.
  * **Roster editing** is pure, in `roster.ts`.
  * **Auto Start/Sit:** `lineup.ts`, `lineup_assignment_v1` (an exact Hungarian assignment).
  * **Improve:** `improve.ts`, `improve_v1`, a lazy chunk sharing the trade chunk.
  * **Rising Stars:** `rising.ts`, `rising_stars_v1`, with `candidates.ts`'s
    `flexRoleMagnitudeOrder`.
  * **UI:** `app/MyLeaguesView.tsx`, `app/leagues/*`, `styles/leagues.css`. The Trade picker
    became `components/PlayerCombobox.tsx`.
* **Shell.**
  * `data/leagueSignal.ts` is the only entry-bundle piece. The workspace publishes the active
    league's preset, and `App` loads that block and scoring, rewrites the URL's scoring and
    teams, and locks those controls.
  * `loadedFor` keeps a league from being drawn on the previous league's files during a switch.
  * Rising Stars' files are `risingKeys`, loaded beside the lineup, never gating it.
* **Two fixes from measurement.**
  * `selectRisingStars` caches its candidate pool per bundle and block, filtering the roster
    after sorting. This is safe because the order is total. It saved about 17 ms a switch at 4×.
  * `easternIsoDate` now uses one module formatter. The shell built one on every render.

**Next gate:** owner review. A PR (when asked for) runs the Firefox/WebKit smoke, including the
new My Leagues smoke test.

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 332 files (no Python changed)
uv run mypy                                          # clean, 199 source files
uv run pytest                                        # 1,956 passed (live deselected), exit 0
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 905 vitest (44 files)
npx playwright test chromium+mobile+a11y             # 266 passed
npx playwright test --project=smoke-chromium         # 14 passed (Firefox/WebKit not installed here)
npm run verify:board (6 CI fixtures)                 # 0 failures each
VITE_BASE_PATH=/jeisey-tiers/ npm run build          # ok; entry 169.9 kB gzip, MyLeaguesView 21.2 kB
npm run e2e:size-model && npm run verify:budget      # all met (gating mode), new scenarios included:
  first visit 324.5/450 kB (+1.4), data 74.5/150, Start/Sit +56.3/60 (+2 B), Trade +12.9/25 (+1.1),
  card +23.8/30, repeat 0, redeploy 0; My Leagues +71.6/80, Rising Stars +120.7/130,
  Improve +10.3/12, new preset +85.1/95, repeat switching 0/0, cold My Leagues 396.1/450 · 120.8/150
node web/tests/e2e/measure-leagues.mjs               # exit 0: optimise ≤16 ms, mode 66–103, keystroke 32–79,
  edit 116–182, Improve run 155–319, Rising toggle 79–141, switch median 181–193 / worst 258–270 ms,
  heap growth ≤ 0.15 MB over 4 cycles (Pixel 7, 4× CPU, production-shaped board)
node web/tests/e2e/capture-leagues.mjs               # 35 screens, 0 problems (docs/visual-qa/2026-10-13-my-leagues/)
```

Facts a later session should not re-derive:

* **The published startable thresholds and ROS lines assume 2 FLEX.** My Leagues' default is
  1 FLEX (the owner's), so a default league shows the "not recomputed" note. That is correct,
  not a bug. `PUBLISHED_STARTERS` is pinned to `config/league-defaults.yaml` by a test.
* **Native `showModal()` focuses the first focusable element**, which is the close button.
  React's `autoFocus` does not apply, so `Modal` focuses `[data-autofocus]`.
* **The seven-tab row.** At 768px it overflowed by 2px with the full "My Leagues", hence the
  short label below 1024px. On a phone the last tab sat at 0.99 in view (a subpixel scroll
  clamp), hence the 2px end padding while overflowing and the re-reveal effect.
* **Never `pkill -f static-server.mjs` in the same command line as other work:** the pattern
  matches the shell itself, which then exits with 144.
* **verify-budget's My Leagues scenarios** pick each roster from the build's own
  `ros_tiers.json`, so they work on the real build too. A scenario that cannot run is a listed
  failure, not a crash, so the daily refresh's report-only step still prints.
* **The ROS board's PPR re-render takes 4–5 s at 4× throttle** on the production-shaped board
  (`measure-leagues` setup; base commit identical). It predates this change and is a candidate
  for a separate performance pass.

**Season to date — review refinements — 2026-10-09 (ADR-105 amendment).** On
`claude/funny-planck-1pm5lj`, restarted from `main` at `582500a` after PR #62 merged. The owner
reviewed the live site. This is UI only: no artifact, contract field, model or default ordering
changed.

* **Card headshot.** On the wide variant (≥1100px), only the portrait yields when the rail
  overflows, and never below 9rem; past that the rail scrolls. The in-season rail
  (`data-season`) has a square portrait and `--space-4` gaps, so it fits the 48rem dialog with
  Net adds and the status line. Both rails fit at 1280×720. The live strip was the portrait
  absorbing all of the overflow.
* **Phone sheet.** Capped at `96dvh` (with a `vh` fallback). `vh` put the header under the
  toolbars once the sheet reached its cap.
* **Rank tags.** `RankChips` puts `■ ROS QB15` and `▲ SZN QB5` in `.detail-subtitle` in place
  of the bare RoS tag. `RankMeta` adds the preset, the cutoff and the sentence. Test ids are
  `rank-pair` and `rank-pair-meta`.
* **`RoS vs Szn`.** `rosVsSeasonPlaces` gives season rank minus RoS positional rank (Shough
  −10). It is in the RoS, Opportunity and week-board tables, and in the filtered CSVs as
  `ros_vs_season_places`.
* **Week board sorting.** Every column sorts (`sortWeekBoard` in `data/duel.ts`), before
  paging. "Order by" restores the default order.
* **Layout fixes.** Board headings wrap, and `.weekboard-scroll` is now positioned (hidden
  spans had widened phones by 210px).
* **Test race.** The `inseason.spec.ts` POTW portrait test now waits for the lazy requests.

**Next gate:** owner review of the refinements on the next deploy.

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 332 files (no Python changed)
uv run mypy                                          # clean, 199 source files
uv run pytest                                        # 1,956 passed (4 live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 832 vitest
npm run e2e                                          # 249 passed (chromium, mobile, a11y)
npm run verify:board (6 CI fixtures)                 # 0 failures each; in-season: 36 gap cells, 2 week-board sorts
npm run e2e:size-model && npm run verify:budget      # all met: first visit 323.1/450 kB, data 74.5/150,
                                                     # Start/Sit +56.3/60 (was 55.5), Trade +11.8/25, card +23.8/30
# Real data (same live week-4 build as ADR-105, new bundle):
verify-real-build (verify:board --dist realsite)     # 0 failures: 546 RoS vs Szn cells (40 RoS + 506 Opportunity),
                                                     # week-board sort both ways over 556 rows incl. paging
verify:budget (real, report-only)                    # Start/Sit +59.4 of 60 kB (was 58.6) — 0.6 kB headroom
Shough, Half PPR                                     # RoS QB15, Szn QB5, RoS vs Szn −10 in all three tables and the card
```

Card geometry measured (fixture with Net adds; real Lawrence/Shough): headshot 239×239 at
1272×816, 1100×800 and 1440×900 with the rail unscrolled. At 1280×720 the in-season headshot is
159px tall (draft 174px) and nothing scrolls; at 1280×640 the headshot sits at the 144px floor
and the rail scrolls. Phones at 390 and 320: sheet top ≥ 0, close control and tags on screen.
Screens are in `docs/visual-qa/2026-10-09-season-actuals-refinements/`, with third-party
portraits blocked (monogram).

Facts a later session should not re-derive:

* The wide rail's only shrinkable item is the portrait (9rem floor). Do not drop the floor:
  with no floor, the a11y project (Desktop Chrome, 1280×720) is fine, but live cards collapse
  the headshot to a strip. Do not drop the shrink either: with no shrink, the rail scrolls at
  1280×720, and axe flags `scrollable-region-focusable` on `.detail-rail`.
* An overflow container must be `position: relative`, or `.visually-hidden` spans escape it.
  The week board had this bug. `.table-scroll` already documented it.
* CI's Chromium lays tables out about 18px wider than this container's. The week board's
  first 1280px fit had 12px of slack locally and overflowed by 6px on CI (PR #63). Its fit
  test now requires ≥32px min-content slack, the same check as the Opportunity table. On
  laptops (1100–1439px), the range floor is 7rem and "of 32" is screen-reader text, giving
  67px of slack locally.

**Season to date beside rest of season — 2026-10-09 (ADR-105).** On `claude/funny-planck-1pm5lj`
from `main` at `6f84ce3`. Descriptive data and presentation only: no model, feature, training
row, projection, VORP, rank, tier, calibration, POTW, trade or availability rule changed.

* **`season_actuals_v1`** (`src/ffdraft/signals/actuals.py`, built in `run_ros_build` after every
  board): points (scoring engine, REG weeks `1..through_week`), games (stats row **or**
  offensive snap — the usage layer's definition; the model's stats-row `games_to_date` is
  untouched and the difference is stated), points per game, competition rank within the
  board's position over every appearing QB/RB/WR/TE per preset (0.01 precision first). Board
  players with no appearance get a known-zero record. Any scheduled team-week missing from the
  weekly stats or snap counts → withheld (warning), surfaces say "unavailable".
* **Contract:** `season_actuals_record` 1.0 + CSV; `ros_build_metadata.season_actuals`;
  `ros_tiers.csv`/`inseason_opportunity.csv` append `season_position_rank`, `season_points`,
  `season_games_played`, `season_points_per_game`; validator in `artifacts/actuals_checks.py`;
  served `season_actuals/<scoring>` (no names), required by RoS, Opportunity, Start/Sit (which
  now also loads `ros_tiers/<block>`) and every in-season card.
* **UI:** RoS-only rank lane in `TierBoard` (`rankLane` prop; log scale from the whole block;
  square = RoS, triangle = season; median becomes a tick only there); three columns in the RoS,
  Opportunity and Start/Sit tables (`app/SeasonColumns.tsx`, `data/actuals.ts`); card rank pair,
  context box, actuals-based Production so far / PaceRail / PPG cohort; hero now "ROS overall
  rank"; Start/Sit "Pos rk" → "Week rank".
* **Real data (live nflverse 2026-10-09, cutoff week 4):** Shough 85.32 pts / 4 g / 21.33 =
  Season **QB5** (every preset); RoS **QB15** Half-PPR (QB13–14 PPR, QB14 STD). The owner's
  "QB4 vs QB15" is QB5 vs QB15 at this cutoff.

**Next gate:** owner review; the next production refresh publishes `season_actuals`.

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 332 files
uv run mypy                                          # clean, 199 source files
uv run pytest                                        # 1,956 passed (4 live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 828 vitest
npm run e2e                                          # 237 passed (chromium, mobile, a11y)
npm run verify:board (6 CI fixtures)                 # 0 failures each; in-season: 57 actuals cells, 17 chart rows
npm run e2e:size-model && npm run verify:budget      # all met: first visit 322.3/450 kB, data 74.5/150, Start/Sit +55.5/60, Trade +11.8/25, card +23.8/30
# Real data: build-ros on live nflverse 2026-10-09 (cutoff week 4) + the live draft artifacts:
validate-artifacts --require-serving                 # 0 critical, 0 warning; 4 actuals checks pass
verify-real-build (verify:board --dist realsite)     # 0 failures: 120 actuals cells, 60 chart rows, 506 opp rows
verify:budget (real, report-only)                    # first visit 323.1 kB, data 75.3, Start/Sit +58.6 (of 60), Trade +11.8, card +23.4
verify:csv (real)                                    # 32 checks pass
verify:presets (real AND the live production site)   # fails identically on both: 3–9 arbitrage rows per block name a
                                                     # player the block's tiers do not rank — pre-existing, draft artifacts,
                                                     # untouched here; suggested as a separate task
```

Facts a later session should not re-derive:

* vite's `--outDir` is relative to `web/` (`root: "web"`): build a real site with
  `npx vite build --outDir dist-realsite`, not `web/dist-realsite`.
* A `static-server.mjs` root must be an absolute path, and a server left running while
  `npm run e2e:build` rewrites the dists crashes and turns a later e2e run into
  `ERR_CONNECTION_REFUSED` failures.
* pytest's `addopts` already has `-q`; adding `-q` again suppresses the summary line.
* On the week-4 live build: 183 snaps-only appearances among ranked players; 4 unbridged snap
  rows; 641 actuals records per preset.

**"How it works" on the Data tab — 2026-10-09.** On `claude/laughing-thompson-wl3e0z` from
`main` at `3f0f8f3`. A UI-only change: a nine-board plain-English carousel explaining every model
(`web/src/app/HowItWorks.tsx`, `.hiw-*` styles), first section of the Data page and nowhere
else. No model, artifact or contract changed. No metric typed into the UI (AGENTS.md §11): boards
link to the model cards; the start/sit accuracy is read from `weekly.evaluation`. Also fixed a
pre-existing a11y defect: the Data page's build/freshness table scroll boxes were not
keyboard-reachable at phone widths (axe `scrollable-region-focusable`); now focusable regions,
with phone-width Data scans added to the a11y E2E. Phones get a second Previous/Next pair under
each board. Validation: 799 Vitest, 226 E2E. Next gate: owner review.

**Drive breadth revised as a rail — 2026-10-06 (ADR-104).** Follow-up on
`claude/affectionate-clarke-q7u2jj`, restarted from `main` at `056bfcd` after PR #59 merged.
Owner review of the production card: the breadth row's scale did not read as a chart, the
headline (+2.5 pp) buried the fact (36 of 36 drives), and QB rushing breadth made no sense at
quarterback. No model, ranking, pick or trade search reads any of it, before or after.

* **ADR-104 frozen first** (`85e46e6`), then re-run. QB variant → designed runs
  (`qb_scramble = 0`; split-half r 0.92 on 2024, chosen with no outcome read). RB/WR/TE
  unchanged and reproduced ADR-103 exactly. The QB comparison with random fails publication rule
  1 (19.4% of 2024 windows displayable, need 25%) → QB rail has no notch and no gap line
  (`compares_with_random: false`). Records: `docs/experiments/drive-breadth-v2-2026-10-06/`.
* **Card:** the drive row is a rail (shared `Rail` component in `UsageRails.tsx`): a bar per week
  for the drive share on the 0–100% axis, a notch at the random share (RB/WR/TE), the rails' own
  value / change / window, and "wks a–b: ±N pts vs random". Position median no longer printed.
* **Contract:** `player_usage` 1.2 (`drive_breadth_v2`: `weeks`, `change`,
  `compares_with_random`, metric `designed_runs`); `ros_build_metadata` pins `drive_breadth_v2`
  (the real build caught the stale pin; a drift test now guards both schemas).
* **Real data (2026-10-06):** Montgomery 56% of backfield drives in week 4, short of his notch
  every week (−20 pts vs random over weeks 1–4: a series rotation); Gibbs 100%, +3; Goff 0%
  designed-run drives; Hurts 31% (+17 pts); Wilson 62%, level; McBride 54%, +2. Screens in
  `docs/visual-qa/2026-10-06-drive-rail/` (1440, 390, 320).

**Next gate:** owner review of the revised rail; the next production refresh publishes
`player_usage` 1.2.

Validation of the ADR-104 pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 329 files
uv run mypy                                          # clean, 197 source files
uv run pytest                                        # 1,928 passed (4 live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 792 vitest
npm run e2e                                          # 222 passed (chromium, mobile, a11y)
npm run verify:board (6 CI fixtures)                 # 0 failures each; in-season: 4 drive rails
npm run e2e:size-model && npm run verify:budget      # all met: first visit 309.9/450 kB, data 68.5/150, Start/Sit +55.1/60, Trade +11.8/25, card +23.8/30
# Real data: build-ros on live nflverse 2026-10-06 + the retained status capture, assembled with
# the live draft artifacts (status re-stamped to the live build id for assembly only):
validate-artifacts --require-serving                 # 0 critical, 0 warning
verify-real-build (verify:board --dist realsite)     # 0 failures: 513 opp rows, 9 FA cells, 4 drive rails, 4 signal cards
```

---

**Unsigned players, masthead, drive breadth — 2026-10-06 (ADR-102, ADR-103).** The owner's
three items on `claude/affectionate-clarke-q7u2jj` from `15ca355` (main had not moved). No model,
feature, training population, projection, VORP, rank, tier, calibration figure or POTW rule
changed; weekly v2 stays in shadow.

* **Unsigned players (ADR-102).** Root cause, verified on 2026-10-06 sources: Hill and Mixon were
  present at source and on the draft board; the in-season first exclusion is the ROS publication
  depth (value), and the trending-add rescue that should have applied failed because every
  annotation-side registry (behaviour, history, status) was built from `load_rosters(2026)`
  alone. Fix: `src/ffdraft/status/employment.py` — identity spine (current + previous roster,
  identity only), `employment_evidence_v1` (roster, then Sleeper ≤ 48 h; never `latest_team`,
  a prior club or `last_season`), poisoned Sleeper ids fail closed everywhere.
  `player_status` 1.2, `inseason_opportunity` 1.2 (`model_coverage`; unprojected rows with null
  values). Policy readings `unsigned` (FA, speculative stash) and `signing` (uncertain, no
  weekly projection). Real `build-ros` + `build-current` on live sources: Hill FA in all 9
  Opportunity blocks with 601,816 adds; Mixon SEA (Sleeper) in all 9 with 333,414 adds and no
  weekly projection; status 911 rows (211 unsigned); portraits all on the tier board.
* **Masthead.** Only the Updated stamp beside the logo; build age / stale in Data; PRD CR-005
  and UX_SPEC §4 revised.
* **Drive breadth (ADR-103).** Frozen before outcomes (commit `102d045`), evaluated on
  2020–2024: distinct from share/volume, **no** incremental predictive value at any position →
  published as descriptive context only (`player_usage` 1.1 `drive_breadth`, one card row).

**Next gate:** owner review of ADR-102's FA population and ADR-103's provisional minimums; the
first production refresh on this code (it reads play-by-play through the cached loader, and
`build-ros` now also reads the retained Sleeper status capture from the store).
**Not done:** no PR (not requested), no deployment, no secret or repository-setting change.

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 329 files
uv run mypy                                          # clean, 197 source files
uv run pytest                                        # 1,925 passed (4 live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing warnings); clean
npm run test -- --run                                # 789 vitest
npm run build ; VITE_BASE_PATH=/jeisey-tiers/ vite build   # both build
npm run e2e                                          # 222 passed (chromium, mobile, a11y)
npm run verify:board (6 CI fixtures)                 # 0 failures each; in-season: 4 breadth rows, 2 unprojected rows
npm run e2e:size-model && npm run verify:budget      # all met: first visit 309.5/450 kB, data 68.6/150, Start/Sit +55.1/60, Trade +11.8/25, card +23.6/30
# Real data (2026-10-06): build-current + build-ros on live nflverse + same-day Sleeper captures,
# live draft artifacts; status re-stamped to the live draft build id for assembly only:
validate-artifacts --require-serving                 # 0 critical, 0 warning
verify-real-build (verify:board --dist realsite)     # 0 failures: 513 opp rows, 9 FA cells, 4 breadth rows, 4 picks, 2 Start/Sit cards
verify:budget (real)                                 # all met: first visit 310.9 kB, data 70.1, Start/Sit +57.0, Trade +11.8, card +23.9
```

Facts a later session should not re-derive:

* Playwright here needs `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/opt/pw-browsers/chromium-1194/chrome-linux/chrome`
  (the pinned headless shell is not installed); `npm run build` clears fixture data from
  `web/dist` — run `npm run e2e:build` before serving it.
* `nflreadpy.load_pbp` 2024: 49,492 rows, 13 columns read; 2026 weeks 1–4: 7,770 eligible plays.
  The study harness reproduces every ADR-103 number (`ffdraft.signals.breadth_study`).
* On 2026-10-06 Sleeper listed 213 core players from the 2025/2026 rosters with no club and
  `Active`; only add-trending ones reach a board.

**Previous pass — refresh fix, 2026-10-03.** The first production refresh after PR #57 (daily-refresh run
37069228948) failed closed at `validate-artifacts --require-serving` with
`cross_artifact.headshot_player_not_in_tiers`: the ADR-101 post-anchor status population was
also handed to the portrait builder. Fixed in `src/ffdraft/pipeline/current.py` (separate
`status_players`), with a post-anchor regression test that fails on the old code. Checked on
that run's own build record with portraits restricted as the fix does: validate 0 critical /
0 warning; `verify:board` 0 failures (40 ROS rows, 4 picks, 2 Start/Sit cards, 5 trade
packages); budgets met (first visit 303.2 kB, data 65.3 kB; Start/Sit +50.3 kB; Trade +11.8 kB;
card +24.3 kB). Real status count is 675 rows (size model updated). The production site kept
serving the 2026-10-02 build throughout.

**Public-launch housekeeping, 2026-10-02 (ADR-101).** The owner asked for a bounded hardening
pass before sharing the site on Reddit: logo home navigation, injury-aware decision surfaces,
public documentation, a current security review, and a check of the core experience. Branch
`claude/nifty-cori-2ielym` from `7e646c7` (main had not moved).

* **Logo → home.** `BrandLogo` (`web/src/app/Masthead.tsx`) is a real `<a href>` to
  `homeHref()` = Vite's base with no query (`/`, `/jeisey-tiers/`, a scenario's base), named
  "Jeisey Tiers home", inside the page's one `<h1>`; a full navigation, so an open card and
  Trade's working state are dropped. It is the masthead's first tab stop after the skip link.
* **Availability (ADR-101).** One policy, `web/src/data/availability.ts`, reads the status
  record (joined by canonical id; build ids never compared), the board's roster code, the
  official report and a reviewed override, and returns *this week* and *rest of season*
  readings. Applied to Start/Sit (verdict eligibility, deck flags, week board sort/rank),
  Pick of the Week (gate 5), the ROS board (season-over held back, `unavail=1`, rank gaps
  explained), Trade (targets, `ret=1` opt-in for reserve/long-absence, season-over budgets
  refused, warnings beside questionable budgets, kept packages re-checked by name), the
  Opportunity board and the card. No model, projection, rank, tier or calibration changed.
  * Evidence, from the live 2026-10-02 build (downloaded from Pages): Achane `RES` / Sleeper
    `Inactive` + `IR` "Knee - ACL", upcoming week-4 projection with no designation (Start/Sit
    treated him as playable); Hall Sleeper `Out` (quadriceps), official week-4 report with no
    game status yet. Reporting verified: Achane season-ending ACL, IR (NFL.com, ESPN); Hall
    week to week, expected to miss week 4, not on IR (NBC Sports, Washington Post).
  * Season-ending is a reviewed entry in `config/availability-overrides.yaml` (strict loader
    `ffdraft.status.overrides`), carried as `player_status.availability_override` (contract
    **1.1**, additive, CSV-flattened), honoured only while a feed shows a reserve list. The one
    entry (Achane, expires 2027-01-12) is marked for the owner to confirm.
  * Served as `player_availability/all` (3.55 kB gzip on the real board vs 10.75 kB for the
    full status slice), loaded with every in-season view when a ROS bundle exists. After the
    draft anchor the status population is every rostered QB/RB/WR/TE (not DEV/CUT/RET) plus
    override ids: 53 of 500 ROS rows had no status row on 2026-10-02.
* **Docs.** README rewritten around the product; development history moved to
  `docs/HISTORY.md`; PRD has a current-scope Part A (CR-025 availability, CR-026 home) with the
  V1 spec as historical Part B; MASTER_SPEC, PROMPT_START_HERE, BUNDLE_MANIFEST, repo-tree and
  the fftiers baseline study marked historical; competitor positioning removed; Data view,
  footer, `index.html` and `package.json` copy corrected (two markets published; status never
  changes a number).
* **Security.** `docs/SECURITY_REVIEW_2026-10-02.md` (supersedes the Phase-8 report): gitleaks
  over the full public history and PR refs, detect-secrets, pip-audit, npm audit, actionlint.
  Fixed: script injection via `${{ inputs.* }}` in 10 workflows (SR-02), urllib3 2.8.0 (SR-03),
  `phase10-linkage` default permissions (SR-05), `.env` ignored (SR-11); 50-case
  `tests/unit/test_workflow_security.py`. **Owner action SR-01 (Medium):** the store token is a
  repository secret readable by any branch's workflow run; move it to a `main`-only
  environment and protect `main`. Accepted: SR-04 (the 1-day shadow artifact is public),
  SR-06/07 (uv pin, dev-only npm advisories), SR-08–10.

**Next gate:** the owner's review (ADR-101's override entry; SR-01); the first production
build on this code, which publishes `player_status` 1.1 with the widened population and the
`player_availability` slice — re-measure `config/size-model.json`'s status count from it.
**Not done:** no PR (not requested), no deployment, no secret/repository-setting change.

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 322 files
uv run mypy                                          # clean, 193 source files
uv run pytest                                        # 1,880 passed (4 live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing TanStack warnings); clean
npm run test -- --run                                # 774 vitest
npm run build ; VITE_BASE_PATH=/jeisey-tiers/ vite build   # both build
npm run e2e                                          # 222 passed (chromium, mobile, a11y)
npm run verify:board (6 CI fixtures)                 # 0 failures each
npm run e2e:size-model && npm run verify:budget ...  # all met; first visit 303.1 kB (data 65.2), Start/Sit +55.2, Trade +11.8, card +23.6
# Real data: live 2026-10-02 artifacts, player_status upgraded to 1.1 with the override:
uv run ffdraft package-site-data ; validate-artifacts --require-serving   # 0 critical, 0 warning
node web/tests/e2e/verify-real-build.mjs ...         # 0 failures; screenshots docs/visual-qa/2026-10-02-availability/
```

Facts a later session should not re-derive:

* The live site's served files and full artifacts are reachable from the sandbox over HTTPS
  (2026-10-02), so a real-data check no longer needs a runner log: download
  `https://jeisey.github.io/jeisey-tiers/data/<artifact>.json`, run `package-site-data` and
  `validate-artifacts --require-serving`, build Vite into a scratch dir and run
  `verify-real-build.mjs` against it.
* Production status shapes (2026-10-02): `RES`/`Inactive`/`IR` is the commonest reserve shape;
  `ACT`/`Active`/`Out` is how a week-to-week injury looks before the official report has a game
  status; the official report carries game designations only from Friday's report.
* Opacity muting fails axe contrast on this palette; mute with hatching and a left rule.

**Previous pass — the Trade tab: model-based trade targets, 2026-10-02 (ADR-100).** The owner asked for an
in-season TRADE tab: offer one to three players, choose ROS value, Highest ceiling or Highest
floor and how many players to receive (1–3), and explore ranked incoming packages. Branch
`ccr-24dda6fb-ww1ksx` from `d47b7f9` (main had not moved).

* **Method frozen first** (`6539fa5`, ADR-100), then the engine. Downstream only: reads the
  `ros_tiers/<block>` slice the default view already loaded; no model, artifact, source,
  serving family or published number changed; v1 production / v2 shadow untouched.
* **Comparable value first**: `Σ ros_expected_vorp` (exact) within ±r% of the outgoing value
  (r ∈ 10/20/35/50, default 20 — a UX setting), every member ≥ 15% of the package's value,
  every member eligible (value > 0, not `long_absence`, no RES/INA/PUP/NFI/SUS/CUT/RET code,
  fully priced). Outgoing value ≤ 0 → no search. **Preference second**: rank by expected value,
  package P90 or P10; ties → value, best single asset, sorted ids. The band never moves with
  the preset.
* **Package P10/P90** (`ros_package_quantiles_v1`): single players published exactly; 2–3
  players from mean-matched piecewise-linear marginals (tail factor 1.56, a Gaussian's tail
  mean), independence, additive cumulants, one-term Cornish–Fisher (skew clamped ±2), printed
  with `~`. Against `simulate_vorp` + `allocate_with_bench` draws (committed fixture,
  regenerated byte-identically by pytest): mean error ≈ 1 point on a ~95–117-point range;
  summing P90s would be off by 19–40.
* **Search** exact and pruned (value-sorted, binary-searched ranges): identical to brute force
  on > 400 queries. **Exploration**: lead-diversified dealing order over the best 200; Swap,
  More targets, Keep (≤ 3, re-checked with reasons), Reset; all in the URL (`give goal get range
  comp keep shown dealt stamp`), stamp = FNV-1a of build + block + inputs.
* **UI**: lazy `TradeView.tsx` (11.0 kB gzip); six in-season tabs (Trade third); the row scrolls
  below 360px with edge markers and reveals the active/focused tab; "Opp" below 560px with the
  full accessible name; method in Data (`tradeMethod.ts` keeps the engine out of the entry).
* **Interaction** (`measure-trade.mjs`, Pixel 7, 4× CPU, production-shaped 500-row board):
  search ≤ 75 ms, preset click ≤ 131 ms, swap ≤ 97 ms, More ≤ 138 ms. No worker.

**Next gate:** the owner's review; the first production build on this code (the tab needs no
new artifact, so the daily refresh needs no change). **Not done:** no PR (not requested), no
deployment, no historical development-fold check of package-interval coverage (ROS
out-of-fold predictions are not retained; regenerating them would re-run model evaluation).

Validation of this pass (local):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 319 files
uv run mypy                                          # clean, 192 source files
uv run pytest                                        # 1,817 passed (4 live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing TanStack warnings); clean
npm run test -- --run                                # 736 vitest (was 662)
npm run build ; npm run e2e                          # 215 passed (chromium, mobile, a11y; was 199)
npm run verify:board                                 # root 0 failures; in-season fixture 0 failures, 5 trade packages checked against bytes
npm run e2e:size-model && npm run verify:budget ...  # all met: Trade +11.0 kB of 25 (0 B data); Start/Sit 54.9, card 23.6 unchanged
node web/tests/e2e/measure-trade.mjs                 # all ≤ 200 ms (worst 138 ms), docs/visual-qa/2026-10-02-trade/trade-interaction.json
node web/tests/e2e/capture-trade.mjs ...             # 1440/820/390/320: no overflow, clipping or ellipsised number; active tab in view
```

Facts a later session should not re-derive:

* The size model's ROS quantiles cross (it models bytes, not values), so many of its rows are
  correctly unpriced by the Trade engine; `measure-trade.mjs` rewrites a copy into a
  production-shaped board and repackages it.
* A module imported by both the entry bundle and a lazy chunk lands in the entry chunk whole:
  shared constants live in `web/src/data/tradeMethod.ts`.
* `scrollIntoView` in Chrome moves the sequential-focus starting point; scroll the tab row by
  hand.
* `parseState` returns fresh arrays on every URL change; memoise on serialised values.

**Previous pass — the game-day context layer, weekly-startsit-v2 in shadow, and "why this
week", 2026-10-01 (ADR-099).** The owner asked for weekly projections that react to weather, his offence's
health and the opposing defence's health, and say why — including why the ceiling is high or
low — under a new model version frozen before evidence.

* **Evidence first.** Four runner probe passes, then the injury probe:
  * venues, roof evidence and every schedule stadium name's article;
  * NWS and Open-Meteo contracts and terms;
  * the Open-Meteo forecast archive, 371 games of 2024–2025;
  * the injury report's point in time: 24 of 44,356 2017–2024 rows were modified after
    kickoff, 2025–2026 carry no timestamp, and two same-day 2026 captures were identical.

  NWS and Open-Meteo are registered. `config/venues.yaml` (`venues_v2`) holds 45 buildings,
  with Wikidata coordinates checked against the evidence by test; the MCG and the Stade de
  France are `open` on whole roof paragraphs (`roof_documents.json`).
  `config/weather-forecast-error-v1.json` is the day-before forecast error over 289 open-air
  games.
* **Freeze `f62f849`** (17:46 UTC), before any comparison: families, five variants,
  baselines, folds, 2025 as previously examined, the decision cutoff, weather parity, family
  selection, the prospective holdout and `weekly_promotion_v2`.
* **Development (`336fd24`).** v1 refitted per fold reproduces its committed report exactly.
  * **His offence's health is selected:** Δ macro pinball +0.0037, 95% interval
    [0.0030, 0.0052], 5 of 5 folds, accuracy +0.0014, Brier −0.0007, mostly running backs.
  * **Weather and the opposing defence's health add nothing beyond noise** over a model that
    already reads the lines. They are published as context without points.
  * 2025 is consistent: 1.0941 vs 1.0970.
  * v2 = v1 + lineup, fitted for **shadow** (`models/shadow/weekly-startsit-v2`, configuration
    `24933c290a50a74c`, byte-identical refits), with a generated card.
  * **Status: implementation complete; prospective validation pending.** v1 stays in
    production.
* **Explanations** (`typical_week_shapley_v1`): exact weighted Shapley over the game inputs
  against a pregame typical week, at P10, P50 and P90, closing on each published quantile.
  Shipped as `weekly_projection` 1.1 and `weekly_game_context` 1.0 (`weekly_context.json`).
  The UI shows them on the Start/Sit tab, deck cards, the week board's "vs typical" column and
  the card's "This week" block. Context chips carry no points, and Open-Meteo values carry
  their CC BY 4.0 credit.
* **Operations.** Forecast and injury capture run every refresh. Three news-reactive slots
  (Thu and Fri 17:47, Sun 10:23 ET) capture only the game-day sources and re-infer offline. A
  `retain-shadow` job writes the private shadow record to the store, and eight run facts were
  added to the summary.

* **Amendment (owner review, same day).**
  * **Roof labels.** nflverse files three open-air 2026 games abroad as `dome`: the MCG
    (week 1), the Stade de France (week 7) and Munich (week 10). v1 read them as indoors.
    A verified fixed venue roof now wins for the published labels and for v1's serving
    input; training is untouched (history agrees, by test). `weekly_context.roof_agreement`
    guards it.
  * **Scheduled looks.** `weekly-v2-prospective.yml` takes the prospective looks on schedule.
    It keeps a write-once ledger in the store and opens an issue; nobody runs a command.

**Next gate:** the first production refresh on this code, which writes the first retained
shadow record and starts the prospective holdout (8 complete weeks, 6,000 rows, 40,000
pairs). The weekly `weekly-v2-prospective.yml` then reports progress and takes each look when
it is due. **Not done:** no PR (not requested), no deployment.

Validation of this pass (local unless noted):

```
uv run ruff check . ; uv run ruff format --check .   # clean, 315 files
uv run mypy                                          # clean, 192 source files
uv run pytest                                        # 1,777 passed (live deselected)
npm run lint ; npm run typecheck                     # 0 errors (4 pre-existing TanStack warnings); clean
npm run test -- --run                                # 662 vitest
npm run build ; npm run e2e                          # 199 passed (chromium, mobile, a11y)
npm run verify:board                                 # 0 failures (root); in-season fixture: 2 why panels, 7 terms, 13 board cells
npm run e2e:size-model && npm run verify:budget ...  # all met: Start/Sit +54.9 kB of 60, card +23.6 kB
# Real-data build (2026 week 4, nflverse + committed models + probe-seeded forecasts, no arbitrage):
uv run ffdraft build-current / build-ros --shadow-out ...   # gate pass; 1,650 explained records, 32 context teams, 1,650 shadow rows
uv run ffdraft package-site-data ; validate-artifacts --require-serving   # 0 critical, 0 warning
node web/tests/e2e/verify-real-build.mjs ... --allow-missing-arbitrage  # 0 failures; 2 why panels, 7 terms, 550 board cells
npm run verify:budget -- --dist web/dist-real --base-path /          # Start/Sit +49.2 kB, card +20.4 kB, repeat 0 B
node web/tests/e2e/capture-whyweek.mjs ...           # fixture and real, 1440/1024/820/390/320: no overflow, nothing clipped
```

Runner evidence: `source-probe-weather.yml` runs 3 (resolve), 4 (roof evidence), 7 (terms)
and the full probe (run 2); `live-smoke.yml` run 36911768574 (the hosting probe; its artifact
is not downloadable from the sandbox, so the real draft bundle was built locally). The local
Chromium (1194) is older than Playwright 1.62's, so local browser runs set
`PLAYWRIGHT_CHROMIUM_EXECUTABLE=/opt/pw-browsers/chromium-1194/chrome-linux/chrome`.

Facts a later session should not re-derive:

* The sandbox cannot reach api.weather.gov, open-meteo.com, Wikipedia or Wikidata. Evidence
  comes from the runner probe (`source-probe-weather.yml`):
  * a push to `scripts/weather_probe.py` runs the cheap `resolve` phase;
  * the full probe is dispatched with `phases=all`.
* Open-Meteo's Previous Runs archive starts in January 2024, so the forecast-error map covers
  2024–2025 only.
* nflverse's 2026 `roof` for international games is a pre-game guess: `dome` for the MCG,
  Paris and Munich, against two recorded `outdoors` games at Munich's building.
* LightGBM is pinned to 4 threads (frozen). Running pytest beside a weekly evaluation makes
  both 5–10× slower through OpenMP oversubscription, so run them one at a time. A full v2
  development run takes about 43 minutes on its own.
* The real build's forecasts can be seeded from the probe's NWS and Open-Meteo kickoff
  readings when the private store is unreachable. Rebuild `VenueForecast` objects from
  `nws.json` and `open_meteo_forecast.json` kickoffs and run them through
  `forecast_capture_rows` + `write_gameday_capture` into a scratch store; pass `--store`.

**Serving the site under load, 2026-09-30 (ADR-098).** The owner asked for the site to survive a
60–80k-reader burst and then ~1,000 daily readers on GitHub Pages alone, with no feature and no
change to any number. A cold visit downloaded all fourteen artifacts — **2,816 kB in 21
requests**, 2,499 kB of it data — and every daily deploy made every returning reader pay it again,
because Pages' ETag is the deploy time (verified from a runner; OPERATIONS §17.1). The site now
reads `data/manifest.json` and then only the content-addressed slices and card shards the open
view, block and card need, keeps them in the Cache API, and never fetches a full artifact:
**285 kB in 10 requests** (60 kB data); Start/Sit +34 kB; a card +20 kB; a repeat visit 0 B; a
redeploy of unchanged data 0 served bytes. `verify:board` passes on the real week-4 build served
this way. Burst 22–75 GB (was 169–451 GB), steady state ≈ 10 GB/month (was 85 GB). See **What the
serving pass changed** below. **Next gate:** the first production refresh on this code. **Not
done:** no PR (not requested), no deployment.

### What the serving pass changed (ADR-098)

| | |
|---|---|
| New command | `ffdraft package-site-data <dir>` → `manifest.json` + `serve/` (run after the last artifact write) |
| Gate | `validate-artifacts --require-serving`: byte-identical re-derivation, independent decode of every table, schema checks (`schemas/serving_{manifest,file}.schema.json`) |
| Layout | per-block `tiers`/`arbitrage`/`ros_tiers`/`inseason_opportunity` (ROS fields joined), `inseason_opportunity_cohort`, per-scoring `weekly_projections`, whole small families, `player_usage_cohort`, one `players` dictionary, `card/<block>/<bucket>` × 64 buckets; 622 files on the week-4 board |
| Frontend | `bundle.ts` → `openSite`; `store.ts` (`requiredKeys` is the dependency map, ARCHITECTURE §14); `serving.ts` (decoder, hash check, Cache API); indexes built from exactly the view's keys |
| Shell | font core/rest (`scripts/make_web_assets.py`), 2×/3× logo, no deployed source maps |
| Budgets | `npm run verify:budget` (Pages-like server in `static-server.mjs`, bytes counted at the server); CI gates the size model (`npm run e2e:size-model`, `scripts/size_model.py`, `config/size-model.json`); the refresh reports the real build |
| Kept | every full artifact and CSV at its old URL; the validator, `verify:board`, the firewall checks read them |
| Declined | a service worker (would save only the post-deploy shell re-download, ~6.7 GB/month); rounding (would change the view CSV export; not needed) |

Facts a later session should not re-derive:

* **Pages serves gzip at zlib level 5, never brotli**; PNG and WOFF2 uncompressed; `max-age=600`;
  weak ETag = deploy-time mtime + size, so a deploy invalidates every cached file.
* **The real artifacts reach the sandbox only through a runner log**: `live-smoke.yml` with
  `probe_only: true, dump_data: true` prints the served JSON as xz+base64 in lines of 2,000; the
  MCP job-log tool returns at most 5,000 lines, so keep the lines long. The CSVs are not dumped;
  regenerate them with `records_to_csv` to validate the directory.
* **Playwright disables Chromium's HTTP cache whenever `page.route` is active.** A test that
  measures caching must block third parties another way (`--host-resolver-rules`).
* **Node's zlib compresses ~1% tighter than Pages** at the same level; budget headroom covers it.
* The card path is the tight budget (real worst case 24.3 of 30 kB) and grows with the weekly
  usage series through the season.
* The e2e and cross-browser CI jobs now need uv: the fixture sites are packaged by the Python
  packager.

Validation of this pass (local unless noted):

```
uv sync --frozen; uv run ruff check .; uv run ruff format --check .   # clean, 287 files
uv run mypy                                  # clean, 177 source files
uv run pytest                                # 1,694 passed, 4 live deselected
uv run ffdraft package-site-data <real week-4 data>                  # 622 files
uv run python -m ffdraft.cli validate-artifacts --require-serving <real week-4 data>  # 0/0
npm run lint                                 # 0 errors (4 pre-existing TanStack warnings)
npm run typecheck; npm run test -- --run     # clean; 642 vitest
npm run build                                # root and /jeisey-tiers/
npm run e2e                                  # 197 passed (chromium, mobile, a11y)
npm run verify:board                         # 6 fixture builds and the real week-4 build: 0 failures
npm run e2e:size-model && npm run verify:budget -- --dist web/dist-size-model --base-path /jeisey-tiers/
npm run verify:budget -- --dist <real build> --base-path /jeisey-tiers/   # all budgets met
```

On runners: `live-smoke.yml` probe runs 36776435211 / 36777661295 (hosting facts, data dump);
`ci.yml` run 36786086298 on the branch — Python, web, e2e with the size-model budget gate, and
the Chromium/Firefox/WebKit smoke all green.

**Start/Sit and the weekly start/sit model, 2026-09-30 (ADR-096, ADR-097).** A decision-layer
model, `weekly-startsit-v1`, now publishes each Opportunity Board player's next game as seven
quantiles with an additive explanation, and a Start/Sit tab compares two to four players by the
chance each gives the reader to win the week at their own margin. The owner's rule governs it:
any data that improves an in-season start/sit, trade or waiver call is valid. It reads the
week's sportsbook lines; nothing upstream reads it. The spec was frozen before evidence
(`4f62112`). Development and the sealed 2025 season both PASS `weekly_promotion_v1`, beating
a baseline that already reads the Vegas implied total (holdout pairwise accuracy 0.666 vs
0.645, Brier 0.207 vs 0.228, P10–P90 coverage 0.803). Training is byte-reproducible after an
integer-hundredths fix, and the reports were re-scored once with the reason recorded.
ADR-097 fixes four verified in-season defects: "None" names, missing teams, invented surfaced
values, and a mean drawn beside a median rank.

Verification found three serving defects, all fixed. A missing line was read as a 0-point
total; such a game is now `lines_pending`. An unannounced retractable roof on the live week-4
build made a lined game pending, which the pre-deploy validator would have turned into a
blocked deploy; the rule now keys on lines only, the roof takes the stadium's recorded state,
and `build-ros` withholds only the weekly layer if its records would fail validation. A stale
pre-filled column could shadow an attached one. Numbering: this branch drafted ADR-095/096 and
renumbered after PR #52 took ADR-095; `origin/main` was merged, not rebased, and the three
early commits keep their original numbers. **Next gate:** the first production refresh with
the weekly layer (the private store is unreachable here); then the `load_injuries`
point-in-time probe, and a whole-lineup optimiser that reuses these distributions. **Not done:**
no PR (not requested), no deployment. Validation is listed under **What the start/sit work
changed** below.

**In-season MFL capture failure handling, 2026-09-30 (ADR-095).** Scheduled run
`36708638832` resolved to In-Season / completed week 3, captured Sleeper behaviour, then
failed `market.capture_empty`: all four MFL cohorts returned zero usable prices. This stopped
status capture, persistence and both boards. ADR-094 already reads the draft market at the
preseason anchor; the workflow now makes only the current MFL capture nonblocking in
In-Season mode. It still attempts the daily capture, preserves any returned evidence, prints
an explicit warning and shows the failed raw outcome in the capture summary. Draft-mode
capture, status, store integrity, build and deployment remain blocking. No model, source
contract, quality-check severity, threshold or pricing formula changed.

Regression coverage replays four empty MFL responses through the real CLI (exit 1), verifies
the retained evidence, builds a valid board from pre-anchor prices, then proves a corrupted
empty capture still fails store validation. Workflow checks reject the unfixed parent.
Validation: **1,585 Python tests passed, 4 live deselected**; ruff lint/format and mypy clean;
fixture build 0 critical / 5 expected warnings, artifact validation 0 critical / 0 warning.
The live production path is still pending merge and a new refresh; the original failed run
was not rerun and no PR or deployment was created. See the ADR-095 task entry for validation.

**The draft market is read at the draft anchor, 2026-09-24 (ADR-094).** The daily refresh failed
`arbitrage.top_board_priced` (89.3% < 95%) with no code change: MFL's post-draft feed thinned
from 735 keeper-free drafts to 28, and the failed build job also stopped the in-season board
deploying. Once the anchor binds, the draft board is now priced with the newest MFL and FFC
snapshots at or before its own `information_cutoff` (new optional `build_metadata` block), with
staleness measured from that instant. Before the anchor nothing changes. **No model, rule
threshold, gate severity or A0 formula changed.**

**The phone's control bands fold, 2026-09-23 (ADR-093).** The owner reported that on a phone
"half the mobile screen is just navbar". The sticky controls and tabs were 248px of an 839px
phone at all times. They are now one **Settings** summary row above the tabs (86px in total),
the Opportunity Board's orderings and chips fold behind one **Options** row, and every folded
value is printed on its row. CSS over one DOM: desktop and tablet are byte-identical to the
parent commit. **No artifact, schema, model, rule version or URL parameter changed.** See
**What the mobile fold changed** below.

**The Opportunity Board as the triage surface, 2026-09-23 (ADR-092).** ADR-091 gave the card and
Pick of the Week the signal layer and left the board a manager actually scans without it. The
board now reads it: a position-aware **Role** reading (replacing the generic snap share),
**Add momentum** with its span, the **Next game** as context, three one-reading filters
(`only=role.momentum.surfaced`) and two orderings (`momentum`, categorical `role`). One frontend
join (`web/src/data/candidates.ts`) and no new artifact. **No artifact, schema, model, rule
version or `potw_selection_v1` changed.** See **What the Opportunity Board pass changed** below.

**The in-season signal layer, 2026-09-22 (ADR-091).** The owner corrected the framing of
`docs/SIGNAL_EXPANSION_EDA.md`: signal expansion exists to improve **current-season decisions**
— a waiver claim this week, Pick of the Week, the player card — not to prepare features for a
January-2027 retrain. Two observed-context artifacts now publish beside the boards
(`player_usage.json`, `team_matchups.json`), the card and Pick of the Week lead with the role
metrics that mean something for each position, and the next game is printed with its sportsbook
lines as context that no model reads. **No model, feature table, selection rule or tier changed.**
See **What the signal layer changed** below.

**Pick of the Week, 2026-09-18 (ADR-088).** The owner asked for a new in-season tab showing
the number-one waiver target at each position, and named the signal he wanted it built on:
rostered percentage, with a clear cut-off, "because we don't want to say someone like Kyren
Williams is a PotW (they are 99% rostered)". **No source this project may publish from reports
one**, and the four routes are closed for four different reasons — which turned the feature's
design into the answer to that. See **What Pick of the Week changed** below.

**The card portrait, 2026-09-16 (ADR-087).** The owner asked for ESPN headshots on the player
card and expected the work to be an identity-mapping exercise against ESPN's public API. It was
not: `espn_id` has been this project's **primary market identity bridge** since ADR-019, the id
in his example URL is Jahmyr Gibbs' nflverse `espn_id`, and the crosswalk was already computed
and already failing closed on every build. What the change actually cost is the thing worth
remembering — this site made **no cross-origin request at all** until today, on purpose, and
now makes exactly one, from one host, when a reader opens a card. See **What the card portrait
changed** below.

**The card-meters pass, 2026-09-15 (ADR-086).** The owner looked at the in-season player card
the pass below had just built and asked a question no gate can: `ROS uncertainty 82.1` — is
that a lot? The number is the artifact's own, `verify:board` agrees with it, axe has nothing to
say about it, and it answers nothing. The same was true of every other tile in the card's two
in-season sections. Three micro-charts now place those published values instead of printing
them: a rank move against the board's own depth, a pace comparison in the model's own unit, and
a cohort strip that says where a value sits among the same position's published rows. See
**What the card-meters pass changed** below.

**The in-season presentation pass, 2026-09-15 (ADR-085).** The first live in-season week is
published, the owner looked at the deployed site, and found four defects that **every gate had
passed on**: the rest-of-season view published tiers and quantiles and drew no chart at all;
the Opportunity Board was a hand-rolled table with no chart, no position chips, no sort and no
glyphs; both boards carried a `Current status` column reading `ACT` on nearly every row, which
pushed the model's own columns off the right edge; and the player card led with a draft ADP in
week 1. See **What the in-season presentation pass changed** below.

**In-season gate repair, 2026-09-12 — the status badge check (ADR-082).** The daily refresh
failed `verify:board` on `CJ Daniels: badge "INA" but the artifact reports no injury status`,
against a board that was right: `INA` is nflverse's code for a player declared inactive, the
badge is contractually correct, and the *check* enumerated the roster codes an August feed
publishes. Third instance of the species ADR-052 named — a verification check must assert the
contract, not the day's data. See **What the in-season gate repair changed** below.

**Post-Release-2 bugfix, 2026-09-07 — the player card's market history (ADR-081).** A card with
the default market selected showed a current FFC ADP beside "0 snapshots so far", while seven
FFC snapshots sat in the retained store, and printed MyFantasyLeague's slope under the heading
`Market trend`. Four defects and one structural impossibility, none of which was a crash and
all of which passed every gate. See **What the market-history bugfix changed** below; the
Phase-12 record that follows it is unchanged.

**Phase 12 — implemented 2026-09-04. In-Season mode exists, end to end.** The accepted model
reaches disk as a versioned production artifact, a deterministic season-state rule decides which
product the site shows, a rest-of-season build publishes two new artifacts behind their own
freshness gate, and the frontend has an In-Season mode beside the Draft mode it does not replace.
Release 2's definition of done is met with **one release blocker recorded**: nothing in this phase
has run against a live 2026 in-season week, because the season has not started.

### The productionization question, answered first

Phase 11 validated `RC1` chronologically and persisted **no** `models/production/intrinsic-ros-v1`.
Serving 2026 needs a fit, and ADR-077's literal wording — no change to the accepted model — would
have forbidden the very fit that serves it. **ADR-078 (`ros_production_fit_v1`)** names the
boundary instead of blurring it:

| a refit is | a methodology change is |
|---|---|
| the same architecture, parameters, calibration, composition and seed rule | any edit to any of those |
| a wider *training window* of already-permitted seasons | a wider *feature set*, a new target, a new fallback |
| checkable: the configuration hash is unchanged | the configuration hash moves |
| carries **no** performance claim — it was scored on nothing | needs a fresh sealed season |

Three refit reasons are permitted and recorded on the artifact: `initial_production_fit`,
`new_completed_season`, `reproduction`. ADR-077's rule against real model changes is untouched.

### What Phase 12 built

| | |
|---|---|
| Production artifact | `models/production/intrinsic-ros-v1/` — 121 files, 12 group boosters, committed |
| Configuration hash | `d79133847436f04f` (digest of architecture; excludes window, timestamp, SHA) |
| Training window | **2017-2025**, 455,157 rows, refit reason `initial_production_fit` |
| Sealed-season use | 2025 included under an explicit authorization token: the holdout was already spent |
| Serving season | 2026 — a fit at or after the served season is refused at the door |
| Feature contract | `f5ad9df207795351` / `f0384c75cac8218a`, both asserted at load and at inference |
| Season-state rule | `season_state_v1` — derived from the NFL schedule, never a date literal |
| Freshness rule | `ros_source_freshness_v1` — a `through_week=N` build needs weeks 1..N complete |
| Methodology | `phase12_ros_v1`; draws 10,000, the ADR-074 declared fallback |
| New artifacts | `ros_tiers`, `inseason_opportunity`, `ros_build_metadata` (3 new schemas) |
| Behaviour source | Sleeper add/drop, `behavior/` prefix on the append-only snapshot store |
| Opportunity method | `phase12_opportunity_v1` — counts over a named window, never a price |

### Two rules, two gates, deliberately not one

**Played** and **available** are different facts and are decided separately. `season_state_v1`
answers *which product* (has the season's first regular-season kickoff happened, plus a 6-hour
completion buffer); `ros_source_freshness_v1` answers *which week may be built* (does upstream
carry every scheduled team for weeks 1..N, with no gap behind N). A season that has started with
no complete upstream week yields a **critical** `ros.no_complete_week`, not a week-0 board.

### The firewall is checked, not asserted

The Opportunity Board copies seven intrinsic fields from the ROS board verbatim, and
`cross_artifact.intrinsic_firewall` compares them **over the published bytes** of both artifacts.
Behaviour decides *visibility* only: a Sleeper signal can surface a player from beyond the tier
depth, and can never move a rest-of-season number. `tests/unit/test_opportunity_board.py` asserts
both directions.

### Publication is all-or-nothing

`run_ros_build` stages the whole bundle into a sibling directory and `os.replace`s it only after
every artifact validates. An earlier version wrote metadata after a failed artifact — a partially
refreshed board, which is the failure mode the roadmap names. A pool too small to have a
replacement now **withholds** rather than publishing NaN (the draw loop records "no baseline" as
NaN, and `is_not_null()` does not catch it; the filter is `is_not_null() & is_finite()`).

### The rehearsal, and why it is 2024 and not 2025

Today is 2026-09-04. The first 2026 regular-season kickoff is **2026-09-10T00:20:00Z**, so
`season-state` resolves to `preseason_draft` / `draft` and the live in-season path **cannot** be
exercised on 2026 data. It was rehearsed instead: a second, **non-production** fit on 2017-2023
serving 2024, then a real `build-ros --season 2024 --through-week 8`:

```
season state  : regular_season (in_season)     ros_tiers   : 4,500 records
build id      : 2024w08-intrinsic-ros-v1-...   long absence: 241 players flagged
quality gate  : pass (0 critical, 3 warning)   validate-artifacts: 0 critical, 0 warning
```

The three warnings are the declared ones: tier stability, the 10,000-draw fallback, and the absent
behaviour feed. **2024 was chosen over 2025 deliberately** — the sealed season is spent, and
scoring anything on it again would be a second bite. No accuracy metric was computed on the
rehearsal at all; it proves the pipeline runs, not that the model is good.

### The dataset content hash moved, and the row count did not

The Phase-12 dataset rebuild produced content hash **`1590cde5…`** where Phase 11 recorded
**`c976f5f8…`** — with **identical** row count (455,157) and **identical** feature-set and schema
hashes. That is an upstream data revision inside nflverse, not a code change: the columns, the
contract and the cutoff rule all reproduce. The production artifact records the hash it was
actually trained on via its dataset manifest, which is the point of recording it.

### The season's two edges, found by review and fixed before merge (ADR-079)

Three lifecycle defects that neither the fixtures nor the 2024 rehearsal could reach, because
both sit in the **middle** of a season:

| defect | what would have happened | fix |
|---|---|---|
| ROS build gated on `mode` | every refresh from the first kickoff to the first published week fails; the deploy job is downstream, so the **draft** board freezes for a week | gate on `latest_snapshot_week`, which the schedule alone decides |
| `ros.no_complete_week` always critical | the opening-week cadence reads as an outage and fails the job | `ros.awaiting_first_week` (warning) at ≤1 played week; critical from two |
| `season_complete` reaches `RosCutoff` | uncaught `ValueError` on every refresh from January onwards | bound by the remaining horizon first; `ros.season_complete` warning, no board |

And one correctness defect in the freshness gate itself: it documented club **membership** and
implemented `games * 2` against a distinct count, so a week that lost one club and gained a stray
row for another passed. `WeekWindow` now carries the scheduled club set, both sides go through
`normalize_team_code`, and the diagnostic names the missing and unexpected clubs.

The product gained a third situation as a result — **season under way, no board yet** — carried
on the draft build's `build_metadata.season_state` block, which is the only artifact published in
every state. A `season_state.json` of its own was considered and rejected as a second schema, a
second fetch and a second way for two published files to disagree about one season.

`tests/unit/test_ros_lifecycle.py` walks the four states the review asked for plus the two at the
far end; `test_workflows.py` pins which key the workflow's `if:` reads; both new product states
have an end-to-end test and a screenshot (`39-`, `40-`).

### What Release 2 does not have

**No live in-season week has ever been built.** Everything in-season is proven on fixtures and on
the 2024 rehearsal. The first real exercise is the Tuesday after Week 1 (`"40 12 * * 2"`), and
until it runs the in-season path is *validated but not observed*. This is an **operational item
for after merge** rather than a release blocker: it is an observation the project will make, not
something it can act on now.

**FantasyPros is unmet and reconciled (ADR-080).** The provisioned key is free-tier — 40 distinct
players, no ADP endpoint at all. The original clause-1 criterion stays recorded as historically
unmet; FantasyPros stays `benchmark_only` with its revisit condition unchanged; Release 2's
production source scope is FFC + MFL for draft ADP with Sleeper behaviour in season. A vendor
entitlement is not something the project can act on, so it no longer holds `v2.0.0`.

### Commands and gates run (Phase 12)

```bash
uv run ruff check . && uv run ruff format --check .   # clean, 241 files
uv run mypy                                            # 152 source files, clean
uv run pytest                                          # 1,429 passed, 4 live-network deselected
uv run ffdraft build-fixture-artifacts                 # 0 critical, 5 warning (documented fixtures)
uv run ffdraft validate-artifacts <fixture build>      # 0 critical, 0 warning
npm run lint && npm run typecheck                      # 0 errors (3 pre-existing compiler warnings)
npm run test -- --run                                  # 291 passed
npm run build                                          # clean
npm run e2e                                            # 92 passed (chromium, mobile, a11y)
npx playwright test --project=smoke-chromium           # 13 passed
npm run e2e:screens -- docs/visual-qa/2026-09-04-phase12   # 43 screens, exit 0
```

Phase-12 specific:

```bash
uv run ffdraft season-state                             # preseason_draft / draft, next change 2026-09-10
uv run ffdraft train-ros-production                     # the committed artifact, 2017-2025
uv run ffdraft build-ros --season 2024 --through-week 8 # the rehearsal, gate pass
uv run ffdraft capture-behavior                         # Sleeper add/drop into behavior/
uv run ffdraft ros-model-card --model models/production/intrinsic-ros-v1
```

Playwright needs `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/opt/pw-browsers/chromium` in this sandbox
(the pinned headless-shell build is absent; `/opt/pw-browsers/chromium` is the working binary
here, unlike the versioned path Phase 11 recorded). `npm run e2e:browsers` (Firefox and WebKit)
remains runner-only, as since ADR-059.

### Four UI defects the screenshots caught that the tests did not

Recorded because each was invisible to a passing suite and visible in a picture:
colliding table headings on the opportunity board; a wide table's caption running off the right
edge; the footer naming the **draft** model under a rest-of-season board; and a machine phrase
spliced mid-sentence in the behaviour-outage notice. All four are fixed and all four now have a
screenshot. A fifth was found by measurement: a season-mode band on every page pushed the
arbitrage board below the fold on a phone, so the indicator moved into the masthead and the band
now renders only when there is something to switch to.

### One pre-existing flake, root-caused

`a11y.spec.ts` "a visible focus indicator exists on every custom control" failed about half the
time when the mobile project ran first — **on the pre-existing base as well**, verified in a
worktree at the merge commit. Cause: `.status-chip` and six sibling controls declared
`transition: all`, which includes `outline-width`, so the shared focus ring **animated in over
160ms** and the assertion sampled it mid-transition at 0px. A keyboard user's own position was
being animated. Fixed with a `--t-control` token naming the surface properties; five consecutive
combined runs green.

### What Phase 13 inherits, and what it must not assume

- **`intrinsic-ros-v1` is frozen, and now has an artifact to be frozen *as*.** A refit for a newly
  completed season is routine and needs only `RosRefitReason.NEW_COMPLETED_SEASON` plus an
  unchanged configuration hash. Anything that moves that hash is a methodology change and needs a
  fresh sealed season (ADR-077, ADR-078).
- **The in-season path has never seen a live week.** Treat the first post-Week-1 refresh as an
  observation, not a formality.
- **The mode is not a promise that a board exists.** `product_mode` and `latest_snapshot_week`
  answer different questions and disagree in two windows every season has (ADR-079). Anything
  new that keys off "is it in season" should key off the snapshot week instead, and anything
  that reaches `RosCutoff` must be bounded by the remaining horizon first.
- **The freshness gate compares club sets.** If a future source needs a different vocabulary,
  extend `normalize_team_code`; do not weaken the comparison back to a count.
- **The behaviour feed is optional by construction and must stay that way.** Its failure is a
  warning that empties three columns; a critical ROS input failure withholds the whole bundle.
- **Do not add a learned opportunity score.** The board is deliberately three orderings over
  unlike units and no blend. Blending an add count with a VORP would manufacture a rank gap out
  of quantities that do not share a scale.
- **The two ranks are two models.** `fair_rank` and `ros_fair_rank` may sit side by side and may
  never be averaged, differenced into a single "true" rank, or presented as versions of one
  number.

---

## Phase 11 — implemented 2026-09-04, merged 2026-09-04 as jeisey/jeisey-tiers#32

**Exit gate met after the production-readiness pass.** The
rest-of-season model `intrinsic-ros-v1` is built, validated in development and on the sealed
season, and **accepted for Phase 12**. It failed `ros_promotion_v1`; that failure is preserved
in full, and the readiness pass established the failing clause was mis-specified for a
zero-inflated target rather than describing a defect. Under the successor `ros_promotion_v2` —
frozen and committed before it touched any evidence — `RC1` is **promoted** (ADR-075, ADR-077).
Phase 11 remains entirely offline: no artifact, no schema, no frontend change, nothing
published. Phase 12 has **not** been started.

### What Phase 11 built

| | |
|---|---|
| Grain | `season × through_week × player_id × scoring_preset` |
| Cutoff rule | `ros_cutoff_v1` — week N reads weeks 1..N of season Y and any earlier season |
| Label | `ros_label_v1` — remaining games, remaining points per appearance, remaining points |
| Dataset | **455,157 rows**, 2017-2025, content hash `c976f5f8…`, `data/ros/` (gitignored) |
| Feature set | `ros_core_v1` (`f5ad9df207795351`) — **121** inputs: 78 inherited preseason + 43 in-season |
| Schema hash | `ros_features_v1` = `f0384c75cac8218a` |
| Candidate | `rc1_ros_hurdle_v1` — availability × conditional performance, Monte Carlo composed |
| Comparator | `R2` (shrinkage blend), picked by the frozen rule, not by preference |
| Sealed season | 2025, **CONSUMED** once on 2026-09-04 |
| Promotion | **not promoted** under `ros_promotion_v1` (preserved); **promoted** under `ros_promotion_v2` |
| Production status | **`RC1 ACCEPTED FOR PHASE 12`** (ADR-077) |
| Replacement | `rostered_depth` (`ros_replacement_v1`) |
| Model card | `models/cards/intrinsic-ros-v1.{md,json}` |

### The result, and the clause that refused it

`RC1` against `R2`, paired within cell:

| | development (948 cells, 253,197 rows) | sealed 2025 (192 cells, 53,307 rows) |
|---|---|---|
| MAE | **−2.4632** [−2.5305, −2.3958] | **−2.2497** [−2.3774, −2.1285] |
| mean pinball | **−0.8084** [−0.8328, −0.7857] | **−0.7136** [−0.7513, −0.6755] |
| Spearman | **+0.1203** [+0.1184, +0.1229] | **+0.1163** [+0.1120, +0.1216] |
| top-K recall | −0.0034 [−0.0044, +0.0079] — unresolved | −0.0078 [−0.0141, +0.0156] — unresolved |

Clauses 1, 2 and 3 pass in both. **Clause 4 fails on `games_played_band / no_games`**:
candidate P10-P90 coverage 0.964 in development, 0.957 on 2025, against a [0.60, 0.95] band.

**That clause was mis-specified, and the readiness pass proved it rather than asserting it.** A
P10-P90 interval covers 0.80 only for a *continuous* target. Where a predictive distribution has
an atom of mass `p >= 0.10` at its own tenth percentile, a **perfectly calibrated** interval
covers exactly **0.90**; where `p >= 0.90` both quantiles are zero, the interval collapses to a
point, and coverage is `p`. So a perfectly calibrated forecaster with an interval of **width
zero** breaches v1's ceiling — a clause written to catch "an interval so wide it says nothing"
refuses the narrowest possible correct interval. A test asserts all three cases.

The measurement agrees. The **climatological reference** (`ffdraft.ros.reference`) — the
coverage a calibrated, player-blind forecaster attains, computed from outcomes alone — is
**0.843-0.926** across all twenty-two development cohorts and **0.926** on the zero-game cohort,
where P(Y=0) = 0.885. Not one cohort is near 0.80. v1's band was centred on a value the target
makes unreachable everywhere.

**The threshold was never moved** (ADR-073 stands). `ros_promotion_v2` was frozen in `5e532c7`
containing the rule and no result, then applied to the prediction frame the original run wrote —
same 253,197 rows, no refit, macro metrics reproducing to the digit. It keeps every v1 threshold
that remained meaningful, adds a clause v1 lacked (4c, cohort pinball loss), states width against
climatology (4d), states coverage against the attainable reference (4e), and **tightens** the
under-coverage allowance from 0.20 to 0.15. **PROMOTED** (ADR-075).

**The margins are the evidence that v2 was not reverse-engineered.** The three tightest clauses
in the whole gate are all *under*-coverage, all comfortable passes under v1 and near-failures
under v2: `high_capital_rookie` 0.763 against an attainable 0.898 (**0.015** headroom),
`changed_team_in_season` 0.782 against 0.900 (0.032), `extreme_uncertainty` 0.781 against 0.880
(0.052). The cohort v1 refused `RC1` for is now only the tenth-tightest of twenty-two.

One extra cohort fails on 2025 only: `in_season_arrival`, MAE 1.08 → 1.69 on 315 rows, where
the baseline confidently predicts ~0 with a 1.7-point interval and is mostly right. The
candidate is better *ordered* on the same rows (Spearman −0.060 → +0.160).

**That cohort was investigated on development evidence only, and needs no model change**
(ADR-076). On 4,296 development rows `RC1` wins the proper score by 20.7%, wins ordering, edges
MAE, and is far better calibrated: the baseline under-covers by **0.237** against attainable,
carrying a 12.0-wide interval where climatology is 28.3 — it is overconfident, not precise. A
sparse-history fallback would swap a calibrated forecast for that one, and would change
production outputs with no sealed season left to evaluate them honestly. **No change was made,
so the spent 2025 result still describes the model being accepted.**

### The leakage audit found a real defect

Universe membership was a *season* property: anyone who appeared anywhere in season Y got a row
at every cutoff of Y, so a week-3 snapshot contained a row for a player who signed in week 9.
The row was all zeros; its **existence** was the leak. The constructive audit caught it —
rebuild week 3 from a panel truncated at week 3 and the row count fell from 120 to 96.

Nothing shipped wrong: a downstream `position` filter had been dropping those rows because
position for an unobserved arrival is null. That was luck. The rule now lives in
`build_in_season_features` where the audit can see it (ADR-068).

### The value study

- **Replacement.** Both interpretations run over identical draws, twelve scenarios. They
  disagree materially — worst fair-rank Spearman 0.9981, largest mean |Δrank| in the top 150
  2.15, smallest top-50 overlap 0.940, largest single move 41 places — so `rostered_depth` is
  used. `bench` in `config/league-defaults.yaml`, carried for user context in V1, is now
  load-bearing for the in-season board (ADR-071).
- **Convergence: fails, as preseason did.** No count in [1000, 2500, 5000, 10000] meets every
  tolerance; at 10,000 the seed-to-seed tier ARI is 0.451 at week 4 against a 0.900 bound. The
  *value* quantities are inside tolerance; what does not converge is the tier partition.
- **Tier stability: fails on boundary agreement, 0.167 against 0.500.** Everything else passes
  and by a distance — bootstrap ARI 0.857, no singletons, tier-count CV 0.074, cross-preset ARI
  0.524, and realized remaining VORP falls across **100%** of adjacent tier pairs. Membership is
  reproducible; the boundary's *location* is not. Penalty 3.0, 6.8 mean tiers (ADR-074).

### What Phase 12 inherits, and what it must not assume

- **`intrinsic-ros-v1` is an accepted production model** under `ros_promotion_v2` (ADR-077).
  What that licenses: building the in-season product on it. What it does not: publishing a
  number without the ADR-076 disclosures, drawing a tier boundary as a line, presenting
  `ros_fair_rank` as comparable with the preseason `fair_rank`, or changing the model's outputs.
- **Six inherited limitations, all measured, none repaired.** Overconfident on high-capital
  rookies (coverage 0.763 against an attainable 0.898 — the tightest clause in the gate, 0.015
  from failing); close to unable to order the long-absence cohort (Spearman 0.311 against 0.797);
  conservative intervals on the zero-game cohort (14.5 against a climatological 4.5); the spent
  sealed season; tiers as bands not lines; no injury feature.
- **`returning_from_absence` carries a disclosure contract** (ADR-076): a machine-readable flag
  on the published artifact, `weeks_since_last_game` beside it, an explicit statement that no
  injury or practice-report information is used, no presentation as medical status, no
  colour-only encoding, and the measured ordering weakness in the published limitations. Phase 12
  implements it; Phase 11 built no UI.
- **`ros_promotion_v2` was never applied to 2025.** The saved sealed prediction frame is on
  disk; re-scoring it would have been one command. It was deliberately not done — running a
  newly written rule against the sealed season is using it to evaluate the rule, which is a
  second bite at a one-shot resource. `final_holdout.md` carries the v1 verdict alone and is
  unchanged by this pass.
- **The sealed season is spent, and the readiness pass changed no model output.** 2025 was
  opened once, before the pass began; no fallback, no retrain, no tuning, no feature was added,
  so the published out-of-time result still describes the model being accepted. **Any future
  change to `RC1`'s outputs invalidates that and needs a fresh sealed season** — which is why
  ADR-076 declines a sparse-history fallback rather than designing one.
- **Tier boundaries may not be drawn as lines.** Same finding as Release 1, same response: a
  band, and text that says so.
- **Nothing is published and nothing runs on a schedule.** `build-ros-dataset` performs network
  I/O and is not in `daily-refresh.yml`. The weekly availability rule — a week-N snapshot may
  only be built once the upstream release covering week N exists — is documented in
  `docs/OPERATIONS.md` and is Phase 12's to enforce.
- **There is still no injury feature, and the cohort that needs one is measurably the worst.**
  `returning_from_absence` Spearman 0.294 → 0.311 in development: both near-random. ADR-070
  records the exact four things a source would have to produce.
- **Release 1 and Phase 10 are byte-identical.** The only shared-code change is one optional
  parameter on `simulate_vorp` whose default is Release 1's rule, plus two additive members on
  the `Availability` enum. The preseason feature-schema hash is unchanged.

### Commands and gates run (Phase 11)

```bash
uv sync --frozen
uv run ruff check . && uv run ruff format --check .   # clean, 222 files
uv run mypy                                            # 140 source files, clean
uv run pytest                                          # 1,329 passed, 4 live-network deselected
uv run ffdraft build-fixture-artifacts                 # 0 critical, 5 warning (documented fixtures)
uv run ffdraft validate-artifacts <fixture build>      # 0 critical, 0 warning
npm ci && npm run lint && npm run typecheck            # 0 errors (2 pre-existing warnings)
npm run test -- --run                                  # 272 passed
npm run build                                          # clean
npm run e2e                                            # 70 passed (chromium, mobile, a11y)
```

Phase-11 specific, all run on this branch:

```bash
uv run ffdraft build-historical --last-season 2025      # 11,605 feature rows, gate pass
uv run ffdraft build-ros-dataset --last-season 2025     # 455,157 snapshot rows, gate pass
uv run ffdraft evaluate-ros                             # 5 folds, 948 cells, ~26 min
uv run ffdraft evaluate-ros-value                       # ~28 min
uv run ffdraft evaluate-ros --final-eval \
  --confirm-final-eval RELEASE-ROS-FINAL-HOLDOUT-2025 \
  --final-eval-reason "..."                             # the one sealed run, ~12 min
uv run ffdraft ros-attribution --season 2024 --through-week 8 --position RB
uv run ffdraft ros-model-card
uv run ffdraft feature-dictionary --ros

# The production-readiness pass. Re-scores the prediction frame the development run wrote:
# the same 253,197 rows, no model refitted, macro metrics reproducing to the digit.
uv run ffdraft evaluate-ros --predictions data/ros/ros_predictions_experiment.parquet
```

`npm run e2e:browsers` (Firefox and WebKit) remains runner-only in this sandbox, as it has been
since ADR-059. Phase 11 changed **no** frontend file, so the browser matrix has nothing new to
cover; the chromium/mobile/a11y suite was run anyway to prove the shared-code change to
`simulate_vorp` did not move a published number, and it did not. Playwright needs
`PLAYWRIGHT_CHROMIUM_EXECUTABLE=/opt/pw-browsers/chromium-1194/chrome-linux/chrome` here — the
unversioned `/opt/pw-browsers/chromium` directory is not the binary.

---

## Phase 10 — implemented 2026-09-02, merged 2026-09-03 as jeisey/jeisey-tiers#27

Exit gate partially met. One criterion failed on measured evidence (FantasyPros publication)
and is recorded rather than rounded up.

### Post-merge corrections (2026-09-03)

Two defects, found by looking at the deployed site rather than at the test suite.

**1. `verify:board` failed the refresh** ([33709328259](https://github.com/jeisey/jeisey-tiers/actions/runs/33709328259)), on all 30 arbitrage rows, against a site that was correct. `verify-real-build.mjs` indexed cells by position; Phase 10 inserted three columns and `Score`/`Trend` moved. Fixed by reading columns from the header row, and by running `verify:board` in `ci.yml` so a frontend column change is caught on the pull request rather than in production (jeisey/jeisey-tiers#28).

**2. Phase 10 was never wired into production** (ADR-067). The refresh then ran green and published a board that was Release 1 with three extra column headings: no FFC, still 300 rows, `FP ECR` and `Spread` empty on every row. Every gate passed because each measured a part in isolation.

| symptom | cause |
|---|---|
| no FFC anywhere | `daily-refresh.yml` never called `capture-market-source` |
| one market, empty Spread | `pipeline/market.py` passed no `extra_quotes` |
| 300 rows | production published `TIER_BOARD_DEPTH`; `TIER_DEPTH_V2` and `build_surface_universe` were imported by no pipeline |
| `FP ECR` all null | the column shipped for a source that publishes nothing (ADR-064) |

Now: `ffdraft.market.extra` joins retained snapshots to the arbitrage build; `build-current --full-board` hands the untruncated universe to `build-arbitrage --full-board` so the surface rule can rescue beyond the depth; publication depth is `TIER_DEPTH_RULE.depth` (500) while Phase 4's frozen `TIER_BOARD_DEPTH` (300) is untouched; the coverage gate's severity depends on whether the caller certified a complete board; and the arbitrage table renders a market-dependent column only when some row has a value.

**3. The first refresh after the wiring failed the cross-artifact gate** ([33789677907](https://github.com/jeisey/jeisey-tiers/actions/runs/33789677907)). `cross_artifact.arbitrage_player_not_in_tiers` requires arbitrage players to be a subset of tier players — which is precisely what a surfaced row is not. Ten `redraft-10` players were rescued from beyond depth 500, published on the arbitrage board as designed, and rejected by an invariant that predated the rescue. The rule now exempts a row that declares itself an exception in both `outside_tier_board` and `surface_reasons`; an undeclared absence is still critical, and the inverse lie (flagged beyond the depth while tiers publishes him) is now caught too.

**4. The third refresh failed `verify:board`, and the audit found why there were three** ([33793938632](https://github.com/jeisey/jeisey-tiers/actions/runs/33793938632)). All thirty arbitrage rows mismatched against a page that was correct: the board defaults to FFC and the verifier compared the flat V1 `market_adp`, which is MFL's. The same assumption sat in the draft rail, the player card and a positional Trend-column check.

**No fixture had ever carried a second market** — not the Python golden artifact, not the TypeScript fixtures — so every local gate ran against a single-market bundle and every consumer that only misbehaves on the real shape was invisible. Both fixture generators now build two disagreeing markets, partial coverage, asymmetric dispersion and a priced surfaced player, so the gates exercise production's shape by default. The selector governs the whole page; an unpriced row keeps its place with an em dash.

**What the next production build will show, and what to check.** The tier board becomes 500 rows per block, so tier boundaries in the top 300 may move — the segmentation now sees 500 players. Confirm FFC appears in the market selector and that `build_metadata.json` lists it as `priced`. If FFC's capture failed, the board degrades to one market with a warning naming it, which is the intended behaviour and not a silent absence.

### Accepted source dispositions

| Source | Disposition | Semantics that must not be flattened |
|---|---|---|
| `fantasyfootballcalculator_adp` | **production_allowed** | ADP; **rolling 7-day** window; scoring exact (STD/HALF/PPR); **league size null and not claimable**; genuine per-player `stdev`; `high`/`low` are order statistics, not an SD |
| `myfantasyleague_adp` | production_allowed, **unchanged** | ADP; **season-cumulative**; `adp_sd` permanently null; cohort exactness is a per-preset verdict |
| `fantasypros_ecr` | **verify_before_use — retained, NOT published** | ECR only; dispersion measured in ranks; no ADP exists at this tier |
| `sleeper` | production_allowed | Player map once/day; add/drop are **behaviour**, never a price; `search_rank` is not ADP |
| ESPN | **disabled**, unchanged | — |

### FFC probe results (2026-09-02)

- Schema: `player_id, name, position, team, adp, adp_formatted, times_drafted, high, low, stdev, bye`; envelope `status, meta, players`; `meta.{type,teams,rounds,total_drafts,start_date,end_date}`. All fields 100% populated.
- **`teams=` accepted and ignored** — byte-identical per player across 8/10/12/14 in all three formats, **zero rows differing in nine comparisons**. ADR-056 reproduced, not overturned.
- Cohorts: standard 221 rows / 186 core / 1,794 drafts / deepest ADP 172.6; half-ppr 233 / 3,142 / 188.6; ppr 264 / 8,007 / 201.1.
- **Window: 7 days** (2026-08-26 → 2026-09-02). MFL is cumulative.
- `stdev` 221/221 populated, range 0.60–31.90.
- **FFC's whole population is under 300 rows**, so "FFC top 300" is the whole source.
- CSV path returns HTML; the JSON path with an explicit `year` is the reproducible one.

### FFC linkage

```text
rule phase10_linkage_v1   source rows 270 (48 non-core excluded)
relevant 222   accepted 222 (100.000%)   quarantined 0   top-300 unresolved 0
gate >= 90% -> PASS      accepted_by_method {resolved_exact_name_position: 222}
```

- Alias file: `config/market-aliases/fantasyfootballcalculator_adp.yaml` (222 entries).
- Report/quarantine: `docs/source-probes/2026-09-02/fantasyfootballcalculator_adp-linkage/`.
- **Every row matched exactly**; the fuzzy path was not needed once. It stays for the rookie spellings and mid-season signings that will arrive.
- `ffb_ids` enrichment: **not used and not vendored.** Coverage was 100% without it, and the roadmap makes it conditional on needing help. The licensing question it raises was therefore never reached.
- Generated aliases never outrank `config/identity-aliases.yaml`, which loads last.

### FantasyPros — the failed criterion

**The provisioned key is on the free tier.** Every response: `public_api_limited: true`,
`tier: "free"`, exactly ten rows. `limit`, `offset`, `start`, `page`, `max_results` and
`ranks` all returned the same ten rows and the same first player. Per-position calls reach
**40 distinct players** across QB/RB/WR/TE, against a documented `count` of 407 receivers and
225 tight ends.

**There is no ADP at all**: `/json/nfl/{season}/adp` → `403 Missing Authentication Token`;
`type=adp` returns the ECR row shape with no ADP field.

Endpoint that works: `GET /public/v2/json/nfl/{season}/consensus-rankings?position={QB|RB|WR|TE|FLX|ALL}&scoring={STD|HALF|PPR}&type=draft&week=0`.
`position=ALL` 400s without `type=draft&week=0`.

Captured fields: `rank_ecr, rank_ave, rank_min, rank_max, rank_std, pos_rank, tier,
player_ecr_delta, total_experts (93–109), last_updated ("9/02" — no year, no time, never
promoted to `source_as_of_utc`)`. Scoring axis genuinely reorders.

**Identity: joins by id, no linkage needed** — `sportsdata_id` 40/40 via Sportradar,
`player_yahoo_id` 36/40 via Yahoo.

**Budget:** 50/day (half the vendor's 100), 1 req/sec, both enforced in `RequestBudget`;
deterministic 12-request plan (4 positions × 3 scoring). Key read from `FANTASYPROS_API_KEY`
in Actions only, sent as `x-api-key`, never a query string, never printed or cached.

**Revisit condition (exact, and tested on every capture):** a key whose responses omit
`public_api_limited` (or set it false) and whose `count` equals the rows delivered. Then flip
`MarketSourceSpec.publishable` — one line.

### Sleeper measurements

Player map 14,651,318 bytes (13.97 MiB) / 12,226 records / 4,041 core; `player_id` 1.000,
`sportradar_id` 0.948, `yahoo_id` 0.559, `espn_id` 0.547, `gsis_id` 0.312, `search_rank` 0.974.
Once-per-day rule unchanged. Trending returns a **bare list** of `{player_id, count}` with no
timestamp, so the snapshot records the request: `limit` honoured exactly (5/25/100),
`lookback_hours` honoured (6h vs 24h share 24 of 25 ids; 6h vs 72h, 22).

### Tier depth and surface coverage

`phase10_tier_depth_v2` = **500**, superseding `phase4_tier_depth_v1` = 300, which is retained
so a Release 1 board stays reproducible.

**It is a reasoned choice, not a measured optimum.** `scripts/phase10_depth_analysis.py` was
written to measure it from the joined board and found the question **unanswerable from
published artifacts**: an arbitrage row exists only for a player already on the tier board,
so against a board published at depth 300 every "priced players beyond 300" count is zero
*by construction*. Run [33655647823](https://github.com/jeisey/jeisey-tiers/actions/runs/33655647823)
returned nine blocks of zeros; reading that as "300 is fine" would have been the
wrong-denominator mistake ADR-054 recorded elsewhere. The script now detects the circularity
and refuses to conclude from it.

Bounds that *are* measured: 300 is definitively too shallow (the roadmap's own motivating
case is one priced player beyond it); FFC's whole population is 221–264 rows with a deepest
ADP of 201.1; the deepest launch preset drafts 182 players. 500 is the smallest simple value
with headroom over the one measured bound.

**The safety net is the thing that was missing before.** The surface coverage gate is
*critical*: if 500 is ever too shallow a resolved top-market player fails the build rather
than disappearing quietly. Answering the question properly needs the full intrinsic board
joined against a market snapshot — a production build with the retained store attached — and
the first live multi-source refresh is where to re-check it.

Surface coverage required: **100%** of resolved top-market rows, enforced as a **critical**
check. Unresolved source rows are counted separately and never enter the denominator.

### UI

Market selector on Arbitrage: derived from what the build published, defaulting to **FFC
Recent** for draft week, with `Cross-market` offered only when two markets actually priced
someone. Window and observed-dimension text beside it. Per-source column headers; ECR in its
own column with `ecr_gap`; a `Spread` column that is null — not zero — when one market spoke.
Player card gains the full comparison table and the mini trend chart. Selection is in the URL
as `?market=`, validated for shape rather than membership so a link from a build with one
more source still opens. CSV gains twelve columns naming source and signal.

### Market-trend chart

`market_trend_series.json`, contract 1.0, generated from the retained snapshots. **Inverted y
axis** — up is earlier, up is more expensive — with the direction in text as well as colour.
Below three points it says so in words. The browser calls no vendor; a bundle test asserts the
fetch list contains no vendor host. The scalar `market_trend` remains for sorting, CSV and the
accessible summary.

### Commands and gates run

```bash
uv run ruff check . && uv run ruff format --check .   # clean
uv run mypy                                            # 118 files, clean
uv run pytest                                          # 1,196 passed, 4 live-network deselected
uv run ffdraft build-fixture-artifacts --out tests/fixtures/artifacts --git-sha 0000000
uv run ffdraft validate-artifacts <fixture build>      # 0 critical, 0 warning
npm ci && npm run lint && npm run typecheck            # 0 errors (2 pre-existing warnings)
npm run test -- --run                                  # 270 passed
npm run build                                          # clean
npm run e2e                                            # 70 passed (chromium, mobile, a11y)
npx playwright test --project=smoke-chromium           # 13 passed
```

The fixture build itself reports **0 critical, 5 warning** — every warning is a fixture that
exists to exercise a fail-closed identity path, and each is asserted by name in the pipeline
tests. The Playwright runs used the sandbox's pre-installed Chromium
(`PLAYWRIGHT_CHROMIUM_EXECUTABLE`), which is what `playwright.config.ts` already looks for.
**`npm run e2e:browsers` — the Firefox and WebKit smoke gate — cannot run here**, because
those two browsers are not present in the sandbox and are not downloadable through its egress
policy (ADR-059). It ran on a runner instead: `ci.yml` triggers on `pull_request`, so the
`browsers` job first ran when jeisey/jeisey-tiers#27 opened, and it **passed** — Firefox and
WebKit against the Phase-10 market selector, per-source headers and hand-drawn trend SVG.

New CLI: `ffdraft capture-market-source <source>`, `ffdraft link-market-source`.
New workflows: `source-probe-phase10.yml` (dispatch/request, inert),
`phase10-linkage.yml` (dispatch/request, commits the alias file).

### What Phase 11 inherited from Phase 10, and what it confirmed

- The multi-source **code path** is complete and fixture-tested; the **published** board still
  needs one production refresh that captures FFC into the private store. Nothing further is
  required in this repository for that.
- Every gate has now run somewhere: `chromium`, `mobile`, `a11y` and `smoke-chromium` in this
  sandbox, and the Firefox/WebKit cross-browser smoke on a runner, green on the PR. ADR-059
  still holds — that gate is runner-only here and must not be assumed reproducible locally.
- Sleeper add/drop retention is implemented but **has not yet run in production**, so the
  in-season history Phase 12 expects starts accumulating from the first refresh that includes
  it — not from today.
- The V1 intrinsic model, its methodology, its feature set and its fair ranks are untouched.
  Nothing in Phase 10 reads market data into an intrinsic feature, and the forbidden-feature
  guard still covers it. Phase 11 confirmed it from the other side: the same guard runs over
  the rest-of-season input list, and the two models share no target.

---

## Previous phases


**Phase 9B — complete. V1.0.0 released (2026-09-01).**

| | |
|---|---|
| Release date | 2026-09-01 |
| Tag | `v1.0.0` — <https://github.com/jeisey/jeisey-tiers/releases/tag/v1.0.0> |
| Release commit | `5511370a52dc057471f9756f1da480e5756d914c` |
| Live URL | <https://jeisey.github.io/jeisey-tiers/> |
| Final CI | [33525398786](https://github.com/jeisey/jeisey-tiers/actions/runs/33525398786) — green on the release SHA |
| Final daily refresh | [33526105451](https://github.com/jeisey/jeisey-tiers/actions/runs/33526105451) — success, deployed |
| Live smoke | [33526715705](https://github.com/jeisey/jeisey-tiers/actions/runs/33526715705) — nine presets, four CSVs, all live checks green |
| Build id | `2026-intrinsic-cb-hurdle-v1-20260901T153049Z` |
| Generated at | `2026-09-01T15:30:49Z` |
| Intrinsic model | `intrinsic-cb-hurdle-v1` |
| Methodology | `phase4_intrinsic_v1` |
| Arbitrage | `baseline (a0_rank_gap_v1)` |
| Feature set | `intrinsic_core_v1`, hash `7203befaa5be25a2` |
| Private store commit | `b0afbb8888a3871fd0d7ce5f8ecb96b627505656` |

Phase 9A — complete (2026-08-31). The frontend implements the owner's actual Claude Design source rather than a language inferred from his written brief.

Phase 8 — complete (2026-08-31). The site is live at **<https://jeisey.github.io/jeisey-tiers/>**, public, and refreshing itself daily at 07:17 America/New_York from sources it captures into a private store. The frontend was rebuilt around the owner's review, and every hardening track in the Phase-8 brief was run — apart from one item that could not be done and was recorded as blocked, which is what Phase 9A closed.

Phase 7 completed on 2026-08-22; the note below is its record and stays because it explains why the store lives where it does.

**The phase did not start where its task list said it did.** The append-only capture store lived on a `market-data` branch of this repository, and ADR-038's own consequences said that was safe *because the repository is private*. GitHub visibility is a property of a repository, not of a branch — there is no private branch inside a public repository — so going public would have published thousands of retained MyFantasyLeague payloads and normalized Sleeper rows, which are a private research cache under non-commercial terms. Excluding the branch from the Pages artifact would have done nothing, because `git clone` hands any visitor every branch. The store had to move first (ADR-049), and that reordered everything after it.

Three things are worth carrying forward as ideas rather than as file paths:

1. **Last-known-good is a job graph, not a checklist** (ADR-050). `capture → build → deploy`, the deploy job contains only the Pages actions, and nothing anywhere clears the live site before a new one validates. "A gate failed" and "the previous site is still serving" are therefore the same event rather than two facts that have to agree — and it has now held three times in production, twice for defects nobody designed a test for.
2. **The forced-failure proof breaks a real invariant.** It corrupts quantile monotonicity in a generated artifact and lets the ordinary validator reject it, so what stops the deploy is `artifact.non_monotonic_quantiles` — a production critical check — not an `exit 1` added for the test.
3. **Splitting the data out made permissions narrower, not wider.** The capture job used to need `contents: write` here; it now needs `contents: read` plus a token scoped to one other repository.

## Current target gate

**Phase 12 is implemented and merge-ready; Release 2's remaining item is an observation, not a
task.** The in-season product exists and every offline gate passes. What is left is the first
live in-season refresh — the Tuesday after Week 1, `"40 12 * * 2"` — which cannot be run before
the season starts (first 2026 kickoff `2026-09-10T00:20:00Z`). `docs/releases/v2.0.0.md` records
the definition of done clause by clause; clause 1 (FantasyPros) is recorded as historically
unmet and superseded by ADR-080 rather than left as a blocker the project cannot act on.

The question Phase 12 opened with is closed. Phase 11 handed over a promoted rest-of-season model
(ADR-077) with no production artifact; ADR-078 defined the smallest legitimate fit that serves
2026 without reinterpreting the spent holdout, and that artifact is committed.

**Release 1 has no open gate. V1 is released.** Phase 9B's checklist in `TASKS.md` is complete and its exit gate is met. Phases 0-8 were not renumbered; 9A was inserted before the release because the one blocked Phase-8 item became doable and doing it before tagging V1 was cheaper than tagging twice.

The next work is the post-V1 backlog at the end of this file. None of it is a launch blocker and none of it should be started as though it were a phase gate.

`docs/PHASE8_UI_FEEDBACK.md` is the human-to-implementation trace for the redesign: the owner's 2026-08-31 feedback and a status row per item, with item 1 now resolved. `docs/DESIGN_SOURCE_MAP.md` is the design source itself — what the five artboards contain, how each maps onto the product, and every deliberate deviation. Read both before touching the frontend again.

The visibility question ADR-016 deferred is closed: the repository is **public**, serving a public Pages project site from standard GitHub-hosted Actions, free and non-commercial — which is a licence condition rather than a preference, because `player_status.json` carries Sleeper fields to every visitor.

## Last validated commit

**`5511370a52dc057471f9756f1da480e5756d914c` on `main` — the released commit, tagged `v1.0.0`.** Everything below was run on it, locally and on runners: `ruff` clean, `ruff format` clean over 173 files, `mypy` clean over 111 files, `pytest` **1,058** passed (4 live-network deselected), `config-check` clean, the favicon generator's `--check` current, `npm lint`/`typecheck` clean, **234** vitest, **70** Playwright across `chromium`/`mobile`/`a11y`, both base-path builds, and `verify:board` with zero disagreements against the fixture build, the project-base-path build and the matured-market build. `npm run e2e:browsers` is runner-only here, as always, and was green in CI.

The command list below is the Phase-8 record with the Phase-9B verifiers added, and is still the right list.

```
uv sync --frozen
uv run ruff check .                 # clean
uv run ruff format --check .        # clean, 172 files
uv run mypy                         # clean, strict, 111 source files
uv run pytest                       # 1055 passed, 4 live-network deselected
uv run ffdraft config-check
uv run ffdraft audit-convergence    # phase8_simulation_convergence_v1 (ADR-057)

# The retained store, a separate PRIVATE repository (ADR-049)
git clone https://github.com/jeisey/jeisey-tiers-market-data ../market-data
uv run ffdraft validate-market-history ../market-data --season 2026

npm ci
npm run lint            # clean (2 known React-Compiler/TanStack warnings, ADR-048)
npm run typecheck       # clean, strict
npm run test -- --run   # 234 frontend tests
npm run build                                    # root base path
VITE_BASE_PATH=/jeisey-tiers/ npm run build      # project Pages base path
npm run e2e             # 70 Playwright tests: chromium + mobile + a11y
npm run e2e:browsers    # smoke across Chromium, Firefox and WebKit — RUNNER ONLY

# The Phase-9B release verifiers. Each takes a local build or a deployed --url.
npm run verify:board     # rendered board vs artifact bytes, cell by cell, one block deep
npm run verify:presets   # all nine scoring x league-size blocks, artifact and browser
npm run verify:presets -- --review "PPR/redraft-12,HALF/redraft-10,STD/redraft-14"
npm run verify:csv       # all four CSV exports, downloaded and parsed
npm run verify:live -- --url https://jeisey.github.io/jeisey-tiers --out live-artifacts
```

**Three environment notes that cost time and should not cost it again.**

1. This sandbox ships Chromium build 1194 at `/opt/pw-browsers` while the pinned Playwright wants a newer one, so `npm run e2e` fails every test with "Executable doesn't exist" until `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/opt/pw-browsers/chromium-1194/chrome-linux/chrome` is exported. `playwright.config.ts` reads that variable **per project**, and never hands it to Firefox or WebKit.
2. **`npm run e2e | tail` reports `tail`'s exit code, not Playwright's** — without `set -o pipefail` a completely red suite looks green.
3. **Firefox and WebKit cannot be installed here at all.** The egress policy blocks `cdn.playwright.dev` and `playwright.download.prss.microsoft.com`, so `npm run e2e:browsers` is a runner-only gate, the same shape as the source probes (ADR-009, ADR-059). `ci.yml`'s `browsers` job is where it runs.

`build-current`, `build-arbitrage` and `verify:board` on real data are **runner-only** here: the sandbox answers 403 to CONNECT for nflverse, MyFantasyLeague and Sleeper (ADR-009), which is the whole reason source work happens in Actions. The live site is unreachable from here too, so a deployed-site smoke is a runner or owner action.

## Production status

**A production model and a production arbitrage board exist.** `intrinsic-cb-hurdle-v1`, trained on 2014-2025, promoted through a sealed single-use holdout, serving a 2026 board for every launch preset; and the deterministic A0 arbitrage baseline built on top of it from retained market history, deployed and refreshing daily since 2026-08-22.

- `models/production/intrinsic-cb-hurdle-v1/` — **committed**, not gitignored (`PRD.md` section 15). 120 gzipped LightGBM boosters plus `metadata.json` carrying the spec, seed, training seasons, library versions, dataset manifest, `feature_set_hash` `7203befaa5be25a2`, `feature_schema_hash` `c495ba3177dcb989` and a SHA-256 per booster. No pickles anywhere: loading reads JSON and LightGBM's documented text format, and a tampered booster fails closed.
- `models/cards/` — the model card and the tier-method report, generated from the committed experiment reports and the artifact, never hand-written.
- `models/cards/arbitrage-method-a0.{json,md}` — the arbitrage method card, generated from the artifacts, the cohort report and the frozen constants.
- `web/public/data/` — the 2026 build: `tiers`, `projections`, `arbitrage`, `player_status`, `build_metadata`. Gitignored and reproducible. Everything else under `web/public/` — the three icons — **is** committed.
- **`jeisey/jeisey-tiers-market-data`** — the append-only point-in-time capture store, a private repository since Phase 7 (ADR-038 as amended by ADR-049). Not in this working tree; clone it separately.

The fixture stub `fixture-stub-0` is gone from the production path, and so is the Phase-1 stub arbitrage score: the fixture pipeline now drives the real A0 code.

What was there before and still is:

- `src/ffdraft/` — config, contracts, sources, identity, quality, artifacts, pipeline, CLI (Phase 1) plus `anchors.py`, `scoring/`, `features/`, `labels/`, `simulation/`, `leakage.py` (Phase 2) plus `modeling/` (Phase 3) plus `market/`, `arbitrage/`, `status/`, `retention/` and `pipeline/market.py` (Phase 5).
- `data/historical/` — the modelling dataset. Gitignored and reproducible; see "Phase-2 dataset" below.
- `docs/FEATURE_DICTIONARY.md` — every model feature with formula, sources and availability rule, generated from code and pinned by a test.
- `docs/experiments/phase3-intrinsic-baselines/` — the committed Phase-3 experiment reports, machine-readable and human-readable. Row-level predictions are gitignored.
- `.github/workflows/` — `ci.yml` (fixture-only gates, no vendor network, no store credential), `daily-refresh.yml` (the production path), `retrain.yml` (an evidence gate that mostly declines), `market-capture.yml` (out-of-band capture), `source-probe.yml` (Phase-0) and, since Phase 9B, `live-smoke.yml` (dispatch-only, gates nothing, deploys nothing). `.github/actions/market-data-store/` is the one way any of them reaches the private store.
- `docs/visual-qa/` — committed screenshots and the written review. One directory per review; `2026-08-31-design/` is Phase 9A's and does not replace Phase 8's, and `2026-09-01-release/` is Phase 9B's release-polish review (masthead, export controls, favicon) rather than a design review.
- `docs/releases/` — the notes each GitHub Release is published from. `release.yml` reads the file and refuses an empty one, so a release cannot ship with a placeholder.
- `scripts/workflow_summary.py` and `scripts/retrain_gate.py` — the two Phase-7 gate/report scripts, both runnable locally. `scripts/make_favicon.py` (Phase 9B) generates the committed icons from the owner's logo; CI runs it with `--check`.
- `web/tests/e2e/verify-*.mjs` — the release verifiers, each usable against a local build or a deployed `--url`: `verify-board` (rendered board vs artifact bytes, one block deep), `verify-presets` (all nine blocks, plus a measured `--review` of representative ones), `verify-csv` (all four exports), `verify-live` (the deployment itself).
- `web/` — the draft sheet: `src/data/` (contracts, loader, indexes, market derivations, flags, formats, CSV, URL state), `src/app/` (shell, controls, two tables, player detail, data view), `src/charts/` (Tier Board, Draft Rail), `src/components/`, `src/styles/base.css`, since Phase 9A `src/assets/fonts/` (two OFL families, vendored — `docs/SECURITY_LICENSE.md` section 8), and since Phase 9B `src/assets/jt_logo.png` (the owner's own artwork) plus the generated `public/favicon.{ico,png}` and `public/apple-touch-icon.png`.
- `tests/` — 1,058 network-free Python tests (4 live-network deselected); `web/tests/` adds 234 vitest plus 70 Playwright, and 13 more in the runner-only three-engine smoke.
- `docs/experiments/` — four committed experiment report pairs: the Phase-3 baselines and the three Phase-4 studies, plus the single final-holdout report. Row-level predictions are gitignored.

## Phase-2 dataset — the validated build

Target seasons **2014-2025**, positions QB/RB/WR/TE. Source windows: statistics 2009-2025 (the deepest declared lookback is five seasons), rosters 2013-2024 (always the *previous* season), depth charts 2025 only (the one target season with timestamped snapshots).

| Season | Rows | Rookies | Observed depth | Role proxy | No depth | Zero-point share (PPR) |
|---:|---:|---:|---:|---:|---:|---:|
| 2014 | 672 | 75 | 0 | 538 | 134 | 34.7% |
| 2015 | 667 | 78 | 0 | 537 | 130 | 33.1% |
| 2016 | 684 | 77 | 0 | 543 | 141 | 36.0% |
| 2017 | 1056 | 83 | 0 | 562 | 494 | 53.4% |
| 2018 | 1078 | 83 | 0 | 566 | 512 | 54.1% |
| 2019 | 1092 | 80 | 0 | 583 | 509 | 54.6% |
| 2020 | 1065 | 77 | 0 | 586 | 479 | 50.2% |
| 2021 | 1056 | 75 | 0 | 626 | 430 | 46.9% |
| 2022 | 1008 | 79 | 0 | 671 | 337 | 47.2% |
| 2023 | 1073 | 80 | 0 | 625 | 448 | 53.2% |
| 2024 | 1050 | 77 | 0 | 617 | 433 | 51.7% |
| 2025 | 1103 | 106 | 549 | 197 | 357 | 51.7% |

Quality metrics over the whole dataset: canonical key coverage 1.0, duplicate `(season, player_id)` keys 0, `age_at_anchor` coverage 0.967, snap-count `pfr_id` bridge coverage 0.977, ffopportunity coverage 0.954, label coverage 1.0 for every scoring and league preset. Excluded candidates: 25,476 non-core positions, 15 with no anchor-safe position, 12 with no canonical id, 1 ambiguous identity.

Anchors (all rule `draft_anchor_v1_tuesday_eod_pre_week1`, lead time 1.85 days in every season): 2014-09-03T03:59:59Z through 2025-09-03T03:59:59Z.

## Phase-3 results — the frozen evaluation

Development folds 2020-2024 (plus W1-only diagnostics 2017-2019), 468 evaluation cells, seed 20260819, 1000 bootstrap replicates. Season **2025 is sealed and was not evaluated**.

Macro aggregates over season x position x scoring, window `W1_all_history`:

| Model | MAE | RMSE | Spearman | Kendall | Top-K | Pinball | P10-P90 cov | P10-P90 width | Raw crossing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B0 | 25.60 | 44.06 | 0.659 | 0.524 | 0.535 | 9.98 | 0.793 | 83.1 | 0.000 |
| B1 | 26.98 | 42.21 | 0.711 | 0.550 | 0.593 | 9.74 | 0.798 | 80.4 | 0.000 |
| **Q1** | **22.07** | **41.03** | **0.726** | **0.570** | 0.544 | **8.13** | 0.771 | 62.7 | 0.387 |

Paired deltas against B0 under W1: MAE **-3.53** (95% CI -3.87 to -3.18), mean pinball **-1.85** (-1.98 to -1.72), Spearman **+0.066** (+0.058 to +0.075). Q1 passes the frozen gate under **both** windows; B1 fails under both, losing to B0 on MAE at every position.

Per position under W1 (B0 -> Q1): QB 39.50 -> 34.50 MAE, RB 27.38 -> 23.10, TE 14.80 -> 13.00, WR 20.73 -> 17.68; Spearman 0.642 -> 0.670, 0.641 -> 0.742, 0.665 -> 0.742, 0.689 -> 0.748. No position triggers the collapse rule. Per scoring preset the ordering is identical (PPR is the hardest: Q1 MAE 24.40 against STD's 19.78, which is scale, not skill).

Training window (ADR-028): W1 beats W2 on the common folds with Q1 by MAE **-0.286** (-0.474 to -0.107) and pinball **-0.083** (-0.134 to -0.037), Spearman indistinguishable. Per fold the MAE advantage is -0.911 (2020), -0.023 (2021), -0.024 (2022), -0.158 (2023), -0.315 (2024) - concentrated in the fold where W2 has only three training seasons, which is the honest reading of *why* W1 wins.

Selected for Phase 4 (ADR-029): **Q1**, window **W1**, feature set `intrinsic_core_v1` (`7203befaa5be25a2`), 78 inputs.

## Phase-4 results — the frozen production system

Development folds 2020-2024, seed 20260819, 1000 bootstrap replicates. Every decision below was made by a rule written into `ffdraft.modeling.rules` **before** the run that decided it, and the whole set was committed at `2f0e725` before 2025 was opened.

| Decision | Rule | Outcome |
|---|---|---|
| calibration | `phase4_calibration_v1` | monotone (PAV) projection only; the fitted conformal layer was measured and refused |
| target scale | `phase4_horizon_v1` | season total; horizon normalization refused on both declared routes |
| architecture | `phase4_candidate_v1` | **CB**, availability x performance hurdle |
| draw count | `phase4_convergence_v1` | 10,000 — **by the fallback clause; no count passed** |
| fair rank | `phase4_ranking_v1` | median simulated VORP; expected VORP refused |
| tier penalty | `phase4_tier_v1` | 1.0, the only admissible penalty in the grid |
| tier stability | `phase4_tier_stability_v1` | **FAIL** on boundary agreement, after escalating from PELT to dp_quantile |
| final holdout | `phase4_final_holdout_v1` | **PASS** |

**Development macro aggregates (CB vs the A0 direct-quantile candidate):** MAE 21.91 vs 22.11, pinball 8.080 vs 8.142, Spearman 0.750, top-K 0.577, P10-P90 coverage 0.827, raw crossing rate **0.000** (against Q1's 0.387). Paired deltas: pinball -0.0614 [-0.1002, -0.0236], MAE -0.205 [-0.332, -0.073], Spearman +0.0298, top-K +0.0326.

**Final holdout, 2025, run once (ADR-036):** CB MAE 20.19 vs B0 23.93; pinball 7.197 vs 9.331; Spearman 0.780 vs 0.679; P10-P90 coverage 0.845 against nominal 0.80; width 56.9 vs 80.7. Paired: MAE **-3.738** [-4.364, -3.102], pinball **-2.134** [-2.377, -1.874], Spearman **+0.1015**. CB improves MAE and pinball on **all eleven** predeclared slices; rookies go 34.29 -> 29.83 MAE with coverage 0.675 -> 0.747.

**The two failures, in the units that matter.**

- *Convergence.* Ranking tolerances pass comfortably (fair-rank Spearman 0.99993 between seeds, top-50 overlap 0.96+); value tolerances miss by 10-20% (mean |Δ expected VORP| 0.29-0.31 against 0.25); the tier clause misses badly (ARI 0.50-0.75 against 0.90). More draws would close the value gap; they would not close the tier gap, because a boundary is a discrete cut on a nearly continuous curve.
- *Tier stability.* Boundary agreement 0.239 against 0.500. Everything else passes: ARI 0.865, singleton rate 0.040, tier-count CV 0.045, monotonic pairs 0.845, cross-preset ARI 0.529. Across 1,200 replicates the segmentation used 283 of 299 cut sites and only 4 survived in a majority (ranks 267, 99, 16, 68). The median promoted boundary sits on a 0.55-point P50 cliff against an 80-130 point interval, and P(player below outscores player above) is 0.497.

**The 2026 board looks right.** PPR/redraft-12 top eight: Bijan Robinson, Amon-Ra St. Brown, Ja'Marr Chase, Jahmyr Gibbs, De'Von Achane, Puka Nacua, Jaxon Smith-Njigba, CeeDee Lamb. Top 12 is 6 RB and 6 WR; the first QB is 15th (Josh Allen) and the first TE 19th (Trey McBride), which is the correct shape for a 1-QB league where those positions' VORP is compressed. Tier sizes 8/14/25/33/29/42/45/69/35. 34 rookies make the 300-deep board, the best at rank 72. Zero quantile-monotonicity violations, zero non-finite values.

## Phase-5 results — market history, cohorts and the arbitrage baseline

Every rule was frozen at `455f08b` before it had been run against live data.

**The store.** Two real 2026 snapshots on the `market-data` branch:

| snapshot | commit | contents |
|---|---|---|
| `2026-08-20T14-11-48Z` | `36303e6` | 13 cohorts, 3,293 normalized rows, 2,606-row player directory |
| `2026-08-20T14-38-44Z` | `57ee0c1` | 16 cohorts, 4,110 normalized rows |
| `status/sleeper/2026/2026-08-20T14-12-17Z` | `36303e6` | 12,240 normalized status rows |

`validate-market-history` re-hashes all 35 files clean. Roughly 590 KB per study capture; a production capture (three cohorts) is far smaller.

**The cohort measurement** (`docs/market-cohorts/2026-08-20/`, reproducible offline from the retained snapshot). Aggregate volume has barely moved since Phase 0: 426 drafts against 410. Exact scoring × league-size intersections are still thin or empty, so ADR-012 stands. Two things the measurement found that Phase 0 could not:

- **`IS_MOCK=0` is inert** — 426 drafts, byte-identical to unfiltered. No mocks in the aggregate.
- **`IS_KEEPER=N` returns 125 drafts, and the other 301 are dynasty rookie drafts.** 2026 rookies price three to five times earlier in the aggregate than in the keeper-free cohort while established veterans do not move at all. Ty Simpson 35.6 → 162.3; Emmett Johnson 50.4 → 193.1; Bijan Robinson 2.5 → 2.6. In a dynasty rookie draft only rookies are selectable, so a rookie's `averagePick` there is a pick number in a rookie-only draft.

That produced ADR-045 and `phase5_cohort_v2`: a redraft board may only be priced by a keeper-free cohort. **No bound moved.** Every keeper-free cohort then fails `min_total_drafts` (125 and 115 against 300), so the rule falls through to its documented last resort and flags the result.

**Identity coverage depends on the population counted**: ~87% over the whole priced payload, **98.2–98.5%** over the QB/RB/WR/TE rows the board is made of. MFL also prices kickers, team defences and IDP. The rule counts the core positions its clauses are written about (ADR-039 clarification).

**Per-player sample is the statistic that matters.** Medians over the priced top-150: unfiltered 141, `IS_PPR=1` 129, `IS_KEEPER=N` **105**, `FCOUNT=12` 62, `FCOUNT=14` 7. That `no-keeper` scores 105 on the direct measure while failing a cohort-level bar of 300 is the open question ADR-045 records and deliberately does not answer.

**The 2026 arbitrage board.** 2,124 rows across nine preset blocks, `a0_rank_gap_v1`, built from snapshot `2026-08-20T14-38-44Z`. Confidence: 2,124 `low`, all for the same recorded reason. Trend: null on every row — the store holds two snapshots against a requirement of three observation days spanning three days. 42 top-150 board players carry no price and are excluded rather than filled in.

PPR/redraft-12, the biggest signals, and why they are believable:

| | player | fair rank | ADP | gap | score |
|---|---|---:|---:|---:|---:|
| bargain | Amon-Ra St. Brown | 2 | 10.5 | +8.5 | 99.8 |
| bargain | De'Von Achane | 4 | 18.5 | +14.5 | 99.0 |
| premium | Joe Burrow | 234 | 28.1 | −205.9 | 0.2 |
| premium | Jayden Daniels | 267 | 34.5 | −232.5 | 0.6 |
| premium | Christian McCaffrey | 43 | 12.9 | −30.1 | 1.9 |

The quarterbacks are the known 1-QB-league VORP compression from Phase 4, not a defect: the model ranks them where their league-relative value sits and the market takes them where positional scarcity feels. McCaffrey is `Questionable/Undisclosed` in the status artifact — which is exactly the join Phase 6 exists to render.

**Player status.** 315 rows for the published board, 309 matched through `sleeper_id`, one failed the `gsis_id` cross-check closed. 61 players carry an `injury_status`, 13 carry `injury_notes`. `injury_start_date`, `practice_participation` and `practice_description` are published by Sleeper as keys with null values across the whole preseason payload; they are normalized anyway because Sleeper declares them and they populate in season.

## Phase-6 results — the draft sheet

Built against the real 2026 build, in ADR-008's order: tables first, because a table is the truth surface a chart is checked against.

**What shipped.** One page, three tabs, state in the URL.

| Surface | What it does |
|---|---|
| Tier board | Tier groups as soft bands over a **median simulated VORP** axis, P25-P75 interval per player, position-coloured marks with position rank, one tab stop with arrow-key movement. Defaults to the top 100; a shareable control shows the whole board. |
| Tier table | TanStack v8, default `fair_rank` ASC, sticky header, 11 columns, ~38px rows. The canonical accessible equivalent of the board. |
| Draft rail | Paired anchors per player — filled diamond for fair rank, open circle for MFL ADP — with a signed sentence per row (`+14.5 picks later`). Bargains / Premiums / All, top 30. |
| Arbitrage table | Default `arbitrage_score` DESC. **No** surplus columns: V1 has no learned model and will not grow a header for one. |
| Player detail | One `<dialog>` reachable from all four surfaces: intrinsic, market and current-status sections, with the annotation-only disclosure standing in the status section. |
| Data | Definitions, the build read from metadata, a source freshness table, market provenance, ten current limitations and source attribution. No metric is hardcoded; the model cards are linked. |
| Export | `Download full CSV` links the artifact the build wrote; `Export filtered CSV` writes exactly the visible rows in visible order, named `ffdraft-<board>-<scoring>-<teams>-<build date>.csv`. |

**Verified against the real artifacts** (`npm run verify:board`, 0 disagreements): 40 tier rows, 25 chart-mark labels, 30 arbitrage rows and 56 injury badges match `tiers.json`, `arbitrage.json` and `player_status.json` exactly. The 2026 PPR/redraft-12 board renders 300 tier rows, 238 priced arbitrage rows and the expected quarterback premiums (Joe Burrow −207.9, Jayden Daniels −230.5, Christian McCaffrey −31.1 picks).

**Two contract corrections the frontend surfaced.**

- `build_metadata.market.assignments[]` now carries `failed_clauses` — the frozen rule's own words, e.g. `total_drafts 125 < 300`. Without it the UI would have to hardcode today's measurement to explain a low-confidence board (ADR-047). The market block was already `additionalProperties: true`, so no version moved; the schema now declares the field.
- `expected_games` is **optional** in `player_projection.schema.json` and the production current build omits it while the fixture pipeline emits it. `web/src/data/contracts.ts` claimed it was always present; it is now optional there too.

**Visual QA found nine real defects**, all fixed and written up in `docs/visual-qa/2026-08-21/REVIEW.md`. The two worth remembering: the Tier Board was scaled to P10-P90 while drawing P25-P75, which parked every median in the middle third of the plot; and the arbitrage page scrolled sideways by ~700px on a phone because `.table-scroll` was not a containing block, so the absolutely positioned screen-reader-only spans inside its cells escaped the scroller and dragged the document's scroll width out to the table's width — an accessibility affordance silently breaking the mobile layout.

**Dependencies added:** TanStack Table v8, `d3-scale`, `d3-array`, `@playwright/test`, `@testing-library/user-event` (ADR-048). No router, no UI kit, no charting framework, no CSS framework.

## Phase-7 results — deployment, and the storage change it forced

**The topology, which is the durable part.**

```text
jeisey/jeisey-tiers                PUBLIC     code, schemas, the production model, the frontend
  main                                        -> GitHub Pages at /jeisey-tiers/

jeisey/jeisey-tiers-market-data    PRIVATE    the append-only capture store
  market-data                                 immutable MFL + Sleeper captures
```

**The migration.** Byte-faithful and verified before anything irreversible happened: 40/40 files compare equal, both trees hash to `1e60a55283e69c763a9dbc0bbb5fe4eb2e10cd476716fa2fbd5653c4822434f2`, and `validate-market-history` passes on the migrated checkout. Zero objects from the old branch were reachable from `main` — it shared no history with it — which is why deleting the branch while still private left nothing recoverable in a public repository.

**The credential.** `MARKET_DATA_REPO_TOKEN`, a fine-grained token scoped to the data repository alone. It reaches `actions/checkout` through `token:` and never a shell; read-only jobs use `persist-credentials: false`; `ci.yml` never references it. The address is in `config/source-registry.yaml` and nowhere else.

**What ran on GitHub-hosted runners, and what it proved.**

| run | outcome |
|---|---|
| `market-capture` [32590470088](https://github.com/jeisey/jeisey-tiers/actions/runs/32590470088) | first capture into the private repository |
| `ci` [32590972677](https://github.com/jeisey/jeisey-tiers/actions/runs/32590972677) | three jobs green on a clean checkout |
| `daily-refresh` [32591545618](https://github.com/jeisey/jeisey-tiers/actions/runs/32591545618) | **found a real Phase-5 defect** — see below |
| `daily-refresh` [32594084631](https://github.com/jeisey/jeisey-tiers/actions/runs/32594084631) | capture + build green end to end; deploy blocked at the visibility gate |
| `daily-refresh` [32594602638](https://github.com/jeisey/jeisey-tiers/actions/runs/32594602638) | forced-failure proof: real gate rejected it, deploy skipped |
| `retrain` [32594603959](https://github.com/jeisey/jeisey-tiers/actions/runs/32594603959) | declined in 23 seconds, candidate job skipped |

**The 2026 production build, from the runner's own summary** (build `2026-intrinsic-cb-hurdle-v1-20260822T193501Z`, snapshot `2026-08-22T19-34-24Z`): 2,700 tier rows, 3,510 projections, 2,021 arbitrage rows, 315 player-status rows with 309 matched through Sleeper. Nine preset blocks — `redraft-14` joined the supported set. Quality gate **pass**, 0 critical, 3 warnings (the tier-stability warning, Sleeper `gsis_id` conflicts failing closed, unpriced top-150 players excluded). Cohort `no-mock-no-keeper` for every preset: **143 drafts**, up from Phase 5's 125, still `low` confidence on `total_drafts 143 < 300`, median per-player sample 93. Trend still null — ADR-042 wants three observation days spanning three days. `verify:board` at the project base path: 40 tier rows, 25 chart marks, 30 arbitrage rows, 63 injury badges, **0 disagreements**.

**Running the production path for the first time found a defect nothing else could have.** `PRODUCTION_COHORT_IDS` was frozen under `phase5_cohort_v1` as `("unfiltered", "ppr", "std")`; ADR-045 later made keeper-free a *qualifying* condition; so a daily capture retained nothing the frozen rule could legally select and `select_cohorts` refused to price a board. Every board Phase 5 built came from a `study` capture, which retains all sixteen candidates — so the production path had never actually been run. The rule was right; the capture was wrong. Fixed by retaining what the rule needs (ADR-045 amendment, 2026-08-22), with two tests that price every launch preset from `PRODUCTION_COHORT_IDS` alone.

**The workflows.**

| workflow | trigger | may do |
|---|---|---|
| `ci.yml` | PR, push to `main`, dispatch | fixtures only — no vendor, no store, no `pages:` scope |
| `daily-refresh.yml` | 07:17 America/New_York, dispatch | capture → build → deploy |
| `retrain.yml` | Sunday 06:43 America/New_York, dispatch | an evidence gate, and at most a candidate report |
| `market-capture.yml` | dispatch, or a request-file bump | an out-of-band capture |

Exactly one job in the repository holds a `pages:` scope: `daily-refresh`'s `deploy`, which also holds `id-token: write` and the `github-pages` environment. Everything else is `contents: read`, including both capture jobs — they write to another repository through a token scoped to it, so they need no write scope here at all.

**The public-release audit.** 517 paths and 56 commits scanned. No `.env`, no key material, no raw payload, no `data/historical/`, no `web/public/data/`, no identifying filesystem path. One credential-*shaped* match: the old workflow's `https://x-access-token:${GH_TOKEN}@github.com/...`, a shell variable reference expanded at runtime, and that construction is now gone. Full record in `docs/PHASE7_DEPLOYMENT.md`.

**The retrain gate, and why it says no.** `intrinsic-cb-hurdle-v1` trained through 2025; 2025 is the spent holdout; 2026 unplayed. `scripts/retrain_gate.py` asks whether a season after the last training season has a **complete fantasy horizon** upstream. 404 is "no", a short weekly file is "no", and it exits 0 either way. Every weekly run this preseason stops there in about two minutes, which is the gate being exercised rather than asserted.

## Phase-8 results — the redesign, and what the audit found

**Two tracks, and the second is the one that produced findings.**

### The frontend

| surface | before | after |
|---|---|---|
| Tier board | one SVG chart row per player; ~1,800px for the top 100 | HUD rows with the same P25-P75 bar on a shared scale, tiers collapsible; **1,405px** default, **~230px** with every tier closed, 7,670px fully expanded |
| Draft rail | a 1-to-300 pick axis, paired diamond/circle anchors | the signed gap on a symmetric scale sized to the rows shown, with numeric anchors beside it |
| Player card | three sections each ending in a paragraph of methodology | a HUD card of labelled readouts, a status strip of fields, one `<details>`, one link to Data — and a sheet at 390px |
| SVG elements on the two chart views | ~700 | **0** |
| Frontend production dependencies | React, ReactDOM, TanStack Table, d3-scale, d3-array | React, ReactDOM, TanStack Table |

**Nothing a number means changed.** No projection, feature, fair rank, VORP, tier membership, ADP, arbitrage score, confidence calculation, trend calculation, cohort selection or status meaning moved. `npm run verify:board` compares the rendered board against the artifact bytes on every production build and is the check that would fail if one had.

### The audit

- **Production, seven runs:** `docs/PHASE8_OPERATIONS_AUDIT.md`. Zero critical, three warnings, flat and identical for the whole window. Tier rows exactly constant; projection and arbitrage row counts drifting down for two unrelated and explainable reasons.
- **Model artifact:** 120 boosters re-hashed against `metadata.json`, **0 mismatches**; feature set and `feature_set_hash` identical to the code's own; the repository's forbidden-feature rule passes; no serialized object anywhere. Model card and tier-method card regenerated and deep-diffed against the committed ones: **0 differences** outside `generated_at_utc`, `git_sha` and one block whose input is gitignored.
- **Convergence:** ADR-057. Ranking is converged at 10,000 draws and value is not; the residual is 19-29% over tolerance on expected and median VORP across three of four scenarios. The production draw count did not move and cannot move on this rule.
- **Security and dependencies:** `docs/PHASE8_SECURITY_REVIEW.md`. `pip-audit` and `npm audit` both clean. Every credential property is now a test.
- **Accessibility:** axe at WCAG 2.2 AA over eight surfaces plus the open dialog, clean, plus eight keyboard and semantic checks a scanner cannot make. **Four real defects found and fixed**, all introduced by the redesign.
- **Browsers:** Chromium, Firefox and WebKit green on a runner, at the phase's final code state ([33426138022](https://github.com/jeisey/jeisey-tiers/actions/runs/33426138022) on `aa3d6c3`; first measured in [33407642729](https://github.com/jeisey/jeisey-tiers/actions/runs/33407642729)).
- **Full gate, three ways:** locally, on a fresh clone of the pushed branch with no vendor egress, and on runners. Every step exit 0 in all three — `ruff`, `ruff format`, `mypy` (111 files), `pytest` (1,055 passed, 4 deselected), `config-check`, `audit-convergence`, the fixture pipeline, `validate-artifacts`, `npm lint`/`typecheck`/`test` (226) `/build`, and Playwright (61 across `chromium`, `mobile`, `a11y`). CI additionally confirmed the committed golden artifacts are current.
- **Failure drills:** nineteen, offline, in `tests/integration/test_failure_drills.py`.
- **Source freshness and schema drift:** re-probed on a runner fourteen days after the Phase-0 baseline ([33412957744](https://github.com/jeisey/jeisey-tiers/actions/runs/33412957744)), evidence at `docs/source-probes/2026-08-31/`, refreshed fixtures committed at `3ed5b37`. Same status counts as the baseline (78 ok, 1 `http_error`, 1 `loader_error`). Twelve schemas moved: **no column added, no column removed, one dtype change** (`nflverse_ff_playerids.pff_id`, unused here). Read column by column in `docs/PHASE8_OPERATIONS_AUDIT.md` section 3.4.

### The two findings that mattered

1. **The verification layer had frozen the launch condition.** Every market-sensitive test — vitest, Playwright, mobile — was written against a uniformly `low` board with a null trend and an insufficient cohort. Production reached the opposite state a week before this phase started and nothing in the repository rendered it. Fixed with a second fixture condition; both are exercised and neither is "the normal one".
2. **Three pieces of UI copy asserted a condition the build computes.** All three now read from `build_metadata`.
3. **The accessibility scan added this phase could pass against a page that failed to load.** A clean-clone reproduction reused a stale static server holding a build with no `data/`; forty-seven board and mobile tests failed on it and **all eight axe scans passed**, because axe finds nothing wrong with the refusal screen. Each surface is now paired with a selector only that surface renders. Verified against the failure that produced it: with `data/` removed the unguarded scan passes and the guarded one fails.

## Phase-9A results — the design source, implemented

**The one Phase-8 item that was blocked is closed.** The owner downloaded `Player Card HUD.dc.html` and `support.js` from his Claude Design project by hand and supplied them to the session. No MCP was needed and none was used; `/design-login` was never run. Neither file is committed — they are a design handoff, and `docs/DESIGN_SOURCE_MAP.md` plus `docs/visual-qa/2026-08-31-design/REVIEW.md` are the durable record of what they said.

**What the source turned out to be.** Five artboards: a whole-application "command board" (2a), an alternative tier stack (2b), and three player cards (1a tactical dossier, 1b segmented scope, 1c recon sweep). Its Arbitrage view is an explicit placeholder reading "NOT PART OF THIS PASS", so the Draft Rail has no design source and keeps its Phase-8 encoding in the new vocabulary.

**How much the Phase-8 inference got right, and what it missed.** The *language* was mostly right — HUD panels, micro-label over readout, density, status treatment. What a written brief could not supply, and what changed most: the type (Exo 2 + JetBrains Mono against a system stack), the hairline construction (a 1px grid `gap` over a tinted container, not borders), zero border-radius with *cut* corners, and a third card variant.

| surface | verdict |
|---|---|
| shell, controls, nav | KEEP structure, ADAPT skin — the source's header is the same five elements in the same order, including a build-notes chip that already matched `mastheadStatus` |
| Tier Board structure | KEEP — collapse, shared scale, band-not-line, exact ordering all survive |
| Tier Board presentation | REPLACE — tier gutter as the collapse control, axis built as a lane, per-row gridlines at the axis's own step, glowing square median |
| Tier Board on mobile | REPLACE — artboard 2b, the tier stack, which the source's own caption prescribes for a phone |
| both tables | ADAPT — semantic `<table>` kept; the source's two micro-glyphs added as cell backgrounds |
| Draft Rail | ADAPT — no artboard; Phase-8 semantics kept, vocabulary applied |
| player detail | REPLACE — three real variants by viewport, one DOM |
| Data, methodology placement | KEEP — ADR-058 holds, and the source agrees with it |

**Six defects the review found, none of which a test was failing on.** Two alignment bugs where the tier band and the axis were not on the rows' own track — one an off-by-one in grid columns, one `grid-area: span`, where `span` is a reserved grid keyword so the declaration was dropped silently. A card that overflowed its own frame because an implicit `auto` grid row is sized by its content. A tinted readout at 4.36:1 because the tint composited against the grid's wash rather than the tile. A scroll container that could not be focused. A 102px horizontal overflow at 320px from the rail's scale strip. All fixed; the alignment invariant is now measured by a test at three viewports.

**Performance: DOM at parity, one interaction up 1.46×.** Measured as an interleaved A/B against the Phase-8 build on one machine, because this sandbox's run-to-run noise reaches 9× and a first attempt at motif attribution produced impossible results. Default view 6,969 → 7,003 nodes, 0 SVG either way; board 20% taller. Six of eight interactions at parity or better; `expand all tiers` 511 → 744ms and the arbitrage view's first render 486 → 627ms. An earlier draft of the table glyphs cost 1,200 extra nodes and was rewritten to cost none.

## Phase-9B results — the release, and the checks it turned out to need

**Three owner-requested changes, one record correction, and a verification gap the checklist exposed.**

### What shipped

| change | what it is |
|---|---|
| masthead | the owner's `web/src/assets/jt_logo.png`, imported through Vite so the URL carries the build's base. Sized by `height` with `width: auto` — 48px desktop, 42 tablet, 38 phone — so the ratio comes from the file. The image is the document's `<h1>`, `alt="Jeisey Tiers"`. |
| removed | the Phase-9A wordmark, mono sub-label and command glyph, in the shell **and** in the refusal screen, which carried its own copy of the header. |
| favicon | `favicon.ico` (16/32/48), `favicon.png`, `apple-touch-icon.png`, generated by `scripts/make_favicon.py` from the logo's football and a palette sampled from the logo itself. Linked through Vite's base token. |
| title | `Jeisey Tiers — Fantasy Draft Intelligence`. |
| export labels | `.button` gains `inline-flex` with both axes centred. |
| ADRs | 053, 054 and 056 closed; no `Proposed` status remains in `docs/DECISIONS.md`. |

### The CSV defect, in the units that matter

`.button` dresses a `<button>` and the `Download full CSV` `<a>`, and without a `display` of its own the two laid their label out differently. A native button centres its content; a blockified anchor puts its single line box at the **top** of the 40px frame. Measured in Chromium at 1440px before the change, the anchor's label centre sat **14.5px above** its frame centre and the button's 0.78px. Both now measure 0.78px, which is the trailing letter-space every tracked control in the app carries and is deliberately not compensated for.

### The release build

Run [33526105451](https://github.com/jeisey/jeisey-tiers/actions/runs/33526105451), dispatched from `main` at `5511370`, **success** end to end: capture → build → deploy → report.

**It ran with `skip_capture: true`, and that was a source-policy decision rather than a shortcut.** 2026-09-01 had already spent two MyFantasyLeague player-database requests — a dispatched refresh and the scheduled one — and ADR-017 asks for at most one a day. The input skips only the two vendor calls; the store checkout, its re-hash, `build-current`, cohort selection, `build-arbitrage`, `validate-artifacts`, the base-path frontend build, `verify:board` against the real artifacts, the Pages-artifact boundary assertion and the deploy all ran in full on the release code. The store commit is therefore unchanged (`store_appended: false`) and the board is priced by the snapshot retained at 11:25:40Z the same morning.

| | |
|---|---|
| Build id | `2026-intrinsic-cb-hurdle-v1-20260901T153049Z` |
| Generated | `2026-09-01T15:30:49Z` |
| Season | 2026 |
| Model / methodology | `intrinsic-cb-hurdle-v1` / `phase4_intrinsic_v1` |
| Arbitrage | `baseline (a0_rank_gap_v1)` |
| Presets | `redraft-10`, `redraft-12`, `redraft-14` × STD/HALF/PPR |
| Market snapshot | `2026-09-01T11-25-40Z`, source `myfantasyleague_adp` |
| Cohort rule | `phase5_cohort_v2` — `ppr-no-keeper` for PPR, `no-keeper` for STD and HALF |
| Cohort sufficiency | **all nine presets `sufficient: yes`, no failed clause**, every match `approximate` |
| Trend | available |
| Store commit | `b0afbb8888a3871fd0d7ce5f8ecb96b627505656` (unchanged) |

**Artifact counts:** 2,700 tier rows, 3,291 projections, 1,945 arbitrage rows, 319 player-status rows with 318 matched through Sleeper.

**Market confidence:** 45 `low` against 1,900 `medium`, median per-player sample **522 drafts**. Retained cohort volume: `no-keeper` 792 drafts, `no-mock-no-keeper` 789, `ppr-no-keeper` 594, `unfiltered` 1,503.

**Quality gate: PASS — 0 critical, 3 warnings**, and all three are the standing published limitations rather than anything new: tiers published having failed their stability gate (ADR-035), Sleeper `gsis_id` conflicts failing closed, and unpriced top-150 board players excluded rather than filled in.

### The verification gap, which is the more useful half

The checklist asked for things the repository could not check. `verify:board` compared the rendered page with the artifact bytes cell by cell — for **one** block out of nine. CSV coverage was a Playwright test asserting a download fires, which is a clicked button rather than a verified file. And nothing at all looked at the site *after* `actions/deploy-pages` ran, which is exactly the class of failure the favicon introduces: the icons are the one asset referenced from `index.html` rather than from the module graph, so a root-relative href works in development and 404s only once deployed.

Three verifiers close it, each usable against a local build or a deployed `--url`:

- **`verify:presets`** — all nine blocks, in the artifacts (rows present, fair ranks unique *and* a complete 1..N run, tiers zero-based and contiguous in fair-rank order, every arbitrage row naming a player its block ranks) and in the browser (board and both tables populate, the rank-1 name on screen is the artifact's rank-1 name *for that block*, the controls report the requested state, no console error, no request leaving the origin). `--review` adds a measured pass over representative blocks at 1440 and 390, printing the rendered top ten beside the artifact's, the masthead's boxes and both CSV labels' centring, with screenshots taken from the same navigation.
- **`verify:csv`** — all four exports downloaded and parsed. Full exports byte-identical to the artifact; filtered exports proved to hold exactly the visible rows in visible order under four simultaneous filters, from both directions.
- **`verify:live`** + `live-smoke.yml` — a *deployment* check rather than a build check: every script, stylesheet and icon href under the deployed base path answering 200, the vendored fonts, the logo's decoded `naturalWidth`, all five JSON artifacts and four CSVs, the three views, a player card, a shared link across a reload, a phone reflow, and no request leaving the origin. It downloads what the site serves, so the three checks above then compare the page against the bytes that page was actually served.

### What the deployed site was checked against, before the tag existed

`live-smoke` [33526715705](https://github.com/jeisey/jeisey-tiers/actions/runs/33526715705), against `https://jeisey.github.io/jeisey-tiers` — **all green**. Every artifact it compared with was downloaded from the site itself, so the comparison is against the bytes that page was served rather than a local rebuild.

All nine blocks, from `verify:presets`:

| block | tiers | rows | projections | arbitrage | rendered | rank 1 |
|---|---:|---:|---:|---:|---:|---|
| STD/10 | 10 | 300 | 1097 | 212 | 212 | Bijan Robinson |
| STD/12 | 11 | 300 | 1097 | 213 | 213 | Bijan Robinson |
| STD/14 | 10 | 300 | 1097 | 214 | 214 | Bijan Robinson |
| HALF/10 | 8 | 300 | 1097 | 215 | 215 | Bijan Robinson |
| HALF/12 | 9 | 300 | 1097 | 216 | 216 | Bijan Robinson |
| HALF/14 | 9 | 300 | 1097 | 217 | 217 | Bijan Robinson |
| PPR/10 | 11 | 300 | 1097 | 219 | 219 | Bijan Robinson |
| PPR/12 | 10 | 300 | 1097 | 219 | 219 | Bijan Robinson |
| PPR/14 | 10 | 300 | 1097 | 220 | 220 | Bijan Robinson |

Plus **42/42** representative-review checks over PPR/12, HALF/10 and STD/14 at 1440px and 390px; **32/32** CSV checks across both boards; and `verify:board` cell-by-cell against the served bytes. On the live 300-row board both export labels measure `dx 0, dy −0.78` in a 40px frame, so the centring holds at production row counts rather than only on an 18-player fixture.

**Nothing a number means changed.** No model, artifact, projection, feature, fair rank, VORP, tier membership, cohort selection, ADP, market confidence, trend or arbitrage value moved. No source was added, `config/source-registry.yaml` is untouched, MFL remains the sole V1 price source and FantasyPros stays `benchmark_only`.

## Phase-9B facts a later phase should not re-derive

- **A `<button>` centres its content and a blockified `<a>` does not.** `height` on an inline anchor does nothing, and once it becomes a flex item the height applies but the single line box still sits at the top. Any class dressing both elements needs its own `display` and alignment, or the two will disagree by half the control's height. This is a layout bug that no assertion on the label *string* can see.
- **The icons are the only assets referenced from `index.html` rather than from the module graph.** Vite rewrites the module graph's URLs for `base`; it does not rewrite a hand-written `href`. Use the base token, and check it in the built output — a root-relative icon href is invisible locally and 404s only on Pages.
- **The logo's file has transparent margins**: 434x145 with ink at 422x103. A height set here paints a mark about 71% of it, so "48px" is a ~34px wordmark. Size by `height` with `width: auto` and let the ratio come from the file; a `width`/`height` pair written by hand is a second source of truth that a re-export can falsify.
- **`scripts/make_favicon.py` uses `p > 0.5` in `(u/A)^2 + (|v|/B)^(1/p) = 1`.** Below 0.5 the shape is *blunter* than an ellipse, not pointier — the first draft got this backwards and drew an egg. At `p = 0.5` it is exactly an ellipse.
- **A favicon must be legible on a white tab bar and a near-black one.** The logo's own football is dark navy with chrome edges, which disappears on a dark tab, so the generated icon's sweep bottoms out at a mid blue instead. Check both grounds before believing an icon works.
- **A screenshot is not evidence a sandbox can use.** This environment cannot reach the deployed site and cannot download a workflow artifact (403 on `actions/artifacts/.../zip`), so a runner's screenshots are for the owner. What a session can check is a **job log**, which is why the representative review prints measurements. `get_job_logs` reads a daily refresh's whole summary — build id, counts, cohorts, confidence distribution, warnings — so release metadata never needs to be guessed.
- **A verifier's own bugs look exactly like product findings.** Four were found by running them: projections carry no `league_preset_id` (a points forecast varies by scoring, not league size), the tier record's name field is `display_name`, the search parameter is `search` rather than `q`, and `matchesSearch` matches name, team **or** an exact position. Each one reported a correct build as broken. Run a new checker against a build you already believe in before trusting the first thing it says.
- **The name cell is not the name.** It contains the injury badge and that badge's screen-reader sentence, so `td.textContent` yields `Chris JohnsonQ · HamstringCurrent status: …`. Read `.player-name`. Phase 7 made this same correction to `verify-real-build.mjs`; it had to be made again.
- **A tag cannot be pushed from this sandbox.** The git proxy answers **403 to any
  `refs/tags/*` push** while accepting branch pushes — confirmed on both an annotated and a
  lightweight tag — and `api.github.com` is unreachable, and the GitHub MCP server has no ref-
  or release-creation tool. `.github/workflows/release.yml` is the way through: dispatch-only,
  `contents: write` on its one job and nothing else, and it takes the commit as an **input**
  because a release tag must point at the code that produced the deployed build, which is not
  `HEAD` — the workflow itself lands on `main` after the commit it tags. That input is safe
  only because of the guard beside it: the SHA must be reachable from `main`. Do not re-derive
  this; dispatch the workflow.
- **A post-deploy check must not be scheduled.** `live-smoke.yml` gates nothing and deploys nothing; giving it a schedule would make an observation look like a gate, and `tests/unit/test_workflows.py` fails if one is added. The gate that protects production is still `daily-refresh`'s job graph, where "a gate failed" and "the previous site is still serving" are the same event.
- **The release refresh used `skip_capture: true`, and that was a source-policy decision rather than a shortcut.** MFL asks for at most one player-database request per day (ADR-017) and 2026-09-01 had already spent two. `skip_capture` skips only the two vendor calls: the store is still checked out and re-hashed, and the build, cohort selection, arbitrage, validation, `verify:board` and deploy all run in full on the new code SHA. That is the input's documented purpose — "re-run a deploy after a code fix".

## Phase-8 facts a later phase should not re-derive

- **A tier band, a player's interval bar and the axis are one CSS grid, not three similar ones.** `--board-cols`, `--board-gap` and `--board-pad` on `.tier-board` drive all three, and every breakpoint redefines only those. This is load-bearing: "adjacent tier bands overlap" is a claim about the measurement, and it is only true of the picture if the tracks are the same pixels. The first draft had them 45px apart.
- **Zero-based tier ordinals.** `schemas/tier_record.schema.json` says `minimum: 0` and the first tier really is 0. A URL parser that required a positive integer silently dropped it from every shared link. Take a bound from the contract, never from what looks reasonable.
- **`tiers=none` and an absent `tiers` are different states.** Empty means every tier closed; absent means the board chooses. A resolved default written into the URL on first paint would freeze one build's tier structure into a shared link.
- **A closed tier renders no rows, not hidden ones.** The container stays so `aria-controls` resolves; the `<li>`s do not.
- **axe reads the composited pixel, not the declaration.** A hue that passes in the token table fails on screen once an `opacity` multiplies it. There is no `opacity` on any text in the stylesheet for that reason.
- **The stylesheet contains no transition and no animation at all.** The one that existed was a 120ms slide on the skip link. That makes the reduced-motion assertion a true invariant rather than a check on one media query — keep it that way.
- **`--ink-faint` is a text colour and must clear 4.5:1.** It was 3.15:1 for two phases and only became a problem when the HUD gave it every micro-label.
- **`minmax(30rem, 1fr)` is a grid track wider than a 320px viewport.** Use `minmax(min(30rem, 100%), 1fr)`. WCAG Reflow names 320px and the Data view failed it by 168px.
- **`test.use({ reducedMotion })` did not typecheck against the pinned Playwright; `page.emulateMedia` does**, and reads better in one place anyway.
- **Two fixture market conditions, and neither is normal.** `MARKET_CONDITIONS` in `web/tests/fixtures/artifacts.ts`. A market-sensitive test that runs against only one of them is the defect this phase existed to find.
- **The performance board is synthetic and production-shaped.** `web/tests/e2e/measure-performance.mjs` builds 2,700 tier rows with the real board's tier sizes. The values are nonsense; the dimensions are not, and an 18-player fixture measures nothing.
- **The convergence audit was committed before it was run.** `87db5e5`, then the result. A rule written after its result is not a rule.
- **A green scan is not a scanned page.** axe reports zero violations on an empty document and on the schema-refusal screen. Every surface in `a11y.spec.ts` asserts a selector only that surface renders *before* scanning. The same applies to any check whose pass condition is an absence.
- **`reuseExistingServer` is on locally, so a stray `static-server.mjs` on port 4173 silently serves the wrong tree.** That is what made a clean-clone reproduction fail en masse. Check the port before blaming the clone.
- **`source-probe.yml` with `commit_results: true` rewrites `tests/fixtures/source_schemas/` and commits with `[skip ci]`.** The refresh is strict against a *removed* column — `test_required_columns_exist_in_the_phase0_recorded_schema` then fails — and blind to a silent widening. Read the diff; it is the contract.
- **The registry's spine is whatever its caller passes.** Market: `supplement_roster(roster, players)` per ADR-055. Status: the roster alone, because there "not on a roster" is the answer. The module docstring said "the roster" for both until Phase 8.

## Phase-9A facts a later phase should not re-derive

- **`grid-area: span` is silently invalid.** `span` is a reserved grid keyword, so the declaration is dropped, the base rule's `grid-column` applies instead, and the layout is quietly wrong — two implicit columns appeared and a band shrank to two thirds of its track. Nothing warns. Name a grid area anything else.
- **An implicit `auto` grid row is sized by its content, so `max-height` on the container does nothing.** This is why the player card rendered 1,002px inside a 768px dialog with no scrolling. `grid-template-rows: minmax(0, 1fr)` is what binds a single-child grid to a capped container.
- **The board's axis, the tier band and every player bar are one geometry, and the only safe way to keep them so is to build them the same way.** The axis is a lane — an empty gutter cell plus a body carrying the row grid — rather than a grid that restates `gutter + columns`. Restating it silently dropped the row gap and made the ticks 22px wider than the bars. `board.spec.ts › draws the tier band on exactly the track the player bars use` measures all three at 1440/900/390.
- **A translucent tint on a tile composites against whatever is behind the *grid*, not against the tile.** A `data-kind` background replaces the tile's own, so it landed on the readout grid's cyan wash and the micro-label came out at 4.36:1. Interaction and tint surfaces are pre-composited opaque tokens for exactly this reason; Phase 8's "axe reads the pixel" applies to backgrounds too.
- **The focus indicator is a real `outline`, not a `box-shadow`.** An outline follows the element's shape, survives an ancestor's `overflow`, and is what a check for a visible ring can read — a shadow leaves `outline-width` at zero. Rows inside a scroller use `outline-offset: -2px` so the ring is not clipped by the next row.
- **This sandbox cannot measure frontend performance across sessions.** Three runs of identical code varied by 9.0× on cold load and 6.5× on the arbitrage view. Any comparison has to be an interleaved A/B on one machine — build the other arm in a `git worktree`, symlink `node_modules`, alternate the runs. `measure-performance.mjs --css <file>` exists to attribute cost to one motif, and its first use found the noise rather than an answer.
- **Two spans per micro-glyph is 1,200 nodes on a 300-row board.** A gradient on the `<td>`'s own `background-image` renders identically for none. The cost of that: every rule painting a cell must set `background-color`, because the `background` shorthand resets `background-image` and row hover would erase the glyph.
- **The sheet breakpoint is a real branch, not a media query.** Artboard 1b's tab bar is a different accessibility tree — `role="tablist"`, one visible panel — so `useMediaQuery` reads the same 767px query the stylesheet uses. Move one and move the other. `useSyncExternalStore`, not `useState` + effect: reading during render is what stops the first paint being the wrong variant.
- **`web/dist-*/` was gitignored *and* tracked**, so 34 generated fixture-build files were carried in every commit that ran a build. Untracked in Phase 9A. Nothing referenced them; `playwright.config.ts` builds them in `globalSetup`.
- **The matured market condition is now a served build**, `/scenario/matured/`, not only a test fixture. `verify:board` against it checks 16 rows carrying a real `market_trend` — a path the launch fixture, with zero trends, could never exercise. This is the Phase-8 finding ("no test rendered the new state") applied to the *verification* layer.
- **The vitest player-detail tests time out under concurrent load, and it is not the code.** They render the whole app and open the dialog; on a quiet machine each takes about 0.6s, and with a `pytest` or Playwright run alongside they cross vitest's 5,000ms default and five of them fail together. Every failure reads "Test timed out", never an assertion. Re-run the suite on its own before believing it.
- **The design source is not always right about this product.** It captions its board axis "Vertical position inside a tier carries no meaning"; this board is in fair-rank order and prints the rank, so reproducing that caption would have been a truthfulness defect. Read design copy as a claim to check, not a string to copy.

## Confirmed decisions

- Static GitHub Pages runtime.
- Python modeling/data + React/TypeScript/Vite frontend.
- Intrinsic model cannot use market/expert rank features.
- Arbitrage may use market data; historical intrinsic inputs must be OOF.
- Phase-gated implementation.
- **Arbitrage V1 ships in deterministic baseline mode** — historical ADP is dense but not point-in-time (ADR-010).
- **Current player status comes from nflverse rosters/depth charts plus Sleeper**, never `load_injuries` (ADR-011).
- **Market cohorts are approximate and must be labelled**; cohort mix is re-measured at the start of Phase 5 (ADR-012, amended 2026-08-18).
- **FantasyCalc disabled** (ADR-013). **FantasyPros-derived ECR is `benchmark_only`** — internal comparison allowed, redistribution and DraftValue use forbidden (ADR-014, amended 2026-08-18).
- **Depth charts have two upstream schemas**; pre-2025 seasons have no draft-time depth observation (ADR-015).
- **Repository stays private through Phase 6**; visibility is a required Phase-7 decision (ADR-016).
- **MFL developer client provisioned**; the adapter reads env-variable names and never touches credentials on the unauthenticated ADP path (ADR-017).
- **Historical anchor depth**: point-in-time for 2025+, prior-season role proxy before that, explicit missingness for rookies (ADR-018).
- **Canonical identity**: namespaced ids, two independent market bridges, fail closed on any ambiguity (ADR-019).
- **Public artifacts use the bundled Shape A** with a shared envelope (ADR-020).
- **Draft anchor is 23:59:59 America/New_York on the Tuesday before the earliest Week-1 kickoff**, versioned `draft_anchor_v1_tuesday_eod_pre_week1` (ADR-021). It may not be re-tuned after seeing model performance.
- **The preseason universe is built only from pre-anchor evidence** — previous-season roster, target-season draft class, pre-anchor depth snapshot. Week-1 rosters are refused (ADR-022).
- **The historical dataset is Parquet at three normalized grains, outside version control**, reproducible with a manifest of content hashes (ADR-023).
- **Phase-3 modelling dependencies are LightGBM and NumPy only**; ridge, every metric and the bootstrap are written in-house, SciPy is a test-only cross-check (ADR-024).
- **Season 2025 is the sealed final holdout**, with primary and diagnostic slices predeclared before any comparison (ADR-025).
- **The Phase-3 core feature set is `intrinsic_core_v1`**, 78 of the 85 Phase-2 model inputs; snapshot-era-only columns, era indicators, the horizon index and the calendar index are excluded with recorded evidence (ADR-026).
- **The promotion and window-selection rules were frozen in code before the decisive comparison** (ADR-027).
- **The training window is W1, the full 2014+ expanding history** (ADR-028).
- **Q1, the direct-total LightGBM quantile model, advances to Phase 4** (ADR-029).
- **The Phase-4 decision rules were frozen in code before their results existed** (ADR-030).
- **Quantile monotonicity is an isotonic projection, not a sort**; the fitted calibration layer was measured and not adopted (ADR-031).
- **Horizon normalization was measured and rejected** on both declared routes; no calendar-year feature was added (ADR-032).
- **Candidate B, the availability x performance hurdle, is the production intrinsic model** (ADR-033).
- **Median simulated VORP is the fair rank**; the draw count is the convergence rule's predeclared fallback, and that rule's tier clause is stricter than the tier gate it protects (ADR-034).
- **Tiers come from the dynamic-programming alternative at penalty 1.0, and the stability gate fails** on boundary agreement; they ship with the failure attached (ADR-035).
- **The sealed 2025 holdout was evaluated once, at `2f0e725`, and passed** (ADR-036). It is spent.
- **`intrinsic-cb-hurdle-v1` is the production artifact**, trained through 2025, committed, digest-verified; a 2026 build uses `min(as_of, anchor)` and never loads target-season statistics (ADR-037).
- **Point-in-time captures live on the dedicated long-lived `market-data` branch**, immutable and timestamp-keyed, fail-closed on a differing rewrite (ADR-038).
- **The cohort sufficiency rule and its selection policy were frozen before their measurement** (ADR-039), and the measured population is core positions only.
- **A0 is the arbitrage baseline**: `rank_gap = market_adp - fair_rank`, `regional_value_gap = ln(market_adp / fair_rank)`, score = within-preset midpoint percentile, no reliability multiplier (ADR-040).
- **`confidence` is market-data quality, not a probability**, and dispersion is described rather than scored (ADR-041).
- **Trend is a trailing 7-day negated OLS slope over our own snapshots**, null until three observation days spanning three days exist (ADR-042).
- **Current player status is a separate artifact, keyed once per player, and is annotation only** (ADR-043).
- **Richer historical injury features are a 2027 refresh candidate**; the 2025 holdout is spent, so there is nothing to promote them against (ADR-044).
- **A redraft board may only be priced by a keeper-free cohort** (`phase5_cohort_v2`, ADR-045). No bound moved; the resulting insufficiency is published.
- **The frontend draws a tier as a band, never as a line** (ADR-046).
- **A shared market condition is explained once at view level, from `build_metadata`** (ADR-047).
- **The frontend's dependency set is TanStack Table v8, d3-scale/d3-array and Playwright** — no router, no UI kit, no charting framework (ADR-048).
- **V1 deploys as a public repository on a public GitHub Pages project site**, standard GitHub-hosted Actions, no external paid host; the repository stays private through Phase 6 (ADR-016 as amended 2026-08-21).
- **FantasyPros terms review is complete**; the source is `benchmark_only` and is *not* a production input, so it is absent from the site's source list (ADR-014 as amended).
- Source verification runs on a GitHub runner, not in an egress-restricted sandbox (ADR-009).
- **`min_total_drafts` was measuring the evidence, not the filter** — the keeper-free cohort crossed its own bar unaided, so no bound moved (ADR-052, resolved 2026-08-31).
- **FFC is not a production V1 price source and MFL remains the only one**; ADR-056's runner-measured findings are accepted and its integration is deferred to a dedicated post-V1 market-methodology change. No multi-source ADP, no averaging (ADR-056 Phase-8 disposition).
- **Simulation convergence is audited separately from tier-boundary stability**, on the promoted configuration only, with every Phase-4 bound inherited unchanged and no power to select a draw count (ADR-057).
- **Methodology is stated once in Data**; a repeated surface carries only what stops a number being misread (ADR-058).
- **The behavioural end-to-end suite is single-engine; a smoke suite is three-engine**, and the three-engine gate is runner-only (ADR-059).

## Verified source facts a later phase should not re-derive

Full Phase-0 detail in `docs/DATA_SOURCES.md` section 13; Phase-2 additions in section 14. The load-bearing ones:

- Market ADP: `https://api.myfantasyleague.com/{season}/export?TYPE=adp&JSON=1`, no auth, **no standard-deviation field**, `DAYS` ignored, response `timestamp` is generation time not data-as-of.
- Market → canonical identity works by id alone: 100% of priced QB/RB/WR/TE, two independent bridges, zero disagreements.
- Sleeper `gsis_id` coverage is only 31.9%, so join **nflverse → Sleeper on `sleeper_id`**, never the reverse.
- `nflreadpy.get_current_season()` returns the *prior* season in August; take the draft-target season from config.
- **Snap counts start at 2013** — `load_snap_counts(2012)` returns an empty file. That is why 2014 is the first target season.
- **nflverse roster coverage steps up at 2016** (2,190 rows in 2015 → 3,061 in 2016), which is why 2014-2016 carry ~670 eligible rows against ~1,050 afterwards.
- **The 2016 roster leaves `years_exp` null on 510 rows.** Treating that as zero experience would misclassify 247 established players as 2017 rookies.
- **A seasonal roster's grain is `(season, gsis_id, team)`** — a traded player appears once per club.
- **`load_players` keys ~24% of its rows by an ESB id, not GSIS**, and misses ~70 skill players a season; birth dates fall back to season rosters.
- **ffopportunity can emit one row per position per player-week**; the largest attribution wins rather than summing.
- **nflverse `fantasy_points` includes six points per return touchdown**, which this project's presets do not define. That is the entire difference between the two, proven by reconciliation rather than assumed.

## Phase-1 facts a later phase should not re-derive

- **Adapters split into a pure `normalize` and an I/O `fetch`.** Every fixture test drives `normalize`; only opt-in live tests touch `fetch`.
- **Each adapter declares `required_source_columns` and `recorded_schema_fixture`**, checked against a recorded schema. Add both to any new adapter.
- **Column order in CSV comes from the JSON Schema**, not from Python.
- **Artifacts are byte-reproducible** for identical inputs.
- **`QualityCheck` records rather than exceptions.** A build collects every finding, then the gate decides once.
- **Ambiguity severity is contextual** — producing an ambiguous outcome is the resolver working; publishing one is critical.
- **`FIXTURE_IDENTITY_COVERAGE_MINIMUM` (0.80) is a local relaxation for the adversarial 16-player fixture**; production stays at 0.95.

## Phase-2 facts a later phase should not re-derive

- **The anchor is the spine.** Every feature row carries `anchor_at_utc` and `feature_cutoff_rule_version`, and every leakage argument is written against them. Do not compute a new anchor anywhere else.
- **Leakage rules 1 and 6 are proved by construction, not inspection.** `audit_target_season_independence` rebuilds each season with its own statistics deleted and compares content hashes. It roughly triples build time and is on by default; `--skip-independence-check` exists for iteration only.
- **The feature dictionary is code.** `HISTORICAL_FEATURE_CONTRACT` is generated from it, `docs/FEATURE_DICTIONARY.md` is rendered from it, and tests pin both. Add a column by adding a `FeatureSpec`, never by editing a contract or the Markdown.
- **`prev1_fantasy_points_std` and `_ppr` are the only scoring-flavoured features**, and half-PPR is exactly their mean. Do not add a third.
- **Lagged aggregates use the fantasy horizon**, the same one the label uses, so a prior-production baseline compares like with like.
- **Efficiency ratios are null below a declared minimum denominator** (20 carries, 20 targets, 100 pass attempts) with a paired `*_denominator_met` indicator. Do not impute them.
- **`ffdraft.simulation.allocation` is shared with Phase 4.** Feed it sampled points rather than writing a second replacement algorithm.
- **`HistoricalThresholds.fixture()` exists because production coverage thresholds are meaningless on a thirty-row fixture.** The structural thresholds do not relax, and a test asserts the fixture profile is strictly looser only on the statistical ones.
- **Two feature families were deliberately deferred with reasons**: vacated-opportunity (needs pre-anchor roster knowledge, so it would exist for one labelled season and be era-confounded) and NGS/PFR/FTN advanced metrics (unproven value, and FTN carries a share-alike obligation). Both are documented in `docs/MODELING.md` section 5.1.

## Phase-3 facts a later phase should not re-derive

- **A model implements one method.** `fit_predict(train, validate, context)` is the whole interface, so there is no fitted object that could outlive a fold and nowhere to keep a statistic computed over the whole dataset. Fold isolation is structural, not a convention to remember.
- **The seal is at load time.** `load_modeling_dataset` drops sealed seasons before anything sees the frame, and the fold generator refuses to build a fold that validates one. `tests/model/test_folds_and_holdout.py` proves it by construction: poisoning every 2025 label leaves a development run byte-identical. Do not add a second, softer path to the holdout.
- **Residual quantiles come from an inner chronological split** of the training window - fit on the earlier seasons, residuals from the latest one or two, stratified by predicted level where a stratum has 100+ rows. That is how B0 and B1 get honest intervals; never give a baseline a fixed-width band.
- **B0 is a strong baseline on purpose.** Prior-season points per game times the training-fold mean games for the same availability *and* age cohort beats a raw prior-season total on every development season tried, and beats ridge on MAE at every position. If a future candidate "beats the baseline", check which baseline.
- **Macro before row-weighted.** Aggregates are means over season x position x scoring cells. WR and RB cells carry two to three times the rows of QB and TE ones, so a pooled mean lets them decide positional questions on their own. Row-weighted numbers are emitted as diagnostics.
- **Metrics are the project's own code** (ADR-024), pinned by hand-worked examples and cross-checked against SciPy. Spearman is Pearson on average ranks; Kendall is the tie-corrected tau-b. Do not swap in a library mid-project without re-pinning the report numbers.
- **The paired bootstrap resamples within cells and carries both models through the same resample.** Two models differing by a constant produce a degenerate interval, which is the property that makes the interval mean anything; independent resampling would not.
- **Q1's raw quantiles cross on 38.7% of rows** with a mean magnitude of 0.53 points against a 62.7-point P10-P90 width. Phase 3 sorts them and reports the raw rate separately. Phase 4 should fix the cause, not keep sorting.
- **Top-K retrieval does not follow rank correlation.** Q1 has the better Spearman but B1 retrieves more of the actual top-K (0.593 against 0.544). A median-quantile point prediction is robust, and robustness compresses the top of the board. Measure top-K on simulated VORP in Phase 4 rather than assuming the point ordering carries over.
- **`prev1_games_missed` was clamped to zero when either component was missing.** Phase 3 fixed it to null, matching what the dictionary always declared, and added the regression test. 4,946 of 11,604 rows are affected; a dataset built before this fix disagrees.

## Phase-4 facts a later phase should not re-derive

- **`ffdraft.modeling.rules` is the freeze, and `ffdraft.modeling.frozen` is its output.** Every Phase-4 threshold lives in the first as a frozen dataclass with a pure evaluator; every decision those rules made lives in the second as a constant. If you want to know what the production system is, read `frozen.py` — it is one screen and every value cites the ADR that produced it. Do not add a decision to `frozen.py` that no rule made.
- **A rule that fails is a result.** Two did. The convergence rule fell through to its own fallback clause and the tier stability gate failed outright, and both are published rather than repaired. If a future session is tempted to move `min_boundary_agreement` or `max_largest_tier_share`, that is a new rule version with its own evidence and its own ADR — not an edit.
- **Crossing is fixed by projection, not by sorting.** PAV projects the raw quantile vector onto the monotone cone, which is an L2 projection onto a closed convex set that contains the true quantile vector, so it provably cannot move the estimate further from the truth. Sorting has no such guarantee. Raw crossing went 0.387 -> 0.000 and CB's own components do not cross at all.
- **The hurdle's two components are coupled, not independent.** A Gaussian copula carries one fold-fitted rank correlation between availability and per-game performance, estimated from probability-integral transforms on an inner chronological split. Assuming independence would have understated the spread of the season total.
- **VORP is simulated, never differenced against a fixed replacement.** Every draw allocates starters and derives *that draw's* replacement level. Subtracting one deterministic baseline from every quantile would have made VORP a shifted copy of points and destroyed the league-scarcity information the whole simulation exists to produce.
- **Point draws deliberately do not depend on the league preset.** The same simulated seasons are re-allocated under every roster shape, so a preset-to-preset difference is a scarcity difference rather than Monte Carlo noise. Per-player BLAKE2b streams make a board independent of player order and pool membership too.
- **`ffdraft.simulation.allocation` is still the only allocator.** Phase 4 fed it sampled points instead of realized ones; it did not write a second one, and neither should Phase 5+.
- **Tier membership is reproducible; tier boundaries are not.** ARI 0.865 beside boundary agreement 0.239 is not a contradiction, it is the finding. Simulated VORP declines almost smoothly, so "where a tier ends" is mostly not an identified quantity — only about four cut sites on a 300-deep board are. Any UI that draws a hard line overstates the measurement.
- **The board's deep tail genuinely is one group.** At penalty 3.0 the segmentation wants tiers of 82 and 110 players. The frozen 25%-of-board cap forbids that, which is what forces the unstable cuts. A future tier rule should let the undifferentiated tail be one wide tier rather than slicing it.
- **The holdout is spent and the seal is one-way in code.** `--final-eval` needs a fixed token *and* a written reason; `train-production --allow-unsealed` needs the same token and refuses unless the holdout has already been consumed. There is no softer path, and none should be added.
- **A current build never loads target-season statistics.** `include_target_statistics=False` is correct in general — a preseason board may not consume the season it predicts — and not a workaround for 2026 being unplayed. The 404 from nflverse for an unplayed season is a symptom of the same fact.
- **A pre-anchor build uses its own timestamp, not the anchor.** `min(as_of, anchor)`. Stamping a future anchor onto a build that ran before it would claim knowledge the build does not have.
- **Current roster status is metadata, never a feature.** It can drop a retired player from the board and it annotates rows with flags, but it has no development-era support and cannot enter a prediction.
- **The Phase-3 harness reproduces exactly.** `evaluate-intrinsic` was re-run at Phase 4 and diffed against the committed report: identical on every number, decision and check, with only the timestamped `experiment_id` differing. Determinism here is real, not aspirational.
- **Model cards are generated, like the feature dictionary.** `ffdraft model-card` reads the committed experiment reports and the artifact. A number in a card that no command produces is a number that can drift.

## Phase-5 facts a later phase should not re-derive

- **The firewall is a test, not a habit.** `tests/contract/test_architecture_boundary.py` walks the import graph — function-local imports included — from every intrinsic module and fails on any path to market data. It found a real edge on its first run. If a new module needs the append-only store, import `ffdraft.retention`, not `ffdraft.market`.
- **A quote belongs to a cohort, not a preset.** `market_quote` 2.0 records `cohort_id`; exactness is a per-preset verdict the selection rule reaches later. Do not reintroduce a preset column on a quote row.
- **The analysis is offline by construction.** Only `snapshot-market` and `capture-status` touch a vendor. Cohort measurement, arbitrage and the cards all read retained bytes, which is why a session behind an egress policy can still build and validate the whole product, and why every report can be regenerated and diffed.
- **`build_metadata.json` is merged, never rewritten.** An arbitrage build that overwrote it would erase the Phase-4 tier-stability warning. A test asserts the warning survives.
- **`source_as_of_utc` is null for MFL everywhere, forever.** Its response `timestamp` is generation time. It is retained as `response_timestamp` vendor metadata and a semantic check fails the build if the field is ever populated.
- **Two snapshots on the same day are two observations but one observation day.** That is what stops a "7-day trend" from silently becoming a 6-hour one.
- **The status build goes through the frame contract, not schema inference.** A 12,000-row Sleeper capture is mostly nulls; Polars infers from the first rows, so the first injury note several thousand rows in used to kill the build.
- **An empty *cohort* is a finding; an empty *capture* is an outage.** The adapter's `source.too_few_records` is downgraded per cohort and re-raised at capture level, because a study that refused to record a collapsed cohort could not prove the collapse.
- **`no-keeper` and `no-mock-no-keeper` are the same cohort on this data**, because `IS_MOCK=0` does nothing. The fallback tie-break picks the latter; it is an arbitrary but deterministic choice between identical populations.

## Phase-6 facts a later phase should not re-derive

- **The browser filters, joins and formats. It computes nothing.** No component derives a VORP, a fair rank, a tier or an arbitrage score. `npm run verify:board` proves it against the artifact bytes on the live build; if a future change makes a chart "smarter", that command is what fails.
- **`web/tests/fixtures/artifacts.ts` is the test board, and it is not the real one.** Ten players carrying the cases that are easy to get wrong: an injury designation, a status record with no designation, no status record at all, a tier player with no market price, a generational suffix, and two quarterback premiums. Every arbitrage row reads `low` with a null trend, mirroring the launch condition. The real generated artifacts change on every rebuild; a test bound to them proves nothing.
- **An overflow container only clips absolutely positioned descendants when it is itself positioned.** `.table-scroll` carries `position: relative` for that reason and only that reason. Remove it and the screen-reader-only spans inside table cells escape a horizontally scrolled table and give the whole page an invisible horizontal scrollbar on mobile.
- **The tier axis spans the interval the chart draws.** P25-P75, not P10-P90. Scaling to the outer interval spends a third of the width on tails the chart does not render and parks every median in the middle third. P10-P90 lives in player detail and in every mark's accessible label.
- **Almost nothing shares a lane row on the real board, and that is the finding.** A top back's interquartile interval is wider than the entire gap between the first and twentieth median. Packing two players side by side would only be possible by drawing intervals too short to be true.
- **Charts are one tab stop, not three hundred.** `useRovingMarks` implements the composite-widget pattern; the table beside each chart remains the definitive accessible equivalent.
- **The end-to-end run builds five sites**: root, `/jeisey-tiers/`, and three that withhold or corrupt an artifact. Each scenario is its own build at its own base path, so no test can see another's outage, and none of them can silently read the healthy build's `data/`.
- **Every spec fails a request that leaves localhost.** That is what makes `docs/ARCHITECTURE.md` section 3.2 a check rather than a convention.
- **`docs/visual-qa/` captures the *fixture* build, deliberately.** Two runs of the same code produce the same images, so a review is reproducible; the real board is reviewed live during a build because it changes every time.
- **jsdom has no `HTMLDialogElement.showModal` and no `ResizeObserver`.** Both are polyfilled in `web/tests/setup.ts` rather than worked around in components; production code should use the platform API.
- **TanStack Table is pinned to v8**, not the v9 rewrite (ADR-048). The two React-Compiler warnings it produces are left visible rather than silenced.

## Phase-7 facts a later phase should not re-derive

- **Visibility is a repository property, not a branch property.** This is the fact the whole phase turned on. There is no private branch inside a public repository, and no amount of Pages-artifact hygiene changes that, because `git clone` hands over every branch. If a future phase wants to publish something new, ask what a clone would carry before asking what the build copies.
- **The store's address lives in `config/source-registry.yaml` and nowhere else.** `.github/actions/market-data-store` reads it; `tests/unit/test_workflows.py` fails if a workflow grows the literal. Moving the store again is one edit to one file.
- **Last-known-good is `needs:`, not `if:`.** `deploy` needs `build` needs `capture`, and the deploy job contains only the Pages actions. Do not merge them "for speed" — the separation *is* the guarantee, and a real unplanned failure ([32591545618](https://github.com/jeisey/jeisey-tiers/actions/runs/32591545618)) demonstrated it before the rehearsed one did.
- **Concurrency queues rather than cancels, on purpose.** A cancellation between `git commit` and `git push` in the capture job would drop a validated snapshot. Queueing also gives the ordering: a superseding run deploys *after* the one it supersedes.
- **The forced-failure proof breaks a real invariant.** It corrupts quantile monotonicity and lets `validate-artifacts` reject it, so `artifact.non_monotonic_quantiles` is what stops the deploy. If a future change makes this an `exit 1`, the proof stops proving anything.
- **A production capture must retain a cohort the frozen rule can pick.** This was not true for two phases and no test noticed, because every selection test handed `select_cohorts` all sixteen candidates. When a rule gains a qualifying condition, check the *capture set* against it, not only the rule.
- **Both market identity "bridges" terminate at the same registry, so the registry's universe decides what can ever resolve.** `build_registry` builds the canonical player set from the current season's roster, and both `registry.lookup` calls in `_resolve_one_quote` end there, so a player the registry lacks cannot resolve through *either* bridge and cannot be aliased either (`alias_target_unknown`). Two bridges guard against a wrong answer, not against an absent player. And the registry's inputs are themselves incomplete: `load_rosters(season)` omitted 101 active skill players in 2026, which is why the spine is now roster + `load_players()` (ADR-055).
- **Classify an unpriced board player before remedying it.** It is one of: present in the vendor payload but unresolved (an identity defect — ours), priced only in a cohort the block may not use (a cohort-rule question), or absent from the vendor entirely (a source-depth question). ADR-054's table works all three, and getting the classification wrong sent a whole investigation at the board when the bug was in the registry.
- **A vendor's documented parameter is not a working parameter.** FFC's help article lists `teams`; the API accepts it, echoes it back in `meta`, and returns byte-identical data for all four league sizes (probe [32998697322](https://github.com/jeisey/jeisey-tiers/actions/runs/32998697322)). MFL's `CUTOFF` and `DAYS` behave the same way. Measure a filter before building a cohort on it — `config/source-registry.yaml` only lists honoured filters for exactly this reason.
- **`robots.txt` and a published API licence answer different questions.** FFC disallows `/api/` to crawlers *and* documents that same API as free for personal and commercial use with attribution. Both are true: the first addresses indexers, the second addresses clients. Read the publisher's own terms before concluding a source is off-limits — and before concluding it is open.
- **Egress denial is not a reason to guess.** This sandbox 403s most vendor hosts, which is why ADR-053 could only say "unverified" for months. `.github/workflows/source-probe-ffc.yml` runs the check on a runner and prints to the job log. Anything a probe can answer should not appear in an ADR as an assumption.
- **A source's silence is not evidence of absence.** `load_rosters(2026)` not listing Stefon Diggs was read as "Diggs is a free agent"; `load_players()` was one call away and said WAS/ACT/2026. Before concluding a fact about the world from one file, ask which other file answers the same question.
- **A verification check must assert the contract, not the day's data.** `verify-real-build.mjs` asserted that every arbitrage Trend cell renders an em dash. That was true in Phase 6 only because the store was too young for ADR-042, and the first build with a real trend failed it — a green product failing a test that had frozen the launch condition. The check now compares the rendered cell with the artifact's own `market_trend`, like every other assertion in that file. When a value is null *because the system is young*, do not pin the null. The same audit found a second instance in the same file: the tier-row name assertion stripped the injury badge out of the cell text with a pattern that assumed `IR · Knee`, so a designation reported without a body part would have failed a correct board; it now reads the name from `.player-name` instead of un-rendering the cell.
- **The nflverse cache key contains the UTC date and has no `restore-keys`.** A prefix fallback would make a cache hit serve staler rosters than a miss, which inverts the "correct, only slower" rule. Do not add restore-keys to that one.
- **A workflow artifact on a public repository is world-readable.** The build record therefore stages the store's *manifests* only, and asserts no `.gz` reached it. Adding anything from `market-data/` to an artifact needs that same thought.
- **`persist-credentials: false` on read-only store checkouts is load-bearing**, not tidiness: it is what keeps a credential out of the workspace while the frontend builds and the Pages artifact is packaged. Confirmed in the post-job cleanup logs.
- **`npm run e2e | tail` reports `tail`'s exit code.** Without `set -o pipefail` a completely red Playwright suite reads as green. This cost real time; do not pipe a gate's output without pipefail.
- **This sandbox's Chromium build does not match the pinned Playwright release.** Export `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/opt/pw-browsers/chromium-1194/chrome-linux/chrome` before `npm run e2e` here. On a runner, `npx playwright install` fetches the matching build and none of this applies.
- **`api.github.com` is unreachable from this environment and the git proxy rejects ref deletions.** Repository visibility and branch deletion are owner actions; do not plan a phase around automating them.

## Open questions requiring evidence

- **How to make tier boundaries meet a stability bar, or how to stop pretending they are lines.** The measurement says a 300-deep board supports about four reproducible cut sites. Two candidate remedies, both new decisions needing their own rule version and evidence: let the undifferentiated tail be one wide tier by re-specifying `max_largest_tier_share`, or keep the segmentation and present membership with a boundary-confidence band instead of a hard edge. **Do not simply lower the threshold** (ADR-035).
- ~~**How to re-specify the Monte Carlo convergence rule.**~~ **Done** (ADR-057). `phase8_simulation_convergence_v1` evaluates the promoted configuration only, inherits every bound unchanged, reports tier agreement instead of deciding on it, and cannot select a draw count. **What remains open is narrower and has a number:** at 10,000 draws the ranking criteria pass (fair-rank Spearman 0.9994, top-50 overlap 0.98, mean top-150 rank change 1.35, replacement 0.249 against a 0.5 bar) and the value criteria do not (mean |Δ expected VORP| 0.314 against 0.25; mean |Δ P50| 0.416 against 0.35; p99 |Δ expected| 1.93 against 1.50). Closing that last ~25% is a simulation-refresh question, and lowering the draw count is not an answer to it.
- **Whether correlated player draws are worth building.** V1 samples every player independently, so it cannot express that a quarterback's collapse takes his receivers with him. That is the largest structural simplification in the simulation and it was never measured.
- ~~**Whether `min_total_drafts` is the right instrument for a filtered cohort.**~~ **Closed 2026-08-31** (ADR-052 resolution). The keeper-free cohort went 125 → 735 drafts in eleven days with the filter, the clause and the bound all untouched; every preset now reports `sufficient: yes` with no failed clause and a median per-player sample of 487. The structural reading — that `IS_KEEPER=N` caps the achievable count — is refuted. **No bound moved, and none should.**
- ~~**Whether the fallback should prefer specificity when candidates are close.**~~ **Moot for V1.** With qualifying cohorts available the rule now selects `ppr-no-keeper` for the PPR presets and `no-keeper` for the others, on its own. The tie-break question only arises when nothing is sufficient; it is not a launch blocker and any future change still needs a comparison rule predeclared before player-level results are read.
- **Whether a learned arbitrage model is ever worth it.** Not before three draft seasons of our own snapshots (ADR-010), which is 2029 at the earliest. Until then, snapshot retention is still the highest-value arbitrage work in the repository.
- **Repository visibility** — deferred to Phase 7 by ADR-016.
- **Market cohort mix closer to peak draft season** — re-measure at the start of Phase 5 (ADR-012 amendment).
- **Whether `load_ftn_charting` earns its CC-BY-SA obligation** — still open, and still not needed.

## Known risks (non-blocking)

- ~~**Two owner actions gate the live site**~~ — **done.** Both happened in the required order: the `market-data` branch was deleted from `jeisey/jeisey-tiers` and only then was the repository made public. The record of why the order mattered is `docs/PHASE7_DEPLOYMENT.md` section 7, and it stays because a future session moving anything else into this repository needs the same reasoning: a clone hands over every branch, so ask what a clone would carry before asking what the build copies.
- **`MARKET_DATA_REPO_TOKEN` expires.** When it does the daily refresh fails at its first job with a message naming the secret, the deploy job is never reached, and the deployed site stays live and stale. Loud and non-destructive, but it needs a calendar reminder; rotation steps are `docs/OPERATIONS.md` section 5.3.
- **Scheduled-workflow inactivity got slightly worse.** The daily capture now commits to the *private data* repository, so a run of `daily-refresh.yml` creates no activity in the application repository at all. GitHub disables scheduled workflows in public repositories after long inactivity; re-enabling steps are in `docs/OPERATIONS.md` section 12.
- **Two MyFantasyLeague player-database requests were made on 2026-09-01**, both by ordinary refreshes (one dispatched, one scheduled). The release refresh took none: it ran with `skip_capture: true`, which is exactly what that input exists for. Watch this on any day that mixes a dispatch with the schedule.
- **Three MyFantasyLeague player-database requests were made on 2026-08-22** — the out-of-band capture, the first production refresh, and the refresh that validated the cohort fix. MFL asks for at most one per day. This was a migration day and the third was needed to prove the fix; a routine day takes exactly one, and `skip_capture` exists so a re-deploy does not take a second.

- ~~**Every arbitrage row reads `low` confidence**~~ — **no longer true, and the way it stopped being true is the point.** The 2026-08-31 board is 1,889 `medium` against 45 `low`, with the frozen rule untouched (ADR-052 resolution). What this exposed is recorded above: no test rendered the new state. `confidence` is now discriminating, and both conditions are exercised.
- **`wide_market_range` is still non-discriminating, and is no longer rendered.** The min-to-max span widens with sample size, so it fires on most of the board at any realistic draft count and always will. Phase 8's instruction was to stop giving it repetitive visual treatment rather than to retune its threshold: the flag stays on the artifact and in the CSV, the actual `market_adp_low`/`market_adp_high` range is shown directly, and Data explains what the range is once (ADR-041, ADR-058).
- **The 2026 board is priced by 792 keeper-free redraft drafts** as of the release build, up from 125 at Phase-5 launch, with a median of 520 drafts behind each top-150 player. It got there on its own, with no bound moved (ADR-052 resolution).
- **STD and HALF are still served by an all-scoring cohort.** MyFantasyLeague exposes a PPR flag and no half-PPR filter, so a standard-scoring reader is looking at a board priced mostly by PPR drafters. Stated on the Data view. This is the one thing Fantasy Football Calculator could genuinely fix, and is the aim of the deferred post-V1 market-methodology change (ADR-056 Phase-8 disposition).
- **Sleeper publishes `practice_participation`, `practice_description` and `injury_start_date` as keys with null values in the preseason.** They are normalized and will populate in season; a Phase-6 UI must not assume they are present.
- **Tiers are published having failed their stability gate.** `build_metadata.json` carries a `current.tier_stability` warning and the cards say so, but nothing stops a consumer from rendering a hard line anyway. The Phase-6 frontend is where this becomes a user-visible risk rather than a documented one.
- **Residual Monte Carlo error is real and unmeasured beyond the ladder.** At 10,000 draws two seeds differ by about 0.3 fantasy points on a player's expected VORP and under 1.5 rank positions in the top 150. Tier boundaries move more than that, which is part of why boundary agreement is low. A build is deterministic for a fixed seed; it is not seed-invariant.
- **CB's pooled P25-P75 coverage is 0.614 against a nominal 0.50**, driven by zero-game rows: among players with at least one game it is 0.456, among zero-game rows 0.836, and 18.4% of rows have `q25 == q75 == 0`. The hurdle is right that many players score nothing; the inner interval is consequently wide where it should be degenerate. Recorded as an ADR-033 limitation rather than patched.
- **The model card and tier report are only as current as the last `ffdraft model-card` run.** They are generated from committed experiment reports, so a retrain without regenerating them leaves published numbers describing a model that no longer exists.
- **The 2014-2016 era boundary is real and is reported as a warning, not hidden.** It comes from upstream roster coverage, not from this code. Any metric averaged across all twelve seasons mixes two different universes. ADR-028 chose to train across it anyway, on measured evidence, and records that W1's advantage is largest where W2 has least data.
- **The fantasy horizon changed at 2021** (weeks 1-16 to weeks 1-17), so season totals are on a ~6% different scale either side of it. It affects every candidate identically within a fold and is not corrected for; validation season 2021 is the one fold trained entirely on 16-week seasons. `prev1_team_games`, which is that horizon expressed as a lagged count, is excluded from the feature set for the same reason (ADR-026).
- **B0 and B1 predictive intervals under-cover slightly** because their residual quantiles are estimated on one or two inner-split seasons, which understates season-to-season variance. Q1's P10-P90 coverage is 0.771 against a nominal 0.80. Calibration is Phase-4 work and must be fitted on development folds only.
- **`team_at_anchor` is null for almost every pre-2025 veteran.** Free agency and trades are unobservable before the snapshot era, so `team_change_flag` is null there too, with `team_change_known` saying so. Overall `team_at_anchor` coverage is 12%; that is honest, not a defect.
- **Pre-2025 rookies have no depth or role signal at all** (`depth_unavailable`), by ADR-018. Their preseason signal is draft capital, biography and team context. Coverage is reported per season and position rather than patched over.
- **One upstream GSIS id names two different players** (`00-0035718`, 2019). Failed closed and excluded; re-check if nflverse corrects it.
- **Source-schema drift is detected, not prevented.** Phase 2 adds a semantic layer over the structural one, but a column that changes meaning *inside* its declared domain would still pass. Re-run `scripts/source_probe.py` and `scripts/capture_source_schemas.py` if more than a few weeks pass.
- **`mypy --strict` covers `src/ffdraft` only.** Tests are covered by execution.
- **The historical build takes a few minutes** of nflverse downloads plus the independence proof. There is no incremental mode; if that becomes painful, cache the normalized frames rather than weakening the proof.

- **The Tier Board is tall by construction.** One hundred players at ~17px plus lane padding is roughly 1,800px, because intervals this wide force one player per row. It reads as a board and scrolls like one; a future tier rule that produced fewer, wider tiers would not change that, since the constraint is interval width rather than tier count.
- **The React Compiler skips optimising the two table components**, because `useReactTable` returns functions it cannot memoise. A warning, not an error, and not measurable on a 300-row board (ADR-048).
- **`expected_games` is absent from the production projection artifact** even though the schema allows it and the fixture pipeline emits it. The UI hides the field rather than showing an em dash. If a future build starts emitting it, it appears with no code change.
- **The visual-QA screenshots are of the fixture board.** They prove layout, not data. A regression that only appears at production row counts would not show up there; `npm run verify:board` and a live look are what cover that.

## Repository notes

- **`BUNDLE_MANIFEST.txt` is a snapshot of the original specification bundle, not a live checksum.** Since 2026-10-02 the original specification files (`MASTER_SPEC.md`, `PROMPT_START_HERE.md`, `repo-tree.txt`, `BUNDLE_MANIFEST.txt`, `docs/BASELINE_FFTIERS_ANALYSIS.md`) are archived and marked historical, with only competitor positioning removed; `PRD.md` has a current-scope Part A with the V1 specification kept as Part B; `docs/UX_SPEC.md` is a living record. **`docs/TEST_STRATEGY.md` is the exception and always was:** it has been *appended to* since Phase 4 (sections 8.1 and 8.2 record the Phase-5 and Phase-8 invariants), because a test strategy that cannot record what a later phase decided to test is a document nobody reads. Its original sections are unmodified; a phase adds a section rather than editing one. The living records — `README.md`, `TASKS.md`, `SESSION_STATE.md`, `docs/DECISIONS.md`, `docs/DATA_SOURCES.md`, `docs/DATA_CONTRACTS.md`, `docs/MODELING.md`, `docs/ARCHITECTURE.md`, `docs/OPERATIONS.md`, `docs/SECURITY_LICENSE.md`, `docs/FEATURE_DICTIONARY.md`, `config/*` — are updated as the contract requires.
- **`ruff` 0.16 formats Python code blocks inside Markdown.** Markdown is excluded from ruff in `pyproject.toml`; do not remove that exclusion.
- **Regenerating the golden artifacts is a deliberate act**, not a fix for a red test: `uv run ffdraft build-fixture-artifacts --out tests/fixtures/artifacts --git-sha 0000000`. Read the diff first.
- **`docs/FEATURE_DICTIONARY.md` is generated.** Regenerate from `uv run ffdraft feature-dictionary` after changing `ffdraft.features.dictionary`; a test fails if it is stale.
- **`data/historical/` is gitignored.** Rebuild it rather than looking for it in a clone.
- **The retained store is a separate private repository** (ADR-049). `git clone https://github.com/jeisey/jeisey-tiers-market-data ../market-data`, then pass `--store ../market-data` to the Phase-5 commands. It is not in this working tree, is never merged, and is not in this repository at all — which is what makes a public application repository safe. A contributor without access to it can still run every fixture-based gate, the whole frontend and the entire test suite; the only thing they cannot do is rebuild the production board.
- **`docs/market-cohorts/` is committed evidence**, like `docs/source-probes/` and `docs/experiments/`. Regenerate with `ffdraft measure-market-cohorts` and read the diff.
- **`models/cards/arbitrage-method-a0.*` is generated.** Regenerate with `ffdraft arbitrage-card` after any rebuild; a number in a card that no command produces is a number that can drift.
- **`web/public/favicon.{ico,png}` and `apple-touch-icon.png` are generated**, not drawn. `uv run python scripts/make_favicon.py` writes them from `web/src/assets/jt_logo.png`; `--check` compares the committed bytes and `ci.yml` runs it. Change the geometry constants at the top of that script, never the PNG. `--sample` reprints the palette evidence the colours were taken from.
- **`docs/PHASE8_UI_FEEDBACK.md` was deliberately not reopened by Phase 9B.** None of the three release-polish changes traces to an owner item in it — the logo, the favicon and the CSV centring are new requests, recorded in `TASKS.md` and here. Reopening it for ceremony would have made a trace document describe work it never traced.
- **The Phase-3 experiment reports are committed; the row-level predictions are not.** `docs/experiments/phase3-intrinsic-baselines/{experiment.json,experiment.md}` are the evidence behind ADR-028 and ADR-029, in the same spirit as `docs/source-probes/`. `predictions.parquet` is written only with `--write-predictions` and is gitignored.

## Known blockers

**None.**

The Phase-8 blocker — the Claude Design MCP being unreachable, so the design language was inferred from the owner's written brief rather than read out of the project — is **closed**. It was never a code problem: the owner downloaded `Player Card HUD.dc.html` and `support.js` and handed them to the Phase-9A session directly. `/design-login` was never run and no MCP was involved. If a later phase needs the project again, that is the route that works; do not plan around `DesignSync` from a non-interactive session, and do not expect an unauthenticated fetch of `https://claude.ai/design/p/…` to return anything but 403.

Nothing else is blocking. The four analytical findings are unchanged and none is a blocker: the Monte Carlo residual (ADR-034 as narrowed by ADR-057), tier boundary stability (ADR-035), the non-discriminating `wide_market_range` flag (ADR-041) and the all-scoring cohort serving STD and HALF (ADR-012). All four are published as limitations on the site's Data view rather than repaired by moving a threshold, and all four are in the post-V1 backlog below with what would have to be true before touching them.

**Egress varies by environment — check, don't assume (2026-09-22).** The ADR-091 session
reached `github.com/nflverse/nflverse-data` release assets directly and ran a real `build-ros`
on live 2026 week-2 data; it still could not reach the private market-data store, so that build
published without behaviour. The paragraph below describes the earlier sessions' environment.

**Two things this environment cannot do, and a later session should not plan around.** It has no egress to vendor hosts or to the deployed site (ADR-009), and it cannot download a workflow artifact — `actions/artifacts/<id>/zip` answers 403. So a real board can only be built on a runner, a deployed site can only be smoked on a runner, and a runner's screenshots are evidence for a human rather than for the session. What *is* readable is a job log: `get_job_logs` returns a daily refresh's whole rendered summary, which is where release metadata should be read from rather than guessed.

## Post-V1 research backlog

**None of these is a defect, a blocker, or a phase gate.** They are the honest open ends of a
released V1, kept here so a future session inherits questions rather than a search. Each names
what would have to be true before it is worth doing.

**`docs/SIGNAL_EXPANSION_EDA.md` (2026-09-19) measures several of them** and is exploratory: it
took no decision, opened no ADR and changed no code. Read it before picking up items 0, 0b or 8,
because it answers the data half of each and isolates the rights half. Its three load-bearing
findings: the retained Sleeper add/drop history has never been read (only `latest_key` is, so
nine days of observations reach the board as one number, while `market/history.py` already
implements the trailing-window pattern that would fix it); the daily download already contains
118 unconsumed `player_stats` columns, 147 unconsumed `ff_opportunity` columns and 38 unconsumed
`load_schedules` columns, the last of which carry sportsbook lines and therefore require the
AGENTS.md §8 "stop and document" decision before any use; and **the 2025 holdout is spent for
both models, so every new *model feature* waits on a fresh sealed season (2026, ≈January 2027)
while every new *published context* does not** — which reorders the backlog.

**Framing corrected by the owner, 2026-09-22 (ADR-091).** The objective is current-season
decision support, and published context is where that work lives; the sealed-season constraint
still governs any *model* feature and no longer orders the product backlog. ADR-091 built the
first slice (role, production, next game) and the EDA is annotated item by item.

0. **Publish the per-player expected-points figures, or decide not to** (ADR-086).
   `expected_points_per_game_to_date` and `points_over_expected_per_game_to_date` are already
   computed in `ros_core_v1` and would give the in-season card a genuine luck reading —
   "scoring on volume" against "scoring on conversion" — instead of the honest-but-indirect
   pace comparison it has now. Two preconditions, and the second is the reason this is an ADR:
   it is a data-contract change under `AGENTS.md` §18 (schema, validator, CSV, TypeScript
   contract, goldens); and ffopportunity's expected-points data is **CC-BY-SA 4.0**, so a
   derived per-player figure on a public artifact is much closer to redistributing the licensed
   data than a prediction made from it is, and the share-alike obligation would bind what this
   site publishes. Same question as item 8 below, on a source the project already depends on.
   **Still open after ADR-091, and now the reading the in-season card most visibly lacks:** the
   signal layer was built around it (touchdown share and air-yards share as next-best), and the
   build metadata's `expected_points_statement` tells a reader why the reading is absent. A
   decision here would add xFP share and points over expected to `player_usage.json`, not to a
   ROS artifact.

0b. ~~**Publish a behaviour history, so "momentum" can be a reading rather than a direction**~~
   **Done (2026-09-19, ADR-089)**, and the honest version was taken: the observations are
   drawn, the *slope* is gated on its own frozen rule, and that rule is deliberately not
   `phase5_trend_v1` — two observations state a direction and the span is printed with it.
   See **What add momentum changed** above. The original entry follows as the record of what
   was asked for.

   (ADR-088). The retained store has held a daily Sleeper add/drop snapshot under `behavior/`
   since the season opened, and nothing publishes a series over them — so Pick of the Week can
   say "net +1,120 over 24 hours" and cannot say "rising for four days". A
   `behavior_trend_series.json` mirroring `market_trend_series.json` is the shape, and the
   precedent for the honest version is ADR-081's: draw the observations, and gate the *slope*
   on its own frozen rule, because showing an observation and estimating a trend are different
   claims. It is a data-contract change under `AGENTS.md` §18 (schema, validator, CSV,
   TypeScript contract, goldens, a cross-artifact check), which is why the visual pass did not
   take it.

1. **Multi-source market pricing, and exact half-PPR.** ADR-053 and ADR-056 are accepted with
   integration deferred. Fantasy Football Calculator serves genuine `standard`, `ppr` and
   `half-ppr` cohorts with 7-30x MFL's volume and a published per-player `stdev`; its `teams`
   parameter is accepted and **ignored**, so it offers three scoring cohorts and not twelve,
   and team-size exactness must never be claimed from it. The pay-off is a real half-PPR price,
   which `IS_PPR` as a boolean can never be. Two preconditions, both non-negotiable: a durable
   reviewed identity crosswalk with the same fail-closed discipline as the existing bridges,
   because FFC's player id bridges to nothing this project holds; and a frozen source-selection
   rule committed **before** its evidence exists. Do not average two aggregates over different
   populations and windows.
2. **Tier-boundary methodology.** The measurement says a 300-deep board supports about four
   reproducible cut sites (ADR-035). Two candidate remedies, each needing its own rule version
   and evidence: re-specify `max_largest_tier_share` so the undifferentiated tail is one wide
   tier, or keep the segmentation and present membership with a boundary-confidence band
   instead of a hard edge. **Do not simply lower the threshold.**
3. **Residual Monte Carlo value convergence.** At 10,000 draws the ranking criteria pass and
   the value criteria miss by 19-29% (ADR-057). Closing that is a simulation-refresh question;
   lowering the draw count is not an answer to it.
4. **Correlated player draws.** V1 samples every player independently, so it cannot express
   that a quarterback's collapse takes his receivers with him. The largest structural
   simplification in the simulation, and never measured.
5. **Historical injury features.** A 2027 intrinsic-refresh candidate (ADR-044). The 2025
   holdout is spent, so there is nothing to promote them against until a new season completes.
6. **Learned arbitrage.** Not before three draft seasons of this project's own point-in-time
   snapshots (ADR-010), which is 2029 at the earliest. Until then, snapshot retention is still
   the highest-value arbitrage work in the repository — a price not captured today can never
   be reconstructed.
7. **`TOP_BOARD_PRICED_MINIMUM` is an alias of `IDENTITY_COVERAGE_MINIMUM`** rather than a
   derived bar (ADR-056 §1). Give it its own constant and a stated derivation at a moment when
   nobody is reading a number it would move.
8. **FTN advanced metrics.** Still open, still not needed, and still carrying a share-alike
   obligation that would bind what this site publishes. Out of scope for ADR-091 by the owner's
   instruction, as are ESPN QBR, FantasyPros/ECR and paid charting.
9. **Should role signals affect Pick of the Week's *selection*?** (ADR-091 Decision 7.) Today they
   explain a pick and never choose one; `potw_selection_v1` is unchanged and a vitest pins it
   across every league and scoring preset. Changing that is an explicit owner design decision —
   a new rule version, frozen before its evidence, with no blended score.
10. **The sportsbook behind nflverse's schedule lines** (`schedule_lines_context_only`). nflverse
    does not name it. The spread and total are published as context under nflverse's CC-BY
    statement, with no odds prices and no CSV; if the owner wants the upstream terms settled,
    that is a rights question, not a code one. The Vegas *model* question (EDA §2a.3 readings 1
    and 2) is separate and still undecided.
11. **Signal-layer follow-ups, each deferred with a reason in ADR-091:** opponent strength by
    position (revisit around week 5, when a defence has a profile), the injury feed's
    point-in-time behaviour (a runner probe a week apart), WOPR/RACR/CPOE, red-zone opportunity
    (needs play-by-play), and the Opportunity Board's role and momentum columns.

## What the market-history bugfix changed (2026-09-07, ADR-081)

**Root cause, in one line: only the first market ever had a past.** `pipeline/market.py`
loaded a trailing retained window for MyFantasyLeague; every other source went through
`load_extra_quotes`, which read `read_latest` and nothing else. So FFC's `market_trend` was
`None` because nothing had computed one, `market_trend_series.json` carried no FFC record at
all, and the frontend filled the resulting nulls in from MyFantasyLeague's flat V1 fields. The
cross-market view had no chart at any point, because the App passed the *selection* — the
string `cross` — into an index keyed by source ids.

| | before | after |
|---|---|---|
| retained window | MFL only | every enabled ADP source, each anchored on its own newest capture |
| `market_trend_series` (2026-09-06 store) | 2,232, all MFL | 3,957 — 2,232 MFL, 1,725 FFC |
| FFC's slope | `null`, never computed | `null`, **measured**: 4 observation days over 2.71 of span |
| a selected source's null | silently became MFL's number | stays null, and says `collecting` |
| cross-market chart | none | both real series on one dated axis |
| chart threshold | 3 points or nothing | 1 point draws a point; the *slope* keeps its gate |

**What is deliberately unchanged.** `phase5_trend_v1` — trailing 7 days, ≥3 observation days,
≥3 days of span — is the same frozen rule computed by the same functions; `ffdraft.market.history`
is an extraction, not a re-implementation. MyFantasyLeague's published output is
semantically identical. No schema version moved.

**Two things a future session should not re-derive.**

1. **A null slope beside a non-empty history is the normal, correct state** for a young source,
   and the artifact publishes both separately on purpose. Do not "fix" it by softening the rule.
2. **There is no `cross` market and there will not be one.** It is a view the reader selects.
   `cross_artifact` refuses a series record naming it, and `historiesFor` ignores one.

**Found by the new check, not by review:** `cross_artifact.trend_series_agreement` failed on its
first real build for 20 players a market had priced inside the seven-day window and dropped from
its latest snapshot — a chart under a card that says it has no price. The series scope is now
per source, not per board.

**Verified on the real retained store** (`jeisey/jeisey-tiers-market-data@1bd7f20`):
`validate-artifacts` 0 critical / 0 warning, `verify:board` 0 failures with both markets charted,
and screenshots of all three modes in `docs/visual-qa/2026-09-07-market-history/`.

## What the in-season gate repair changed (2026-09-12, ADR-082)

**Root cause, in one line: the checker knew a list of roster codes, not the rule behind them.**
`verify-real-build.mjs` accepted a badge with no `injury_status` behind it only when its text
started with `RES|CUT|E14|INJU|NOTE`. `statusBadge` marks a player whenever the status record
carries anything and `ACT`/`A01`/`DEV` is the only ordinary roster state (ADR-043), so the
first in-season refresh — where nflverse publishes `INA` — failed a correct board.

| | before | after |
|---|---|---|
| the condition | badge text matches a fixed list of codes | the record carries an annotation, in its own words |
| direction | one way: a badge with no injury behind it | both ways: a missing badge on an annotated player fails too |
| body part | not compared | compared literally with `injury_body_part` |
| abbreviations | — | deliberately not copied into the verifier; they stay in `web/src/data/model.ts` |
| row join | first record with a matching name | names published twice are skipped, not guessed at |
| fixture | no non-injury roster code had ever existed in one | `Omarion Vance` is `INA` with every injury field null |

**Why no local gate caught it**: the one reserve fixture player is also on IR, so every badge on
every fixture board had an `injury_status` behind it and the enumeration was never exercised.
Same finding as ADR-081's, different artifact — the fixture expressed the shape, not the state.

**Verified**: the new fixture reproduces the production failure verbatim on the pre-fix checker;
`verify:board` then passes on the root build and on `web/dist-matured` (0 failures, 3 badges),
and a negative control — the same page checked against a status artifact edited three ways —
reports the invented badge, the missing badge and the wrong body part. `npm run test -- --run`
330 passed, `npm run e2e` 102 passed, typecheck clean, lint 0 errors. No Python file changed.

**Left open on purpose** (recorded, not fixed): `FLAGGED_STATUSES` in
`src/ffdraft/pipeline/current.py` names only `RES`/`CUT`/`E14`, so an inactive player carries a
badge and no `current_status_*` quality flag; and a roster-code badge shows the raw code in its
accessible text ("Current status: INA"). Both are contract/UX changes needing their own decision.

## What the nflverse retry budget changed (2026-09-15, ADR-083)

**Root cause, in one line: the one source marked `criticality: critical` was the only one that
never asked twice.** `daily-refresh` run 43 failed 24 seconds into `capture` with
`ConnectionError: ... players.parquet: 500 Server Error`. The same URL served its 3,386,429
bytes on the first try an hour later, so nothing was missing — the request was unlucky, and one
unlucky request cost the day's publish.

**The season is why it became likely.** An nflverse-data release asset is replaced by
delete-then-upload. Measured the afternoon of the failure: `players.parquet` last modified
13:05 UTC, `roster_2026.parquet` 12:40 UTC, `depth_charts_2026.parquet` 12:39 UTC — the three
files a current capture reads, each rewritten inside the hour — against `combine.parquet`,
untouched since March. Week 1 finishing starts that churn and the 11:2x UTC capture now runs
inside it. The season-state resolution itself was **correct** on the failing run
(`product_mode: in_season`, `completed_week: 1`, `latest_snapshot_week: 1`); what the season
changed was the rate of upstream writes, not the mode logic.

| | before | after |
|---|---|---|
| nflverse download | one attempt, no retry mounted | 4 retries, 0s/2s/4s/8s backoff |
| retried statuses | none | 429, 500, 502, 503, 504 |
| 404 | fails immediately | fails immediately — unchanged, and deliberately so |
| where the budget lives | nowhere | `sources/nflverse_http.py` + `config/source-registry.yaml` |
| how a call site gets it | — | `nflverse_loaders()`; a direct `import nflreadpy` is a test failure |

**What it is not:** no fallback, no mirror, no cache. A download that still fails after the
budget is spent still fails `capture`, `build` and `deploy` never run, and the previous site
stays live — ADR-050 unchanged. The refresh can only publish bytes a first-try success would
have published.

**Verified**: 14 loopback tests, nothing reaching a vendor, including run 43 replayed through
the real `NflverseDownloader.download` path — unmounted it raises the production error after 1
request, mounted it returns the frame after 3. Full `uv run pytest`, `ruff check`,
`ruff format --check` and strict `mypy` clean.

**Left open on purpose**: the capture job still has no nflverse cache (the build job caches per
UTC day, `docs/OPERATIONS.md` section 4) — extending it would cut vendor calls at the cost of an
earlier-in-the-day identity spine, which is a freshness decision of its own.

**The thing to watch next.** Because run 43 died in `capture`, `build` never ran, and
2026-09-15 is the **first** day `latest_snapshot_week` is non-empty. The
`Build the rest-of-season board` step was skipped on every run since the season opened (run 42,
2026-09-14: skipped) because ADR-079's opening-week window was still open. It has now closed.
The step is covered by fixtures and `test_ros_production.py` but has never run against the real
store, so the next successful refresh is its first production exercise.

## What the in-season board gate changed (2026-09-15, ADR-084)

**Root cause, in one line: the verifier asked for no view and assumed it would get the Tier
Board.** `view` defaults to `auto`, and `auto` resolves to `tiers` before kickoff and `ros`
after it (`web/src/data/state.ts`) — deliberately, so one shared link is correct in both modes.
`verify-real-build.mjs` navigated to `?tiers=…` with no `view`, which meant "the Tier Board"
for exactly as long as the season had not started. Run 44 ran the whole file against the ROS
board and reported 82 failures on a correct page: no column it looked for existed, so 0 of 40
tier rows, 25 missing chart marks (the ROS view draws no chart) and 57 missing badges (the ROS
table carries a `Current status` column instead).

**Fourth instance of one species in this repository**, three of them already against this same
script: ADR-052's two and ADR-082's. The rule is unchanged — *a verification check must assert
the contract, not the day's data* — and an omitted parameter is the worst form of it, because
while the two boards resolved to the same thing the check **passed, for the wrong reason**.

| | before | after |
|---|---|---|
| the draft-board navigations | no `view` parameter | `view=tiers`, named |
| what `auto` opens | never checked | asserted against whether `ros_tiers.json` was published |
| the ROS board | **no pre-deploy gate compared it with its artifact** | rank, name, Exp VORP, P25–P75, Rem FP, Rem G, Uncertainty, Current status, row by row |
| `verify:board` in CI | 2 builds, both draft-mode | 5 builds: root, matured, in-season, and both ADR-079 windows |
| sibling scripts | `presets`/`csv`/`live` carried the same assumption | all three name their view |

**Why no local gate caught it**: `web/dist-in-season` has been built by `globalSetup` since
Phase 12 and `npm run e2e` uses it — but `verify:board` ran against two draft-mode builds only.
The fixture that reproduces this failure was on disk in every CI run for weeks with nothing
aimed at it. ADR-082's finding was *the fixture expressed the shape and not the state*; this is
one turn further out — **the fixture expressed the state and no gate was aimed at it**.

**Verified**: the pre-fix script on `web/dist-in-season` reproduces production exactly (22
failures, same opening line); all five builds pass after; three negative controls fire — a
moved `ros_expected_vorp`, an invented `current_status`, and an in-season bundle served to a
draft-mode build. `npm run e2e`, lint, typecheck, `npm run test -- --run` and `uv run pytest`
all pass.

**Left open on purpose**: `verify-presets.mjs` counts any console error as noise, and a
pre-kickoff build legitimately 404s the optional `ros_build_metadata.json`, so it reports noise
failures against a correct draft build. Pre-existing, orthogonal, not in `ci.yml`.

**What this closes.** The rest-of-season board has now built in production (run 44 produced
`ros_tiers.json`, `inseason_opportunity.json` and `ros_build_metadata.json`), so ADR-079's
opening-week window is behind us and the in-season product is live. The two boards will not be
the same board again until next preseason, which is exactly why the gate now names which one it
means.

## What the in-season presentation pass changed (2026-09-15, ADR-085)

**Root cause, in one line: the gates check whether numbers are right and cannot see whether a
board is there.** `verify:board` compared the rest-of-season table against its own bytes and
agreed; Playwright was green; axe found nothing; the artifacts validated; every ROS value was
correct to the digit. All four defects were visible in a screenshot and invisible to all of it.
That is Phase 12's own finding — four UI defects the screenshots caught that the tests did not —
one phase later and one level up: it is not enough to picture the things a test can check.

| | before | after |
|---|---|---|
| ROS view | a legend and a facts strip where the board should be | artboard 2a/2b, the *same component*, over `ros_vorp_*` |
| Opportunity view | no chart; a bare `<table>` | a two-track chart; the Tier table's construction |
| current status | a column of `ACT` on both boards | a mark on the name, only for a noteworthy code |
| player card in season | `03 Draft market` — an FFC ADP in week 1 | `03 In-season usage` — production, workload, roster moves |
| board preamble | 4 disclosure paragraphs + a 3-sentence note | 1 sentence + a `details` whose summary is the contractual one |
| a11y scans | neither in-season board had ever been scanned | 4 new scans + a roving-focus check + 2 new reflow paths |

**Three decisions inside it are load-bearing and should not be undone casually.**

1. **`TierBoard` is generic and deliberately lossy.** It takes a `BoardMark` — rank, five
   quantiles, badges, a label — and a `BoardAxis` carrying every string it prints, and never
   learns which board it is drawing. ADR-071 forbids the preseason and rest-of-season
   quantities meeting; a chart that knew which it had would be one coercion away from letting
   them. A future board wanting the 2a/2b treatment writes an adapter, not a chart.
2. **The Opportunity chart draws two tracks and can never draw one.** Two zeros, two tick
   strips, a border between them. The moves track is symmetric about zero and bounded by
   `movesBound` — the 85th percentile of non-zero counts, the same rule and reason as the Draft
   Rail's `railBound` — with a chevron where a count runs past it. Do not "simplify" this into
   one axis; the absence of a common unit is the product rule, not a layout problem.
3. **The card keys off the *view*, not the mode.** A row on the Tier Board is a draft-model row
   and its market comparison is the draft market, whatever month it is. Keying it off the mode
   gave the draft board an in-season card in November — caught by `verify:board` on the
   in-season build, not by a test — and it also makes ADR-079's two lifecycle windows correct
   with no second condition.

**The status badge check is a contract now, not a cell comparison.** `verify-real-build.mjs`
asserts the badge exists exactly when `current_status` is a code the product treats as
noteworthy, and that its text is that code verbatim. `ACT`, `A01` and `DEV` produce nothing.
Both directions have a negative control, run and confirmed: an artifact code with no badge
rendered, and a badge whose artifact code is the ordinary one.

**Verified**: `npm run lint` 0 errors / 4 warnings (3 pre-existing TanStack + 1 on the new
table, ADR-048's category), `npm run typecheck` clean, `npm run test -- --run` **348** passed,
`npm run e2e` **117** passed across chromium/mobile/a11y, `npm run verify:board` against all
**five** builds with zero disagreements, `uv run pytest` clean, and 54 screens captured in
`docs/visual-qa/2026-09-15-inseason-ui/`.

**Left open on purpose**: the Opportunity Board has no position filter of its own beyond the
global one, and no "surfaced only" view. Both are product scope rather than presentation, and
neither was asked for.

## What the card-meters pass changed (2026-09-15, ADR-086)

**Root cause, in one line: every gate checks whether a number is right and none checks whether
it can be read.** One turn past ADR-085's own finding, which was that a suite checking whether
numbers are right cannot see whether a board is there. A board can be there, and every number
on it can be correct, and a reader can still have no idea what any of them mean.

| | before | after |
|---|---|---|
| `ROS uncertainty` | `47.3` | `47.3`, plus `P25 – P75 width` and `6th widest of 7 WRs` on a strip showing where that sits |
| the two ranks | three tiles: `4`, `+3`, `1` | the same three tiles, above a rail drawing both on the **board's own depth** |
| production so far | `Points per game 14.3` | the same tile, above `Scored so far 14.3` against `Projected ahead 14.1` on one axis |
| snap / target share | a bare percentage | the same tile, plus a place among the position's published rows |
| the card's moves strip | scaled to `max(adds, drops)` for that one player | the board's own `movesBound`, with the bound named in the caption |
| cohort population | — | the **published block**, never the reader's filter |

**Four things a future session should not re-derive.**

1. **A cohort reading is a description of an artifact, not a new quantity.** A rank among the
   published rows of one artifact is arithmetic over those rows, which is what makes it legal
   under `AGENTS.md` section 11. It is not a model output and must never be presented as one.
2. **The pace comparison is legitimate because of `ros_label_v1`.** That rule decomposes the
   target into remaining games, remaining points *per appearance*, and their product — so a
   projected rate is a quantity the model is built on and `points_per_game_to_date` is the same
   quantity before the cutoff. One unit either side of the cutoff is the whole justification for
   one shared axis, and it is the exact condition the Opportunity Board fails. The card says it
   divided two published totals and never calls the ratio an expectation.
3. **There is no luck score and there should not be one.** The owner asked about a "lucky
   meter". A *number* would be manufactured: a rank move, a pace gap and an add count have no
   shared unit, and averaging them would produce the most confident-looking figure on the page.
   The readings sit side by side instead.
4. **The genuine luck metric is a data-contract change, not a frontend one, and it has a
   licence question.** `points_over_expected_per_game_to_date` already exists in `ros_core_v1`
   (`docs/ROS_FEATURE_DICTIONARY.md`) and is not published. Publishing it touches the schema,
   the validator, the CSV and the goldens — and ffopportunity's expected-points data is
   **CC-BY-SA 4.0** (`docs/SECURITY_LICENSE.md` §8), so putting a derived per-player
   expected-points figure on a public artifact raises the same share-alike question backlog
   item 8 records against FTN. ADR-086 records it as the next decision to take and does not
   take it.

**Fifth instance of the fixture species** (ADR-081, ADR-082, ADR-084, ADR-085):
`snap_share_last3` was `0.72` on every fixture row, so any cohort reading over it could only
say "1st of 6"; every row carried a `preseason_fair_rank`, so the rookie the preseason board
never held — the case a rank-move rail most needs to get right — had nothing aimed at it. The
fixture now carries a breakout with a null preseason rank scoring at twice the model's
projected rate, a player the model expects to improve, varied usage shares, and a row whose
shares the feed never published.

**Verified**: `npm run lint` 0 errors / 4 pre-existing warnings, `npm run typecheck` clean,
`npm run test -- --run` **403** passed (up from 348: 22 cohort-statistics tests, 15 new
in-season derivation tests, 16 card tests), `npm run e2e` **124** passed across chromium/mobile/a11y including two new axe scans and
a 320px reflow check that opens a card rather than only a page, `npm run verify:board` against
all **five** builds with zero disagreements, `uv run ruff check`, `ruff format --check`, strict
`mypy` and `uv run pytest` clean, and 60 screens in `docs/visual-qa/2026-09-15-card-meters/`.

**No Python file changed. No model, artifact, schema, feature, rank, tier, count or CSV column
changed.**

**One toolchain change, and why.** `vite.config.ts` sets `testTimeout`/`hookTimeout` to 15s,
above Vitest's 5s default. Many of these tests render the whole App into jsdom and wait for an
artifact load; one takes about a second idle and several times that with four workers competing,
so the default was already marginal and this pass's three new files tipped it — the same tests
passed file-by-file and timed out in the full run. No assertion was weakened, and the tests
whose failure mode is a hang do not exist here: a wrong assertion throws from `getBy*` at once.

**Left open on purpose**: the cohort is position-scoped and has no second population — a reader
cannot ask "against every RB the model rates in my league's starting range" — and the meters
appear on the in-season card only, not on the draft one. Both are product scope rather than
presentation and neither was asked for.

## What the card portrait changed (2026-09-16, ADR-087)

**Root cause of the work, in one line: the owner asked for a scrape and the repository already
had the answer.** He suggested ESPN's public API, `espn-api`, or a community gist, and expected
an ad-hoc EDA pass. `4429795` in his example URL is Jahmyr Gibbs' **nflverse `espn_id`** —
`espn_id_via_nflverse_rosters`, the primary market identity bridge ADR-019 named, already read
off the roster, already cross-checked against the `ff_playerids` mirror with any disagreeing row
rejected whole, and already on every `CanonicalPlayer`. No ESPN endpoint is called by anything.

| | before | after |
|---|---|---|
| cross-origin requests | **zero**, enforced by a test | one, one host, on opening a card |
| the crosswalk | in the registry, unpublished | `player_headshots.json`, a versioned artifact |
| the address | — | published and validated, not assembled in the bundle |
| the boundary guard | three hand-copied `beforeEach` blocks | one module, one allowance, negative-controlled |
| a card with no picture | — | the same frame, a monogram, no layout shift |

**Five things a future session should not re-derive.**

1. **`espn_id` is already ours and it is 99% covered where it matters.** 793/925 core rows on
   the 2026 roster (85.7%); 494/499 of the rows nflverse reports active (99.0%). The misses are
   `CUT`, `DEV` and `RES` players a fantasy board does not publish. Do not write a scrape, and
   do not reach for the `ff_playerids` mirror — it publishes no licence, Phase 10 recorded that
   the question it raises was never reached, and the roster alone carries the bridge.
2. **The published `image_url` is redundant with `provider_player_id` on purpose.** It makes
   the one reachable host a property the *build* validates rather than a string in a JavaScript
   bundle. It also makes `artifact.headshot_url_disagrees_with_id` possible, and that is the
   only check that can catch one player's id beside another player's picture — the schema's
   pattern cannot, because both strings are well-formed addresses on the right host.
3. **Hotlinking was chosen over vendoring on *rights*, not on convenience,** and that is the
   opposite trade from the fonts. The OFL grants redistribution explicitly, so vendoring the
   typefaces is the safer option; the owner's ESPN permission is "public and freely accessible
   with attribution", and copying several hundred photographs into a public repository is
   redistribution. If this is ever reconsidered, reconsider it as a rights question.
4. **The asymmetry in the cross-artifact check is the contract.** A board row with no portrait
   is ordinary and is reported as coverage; a portrait with no board row is critical. And there
   is deliberately **no coverage floor** anywhere: a gate that could stop a deploy over a
   missing picture could take the whole board down for a cosmetic reason.
5. **No test in this repository fetches a real portrait, and `verify-real-build` blocks the
   host outright.** A gate standing between a build and the deployed site may not go red
   because somebody else's image server was slow. `capture-screens` is the one exception and
   serves a drawn silhouette; the faces in `docs/visual-qa/2026-09-16-card-portrait/` are not
   faces, and the REVIEW there says so first.

**Sixth instance of the fixture/screenshot species** (ADR-081, ADR-082, ADR-084, ADR-085,
ADR-086): two defects that no test failed on and the first capture made obvious. The bottom-right
corner tick was buried under the fade, because a `::after` on the frame is the last child in
paint order; and the monogram would have shown **through** every transparent cut-out, because it
was hidden on having a URL rather than on a picture having painted. The component has three
states now, not two.

**Verified**: `uv run ruff check`, `ruff format --check`, strict `mypy` (155 files),
`uv run pytest`, `npm run lint` (0 errors, 4 pre-existing warnings), `npm run typecheck`,
`npm run test -- --run`, `npm run e2e` **129** passed, `npm run verify:board` with zero
disagreements, and 64 screens in `docs/visual-qa/2026-09-16-card-portrait/`.

**No model, feature, projection, rank, tier, VORP, ADP, arbitrage score or CSV column changed.**
No existing record schema moved. `build_metadata` gained one optional block and the envelope
gained one artifact name; both are additive.

**Left open on purpose**: no portrait on any board row (300 rows would be 300 third-party
requests for decoration), and no second provider — `provider` is an enum of one because adding
one is a rights decision, not a config change.

## What Pick of the Week changed (2026-09-18, ADR-088)

**Root cause of the work, in one line: the obvious availability signal does not exist, and the
one this project has is better than a substitute usually is.** The owner asked for a rostered
percentage. Sleeper documents no ownership field anywhere — `/players/nfl` has none in its
recorded schema and both trending endpoints return a bare `{player_id, count}` list.
FantasyPros publishes `player_owned_avg`/`_espn`/`_yahoo` and is `benchmark_only` (ADR-014), so
it may not reach a public artifact *whatever key we hold* — and the provisioned key is
free-tier anyway (ADR-080). ESPN publishes `percentOwned` and is `disabled` in the registry.
Sampling public leagues is a scrape at a volume `AGENTS.md` §5 forbids.

**What replaced it is the owner's own fallback, and the reason it works is worth keeping.** A
roster that added a player *did not have him*. So an add count is a lower bound on rosters that
did not hold him, in transactions — and a player rostered in 99% of leagues cannot post a large
one, because at most 1% are in a position to add him at all. **The owner's example is excluded
by construction rather than by a tuned threshold.** What it cannot do is recover the level:
"38% rostered" is not derivable in any direction, so nothing in the feature prints a
percentage, and two tests fail on any sentence that reads as one.

| | |
|---|---|
| Rule | `potw_selection_v1` — six boolean gates, then one ordering |
| Gate | behaviour: evidence exists, volume over the position's own median, `net_add_count > 0` |
| Gate | playability: not `long_absence`, no severe roster code, `ros_expected_vorp > 0` |
| Ordering | `ros_expected_vorp` desc, tie-broken on `ros_fair_rank` then `player_id` |
| Sets | set *k* = the *k*-th eligible at each position, capped at 5, in the URL as `set` |
| Published | **nothing** — no artifact, no schema, no Python file changed |
| New files | `web/src/data/potw.ts`, `web/src/app/PotwView.tsx`, two test files |

**Five things a future session should not re-derive.**

1. **Behaviour gates; the intrinsic model orders. That is not a new rule.** It is the
   Opportunity Board's own rule — behaviour decides visibility and never a value — applied one
   level up, to a *selection* instead of a row. It is what keeps the feature inside
   `AGENTS.md` §10's ban on blending an add count with a VORP, and the ban is asserted
   **behaviourally** rather than by reading the comparator: hold the adds equal and the winner
   follows the VORP; multiply one candidate's adds two-hundred-fold and the winner does not
   move. A weighting of any size fails the second.
2. **`ros_expected_vorp > 0` is the replacement rule, not a threshold somebody picked.** The
   in-season replacement interpretation is `rostered_depth` (ADR-071) — *the best unrostered
   player* — so a remaining VORP at or below zero is the model stating in its own units that
   the player is no better than what is already on the wire. "Add him" and "he is not worth
   more than the wire" cannot both be true. This alignment is a gift of ADR-071 and should not
   be loosened without noticing what it costs.
3. **The bar is a population median, per position, and printed.** Sleeper's feed is a top-100
   list whose absolute counts scale with how many leagues exist that season, so a constant
   would mean something different next August; and one cross-position bar would be a bar on
   running backs and receivers only. Under three non-zero counts there is no distribution, so
   it falls back to "the feed saw him" and the card says which case it is in.
4. **`preseason_fair_rank` is context and was rejected as a gate.** It is the closest published
   answer to "was he drafted", and a clause on it would have excluded a star who was
   mass-dropped during an absence and is being re-added — who is a genuine waiver target. It
   also would have needed a drafted-depth constant the frontend does not have, because the
   roster shape in `config/league-defaults.yaml` reaches no published artifact.
5. **No `potw.json`, on purpose.** The selection computes no player value; every number a card
   prints is copied from `inseason_opportunity` or `ros_tiers`. That makes it arithmetic over
   published rows in exactly the sense ADR-086 licensed for the card's cohort readings, and it
   lives in `data/` beside them.

**Three defects the screenshots caught that the tests did not** — sixth, seventh and eighth
instances of the species ADR-081 named, and the first of them was caught by a *check* rather
than by looking:

1. **3px of horizontal scroll at 320px, from a heading.** `.section-head h2` was `flex: none`,
   which held for as long as every section title fitted. "Pick of the Week — through week 8"
   does not, and an unshrinkable flex item overflows in silence. `flex: 0 1 auto`; shrinking
   engages only on a line that overflows, so no existing heading moved.
2. **A third of each card empty, and a portrait stretched into a sliver when it was filled.**
   A card body three times taller than a portrait's ratio leaves dead space, and
   `object-fit: cover` crops what it cannot fit. The portrait spans the readouts and the
   rationale and stops there.
3. **A hole in the three-tile row.** `.readout-grid > .readout:last-child:nth-child(4n + 3)`
   spans two columns, right in a four-column grid and wrong in a three-column one.

**The mock-up was read as a claim to check, not a string to copy** — Phase 9A's finding about
the design source, applied to a supplied mock-up. Three of its readouts have no source in this
product and each was replaced rather than faked: `38% ROSTERED` → the add count with its bar;
`▲ +26% LAST 3 GAMES` → net roster moves over the one declared window, labelled a direction and
not a trend; `MATCHUP vs IND` → the rest-of-season value with its position-cohort reading. The
`ADD MOMENTUM` sparkline is the one that is a *data* gap rather than a rights gap and is in the
backlog below.

**The portrait rule was extended once and bounded.** ADR-087 ends with "no portrait on any
board row". That stands: this is not a board but at most four cards on a tab a reader opened.
Only the visible set is in the DOM, so cycling replaces four requests rather than accumulating
twenty, and `PlayerPortrait` is reused unchanged so the published address, the `no-referrer`
policy and the monogram fallback all come along.

**A pre-deploy gate now compares the picks with their artifact** (ADR-084's finding, applied to
the newest surface): every rendered number against the artifact's own, plus the four properties
the claim itself requires. **Negative-controlled four ways and all four fire.** It deliberately
does **not** recompute the floor or the ordering — a rule restated in its own checker gives a
build two implementations that can disagree, which Phase 9B already paid for once.

**Verified**: `npm run lint` 0 errors / 4 pre-existing warnings, `npm run typecheck` clean,
`npm run test -- --run` **476** passed (up from 429: 31 engine tests, 16 view tests),
`npm run e2e` **140** passed across chromium/mobile/a11y including four new axe scans and two
new 320px reflow paths, `npm run verify:board` against every build with zero disagreements,
`npm run build` clean, `uv run ruff check`, `ruff format --check`, strict `mypy` and
`uv run pytest` clean, and 64 screens in `docs/visual-qa/2026-09-18-potw/`.

**No model, feature, projection, rank, tier, VORP, ADP, arbitrage score, schema or CSV column
changed. No Python file changed.**

**Left open on purpose**: no real add/drop momentum — the retained store holds a daily
behaviour snapshot since the season opened and nothing publishes a series over them; no CSV
export, because the Opportunity Board exports the same rows in full; and the picks are not
available in draft mode, because there is no wire to be a target on before the season starts.

## What add momentum changed (2026-09-19, ADR-089)

**Root cause of the work, in one line: the store was always holding this and only one reader
ever asked for it.** `read_behavior_capture` resolves `latest_key`, so nine days of retained
add/drop observations reached the published board as a single 24-hour number per player. The
market side had built the same machinery twice — a trailing-window read, a frozen slope, a
published series and a chart — and behaviour had none of the four. Nothing was blocked, no
source was added and no rights question was reached.

| | before | after |
|---|---|---|
| retained window | appended daily, read by nothing beyond the newest key | `behavior/history.py`, the trailing window every build reads |
| the statistic | none | `behavior_trend_v1` — OLS slope of `add_count` on days elapsed |
| minimum to state a direction | — | **two observations**, with the span printed beside every one |
| published series | none | `behavior_trend_series.json`, one record per player |
| PotW's fourth readout | the mockup's one unsourced element | the sparkline it asked for |
| a day the feed skipped a player | — | no point, a gap mark, and a stated ceiling |

**Five things a future session should not re-derive.**

1. **Two observations is a feature, not a tolerance.** `phase5_trend_v1` refuses below three
   observation days spanning three days, which is right for an ADP and wrong for an add count:
   one moves slowly and the other moves in hours, and a waiver edge is gone by the time a
   three-day bar admits it. What pays for the shorter bar is that **`span_days` is a required
   field and no surface may print a direction without it** — `+320/day` always appears beside
   `over 2 days`. If a later session wants to raise `min_observations`, the question to ask is
   whether the span is still being printed, because that is what the bound stands in for.
2. **The sign is not negated and must not be "fixed" to match the market module.** A falling
   ADP means a player is getting more expensive, which is why `phase5_trend_v1` negates; a
   bigger add count is straightforwardly more interest, so positive means rising.
3. **An absence is not a zero.** The feed is a top-100 list, so a day the player sat outside it
   is an unknown count. It produces no point, `snapshots_in_window` makes the gap visible and
   `request_limit` gives it a ceiling. The one place a zero *is* right: a player in the top 100
   adds and outside the top 100 drops was reported on that day, so the union is taken per
   capture rather than per feed.
4. **`--dist` alone cannot negative-control `verify:board`.** The gate compares the rendered
   page with the bytes that page was served, so corrupting an artifact inside the dist corrupts
   both sides and the check correctly agrees — which reads exactly like an inert check. Controls
   must corrupt the *checker's* copy: `--dist <clean> --data <corrupted>`. Five were run that
   way and all five fire: a moved slope, a dropped point, a nulled direction, an invented gap
   and a deleted series.
5. **Nothing the board publishes moved, and that is asserted rather than intended.** The
   Opportunity Board's counts still come from the newest capture. `test_behavior_history.py`
   proves a week-deep store and a one-snapshot store resolve byte-identical behaviour signals,
   *and* that the two histories differ — so the invariance is not vacuous.

**The fixture carries six states and the frontend fixture a seventh.** A full rising window, a
two-point one, a single observation, a gap, a falling count, and a board player with no series
at all; plus, in `web/tests/fixtures/artifacts.ts`, a window that is genuinely only two
snapshots deep — what the site looks like the week a season opens, which a single seven-snapshot
bundle cannot express. Built against the six recorded instances of that species rather than
after joining them.

**The first production refresh on this code failed, and the fix is one line** (run 54,
2026-09-19). `validate-artifacts` raised
`build_metadata.build_id_mismatch: behavior_trend_series carries a different build_id from
build_metadata` on a build whose numbers were all correct. `daily-refresh` runs two builds into
one directory under two build ids, and `_IN_SEASON_ARTIFACTS` in `artifacts/validate.py` is the
one place that says which artifact belongs to which bundle. The new artifact is written by
`run_ros_build` and was not in that set, so it was compared against the *draft* bundle — and,
in the same stroke, silently skipped by the ROS check that should have covered it.

**No local gate could catch it, and that is the durable part.** The fixture build emits every
artifact in one pass under **one** build id, so draft and in-season trivially agree there and a
misfiled artifact is invisible. `tests/contract/test_two_bundle_validation.py` builds the
two-bundle shape production actually has; a fifth test reads the ROS build's published
artifacts off `pipeline/ros.py` and compares them with the membership list, so the *next*
in-season artifact fails on a unit test instead of three minutes into a refresh.

**And a trap inside the test, worth more than the fix.** Its first version built its fixture by
iterating `_IN_SEASON_ARTIFACTS` — the set under test — so reverting the fix also stopped the
fixture re-stamping the missing artifact, and the test written to reproduce the production
failure **passed on the broken code**. A fixture derived from the thing it is testing asserts
its own assumptions. It derives from the pipeline now, and the revert was re-run to confirm it
goes red with production's exact message.

**Production was never at risk.** ADR-050's job graph: `validate` failed, every later step
skipped including the Pages upload, `deploy` was skipped, the previous site stayed live. The
capture job had already committed, so the day's behaviour snapshot is in the store and the
history is not short a day.

**One defect the capture caught that no test failed on.** A single observation rendered as a
**full-width bar** — the picture of maximum momentum, beside text correctly saying there was no
direction yet. `flex: 1 1 0` gives one bar the whole strip and every assertion about the
reading's text passed, because the text was right. Capped at 20px; a short series now looks
short. Ninth instance of the species, and the second time a capture has been the only thing
that could see it.

**Verified**: `uv run ruff check`, `ruff format --check` (250 files), strict `mypy` (157 files)
and `uv run pytest` **1,523** passed clean; `ffdraft validate-artifacts` 0 critical / 0 warning;
`npm run lint` 0 errors / 4 pre-existing warnings, `npm run typecheck` clean,
`npm run test -- --run` **497** passed (up from 480), `npm run e2e` **140** passed across
chromium/mobile/a11y, `npm run build` clean, `npm run verify:board` with **zero disagreements
against all six builds**, and 73 screens in `docs/visual-qa/2026-09-19-momentum/`.

**No model, feature, projection, rank, tier, VORP, ADP, arbitrage score or existing schema
changed.** `ros_build_metadata` gained one optional block inside `behavior`, and the artifact
envelope gained one name; both additive.

**Left open on purpose**: the momentum strip is on Pick of the Week only — the player card and
the Opportunity Board carry the same counts and could carry the same reading, and neither was
asked for; and the series is not exported, because the Opportunity Board's CSV already carries
the day's counts.
## 2026-09-19 — A snapshot is a run, not a day (ADR-090)

**The refresh after the bundle fix cleared `validate-artifacts` and stopped one step later, at
`verify:board`**, on four cards at once:

    Dalton Kincaid: momentum strip drew 12 bar(s), artifact publishes 15 observation(s)

`BehaviorSparkline` held `const MAX_BARS = 12` and drew `points.slice(-MAX_BARS)`. The check was
right and the component was wrong, and the number that made them disagree was **fifteen**.

**Why fifteen, when the window is seven days.** Because a snapshot is a `daily-refresh` run and
not a day. The schedule is daily plus a second run on Tuesdays; the week ending 2026-09-19 held
sixteen runs — five of them inside eight hours of one afternoon — because `workflow_dispatch` is
how this repository gets deployed and there had been a lot of deploying. The Python side had
anticipated this exactly: `compute_behavior_trends` fits on **elapsed days** rather than sample
index and already publishes `observation_days` beside `observations`. The frontend had not, the
fixtures had not, and the two agreed with each other.

**The fix: no cap, anywhere.** A cap looks like a legible-width guard and is not one, because
nothing else in the panel truncates — the slope, the span, the gap count and the bar scale are
all measured over the whole window, and `behavior_trend_v1` is the artifact's rule rather than
the component's, so a shortened strip cannot restate any of them for the stretch it drew. It
does not shorten the reading; it makes the picture describe a different window from the numbers
beside it, and silently rescales the y-axis against a peak the cap can push off-screen.

**Width was never the constraint it looked like.** Measured on the built page: the narrowest
strip is 261px at 320px, and `min-width: 2px` with a 2px gap fits **65 bars** before anything
overflows — a seven-day window reaches that at ~9.4 runs a day for a week. At fifteen the bars
are 15–20px at every breakpoint and page overflow is 0px at 1440/1024/768/420/320.

**Eleventh instance of the species, and the fix is in the fixture first.** Both fixtures held
`FIXTURE_BEHAVIOR_SNAPSHOTS = 7`, one per calendar day, so **no fixture in the repository could
reach the cap** and `momentum.test.tsx`'s "draws one bar per retained snapshot and no more" ran
only against the two-point `young` case. Both now build from `daily-refresh`'s own run history
for the week ending 2026-09-19 — `167, 151, 127, 100, 99, 97, 95, 89, 79, 73, 55, 31, 26, 7, 0`
hours before the anchor. Three things are true of a fixture here for the first time:
`observations` (15) differs from `observation_days` (8); a two-point window spans **seven hours**
rather than a day, which is the only case that drives `spanLabel`'s hours branch through a
rendered card; and the counts walk per day elapsed rather than per sample, so five captures in an
afternoon read as an afternoon's drift (`548, 550, 553, 557` in the goldens) instead of five
days of it.

**Controls run, both directions.** The fixture change alone against the unmodified component
reproduces production's message on a local build. Restoring `slice(-12)` fails the new vitest
case with `expected …(12) to have a length of 15 but got 12`; reverting the fixture to one
snapshot per day fails all three new Python guards, naming what each one stops testing. A
corrupted checker copy (`--dist` clean, `--data` corrupted, per ADR-089) fires the bar-count and
gap checks together.

**One note from the capture that is not a defect.** A fifteen-bar window reads flatter than a
seven-bar one at the same slope, because the bar scale is zero-based (ADR-086) and more samples
over one span make a smoother picture: Bijan Robinson's 437→715 window is 69%→100% of peak, about
11px of rise across 34px. Scaling to the series' own minimum would make every small move look
dramatic, so the zero base stays.

**Verified**: `ruff check`, `ruff format --check` (251 files), strict `mypy` (157 files) clean;
`uv run pytest` **1,526** passed (3 new guards); `ffdraft validate-artifacts` 0 critical /
0 warning; `npm run lint` 0 errors / 4 pre-existing warnings; `npm run typecheck` clean;
`npm run test -- --run` **500** passed (up from 497); `npm run e2e` **140** passed;
`npm run build` clean; `npm run verify:board` zero failures; 73 screens captured and
inspected, the nine Pick of the Week ones committed to
`docs/visual-qa/2026-09-19-momentum-window/` with the strips read at 3× — the rest are
unchanged from `2026-09-19-momentum/` and the PNGs are not byte-deterministic, so a second
full set is 15MB of diff nobody can read.

**No rule, model, feature, schema or contract changed.** `behavior_trend_v1` is untouched —
same window, same `min_observations: 2`, same sign convention, same fields — so no sealed season
is spent (ADR-078). The only published bytes that move are the committed goldens.

## What the signal layer changed (2026-09-22, ADR-091)

**The question.** A manager deciding a waiver claim asks whether a role is expanding, whether
snaps rose before the box score did, whether scoring leans on touchdowns, and who he plays next.
The product answered only "is the wire adding him" (ADR-088/089). The six concepts are kept
separate on the page and in the data — rest-of-season value (model), observed role, opportunity
quality, efficiency, next game (context), market behaviour — and there is no blended score.

**What publishes now** (both written by `run_ros_build` after the boards, both in
`_IN_SEASON_ARTIFACTS`, neither with a CSV):

- `player_usage.json` — `usage_signals_v1`: per horizon week, a status (`played`/`bye`/
  `did_not_play`), snap/target/carry/air-yards share, targets, carries, pass attempts and
  points per preset; per role metric a `role_change_v1` reading (latest appearance vs the
  average of earlier ones; min one earlier game; change = difference of the published rounded
  halves; null, never a fallback); points from TDs (null below 10 points) and pass EPA per
  dropback (null below 20 dropbacks). An appearance is a stats row **or** an offensive snap —
  wider than the ROS panel's "played", on purpose, and documented.
- `team_matchups.json` — `next_game_v1`: each team's earliest horizon game not yet kicked off,
  with rest, roof, neutral flag, and the spread and total from the team's own side plus both
  implied scores. **Context only**; the forbidden-feature guard refuses sportsbook tokens.

**Facts a later session should not re-derive** (probed live 2026-09-22):

- nflverse's `air_yards_share` uses a different denominator (up to 9 points off a pooled
  recomputation); ours is pooled from `receiving_air_yards`. `target_share` matches exactly.
- `spread_line` is positive for a **home** favourite (dictionary, and 31/31 lined games agree
  with the moneyline favourite). Lines are posted about two weeks ahead (weeks 3–4 at week 2).
  `temp`/`wind` are null for every unplayed game, so weather is not publishable.
- 6 of 818 skill rows fail the `pfr_id` snap bridge in weeks 1–2; those weeks publish a null
  snap share, drawn as "played, no value".
- `load_injuries(2026)` is live (433 rows); the registry note saying otherwise was stale and is
  corrected. Its point-in-time behaviour is still unprobed.

**Real build, 2026-09-22.** `ffdraft build-ros --season 2026 --as-of 2026-09-22T16:00:00Z`
on live data: quality gate pass, 0 critical, three known warnings (tier stability,
convergence, behaviour unavailable because the private store was not reachable here);
`validate-artifacts` 0/0; 588 usage records, 32 team matchups, all 32 with posted lines;
`verify:board` zero disagreements. Readings it produced: Emanuel Wilson snap 6%→41%, carry
9%→53%; Aaron Jones Sr. snap 46%→81%, carry 35%→82%; Josh Allen pass EPA +0.46 per dropback,
3rd of 33 QBs. Payload 1.36 MB at week 2, projecting to ~2.6 MB by week 17.

**Surfaces.** The card's in-season section reads: roster-moves headline → *Role, week by week*
(position-aware rails with the points rail on one week axis) → *Production so far* → cohort
strip → *Next game* (context) → roster moves → add momentum (newly on the card). Pick of the
Week's two-share tile row became an evidence row (Role · observed / Production / Next game ·
context). Two pre-existing card defects fixed on the way: a card for a player the draft board
never held was headed "Player", and a surfaced player got the draft-market card in season.

**What did not change.** `ros_core_v1`, `intrinsic_core_v1`, both models, every tier, every
projection, and `potw_selection_v1`. No sealed season is spent (ADR-078). ffopportunity feeds
nothing published.

**Degradation.** A missing context column is a warning that nulls its field; a failure anywhere
in the signal layer is `ros.player_usage_failed` / `ros.team_matchups_failed` and the boards
publish without it. `verify:board` runs on an `in-season-no-signals` fixture build in CI.

**Verified**: `ruff check`, `ruff format --check`, strict `mypy` (161 files) clean;
`uv run pytest` **1,574** passed; `ffdraft validate-artifacts` 0 critical / 0 warning;
`npm run lint` 0 errors / 4 pre-existing warnings; `typecheck` clean; vitest **528**;
`npm run e2e` **140**; `npm run build` clean; `verify:board` zero failures on eight builds
(dist, matured, in-season, in-season-no-signals, in-season-no-behavior, awaiting-first-week,
season-complete, and the real week-2 build); six negative controls on the new gate checks fire.
Screens in `docs/visual-qa/2026-09-22-in-season-signals/` (fixture 48–80, real-01–06).

## What the Opportunity Board pass changed (2026-09-23, ADR-092)

**The asymmetry.** The card and Pick of the Week understood role, momentum and the next game;
the board a manager scans five hundred players on printed ROS value, adds, drops and a
three-week snap share that is a constant for every quarterback. Now the board is the triage
surface and the card is where the evidence lives. There is still no score of any kind.

**What is on the board now** (every value a published field; nothing recomputed):

| reading | from | shown as |
|---|---|---|
| Role | `player_usage.role_changes[ROLE_METRICS_BY_POSITION[pos][0]]` | `SNAP 81% ▲ +34 pts` / `wk 8 vs 7 gms`; QB `PASS ATT 48 ▲ +20` |
| Add momentum | `behavior_trend_series.add_trend`, `span_days`, newest point | `▲ +55.0/day` / `over 7 days`; ended: muted, `over 10 hours · to Sep 16` |
| Next game | `team_matchups` for `signalTeam()` | `W9 vs ATL` / `27.5 implied`, `bye W9 · no line yet`; not sortable |

Filters: Role rising, Momentum rising (current window only), Surfaced — AND, canonical URL, a
row with no reading excluded and counted apart, an unavailable filter named and not applied.
Orderings: `momentum` (current → ended → none), `role` (categorical; sizes only within one
position, enforced in `compareRole`). The filtered export appends 18 flattened signal columns
with `*_reading` kinds and **no sportsbook number**; its 29 existing columns are unchanged.

**Facts a later session should not re-derive:**

- **An "ended" window is common.** On the live week-2 board 47 of 184 published slopes end
  before the latest snapshot (the feed carried the player earlier and not since). They are
  printed with the day they ended and never pass "Momentum rising". This is a presentation rule
  over two published fields, not a change to `behavior_trend_v1`.
- **The board's `add_count` is 0, not null, for a player outside the top 100** when the feed is
  up (`add_rank` is null). Pre-existing board contract; the board shows "not in feed" momentum
  beside it. Changing the count to null is an artifact-contract decision.
- **Two live records have `display_name: "None"`** (`gsis:00-0041326`, `gsis:00-0041436`) in
  `ros_tiers`, `inseason_opportunity` and `player_usage`. Pre-existing, pipeline-side.
- **The deployed site and the Actions artifact store are not reachable from this sandbox**
  (egress policy); the private store *is* readable through the GitHub API, file by file. A live
  build with behaviour is reproducible by fetching the seven days of
  `behavior/sleeper/2026/<key>/{manifest.json,behavior.normalized.json.gz}` into a local store
  and running `ffdraft build-ros --store <dir> --as-of <production anchor>`; the reader re-hashes
  every file against its manifest.
- `InSeasonBundle.has{Usage,Matchups,BehaviorSeries}` now mean *published* (non-null), not
  *non-empty*. `signalTeam()` is the one rule for which team's next game a player gets.

**Correction after merge (CI run 35843180505).** `Frontend end-to-end` failed the 1440px
no-sideways-scroll test by 8px on CI's Chromium; `daily-refresh` was green (it runs
`verify:board`, not the layout suite). The table had 1px of slack locally, and its density
rules (`.opp-sheet …`) lost to `table.sheet …` on specificity and never applied. Fixed by
allowing wraps at every width and selecting `table.sheet.opp-sheet …`; slack is now ≥ 241px
at 1024–1600px. **Fact to keep:** assert layout *margin* (`min-content` slack), not just "fits
here" — a table that fits by a pixel on one rasteriser overflows on another; and a component
override of `table.sheet thead th` must be at least `table.sheet.<class> thead th`.

**POTW-v2 observations** (for an owner decision, not acted on): QB and TE set-1 picks (Purdy,
Kincaid) have declining leading roles and falling momentum while eligible players at the same
positions are rising (Stroud ▲ +17 attempts, T. Ferguson ▲ +7 pts); Mahomes and Kelce have
rising role and momentum with strong ROS value and are below the add bar; Emanuel Wilson leads
the wire (2.58M adds, +265k/day, snap ▲ +35 pts) at ROS VORP −6.6; the RB pick plays at 16.8
implied, the board's lowest. Table in ADR-092.

**Verified**: `npm run lint` 0 errors / 4 pre-existing warnings; `typecheck` clean; vitest
**575** (24 files); `npm run e2e` **154**; `npm run build` clean; `verify:board` zero
disagreements on dist, matured, in-season, in-season-no-signals, in-season-no-behavior,
awaiting-first-week, season-complete and a live week-2 build with behaviour (507 opportunity
rows, 40 chart rows, 3 filters, 4 picks). Five source mutations each fail both `verify:board`
and vitest. No Python changed; `ruff check`, `ruff format --check` clean and `uv run pytest`
**1,574** passed. Screens:
`docs/visual-qa/2026-09-23-opportunity-signals/` (fixture 81–92, real-01–07).

## What the mobile fold changed (2026-09-23, ADR-093)

**Reachable, not resident.** The phone rule "controls stay reachable while the board scrolls" had
been implemented by keeping all four controls on screen, which cost 30% of the viewport. Now:

| 412×839 | before | after |
|---|---|---|
| sticky block while scrolling | 248px | 86px |
| Opportunity chart, first paint | y = 716 | y = 382 |
| Tier board chart, first paint | y = 518 | y = 356 |

**Facts a later session should not re-derive:**

- **The fold is CSS, keyed on the 767px sheet breakpoint.** `PanelToggle` rows are rendered at
  every width and are `display: none` above it; `.phone-panel[data-open="false"]` is hidden only
  below it. Do not move the branch into JS: the tree is the same at both widths (unlike the
  player card's sheet), and a CSS branch is why the first paint cannot be wrong and why desktop
  stayed byte-identical. `.phone-panel-contents` (`display: contents`) wraps existing controls
  without changing their layout.
- **Open/closed is not URL state** and resets on load. The settings row's state lives in the
  shell, the Options row's in `OpportunityView`.
- **A folded value must be on its row.** `settingsSummary()` and `opportunityOptionsSummary()`
  are the rule; a new folded control needs a summary item, or it becomes a filter a reader can
  forget is on. The Opportunity census line is deliberately outside every fold (ADR-092).
- **An absolutely positioned child escapes `overflow: hidden` unless the clipper is its
  containing block.** The screen-reader commas are `.visually-hidden` (absolute), so
  `.panel-toggle-summary` has `position: relative`. Without it a clipped row widened a 320px
  page by 164px. And a flex item's automatic minimum is its content, so `.section-actions` needs
  `min-width: 0` at phone width, or a `nowrap` summary sizes the row.
- **`getByRole(name)` is a substring match**, and the Options row's name now contains the active
  filter labels. Chip lookups use `exact: true`; a folded (hidden) chip is not returned by
  `getByRole` at all, so it is read by `.opp-filter[data-filter=…]`.
- **`page.mouse.wheel` does not wait for the scroll.** A measurement straight after it read
  the sticky block at its unscrolled position under load and passed alone. The fold's tests
  scroll with `window.scrollTo` and poll until the block is stuck (`scrollUntilStuck`).
- **The season-mode switch now lives inside `#board-settings`** on every width. Visually
  unchanged above 767px.
- **`verify:presets` against a fixture `dist` reports console 404s for every block**, identically
  on the parent commit. It expects a real build's full artifact set; CI does not run it on
  fixtures. Pre-existing, not a regression.

**Verified**: lint 0 errors / 4 pre-existing warnings; typecheck clean; vitest **584**; e2e
**175** (mobile project 85/85 at `--repeat-each=5`); ruff clean, pytest 1,574, exit 0;
`verify:board` zero failures on seven fixture builds; 106 screens with no overflow; five CSS
negative controls each fail their guard. Screens: `docs/visual-qa/2026-09-23-mobile-fold/`.

## Next action

**None that is a gate. V1.0.0 is released and the site is live and refreshing itself daily.**

**After ADR-094 merges, dispatch `daily-refresh`** (or read the next scheduled run): `Build the
arbitrage board` should print `arbitrage.market_cutoff` with `snapshots at or before
2026-09-09T03:59:59Z`, a snapshot key from 2026-09-08, `top_board_priced` passing, and the
deploy job should run. If the store holds no MFL or FFC snapshot at or before the anchor, the
build fails closed with `arbitrage.no_retained_snapshot`; that is a store gap, not a reason to
unpin.

**After ADR-093 merges:** open the deployed site on a phone and check that the sticky block is the
Settings row and the tabs, that the row names the preset in force, and that the Opportunity
Options row folds the orderings and chips while the census line stays.

**After ADR-092 merges:** open the deployed Opportunity Board and check that `verify:board` in the
daily refresh reports `oppRowsChecked` equal to the PPR/12 block size and `oppFiltersChecked: 3`.
**Around weeks 5–6:** the `role_change_v1` window checkpoint (ADR-092, "Deliberately not done")
and the opponent-strength question (`load_team_stats`) become answerable on real data.

**After ADR-091 merges, read the first daily refresh's summary for the signal layer**: confirm
no `ros.player_usage_failed` / `ros.team_matchups_failed` / `source_schema.missing_context_columns`
warning, that `verify:board` reports `signalCardsChecked: 4` and `signalPicksChecked` equal to
the pick count, and that `team_matchups.json` carries lines for the coming week. A team whose
next game has no posted line should read "No line posted yet" on its cards, never an even split.

The ordinary operating loop from here is `docs/OPERATIONS.md`: the daily refresh runs at 07:17 America/New_York, a failed gate leaves the previous site serving, and `live-smoke.yml` is the dispatch-only way to check the deployed site afterwards. Two standing operational chores, neither urgent: `MARKET_DATA_REPO_TOKEN` expires and needs a calendar reminder (section 5.3), and GitHub disables scheduled workflows in public repositories after long inactivity, which the daily capture no longer prevents because it commits to the *private data* repository (section 12).

**The post-V1 backlog is below, under "Post-V1 research backlog". None of it is a defect and none of it should be picked up as though it were a phase gate.** The two most valuable things a future session can do are unglamorous: keep the snapshot retention running, because a point-in-time price not captured today can never be reconstructed (ADR-010, ADR-038), and re-run `scripts/source_probe.py` before trusting any adapter after a few weeks have passed, because source-schema drift is detected rather than prevented.

## What the start/sit work changed — 2026-09-30 (ADR-096, ADR-097)

- **New package** `src/ffdraft/weekly/`: `frozen` (spec, rule, hash `692c1886548cde7f`),
  `context` (game and opponent, point in time), `dataset`, `baselines`, `model`, `evaluate`,
  `report`, `measure`, `injuries`, `distribution` (`quantile_distribution_v1`), `serve`,
  `card`, `cli` (`build-weekly-dataset`, `evaluate-weekly`, `train-weekly-production`,
  `weekly-model-card`).
- **Artifacts:** `weekly_projections.json` (`weekly_projection` 1.0, JSON only),
  `ros_build_metadata.weekly`, and `inseason_opportunity_record` 1.1 (`ros_vorp_p50`).
- **Frontend:** `web/src/data/startsit.ts` (arithmetic, golden-vector tested),
  `web/src/data/duel.ts` (the reading), `web/src/app/StartSitView.tsx` (lazy),
  `web/src/charts/OutcomeRidges.tsx`; URL state `duel`, `margin`.
- **Workflow:** `daily-refresh.yml` packages the weekly artifact when written and reports its
  week and count; `scripts/workflow_summary.py` prints every fact the refresh passes.
- **Data (git-ignored, reproducible):** `data/weekly/` from `build-weekly-dataset`; the
  lifecycle is in `docs/OPERATIONS.md` §16.7.
- **Caveats to carry forward:** the injury file's revision behaviour is unprobed (context
  only); margin σ omits kickers and defences (disclosed on the page); a roof with no earlier
  home game this season is read as open air.
- **Validation on the merged result (2026-09-30):** `pytest` **1,678 passed, 4 live deselected** (main: 1,585); `ruff check .` and
  `ruff format --check .` clean; `mypy` clean; fixture build 0 critical / 5 expected warnings
  and `validate-artifacts tests/fixtures/artifacts` 0/0; live `build-ros --season 2026` 0
  critical / 3 pre-existing warnings, standalone validation 0/0; `npm ci`, lint 0 errors (4
  pre-existing warnings), typecheck clean, vitest **627 passed**, build clean with no chunk warning,
  `npm run e2e` **197 passed** (chromium, mobile, a11y); `verify-board --dist` on the live-data
  site 0 failures, with its new Start/Sit section checking the deck against the bytes and the
  week board's 553 rows, and failing on a copy of the artifact with one median altered.
