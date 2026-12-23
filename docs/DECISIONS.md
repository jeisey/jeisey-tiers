# Architecture Decision Records

This file records binding architecture/product decisions. Coding agents should append ADRs for material deviations rather than silently changing the system.

## ADR-001 — Static runtime architecture

**Status:** Accepted

**Decision:** V1 uses precomputed static JSON/CSV rendered by React/Vite and hosted on GitHub Pages. No runtime backend/database.

**Why:** zero recurring infra cost, simple deployment, reproducible builds, sufficient for daily rather than real-time cadence.

**Revisit if:** live draft synchronization, arbitrary custom scoring requiring server computation, user accounts, or source licensing makes browser artifact delivery impractical.

---

## ADR-002 — Intrinsic value is market-independent

**Status:** Accepted

**Decision:** ADP, ECR, expert ranks, FantasyCalc market values, and other crowd price signals are forbidden intrinsic-model inputs.

**Why:** preserves independent value estimate and makes arbitrage meaningful rather than circular.

**Revisit if:** never for the intrinsic model. A separate hybrid/consensus product could be added under a different name later.

---

## ADR-003 — Arbitrage may launch in baseline mode

**Status:** Accepted

**Decision:** If Phase-0 historical free ADP coverage is insufficient for leakage-safe ML training/holdouts, ship deterministic market-gap arbitrage and accumulate daily history. Do not fabricate or overclaim an ML model.

**Why:** a transparent baseline is more useful and scientifically honest than a learned model trained on weak/non-point-in-time data.

---

## ADR-004 — Time-aware evaluation only

**Status:** Accepted

**Decision:** player-season models use rolling chronological folds. Random train/test split across seasons is prohibited.

**Why:** production is future-season forecasting and many features/source schemas drift over time.

---

## ADR-005 — Canonical ID joins; no name-only production joins

**Status:** Accepted

**Decision:** GSIS/crosswalk IDs drive joins. Name matching can only propose resolver candidates and must fail closed when ambiguous.

**Why:** player names/suffixes/team changes cause silent corruption.

---

## ADR-006 — Public market history must be retained

**Status:** Accepted

**Decision:** daily market snapshots are persisted in a durable versioned mechanism separate from transient Actions artifacts.

**Why:** point-in-time ADP is core future training data and may not be reconstructable.

---

## ADR-007 — Baseline-first model promotion

**Status:** Accepted

**Decision:** retain explicit naive/simple baselines and promote complexity only after rolling holdout improvement.

**Why:** prevents sophisticated but unvalidated modeling and keeps claims measurable.

---

## ADR-008 — Tables are canonical UX truth surface

**Status:** Accepted

**Decision:** build typed data tables before/alongside bespoke charts; charts must agree with table/artifact values.

**Why:** supports draft-day utility, accessibility, export, and visual QA.

---

## ADR-009 — Phase-0 source verification runs on a GitHub-hosted runner

**Status:** Accepted (2026-08-17)

**Decision:** the reproducible source probe (`scripts/source_probe.py`) is executed on a GitHub-hosted runner via `.github/workflows/source-probe.yml`, and the runner commits its report to the working branch. A probe status of `blocked_egress` means the *execution environment* refused the connection and is never evidence about the source.

**Why:** the development sandbox used for Phase 0 sits behind an egress policy that answers `403` to `CONNECT` for `api.myfantasyleague.com`, `api.sleeper.app`, `fantasycalc.com`, `docs.sleeper.com` and others, while permitting PyPI and the nflverse release hosts. Verification is impossible there by construction. A GitHub runner has open egress *and* is the environment the production workflows will run in, so evidence gathered there describes the environment that actually matters.

**Consequences:** any future source verification must be run through this workflow (or another unrestricted environment) rather than trusted from a local run; a local run is still useful as a fast syntax/logic check.

**Revisit if:** the project acquires a development environment with unrestricted egress, or GitHub Actions stops being the production execution environment.

---

## ADR-010 — Arbitrage V1 ships in deterministic baseline mode

**Status:** Accepted (2026-08-17). Confirms ADR-003 with evidence.

**Decision:** `arbitrage_ml_historical_feasible = false`. V1 computes the transparent fair-rank-vs-ADP baseline and labels it a baseline. No learned surplus model, no `expected_surplus_vorp`, no `p_positive_surplus` in public artifacts.

**Why:** MFL's ADP export carries seven usable historical seasons (362–445 priced players each), so volume is not the problem. The problem is timing: the export returns a season-long aggregate recomputed at request time, and the day-window filter is ignored — `DAYS=30` against 2019 returned exactly the unfiltered result (445 rows, `totalDrafts=15850`). A historical "market cost" therefore includes drafts held after the season's outcomes were partly known, which would contaminate the very feature a learned arbitrage model exists to exploit. Draft-type filters (`IS_MOCK`, `IS_KEEPER`) do work historically but say nothing about when a price was set.

**Revisit when:** at least three draft seasons of our own append-only point-in-time snapshots exist (ADR-006), at which point an honest out-of-time promotion gate becomes possible. Until then, snapshot retention is the highest-value arbitrage work in the repository.

---

## ADR-011 — Current player status comes from nflverse rosters plus Sleeper, not nflverse injuries

**Status:** Accepted (2026-08-17)

**Decision:** current-state status for inference is assembled from `load_rosters(target_season).status` / `depth_chart_position`, the timestamped depth-chart snapshots (2025+), and the Sleeper player map's `status` / `injury_status` / `injury_body_part` / `practice_participation` fields. `load_injuries` is used for historical feature work only, never as a current-state feed.

**Why:** `load_injuries` returns weekly in-season injury reports (weeks 1–22) and the installed loader rejects seasons after 2025. There is consequently **no** nflverse injury report available at a preseason draft anchor in any season, which is a different and larger gap than the "feed died after 2024" assumption in the original spec. Sleeper publishes preseason status/injury fields and is verified reachable; nflverse rosters carry `status` for every current player.

**Consequences:** Sleeper becomes an `important` (not merely optional) current-state dependency, and its non-commercial terms therefore bind the deployment (see ADR-013's non-commercial note and `docs/SECURITY_LICENSE.md` section 10). Joins go nflverse → Sleeper on `sleeper_id`, because Sleeper's own `gsis_id` coverage is only 31.9%.

---

## ADR-012 — Market cohorts are approximate and must be labelled as such

**Status:** Accepted (2026-08-17)

**Decision:** market snapshots are sourced from the widest reliable MFL cohort rather than one request per scoring × league-size preset. Each serialized market/arbitrage row records the filters actually used in `source_format_detail` and carries an explicit `cohort_approximate` entry in `quality_flags` whenever the row's preset is not an exact match for the requested cohort. The UI must not imply preset-specific ADP that the source cannot support.

**Why:** MFL cohort filters work individually (`IS_PPR=1` → 370 rows, `FCOUNT=12` → 356, `FCOUNT=14` → 242) but their intersections collapse: `IS_PPR=0&FCOUNT=10` returned **2** priced players on 2026-08-17. Nine exact preset cohorts cannot be populated from this source, and silently serving a two-player cohort would be worse than serving a labelled approximation. Fabricating nine distinct cohorts from one aggregate without labelling would be a truthfulness failure.

**Consequences:** Phase 5 owns the implementation; `schemas/market_snapshot.schema.json` needs no structural change because `quality_flags` and `source_format_detail` already exist. Arbitrage confidence/data-sufficiency flags must reflect cohort approximation, and cohort mix should be re-measured closer to peak draft season, when thin cohorts may fill in.

**Amendment (2026-08-18, project owner).** The ADR stands unchanged and Phase 1 must not attempt to solve thin scoring x league-size cohorts. Cohort coverage is instead a required first step of Phase 5: re-run the cohort measurement before implementing the market adapter, because the 2026-08-17 counts were taken with only 410 aggregated drafts and peak-draft-season samples may materially improve them. Until that measurement produces stronger evidence, the intended behaviour is unchanged - use the widest reliable cohort, record the filters actually sent, flag approximate cohorts explicitly, and never present an approximate cohort as exact preset-specific ADP.

---

## ADR-013 — FantasyCalc is disabled for V1

**Status:** Accepted (2026-08-17)

**Decision:** no FantasyCalc access of any kind in V1 — not as a production source, not as a secondary signal. The probe reads only the published terms page, never data.

**Why:** `docs/DATA_SOURCES.md` section 7 permits use only if a *documented, permitted* retrieval mechanism is confirmed. No published CSV/download or documented public API was found, and the terms page serves 113,878 bytes of client-rendered HTML with no terms text in the markup, so the policy cannot be verified programmatically. Reachability of an undocumented endpoint is explicitly not sanction. A permissive `robots.txt` is not a licence.

**Revisit if:** FantasyCalc publishes a documented reuse mechanism, or a human records a reading of the current terms plus written permission where required. The arbitrage path does not depend on this source.

---

## ADR-014 — FantasyPros-derived ECR is benchmark-only (originally: disabled pending a human terms review)

**Status:** Accepted (2026-08-17), **amended 2026-08-18 — the terms review is complete and the source is `benchmark_only`.** The original decision below is retained as the record of why the gate existed; the amendment at the end of this entry is the live policy.

**Decision:** `load_ff_rankings` is not used, even for internal benchmarking, until a human reads the current FantasyPros terms and records a decision. Consensus comparison for V1 uses the verified public MFL ADP and the declared naive baselines. No ECR-derived value, and no metric computed from ECR, appears in any public artifact.

**Why:** `docs/DATA_SOURCES.md` section 8 says to disable the benchmark when terms are unclear. They are: the dynastyprocess mirror that distributes the data publishes no licence or terms statement, and the FantasyPros terms page serves 215,237 bytes of client-rendered HTML with no terms text in the markup. Convenient access through nflverse tooling does not transfer rights.

**Consequences:** the PRD's "beats consensus" comparison (section 12.4) is scoped to market ADP for V1, which is legitimate because ADP is itself a crowd-expectation baseline. Any future claim about beating expert consensus requires this ADR to be revisited first. Note the probe already suppresses rows from this source so nothing benchmark-only can leak into the report or fixtures.

### Amendment (2026-08-18) - human terms review completed; benchmark-only use approved

**Status:** Amended. The "disabled pending human terms review" state above is superseded; the rest of the reasoning is retained as the record of why the gate existed.

**Decision:** the project owner has manually reviewed the current FantasyPros terms and approves use for this non-commercial project. `fantasypros_ecr_via_dynastyprocess` moves from `disabled` to **`benchmark_only`**. `load_ff_rankings(type="draft")` may be used as an internal comparison benchmark where useful.

**Invariants that do not change.** The amendment widens exactly one thing - internal benchmark use - and nothing else:

- FantasyPros/ECR remains a **forbidden intrinsic-model feature** (ADR-002).
- It must not influence DraftValue inputs: not the projection, not the Monte Carlo simulation, not replacement/VORP, not tier segmentation.
- It is **not** a critical production dependency. A build must succeed with the source absent, and no public page may require it to render.
- **No redistribution.** Raw FantasyPros ranking data must not appear in any public artifact unless the documented terms clearly permit that exact redistribution. Derived aggregate metrics may be published only if that publication is itself permitted; when in doubt, keep the benchmark internal.
- The project's non-commercial constraint remains binding and documented (`docs/SECURITY_LICENSE.md` section 10).

**Consequences:** `forbidden_roles` in the registry keeps `intrinsic_feature`, `critical_production_dependency` and `public_artifact_field`, drops `internal_benchmark_until_reviewed`, and gains `draftvalue_input` and `public_redistribution` so the prohibition is machine-checkable. The probe's benchmark-row suppression stays in place - approval to compare is not approval to republish. The PRD section 12.4 consensus comparison may now include ECR internally; any *published* claim about beating expert consensus still needs the redistribution question answered first.

**Revisit if:** FantasyPros terms change, the deployment stops being non-commercial, or a published metric would require redistributing the underlying ranking data.

---

## ADR-015 — Depth charts have two schemas; historical anchor depth is not directly available

**Status:** Accepted (2026-08-17)

**Decision:** the depth-chart adapter normalises two upstream formats behind one internal contract: the pre-2025 weekly format (`season/club_code/week/depth_team/depth_position`) and the 2025-onward timestamped snapshot format (`dt/team/pos_abb/pos_rank/pos_slot`). Point-in-time anchor depth is taken as the latest snapshot with `dt <= anchor` for 2025+. For 2024 and earlier, anchor depth may **not** be taken from the week-1 depth chart without an explicit, documented leakage caveat; the default is to derive anchor depth context from prior-season usage and roster status instead.

**Why:** the upstream source changed at 2025. Row counts show it plainly: 2024 → 37,312 weekly rows, 2025 → 554,215 snapshot rows across 221 timestamps, 2026 → 442,872 across 150 timestamps beginning 2026-03-22. Pre-2025 data starts at week 1 with no preseason observation, and week 1 is published after final roster cuts and after a typical late-August draft, so treating it as draft-time information leaks.

**Consequences:** Phase 2 must record the anchor-depth derivation per season era in the feature dictionary, and a leakage test must assert that no pre-2025 training row consumes a depth observation dated after its anchor. Current-season inference is unaffected and in fact better served, because daily snapshots give an exact anchor.

---

## ADR-016 — Repository stays private through Phase 6; visibility is a Phase-7 decision

**Status:** Accepted (2026-08-18, project owner)

**Decision:** `jeisey/jeisey-tiers` remains **private**. No phase between 1 and 6 may change repository visibility or take a dependency on the repository being public. The public-vs-private question is deferred to Phase 7, when GitHub Pages and the production workflows are actually implemented, and must be answered before that phase can exit.

**Why:** the open question recorded after Phase 0 was whether `docs/OPERATIONS.md` section 3 (free standard runners and Pages for public repositories) still holds. It does not need to hold yet: Phases 1–6 need only CI on the current plan's minute budget and a local `npm run build`. Deciding now would either force premature disclosure or bake a hosting assumption into code that has not been written. Deferring costs nothing as long as nothing in Phases 1–6 assumes publicity.

**Consequences:** Phase-1 CI is written to run on a private repository (no `pull_request_target`, no Pages permissions, no assumption of unlimited minutes). Phase 7 must choose between making the repository public and accepting the Actions-minutes/Pages terms for a private repository, and must record that choice as an ADR amendment before its exit gate. The Phase-0 observation in `docs/OPERATIONS.md` section 3 stays, now pointing here.

**Revisit at:** Phase 7 (mandatory), or earlier if a Phase 1–6 deliverable turns out to require a public repository.

### Amendment (2026-08-21) — the Phase-7 intent is settled; the Phase-6 constraint is unchanged

**Status:** Amended. The deferral above still binds through Phase 6; what changes is that the question it deferred now has an answer waiting for it.

**Decision (project owner).** The V1 deployment target is a **public `jeisey/jeisey-tiers` repository serving a public GitHub Pages project site**, built and deployed by standard GitHub-hosted Actions. There is no external paid web host. A custom domain is optional future work and is not required for V1.

**What does not change.** The repository stays **private for the whole of Phase 6**. Phase 6 did not make it public, did not configure Pages, and did not add deploy permissions. The first action of Phase 7 is to make the repository public; nothing before that may assume publicity.

**What Phase 6 did instead.** It removed the discovery risk from that first action by proving the project Pages base path now: the frontend builds and is tested under both `/` and `/jeisey-tiers/`, and an end-to-end test asserts that assets, artifacts, CSV links, query state and reload all resolve under the base path with no absolute `/data/...` assumption surviving (`docs/ARCHITECTURE.md` section 11).

**Consequences for Phase 7.** Two obligations follow from the visibility change rather than from the deploy itself. The `market-data` branch holds retained vendor payloads that are a private research cache today; making the repository public turns that into publication, so the exclusion recorded in ADR-038 and `docs/SECURITY_LICENSE.md` section 10 becomes part of the visibility decision rather than an implementation detail. And Sleeper's non-commercial terms bind what the site publishes (`player_status.json` carries its fields), so the free, ad-free, non-commercial character of the deployment is a licence condition, not a preference.

**Revisit if:** the deployment stops being free and non-commercial, or the retained-capture exclusion cannot be honoured on a public repository.

---

## ADR-017 — MFL client identity comes from environment secrets; the public ADP export stays unauthenticated

**Status:** Accepted (2026-08-18, project owner). Closes the Phase-0 open action in ADR-010/`docs/DATA_SOURCES.md` 13.5.

**Decision:** the project owner has provisioned an MFL developer client and stored its configuration as GitHub repository secrets exposed to workflows as the environment variables `MFL_API_CLIENT_NAME`, `MFL_API_USERNAME`, `MFL_API_PASSWORD` and `MFL_API_USER_AGENT`. The MFL adapter configuration reads those **names** from the environment. Two rules bind the implementation:

1. **The public ADP export is not authenticated.** The Phase-0 evidence that `TYPE=adp&JSON=1` needs no credentials remains valid, so the ADP path sends the registered `User-Agent` and nothing else. It must never attach `USERNAME`, `PASSWORD`, `APIKEY` or an `Authorization` header, and it must never require a credential to be present in order to run.
2. **Secret values are never printed, logged, committed, serialized, or embedded in a cache key or URL query.** Configuration objects expose only whether a value is present and which environment variable it came from; their `repr` is redacted. Only `MFL_API_USER_AGENT` is transmitted, and only as a request header.

Username/password exist for MFL's authenticated league endpoints, which V1 does not call. They are configured, not used.

**Why:** MFL's published rules ask clients to send the User-Agent chosen during client registration, and that was the one documented obligation Phase 0 could not satisfy. It is now satisfiable. Coupling the *public* ADP adapter to login credentials would be a self-inflicted failure mode: a missing secret would break a path that provably does not need one, and it would put credentials on a code path that has no use for them. `docs/SECURITY_LICENSE.md` section 2 already requires adapters to read secrets from the environment and to fail clearly rather than leak.

**Consequences:** `config/source-registry.yaml` records the environment-variable names (never values) under `myfantasyleague_adp.client_settings`. When `MFL_API_USER_AGENT` is absent — local development, forked PR CI, any offline run — the adapter falls back to the descriptive contact User-Agent used by the Phase-0 probe and records a `unregistered_user_agent` warning rather than failing. Normal Phase-1 tests and the fixture pipeline remain network-free and must not read these variables at all. A unit test asserts that no credential parameter or header appears on the ADP request and that redaction holds.

**Revisit if:** MFL begins requiring authentication for the ADP export, or V1 gains a genuine need for an authenticated league endpoint.

---

## ADR-018 — Historical anchor depth: point-in-time for 2025+, prior-season role proxy before that

**Status:** Accepted (2026-08-18, project owner). Resolves the ADR-015 open question. **Phase-2 contract; not implemented in Phase 1.**

**Decision:** anchor depth context is derived by season era, and the three cases are distinguishable in the feature dictionary rather than silently merged.

**2025 and later** — use the latest timestamped depth-chart observation satisfying `depth_snapshot_time <= draft_anchor_time`. This is a genuine point-in-time observation.

**2024 and earlier** — **do not** use week-1 depth charts as a preseason observation, with or without a caveat. For veterans, derive a prior-season role/usage proxy from information genuinely available before the target-season anchor: prior-season snap share, opportunity share, starts and games started, target/carry share, and comparable lagged role indicators. For rookies and players with no usable prior-season history, depth-derived prior-role features stay **missing/not-applicable** with explicit missingness and rookie indicators; their preseason role signal comes from legitimately available features instead — draft capital, roster and team context, athletic measures.

The Phase-2 feature dictionary must distinguish three states explicitly:

- `depth_observed_at_anchor` — an actual point-in-time depth observation (2025+);
- `prior_season_role_proxy` — a lagged usage-derived role estimate (pre-2025 veterans);
- `depth_unavailable` — no depth context at all (pre-2025 rookies and players without prior-season history).

**Why:** ADR-015 established that pre-2025 depth charts begin at week 1, which is published after final roster cuts and after a typical late-August draft. A week-1 proxy therefore leaks post-anchor information into the exact feature a preseason model is supposed to earn. A documented caveat does not remove the leak — it only labels it — and the model would still be trained on information it will never have in production. Prior-season usage is weaker but honest, and it is available at any anchor. Encoding "no signal" as missingness rather than imputing a plausible depth rank keeps the estimator's missing-value path truthful and makes the rookie case visible in slices.

**Consequences:** Phase 2 must ship a leakage test proving that **no** pre-2025 training row consumes a week-1 or otherwise post-anchor depth observation, alongside the general `feature_available_at <= anchor_at` test. Feature coverage will be materially lower for pre-2025 rookies; that is expected and must be reported in the data-quality report by season and position rather than patched over. Model cards must state which era supplied each row's depth context, because a metric slice that mixes point-in-time depth with a usage proxy is not comparing like with like.

**Revisit if:** a licensed or archived preseason depth source for pre-2025 seasons is found and verified, in which case the proxy can be replaced by a true observation for those rows.

---

## ADR-019 — Canonical player identity: namespaced IDs, two independent bridges, fail closed

**Status:** Accepted (2026-08-18). Implements ADR-005 with the Phase-0 measurements.

**Decision:** the canonical internal key is `player_id`, a namespaced string. `gsis:<gsis_id>` whenever a GSIS id exists; otherwise a deterministic namespaced external id (`espn:<id>`, `mfl:<id>`, `sleeper:<id>`) chosen by a fixed namespace precedence. Names never form a key. Team-defence units live in their own `dst:<team>` namespace and are structurally barred from QB/RB/WR/TE identity.

Resolution rules:

- **Market (MFL) → canonical** resolves through two independent bridges: the nflverse-native `espn_id` bridge (primary, because `load_rosters` is nflverse's own data) and the `mfl_id` → `load_ff_playerids()` bridge (secondary, because it exists only in the dynastyprocess mirror, which publishes no licence). Agreement accepts; primary-only accepts; secondary-only accepts with a `secondary_bridge_only` flag; **disagreement fails closed as `ambiguous`**.
- **nflverse → Sleeper** joins on `sleeper_id` carried by nflverse rosters, never on Sleeper's own `gsis_id` (31.9% coverage). Sleeper's `gsis_id`, when present and well formed, is used only as a cross-check; a mismatch fails the record closed.
- **All external ids are trimmed and format-validated** before use. A malformed id resolves nothing through that bridge; it never falls through to a looser strategy.
- **Name matching never resolves a production record.** The resolver may emit name candidates as diagnostics, and a curated, human-reviewed alias file may map a specific external id to a specific canonical id (`resolved_reviewed_alias`). Neither is automatic.
- A crosswalk index key that maps to more than one canonical player is poisoned: every lookup through it fails closed rather than picking a winner.

**Why:** Phase 0 measured 287/287 priced QB/RB/WR/TE resolving by id alone, with 331 rows resolving on both bridges and **zero** disagreements. That makes a strict, id-only policy achievable rather than aspirational, and it makes disagreement rare enough that failing closed on it costs almost nothing while catching precisely the silent-corruption class ADR-005 exists to prevent. The whitespace-bearing Sleeper ids observed in Phase 0 (`" 00-0035057"`) show that hygiene has to be enforced in code, not assumed.

**Consequences:** unresolved and ambiguous records are excluded from model and public layers and are reported as diagnostics with a machine-readable reason. Non-player entities (MFL `position="Def"`/`TMWR` rows) are classified as such rather than counted as identity failures. Identity regression fixtures are required for every collision bug (AGENTS.md section 6), and Phase 1 ships deliberate ambiguous fixtures proving the fail-closed path.

---

## ADR-020 — Public artifacts use the bundled shape (Shape A) for V1

**Status:** Accepted (2026-08-18)

**Decision:** the build emits `tiers.json`, `tiers.csv`, `arbitrage.json`, `arbitrage.csv` and `build_metadata.json`, each JSON file being an envelope `{schema_version, build_id, generated_at_utc, record_count, records: [...]}` whose records carry their own `league_preset_id` and `scoring_preset`. This is `docs/ARCHITECTURE.md` Shape A. Per-preset partitioning (Shape B) is deferred until a measured payload justifies it.

**Why:** ARCHITECTURE section 8 says to choose after measuring browser payload, and there is nothing to measure yet. One file per product keeps the frontend loader, the CSV export path and the schema validator simple, and a preset switch becomes a client-side filter rather than a fetch. The envelope carries the schema version outside the records so a frontend can reject an unsupported major version before parsing any record, as `docs/DATA_CONTRACTS.md` section 13 requires.

**Consequences:** the record schemas in `schemas/` are unchanged — they describe one record, and the envelope wraps them. If payload becomes a problem, Shape B can be introduced without changing record contracts, because the envelope is the only thing that would change. CSV export paths stay stable across that migration.

---

## ADR-021 — Draft-time anchor: Tuesday end of day before Week 1, in America/New_York

**Status:** Accepted (2026-08-19, project owner). Closes the Phase-1 open question "anchor-date rule for Phase 2".

**Decision:** for a target season, the draft-time anchor is **23:59:59 America/New_York on the Tuesday immediately preceding the earliest Week-1 regular-season kickoff**, persisted as UTC. The rule is versioned `draft_anchor_v1_tuesday_eod_pre_week1` and that string travels on every historical feature row in `feature_cutoff_rule_version`.

Implementation requirements, all enforced in `ffdraft.anchors` and tested:

- the time zone is explicit and named; machine-local time is never consulted, so a build's leakage boundary cannot depend on where it ran;
- daylight saving is handled by `zoneinfo`, not by a fixed offset — the local instant is constant and only its UTC rendering moves;
- the Tuesday is derived by date arithmetic, then combined with the local time, because subtracting a `timedelta` from an aware datetime does wall-clock arithmetic and can land on a local time that does not exist;
- the anchor must be **strictly earlier** than the first kickoff. `SeasonAnchor` refuses to be constructed otherwise, and an opener that itself falls on a Tuesday steps the anchor back a full week rather than trimming the time;
- the Week-1 kickoff comes from `load_schedules`, and nothing else about the schedule is read.

**Why the schedule is not leakage.** A season's Week-1 date is published in May, months before the anchor. It is preseason-known context, not an outcome of the season it opens. Reading it is the same kind of act as reading a player's birth date.

**Why Tuesday end of day.** `docs/DATA_CONTRACTS.md` section 3 recommended "the Tuesday immediately before the opening game week" as the point matching common final-draft timing. Measured across 2014-2025 the rule yields a lead time of 1.85 days in every season, so the anchor sits consistently after final roster cuts and before the first snap. Two of the fourteen openers this project touches (2012, 2026) fall on a Wednesday rather than a Thursday, which a "kickoff minus two days" shortcut would silently get wrong; deriving the weekday explicitly is what makes those seasons safe.

**Consequences:** every timestamped feature observation must satisfy `observed_at <= anchor_at_utc`, and the leakage suite asserts it. Changing the rule requires a new version string and a new ADR — in particular, the rule may **not** be tuned after seeing model performance in Phase 3 or later.

---

## ADR-022 — The preseason universe is built only from pre-anchor evidence

**Status:** Accepted (2026-08-19). Extends ADR-018 from features to the row list itself.

**Decision:** a `(season, player_id)` row exists only if at least one of three pieces of evidence, each of which demonstrably predates the anchor, says the player was in the league:

1. `prior_season_roster` — the player appeared on an NFL roster in season Y-1, which ended in January of year Y;
2. `draft_class` — the player was selected in the season-Y NFL draft, held in late April;
3. `depth_snapshot_pre_anchor` — the player appeared on a timestamped depth-chart snapshot with `observed_at <= anchor`, which nflverse publishes only from 2025 onward (ADR-015).

Each row records which of the three applied, in `eligibility_basis`, and each season records whether the snapshot basis was even available, in `universe_era`.

**Explicitly not used:** `load_rosters(Y)`, `load_rosters_weekly(Y)` week 1, target-season statistics, and anything else describing season Y after it began.

**Why the week-1 roster is refused.** It is the tempting near-miss: final cuts happen roughly ten days before a September opener, so a week-1 roster is *probably* settled by the anchor. But nflverse publishes it as a week-indexed record with no observation timestamp, so there is no evidence it was settled by the anchor rather than after it — and week-1 rosters carry practice-squad elevations and in-week signings that certainly were not. ADR-018 already refuses the identical argument for week-1 depth charts. Roster membership and depth rank are different questions, but both need a defensible availability rule, and week-1 rosters have none. Using one would let *eventual participation* select the training rows, which is the survivorship bias this ADR exists to prevent.

**Why the universe is not uniform across eras.** Admitting the snapshot basis widens the 2025 universe by players no lagged source can see — undrafted rookies, who have neither a prior roster season nor a draft pick. Refusing it would discard a genuine, timestamped, anchor-safe observation to buy cosmetic uniformity. The honest trade is to take the observation and make the boundary visible: `universe_era` is on every row, and the quality report breaks eligibility down by season, position and basis so anyone choosing an evaluation window can see exactly what changed and filter to the era-stable subset.

**Consequences:** pre-2025 universes exclude undrafted rookies entirely. That is a coverage limitation, not a leak, and it errs conservatively — the rows that are missing are ones a preseason model would have had the least information about anyway. A separate, larger era boundary is visible in the data and reported: nflverse roster coverage jumps from ~2,150 rows a season to ~3,060 at 2016, so target seasons 2014-2016 carry ~670 eligible rows against ~1,050 from 2017 onward. Phase 3 must choose its training window with that in view rather than assuming twelve comparable seasons.

**Revisit if:** a licensed or archived preseason roster source for pre-2025 seasons is found and verified, or nflverse begins publishing timestamped roster snapshots for historical seasons.

---

## ADR-023 — The historical modelling dataset is Parquet, outside version control

**Status:** Accepted (2026-08-19)

**Decision:** `ffdraft build-historical` writes three typed Parquet tables plus a quality report, a build manifest and a rendered feature dictionary into `data/historical/`, which is gitignored. The tables are:

- `features.parquet` — one scoring-independent row per `(season, player_id)`;
- `labels_fantasy.parquet` — one row per `(season, player_id, scoring_preset)`;
- `labels_vorp.parquet` — one row per `(season, player_id, scoring_preset, league_preset_id)`.

**Why three grains rather than one table.** Football features do not depend on scoring, and realized replacement value depends on roster construction as well as scoring. Materialising one wide table would repeat every football feature nine times (three scoring presets x three league presets) to carry two label columns that actually vary. The normalized grains keep the feature table honest about what a feature *is*, and a join is cheap.

**Why it stays out of git.** `AGENTS.md` section 15 keeps generated data out of source commits, and the dataset is reproducible from code plus source releases: the manifest records the code SHA, the config versions, the feature-schema hash, the season windows and a content hash per table, so a rebuild that disagrees is detectable rather than merely suspected. Committing 11,604 rows of derived data would trade review clarity for nothing. What *is* committed is `docs/FEATURE_DICTIONARY.md` (generated from the code, with a test asserting it is current) and the `SESSION_STATE.md` record of the validated build.

**Consequences:** Phase 3 must rebuild the dataset before training, which takes a few minutes of nflverse downloads. `ffdraft validate-historical` re-runs the table-level leakage and semantic audits over a dataset on disk without rebuilding it, and fails if the tables no longer match the hashes in their manifest.

---

## ADR-024 — Phase-3 modelling dependencies: LightGBM and NumPy, nothing else

**Status:** Accepted (2026-08-19)

**Decision:** Phase 3 adds exactly two runtime dependencies, `lightgbm` and `numpy`. The regularized baseline, every metric, and the paired bootstrap are written against NumPy inside `ffdraft.modeling` rather than importing scikit-learn and SciPy. SciPy is declared as a *development* dependency only, so the test suite can cross-check the project's Spearman and Kendall tau-b against an independent implementation.

**Why not scikit-learn.** What Phase 3 needs from it is a closed-form ridge — fifteen lines of linear algebra — and LightGBM's native training API does not need it either. Adding a large framework for that would violate `AGENTS.md` section 13, and its preprocessing objects would make "the preprocessor was fitted only on the training fold" a property of how the code is called rather than of what exists.

**Why not SciPy in production.** Two correlation coefficients and a percentile. Writing them here means the tie-handling conventions are the project's own documented choices — Spearman as Pearson on average ranks, Kendall in its tie-corrected `tau-b` form — pinned by hand-worked examples in `tests/model/test_metrics.py` rather than inherited from a library's defaults. SciPy arrives anyway as a LightGBM dependency, so declaring it for tests costs nothing and buys an independent check.

**Consequences:** the metric implementations are the project's responsibility and are tested twice, by hand-worked example and by cross-check. `ruptures` for tier segmentation still waits for Phase 4.

---

## ADR-025 — Season 2025 is the sealed final holdout for the 2026 launch model

**Status:** Accepted (2026-08-19)

**Decision:** Target season 2025 is the final holdout. It is excluded from every development fold, every fitted statistic and every model-selection decision. `ffdraft.modeling.holdout` seals it structurally: the modelling frame drops sealed seasons at load time, the fold generator refuses to produce a fold that validates one, and reaching it requires constructing a `FinalEvalAuthorization` with the exact token `RELEASE-FINAL-HOLDOUT-2025`, which the CLI accepts only from `--final-eval --confirm-final-eval <token> --final-eval-reason <why>`. Phase 3 does not run that path against real data.

**Why 2025.** It is the most recent fully labelled season; it is the only season carrying true timestamped preseason depth observations (ADR-015, ADR-018), so its information environment is the closest available analogue of 2026 inference; and for the same reason it is a deliberate domain-shift test, because part of its eligible universe is established by a mechanism no earlier season has.

**Predeclared diagnostic slices.** Fixed here, before any candidate comparison, and defined without inspecting 2025 outcomes. The primary result is **full-universe 2025 performance** and nothing may replace it. Reported beside it: an *era-stable subset* (rows whose eligibility is supported by the previous season's roster or the target season's draft class, i.e. discoverable under the pre-snapshot mechanism), rookie versus veteran, depth-context state, position, scoring preset, and an information-rich/low-information split defined purely from feature availability (`has_prior_season_stats` and at least eight games played in the previous season). Every predicate reads feature-side metadata only, and each has an executable form in `slice_masks`, so a slice cannot be defined in prose and quietly implemented differently.

**Why the era-stable subset exists.** Phase 4 has to be able to answer whether a weaker 2025 result means the model failed or the universe widened. Answering that after seeing the number would not be an answer.

**Consequences:** Phase-3 evaluation is restricted to 2020-2024 (with 2017-2019 available as W1-only diagnostics). A feature whose usable signal exists only in 2025 therefore has no development evidence and cannot enter the Phase-3 core set (ADR-026). Once the holdout is consumed it is not a holdout any more, so no model-design decision may be taken against it afterwards.

**Revisit if:** never for the 2026 launch model. A future season becomes the next holdout, and 2025 joins the training window.

---

## ADR-026 — The Phase-3 core feature set excludes snapshot-era and era-index columns

**Status:** Accepted (2026-08-19)

**Decision:** `ffdraft.modeling.features` publishes a versioned, hashed model-input view, `intrinsic_core_v1`, containing 78 of the 85 Phase-2 model inputs. Seven are excluded with a recorded reason, measured on the built 2014-2025 dataset:

| Column | Reason | Measurement |
|---|---|---|
| `depth_rank_at_anchor` | snapshot-era only | non-null on 0.0% of rows in every season 2014-2024, 49.8% of 2025 |
| `team_change_flag` | snapshot-era only | non-null on 0.0% of rows 2014-2024, 36.9% of 2025 |
| `depth_rank_observed` | era indicator | constant false in every development season |
| `team_change_known` | era indicator | constant false in every development season |
| `team_at_anchor_known` | era distribution shift | true on 7.1-11.7% of rows per development season against 50.6% of 2025 |
| `prev1_team_games` | horizon era index | mean exactly 15.0 through target season 2021 and 16.0 from 2022 — the previous season's fantasy horizon minus the bye, constant within a season apart from the cancelled 2022 game |
| `draft_year` | time index | a calendar index whose training range never covers the validation season's rookies; `seasons_since_draft` carries the same information relative to the target season |

**Why.** Not every leakage-safe feature is a defensible model input. The first five have no development-era support at all: their only signal lives in the sealed season, so no Phase-3 fold could validate them, and admitting one after seeing 2025 would change the production feature set *after* the final holdout — the exact move that invalidates a holdout. The last two are indices of *when* a row is, not of what the player did.

**What is kept.** The era-stable role signal is the lagged `prior_season_role_rank` with its `prior_season_role_known` indicator, which is present in every development season; no harmonized depth feature is constructed, because collapsing an observed depth rank and a prior-season role rank into one number would give one column two different meanings. `prev1_games_missed` is kept: it is the player-level durability content that `prev1_team_games` was only the denominator for.

**Enforcement.** `audit_era_stability` re-measures every claim it can on each experiment run, over every unsealed season rather than only the validation ones — a missingness indicator that matters mostly in 2014-2016 still carries information the training window uses. An included feature with no development coverage or no development variation is a critical failure; a *snapshot-era-only* or *era-indicator* exclusion whose evidence has gone stale is a warning naming the column. The third reason, **era distribution shift**, is deliberately not re-checked: it is a comparison against the sealed season, which a development run cannot see by design, so it stands as a recorded one-time measurement. The selection's hash and its full included/excluded lists appear in every experiment report; the hash covers the included columns and the exclusion reason codes, not the prose, so rewording an explanation does not masquerade as a different feature set.

**Consequences:** Phase 4 inherits a feature set that means the same thing in development and on the final holdout. Genuinely snapshot-era-only inputs are deferred production candidates and need a future season to validate against, not a rerun.

---

## ADR-027 — Phase-3 promotion criteria and window-selection rule, frozen before the comparison

**Status:** Accepted (2026-08-19)

**Decision:** The rules live in `ffdraft.modeling.gate` as `phase3_promotion_v1` and were committed before the decisive experiment ran. The primary baseline is **B0**. A candidate is promoted only if all four hold:

1. macro MAE improves, with the paired 95% bootstrap interval for the delta entirely below zero;
2. macro mean pinball loss improves, with its paired interval entirely below zero;
3. macro Spearman falls by no more than 0.010;
4. no positional collapse: for every position, MAE no more than 3% worse than the baseline's, Spearman no more than 0.030 worse, and empirical P10-P90 coverage inside [0.60, 0.95].

Aggregates are macro means over season x position x scoring cells, so a large position cannot outvote a small one; row-weighted numbers are emitted as diagnostics. Among candidates that pass on the selected window, the one with the lowest macro mean pinball loss is promoted, ties broken on macro MAE.

**Why these and not others.** The product is a distribution, so improving the point estimate alone is not enough; ranking is what a draft board consumes, so it may not materially regress even when the errors improve; and a pooled win that guts QB or TE is not a win. Requiring every one of the sixty cells to improve would select for luck instead, so the positional rule bounds *deterioration* with a materiality threshold rather than demanding improvement everywhere.

**Window rule.** W1 (2014+) and W2 (2017+) are compared on identical 2020-2024 folds with the same candidate family and feature set, paired at the row level. A window wins only by taking both primary metrics with intervals that exclude zero. Otherwise the evidence is inconclusive and **W2** is selected by predeclared conservative tie-break, because its eligibility universe does not straddle the 2016 nflverse roster-coverage step. No weighted hybrid is constructed to avoid choosing.

**Consequences:** if nothing passes, Phase 3 is not complete and the gate is not weakened afterwards; the response is to investigate data, features or baselines within Phase-3 scope. `tests/model/test_bootstrap_and_gate.py` drives the comparator with synthetic metrics, including a candidate that passes and a hidden positional collapse that fails.

---

## ADR-028 — Training window: W1, the full 2014+ history

**Status:** Accepted (2026-08-19)

**Decision:** The intrinsic model trains on an expanding window starting at **2014** (`W1_all_history`). The alternative, starting at 2017 to avoid the nflverse roster-coverage step (`W2_modern_era`), is retained in code as a policy but is not the production window.

**Evidence.** Both policies were run over the identical development folds 2020-2024, with the same feature set, the same models and the same seed, so the comparison is paired at the row level. On the Q1 candidate, W1 relative to W2:

| Metric | Delta (W1 − W2) | Paired 95% CI |
|---|---|---|
| macro MAE | **−0.286** | −0.474 to −0.107 |
| macro mean pinball | **−0.083** | −0.134 to −0.037 |
| macro Spearman | +0.0007 | −0.0036 to +0.0054 |

Both primary metrics favour W1 with intervals excluding zero, which is what ADR-027 declared a decisive win. Ranking is indistinguishable between the two.

**The honest caveat.** The advantage is small — 1.3% of MAE — and it is not evenly spread. By fold, W1's MAE advantage is −0.911 (2020), −0.023 (2021), −0.024 (2022), −0.158 (2023), −0.315 (2024). The largest gain is in 2020, which is exactly the fold where W2 has only three training seasons. So a fair reading is "more training data helps, most when there is least of it" rather than "2014-2016 are as informative per row as 2017+". W1 never *lost* a fold on MAE and lost only 2022 on pinball by 0.06, so the direction is consistent even if the mechanism is partly sample size.

**Why accept it anyway.** The rule was frozen before the numbers existed (ADR-027) and W1 met it. Re-reading the same evidence to reach the more conservative answer after seeing it would be exactly the move the freeze exists to prevent. The thin-era concern that motivated W2 — that 2014-2016 carry ~36% fewer eligible rows because of upstream roster coverage — is real but did not produce the systematic calibration or ranking degradation it was expected to: W1's P10-P90 coverage is 0.771 against W2's 0.765 and its Spearman is identical.

**No hybrid.** No era weighting, no observation weights, no menu of window variants. The clean question was asked and answered.

**Consequences:** Phase 4 trains through 2024 from 2014 and, after the final holdout is consumed, through 2025. If a future season's evidence reverses this, that is a new ADR with new folds — not a re-reading of these numbers. The comparison must not be re-run against 2025 to "check".

---

## ADR-029 — Q1, the direct-total LightGBM quantile model, advances to Phase 4

**Status:** Accepted (2026-08-19)

**Decision:** The Phase-4 production candidate family is **Candidate A / Q1**: position-specific, scoring-specific LightGBM quantile regression over P10/P25/P50/P75/P90 of the season fantasy-point total. B0 and B1 remain in the repository as permanent comparators.

**Evidence** (development folds 2020-2024, window W1, macro over season x position x scoring):

| Model | MAE | RMSE | Spearman | Kendall | Mean pinball | P10-P90 coverage | P10-P90 width |
|---|---|---|---|---|---|---|---|
| B0 | 25.60 | 44.06 | 0.659 | 0.524 | 9.98 | 0.793 | 83.1 |
| B1 | 26.98 | 42.21 | 0.711 | 0.550 | 9.74 | 0.798 | 80.4 |
| **Q1** | **22.07** | **41.03** | **0.726** | **0.570** | **8.13** | 0.771 | 62.7 |

Q1 against B0, paired bootstrap over 1000 replicates: MAE −3.53 (−3.87 to −3.18), mean pinball −1.85 (−1.98 to −1.72), Spearman +0.066 (+0.058 to +0.075). Every position improves on all three; no position triggers the collapse rule. The gate passes on both windows, so the window decision (ADR-028) and the candidate decision are independent.

**What the baselines proved.** B0 is not a strawman: it beats the ridge baseline B1 on MAE at every position, and B1 fails the frozen gate on both windows for that reason. Nonlinear boosting is therefore buying something a linear model on the same features does not — but so is a well-constructed naive rule, and the repository keeps both.

**Two limitations recorded now, for Phase 4 to fix, not to discover.**

1. **Quantile crossing is frequent but small.** 38.7% of Q1 rows have at least one crossing in the raw output, with a mean total crossing magnitude of 0.53 fantasy points against a mean P10-P90 width of 62.7. Phase 3 repairs it with a deterministic sort and reports the raw rate separately. Phase 4 should address it properly — joint or monotonic quantile estimation, or calibrated post-processing — rather than continue to sort.
2. **Top-K retrieval does not follow rank correlation.** Q1's macro Spearman (0.726) beats B1's (0.711), but B1 retrieves more of the actual top-K by position (0.593 against Q1's 0.544; B0 is 0.535). A median-quantile point prediction is deliberately robust, and robustness compresses the top of the board — which is the part of the board a draft sheet is mostly about. Phase 4 must decide the production ranking statistic (expected versus median simulated VORP) with this in view, and should measure top-K on the simulated VORP rather than assuming the point prediction's ordering carries over.

**Consequences:** Phase 4 inherits Q1, window W1, feature set `intrinsic_core_v1` (`7203befaa5be25a2`), the frozen fold protocol and an untouched 2025 holdout. Candidate B (availability x performance) remains unimplemented and unjudged; comparing it is Phase-4 work, against the same protocol.

---

## ADR-030 — The Phase-4 decision rules are frozen before their results exist

**Status:** Accepted (2026-08-19)

**Decision:** Every consequential Phase-4 choice is written as a versioned rule in `src/ffdraft/modeling/rules.py` (`phase4_rules_v1`) and committed **before** the study that produces its evidence runs. Eight rules are frozen here:

| Rule | Version | What it decides |
|---|---|---|
| calibration acceptance | `phase4_calibration_v1` | whether a fitted calibration layer replaces plain monotone projection |
| horizon sensitivity | `phase4_horizon_v1` | whether the horizon-normalized target replaces the plain season total |
| candidate comparison | `phase4_candidate_v1` | whether Candidate B replaces the calibrated Candidate A |
| Monte Carlo convergence | `phase4_convergence_v1` | the production draw count |
| ranking statistic | `phase4_ranking_v1` | expected versus median simulated VORP as the fair rank |
| tier penalty selection | `phase4_tier_v1` | which penalty from the frozen grid is promoted |
| tier stability | `phase4_tier_stability_v1` | whether the promoted segmentation is trustworthy enough to publish |
| final-holdout acceptance | `phase4_final_holdout_v1` | whether the frozen production model is released after 2025 |

**Why one module.** ADR-027 froze Phase 3's single gate and the repository history is the evidence that it happened before the comparison. Phase 4 has eight such decisions rather than one, spread across modelling, simulation and tiering. Scattering them next to the code that uses them would make "was this threshold written before or after the number?" a question about eight commits instead of one. They live together, they are versioned together, and `all_rules()` serializes the whole set into every Phase-4 report and into the freeze checkpoint.

**Two conventions run through all eight.**

*Simplicity is the default and complexity must earn itself.* Mixed or indistinguishable evidence always resolves to the simpler incumbent — plain monotone projection over a fitted calibrator, Candidate A over Candidate B, median VORP over expected VORP, the plain season total over a rescaled one. This is `AGENTS.md` section 8's baseline-first principle expressed as a comparator rather than as an intention.

*Deterioration is bounded; improvement is not demanded everywhere.* With sixty-odd evaluation cells, requiring every one to improve selects for luck. Each rule therefore bounds how much worse a position or a fold may get, exactly as `phase3_promotion_v1` does, and uses paired bootstrap intervals where a comparison is close.

**Three choices worth stating explicitly.**

- **Coverage is never judged without width.** A fitted calibrator that reaches nominal coverage by inflating the P10–P90 interval more than 15% is refused. An interval wide enough to swallow every observation is uninformative, not calibrated, and the acceptance rule says so numerically rather than in a comment.
- **Convergence is measured at the 99th percentile, not the maximum.** One extreme-variance player would otherwise choose the draw count for the whole board. The maximum is still reported; it just does not decide. The rule also requires two comparisons at each candidate count — against the largest count in the ladder, and between two seeds — because the first measures bias against the best available reference and only the second measures Monte Carlo error directly.
- **The final-holdout gate has no place to put a diagnostic slice.** `evaluate_final_holdout` takes full-universe evidence and nothing else; the ADR-025 slices are reported beside the primary result and cannot enter the decision. A test asserts the signature, so a later "just add the era-stable slice to the gate" is a visible change to a frozen rule rather than a quiet one.

**Consequences:** every Phase-4 study reports the rule version it was judged under, and the rules are pure functions driven by synthetic evidence in `tests/model/test_phase4_rules.py` — including cases that make each rule say no. Changing a threshold after seeing a result is a new decision with a new version and its own ADR; it is never an edit in place. If a rule refuses the outcome Phase 4 wanted, the phase is blocked and the block is recorded.

---

## ADR-031 — Quantile monotonicity is an isotonic projection; the fitted calibration layer is not adopted

**Status:** Accepted (2026-08-19). Closes the Phase-3 open question "how to fix quantile crossing properly" for the direct-total family. Evidence: `docs/experiments/phase4-intrinsic-distribution/`.

**Decision:** the production monotonicity repair is the **L2 projection onto the monotone cone**, computed by pool-adjacent-violators (`monotone_projection_v1`). Plain sorting is not used. The fitted per-level residual calibration (`residual_shift_then_monotone_v1`) was implemented, measured and **not** adopted under `phase4_calibration_v1`.

**Why projection rather than sorting.** Sorting a row's five values is the increasing rearrangement of the estimated quantile curve on that grid. Rearrangement has a real theoretical basis — Chernozhukov, Fernández-Val and Galichon (2010) show it weakly reduces estimation error in *L^p* for the quantile *function* — but the guarantee is stated for the function on [0, 1] and recovering it from a finite grid needs the grid to carry equal weight. This project's levels are 0.10, 0.25, 0.50, 0.75, 0.90, which are not evenly spaced, so a plain sort is not the rearrangement of any weighting of them and no contraction property follows. Isotonic projection needs no such argument: the true quantile vector lies in the monotone cone, the cone is closed and convex, and projection onto a closed convex set cannot increase the distance to any point of it. `tests/model/test_calibration.py` asserts that contraction on random inputs.

**The honest cost.** On the development folds the projection is very slightly *worse* than the sort on every headline number: MAE 22.112 against 22.070, mean pinball 8.142 against 8.132, P10–P90 coverage 0.738 against 0.771. The differences are around 0.1–0.5% and well inside the fold-to-fold spread. The choice is made on the guarantee rather than on a difference that small, and both are reported side by side (`A0` and `Q1`) rather than one being quietly dropped.

**Why the fitted calibration lost.** `A1` did exactly what it was designed to do — P10–P90 coverage moved from 0.738 to 0.826, closing the gap to nominal by 0.036 — and it cost almost nothing in pinball (−0.11%). But it moved the *inner* interval the wrong way: P25–P75 coverage went from 0.477 to 0.542, widening that gap by 0.0189 against the 0.010 tolerance, and the mean P10–P90 width inflated 13.6% (62.5 → 71.0, inside the 15% bound but visibly). The correction is concentrated at the top: the mean fitted shift is −0.21, −0.16, −0.05, +0.14, **+8.41** across the five levels, so the layer is essentially a ceiling-raiser. Buying outer coverage by pushing P90 up eight points while pushing P25–P75 past nominal is not calibration in the sense a draft sheet needs, and the frozen rule said so before the numbers existed.

**Consequences:** the production distribution carries no fitted calibration parameters, which is one fewer thing to version and one fewer thing to drift. The repair is a pure function of a row. If a future season's evidence shows the outer intervals genuinely under-covering *and* an adjustment that does not widen the inner ones, that is a new decision with a new version.

---

## ADR-032 — Horizon normalization is measured and rejected

**Status:** Accepted (2026-08-19). Closes the Phase-3 known risk "the fantasy horizon changed at 2021". Evidence: `docs/experiments/phase4-intrinsic-distribution/`.

**Decision:** the intrinsic model keeps the plain season fantasy-point total as its target. The horizon-normalized variant `AH` — the same architecture trained against `points / fantasy_horizon_weeks` and multiplied back by the validation season's horizon — was built, measured on the identical development folds, and **not** adopted under `phase4_horizon_v1`. No further horizon variant will be built.

**Evidence.** Against the incumbent, paired over 1000 bootstrap replicates:

| Metric | AH − A0 | Paired 95% CI |
|---|---:|---|
| macro MAE | **+0.1420** | +0.0458 to +0.2366 |
| macro mean pinball | −0.0188 | −0.0427 to +0.0063 |
| macro Spearman | −0.0019 | −0.0048 to +0.0010 |

Route (a) required both primary metrics to improve decisively; MAE moved *against* the variant with an interval excluding zero. Route (b) required the 2021 fold — the one development fold trained entirely on 16-week seasons and validated on a 17-week one — to improve by at least 2% relative. It got **worse** by 0.79% (22.995 → 23.178). Neither route opened.

**What that says about the risk.** The 2021 boundary is real and remains recorded, but rescaling the target does not fix it. The plausible reason is that the horizon change moves the target by about 6% while the season-to-season variance a preseason model faces is an order of magnitude larger, so removing a 6% scale factor from the label removes almost no error and costs a little precision by dividing every training row by a constant it did not need. The models see the boundary as noise either way; normalizing simply relabels it.

**Consequences:** the Phase-2 label contract is untouched, `prev1_team_games` stays excluded (ADR-026), and the horizon boundary remains a documented limitation rather than a corrected one. Revisiting needs a different mechanism, not another rescaling.

---

## ADR-033 — Candidate B, the availability × performance hurdle, is the production intrinsic model

**Status:** Accepted (2026-08-19). Closes the Phase-3 open question "whether Candidate B beats Q1". Supersedes ADR-029's *candidate* selection; ADR-029's window, feature set and fold protocol stand unchanged. Evidence: `docs/experiments/phase4-intrinsic-distribution/`.

**Decision:** the production intrinsic model is **Candidate B** (`cb_hurdle_availability_performance_v1`): two LightGBM quantile components over the same `intrinsic_core_v1` features, composed by deterministic Monte Carlo.

- **availability** — quantiles of `games / fantasy_horizon_weeks`, a rate rather than a count so 16- and 17-week seasons are comparable inside one training window; multiplied back by the target season's horizon and rounded at prediction time;
- **conditional performance** — quantiles of fantasy points per *active* game, fitted only on training rows with at least one game, because points per game is undefined for the rest;
- **composition** — `games x points-per-game`, with zero games scoring exactly zero and nothing clipped from below, because interceptions and lost fumbles make a negative season total genuinely possible;
- **dependence** — a Gaussian copula with one correlation per position × scoring preset, estimated inside the fold on an inner chronological split from probability-integral transforms of both components.

**Evidence** (development folds 2020–2024, window W1, macro over season × position × scoring; paired block bootstrap, 1000 replicates):

| Model | MAE | Spearman | Top-K | Pinball | P10–P90 cov | P25–P75 cov | Raw crossing |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | 25.602 | 0.659 | 0.535 | 9.978 | 0.793 | 0.528 | 0.000 |
| Q1 (Phase 3) | 22.070 | 0.726 | 0.544 | 8.132 | 0.771 | 0.513 | 0.387 |
| A0 (projected) | 22.112 | 0.720 | 0.544 | 8.142 | 0.738 | 0.477 | 0.387 |
| **CB** | **21.907** | **0.750** | **0.577** | **8.080** | 0.827 | 0.614 | **0.000** |

Against A0: MAE −0.2052 (−0.3322 to −0.0733), mean pinball −0.0614 (−0.1002 to −0.0236), Spearman +0.0298 (+0.0262 to +0.0345), top-K recall +0.0326 (+0.0007 to +0.0354) — every interval excludes zero, which is more than `phase4_candidate_v1` required. Against B0: MAE −3.695, pinball −1.897, Spearman +0.091, top-K +0.042. No position regresses on MAE or Spearman and every position's P10–P90 coverage improves.

**Why the separation actually helps here.** 44% of eligible player-seasons record zero games. A direct-total model spends much of its capacity on an availability question dressed as a scoring question; the hurdle asks the two questions separately and lets the composition put them back together. The clearest evidence is the top of the board: ADR-029 recorded that Q1's robust median ordering retrieved less of the actual top-K than a linear model did, and CB recovers most of that gap (0.577 against Q1's 0.544 and B1's 0.593) while keeping the better rank correlation.

**The dependence is not decorative.** The fitted copula correlation is positive in all sixty groups — minimum 0.205, median 0.323, maximum 0.494, by position RB 0.373, QB 0.345, TE 0.333, WR 0.289. Players who stay on the field also score more per game, so sampling the two components independently would have produced too narrow a spread at both ends. The parameter is estimated on players who actually played, because points per game is undefined for the others; that restriction is a limitation, not an approximation of convenience, and it is stated in the model card.

**Quantile crossing is resolved rather than repaired.** CB's quantiles are empirical quantiles of one Monte Carlo sample, so they cannot cross — the raw crossing rate is 0.000 against Q1's 0.387. The monotone projection remains applied as a safety net and is a no-op in practice.

**One limitation, measured rather than smoothed.** CB's P25–P75 coverage is 0.614 against a nominal 0.50, which the diagnostic check reports. It is not over-dispersion: restricted to players who appeared in at least one game, coverage is 0.456 (P25–P75) and 0.748 (P10–P90) — slightly *under* nominal. The gap comes from the atom the model deliberately represents. 18.4% of evaluation rows have P25 and P75 both exactly zero, and a player who scores exactly zero is inside that interval by definition. A discrete distribution covers its own mass point; that is arithmetic, not miscalibration, and the honest fix is to report both numbers rather than to widen or narrow anything.

**Consequences:** the production model has two components, a per-group correlation and a Monte Carlo composition step, so it is meaningfully more machinery than Q1. It earned that under a rule frozen before the comparison. Q1, A0, A1, AH, B0 and B1 all remain in the repository as comparators.

---

## ADR-034 — Median simulated VORP is the fair rank; the draw count is the predeclared fallback

**Status:** Accepted (2026-08-19). Closes the Phase-3 open question "expected versus median simulated VORP". Evidence: `docs/experiments/phase4-simulation-ranking/`.

**Decision A — the fair-ranking statistic is median simulated VORP.** `phase4_ranking_v1` allowed expected VORP to replace it only by improving macro top-K retrieval by at least 0.010 without losing more than 0.005 of macro Spearman or Kendall. Measured against the realized VORP labels over the full eligible universe of every development season and all nine scoring x league presets:

| Statistic | Spearman | Kendall | Top-K recall | Early-round recall | Seed rank stability |
|---|---:|---:|---:|---:|---:|
| **median VORP** | **0.8057** | **0.6528** | 0.6204 | **0.3611** | 0.9998 |
| expected VORP | 0.7999 | 0.6457 | **0.6218** | 0.3593 | 0.9999 |

Expected VORP gained 0.0014 of top-K — a seventh of the margin the rule required — while giving up 0.0058 of Spearman and 0.0071 of Kendall, both past the 0.005 tolerance. This is not an inconclusive tie resolved by a default; it is a refusal on evidence.

**What it says about the Phase-3 worry.** ADR-029 recorded that Q1's median point prediction retrieved less of the actual top-K than a linear model did, and asked Phase 4 to re-measure top-K on simulated VORP rather than assume the point ordering carried over. It did not carry over: top-K retrieval on simulated VORP is **0.620**, well above the 0.577 the promoted model's point prediction reaches and above every Phase-3 number. Simulating league-relative value recovers what a robust point estimate compresses, which is exactly what the simulation was for.

**Decision B — the production draw count is 10,000, selected by `phase4_convergence_v1`'s predeclared fallback rather than by satisfying it.** No count in the frozen ladder (1,000 / 2,500 / 5,000 / 10,000) met every tolerance. The rule's own text covers this case — "the largest declared count is used and the breaches are recorded" — so 10,000 is the frozen outcome, with the breaches published rather than smoothed.

**What converged and what did not**, comparing two independent seeds at 10,000 draws across the four declared scenarios:

| Quantity | Tolerance | Observed | Verdict |
|---|---|---|---|
| fair-rank Spearman | >= 0.9990 | 0.9994 - 0.9995 | pass |
| top-50 overlap | >= 0.96 | 0.98 - 1.00 | pass |
| mean rank change, top 150 | <= 1.5 | 0.86 - 1.35 | pass |
| max replacement shift | <= 0.50 | 0.09 - 0.25 | pass |
| mean abs outer-quantile VORP shift | <= 0.60 | 0.31 - 0.45 | pass |
| mean abs expected-VORP shift | <= 0.25 | 0.23 - 0.31 | 2 of 4 fail |
| mean abs P50-VORP shift | <= 0.35 | 0.29 - 0.42 | 3 of 4 fail |
| tier adjusted Rand | >= 0.90 | 0.50 - 0.75 | all fail |
| tier count difference | <= 1 | 1 - 5 | 3 of 4 fail |

**The ordering is converged; the segmentation is not.** Every ranking tolerance passes comfortably, which matters because fair rank is the board's spine. The value tolerances are missed by 10-20% — a further 4x in draws would close them, which the frozen ladder does not offer. The tier clause fails by a wide margin at every count and does not look like something more draws would fix: a tier boundary is a discrete cut on a nearly continuous value curve, and moving it a few ranks costs a lot of adjusted Rand index when nine tiers span three hundred players.

**A flaw in the frozen rule, recorded rather than corrected.** `phase4_convergence_v1` requires tier ARI >= 0.90 between seeds, taken as the worst case over both candidate ranking statistics and all six penalties in the grid. `phase4_tier_stability_v1` — the rule that actually governs whether tiers may be published — asks for >= 0.60 under bootstrap on the *same* quantity. The convergence clause is therefore strictly harder than the promotion clause it was meant to protect, and it is decided partly by penalties the tier rule may never select. That is a design error in ADR-030, discovered by running it. It is not fixed here: changing a threshold after seeing it fail is the move the freeze exists to prevent. It is recorded, the measurement is published, and the tier-stability gate remains the decisive test of whether tiers ship.

**Consequences:** Phase-4 exit criterion 7 ("draw count passed an explicit convergence test") is **not satisfied**. The convergence test ran, was explicit and was decided by a predeclared rule, but the draw count comes from that rule's fallback rather than from meeting its tolerances. Residual Monte Carlo error at 10,000 draws — about 0.3 fantasy points on a player's expected VORP, under one and a half rank positions in the top 150 — is published as a limitation in the model card and the tier-method report. A future revision of the convergence rule should measure the tier clause on the promoted configuration and set its bar consistently with the stability gate; that is a new decision with a new version, not an edit to this one.

## ADR-035 — Tiers are published from the dynamic-programming alternative and the stability gate fails

**Date:** 2026-08-19 (Phase 4, stage C)

**Status:** accepted

**Context:** `phase4_tier_v1` and `phase4_tier_stability_v1` were frozen in ADR-030 before any tier existed. The first selects a penalty from a fixed six-value grid — admissibility first (6-24 tiers, singleton rate <= 0.20, no tier holding more than 25% of the 300-player board, boundaries separating more than a typical within-tier adjacent pair), then the highest bootstrap adjusted Rand index among the admissible. The second decides whether the promoted segmentation may be put in front of a drafter. `docs/MODELING.md` section 14 names PELT as the primary candidate and exact quantile-dispersion dynamic programming as the alternative, to be reached only when the primary proves unstable under measured tests.

The study ran on development folds only, at the draw count and ranking statistic ADR-034 had already fixed (10,000 draws, `median_vorp`), with 200 bootstrap replicates per scenario over six scenarios — 1,200 replicates in total, each re-ranking as well as re-segmenting, because the fair ranks come from the same draws.

**Decision:** the promoted segmentation is **`dp_quantile`** (`dp_quantile_wasserstein_v1`) at **penalty 1.0**, and **the frozen stability gate fails on boundary agreement**. Tiers are published anyway, with the failure recorded in the model card, the tier-method report and the build metadata, because tier *membership* passes every other clause and is useful; tier *boundaries* are not sharply located and the artifacts must not imply that they are.

**Evidence:** PELT was tried first and refused, so the escalation is a measured failure rather than a preference:

| Criterion | Threshold | `pelt_rbf` @ 1.0 | `dp_quantile` @ 1.0 |
|---|---|---|---|
| bootstrap adjusted Rand | >= 0.60 | 0.7726 | **0.8649** |
| boundary agreement | >= 0.50 | 0.3336 **fail** | 0.2394 **fail** |
| singleton rate | <= 0.20 | 0.1381 | **0.0396** |
| tier-count CV | <= 0.25 | 0.1061 | **0.0454** |
| monotonic tier pairs | >= 0.80 | 0.6560 **fail** | **0.8448** |
| cross-preset ARI | >= 0.50 | 0.4316 **fail** | **0.5288** |

The alternative fixes two of PELT's three failures and improves five of the six quantities. It does not fix the third, and no further algorithm is declared.

**Why boundary agreement fails, measured rather than guessed.** Across 1,200 replicates the segmentation used **283 of the 299 possible cut sites at least once, and only 4 were reproduced by a majority**. The four are real: ranks 267 (0.995), 99 (0.680), 16 (0.587) and 68 (0.585). Everything else is spread thinly. The boundary diagnostics say the same thing in units a drafter would recognise — the median promoted boundary sits on a **0.55-point** P50 cliff against a P10-P90 width of 80-130 points, and the median probability that the player just below a boundary outscores the player just above it is **0.4972**. A coin flip.

So simulated VORP declines almost smoothly down a 300-deep board, and "where a tier ends" is mostly not an identified quantity. The frozen admissibility rule then demands more cuts than the data supports: `max_largest_tier_share = 0.25` forbids any tier larger than 75 players, but the deep tail of a 300-player board genuinely *is* one large near-replacement group — at penalty 3.0 the segmentation wants tiers of 82 and 110 — so the rule forces the tail to be sliced, and slices inside a flat region are exactly what a bootstrap cannot reproduce. The grid shows the trap directly: penalty 3.0 reaches boundary agreement 0.5167 and penalty 8.0 reaches 0.5000, and **both are inadmissible on largest tier share** (0.3409 and 0.3978). The two frozen rules cannot both be satisfied on this distribution.

**Bootstrap ARI 0.865 beside boundary agreement 0.239 is not a contradiction**, it is the finding: which group a player belongs to is reproducible, where the group ends is not. Realized-VORP monotonicity agrees — mean realized VORP falls across 0.845 of adjacent tier pairs, so the groups carry real signal even though their edges are soft.

**What was not done.** No threshold was changed after seeing it fail. No penalty outside the frozen grid was tried, and the admissible-but-better-looking penalty 3.0 was not substituted for the one the rule selected. No boundary was moved by hand. The escalation to the alternative is the response ADR-030 declared in advance for exactly this case, and it was taken only after PELT's measured failure.

**Consequences:** the Phase-4 exit criterion for tier stability is **not satisfied**, and is reported as not satisfied. Tier artifacts ship with `tier_stability_gate: "fail"` in their build metadata and a limitation in the model card, so no consumer can read a boundary as sharper than it is. `docs/MODELING.md` section 14 gains the measurement. The remedy is a Phase-6+ decision, not an edit here: either publish fewer, wider tiers by relaxing `max_largest_tier_share` for the undifferentiated tail (a new rule version with its own evidence), or present tier membership with an explicit boundary-confidence band instead of a hard line. Both are new decisions and both need their own gate.

## ADR-036 — The sealed 2025 holdout was evaluated once, and the production model passed

**Date:** 2026-08-19 (Phase 4, stage E)

**Status:** accepted

**Context:** ADR-025 sealed season 2025 structurally: `load_modeling_dataset` drops it before anything sees the frame, the fold generator refuses to build a fold that validates it, and the only path through requires an explicit `FinalEvalAuthorization` carrying a fixed token and a written reason. ADR-030 froze `phase4_final_holdout_v1` — the acceptance rule — before any Phase-4 model existed. The predeclared primary slice is the full universe against baseline **B0**; the ADR-025 diagnostic slices are reported beside it and are explicitly *not* part of the gate.

Freeze checkpoint `2f0e725` fixed the architecture, calibration, target scale, training window, ranking statistic, draw count, tier algorithm and tier penalty. That commit exists so that the holdout demonstrably could not have informed any of them.

**Decision:** the holdout was consumed **once**, at `2f0e725`, with `--window W1_all_history` and the required token. It **passed**. No parameter, threshold, feature or rule was changed afterwards, and the holdout is now spent: it can never again serve as an untouched test of this project.

**Result — full universe, 3,309 rows, 12 cells, macro over position × scoring:**

| Model | MAE | RMSE | Spearman | Kendall | Pinball | P10-P90 cov | P10-P90 width | Top-K |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B0 | 23.93 | 42.06 | 0.679 | 0.546 | 9.331 | 0.808 | 80.7 | 0.472 |
| **CB** | **20.19** | **38.75** | **0.780** | **0.648** | **7.197** | 0.845 | 56.9 | 0.521 |

Paired deltas, 1,000 block-bootstrap replicates: **MAE −3.738 (95% CI −4.364 to −3.102)**, **mean pinball −2.134 (−2.377 to −1.874)**, **Spearman +0.1015 (+0.082 to +0.122)**. Top-K recall +0.049 (−0.017 to +0.083) is not significant and is not required by the rule. Every clause passed: both intervals exclude zero, Spearman improved rather than regressed, no position exceeded a tolerance, positional P10-P90 coverage ran 0.803-0.879 inside the 0.60-0.95 band, and **no production quantile crossed** — 0.0000 against a bar of exactly zero.

**Diagnostics (not part of the gate).** CB improves MAE and pinball on **every** predeclared slice:

| Slice | n | B0 MAE | CB MAE | B0 Spearman | CB Spearman |
|---|---:|---:|---:|---:|---:|
| QB | 432 | 37.22 | 29.92 | 0.675 | 0.753 |
| RB | 789 | 26.03 | 23.74 | 0.643 | 0.744 |
| TE | 708 | 14.62 | 12.35 | 0.685 | 0.819 |
| WR | 1380 | 17.86 | 14.77 | 0.676 | 0.803 |
| rookie | 318 | 34.29 | 29.83 | 0.459 | 0.630 |
| veteran | 2991 | 22.87 | 19.14 | 0.687 | 0.786 |
| information-rich | 1113 | 44.89 | 42.36 | 0.688 | 0.718 |
| low-information | 2196 | 14.76 | 10.20 | 0.340 | 0.582 |
| depth observed at anchor | 1647 | 38.27 | 35.67 | 0.700 | 0.741 |
| prior-season role proxy | 591 | 10.61 | 8.74 | 0.358 | 0.326 |
| depth unavailable | 1071 | 6.61 | 0.74 | 0.048 | 0.020 |

Rookie coverage rises from 0.675 to 0.747, which matters more than the MAE: the baseline's rookie intervals were the least honest thing it produced. The two slices where Spearman falls (`prior_season_role_proxy`, `depth_unavailable`) are the two where MAE is smallest and nearly every player scores near zero, so their rank correlation is close to noise in both models; reporting them unflattered is the point of a predeclared slice.

**A caveat that should not be smoothed over.** CB's holdout MAE (20.19) is *better* than its development MAE (21.91), and its coverage is closer to nominal (0.845 against 0.827). A holdout beating development is a signal to check for leakage, so it was checked: the 2025 fold trains on 2014-2024, the longest training window any fold gets, while the development folds train on 6-10 seasons; and 2025 carries the only draft-time depth observations in the dataset (ADR-018), so its feature rows are the richest in the project. Both explanations are structural and were known before the holdout ran. The seal itself is proved by construction — `tests/model/test_folds_and_holdout.py` poisons every 2025 label and shows a development run stays byte-identical.

**Consequences:** CB is licensed for production, and `--allow-unsealed` may now extend the training window through 2025. Nothing else follows: a passing holdout does not license re-running a development comparison against 2025, and it does not repair the two gates that failed (ADR-034's convergence fallback, ADR-035's tier boundary stability). Those remain published limitations of a model that is otherwise validated.

## ADR-037 — The production model artifact and the 2026 current build

**Date:** 2026-08-19 (Phase 4, post-holdout)

**Status:** accepted

**Context:** ADR-036 licensed CB for production. What remained was to say precisely what "the production model" *is* as a file, and how a build that runs before the 2026 season anchor is allowed to talk about 2026.

**Decision — the model artifact.** `intrinsic-cb-hurdle-v1`, trained on **2014-2025** under window W1, saved as `intrinsic_model_artifact_v1`. Every group (position × scoring preset × quantile, plus the hurdle's two components) is a gzipped LightGBM booster with `mtime=0` so the bytes are reproducible, and each carries its own SHA-256. `ProductionModel.load` verifies every digest before use and refuses a mismatch. The artifact records **two** hashes, because they answer different questions: `feature_set_hash` `7203befaa5be25a2` (`intrinsic_core_v1`) pins which 78 columns the model consumes, and `feature_schema_hash` `c495ba3177dcb989` (`historical_features_v1`) pins the dataset's whole column contract. `assert_compatible` refuses to predict when either disagrees, so a dataset rebuild that quietly changes a column cannot silently change a board. The dataset manifest's content hashes are stored alongside them.

Training through 2025 is gated: `train-production --allow-unsealed` requires the same confirmation token as the holdout and refuses unless the holdout has already been consumed. The seal is one-way and the gate says so in code, not only in prose.

**Decision — what a 2026 build may know.** `current_build_as_of_v1` sets the information cutoff to `min(as_of, season anchor)`. A build that runs *before* the 2026 anchor uses its own timestamp, not the anchor: the anchor is in the future and pretending otherwise would let a build claim knowledge it does not have. A build that runs after the anchor uses the anchor, so a board is not silently refreshed with in-season information. The cutoff, its rule version and both timestamps are written into the build metadata.

Target-season statistics are not loaded at all for a current build (`include_target_statistics=False`). This is correct in general rather than a workaround for 2026 specifically: a preseason board may not consume the season it is predicting, and the historical loader's own behaviour — nflverse returns 404 for a season that has not been played — is a symptom of the same fact, not the reason for the rule.

**Decision — current status is metadata, never signal.** Today's roster status and team annotate a published row and can remove a retired player from the board, but they never enter a prediction. They have no development-era support and could not have been validated, so treating them as features would put an unvalidated input into a validated model.

**Decision — the tier artifacts ship with their failure attached.** `CurrentBuildConfig` records `tier_algorithm`, `tier_algorithm_version`, `tier_penalty` and `tier_stability_gate`, and the production value of the last is **`"fail"`** (ADR-035). A consumer of a Tier artifact can therefore see, from the artifact alone, that the boundaries are not sharply located. Publishing tiers without that field would have been the dishonest option; not publishing them at all would have left the artifact contract untested and the phase's deliverable unbuilt.

**Consequences:** the fixture stub `fixture-stub-0` is replaced by a real, versioned, digest-verified model for every launch preset. `models/` holds the artifact and **is committed**, not gitignored: `PRD.md` section 15 requires every production model artifact needed for deterministic inference to be versioned, and a digest-verified 15 MB of gzipped LightGBM text is the price of a board that can be reproduced months later. `train-production` is the one command that makes it, and a promoted model replaces the previous directory rather than accumulating beside it. The Phase-6 frontend must surface the tier stability caveat rather than drawing a hard line and leaving the reader to assume it was measured as sharp.

## ADR-038 — Point-in-time market history lives on a dedicated long-lived `market-data` branch

**Date:** 2026-08-20 (Phase 5, before the first retained snapshot)

**Status:** accepted

**Context:** ADR-006 requires point-in-time market history to be persisted in a durable versioned mechanism separate from transient Actions artifacts, and ADR-010 makes that history the *only* route to a future learned arbitrage model: MFL's historical export is a season-long aggregate recomputed at request time, so a price we do not capture on the day is a price that can never be reconstructed. `PRD.md` section 15 suggests a dedicated data branch. This ADR is written **before** the first snapshot is retained, because a retention scheme chosen after a month of snapshots exist is a migration rather than a decision.

**Decision — the store.** Snapshots live on a dedicated, permanently long-lived Git branch named **`market-data`**, in the same repository, sharing no history with `main` (an orphan branch). It is not a feature branch, is never merged into `main` and never rebased. Normal Phase-5 source code changes go on the ordinary implementation branch and its pull request; nothing but captures is ever committed to `market-data`.

Reasons, in order of weight: Actions artifacts expire and these captures must not; a data branch keeps a daily binary churn out of code review; Git already supplies immutable history and content addressing; and Phase 7's scheduled workflow can push to exactly the same store without a new mechanism.

**Decision — the layout.** Immutable, timestamp-keyed, one directory per retrieval run:

```text
market/myfantasyleague/<season>/<YYYY-MM-DDTHH-MM-SSZ>/
    manifest.json                        # schemas/market_snapshot_manifest.schema.json
    players.raw.json.gz                  # exact MFL player-directory payload bytes
    cohorts/<cohort_id>/adp.raw.json.gz  # exact MFL ADP payload bytes, one per cohort
    market.normalized.json.gz            # normalized, identity-resolved quotes
status/sleeper/<season>/<YYYY-MM-DDTHH-MM-SSZ>/
    manifest.json
    status.normalized.json.gz            # normalized Sleeper current-status rows
```

The `status/` prefix applies the same discipline to Sleeper current-state captures. It is retained for a different reason from the market prefix — not as future training data, which ADR-044 forbids, but so that a status artifact can be rebuilt offline and byte-for-byte from evidence rather than from a live feed that has since moved. Only the *normalized* Sleeper rows are retained; the 14.6 MB raw player map is not, because nothing downstream reads a field outside the normalized contract.

**Decision — what a snapshot must record.** `manifest.json` carries everything needed to reconstruct the capture's meaning without the code that wrote it: source id, target season, adapter version, source-policy/licence version, capture (retrieval) timestamp, the MFL response `timestamp` **as vendor response metadata only**, the filters actually sent per cohort, `totalDrafts`/`totalPicks` where supplied, raw and normalized content hashes, the player-directory hash, row counts, identity-resolution counts, cohort exact/approximate status, and the code SHA when available.

`source_as_of_utc` is **never** populated from MFL's response `timestamp`. That field is response-generation time (`docs/DATA_SOURCES.md` 13.5) and treating it as a data-as-of time would manufacture a freshness claim.

**Decision — append-only semantics.** A timestamped snapshot directory is immutable. Writing a *new* timestamp appends. Writing an *existing* path whose content hashes match is an idempotent no-op, so a retried workflow run is safe. Writing an existing path with different content **fails closed** and writes nothing. A later snapshot may never mutate an earlier one, and `ffdraft validate-market-history` re-hashes every retained file against its manifest so tampering or truncation is detected rather than assumed away.

**Consequences:** the repository stays private (ADR-016 still binds through Phase 6), so retaining a vendor payload here is a private research cache and not redistribution. `market-data` must be excluded from any future release archive or Pages publish. The store grows by roughly one hundred kilobytes a day at the retained cohort count, which is affordable for the three seasons ADR-010 needs before a learned arbitrage model can be revisited. Phase 7 owns scheduling the capture; Phase 5 ships the command and a manually triggered workflow, which is the minimum needed to prove the path works.

**Revisit if:** the branch outgrows what a clone can carry (move to release assets keyed by the same layout), or the repository becomes public and the retained vendor payloads need a redistribution review first.

## ADR-039 — The Phase-5 cohort sufficiency rule, frozen before its measurement

**Date:** 2026-08-20 (Phase 5, before the cohort measurement was run)

**Status:** accepted

**Context:** ADR-012 chose the widest reliable MFL cohort and required the measurement to be repeated at the start of Phase 5, because the 2026-08-17 counts came from only 410 aggregated drafts. The risk in repeating it is obvious: run the measurement first, then pick the threshold that blesses whichever cohort looks appealing. Phase 4 solved the same problem by writing the rule into code before the run that decided it (ADR-030), and Phase 5 does the same.

**Decision — the rule.** `phase5_cohort_v1`, implemented in `ffdraft.market.cohorts` as a frozen dataclass with a pure evaluator. A candidate cohort is **sufficient** only if all of:

| Clause | Bound | Why this bound |
|---|---:|---|
| priced players | >= 200 | A structural floor. The published board is 300 deep; a cohort pricing fewer than 200 players cannot describe it. |
| cohort drafts (`totalDrafts`) | >= 300 | The 2026-08-17 unfiltered aggregate carried 410 drafts and was already judged usable. Three hundred is the point below which a cohort is thinner than the evidence ADR-012 was written against. |
| top-100 fair-board coverage | >= 0.95 | The top 100 is where a draft is decided. Five missing prices out of a hundred is the most an arbitrage board can lose there and still be worth reading. |
| top-150 fair-board coverage | >= 0.90 | The deeper board tolerates more gaps, because a missing price there costs one row rather than a first-round decision. |
| median `draftsSelectedIn` over priced top-150 players | >= 25 | Cohort-level draft counts can be inflated by drafts that touched only a handful of players. The per-player median is the direct question: how many drafts actually priced *this* player? |
| identity coverage | >= 0.95 | The launch identity threshold (`docs/DATA_CONTRACTS.md` 12). A cohort we cannot join is not a cohort we can publish. |

**Decision — the selection policy.** For each launch (scoring preset, league size) pair, candidates are ordered by **specificity** — a cohort constraining both scoring and league size outranks one constraining a single axis, which outranks the unfiltered aggregate — and the **most specific sufficient** candidate wins. If no specific candidate is sufficient, the widest sufficient candidate wins. If nothing is sufficient, the widest candidate is used anyway and the assignment is flagged `cohort_insufficient`; a market that is thin is still the market, and refusing to publish would help nobody.

Specificity never beats sufficiency. A cohort whose filter text exactly matches a preset but which prices 40 players loses to the unfiltered aggregate, and the rule says so before the numbers are known.

**Decision — HALF-PPR can never be exact.** MFL exposes `IS_PPR` as a boolean. There is no verified filter that means half-PPR, so every HALF assignment is `cohort_approximate` regardless of what the measurement shows. Calling it exact would be a truthfulness failure of exactly the kind ADR-012 exists to prevent.

**Consequences:** the measurement command is offline and reproducible — it reads a retained snapshot (ADR-038) rather than the network, so its report can be regenerated and diffed. The selection is recorded per preset with the filters actually sent, the sufficiency verdict per clause, and the exact/approximate flag. Re-running the rule against a later snapshot may legitimately select a different cohort as the draft season matures; that is the rule working, and each build records which cohort it used.

**Clarification (2026-08-20, before the measurement was run).** The measured population is **core positions only** — QB/RB/WR/TE. No bound above changes; this fixes what the bounds are counted over, and it is recorded here because the first capture made the ambiguity visible before the decisive measurement existed.

MFL's ADP export also prices kickers, team defences and IDP. Every clause above is written about the published board, which is core-position only, and the identity clause cites `docs/DATA_CONTRACTS.md` 12, which defines its threshold over "current model-eligible QB/RB/WR/TE players". Counting a kicker in `priced_players` would inflate it, and counting one in the identity denominator would depress coverage for a population the threshold was never about — the first 2026 capture showed 360 unfiltered rows against 342 non-team-unit rows and 297 resolutions, a difference driven almost entirely by positions this project does not model. `total_rows`, `non_core_rows` and `unclassified_rows` are reported alongside so the whole payload stays visible; only the core-position counts feed the rule.

A row is core when the MFL player directory's position token parses exactly to QB/RB/WR/TE. Rows the directory cannot position at all are counted as `unclassified_rows` and excluded from both numerator and denominator, because an unclassifiable row is a directory gap worth seeing rather than a coverage failure to absorb.

**Revisit if:** MFL publishes a half-PPR filter or a per-cohort dispersion statistic, or a season of retained snapshots shows a clause is systematically un-meetable and the bound was wrong rather than the source.

## ADR-040 — A0, the deterministic arbitrage baseline, frozen before its ranking

**Date:** 2026-08-20 (Phase 5, before the 2026 arbitrage board was produced)

**Status:** accepted. Implements ADR-003 and ADR-010.

**Context:** V1 ships `arbitrage_mode = baseline` (ADR-010). What that baseline computes has to be fixed before anyone looks at which players it likes, for the same reason every Phase-4 rule was.

**Decision — the raw quantity stays raw.**

```text
rank_gap = market_adp - fair_rank
```

Positive means the model would take the player earlier than the market does — a bargain. Zero is agreement. Negative means the market is paying up relative to intrinsic value. This is published on every row and is never replaced by a derived score.

**Decision — draft-region normalization is a log ratio.**

```text
regional_value_gap = ln(market_adp / fair_rank)
```

Zero is exact agreement, positive is a bargain and negative is a market premium, with the same sign convention as `rank_gap`. It is used because the same absolute gap means different things in different regions of a draft: eight picks between fair rank 3 and ADP 11 is a round of value in the first round; eight picks between 180 and 188 is noise. A ratio says that directly, is monotone in `market_adp` for a fixed fair rank, and has no fitted parameter to tune. Both `market_adp > 0` and `fair_rank >= 1` hold by contract, so the logarithm is always finite.

**Decision — the score is a within-preset percentile of `regional_value_gap`.** `arbitrage_score` is the midpoint percentile of a row's `regional_value_gap` within its own (league preset, scoring preset) block, on 0-100, rounded to two decimals, with tied gaps receiving the mean of their group's midpoint percentiles. It is an *ordering*, not a magnitude: 100 means "the biggest bargain signal on this board", not "worth 100 of anything". Percentile rather than an affine transform because the gap's scale depends on how deep the market board runs, and any fixed linear mapping would pin most rows at one end.

**Decision — no reliability multiplier.** Market-data quality reaches the reader through `confidence` and `quality_flags` (ADR-041) and nowhere else. Folding a reliability weight into the score would produce a number that is neither a clean ordering of the signal nor an honest statement about the data, and would make two rows with the same gap incomparable for a reason the reader cannot see.

**Decision — what stays null.** Under `arbitrage_mode = baseline`, `expected_surplus_vorp` and `p_positive_surplus` are null on every row, `market_adp_sd` is null because MFL publishes no standard deviation, and `market_trend` is null until ADR-042's history requirement is met. None of them is approximated by a stand-in.

**Decision — fair rank, not tier.** A0 consumes the promoted median-simulated-VORP fair rank (ADR-034) and never the tier ordinal or a tier edge. Tier boundaries failed their stability gate (ADR-035); fair rank did not, and the two must not be confused. The tier instability therefore does *not* become an arbitrage confidence penalty, because A0 does not depend on the quantity that is unstable.

**Consequences:** the method version `a0_rank_gap_v1` is recorded in the arbitrage method card, in `build_metadata.json` and on the build. Changing the formula is a new version with its own ADR, not an edit. Because the score is a within-block percentile, an arbitrage board cannot be compared row-for-row across presets by score alone — `rank_gap` and `regional_value_gap` are the cross-preset comparable quantities, and both are published.

## ADR-041 — Arbitrage confidence is a data-quality rubric, not a probability

**Date:** 2026-08-20 (Phase 5, before the 2026 arbitrage board was produced)

**Status:** accepted

**Context:** `arbitrage_record.confidence` takes `high|medium|low|unknown`. In baseline mode there is no fitted model and therefore no probability of anything, so the field has to mean something else — or it would be read as one.

**Decision.** `confidence` states **how much the market price on this row can be trusted as a description of the reader's league**. It is computed by `phase5_confidence_v1`, a deterministic rubric over observable source properties, evaluated in a fixed order so that exactly one clause decides and Phase 6 can say which:

1. **unknown** — no market sample size at all.
2. **low** — any of: the cohort failed ADR-039's sufficiency rule; fewer than 30 drafts priced the player; identity resolved through the secondary (unlicensed-mirror) bridge only; the snapshot is older than the market freshness budget.
3. **high** — all of: the cohort is *exact* for this preset; at least 200 drafts priced the player; the snapshot is fresh; identity resolved through the primary bridge or both.
4. **medium** — everything else.

Every fired clause is recorded, so a row can be explained rather than merely labelled.

**Decision — dispersion is described, not scored.** `adp_low`/`adp_high` come from MFL's `minPick`/`maxPick`, which are extreme order statistics: they widen as more drafts are sampled. Two players with different sample sizes therefore cannot be compared on that range, and using it as a confidence input would systematically punish the best-sampled players. It is published, and a `wide_market_range` flag fires when the range spans five rounds or more, but it does not move the confidence tier.

**Observed (2026-08-20).** At the launch sample size — roughly 125 drafts per cohort — `wide_market_range` fires on 1,914 of 2,124 rows. The flag is *true*: a min-to-max span really does exceed five rounds for most players. It is also useless as a discriminator, and the honest response is to say so rather than to move the bound until the flag looks selective. Phase 6 should render `market_adp_low`/`market_adp_high` directly, which every row carries, and treat the flag as a footnote.

**Decision — the flag vocabulary.** `cohort_approximate`, `cohort_insufficient`, `low_market_sample`, `wide_market_range`, `insufficient_trend_history`, `market_snapshot_stale`, `secondary_identity_bridge_only`. Flags are additive and orthogonal to the tier; a `medium` row can carry three of them.

**Consequences:** `confidence` never appears in the score arithmetic (ADR-040), so a reader can sort by signal and filter by data quality independently. Because HALF is permanently approximate (ADR-039), HALF rows cannot reach `high`; that is the source's limitation stated plainly rather than smoothed over.

## ADR-042 — Market trend is a trailing seven-day slope over our own retained snapshots

**Date:** 2026-08-20 (Phase 5)

**Status:** accepted

**Context:** `arbitrage_record.market_trend` exists in the contract and has never had a definition. MFL's historical export cannot supply one (ADR-010): it is a season aggregate, not a series.

**Decision — the definition.** `phase5_trend_v1`. Over the retained snapshots (ADR-038) of the **same source, season and cohort**, in the seven days ending at the latest snapshot, fit an ordinary least-squares line of `market_adp` on days elapsed and publish

```text
market_trend = -slope        # picks per day
```

so that **positive means the player is moving earlier — getting more expensive**, matching the sign convention of `rank_gap`.

**Decision — the sufficiency requirement.** At least **three distinct observation days** spanning at least **three days**. Below that, `market_trend` is null and the row carries `insufficient_trend_history`. The window length never silently changes: a "7-day trend" computed over whatever history happens to exist would mean a different thing on every row, which is worse than no number.

**Decision — the mechanics.** Observations are keyed by canonical `player_id`; cohorts are never mixed, because a change of cohort changes the population being priced and would masquerade as movement. Duplicate snapshot timestamps are impossible by the store's own uniqueness rule; multiple snapshots within one day are all used as observations while still counting as one observation *day*. No outlier rejection: with three to seven points there is nothing to reject robustly, and silently dropping a point is how a trend becomes an artefact.

**Consequences:** the first production snapshot has no history, so **every 2026 launch row publishes `market_trend = null` with `insufficient_trend_history`**. That is the correct output and must not be replaced by a fabricated movement. The infrastructure and its tests exist now, driven by synthetic multi-day histories, so the field becomes informative on its own as the store fills — roughly three days after daily capture begins.

## ADR-043 — Current player status is a separate canonical artifact, and it is annotation only

**Date:** 2026-08-20 (Phase 5)

**Status:** accepted. Implements ADR-011 for the public layer.

**Context:** ADR-011 named Sleeper the current injury/status source. Phase 6 wants that data on the draft sheet. Two ways to deliver it are wrong: copying mutable injury text onto all nine tier rows per player (and again onto every arbitrage row), and letting it near the model.

**Decision — a dedicated artifact.** `player_status.json` / `player_status.csv`, one row per canonical `player_id`, validated against `schemas/player_status.schema.json` (1.0). Phase 6 joins it to Tier and Arbitrage rows in the browser by `player_id`. Keeping it physically separate keeps a nine-fold duplication out of the payload and keeps mutable current-state data out of artifacts whose numbers come from a frozen model.

**Decision — the fields.** nflverse roster status, team and depth-chart position; Sleeper `status`, `injury_status`, `injury_body_part`, `injury_notes`, `injury_start_date`, `practice_participation`, `practice_description`, `depth_chart_position`, `depth_chart_order`; the observation time; the contributing source ids; quality flags. The Sleeper contract (`sleeper_player_status`) moves to **1.1** to carry the three fields it did not previously normalize. All of them are nullable: Sleeper legitimately omits injury fields for healthy players, and making them required would force a fabricated value.

**Decision — the join direction is unchanged.** nflverse → Sleeper on `sleeper_id` (ADR-011/ADR-019). Sleeper's own `gsis_id` remains a cross-check that fails the record closed on a mismatch, never a key.

**Decision — annotation only, proved by test.** No status field may enter the intrinsic feature matrix, a projection, a VORP, a fair rank, a tier, or an arbitrage score. A test mutates every status field on a fixture and asserts the tier and arbitrage artifacts are byte-identical. The intrinsic model was validated on `intrinsic_core_v1` and on nothing else; a current-state field has no development-era support and could not have been.

**Decision — degraded mode.** If Sleeper is unreachable the build does not fail. nflverse roster status still populates the artifact, every Sleeper-specific field is null, the source is recorded `failed` in `build_metadata.json` with a warning, and the Tier board is untouched. A market or status outage may never invalidate or retrain the intrinsic model.

**Consequences:** Sleeper's non-commercial obligation (ADR-013 note, `docs/SECURITY_LICENSE.md` 10) now binds a published artifact, so the attribution and source metadata travel with the build for Phase 6's methodology panel. `player_status` joins the artifact envelope's `artifact` vocabulary, which is an additive change to a 1.0 contract.

**Amendment (2026-10-02, ADR-101).** "Annotation only" is narrowed to what it always protected: **no status field may enter a model, a projection, a VORP, a fair rank, a tier, an arbitrage score or a calibration figure** — that firewall, and the byte-identical test that proves it, are unchanged. What changes is that the in-season decision surfaces may now *read* status to decide eligibility and presentation (who can win a Start/Sit verdict, be Pick of the Week, lead the actionable ROS ranking, or be suggested as a trade target). See ADR-101.

## ADR-044 — Richer lagged historical injury features are a 2027 intrinsic-refresh candidate, not a Phase-5 addition

**Date:** 2026-08-20 (Phase 5)

**Status:** accepted

**Context:** integrating Sleeper's current injury data makes an adjacent idea tempting: nflverse publishes historical weekly injury reports, so the intrinsic model could learn from prior-season injury history. It probably should, eventually. It must not now.

**Decision.** No injury feature is added to `intrinsic_core_v1`, no `intrinsic_core_v2` is created, and `intrinsic-cb-hurdle-v1` is not retrained during Phase 5. The idea is recorded as a **2027 intrinsic-refresh candidate** in `docs/MODELING.md` and carried in `SESSION_STATE.md`'s open questions.

**Why not now.** Adding the family would require a new feature-set version, a full historical feature rebuild, a new rolling evaluation and a new candidate comparison — and, critically, a **new final holdout**. The 2025 holdout was evaluated once and is spent (ADR-036). There is no untouched season left to promote a new feature set against in 2026, and promoting one without a holdout would abandon the discipline that makes every other number in this project mean something.

**What a future refresh may investigate** (only if each can be reconstructed leakage-safely against the draft anchor, and the licensing and semantics still hold): prior-season injury-report weeks; repeated limited/DNP practice patterns; prior-season games missed by injury category; recurring body-part or injury-category signals.

**Decision — current annotations are not a substitute.** The Sleeper status artifact (ADR-043) describes *today*. It is not a model feature, it is not a proxy for one, and a reader who sees an injury badge next to a fair rank is seeing two independent things — a frozen preseason projection, and a current-state note the projection has never seen.

**Revisit at:** the 2027 model refresh, which gets its own feature-set version and its own untouched evaluation season.

## ADR-045 — A redraft board may only be priced by redraft drafts (`phase5_cohort_v2`)

**Date:** 2026-08-20 (Phase 5, after the `phase5_cohort_v1` measurement)

**Status:** accepted. Supersedes ADR-039's rule version; ADR-039's bounds are unchanged and its report is preserved.

**Context.** `phase5_cohort_v1` ran and selected `ppr` for the PPR presets and the unfiltered aggregate for the rest — both comfortably sufficient on every clause. Then the resulting board was read, and 2026 rookies came out as enormous market bargains-in-reverse: the model ranked them deep and the market appeared to be taking them in the third round.

Comparing cohorts inside the retained snapshot — which is what a retained store is for — showed why:

| player | `ppr` | `unfiltered` | `IS_KEEPER=N` |
|---|---:|---:|---:|
| Ty Simpson | 35.1 | 35.6 | 162.3 |
| Emmett Johnson | 50.1 | 50.4 | 193.1 |
| Chris Bell | 40.3 | 39.9 | 187.9 |
| Eli Stowers | 28.3 | 28.2 | 131.6 |
| Jeremiyah Love | 11.4 | 11.7 | 31.2 |
| Bijan Robinson | 2.5 | 2.5 | 2.6 |
| Amon-Ra St. Brown | 9.8 | 9.8 | 10.5 |
| De'Von Achane | 17.5 | 17.3 | 18.5 |

Rookies move by a factor of three to five; established veterans do not move at all. That is the signature of **dynasty rookie drafts** inside the aggregate: only rookies are selectable in one, so a rookie's "average pick" there is a pick number in a rookie-only draft, not a redraft ADP. Publishing it as one would say something false about roughly forty players — precisely the truthfulness failure ADR-012 exists to prevent.

A second capture separated the two available format filters and settled which was responsible. `IS_MOCK=0` returns **426 drafts, identical to unfiltered**: there are no mock drafts in this aggregate and that filter does nothing. `IS_KEEPER=N` returns 125. So keeper and dynasty leagues are 301 of 426 drafts, and they are the entire contamination.

**Decision.** `phase5_cohort_v2` adds exactly one clause, and it is a *qualifying* condition rather than a threshold: **a cohort may serve this project's board only if its filters exclude keeper and dynasty drafts.** `config/league-defaults.yaml` declares `season_mode: redraft`; a price for a redraft board has to come from redraft drafts, the same way a PPR preset may not be served by an `IS_PPR=0` cohort. It sits beside the existing "must not contradict the preset" check, not among the sufficiency bounds.

**No bound moved.** `min_priced_players`, `min_total_drafts`, both board-coverage clauses, the per-player median and the identity threshold are all exactly as ADR-039 froze them.

**Consequence, published rather than repaired.** Every keeper-free cohort fails `min_total_drafts` (125 and 115 against 300), because filtering to real redraft leagues necessarily shrinks the cohort-level count. No qualifying candidate is sufficient, so the rule falls through to its own documented last resort: use the widest qualifying candidate and flag it. The 2026 board therefore ships from `no-keeper` (and `ppr-no-keeper` for PPR), with `cohort_insufficient` on every row and consequently `low` confidence on every row, each carrying the reason that fired.

That is a worse-looking confidence distribution than v1 would have produced and it is the honest one. The alternative was a board whose rookie prices were wrong, and ADR-035 already set this project's precedent: when a frozen rule produces an awkward result, publish the result with its failure attached rather than repair it mid-flight.

**Open question, deliberately not answered here.** The evidence suggests `min_total_drafts` may be the wrong instrument for a *filtered* cohort. Filtering shrinks the cohort-level count structurally while leaving per-player evidence intact: `no-keeper` carries 125 drafts but a **median of 105 drafts per top-150 player**, against `ppr`'s 129 and a bar of 25 — and it has the best top-150 board coverage of any cohort measured (0.967). ADR-039 introduced the median clause precisely because cohort-level counts are inflatable, and it is the only clause any format-pure or preset-specific cohort fails. Re-specifying or removing it is a **new decision needing its own rule version and its own evidence**, and it must not be done in the same breath as reading the result it would change.

**A second open question, also left alone.** When nothing is sufficient, the fallback takes the *widest* qualifying candidate, because ADR-039 reasoned that a failed rule should fall back on more data. Here that hands the PPR presets `no-mock-no-keeper` (125 drafts, all scoring) rather than `ppr-no-keeper` (115 drafts, PPR only) — trading scoring specificity for an eight-per-cent larger sample. Whether a fallback should prefer specificity when the candidates are this close is a genuine question, and answering it *after* seeing which cohort it picks is exactly the trap this ADR is written to avoid. The dilution is roughly ten non-PPR drafts out of 125 and is covered by the report's composition caveat.

**Revisit when:** the volume clause is re-specified with evidence, MFL exposes a redraft-only or half-PPR filter, or the non-keeper cohort's own draft count clears the existing bar as the season matures — at which point the same rule selects it without any change at all.

---

### Amendment (2026-08-22, Phase 7) — the production capture did not retain a cohort this rule can choose

**Status:** implementation correction. **No threshold, clause or rule version changed.**

The first production run of `daily-refresh.yml` failed at cohort selection with

```
ValueError: no cohort qualifies for HALF/10-team; a board cannot be priced by a cohort
that contradicts it (ADR-039/ADR-045)
```

and the diagnosis is entirely on this ADR's side of the line. `phase5_cohort_v2` made
"excludes keeper and dynasty drafts" a **qualifying** condition, so a cohort without it can
never be selected however much volume it carries. But `PRODUCTION_COHORT_IDS` — the small set
a routine daily capture retains — was frozen earlier, under `phase5_cohort_v1`, and held
`("unfiltered", "ppr", "std")`. **Not one of those excludes keepers.** A production capture
therefore retained nothing the rule could legally choose, and `select_cohorts` refused to
price a board.

Phase 5 never noticed because the only capture it ever measured was a `study` capture, which
retains all sixteen candidates. The published 2026 board was built from `2026-08-20T14-38-44Z`
— a study snapshot — so the production path had, until now, never actually been run.

**What was wrong, and what was not.** The rule was right and behaved exactly as designed: it
failed closed rather than pricing a redraft board with dynasty rookie drafts in it, which is
the whole point of ADR-045. What was wrong is that the capture retained the wrong bytes. The
fix is therefore to retain what the rule needs, **never** to relax the requirement:

```python
PRODUCTION_COHORT_IDS = ("unfiltered", "no-keeper", "no-mock-no-keeper", "ppr-no-keeper")
```

Those are the three cohorts `_candidates_for` can return for a launch preset, plus
`unfiltered` — which can never be selected, and is retained anyway because ADR-045 was found
by *comparing* a keeper-free cohort against the contaminated aggregate, and keeping the
reference is what lets that comparison be re-run on any day's capture rather than once.
`ppr` and `std` are dropped: neither can be selected now, and `ppr-no-keeper` carries the
PPR axis.

**Why the tests did not catch it.** Every selection test in
`tests/unit/test_market_cohorts.py` handed `select_cohorts` measurements for all sixteen
candidates, so all of them passed on a set no daily capture would ever hold. Two tests now
close that gap: one asserts every launch preset can be priced **from `PRODUCTION_COHORT_IDS`
alone** and that each assignment excludes keepers, and one pins the contaminated reference's
presence and its unselectability.

**Consequences.** Daily captures grow slightly — four cohorts rather than three, still well
inside ADR-038's budget — and the retained per-cohort series for the keeper-free cohorts
continues from `2026-08-20T14-38-44Z`, which already contained all three, so ADR-042's trend
window is not restarted. The two captures taken on 2026-08-22 before this fix hold only the
old three cohorts and are left exactly as they are: the store is append-only, and a snapshot
records what was retrieved at the time, including when what was retrieved turned out to be
the wrong set.

---

## ADR-046 — The frontend presents a tier as a band, never as a line

**Status:** Accepted (2026-08-21, Phase 6)

**Decision:** the Tier Board separates tier groups with **whitespace and a change of surface** and draws no rule, no arrow, no divider stroke and no "value cliff" annotation between two tiers. Tier ordinals and labels are rendered exactly as the artifact publishes them; nothing is merged, split or moved in the browser. The chart, the legend and the player detail each carry a short standing note that tier groups are useful while exact tier edges are statistically soft.

**Why:** ADR-035 published the measurement rather than repairing it. Tier *membership* reproduces — bootstrap ARI 0.865 — while tier *boundaries* do not: boundary agreement 0.239 against a 0.500 bar, only about four of 299 candidate cut sites surviving in a majority across 1,200 replicates, and a median promoted boundary sitting on a 0.55-point P50 cliff against an 80-130-point interval, with P(player below outscores player above) = 0.497. A hard edge drawn between two such players is the interface asserting a quantity the measurement says is not identified. The UX spec's own section 5.4 offered a "value cliff" annotation; that offer predates the measurement and is declined here.

**What was considered and rejected.** Inventing a per-boundary confidence band would be the frontend manufacturing a statistic no artifact publishes — the same failure mode in the opposite direction. The remedy for unstable boundaries is a tier rule with its own evidence (ADR-035's open question), not a visual estimate.

**Consequences:** the board reads as an ordered set of comparable groups rather than as a ladder of thresholds, which is what the measurement supports. A component test asserts the strings "value cliff" and any hard-boundary stroke are absent, so a future contributor restoring the spec's original sketch fails a test rather than quietly overstating the model.

**Revisit if:** a new tier rule passes `phase4_tier_stability_v1`, or a boundary-confidence quantity is added to the tier artifact by a decision with its own evidence.

---

## ADR-047 — The browser explains a shared market condition once, at view level

**Status:** Accepted (2026-08-21, Phase 6)

**Decision:** where every arbitrage row in scope shares one `confidence` label, the Arbitrage view states the condition once at the top of the board and derives the reason from `build_metadata.market.assignments[].failed_clauses`. Per-row confidence remains a table column with an accessible expansion of what the word means. `wide_market_range` earns no per-row badge. `market_trend: null` renders as an em dash with the accessible text "Trend collecting", never as `0`, `Flat` or `No movement`.

To make that possible without embedding a measurement in TypeScript, the arbitrage build now publishes `failed_clauses` on each cohort assignment — the frozen rule's own words, e.g. `total_drafts 125 < 300`. `schemas/build_metadata.schema.json` declares the field; the market block was already `additionalProperties: true`, so no version moved.

**Why:** at launch all 2,122 rows read `low` for one recorded reason (ADR-045). Rendering 2,122 identical unexplained pills would be worse than useless: `confidence` is market-data quality (ADR-041), and an unexplained "low" beside a player's name reads as "the model is unsure about him", which is the opposite of what the field says. The alternative to publishing the clause was hardcoding "125 drafts" in a React component, which would be a stale lie within days as draft season fills the cohort out — the frontend must not become a second, drifting source of a measured number.

The view also shows the median per-player sample size computed over the rows in scope, because the direct evidence is materially better than the cohort-level label suggests and ADR-045 explicitly records that tension rather than resolving it.

**Consequences:** the reason travels in the artifact, so the sentence changes on its own when the market matures and no code changes when the cohort finally clears the bar. A unit test parses the clause format and passes an unrecognised clause through verbatim, so a future `phase5_cohort_v3` degrades to "readable" rather than "invisible".

**Revisit if:** the cohort rule is re-specified, or a build ever publishes a genuinely mixed confidence distribution — at which point the view-level notice suppresses itself and the per-row column carries the signal.

---

## ADR-048 — The frontend's dependency set, and what it is allowed to own

**Status:** Accepted (2026-08-21, Phase 6)

**Decision:** Phase 6 adds four runtime/dev dependencies and no more: **TanStack Table v8** for table state, **d3-scale** and **d3-array** for chart scales and geometry, and **Playwright** for end-to-end and visual QA. React owns state and DOM composition; D3 owns chart mathematics only, and no D3 selection touches a React-managed node. URL query state is `URLSearchParams` read through `useSyncExternalStore`; there is no router.

Explicitly not added: Next.js, any backend framework, Redux, a UI component library, Tailwind, a client router, or a charting framework that would replace the specified geometry.

**Why:** `docs/ARCHITECTURE.md` section 10 already assigned these responsibilities; this ADR records what was actually installed against them. Three tabs do not justify a routing dependency, and a router would add GitHub Pages SPA-fallback complexity to a site that has none. The CSS system is about 900 lines of tokens and component classes, which is smaller than the utility framework that would replace it. TanStack Table is pinned to **v8** rather than the v9 rewrite because v8 is the mature line and this is a launch, not an evaluation.

**One accepted cost.** `eslint-plugin-react-hooks`' compiler rules report that `useReactTable` returns functions the React Compiler cannot memoise, so it skips optimising the two table components. That is a warning, not an error, and it is left visible rather than silenced: the alternative is dropping the table library the UX spec asks for, and two unmemoised components on a 300-row board is not a measurable cost.

**Consequences:** the production bundle is roughly 105 KB gzipped including React. Everything the page needs is a static file under the artifact base path, and an end-to-end test fails any request that leaves localhost, so the browser boundary in `docs/ARCHITECTURE.md` section 3.2 is a check rather than a convention.

**Revisit if:** a chart genuinely needs D3-owned DOM (record the reason), or a fourth board makes hand-rolled tab state worse than a router.

---

## ADR-049 — The retained capture store moves to a separate private repository

**Date:** 2026-08-22 (Phase 7, before the application repository was made public)

**Status:** accepted. **Amends ADR-038**, which is otherwise unchanged and still binding.

**Context:** ADR-038 put the append-only point-in-time capture store on a dedicated long-lived branch named `market-data` **in this repository**, and its consequences paragraph said explicitly that this was safe *because the repository is private*, that the branch "must be excluded from any future release archive or Pages publish", and that the decision should be revisited "if the repository becomes public and the retained vendor payloads need a redistribution review first". ADR-016's amendment then settled that the repository becomes public in Phase 7.

That revisit condition has now fired, and it has an answer that no amount of workflow care could supply: **GitHub visibility is a property of a repository, not of a branch.** There is no private branch inside a public repository. Excluding `market-data` from the Pages artifact and from release packaging — which the workflows do — would not have helped at all, because `git clone` would hand any visitor the whole branch.

What is at stake is not a secret. It is the redistribution position recorded in `docs/SECURITY_LICENSE.md` section 10: the retained MyFantasyLeague payloads and the normalized Sleeper status captures are a **private research cache**, and Sleeper's terms are non-commercial with attribution requested. Publishing thousands of retained vendor payloads is a different act from publishing a derived board with attribution, and it is not one this project has cleared or wants to.

**Decision.** The store keeps every property ADR-038 gave it and changes exactly one: its address.

- It remains **one immutable, append-only, Git-backed history**, on a long-lived branch still named **`market-data`** — keeping the branch name means no command, path, manifest or document that names it has to change.
- That branch now lives in a **separate private repository**, `jeisey/jeisey-tiers-market-data`, where it is the default and only branch.
- The layout, the manifest contract, the immutability rules, the fail-closed rewrite behaviour, `source_as_of_utc` remaining null for MFL, and `ffdraft validate-market-history` are all **unchanged**. The store is the same store; a checkout is byte-identical to what the old branch held.
- The address is recorded in **one place**, `config/source-registry.yaml` (`market_history_repository`), and read from there by `.github/actions/market-data-store`. No workflow contains the literal, and `tests/unit/test_workflows.py` fails if one grows it.

**Decision — the credential.** A workflow in the public application repository cannot use its ordinary `GITHUB_TOKEN` to write another repository's contents, so a **fine-grained token scoped to `jeisey/jeisey-tiers-market-data` alone** is held as the `MARKET_DATA_REPO_TOKEN` repository secret. Following the ADR-017 convention, configuration records the secret's *name* and never its value.

Three rules bound it, and all three are enforced structurally rather than by care:

1. It is passed to `actions/checkout` through its `token:` input and never interpolated into a URL, a log line or a shell variable. The old workflow built `https://x-access-token:${GH_TOKEN}@github.com/...` in a shell block; that construction is gone.
2. Jobs that only read the store check out with `persist-credentials: false`, so no credential survives into a frontend build or a Pages artifact.
3. `ci.yml` — the workflow a pull request from anywhere can run — never references the secret and never checks out the store. A test asserts it.

**Consequences.**

- **The migration was byte-faithful and was verified as such.** Every one of the 40 retained files compares equal, the two trees hash identically (`1e60a552…`), and `validate-market-history` re-hashes the migrated checkout clean: 2 market snapshots (35 files), 2 status captures (4 files).
- **The capture job's privilege went down, not up.** It used to need `contents: write` on this repository to push to a branch here. It now needs `contents: read` here, plus a token scoped to one other repository. Separating the data from the code made the application repository's own permissions strictly narrower.
- **The old branch is deleted before the repository becomes public**, in that order, so no retained payload object is ever reachable in a public repository. It never shared history with `main`: no object on the old `market-data` branch is reachable from `main`, verified before deletion.
- **A contributor's clone no longer carries the store**, which was already true in practice (ADR-038 said to clone it separately) and is now true by construction. `docs/ARCHITECTURE.md` section 6.3 records the clone command.
- **A second repository is a second thing to keep alive.** If the token expires, captures stop; the daily refresh fails loudly at its first job with a message naming the secret, and the deployed site stays live and stale rather than degrading silently.

**Revisit if:** the store outgrows what a clone can carry (move to release assets keyed by the same layout, inside the same private repository), or a redistribution review ever concludes the retained payloads may be published — at which point this ADR is what has to be re-argued, not ADR-038.

---

## ADR-050 — Production deploys are a job graph, not a checklist

**Date:** 2026-08-22 (Phase 7)

**Status:** accepted

**Context:** `docs/OPERATIONS.md` sections 1, 7 and 8 ask for three properties that are easy to state and easy to lose: a stale correct site must beat a fresh incorrect one; two refreshes must not race or deploy out of order; and a critical validation failure must leave production untouched. Written as steps in one job with `if:` guards, all three decay the first time someone adds a step in the wrong place.

**Decision — last-known-good is the graph.** `daily-refresh.yml` is three jobs — `capture` → `build` → `deploy` — and the deploy job's only content is `actions/deploy-pages`. Every gate lives upstream of it, so "a gate failed" and "no deployment happened" are the same event rather than two things that have to agree. Nothing anywhere clears, empties or replaces the live site before a new one is validated, so "no deploy" leaves the previous deployment serving.

The Pages artifact is uploaded as the **last** step of the build job, after artifact validation, the frontend build, the rendered-board verification and the artifact-boundary assertion. There is no window in which a build that failed a gate exists as a deployable artifact.

**Decision — capture is separated from replaceable work.** The capture job appends to the immutable store and pushes, and only then does anything replaceable run. A retained snapshot is future training evidence that MFL's historical export cannot reconstruct (ADR-010), so if the frontend later fails to build, the correct outcome is that the history records what was observed *and* the old site stays live. That is why capture is its own job and why the store's push happens before the build begins.

**Decision — concurrency queues, it does not cancel.** The workflow-level group is `production-refresh` with `cancel-in-progress: false`. Cancelling is the dangerous option here: a cancellation between `git commit` and `git push` drops a validated snapshot on the floor. Queueing also supplies the ordering `docs/OPERATIONS.md` section 7 asks for — a superseding run waits, so it deploys *after* the run it superseded, and an older build can never land on top of a newer one. The deploy job additionally joins the `pages` group, again without cancellation, so it serializes against any other publisher.

**Decision — the forced-failure proof breaks a real invariant.** `workflow_dispatch` carries a `force_validation_failure` boolean, default false and unreachable from the schedule (`inputs` is empty on a scheduled run, and the step asserts the event name as well). When set, the run does **not** call `exit 1`. It corrupts a generated artifact so that VORP quantiles are no longer non-decreasing, and then runs the ordinary `validate-artifacts` gate. What rejects the build is `artifact.non_monotonic_quantiles` — the production check listed in `docs/ARCHITECTURE.md` section 12 — not a switch added for the test. A proof that only demonstrates `exit 1` works proves nothing about the gate.

**Decision — least privilege per job.** The workflow grants `contents: read`. The deploy job alone adds `pages: write` and `id-token: write` and uses the `github-pages` environment. `actions/configure-pages` lives in the deploy job for that reason: it is the only step needing a `pages:` scope for its own sake, and putting it in the build job would have meant widening that job's permissions for an output nothing consumes.

**Consequences:** the properties above are checkable, and `tests/unit/test_workflows.py` checks them — job dependencies, per-job permission maps, the environment name, both `cancel-in-progress: false` settings, the off-the-hour New York schedule, the dispatch-only guard on the proof flag, and the absence of any training command from the refresh. A change that quietly merges the deploy into the build, or grants the build a Pages scope, fails a test rather than passing review.

**Revisit if:** a second deployable surface appears (the `pages` group would then need to be shared deliberately), or Pages gains a documented atomic rollback that would make a different failure posture possible.

---

## ADR-051 — Retraining is gated on evidence, and cannot promote or deploy

**Date:** 2026-08-22 (Phase 7)

**Status:** accepted

**Context:** `docs/OPERATIONS.md` section 2.3 specifies a weekly retrain during draft season. Implemented literally in August 2026 that would be actively harmful. `intrinsic-cb-hurdle-v1` is trained on 2014-2025; 2025 was the sealed final holdout and has been **spent** (ADR-025, ADR-036), so it cannot become a fresh untouched holdout again; and 2026 has not been played. A weekly job would therefore either rebuild the same artifact from the same rows, or — the real hazard — pull partial in-season 2026 outcomes into a training corpus and present the result as an improvement.

**Decision — the gate is evidence, not a calendar.** `scripts/retrain_gate.py` asks one question: is there a season after the model's last training season whose **fantasy horizon** is complete in the upstream weekly statistics? The horizon rather than the NFL calendar, because that is what the label builder sums over and it moved from weeks 1-16 to 1-17 at 2021. The gate is conservative in both directions it could be wrong: an unplayed season (nflverse answers 404) is "no", and an in-progress season whose weekly file stops short of the horizon is "no". Only a finished season is "yes".

"Nothing to retrain" exits **0**. It is a correct outcome, not a failure, and the run summary says which season was checked and why it did not qualify.

**Decision — the workflow cannot promote.** `retrain.yml` holds `contents: read` at every level, has no `pages:` scope, contains no Pages action, never pushes, and asserts at the end that `models/` is unchanged. What it can produce is a **candidate**: development-fold evaluation reports, attached to the run as an artifact. Promotion needs, in order, a new evaluation/holdout protocol; a deliberate `ffdraft train-production` run with its confirmation token and a written reason; a regenerated model card; and then an ordinary `daily-refresh`, which is the only path to Pages.

The confirmation token stays out of the repository and out of GitHub secrets on purpose. A token in a secret is a token a scheduled job can use, which would convert a deliberate human act into an automatable one.

**Decision — the seal is not re-litigated here.** The candidate job runs `evaluate-intrinsic` on development folds only. `load_modeling_dataset` drops sealed seasons before anything sees the frame and the fold generator refuses to build a fold that validates one, so the job cannot reach the holdout even if asked; `--final-eval` needs a fixed token and a written reason and does not appear in the workflow.

**Consequences:** the weekly schedule is kept, and in the 2026 preseason every run stops at the gate in about two minutes. That is deliberate — the gate is exercised continuously rather than being a claim in a document, and the run history records that the evidence did not change. When 2026 completes, the same gate turns green on its own and produces a candidate report; what it will *not* do is promote it, because ADR-044's injury-feature question and a fresh holdout protocol both have to be answered first.

**Revisit at:** the 2027 refresh, which needs completed 2026 labels, a new holdout protocol, and a decision on ADR-044's historical injury features.

---

## ADR-052 — Market-data confidence is resolving on its own; do not re-specify `min_total_drafts` to make it pass

**Date:** 2026-08-24 (Phase 7 operations, four days after the first production capture)

**Status:** **Accepted, and resolved by the event it predicted** (Phase 8, 2026-08-31). Nothing in the code changed on the strength of this ADR; its whole point was to argue for *not* changing something, and the argument held.

**Context.** Every arbitrage row this project has ever published reads `low` confidence, for one recorded reason: the keeper-free cohort the frozen rule must use (ADR-045) fails a single clause, `min_total_drafts 300`. ADR-045 left an explicit open question about it:

> Whether `min_total_drafts` is the right instrument for a filtered cohort. It is the only clause any format-pure or preset-specific cohort fails, and **filtering shrinks the cohort-level count structurally** while leaving per-player evidence intact.

That "structurally" was the suspicion: that requiring `IS_KEEPER=N` caps the achievable count, so the clause could never pass and was measuring the filter rather than the evidence. Under that reading the clause is a badly chosen instrument and wants a new version.

**The measurement that settles it.** Four days of production captures, same cohort, same filter, same rule:

| observation day | `no-mock-no-keeper` total drafts | change |
|---|---:|---:|
| 2026-08-20 | 125 | — |
| 2026-08-22 | 143 | +18 |
| 2026-08-23 | 188 | +45 |
| 2026-08-24 | 227 | +39 |

Mean 25.5 drafts/day over the span; 39/day most recently; and **accelerating**, which is what late August does to fantasy drafting. The bar is 300. The gap is 73. At the recent rate that is **about two days**; at the mean, three.

**The cohort-level count was not structurally capped. It was early.** The filter has not changed and the count has grown 82% in four days. A rule that would have been re-specified on 2026-08-20 to "fix" a thin sample is about to pass unaided, on the sample maturing, which is exactly what a volume clause is for.

**Decision (proposed).**

1. **Do not touch `min_total_drafts`, `phase5_cohort_v2`, or any other clause.** Not now, and specifically not in the window where it is about to cross. ADR-045 named the trap — "re-specifying it must not happen in the same breath as reading the result it would change" — and the current timing is the worst possible version of it: a change made this week could never be distinguished from the season arriving.
2. **Let it cross, then re-read.** Once a build publishes a cohort at or above 300, the confidence label moves off `low` under the existing rubric with no code change, and ADR-047's view-level explanation suppresses itself once the distribution stops being uniform. That is the designed behaviour, and observing it is worth more than any argument here.
3. **Re-open the instrument question only if it does *not* cross** by roughly the first week of September. If the count stalls short of 300 at peak draft season, the structural reading was right after all, and *that* is the evidence a new rule version would need.

**What else the four days established.**

- **The store accumulates, and the trend went live.** Nine snapshots across four observation days now satisfy ADR-042's "three observation days spanning three days", and `market_trend` is populated on the board for the first time. It surfaced by breaking a stale check — `verify:board` was asserting that every trend cell renders an em dash, which was true only while the store was too young. A green product failed a test that had frozen the launch condition; the check now compares against the artifact's own value. Auditing the rest of that script for the same species found a second instance: the tier row's name assertion stripped the injury badge out of the cell text with a pattern that assumed the badge always reads `IR · Knee`, so a designation reported without a body part would have failed a correct board. It now reads the name from its own element. **A verification check must assert the contract, not the day's data.**
- **`wide_market_range` (ADR-041) should be re-measured, not re-specified.** It fires on ~90% of rows and was called "true and useless at this sample size". A min-to-max span narrows as drafts accumulate, so the flag may begin discriminating on its own for the same reason confidence will. Measure it after the crossing before deciding it is the wrong flag.
- **Identity coverage over the whole priced payload is drifting down** — 0.921 → 0.836 on the selected cohort across the four days — because a larger aggregate prices more obscure players. This is *not* the number `min_identity_coverage` judges, which is measured over core positions only (ADR-039 clarification) and is not close to its bound. Recorded as a thing to watch, not a finding.

**Consequences if accepted:** nothing is implemented. The site keeps publishing `low` and explaining exactly why, which is honest, until the evidence changes it. The open question in ADR-045 narrows from "is this the wrong instrument?" to "did it release on time?", which a week of captures answers by itself.

**Revisit at:** the first build whose selected cohort reports ≥ 300 drafts, or 2026-09-07 if that has not happened.

### Resolution — 2026-08-31 (Phase 8)

**It crossed, on time, with the rule untouched.** Continuing the same table from the daily-refresh summaries:

| observation day | selected cohort | total drafts | confidence on the published board |
|---|---|---:|---|
| 2026-08-20 | `no-mock-no-keeper` | 125 | 2,124 `low` |
| 2026-08-22 | `no-mock-no-keeper` | 143 | 2,021 `low` |
| 2026-08-24 | `no-mock-no-keeper` | 227 | `low` |
| 2026-08-27 | — | — | 1,966 priced rows |
| 2026-08-30 | `no-keeper` / `ppr-no-keeper` | 514 / 386 | 1,870 `medium`, 75 `low` |
| **2026-08-31** | `no-keeper` / `ppr-no-keeper` | **735 / 554** | **1,889 `medium`, 45 `low`** |

Every preset now reports `sufficient: yes` with **no failed clause**, and the median per-player sample has gone 93 → 345 → 487 drafts. The selection rule also moved on its own, from `no-mock-no-keeper` to `no-keeper` and `ppr-no-keeper`, because a qualifying scoring-specific cohort became available to it — the rule preferring specificity once specificity cleared the bar, which is what it was written to do.

**What that settles.**

1. **`min_total_drafts` was measuring the evidence, not the filter.** The structural reading — that requiring `IS_KEEPER=N` caps the achievable count — is refuted: the same filter, the same clause and the same bound went from 125 to 735 in eleven days. The clause is a volume clause and it did a volume clause's job.
2. **No bound moves, and none should have.** `min_total_drafts`, `phase5_cohort_v2` and the confidence rubric are unchanged. A re-specification in the week of 2026-08-24 would now be indistinguishable from the season arriving, and the repository would have lost the ability to tell the two apart forever.
3. **The frozen rule behaved as designed end to end.** Nobody edited anything; the label moved because the evidence did.

**What it exposed, which is the more valuable half.** The product transitioned `low` → mostly-`medium` with **no test in the repository rendering the new state**. Every market assertion — unit, end-to-end and mobile — was written against the launch board: uniform `low`, null trend, a cohort below the bar. That is the same defect class as the trend verifier ADR-052 itself describes, and it survived the ADR that described it. Phase 8's fix is a second fixture board (`MARKET_CONDITIONS` in `web/tests/fixtures/artifacts.ts`) carrying the matured condition — mixed confidence, a measured trend on most rows and a null one on at least one, a cohort that clears every clause, and one preset the build calls *exact* — with the market-sensitive tests run against both. Neither board is "the normal one". That is the point.

**Consequence for the UI.** `marketHeadline` reports whatever distribution the rows carry rather than asserting a condition, the Data view counts the labels instead of stating one, and the two limitation items that described a young market are now written from `build_metadata`. The product moves `low` → `medium` → `high` with no code change, and a future null trend still renders correctly through the same component.

---

## ADR-053 — The free market-source sweep: what exists, what each would fix, and why none of it ships yet

**Date:** 2026-08-24 (Phase 7 operations)

**Status:** **Accepted — V1 disposition; production integration deferred** (2026-09-01, Phase 9B). No source is added, no policy changes, and `config/source-registry.yaml` is untouched by this ADR. What is accepted is the sweep's conclusion — *add nothing now* — not a plan to add anything; see the V1 disposition at the end of this entry.

**Context.** The owner asked what else is out there: whether FantasyPros is being used, whether other free market-price sources exist, and whether sportsbook odds belong anywhere. `docs/DATA_SOURCES.md` §16 already records the *shape* of a multi-source study; this ADR records the **sweep's actual findings** so a Phase-8 session inherits candidates rather than a search.

**Evidence quality, stated up front.** This sweep was done by search from an egress-restricted environment: `help.fantasyfootballcalculator.com` and other candidate hosts answer 403 to `CONNECT` (ADR-009). **No endpoint below has been verified against the live service**, and none may become a production dependency until a runner-side probe records its contract and terms, per `AGENTS.md` §5. Everything here is a lead, not a verification.

### What is used today

**MyFantasyLeague only.** And, answering the question directly: **FantasyPros is used nowhere.** It is registered (`fantasypros_ecr_via_dynastyprocess`), terms-reviewed, `benchmark_only`, `criticality: optional` — and carries **no roles**. It is not fetched by any build, appears in no schema and no artifact, and its name is in `ffdraft/quality/forbidden.py`, so the intrinsic firewall actively rejects it as a feature. Approval to compare was granted in ADR-014 and never spent; no benchmark comparison was ever wired up.

### The candidates

**1. Fantasy Football Calculator — the only genuinely new candidate.**

A documented free REST ADP API (`/api/v1/adp/{format}?teams={n}&year={y}`) whose published terms reportedly permit personal *and commercial* use with attribution and a politeness rate limit. If that holds on inspection it is a **better redistribution position than anything else in the sweep, FantasyPros included.**

What it would fix, and it is the thing MFL structurally cannot: **exact cohorts.** `format` × `teams` gives PPR/12 as a real intersection rather than an approximation. ADR-012 exists because MFL's exact intersections are thin or empty, and every assignment this project publishes is flagged `approximate`.

What it would introduce: **a population problem in exchange.** FFC's ADP is generated from **mock drafts run on its own site**. MFL's aggregate is real league drafts. Phase 5 spent its cohort study proving that population differences are not cosmetic — dynasty rookie drafts inside the MFL aggregate moved rookie prices 3–5× while veterans did not move at all (ADR-045). A mock-draft population is a different distortion, not an absent one: mocks are cheap, abandonable and drafted by a self-selecting audience. Swapping one approximate cohort for one exact-but-mock cohort is not obviously an improvement, and asserting that it is without measuring would repeat the mistake ADR-045 was written to prevent.

**2. FantasyPros.** A public API exists with a free tier tied to membership. Repository policy is unchanged: `benchmark_only`, redistribution forbidden, so it cannot feed a published artifact. Promoting it is a source-policy decision needing its own ADR and evidence (ADR-014 as amended, `docs/DATA_SOURCES.md` §16). Nothing in this sweep changes that.

**3. Sleeper.** Still no verified global or platform-wide ADP endpoint; drafts are addressable only by a known user, league or draft id. Unchanged from §16, and the crawl design it would require — discoverability, representation bias, duplicate-league protection, rate limits, and a non-commercial licence that already binds what this site publishes — remains out of scope.

**4. Sportsbook odds — a category error, and worth saying plainly.**

Free-tier odds APIs exist (The Odds API, SportsGameOdds, SharpAPI; all key-gated with quotas). **None of them is an ADP substitute.** Arbitrage in this project is *fair rank versus draft cost*. Odds price expected production and game outcomes — they are neither the fair rank nor the cost, so they cannot enter the A0 comparison at all without redefining what arbitrage means.

They also cannot enter the intrinsic model. `AGENTS.md` §8 names "sportsbook/fantasy market rank intended as a proxy for crowd expectation" in the forbidden-feature list explicitly, and season win totals and player props are exactly that. Using them would breach the invariant the whole project is built around.

That leaves two legitimate homes, both new decisions rather than integrations: an **external benchmark** for evaluating the intrinsic model out-of-sample, or a **separately labelled published signal** that is not arbitrage and is not a model input. Either would also add a first API key with a quota — a new secret, a new failure mode, and a rate limit that a daily build must respect.

**5. Aggregators and scrapers** (BeatADP, RotoWire, DraftSharks, marketplace scrapers). Display products, not licensed APIs. Scraping them is outside `docs/SECURITY_LICENSE.md` §8 and is not considered.

### Decision (proposed)

1. **Add nothing now.** MFL remains the sole production price source.
2. **Sequence this behind ADR-052.** The motivating complaint is `low` confidence, and the measurement says that resolves itself in about two days. If it does, the case for a second source shrinks to a smaller and much more precise question — *exact cohorts, and HALF-PPR, which a boolean `IS_PPR` can never represent* — worth its own study rather than a rushed integration.
3. **If a study happens, Fantasy Football Calculator is the one to probe first**, and the probe must answer, on the runner: the endpoint contract and response fields; the terms text verbatim; whether the population is mock-only and in what proportion; per-player sample sizes at the cohorts we would actually use; the player-identity join path (MFL took two independent id bridges to reach 100% on core positions — FFC's is unknown); rate limits; and whether it publishes a data-as-of time, which MFL does not.
4. **Record it as `verify_before_use`** in the registry when and only when a study is commissioned. Until then it stays out of the registry entirely, because a listed source implies a checked one.
5. **The composite warning in §16 stands and is repeated here because it is the easiest thing to get wrong:** if more than one price source is ever approved, do not average the numbers. Normalize to source-specific quotes first — the shape `market_quote` 2.0 already has — and freeze the consensus formula **before** looking at which players it flatters.

**Consequences if accepted:** the sweep is on the record with its evidence quality labelled, the "why aren't we using FantasyPros" question has a durable answer, and nobody re-derives the odds-are-not-ADP argument. Nothing in the pipeline moves.

### V1 disposition — 2026-09-01, accepted at the launch release

**Both revisit conditions fired, and both resolved the same way: add nothing.**

*ADR-052 resolved*, on 2026-08-31 and without a bound moving. The keeper-free cohort went 125 → 735 drafts in eleven days, every preset now reports `sufficient: yes` with no failed clause, the median top-150 player is priced by 487 drafts, and the published board reads 1,889 `medium` against 45 `low`. Proposal 2 above sequenced this whole sweep behind exactly that event, on the reasoning that if confidence resolved on its own the case for a second source would shrink to something smaller and more precise. It did, and it has.

*The study was commissioned* for the one candidate this sweep named — and the answer changed the shape of the prize rather than the decision. `.github/workflows/source-probe-ffc.yml` ran on a runner and ADR-056 §3 records what it measured: the access question is answered *yes, with attribution and restraint* by the publisher's own terms; the volume is real; a per-player `stdev` and a source window are published, both of which MFL lacks. And the headline reason to want FFC — exact `format × teams` cohorts — **does not exist**: `teams` is accepted and ignored, byte-identical per player across all four league sizes. FFC offers three scoring cohorts, not twelve.

**Accepted for V1:** proposals 1 through 5 stand as written. MyFantasyLeague remains the sole production price source; nothing enters `config/source-registry.yaml`; FantasyPros stays `benchmark_only` and out of production; sportsbook odds remain a category error for both the arbitrage comparison and the intrinsic firewall; and the do-not-average rule in proposal 5 is carried forward unchanged and is now the more load-bearing half of this entry, because a real second candidate exists on paper.

**What this accepts is the deferral, not an integration.** No adapter is written, no crosswalk is built, no cohort rule moves and no published number changes. The remaining value — a genuine half-PPR price, which a boolean `IS_PPR` can never represent — is a market-methodology project with its own preconditions, and it is scoped in ADR-056's Phase-8 disposition rather than here.

**Revisit at:** the dedicated post-V1 market-methodology change. This entry is closed for V1.

---

## ADR-054 — Why the top-150 coverage gate failed on 2026-08-26, measured rather than guessed

**Date:** 2026-08-26 (Phase 7 operations)

**Status:** **Accepted**, and no part of it is still open (status corrected 2026-09-01, Phase 9B). It was accepted on the day for the one change it makes — wiring the reviewed-alias file into the production capture — and the "larger question" it raised alongside that, Finding 3's proposal to restrict the published board to rostered players, was **retracted the same day and superseded by ADR-055**; the correction is at the end of this entry. The status line said "awaiting owner review" for a question that no longer existed, which is what this correction fixes. Nothing here is a V1 blocker and nothing here changes.

**What happened.** The scheduled refresh ([32963529477](https://github.com/jeisey/jeisey-tiers/actions/runs/32963529477)) failed a critical gate:

> `[critical] arbitrage.top_board_priced` — the market layer has no price for too much of the published top-150 board — observed: worst block 94.0%; expected: >= 95%

Nine of `HALF/redraft-10`'s top 150 had no price. The bar is 95%; nine misses is 94.0%. Last-known-good held and the 2026-08-25 site stayed up.

### The nine, each one accounted for

The retained snapshot `2026-08-26T11-29-17Z` and the live 2026 nflverse roster answer this exactly. There is no residual "and some others":

| blocker | in MFL's payload? | on the 2026 NFL roster? | why it has no price |
|---|---|---|---|
| Stefon Diggs #77 | **yes**, ADP 115.33 / 201 drafts | **no** | in the payload but unresolvable |
| Deebo Samuel #80 | **yes**, ADP 124.23 / 178 drafts | **no** | in the payload but unresolvable |
| Keenan Allen #104 | **yes**, ADP 155.18 / 96 drafts | **no** | in the payload but unresolvable |
| Theo Johnson #115 | only in `ppr-no-keeper`, ADP 221.15 | yes | priced in a cohort a HALF board may not use |
| Mason Taylor #133 | only in `ppr-no-keeper`, ADP 203.00 | yes | priced in a cohort a HALF board may not use |
| DeMario Douglas #148 | only in `ppr-no-keeper`, ADP 234.27 | yes | priced in a cohort a HALF board may not use |
| Zach Ertz #126 | **no** | no | MFL does not price him |
| Ricky Pearsall #140 | **no** | yes | MFL's list does not reach him |
| Dawson Knox #150 | **no** | yes | MFL's list does not reach him |

**This was not drift and not a regression.** Nothing in the pipeline changed between the run that passed on 2026-08-25 and the one that failed. What moved was the *board*: `build-current` reprojects daily, and one more permanently-unpriceable player crossed into `HALF/redraft-10`'s top 150. The gate had been sitting one player above its bar.

### Finding 1 — both "independent" bridges terminate at the same roster-scoped registry

`_resolve_one_quote` reads:

```python
primary   = registry.lookup(IdNamespace.ESPN, espn_by_mfl_id.get(external_id))
secondary = registry.lookup(IdNamespace.GSIS, gsis_by_mfl_id.get(external_id))
```

Both end in `registry.lookup`, and `build_registry` builds the canonical player set **from the current season's roster**, deliberately: "an unlicensed mirror must not be able to expand the canonical player set". The consequence is structural rather than accidental — **a player who is not on an NFL roster cannot be resolved by any bridge, however good the crosswalk is.** Diggs, Samuel and Allen are each priced by a real market with 96–201 drafts behind them and are each unrostered, so the market layer cannot represent them at all.

Six offensive rows fail to resolve in the selected cohort. Five are unrostered (Diggs, Samuel, Allen, Najee Harris, Darren Waller). The sixth is the one recoverable case, below. The other 47 unresolved rows are IDP and team defenses, which this project does not model — that is the whole of the "identity coverage is drifting down" effect ADR-052 flagged as a thing to watch, and it turns out to be benign.

### Finding 2 — the reviewed-alias escape hatch was never wired into production

`config/identity-aliases.yaml` exists, `load_alias_map` exists, the resolver implements the alias path with a fail-closed conflict rule, `docs/DATA_CONTRACTS.md` §2.3 documents it, and `ffdraft.pipeline.fixture_pipeline` passes it. **`ffdraft.market.capture` — the module every production snapshot actually runs — never loaded the file.** The hatch was shut in exactly the place it was built for. A review nobody loads is not a review.

**This ADR fixes that**, and adds the one alias the evidence supports: MFL `17482` is on the 2026 roster as `full_name="Mike Washington", team=LV, position=RB, gsis_id="00-0040878", status=ACT`, and MFL prices him at ADP 136.53 across 156 drafts — but his roster row publishes **no `espn_id`**, so the primary bridge has nothing to look up and the crosswalk has no row for him either. The alias is read off the live roster, not inferred from a name.

### What this change does *not* do

**It does not clear the gate.** Mike Washington is not among `HALF/redraft-10`'s nine, so that block stays at 94.0% and the next refresh fails the same way. This is stated plainly rather than discovered by running it: of the nine, three need a canonical player that does not exist, three are priced only in a cohort a HALF board may not use, and three are not priced by MFL at all. **Nothing in the identity lane can reach any of them.**

### Finding 3 — the question actually worth deciding

Four of the nine are **free agents on no NFL roster that the board ranks inside its top 126 of a ten-team redraft league** — Stefon Diggs at fair rank 77. The market is not failing to price them; the market is correctly declining to. The board is ranking players who cannot be drafted onto an NFL team, and the coverage gate is the first thing that noticed.

That is a board-universe defect, not a market defect, and fixing it would also fix most of the coverage shortfall. It is **not** made here, because it changes which players a published board contains and therefore renumbers every fair rank — a contract change that belongs to the owner (`AGENTS.md` §12, §19).

**Options, for the owner:**

1. **Restrict the published board to rostered players.** Most likely correct as a product: a redraft board should rank draftable players. It is an *eligibility* filter, not a model feature, so it does not put status into the model (ADR-030's annotation-only rule survives). It renumbers fair ranks and changes tier composition, so it needs a rule version and a re-measurement.
2. **Leave the board alone and accept that the gate fails whenever a marginal unrostered player crosses into a top-150.** Honest, and stops the site refreshing on an ordinary August morning.
3. **Reconsider the failure's blast radius** — one block below the bar currently withholds the tier board too, which has no market dependency at all. Rejected for now on the owner's instruction to fix the input rather than the gate; recorded because it will come back.

A fourth thing is worth measuring before any of the above: for the PPR blocks, `ppr-no-keeper` is the *exact* cohort, prices 254 players against `no-mock-no-keeper`'s 249, and covers three of these blockers — yet the fallback rule picks the **widest** qualifying candidate, so it went unused. That is ADR-039/ADR-045 territory and must not be changed in the same breath as reading the result it would change.

**Decision.** Wire the alias file into the production capture path; add the one measured alias; record the diagnosis. Change no threshold, no cohort rule, and no board universe.

**Consequences.** The escape hatch works for the first time in production, and one real price is recovered. The refresh still fails until option 1, 2 or 3 is chosen. Nobody has to re-derive any of the above: the table names all nine.

**Revisit at:** superseded the same day — see the correction below.

### Correction, 2026-08-26 (later the same day): Finding 3 was wrong

**Finding 3 above is retracted.** It claimed that Stefon Diggs, Deebo Samuel, Keenan Allen and Zach Ertz are "free agents on no NFL roster that the board ranks inside its top 126", and recommended restricting the published board to rostered players. **They are on NFL teams.** The owner said so, and nflverse's own player master agrees:

| player | `latest_team` | `status` | `last_season` | `espn_id` |
|---|---|---|---|---|
| Stefon Diggs | WAS | ACT | 2026 | 2976212 |
| Keenan Allen | IND | ACT | 2026 | 15818 |
| Deebo Samuel Sr. | SF | ACT | 2026 | 3126486 |
| Najee Harris | NYG | ACT | 2026 | 4241457 |
| Darren Waller | CAR | ACT | 2026 | 2576925 |

Those `espn_id` values are exactly what MFL publishes for them, so the primary bridge would have resolved every one of them on sight.

**How the error was made, which is the part worth keeping.** The claim rested on a single check: a name and `espn_id` search against `nflreadpy.load_rosters(seasons=[2026])`. They are absent from that file. From "absent from the roster file" the conclusion drawn was "not on a roster" — treating one source as the world. The file is 2930 rows, about 91 per team, so it *looked* complete, and nothing prompted a second source. `nflreadpy.load_players()` was one call away and answers the question directly.

The right lesson is not "check twice". It is that **a source's silence is not evidence of absence**, and that this repository already has a rule for exactly this shape — a source marked `verify_before_use` cannot become a production dependency until the check is done — which was applied to vendors and not to the source we trusted most.

**The real root cause, and the fix,** are in **ADR-055**: `load_rosters(2026)` omitted 101 skill-position players who are on NFL rosters, the canonical registry is built from that file alone, and both market bridges terminate at `registry.lookup`. So the price existed, the player existed, and the board could not join them.

**What survives from ADR-054:** the per-blocker table's *structure* (three groups: unresolvable, priced only in a cohort the block may not use, not priced at all) and its membership, except that the first group's cause was identity, not roster status. Finding 1 stands but is sharpened by ADR-055: both bridges do terminate at the registry, and that is precisely why the registry's universe has to be right. Finding 2 stands unchanged — the alias hatch really was never wired in, and the Mike Washington alias is still correct and still needed, because he *is* in the roster file and it is his `espn_id` that is missing.

**Also retracted:** the recommendation to restrict the published board to rostered players. On the corrected facts it would have removed three genuine starters from the board to fix a defect in our own identity layer. The owner's second point stands on its own merits regardless: a player between teams still carries a real ADP, because drafters price the job he is expected to get, so roster presence was never the right gate for *publication* either.

---

## ADR-055 — The canonical registry is built from nflverse's player universe, not from its roster file alone

**Date:** 2026-08-26 (Phase 7 operations)

**Status:** **Accepted and implemented.**

**Context.** `ffdraft.identity.registry.build_registry` builds the canonical player set by iterating a season roster frame, and `ffdraft.market.identity.load_market_identity` supplied `load_rosters(season)`. Its docstring gave the reasoning: "a current capture is asking *who is on a roster now*, which is exactly what that season's roster answers."

It does not answer that. Measured on 2026-08-26:

| | count |
|---|---:|
| `load_rosters(2026)` rows | 2,930 |
| `load_players()` rows with `last_season >= 2026` | 3,099 |
| …of those, QB/RB/WR/TE | 972 |
| **skill-position players active in 2026 and *missing* from the roster file** | **101** |

Among the 101: Stefon Diggs (WAS, ACT), Keenan Allen (IND, ACT), Deebo Samuel Sr. (SF, ACT), Brandon Aiyuk (SF), Joshua Dobbs (DET). Not fringe names — starters, and three of them were the direct cause of a critical production gate failure (ADR-054).

**Why this is severe rather than cosmetic.** Both market bridges end at `registry.lookup`:

```python
primary   = registry.lookup(IdNamespace.ESPN, espn_by_mfl_id.get(external_id))
secondary = registry.lookup(IdNamespace.GSIS, gsis_by_mfl_id.get(external_id))
```

A player the registry does not contain is unreachable by *either*, no matter how good the crosswalk is — and unreachable by a reviewed alias too, which fails `alias_target_unknown` for the same reason. Two bridges are a defence against a **wrong** answer. Neither is a defence against an **absent** one. So the failure mode is silent: MFL published Diggs at ADP 115.33 across 201 drafts, nflverse had him on Washington, and the board could not join the two.

**Decision.** The canonical spine for a current capture is the season roster **plus** nflverse's own player master, filtered to players whose `last_season` reaches the target season.

- A new `NflversePlayersAdapter` emits `ROSTER_CONTRACT` rows from `load_players()`. Same contract because it is the same thing: more rows of the same spine.
- `supplement_roster` concatenates, and **the roster wins every collision.** The roster record is richer — depth chart position, Sleeper id, sportradar and yahoo crosswalks — and the supplement exists to add players, never to restate them.
- The count is reported as a passing check, `identity.roster_supplemented`, so a build log says how many players the two files disagreed about. A supplement that suddenly adds hundreds or none means the upstream files disagree about who is in the league, and that is worth seeing before it is worth debugging.

**What this does not do.** It does not weaken ADR-019. The rule that an unlicensed mirror may not expand the canonical player set is about the dynastyprocess crosswalk; `load_players()` is nflverse's own master file under the same licence as the roster, and its schema was recorded in Phase 0 (`tests/fixtures/source_schemas/nflverse_players.schema.json`, captured 2026-08-17). No bridge is relaxed, nothing resolves by name, and a disagreement still fails closed.

**Accepted cost.** `load_players()` publishes no `sleeper_id`, `sportradar_id` or `yahoo_id`, so a supplemented player carries no Sleeper join and picks up **no injury or status annotation**. That is the right trade in this direction: status is annotation-only and never a model input (ADR-030), while a missing *price* silently distorts the arbitrage board. It should be revisited if a supplemented player ever needs a status badge.

**Validation.** Re-resolved the real retained capture `2026-08-26T13-45-18Z` through the production code path, with the secondary bridge deliberately withheld to prove the nflverse-native primary is sufficient:

| spine | resolved rows | Diggs / Allen / Samuel |
|---|---:|---|
| roster only | 258 | none |
| roster + players | **263** | all three |

`identity.roster_supplemented: 272 player(s) added to 2930 roster row(s)`. Six new unit tests pin that the supplement only adds, that the roster wins a collision, that players who left the league are excluded, and the end-to-end case: a priced player missing from the roster file resolves on the primary bridge only once supplemented.

**Expected effect on the gate that started this.** `HALF/redraft-10` had eight unpriced players in its top 150. Three of them — Diggs, Samuel, Allen — are recovered by this change, taking that block to 145/150 (96.7%) and clear of the 95% bar. The remaining five are not identity problems and are ADR-056's subject.

**Consequences.** Market coverage rises by a few players a day, permanently. No threshold, cohort rule, model or board universe changed. The alias hatch stays as the escape route for the residue — the Mike Washington case is unaffected, because he *is* in the roster file and it is his `espn_id` that is missing.

**Revisit at:** the first build where `identity.roster_supplemented` reports an implausible count, or a supplemented player needing a status annotation.

---

## ADR-056 — What `top_board_priced` actually measures, and whether one market source is enough

**Date:** 2026-08-26 (Phase 7 operations)

**Status:** **Accepted — V1 disposition; production integration deferred** (2026-09-01, Phase 9B). Section 1 clarifies existing behaviour and changes nothing. Section 3 was rewritten on 2026-08-26 from a **runner probe of the live endpoints** rather than from search; it changed the recommendation twice. No source is added, no adapter is written, `config/source-registry.yaml` is untouched, and the pipeline does not move.

**Read §3.4 in the light of the Phase-8 disposition at the end of this entry, which supersedes it.** §3.4 says "Proceed", and it was right on the evidence it had; the premise it rested on — a market too thin to price the board — expired five days later. The measurements in §3.1-§3.3 are accepted as fact and carried forward in full. The *integration* is deferred to a dedicated post-V1 market-methodology change, and V1 ships with MyFantasyLeague as its sole price source. The one item §1 leaves genuinely open is a naming question, not a launch question: `TOP_BOARD_PRICED_MINIMUM` is still an alias of `IDENTITY_COVERAGE_MINIMUM`, and giving it its own constant and derivation is post-V1 work to be done "at a moment when nobody is reading a number it would move" — which a release week is not.

### 1. The gate, stated plainly

The owner asked whether `min_top150_coverage >= 95%` means "at least 95% of players across MFL drafts need to be present in the top 150". **It is the other direction, and the difference matters.**

For each published block — one of the nine (scoring × league size) combinations — the check takes **our own board's top 150 by fair rank** and asks what fraction of *those players* the market has a price for. `coverage_summary` then takes the **minimum across the nine blocks**, deliberately: "a mean would hide the case this gate exists to catch: eight healthy presets and one that lost its cohort."

So it measures **how much of our board the market can price**. It says nothing about how much of the market our board covers, and nothing about draft volume. Nine missing prices out of 150 is 94.0%, and that is what failed on 2026-08-26.

Two properties are worth knowing:

- **`TOP_BOARD_PRICED_MINIMUM = IDENTITY_COVERAGE_MINIMUM`.** The board-coverage bar is an *alias* of the identity-resolution bar. They measure different quantities — "can we resolve the names a vendor sent" versus "does the vendor price the players we rank" — and 0.95 was chosen for the first and inherited by the second. **Deferred to post-V1** (Phase 9B): give it its own named constant and a stated derivation, changed at a moment when nobody is reading a number it would move — which a release week is not. This is a naming and derivation question about a threshold that is currently passing, not an open V1 decision.
- **The bar is hardest exactly where the board is thinnest.** In a ten-team league a top-150 *is* the entire draft, and ranks 100-150 are near-replacement players whose ordering is close to noise; in a fourteen-team league 150 picks is under eleven rounds of players who matter. The same constant is applied to all nine. Not wrong, but not derived either.

### 2. Is MFL systemically too thin? Measured: yes

The owner's instinct is right, and the numbers are not close. From the 2026-08-26 capture:

| | |
|---|---:|
| rows in the selected cohort (`no-mock-no-keeper`) | 346 |
| of those, resolvable players (not team units) | 319 |
| **actually priced and joined** | **~266** |
| total drafts behind that cohort | 265 |
| deepest resolved ADP | 222.7 |
| what the board publishes | 9 blocks × 150 deep |

A ~266-player priced universe against nine 150-deep boards leaves almost no margin, which is why a single player crossing into a top 150 flipped a gate. And 265 drafts in the last week of August is a thin sample for a public aggregate.

**But adding a source would not have fixed 2026-08-26.** Of `HALF/redraft-10`'s eight blockers: **three** were identity (Diggs, Samuel, Allen — fixed by ADR-055), **three** were priced by MFL only in `ppr-no-keeper`, a cohort a HALF board may not use, and **two** were not in MFL's list at all. A second source addresses the last two and possibly the middle three. It would not have touched the largest group. Diagnosing before buying is the whole point.
### 3. The FFC probe — measured on a runner, 2026-08-26

ADR-053 and the first draft of this ADR could only say "unverified", because this project's
development sandbox answers 403 to `CONNECT` for `fantasyfootballcalculator.com`. That is now
fixed: `.github/workflows/source-probe-ffc.yml` runs `scripts/probe_ffc.py` on a GitHub
runner, where egress is open. **Everything in this section is measured**, from run
[32996744422](https://github.com/jeisey/jeisey-tiers/actions/runs/32996744422). Re-run it
before acting on any of it — a source can change.

#### 3.1 Two findings that blocked the plan as proposed — one resolved, one open

**BLOCKER 1 — RESOLVED, 2026-08-26, by the publisher's own terms.** Read this subsection
in full before acting on it; the finding below was real, and so is its resolution.

Fantasy Football Calculator publishes terms for this exact endpoint at
<https://help.fantasyfootballcalculator.com/article/42-adp-rest-api>, and they are a grant:

> **Usage and Attribution.** Use of the ADP REST API is free for personal and commercial use.
> Fantasy Football Calculator requests that you provide attribution back to us in the form of
> a link or mention of some kind.
>
> Please do not call this API too frequently. The data only updates once per day.

The article also documents the four parameters — scoring format, number of teams, year,
position — and gives the canonical example
`https://fantasyfootballcalculator.com/api/v1/adp/standard?teams=12&year=2018`.

**How that squares with the `robots.txt` finding, which stands as measured.** Both are true at
once, and the reconciliation is the ordinary one: `robots.txt` is a directive to **crawlers**
— agents that discover and index by following links — and its `Disallow: /api/` keeps search
indexers out of a path whose responses would be junk in an index. The help article is the
**publisher's specific, published grant for that same path**, addressed to exactly the kind of
client this project would be. A blanket crawler directive and a specific documented licence
for the same endpoint do not conflict so much as address different audiences, and where they
appear to, the specific grant from the publisher governs — they are actively advertising the
endpoint for this use.

**This is a judgment, so it is recorded as one**, and it comes with a conservative posture
rather than a shrug: exactly one fetch per format per day (their own documentation says the
data updates daily, so a second fetch buys nothing), a descriptive User-Agent naming the
project, and visible attribution. If FFC ever asks this project to stop, it stops.

**Provenance:** the terms text above was supplied by the project owner from the help site;
this sandbox answers 403 to that host too. `scripts/probe_ffc.py` should fetch and echo the
help article on its next run so the wording is recorded verbatim in a run log rather than
transcribed.

<details>
<summary>The original finding, kept because the measurement is still the record</summary>

`robots.txt`, fetched verbatim by the probe:

```
User-agent: *
Disallow: /api/
Disallow: /ajax/
Disallow: /ajax-v2/
Disallow: /import/
Disallow: /adp/csv/
Disallow: /draft/
Disallow: /rate-my-team/results/
Disallow: /rankings/custom/
```

`/api/` and `/adp/csv/` are the two paths a daily snapshot would use, and both are
`Disallow`ed. Read alone, that says a scheduled job fetching either path every morning is
doing the thing the file asks robots not to do — which is why the first version of this ADR
recommended writing to FFC before writing any code. The help article answers that question
directly and more authoritatively, so the recommendation changed rather than the measurement.

**One thing does survive from it:** `/adp/csv/` is disallowed *and* is not covered by the API
terms, which name the REST API specifically. The CSV path also returns `text/html` and takes
no `year`. **Use the JSON API and leave the CSV path alone** — that is now a rule, not a
preference.

</details>

**BLOCKER 2 — CONFIRMED: the `teams` parameter is accepted and ignored.** The single biggest
reason to want FFC was exact `format × teams` cohorts. It does not have them.

A second probe run ([32998697322](https://github.com/jeisey/jeisey-tiers/actions/runs/32998697322))
compared the **per-player** `adp` and `times_drafted` across sizes rather than inferring from
totals, which settles it beyond argument:

```
standard  teams=8 vs 10 / 12 / 14:  shared=218  rows differing = 0  -> byte-identical
ppr       teams=8 vs 10 / 12 / 14:  shared=266  rows differing = 0  -> byte-identical
half-ppr  teams=8 vs 10 / 12 / 14:  shared=228  rows differing = 0  -> byte-identical
```

Not one player's ADP or sample size moves between an 8-team and a 14-team request. **FFC
supplies three cohorts, not twelve**, and every FFC quote is league-size *approximate*. The
help article lists `teams` as a supported parameter; the behaviour disagrees, and behaviour
is what may be published.

The aggregate evidence that first raised it:

| format | teams | players | total_drafts | deepest ADP | min/max times_drafted |
|---|---:|---:|---:|---:|---|
| standard | 8, 10, 12, 14 | 218 (all four) | **1828 (all four)** | 175.8 (all four) | 5 / 478 (all four) |
| ppr | 8, 10, 12, 14 | 266 (all four) | **7830 (all four)** | 192.8 (all four) | 5 / 3036 (all four) |
| half-ppr | 8, 10, 12, 14 | 228 (all four) | **3027 (all four)** | 201.5 (all four) | 5 / 727 (all four) |

The response `meta` faithfully echoes back whatever `teams` you asked for — and then returns
the same aggregate.

This is the same shape as a Phase-0 finding about MFL: `CUTOFF` is accepted with no effect and
`DAYS` is ignored, which is why `config/source-registry.yaml` says *"Only honoured filters
appear here, because a candidate built on an ignored filter would be a duplicate of the
unfiltered aggregate wearing a label."* **That rule now applies to `teams` here**, and the
registry entry must say so rather than repeating the vendor's parameter list.

#### 3.2 What the probe found that is genuinely good

**Scoring cohorts are real, and half-PPR is the prize.** Non-PPR, PPR and Half-PPR return
different player counts, different depths and different draft volumes. **A true half-PPR
market price is the one thing MFL structurally cannot produce** — `IS_PPR` is a boolean
(ADR-039) — and it is exactly the gap that makes the HALF board's ADP column an
approximation today.

**Volume is 7 to 30 times MFL's.** PPR carries 7,830 drafts against the 265 in the cohort
the frozen rule currently selects. The owner's instinct that MFL is systemically thin is
correct and now quantified.

**`stdev` is published per player.** MFL is not: every retained row carries the
`adp_sd_unavailable` quality flag, which is why ADR-041's `wide_market_range` had to be built
on min-to-max — an extreme order statistic that widens with sample size and was measured as
non-discriminating. A real standard deviation would let that flag be replaced rather than
re-tuned.

**A window is published.** `meta.start_date` / `meta.end_date` bound each aggregate: 7 days
for standard and PPR, 5 for half-PPR on the probe date. That is *better* than MFL, which
publishes no data-as-of time at all. (The probe's section 8 reported "no temporal keys"
because it scanned only top-level envelope keys and these are nested under `meta` — a probe
limitation, not a source one. Fix the probe before re-running.)

**Full player-row schema, all fields 100 % populated over 218 rows:**

| field | type | notes |
|---|---|---|
| `player_id` | int | FFC-internal; 218 distinct over 218 rows |
| `name` | str | |
| `position` | str | |
| `team` | str | |
| `adp` | float | |
| `adp_formatted` | str | display string, e.g. round.pick |
| `times_drafted` | int | per-player sample size |
| `high` / `low` | int | extreme order statistics, like MFL's min/max |
| `stdev` | float | **the field MFL lacks** |
| `bye` | int | |

#### 3.3 The identity problem, and why it is solvable but not free

`player_id` exists and is well-behaved — an integer, unique per player, populated on every
row. **But it is an FFC-internal id that bridges to nothing this project holds.** No
`gsis_id`, no `espn_id`, no `sleeper_id`, no `mfl_id`. An id that maps to nothing is not a
bridge.

The name diagnostic — **198 of 218 matched, 20 unmatched (90.8 %)** — is recorded only to
size the gap. It is not a route: `AGENTS.md` §6 forbids a production join that depends solely
on normalized names, and 90.8 % would be disqualifying even if it were allowed.

So a production integration needs a **built crosswalk**: FFC `player_id` → `gsis`, roughly
270 entries, established once and maintained as rookies and signings appear. This project
already has the machinery and the discipline for exactly that — `config/identity-aliases.yaml`
plus `load_alias_map`, now wired into the production capture path (ADR-054). Bootstrapping it
from name + team + position *with human review recorded per entry* is legitimate; doing the
same match silently at runtime is not. The difference is the whole point of that file.

#### 3.4 Recommendation — build it, scoped by what the terms and the measurements allow

**Proceed.** The access question is answered by the publisher in writing, the volume is real,
and half-PPR is a capability MFL cannot supply at any sample size. Three things bound the
build, and none of them is optional:

1. **The JSON API only.** `/api/v1/adp/{format}?teams={n}&year={y}&position=all`. The CSV
   path is `Disallow`ed, is not named in the terms, returns `text/html`, and takes no `year`.
2. **One fetch per format per day — three requests total.** Their documentation says the data
   updates once daily, so a second call is pure cost to them and buys nothing. This lands
   naturally inside the existing `daily-refresh` capture job.
3. **Attribution, visibly.** They ask for "a link or mention of some kind": the site's Data
   tab under sources, and `docs/DATA_SOURCES.md`. This is a condition of the grant, not a
   courtesy, so it ships in the same change as the adapter — not after it.

**And the shape of what gets built is now settled: three cohorts, not twelve.** `teams` is
ignored (§3.1 BLOCKER 2, confirmed per-player). Every FFC quote is league-size `approximate`,
and the UI and model card must not claim otherwise — publishing a 14-team price that is really
an all-sizes aggregate is precisely the error ADR-039 refuses for HALF on MFL.

**What FFC is therefore worth, stated honestly:** a genuine half-PPR *scoring* price with
7-30× MFL's sample and a published dispersion measure. That is a real gain and it is smaller
than the twelve-cohort version anyone would have designed from the documentation alone.

#### 3.5 The implementation path, for the session that picks this up

Ordered so that the cheapest disqualifying answer comes first. Do not skip ahead.

1. **Re-run the probe** (`source-probe-ffc.yml`) and confirm §3.1 and §3.2 still hold. A
   source can change, and everything below is built on one afternoon's measurements. The
   probe now also fetches and echoes the terms article, so a run log carries the grant
   verbatim.
2. **The cohort model is three, not twelve** — settled per-player, §3.1 BLOCKER 2. Do not
   re-derive it from the vendor's parameter list. If a future probe run ever shows `teams`
   differentiating, that is a new finding and a new ADR, not a quiet change.
3. **Register the source** in `config/source-registry.yaml`: `fantasyfootballcalculator_adp`,
   roles empty at first, `verify_before_use` cleared with the probe run id, the terms recorded
   verbatim with their source URL
   (<https://help.fantasyfootballcalculator.com/article/42-adp-rest-api>), and the cadence
   pinned at one fetch per format per day because the publisher says the data updates daily.
   Record the attribution obligation as a **requirement of the grant**, so a future reader
   cannot mistake it for a nicety and drop it.
4. **Record the schema fixture** — `tests/fixtures/source_schemas/ffc_adp.schema.json`, in the
   shape Phase 0 used, so a silent upstream change fails a check rather than a board.
5. **Write the adapter** — `FfcAdpAdapter` in `ffdraft/sources/`, emitting `market_quote`
   rows. Three cohorts only (`standard`, `ppr`, `half-ppr`), each flagged
   **`exact_cohort: true` for scoring and `false` for league size**, which is the honest
   reading of BLOCKER 2. Map `stdev` into the quote; keep `high`/`low` as MFL's min/max
   analogues; carry `times_drafted` as the per-player sample size; carry
   `meta.start_date`/`meta.end_date` as the source window, **separate** from retrieval time.
6. **Build the crosswalk** — `config/ffc-player-crosswalk.yaml` or an extension of
   `identity-aliases.yaml` keyed by `(source_id, external_id)`. Bootstrap by name + team +
   position, **review every entry by hand**, and record reviewer and date. Fail closed on
   anything unreviewed. Expect ~270 entries and a weekly trickle after that.
7. **Retain, do not merge.** Append FFC snapshots to the private store beside MFL's, under
   `market/fantasyfootballcalculator_adp/<season>/<snapshot>/`. Two sources, two retention
   trees, one manifest shape.
8. **Never average the two.** ADR-053 §5, and it is more important here than it was
   hypothetically: MFL publishes a **season-long cumulative** aggregate and FFC a **rolling
   5-to-7-day window**. Those are different statistics about different populations. Normalize
   to source-specific quotes — `market_quote` 2.0 already has the shape — and freeze any
   consensus formula **before** looking at which players it flatters.
9. **Measure the mock-draft population before promoting.** FFC's drafts are mocks run on its
   own site; MFL's are real league drafts. ADR-045 measured what a population difference does
   — dynasty rookie drafts moved rookie prices 3-5× while veterans did not move at all. Do the
   same measurement here, per position and per ADP band, and write it down before FFC prices
   anything the site publishes.
10. **Sequence the pay-off.** The first thing worth shipping is the **half-PPR** cohort, because
    it is the only place FFC can do something MFL cannot. Team-size exactness is *not*
    available and must not be claimed in the UI or the model card.

**A caution about the trend idea.** Snapshotting daily to compute per-player movement is
sound, and this project already retains and trends MFL that way (ADR-042). But FFC's window is
already rolling, so a day-over-day delta on FFC measures *"how the last week's drafters
differ from the week before"*, while the same delta on MFL measures *"how the season-to-date
aggregate shifted"*. They are not the same quantity and must not share a trend rule version.

### 4. The other candidates, unchanged

**FantasyPros / DraftWizard.** The mock-draft directory is a display product and the API is
membership-gated. Already registered `benchmark_only` with redistribution forbidden, and named
in `ffdraft/quality/forbidden.py` so the intrinsic firewall rejects it as a feature. May inform
a comparison; may never feed a published artifact.

**Sleeper by draft-id enumeration.** Recommended against, and the FFC `robots.txt` finding
sharpens why: iterating sequential ids against `https://api.sleeper.app/v1/draft/{id}/picks`
is a bulk scrape, their terms are non-commercial, the sample is biased by id allocation in a
way no post-hoc correction fixes, and the request volume is exactly what `AGENTS.md` §5
forbids. Sleeper stays a **status** source.

**MockoSheet and community aggregate sheets.** Redistribution of other vendors' aggregated
data under no licence this project can rely on.

### 5. Consequences

The gate's meaning is written down and its inherited threshold is flagged as inherited. FFC is
**measured rather than assumed**, and both the measurement and the reading changed: the
headline feature (team-size cohorts) is confirmed not to work — `teams` is accepted and
ignored, byte-identical per player across all four sizes — while the access question, which
`robots.txt` alone would have answered "no", is answered "yes, with attribution and restraint"
by the publisher's own documented terms. Nothing is added to the registry yet, no adapter is
written, and the pipeline is untouched; §3.5 is the path from here.

What a fresh session needs is here: the endpoints, the terms and where they are published,
the schema, the volumes, the one open question and the probe change that answers it, the
identity gap with its size, and a ten-step path ordered so the cheapest disqualifying answer
comes first.

**Revisit at:** a probe run that contradicts any of §3.1-§3.2, or the next
`top_board_priced` failure that is not an identity defect.

### Phase-8 disposition — 2026-08-31: evidence accepted, integration deferred

**Decision: Fantasy Football Calculator is not added to the production V1 market price, and MyFantasyLeague remains the sole V1 price source.** ADR-056's source findings are accepted as measured fact and carried forward; only the *integration* is deferred.

**Why the recommendation changed without the evidence changing.** ADR-056 recommended building, and its reasoning was sound on 2026-08-26: MFL's keeper-free cohort held 227 drafts against a bar of 300, no board could clear its sufficiency rule, and a second source with three genuine scoring cohorts, higher volume and a published standard deviation was the obvious remedy. The premise has since expired. As of 2026-08-31 the keeper-free cohort holds **735 drafts**, every preset reports `sufficient: yes` with no failed clause, the median top-150 player is priced by **487** drafts, and the published board reads 1,889 `medium` against 45 `low` (ADR-052 resolution). The volume problem FFC was going to solve solved itself.

**What adding it now would cost.** Not one change but five, in the final hardening phase:

1. a new production source, with its own availability, rate and terms obligations;
2. a **manually maintained identity crosswalk** — FFC's player id is FFC-internal and bridges to nothing this project already holds, so the join would be a reviewed file rather than a verified id, against ADR-019's whole design;
3. a source-composition methodology that does not exist;
4. new consensus or selection semantics — with two sources, "the market price" needs a rule for which one, or how to combine them;
5. **a changed definition of the published market price**, mid-phase, on a live product.

That is a market-methodology change wearing a hardening change's clothes. The exit gate for this phase is "no known launch-blocking defect"; adding a price source is not a defect fix.

**Specifically not done, and not to be done by halves.** No multi-source ADP. **Do not average MFL and FFC** — a mean of two aggregates over different draft populations, different windows and different scoring mixes is a number with no referent, and it would be published as if it were one. A0 is untouched. FantasyPros stays `benchmark_only` and out of production (ADR-014).

**What survives for the successor.** Everything ADR-056 measured, all of it runner-verified: FFC serves genuine `standard`, `ppr` and `half-ppr` cohorts; it carries substantially more draft volume than MFL; it publishes a per-player standard deviation, which MFL does not and which would replace the min/max range the product currently has to caveat; it publishes a source time window; and its own published terms permit use with attribution and ask clients not to poll unnecessarily. Also settled, and the most expensive thing to have discovered late: **`teams` is accepted and ignored** — per-player ADP and `times_drafted` are byte-identical across league sizes — so FFC offers three scoring cohorts, not twelve scoring × league-size cohorts, and team-size exactness must never be claimed from it.

**Where the value still is: exact half-PPR.** It remains the one thing FFC can do that MFL cannot, and the one place the product still prices a board with a population that is not its own — STD and HALF are priced by an all-scoring cohort, and the Data view says so. That is the pay-off a post-V1 market-methodology change should be aimed at, with a predeclared comparison rule written before any player-level result is looked at.

**Revisit at:** a dedicated post-V1 market-methodology change, not before. Two preconditions: a durable reviewed identity crosswalk with the same fail-closed discipline as the existing bridges, and a frozen source-selection rule committed before its evidence exists.

---

## ADR-057 — Simulation convergence is audited separately from tier-boundary stability

**Date:** 2026-08-31 (Phase 8)

**Status:** **Accepted and implemented.** Amends the open question ADR-034 recorded; does not amend ADR-034's own decision, and changes no production value.

**Context.** ADR-034 selected 10,000 Monte Carlo draws through `phase4_convergence_v1`'s *fallback* clause, because no count in the frozen ladder satisfied every tolerance. It recorded the reason the rule was suspect rather than repairing it mid-phase, and the repair was left as an open question. Two defects in the rule:

1. **It asks one question of two properties.** Monte Carlo sampling error shrinks with more draws. A tier boundary is a discrete cut on a nearly continuous value decline, so where it lands is a property of the curve, not of the sampling; more draws do not fix it and cannot. Combining them means a configuration whose sampling is fine reports "not converged" because its cut positions moved.
2. **Its tier clause is stricter than the gate it protects.** `min_tier_adjusted_rand` is 0.90 here; `phase4_tier_stability_v1` (ADR-035) asks for 0.60, and the promoted configuration measures 0.865 against it. The convergence rule could therefore fail a configuration whose tiers had already passed their own gate. It was also evaluated across draw counts the tier rule was never going to select.

**Decision.** `phase8_simulation_convergence_v1`, frozen in `ffdraft.modeling.convergence_audit` and committed at `87db5e5` **before** it was pointed at any report.

It changes the question, not the answer:

| | `phase4_convergence_v1` | `phase8_simulation_convergence_v1` |
|---|---|---|
| numeric bounds | ten simulation + two tier | the same ten simulation bounds, **inherited verbatim** |
| tier clauses | decisive | reported as observations; ADR-035 owns the property |
| scope | every count in the ladder | the promoted production count only |
| may select a draw count | yes | **no** — there is no code path from the rule to one |

Nothing is loosened; `tests/model/test_convergence_audit.py` asserts each bound equals its Phase-4 value, so a future edit that quietly relaxes one turns a test red. Removing the ladder search is the clause that matters most: it makes the rule structurally incapable of being read, after the fact, for a smaller and cheaper draw count.

**Result, measured after the freeze** (`uv run ffdraft audit-convergence`, over the committed `docs/experiments/phase4-simulation-ranking/experiment.json`, eight comparisons at 10,000 draws):

| criterion | worst observed | bound | |
|---|---:|---:|---|
| fair-rank Spearman | 0.9994 | ≥ 0.9990 | pass |
| top-50 overlap | 0.9800 | ≥ 0.9600 | pass |
| mean \|Δ rank\| top-150 | 1.3467 | ≤ 1.5000 | pass |
| max \|Δ replacement\| | 0.2491 | ≤ 0.5000 | pass |
| mean \|Δ outer VORP\| | 0.4507 | ≤ 0.6000 | pass |
| p99 \|Δ outer VORP\| | 2.7212 | ≤ 5.0000 | pass |
| p99 \|Δ P50 VORP\| | 2.8457 | ≤ 3.0000 | pass |
| **mean \|Δ expected VORP\|** | **0.3141** | ≤ 0.2500 | **fail** |
| **mean \|Δ P50 VORP\|** | **0.4160** | ≤ 0.3500 | **fail** |
| **p99 \|Δ expected VORP\|** | **1.9288** | ≤ 1.5000 | **fail** |

**The audit does not pass, and it says something much more specific than the composite rule did.** *Ranking is operationally converged and value is not.* Between two seeds at 10,000 draws the published order barely moves — Spearman 0.9994, 98% of the top fifty retained, an average top-150 player shifting 1.35 places — and the replacement level, which is what makes VORP league-relative at all, agrees to within half its tolerance. What still moves is a player's central value in fantasy points, by about a third of a point on average and 19–29% beyond tolerance on three of the four evaluated scenarios. Tier agreement at the promoted count is ARI 0.499 with a five-tier count difference; that is recorded here and decided by ADR-035, not by this rule.

**Consequences.**

- **The production draw count stays at 10,000.** This audit cannot change it and no reading of it should: sampling that has not settled is not an argument for fewer samples.
- **ADR-034 stays open**, but the open question is now a narrow one with a number attached — closing the last 25% of expected-VORP error, not "the convergence rule disagrees with itself".
- The residual is a published limitation, not a hidden one: the Data view already says a build is exactly reproducible for a fixed seed and is not seed-invariant.
- A future simulation refresh has a clean target. Whether it is worth spending draws on is a real question: the quantity that still moves is the one the product does *not* rank by (fair rank is median simulated VORP, and the ranking criteria pass), so the honest framing is that the board's order is trustworthy at this draw count while a player's printed VORP carries about ±0.3 points of Monte Carlo noise.
- ADR-035's threshold was **not** touched, and this ADR is not a route to touching it.

---

## ADR-058 — Methodology is stated once in Data; a board carries only what stops a number being misread

**Date:** 2026-08-31 (Phase 8)

**Status:** **Accepted and implemented.**

**Context.** ADR-041 requires that `confidence` never be shown as a bare label, because "low" beside a player's name reads as "the model is unsure about him" and means the opposite. ADR-043 requires that current status be disclosed as annotation only. ADR-045 requires that an approximate cohort be labelled. Phase 6 satisfied all three the direct way: it put the explanation next to the value, everywhere the value appeared.

On a three-hundred-player board with a card reachable from four surfaces, that produced three paragraphs repeated per player — the confidence rubric, the cohort caveat, and "Current status annotation — not included in the projection or the model. The board above was produced without any of these fields." The owner's Phase-8 review named all three. The problem is not that any of them is wrong; it is that a caveat a reader has met three hundred times is a caveat they have stopped reading, which makes the repetition self-defeating as well as noisy.

**Decision.** **Context on the board; methodology in Data.**

- A repeated surface carries the *minimum that stops a number being misread*: a label (`Market data · Medium`), a qualifier (`approximate cohort`), a badge (`Q · Hamstring`), a five-word marker (`Annotation only — not a model input.`).
- The **definition** — what the label is a statement about, what the cohort could not filter, what "annotation only" means and why an absent designation is not a clearance — lives once in the Data view, and the player card links to it.
- A flag that describes the **build** rather than the player (`cohort_approximate`, `cohort_insufficient`, `insufficient_trend_history`, `market_snapshot_stale`) is explained once at view level and suppressed per row. `web/src/data/flags.ts` names that set explicitly, so a new build-level flag is a one-line addition rather than a judgement call at each call site.
- Nothing is deleted. Every disclosure removed from a repeated surface has a home in Data, and `web/tests/app.test.tsx` pins the ones whose loss would be a truthfulness regression rather than a tidiness win.

**What this does not license.** It is not permission to move a caveat *out of sight*. The test that distinguishes the two: could a reader who never opens Data misread a number on the board? If yes, the board keeps enough to prevent it. That is why `approximate cohort` stays on the card beside the ADP and why the status badge stays on every row that has one — and why `Medium` stays a visible word rather than a colour.

**Consequences.** ADR-041, ADR-043 and ADR-045 are satisfied by the Data view plus the on-board markers, not by per-row prose. A future surface that shows a confidence label, a cohort-derived price or a status field inherits the same rule; adding a paragraph beside one of them is a regression, and adding a *new* disclosure means adding it to Data.

---

## ADR-059 — The behavioural suite is single-engine; a smoke suite is three-engine

**Date:** 2026-08-31 (Phase 8)

**Status:** **Accepted and implemented.** Amends ADR-048's dependency set.

**Context.** Phase 6 ran the entire end-to-end suite on Chromium and recorded browser coverage as Phase-8 work. Phase 8 then made the question urgent: the Tier Board and Draft Rail moved off SVG onto CSS grid, `color-mix()`, container-relative percentage geometry and `<dialog>` in two presentations. Those have materially different histories in Gecko and WebKit than in Blink, and WebKit shipped `<dialog>` and `::backdrop` last of the three.

Running the whole suite three times is the obvious answer and the wrong one. Roughly forty of its assertions are about logic — a table sorts, a query string round-trips, two artifacts join, a degraded artifact degrades one feature — none of which varies by rendering engine. Tripling the slowest gate in the repository to re-prove them would buy nothing and would be paid on every pull request.

**Decision.** Two suites, split by whether the property under test is engine-dependent.

| suite | engines | what it covers |
|---|---|---|
| `board.spec.ts`, `mobile.spec.ts`, `a11y.spec.ts` | Chromium | behaviour, URL state, degraded modes, accessibility conformance |
| `smoke.spec.ts` | Chromium, Firefox, WebKit | primary flows, layout and reflow, focus, `<dialog>` semantics, downloads, base path, reduced motion |

Chromium is in the smoke suite as well as the other two, so a smoke failure can be told apart from an engine difference: red everywhere is the product, red in one is the browser.

**Where it runs.** `.github/workflows/ci.yml` gains a `browsers` job. This is the one gate that genuinely cannot run in the development sandbox — its egress policy blocks `cdn.playwright.dev`, so Firefox and WebKit cannot be downloaded there at all, while Chromium is preinstalled. That is the same shape as ADR-009's source probes: the environment that can answer the question is the runner, so the question is asked there. First green run: [33407642729](https://github.com/jeisey/jeisey-tiers/actions/runs/33407642729).

**Dependencies (amending ADR-048).**

- **added** `@axe-core/playwright`, dev-only, exact-pinned. Automated WCAG scanning is not a substitute for the keyboard pass — `a11y.spec.ts` says so in code by asserting the properties a scanner cannot judge — but it found four real contrast and reflow defects on its first run against the redesign, which is a better return than any other dependency in the repository.
- **removed** `d3-scale`, `d3-array` and their `@types` packages. The Phase-8 encodings are CSS geometry rather than SVG, so nothing imports them. They were in ADR-048's set because Phase 6's charts used `scaleLinear`; keeping an unused runtime dependency in a published bundle is exactly the "unnecessary dependency" the Phase-8 review asks about.

The frontend's production dependency set is now `react`, `react-dom` and `@tanstack/react-table`. Still no router, no UI kit, no charting framework, no CSS framework.

---

## ADR-060 — The Phase-10 source evidence is taken on a runner, four passes deep, and the FantasyPros answer is not the one the roadmap expected

**Date:** 2026-09-02 (Phase 10)

**Status:** **Accepted.** Evidence: `docs/source-probes/2026-09-02/phase10-report.md`, runs [33642792347](https://github.com/jeisey/jeisey-tiers/actions/runs/33642792347), [33643152957](https://github.com/jeisey/jeisey-tiers/actions/runs/33643152957), [33643545952](https://github.com/jeisey/jeisey-tiers/actions/runs/33643545952) and [33643980189](https://github.com/jeisey/jeisey-tiers/actions/runs/33643980189).

**Context.** `AGENTS.md` section 3 forbids writing an adapter against a remembered schema, and the development sandbox's egress policy denies all four Phase-10 vendor hosts — the same constraint ADR-009 and ADR-053 recorded, unchanged. `docs/RELEASE2_ROADMAP.md` 10.1 also asks the phase *not* to rediscover settled facts, and to re-probe only what can change operationally.

**Decision.** Three probe scripts and one dispatch-only workflow, and a rule about how far to keep asking: a probe stops when the answer decides something, and asks again when the answer raises a question that decides something else. That took four passes, and only the first was planned.

Run 1 answered FFC and Sleeper completely and gave FantasyPros an answer that looked like a schema and was actually a symptom: ten rows, `count: 1777`, `public_api_limited: true`. Run 2 asked whether that was a page size, trying `limit`, `offset`, `start`, `page`, `max_results` and `ranks`; all eight variants returned the same ten rows and the same first player. Run 3 asked what the key could reach anyway — forty players across the four core positions, no ADP field in any response, `/adp` a 403 — and ran out of its own budget one section short. Run 4 spent four requests on that section rather than re-asking the thirty questions that already had answers.

**The probes are budget-aware because the budget is the constraint.** `scripts/probe_fantasypros.py` counts its own requests, refuses to exceed its allowance, paces at one per second, and routes every printed line through a guard that suppresses any line containing the API key. The job log of a public repository is world-readable; that guard is not decoration, and it is the reason the key can be used in a public-repo workflow at all.

**Discovery before assumption.** The FantasyPros probe fetches the published documentation and probes the paths the vendor names. When the documentation yielded no machine-readable path list, the probe said so and labelled its fallback list *candidates* — so a 404 is recorded as a measurement rather than mistaken for a schema.

**What this changes.** ADR-062 productionises FFC. ADR-064 records why FantasyPros ships as an implemented, retained, unpublished source. Nothing about MyFantasyLeague moves.

---

## ADR-061 — FFC identity is a one-time linkage with a reviewable artifact, not a nightly fuzzy match

**Date:** 2026-09-02 (Phase 10)

**Status:** **Accepted and implemented.** Measured: 222 of 222 relevant rows, **100.000%** coverage, zero quarantined, against a 90% gate. Evidence: `docs/source-probes/2026-09-02/fantasyfootballcalculator_adp-linkage/report.json`, run [33650112635](https://github.com/jeisey/jeisey-tiers/actions/runs/33650112635).

**Context.** `AGENTS.md` section 6 forbids a production join that depends solely on normalized names. MyFantasyLeague obeys that by construction: its export carries an `espn_id`, the registry indexes it, and a second bridge cross-checks the first. Fantasy Football Calculator publishes an internal `player_id` that maps to nothing outside FFC, and no bridge exists to build.

**Decision.** Split the join in two. The *proposal* is name-derived, runs once, and produces a file a person can read; the *production join* is an exact id lookup against that file. `ffdraft link-market-source` writes `config/market-aliases/fantasyfootballcalculator_adp.yaml` plus a machine-readable coverage report and a quarantine CSV; `ffdraft capture-market-source` never scores a name.

That is what makes this acceptable rather than a loophole. The fuzzy step is auditable, dated, versioned, and never repeated for a player already in the file.

**The rules, and why each exists.**

- **Block on position, exactly.** A QB may never reach an RB however similar the names. The blocking key is the same exact `Position.parse` table the rest of the project uses, so a team-unit token like `TMWR` cannot become WR.
- **Never block on team.** Teams go stale around trades and free agency. Team agreement is a tie-break and a diagnostic; the gold set contains a row whose team is wrong and which must still resolve.
- **Refuse on ambiguity.** A tie, a thin margin, or two canonical players who normalize to one name each quarantine with a reason. The failure being avoided is a confident wrong answer, not a missing one.
- **Surface the top-300 tail separately.** A 92% aggregate that hides three second-round picks is worse than an 88% one that does not.

**The gold set changed the code, not the other way round.** It exposed that `ffdraft.identity.names.normalize_name` — correct for the resolver's diagnostics — replaces all punctuation with a space, leaving `de andre` against `deandre` for one man's name. Linkage therefore has its own key, `linkage_key`, differing by exactly one rule: an apostrophe or a period is elided because it carries no word boundary, while a hyphen still becomes one. Two gold expectations were also wrong and were corrected to what the rule *should* do — Jonah is not Jonas, and a 91.7 near-miss at the same position is a refusal.

**RapidFuzz, not an entity-resolution framework** (`AGENTS.md` section 13). A few hundred football names need a normalized indel similarity, which is one small MIT-licensed dependency. `fuzz.ratio` rather than a token-set ratio, deliberately: a partial ratio treats "Michael Thomas" and "Thomas" as near-identical, which is exactly wrong at a position where several real players share a surname.

**The measured result is stronger than the gate.** Every one of the 222 accepted rows resolved by *exact* normalized name and position; the fuzzy path was not needed once against this population. That is not an argument for removing it — it is the machinery that keeps a future rookie spelling or a mid-season signing from silently going unpriced — but it does mean today's alias file rests entirely on exact matches, which is worth knowing when reading it.

**Generated aliases never outrank reviewed ones.** `config/identity-aliases.yaml` is loaded last and wins. A machine's reading of a name must not overwrite a person's decision about a player, usually written down precisely because the automatic path could not see him (ADR-019, ADR-054).

---

## ADR-062 — Fantasy Football Calculator ships; `teams` is still ignored, and the window is not MyFantasyLeague's

**Date:** 2026-09-02 (Phase 10)

**Status:** **Accepted and implemented.** Supersedes ADR-053's deferral. Confirms ADR-056's `teams` finding rather than overturning it.

**Context.** ADR-056 measured FFC in Phase 8 and ADR-053 deferred the integration because the volume problem it would have solved had solved itself. `docs/RELEASE2_ROADMAP.md` 10.1.1 reopens the integration and forbids reopening the general question.

**Decision.** FFC becomes a production ADP source with three exact scoring cohorts and an explicitly unknowable league size.

**`teams` is accepted and ignored — reproduced exactly.** Per-player `adp` and `times_drafted` compared across 8/10/12/14-team requests in all three formats: **zero rows differ in any of the nine comparisons**. ADR-056 stands, no successor is written, and `league_size` is null on every FFC quote with a `league_size_not_observed` flag saying the null is a refusal to claim rather than a gap. A semantic check fails the build if any FFC row ever carries one.

**The window is the finding this ADR adds.** `meta.start_date`/`end_date` came back as `2026-08-26`/`2026-09-02`: a **seven-day rolling window**. MyFantasyLeague aggregates the season to date. Both are called "ADP" and they are not the same measurement, so `market_quote` 3.0 carries an `aggregation_window_type`, the UI prints it beside the selector, and a semantic check refuses to let an FFC row claim to be cumulative. Presenting the two as interchangeable would be the opaque consensus Release 2's guardrail 2.3 forbids.

**Dispersion is two fields, not one.** FFC publishes `stdev` (221/221 populated, 0.60–31.90) *and* `high`/`low`. A standard deviation and two extreme order statistics are different quantities: the first estimates spread, the second widen with sample size. They occupy `adp_sd` and `min_pick`/`max_pick` respectively, and MyFantasyLeague's permanent `adp_sd` null is enforced by its own check.

**`high`/`low` are ordered numerically rather than by their labels.** FFC's table reads "High" for the *earliest* pick, which is the smaller number — the opposite of how "high" reads in English. The adapter sorts the pair, so it is correct under either convention and a vendor that swapped them could not silently invert a published range. The observed orientation is counted into the batch detail as evidence instead of being trusted.

**Cadence.** One request per cohort per day, three cohorts, with a descriptive contactable User-Agent. FFC's published terms permit API use with attribution and ask clients not to poll unnecessarily; every downstream stage reads the retained snapshot.

**Volume, for the record:** standard 1,794 drafts / 221 rows, half-PPR 3,142 / 233, PPR 8,007 / 264. The deepest ADP is 201.1. **FFC's entire population is smaller than 300**, so "FFC top 300" means the whole of FFC — which is what the surface rule uses, because the rule asks for the top of each market, not for a market to have 300 rows.

---

## ADR-063 — Three universes, not one `head(300)`

**Date:** 2026-09-02 (Phase 10)

**Status:** **Accepted and implemented.**

**Context.** Release 1 published `board.head(config.board_depth)` with a frozen depth of 300. That single line was three decisions wearing one number, and it produced a real defect: a player the market was drafting around RB20–30 could be absent from the public Tier Board, the status artifact and every market comparison, because his intrinsic fair rank fell below 300 — with nothing anywhere that would notice.

**Decision.** Separate the three decisions, and version the one that was frozen.

1. **Intrinsic/model universe** — every eligible QB/RB/WR/TE the football-only model can value. Market-blind and unchanged.
2. **Tier segmentation universe** — the contiguous fair-ranked prefix tiers are computed over. Versioned: `phase4_tier_depth_v1` (300) is kept so a Release 1 board stays reproducible, and `phase10_tier_depth_v2` supersedes it.
3. **Public surface universe** — who is searchable and displayable, because either the model or current external evidence says he matters.

**The invariant that makes this safe:** a market signal may change *whether a player is surfaced*; it may never change his projection, VORP, fair rank or tier. A surfaced player from beyond the tier depth therefore carries `outside_tier_board=true` and **no tier**, rather than a fabricated one. He has a fair rank — the model computed it — and that is exactly the number a reader needs beside a market price that disagrees with it.

**Every surfaced player carries machine-readable reasons.** `SurfaceReason` is a closed vocabulary, and a source with no declared reason raises rather than producing an unlabelled row: a surfaced player nobody can explain later is worse than an error. The vocabulary is deliberately larger than draft mode needs, because Phase 12 must surface a third-string back who became the starter in week 6, and a contract that changes shape mid-season is a contract nobody trusts.

**The coverage gate is critical, not a warning.** A warning is effectively what the old design had — nothing looked, so nothing complained. Resolved top-market players absent from the surface fail the build. Identity-unresolved source rows are counted **separately**, because folding them into the denominator is precisely how a coverage number stays at 100% while players go missing.

**A regression test reproduces the original bug.** `test_a_market_relevant_player_below_the_tier_depth_cannot_disappear` surfaces a synthetic player at fair rank 640, and `test_the_old_truncated_board_would_fail_the_gate` feeds the rule a pre-truncated board and asserts it fails — proof the gate is load-bearing rather than decorative.

**The depth itself is a reasoned choice, not a measured optimum, and that distinction is recorded rather than smoothed over.** Roadmap 10.5 asks for a depth chosen from the measured market-coverage distribution. `scripts/phase10_depth_analysis.py` was written to produce it and found the question unanswerable from published artifacts: an arbitrage row exists only for a player already on the tier board, so measured against a board published at depth 300, every "priced players beyond 300" count is **zero by construction** — including the deepest-priced figure the choice depends on. Run [33655647823](https://github.com/jeisey/jeisey-tiers/actions/runs/33655647823) returned exactly that, nine blocks of zeros, and reading it as "300 is sufficient" would have been the wrong-denominator mistake ADR-054 recorded in a different place. The script now detects the circularity and refuses to conclude from it.

What remains measured, and does bound the choice: 300 is definitively too shallow, because the roadmap's own motivating case is one market-priced player beyond it and one is enough; FFC's whole published population is 221–264 rows with a deepest ADP of 201.1; and the deepest launch preset drafts 182 players. **500 is the smallest simple value with real headroom over the one bound that is measured.**

What makes an unmeasured depth acceptable here is the thing that was missing before: the surface coverage gate is **critical**. If 500 is ever too shallow, a resolved top-market player fails the build rather than disappearing quietly. The unguarded 300 had no such backstop, which is why it failed silently for a whole preseason. Answering the question properly needs the full intrinsic board joined against a market snapshot — a production build with the retained store attached — and the first live multi-source refresh is where that happens.

---

## ADR-064 — FantasyPros is implemented, retained, and not published: the key's tier serves ten rows and no ADP

**Date:** 2026-09-02 (Phase 10)

**Status:** **Accepted.** This is a **failed exit criterion**, recorded rather than rounded up. Evidence: `docs/source-probes/2026-09-02/phase10-report.md` section 2.

**Context.** `docs/RELEASE2_ROADMAP.md` 10.1.3 promotes FantasyPros from `benchmark_only` to an approved production source for **both ADP and ECR**, publicly visible in the Tier and Arbitrage surfaces, with the owner's key already provisioned as `FANTASYPROS_API_KEY`. The roadmap notes responses are truncated and instructs the probe to find the official strategy for complete coverage — and warns, in item 7, not to mistake a truncated response for a complete top-300 market.

**What was measured.** The key is on the **free** tier. Every response carries `public_api_limited: true` and returns exactly **ten rows**; `limit`, `offset`, `start`, `page`, `max_results` and `ranks` were each tried and all eight variants returned the same ten rows and the same first player. There is no pagination to find. Per-position calls widen the *population* to the top ten of each, giving **forty distinct players** across QB/RB/WR/TE — against a documented `count` of 407 receivers and 225 tight ends alone.

**And there is no ADP at all.** `/json/nfl/{season}/adp` answers `403 Missing Authentication Token`; `type=adp` on the consensus endpoint returns the ECR row shape with no ADP-like field. A `fantasypros_adp` column would have nothing behind it.

**Decision.** Build it completely and publish nothing from it.

The adapter, the 50/day budget (half the vendor's stated 100, per the roadmap), the one-request-per-second pacing, the header-only key handling, the deterministic 12-request call plan and the append-only retention all ship and are tested. `MarketSourceSpec.publishable` is `False` with the reason attached, `semantic_checks` raises a **critical** check whenever a response declares itself limited, and the capture records the source as retained-not-published. Enabling it is a one-line registry change the day a key without the cap is provisioned.

**Why not ship the forty rows.** Because they would be read as "FantasyPros ECR" — a consensus — and they are 13% of one position. The roadmap's own surface gate compounds this: it requires 100% of each enabled source's top 300 to be publicly reachable, which is unevaluable for a source whose top 300 cannot be retrieved. Enabling FantasyPros would therefore make an honest gate dishonest. Publishing nothing keeps every other gate meaningful and makes the enablement trivial later.

**What did come out of it.** FantasyPros joins **by id**, not by name: `sportsdata_id` resolved 40/40 through the Sportradar index and `player_yahoo_id` 36/40 through Yahoo. It needs none of FFC's linkage. And the ECR itself is real and correctly scoped — `rank_ecr`, `rank_ave`, `rank_min/max/std`, `pos_rank`, 93–109 experts, and STD/HALF/PPR genuinely reorder — so the moment the tier allows a complete response, the work is done.

**Attribution ships regardless.** `Data` → `07 Sources and attribution` names FantasyPros, says the key never reaches the page, and says why no number is published. A source read server-side is a source used, and their terms ask for attribution whether or not a number is displayed.

**Revisit when:** a key whose responses omit `public_api_limited` (or set it false) and whose `count` equals the rows delivered. That is the exact, checkable condition, and the adapter already tests for it on every capture.

---

## ADR-065 — One comparison per source, and a median that is never promoted to a price

**Date:** 2026-09-02 (Phase 10)

**Status:** **Accepted and implemented.** `arbitrage_record` 1.1 → **1.2**, additive.

**Context.** Release 1 had one price and one gap, so "the market" needed no qualification. Release 2 has several. Release 2's guardrail 2.3 forbids averaging unlike market signals into an opaque consensus, and roadmap 10.4 requires every published comparison to be reconstructable from its components.

**Decision.** Compute one independent comparison per source using A0's frozen arithmetic (ADR-040) unchanged — `rank_gap = market_adp − fair_rank`, `regional_value_gap = ln(market_adp / fair_rank)` — and add a cross-market summary that is labelled a summary everywhere it appears.

**Additive, not a rewrite.** Every 1.1 field keeps its exact meaning and its MyFantasyLeague provenance, so a Release 1 consumer reading by name still finds what it read before (guardrail 2.1). The MFL entry inside `markets` is derived from the same `MarketPrice` the flat fields are written from, so the two views cannot drift.

**ECR is separated structurally, not by convention.** `markets[].market_signal_type` is `const: "adp"` and `expert_consensus.market_signal_type` is `const: "ecr"` in the schema; the cross-market summary filters on signal type; and the consensus gap is named `ecr_gap` rather than `rank_gap`, so a caller reaching for the wrong field gets an `AttributeError` instead of a plausible number. There is no code path that can put an expert rank into `market_adp_median`.

**Expert dispersion gets its own columns.** FantasyPros publishes `rank_ave`, `rank_min`, `rank_max` and `rank_std` across ninety-odd experts. Those are measured in *ranks*; writing them into `min_pick`/`max_pick`/`adp_sd` would put an expert-rank spread under a column named after a draft pick. `consensus_rank_*` exists for exactly that reason.

**`market_adp_median` is a convenience.** The sources describe different populations over different windows — FFC's rolling week against MyFantasyLeague's whole season — so a median across them is a summary with a caveat, and promoting it to canonical would require its own frozen methodology first. The interesting number beside it is `market_disagreement_range`, which is the thing a single-source board could not tell you.

**`league_size` is null unless it was observed.** `MarketPrice.league_size` is the *preset's* team count; it becomes an observation only when the selection rule found an exact cohort (ADR-039). An approximate cohort priced "any league size", so the column stays null — the same refusal FFC's null expresses, reached for a different reason.

**CSV needed a real answer.** A cell holds a scalar, and `str()` on an array of comparisons produces a Python repr. An artifact may now declare a *projection*: an explicit ordered column set and the function that fills it. The arbitrage projection names the source and the signal in every column, because roadmap 10.6 asks for explicit names and because a flattened CSV is exactly where the JSON's structural separation could quietly be undone.

---

## ADR-066 — The market trend is drawn from a published artifact, and up means earlier

**Date:** 2026-09-02 (Phase 10)

**Status:** **Accepted and implemented.** New artifact `market_trend_series.json`, record contract 1.0.

**Context.** Release 1 published the trend as a bare number — `-3.11`, "moving later (less expensive)". Accurate, and hard to feel: a steady drift and a two-day collapse produce the same slope, and only one of them is news. Roadmap 10.7 asks for the same quantity as a shape.

**Decision.** Publish the points, and draw them small.

**The browser must never call a vendor.** A chart that fetched history client-side would put a vendor on the critical path of a static page and would leak the reader's interest to a third party. So the series is generated at build time from the append-only snapshot store the trend was already computed over, published as its own artifact, and fetched like every other `/data/*.json`. The frontend bundle test asserts the fetch list contains no vendor host.

**The orientation is the design problem.** Lower ADP means *earlier* — more expensive, more wanted. Plotted naively, "the market likes him more" is a line that falls, which is the opposite of what a reader's eye reports. The y axis is inverted, the axis is labelled to say so, and the caption prints an arrow *and* a word so the direction survives greyscale and a screen reader. A test asserts the path's last y coordinate is above its first when the ADP fell.

**Sparse history is a state, not an empty chart.** Below three points the component says so in words. Two points make a line that implies a trend the store cannot support, and the store is genuinely young for any newly captured source.

> **Superseded in part by ADR-081 (2026-09-07).** This clause conflated two questions. It is
> right that two points cannot support a *slope*; it is wrong that they cannot be *shown*. A
> retained ADP is an observation whether or not another follows it, and refusing to draw one
> is how a market with seven real snapshots came to read "0 snapshots so far" on a live card.
> The scalar's gate is unchanged and still `phase5_trend_v1`; the chart's threshold is gone.
> The rest of this ADR stands, and the "asserted equal by the cross-artifact validator" claim
> below is now true — ADR-081 wrote the check that was described here and never implemented.

**The scalar stays.** `market_trend` still sorts the table, still exports to CSV, and is still what the accessible summary reads. The chart draws the history that produced it; it does not replace it.

**Scoped to the published surface.** A series for a player no card can open is weight every visitor downloads for nothing. The restriction is by *published row* rather than by tier depth, so a market-surfaced exception (ADR-063) keeps its chart.

> **Narrowed by ADR-081.** The scope is now the published row **per source**: a market that
> priced a player last Tuesday and dropped him by Friday still has observations inside the
> seven-day window, and charting them puts a history under a card that says it has no price.

---

## ADR-067 — Phase 10 is wired into production, and a column exists only if data fills it

**Date:** 2026-09-03 (post-Phase-10 correction)

**Status:** **Accepted and implemented.** No contract version changes; four always-empty CSV columns removed.

**Context.** Phase 10 shipped and merged. The first refreshes after it ran green, deployed, and produced a board that was — in every respect a reader could see — Release 1 with three extra column headings. FFC did not appear. The board was still 300 rows. `FP ECR` and `Spread` rendered an em dash on every row of every preset.

Nothing had failed. Every gate passed, because every gate was measuring the parts in isolation:

* `daily-refresh.yml` captured MyFantasyLeague and Sleeper. It never called `capture-market-source`, so no FFC snapshot was ever retained;
* `pipeline/market.py` called `build_arbitrage_records` with no `extra_quotes`, no `surfaces` and no `surfaced_rows`, so every published row carried one market;
* production published `board.head(TIER_BOARD_DEPTH)` — Phase 4's frozen study depth of 300. `TIER_DEPTH_V2` (500) and `build_surface_universe` were imported by no pipeline at all.

The adapters, contracts, linkage, comparison maths, surface rule and frontend were all built, tested and documented. None of them were connected to the thing that runs every morning. The unit tests passed because they drove the libraries directly; the artifact validator passed because a single-market artifact is a *valid* artifact.

**Decision.**

**The pipeline is wired, and the join is its own module.** `ffdraft.market.extra` reads retained non-MFL snapshots back into `SourceQuote`s and per-source top-N memberships. It is read-only over the store, and a source that is absent, stale (>48h) or wholly unresolved contributes nothing *and says so* in the quality gate and in `build_metadata.json`. A missing market must never again be indistinguishable from a market nobody asked for.

**Published depth is not modelling depth.** `TIER_BOARD_DEPTH = 300` stays exactly where it is: Phase 4's stability evidence was measured against it and changing it there would silently restate that evidence. The CLI now publishes at `TIER_DEPTH_RULE.depth`, and those two constants meet in exactly one line. Raising the published depth also widens the tier segmentation input from 300 to 500 players, which is what `TIER_DEPTH_V2` being a *tier* depth means.

**The surface rule gets the board it needs.** It cannot rescue a player from a board he was already cut from, and the arbitrage stage reads a published artifact that is truncated by definition. `build-current --full-board` writes the untruncated universe outside the published directory; `build-arbitrage --full-board` reads it. Absent, the build behaves exactly as it did before — publish the prefix, rescue nobody — and records that it did.

**A missing market player has two causes and one symptom.** From inside `build_surface_universe`, "not in the board I was given" is either a truncated board (the Release 1 bug, silent, critical) or a player the model never valued (a projection gap, real, not worth taking a live site down for). Only the caller knows which board it passed, so the caller certifies it: `board_is_complete` defaults to `False`, because a caller who has not thought about it is exactly the one who might be passing a prefix. Membership is also restricted to `CORE_POSITIONS` — a kicker was never eligible for a V1 board, and counting one as missing would fail a production build over a player the model is not supposed to rank.

**A column is a promise that there is something in it.** `FP ECR` is removed from the arbitrage table and its four `fantasypros_ecr*` columns from the CSV projection: FantasyPros publishes nothing at the provisioned API tier (ADR-064) and an always-empty column is a claim the artifact cannot keep. The remaining market-dependent columns — Dispersion, Spread — are rendered only when some row in the current view has a value, so a market that is absent, stale or newly added is handled without anyone editing a component. `Trend` is deliberately exempt: its empty state is *specified* (an em dash means "no evidence yet", never `0`; ADR-042), which is not the same thing as a column for a market that was never captured.

**Consequences.** FFC capture is `continue-on-error`: a second market is an enrichment, and its outage must degrade the board to one market rather than fail the refresh that publishes the intrinsic tiers. The tier board is 500 rows per block rather than 300, so artifact bytes and table rows grow by roughly two thirds. Tier boundaries in the top 300 may move, because the segmentation now sees 500 players — that is a consequence of the decision, not a side effect of it, and the first production build is where it becomes measurable.

**What this was really about.** Every individual piece of Phase 10 was correct. What was missing was the question "what will a reader see tomorrow morning?", asked against the pipeline that actually runs rather than against the tests. A test suite that drives libraries directly cannot answer it, and neither can a validator whose job is to accept any well-formed artifact.

**Correction, one refresh later.** The first production build after this shipped failed on `cross_artifact.arbitrage_player_not_in_tiers` for ten players in `redraft-10`. The rule says every arbitrage row must describe a player the tier artifact publishes — true for the whole of Release 1, and false the moment the surface rule started rescuing players from beyond the published depth. A surfaced player is *deliberately* on the arbitrage board and *deliberately* absent from tiers; requiring the subset relation forbids the rescue.

The invariant now exempts a row that **declares** itself an exception, in both `outside_tier_board` and `surface_reasons`. The failure the rule was written for — an arbitrage row for a player the board has no valuation for at all — is untouched and still critical, and half a declaration earns nothing. The exemption also makes a new lie reachable, so it is checked: a row flagged as beyond the tier depth while tiers publishes him is `cross_artifact.surface_exception_is_on_the_board`.

That this was found by a production build rather than by a test is the same lesson twice. Wiring the emission of surfaced rows without asking which existing invariants described the old shape is exactly the gap this ADR was written about.

**Correction, two refreshes later — and the reason there were three.** The next build failed `verify:board` on all thirty arbitrage rows against a page that was *right*: the board defaults to FFC, whose seven-day window prices a riser earlier than MyFantasyLeague's season aggregate, and the verifier compared the rendered cell to the flat V1 `market_adp`, which is MFL's.

The audit that followed found the same assumption in three more places. The draft rail rendered `market_adp` and said "MyFantasyLeague ADP" while the table followed the selector — and claimed, in its own words, that *"the arbitrage table below carries the same numbers."* The player card's tile was labelled `MFL ADP`. A `board.spec.ts` check read the Trend column by cell index and broke when Spread appeared, which is the third time positional indexing has broken a check here.

**The root cause of all of it: no fixture in the repository had ever carried a second market.** Not the Python golden artifact, not the TypeScript fixtures. Every local gate — 1,212 Python tests, 272 vitest, 70 Playwright, `verify:board`, `validate-artifacts` — ran against a single-market bundle with no surfaced rows. Every consumer that only misbehaves on the real shape was invisible until a production refresh hit it, and each fix revealed the next one because the fixture still could not reproduce any of them.

So the fixture now carries what production produces: two markets that **disagree** (agreement would hide a consumer reading the wrong one), a third of rows priced by only one market, asymmetric dispersion fields, and a surfaced player with a real price. Both fixture generators build it, so every gate exercises it without anyone remembering to.

Two decisions the owner took on the back of it. **The selector governs the whole page** — rail, card and table read the chosen market, and the card's readout is labelled by the source the number actually came from rather than by the selection, because the cross-market view resolves to one real source. **An unpriced row keeps its place** and shows an em dash: a source covering part of the board is normal, and hiding him would make the board's population depend on which market you were reading.

One regression this uncovered had nothing to do with markets. The selector renders only when a build publishes two or more, so on a phone it had never been laid out at all; as a numbered section with an explanatory paragraph it pushed the board itself below the fold. It is a control now, sized like one, and its note is dropped under 30rem — the labels already read `FFC Recent` and `MFL Cumulative`, so the window is in the control rather than in a sentence beneath it.

## ADR-068 — The rest-of-season grain, and why a snapshot's membership is a cutoff rule rather than a season rule

**Status.** Accepted, Phase 11.

**Context.** Phase 11 needs a training grain for a model that answers "given the season so far".
The roadmap fixes it as `season × through_week × player × scoring_preset` and asks for the
cutoff rule to be "explicit and testable".

**Decision.** `ros_cutoff_v1`: a snapshot **through week N** of season Y may read completed
regular-season weeks `1..N` of season Y and any season strictly before Y, and predicts weeks
`N+1..horizon.last_week` of season Y. Week 0 is refused, because that snapshot is the
preseason board and the preseason board is `intrinsic-cb-hurdle-v1`'s job. The last modelled
snapshot is `last_week − 1`, because a snapshot with an empty remaining horizon has no label
to learn from and would only teach the model that seasons end — which
`remaining_horizon_weeks` already says.

The universe is the union of the season's leakage-safe preseason eligible universe and
everyone with a scored appearance at or before the cutoff.

**The part that was nearly wrong.** The first implementation made universe membership a
*season* property: anyone who appeared anywhere in season Y got a row at every cutoff of
season Y. That puts the fact of a week-9 signing into a week-3 snapshot. The row looks
innocuous — zero games, zero points, every rate null — but its *existence* is information
from six weeks in the future, and a production week-3 build could not have produced it.

It was found by the constructive leakage audit rather than by review: rebuilding week 3 from a
panel truncated at week 3 produced 96 rows where the full build produced 120. The published
dataset had in fact never contained those rows — a downstream `position` filter dropped them,
because position for an unobserved arrival is null — so nothing shipped wrong. That is luck,
not design, and the rule is now enforced where it belongs, in
`ffdraft.ros.features.build_in_season_features`, where the audit can see it.

**Consequences.** A mid-season arrival exists in the dataset only from the snapshot that first
observes him; a preseason-universe player who never appears keeps a zero-labelled row at every
cutoff, because dropping him is survivorship bias. 8.7% of players in the 2017-2025 build are
in-season arrivals, and they are reported as their own predeclared cohort.

---

---

## ADR-069 — 2025 is the rest-of-season sealed season, and it is not a fully naive one

**Status.** Accepted, Phase 11.

**Context.** The roadmap requires "one final sealed season evaluated only after architecture and
promotion rules freeze". Two seasons were available: 2025, the most recent fully labelled one,
and 2024, which no part of this project has ever evaluated anything on.

2025 is not neutral. Phase 4 opened it once, as the **preseason** model's final holdout
(ADR-025), so this project has seen 2025 season-total outcomes.

**Decision.** Seal 2025, and state the qualification rather than glossing it.

2025 is the closest available analogue of the 2026 in-season environment the model will run in
— the same 18-week schedule, the same upstream coverage, the same depth-chart era. Sealing 2024
instead would buy a fully naive result at the cost of a season further from production and one
fewer development fold, and would leave the most production-like season permanently unusable
for evaluation.

What has never been examined is any 2025 *rest-of-season* snapshot, through-week label or
metric on them. The seal is structural, not conventional: `load_ros_dataset` drops the rows
unless a `RosFinalEvalAuthorization` carrying `RELEASE-ROS-FINAL-HOLDOUT-2025` is supplied, and
Release 1's token does not work here (nor this one there) — opening one holdout must never open
the other.

**Consequences.** A 2025 rest-of-season result is strong but not fully naive evidence, because
season totals correlate with rest-of-season totals. Every report and the model card say so.
The residual exposure is bounded and stated; it is not zero, and pretending otherwise would be
the more misleading choice.

---

---

## ADR-070 — `intrinsic-ros-v1` has no injury or practice-report feature

**Status.** Accepted, Phase 11.

**Context.** The single largest driver of rest-of-season availability is injury, and nflverse
publishes weekly injury reports back to 2009. Roadmap 11.3 nonetheless says: *"Current
injury/status data should remain annotation-only unless Phase 11 proves a historical,
point-in-time injury source with adequate coverage."*

**Decision.** No injury or practice-report feature enters the model. The reasons are
operational rather than aesthetic:

- this repository has never ingested the feed, so there is no adapter, no recorded schema, no
  measured coverage and no fail-closed behaviour for it;
- there is no production capture path, so a feature trained on it could not be served;
- the *point-in-time* question is unanswered. A weekly injury table can be rebuilt after the
  fact; whether the week-6 row reflects what was known in week 6 is exactly what
  `verify_before_use` exists to establish, and establishing it is a source-probe task, not a
  modelling one.

Admitting it on the strength of "the current data exists" is the move 11.3 forbids, and it is
the same move ADR-011 refused for preseason injuries.

**What carries the signal instead.** `weeks_since_last_game`, `consecutive_weeks_missed`,
`games_share_to_date` and `active_last_week`. They are football-only, reproducible at every
historical cutoff, and they say what an injury feed would say a week later: this player has not
been on the field.

**Consequences.** The model is worst on players returning from a long absence, which is
reported as its own predeclared cohort rather than pooled away. The revisit condition is
explicit: a recorded schema, a measured historical point-in-time coverage rate, a capture path
in the daily refresh, and a fail-closed check — the same four things every other source in
`config/source-registry.yaml` had to produce.

---

---

## ADR-071 — In-season replacement is the best **unrostered** player, not the best unstarted one

**Status.** Accepted, Phase 11. Rule `ros_replacement_v1`; measured in
`docs/experiments/phase11-ros-value/value_study.md`.

**Context.** Roadmap 11.5 refuses to let this be assumed: *"Do not silently assume preseason
draft opportunity cost and in-season roster replacement are identical concepts."* Release 1's
replacement baseline is the best player nobody **starts**, after allocating the whole board
into the league's starting slots. That is draft opportunity cost — what it costs to spend a
pick rather than take the next player at the position.

In November nobody is spending a pick. The alternative to holding a player is the waiver wire,
and the waiver wire is the best player nobody **rosters**.

**Decision.** The rest-of-season board uses `rostered_depth`: after the starting slots are
filled, fill `teams × bench` bench places, then take the best player nobody rosters.

**The bench is filled by surplus over the starting-slot baseline, not by raw points.** A
points-greedy bench would hoard quarterbacks, whose raw totals dwarf every other position and
whose marginal value over a freely available quarterback is almost nothing. Surplus is what a
manager actually compares, and it makes the rule self-consistent: the same quantity decides who
is rostered and what replacement is.

**The rule was frozen before the measurement, and it defaults the other way on a tie.** If the
two interpretations were indistinguishable on the published board — fair-rank Spearman ≥ 0.999,
mean |Δrank| in the top 150 ≤ 1.0 and top-50 overlap ≥ 0.98 in *every* scenario — Release 1's
rule would be retained for continuity.

**What was measured.** Twelve scenarios (three scoring presets × weeks 1, 4, 8 and 12), both
rules over identical simulated seasons, `redraft-12`, 10,000 draws:

- worst fair-rank Spearman **0.9981** (threshold 0.999);
- largest mean |Δrank| inside the top 150 **2.15** (threshold 1.0);
- smallest top-50 overlap **0.940** (threshold 0.98);
- largest single rank change **41 places**.

Every clause of the indistinguishability test fails somewhere, so the in-season meaning is
used. The disagreement is not enormous — the two boards agree on 94-100% of the top fifty — but
it is systematic, it is largest at the positions where bench depth is real, and a board that
called it noise would be asserting something the measurement contradicts.

**Consequences.** `ros_expected_vorp` is not comparable with the preseason `expected_vorp`, and
the public column names say so (`ros_fair_rank`, `ros_vorp_p25/p50/p75`, `ros_tier`). The
`bench` field of `config/league-defaults.yaml`, which V1 carried for user context only, becomes
load-bearing for the rest-of-season board. Release 1's draw loop takes the allocation rule as a
parameter whose default is unchanged, so every preseason artifact is byte-identical and there
is one draw loop in the repository rather than two that could drift.

---

---

## ADR-072 — The rest-of-season evaluation cell is one week's board

**Status.** Accepted, Phase 11.

**Context.** Phase 3's evaluation cell is `validation season × position × scoring preset`, and
the paired bootstrap resamples rows within it. At the rest-of-season grain that would be wrong:
a player contributes sixteen rows to a season, so a season-level cell contains the same player
sixteen times and a row bootstrap would treat those repeats as independent observations. The
interval would be too narrow, and the gate reads intervals.

**Decision.** The cell is `season × through_week × position × scoring_preset` — one week's
board. Within it every row is a different player, which is both the unit a fantasy decision is
made over and the unit a row bootstrap is valid on. Macro means across cells then weight a week
in September the same as a week in December, and a top-K retrieval metric means "the right
twenty-four receivers for the rest of *this* season", which is the question a reader is asking.

**Consequences.** There are roughly 960 development cells rather than 60, so the bootstrap is
the slowest stage of the experiment. Cohort rank correlations are macro-averaged over the cells
a cohort touches rather than pooled, because pooling would rank a week-2 quarterback against a
week-14 tight end — a comparison no board makes.

---

---

## ADR-073 — `RC1` beats every declared baseline and is not promoted, because the coverage clause fires on the zero-game cohort

**Status.** Accepted, Phase 11. The candidate is **not promoted** under `ros_promotion_v1`.

**Context.** The frozen gate was committed before the candidate existed (`c7815f9`, then
`af30b38`). Five chronological folds, 253,197 scored rows, 948 evaluation cells, four declared
baselines and one candidate. The comparator was picked by the frozen rule — lowest development
macro pinball loss — and that is `R2`, the shrinkage blend.

**What was measured.**

| model | MAE | pinball | Spearman | P10-P90 coverage |
|---|---|---|---|---|
| R0 preseason prorated | 14.05 | 5.313 | 0.578 | 0.785 |
| R1 current rate | 11.05 | 4.500 | 0.779 | 0.805 |
| **R2 shrinkage blend** | 12.32 | **4.444** | 0.677 | 0.790 |
| R3 availability prior | 15.83 | 5.520 | 0.751 | 0.693 |
| **RC1 hurdle** | **9.86** | **3.635** | **0.797** | 0.869 |

`RC1` minus `R2`, paired within cell over 1,000 replicates: MAE **−2.4632**
[−2.5305, −2.3958]; mean pinball **−0.8084** [−0.8328, −0.7857]; Spearman **+0.1203**
[+0.1184, +0.1229]. All three intervals exclude zero. Clauses 1, 2 and 3 pass comfortably.

**Clause 4 fails on one cohort.** `games_played_band / no_games` — 131,844 rows, 52% of the
frame, every player who has not appeared yet at his snapshot's cutoff — records a candidate
P10-P90 coverage of **0.964**, above the band's 0.95 ceiling.

**Decision. The threshold does not move, and the candidate is not promoted.**

The coverage band exists to catch an interval so wide it says nothing. The evidence says this
is not that:

| | baseline `R2` | candidate `RC1` |
|---|---|---|
| MAE | 5.82 | **2.05** |
| P10-P90 coverage | 0.825 | 0.964 |
| mean P10-P90 width | 17.1 | **14.5** |

The candidate's interval on this cohort is **narrower** than the baseline's and covers more of
the outcomes. That is not a vacuous interval; it is an interval correctly concentrated on an
atom. Rather more than half of these rows have a true remaining-points value of exactly zero,
because a player who has not played by week N frequently never plays at all, and a P10-P90
band that straddles zero contains the outcome exactly.

So the clause is firing on a property of the *target distribution* rather than on a defect in
the model. That is a finding about the rule, and the rule is not edited in response to the
result it produced — that is the move `AGENTS.md` section 8 and the whole Phase-3/Phase-4
precedent exist to prevent. Phase 4 shipped two failing gates as published limitations
(ADR-034, ADR-035) rather than moving their thresholds, and this is the third.

**What a successor rule would have to do**, and what it may not do: a coverage clause that
handles an atom needs to be *stated before* it is measured, not fitted to this cohort. The
obvious candidates — splitting coverage by whether the outcome is zero, or scoring the atom
separately from the continuous part — are both defensible and both need their own ADR, their
own freeze and their own evaluation. Raising the ceiling to 0.97 because 0.964 was observed is
not one of them.

**Consequences.**

- `intrinsic-ros-v1` is **not** a promoted production model. Phase 12 inherits a measured,
  reproducible, non-promoted candidate and the exact clause that stopped it.
- Nothing is published. No artifact, no schema, no frontend surface.
- The gate's other clauses did their job: the candidate is decisively better on every primary
  metric, no position collapses, and eleven of the twelve required cohorts are clean.
- The two cohorts a reader should look at next are `three_plus_games` (MAE 16.44 → 16.09, the
  smallest gain on the board: once a player has real current-season evidence, the blend is
  nearly as good) and `returning_from_absence` (Spearman 0.294 → 0.311, both near-random —
  the cohort ADR-070 predicted would be worst, and it is).

**The sealed season says the same thing.** 2025 was opened once, after the architecture, the
promotion rule and the replacement decision were all committed. 53,307 rows, 192 cells, one
fold trained on 2017-2024:

| model | MAE | pinball | Spearman | P10-P90 coverage |
|---|---|---|---|---|
| R2 (comparator) | 11.59 | 4.140 | 0.679 | 0.809 |
| RC1 | **9.34** | **3.427** | **0.795** | 0.870 |

Paired: MAE **−2.2497** [−2.3774, −2.1285]; pinball **−0.7136** [−0.7513, −0.6755]; Spearman
**+0.1163** [+0.1120, +0.1216]. Every development conclusion reproduces out of time, including
the failure: `no_games` coverage is **0.957**, still above the ceiling and still on a *narrower*
interval than the baseline's (11.3 against 14.6).

One additional cohort fails on 2025 and did not in development: `in_season_arrival`, MAE
**1.08 → 1.69** on 315 rows. It is worth reading rather than dismissing. On 2025's in-season
arrivals the baseline predicts approximately nothing with a 1.7-point interval and is mostly
right, because most of them scored approximately nothing; the candidate spreads 13.9 points of
interval over them. The candidate is nonetheless *better ordered* on the same rows — Spearman
−0.060 against +0.160, i.e. the baseline is worse than random and the candidate is weakly
positive. A 315-row cohort where the incumbent wins by confidently predicting zero is exactly
the kind of finding a cohort clause exists to surface, and it is surfaced rather than pooled
away.

**The holdout is spent.** It was opened once, for the frozen architecture, and it cannot be
reused. Any successor candidate needs a different evaluation strategy and a future season.

---

## ADR-074 — Rest-of-season convergence and tier stability fail the same frozen gates the preseason board failed

**Status.** Accepted, Phase 11. Both failures published, neither threshold moved.

**Context.** The frozen `phase4_convergence_v1` and `phase4_tier_stability_v1` rules are pure
functions of measured evidence, stated on quantities a reader of the board sees. Phase 11
reuses them unchanged rather than inventing rest-of-season versions, which is what holds the
in-season board to the same bar as the draft board.

**Convergence: no qualifying draw count.** The ladder is [1000, 2500, 5000, 10000]. At 10,000
draws, seed-to-seed comparison still breaks three tolerances:

- `PPR w04` mean |Δrank| in the top 150 **1.63** against a 1.50 bound;
- `PPR w04` tier ARI **0.451** against a 0.900 bound;
- `PPR w12` tier ARI **0.811** against a 0.900 bound.

The value quantities are fine — mean |Δ expected VORP| is 0.244 against a 0.25 bound and mean
|Δ P50 VORP| 0.278 against 0.35. What does not converge is the **tier partition**, which is a
restatement of the stability finding below rather than a separate one: a boundary that is not
sharply located moves between two seeds of the same simulation. 10,000 is used as the declared
fallback and the breaches are recorded, exactly as ADR-034 did preseason.

**Tier stability: boundary agreement 0.167 against a 0.500 bound.** Everything else passes, and
by a distance: bootstrap ARI **0.857**, singleton rate **0.000**, tier-count CV **0.074**,
cross-preset ARI **0.524**, and realized remaining VORP falls across **100%** of adjacent tier
pairs. So tier *membership* is highly reproducible and tiers *order realized value perfectly*;
what is not reproducible is exactly where one tier stops and the next begins.

That is the same failure mode Phase 4 measured preseason (agreement 0.239) and the same
response: a rest-of-season tier is a band, never a line, and any surface that shows one must say
so. `phase4_tier_v1` selects penalty **3.0** — 6.8 mean tiers, no singletons, largest tier 25%
of the board.

**Consequences.** Phase 12 inherits a tier boundary it may not draw as a hard edge, and a draw
count that is a fallback rather than a converged value. Both are published limitations rather
than repaired thresholds, for the third and fourth time in this repository.

---

## ADR-075 — `ros_promotion_v1` clause 4 measured the target, not the model; `ros_promotion_v2` states the same intent on quantities that survive an atom

**Status.** Accepted, Phase 11. Frozen and committed **before** being applied to any evidence.
`ros_promotion_v1` is unchanged, still in the codebase, still evaluated and still reported;
ADR-073's record that `RC1` failed it stands.

**Context.** v1 clause 4 required every decisive cohort's empirical P10-P90 coverage to lie
inside `[0.60, 0.95]`. `RC1` failed on one cohort, `games_played_band / no_games`, at 0.964.
ADR-073 recorded the failure, refused to move the threshold, and named the open question: is a
coverage clause stated as an absolute band the right instrument for this target at all?

**The arithmetic says no, and it is not a close call.**

A P10-P90 interval covers 80% of outcomes *for a continuous target*. That is a theorem about
continuity, not a property of good forecasting. Write `F` for a row's true predictive CDF and
`F⁻¹(u) = inf{y : F(y) ≥ u}` for the generalized inverse any quantile model reports. A
**perfectly calibrated** forecaster's closed interval covers

```text
P(F⁻¹(0.10) ≤ Y ≤ F⁻¹(0.90)) = F(F⁻¹(0.90)) − F(F⁻¹(0.10)−)
```

* continuous `F` — both terms are exact, coverage is 0.80;
* an atom of mass `p ≥ 0.10` at zero, with `Y` effectively bounded below by it — then
  `F⁻¹(0.10) = 0`, `F(0−) = 0`, and coverage is `F(F⁻¹(0.90)) = 0.90`, **exactly**, however
  large the atom;
* an atom of mass `p ≥ 0.90` — both reported quantiles are zero, the interval collapses to the
  single point zero, and coverage is `p` itself.

The third case is decisive: a **perfectly calibrated forecaster with an interval of width zero
breaches v1's 0.95 ceiling.** A clause written to catch "an interval so wide it says nothing"
refuses the narrowest possible correct interval. That is not a strict threshold; it is the
wrong measurement. A test asserts each of the three cases on synthetic data.

**And the measurement agrees.** The climatological reference (`ffdraft.ros.reference`) — the
coverage a forecaster that knows the evaluation cell and the cohort but nothing about the
player attains, computed from outcomes alone — across the twenty-two development cohorts:

| cohort | P(Y=0) | attainable coverage | climatological width |
|---|---|---|---|
| `full_universe / all` | 0.568 | 0.893 | 65.6 |
| `games_played_band / no_games` | **0.885** | **0.926** | **4.5** |
| `high_capital_rookie` | 0.099 | 0.898 | 136.0 |
| `high_capital_underperforming` | 0.180 | 0.843 | 63.4 |
| every cohort measured | 0.099-0.885 | **0.843-0.926** | 4.5-136.0 |

**Not one cohort has an attainable coverage near 0.80.** The band was centred on a value the
target distribution makes unreachable everywhere, and on the zero-game cohort the 0.95 ceiling
sits 0.024 above what calibration itself achieves. v1 clause 4 was measuring how much
probability mass the target puts on a single point.

**Decision. `ros_promotion_v2`.** Clauses 1-3 are v1's, unchanged — they were already stated on
a proper scoring rule, a point metric and a rank metric, none affected by the target's shape.
Clause 4 keeps v1's intent and states it on quantities that survive an atom:

| | clause | change |
|---|---|---|
| 4a | cohort MAE at most 5% worse | **unchanged from v1** |
| 4b | cohort Spearman at most 0.030 worse | **unchanged from v1** |
| 4c | cohort mean **pinball loss** at most 5% worse | **new** — proper, atom-safe, the local analogue of clause 1 |
| 4d | interval fails only if wider than **both** the baseline's **and** climatology's | **replaces** the coverage ceiling |
| 4e | coverage within **±0.15 of the cohort's attainable coverage** | **replaces** the absolute band |

*Why 4c.* Pinball loss is a proper scoring rule for quantile forecasts and is well defined for
a mixed discrete-continuous target. It is the clause that actually detects a distributionally
worse forecast — the job v1 was asking a coverage band to do, which a coverage band cannot do.

*Why 4d.* "An interval so wide it says nothing" means *wider than knowing nothing*, and
climatology is what knowing nothing looks like. An atom makes a calibrated interval **narrower**,
so 4d cannot be tripped by the phenomenon that tripped v1. A test asserts that the exact
configuration an atom produces — narrower than the baseline, better covered — can never fail it.

*Why 4e, and why it is not a loosening.* The band moves with what calibration can attain
instead of sitting at a fixed 0.80. On a continuous cohort the reference **is** 0.80 and 4e
reduces to `[0.65, 0.95]`. The tolerance, 0.15, is **v1's own upper allowance** (0.95 − 0.80)
applied to both sides, which **tightens** the under-coverage allowance from v1's 0.20 to 0.15.
A test asserts the consequence: a cohort covering 0.62 against a continuous reference passes v1
and **fails v2**. A rule reverse-engineered to admit a particular candidate would have loosened
a bound; this one loosens none, and adds a clause v1 did not have.

**The reference is a diagnostic of the target, never a competitor.** It is computed from
outcomes only — no model input, no prediction, no fitted parameter — is identical for every
model compared against it, and cannot win or lose a comparison. A test asserts it is invariant
to adding a prediction column.

**What v2 does not do.** It does not raise a ceiling. It does not exempt a cohort. It does not
weaken clauses 1-3. It does not alter, replace or repeal `ros_promotion_v1`, whose thresholds,
code and verdict on `RC1` are preserved verbatim, reported alongside v2's in every report, and
recorded in ADR-073.

**Freeze discipline.** This ADR and `ros_promotion_v2` were committed before the rule was
applied to any evidence, in the same shape the original gate was frozen before the candidate
existed. Clauses 4c, 4d and 4e are all live and all capable of refusing `RC1`; whatever they
say is what gets reported.

**Consequences.** Every rest-of-season report carries two verdicts. Comparing a future
candidate against `RC1` must use v2, because v1 cannot rank two models on a zero-inflated
cohort. The preseason model's gates are untouched: `phase3_promotion_v1` judges a season-total
target whose zero share is 44%, and whether its own coverage clause is mis-specified for the
same reason is a real question this ADR does not answer and does not touch.

---

## ADR-076 — The sparse-history and long-absence cohorts: no model change, and what each one costs

**Status.** Accepted, Phase 11. Decided on **development evidence only** (2020-2024, 253,197
rows). The sealed season is spent and is not an input to anything below.

### `in_season_arrival` — no special handling

4,296 development rows: players outside the season's preseason eligible universe, whose entire
preseason feature block is null. The question is whether the production model needs a
deterministic fallback to one of the declared simple baselines on sparse-history rows.

| | baseline `R2` | candidate `RC1` |
|---|---|---|
| mean pinball | 3.122 | **2.477** (−20.7%) |
| Spearman | 0.492 | **0.552** |
| MAE | 6.82 | **6.73** |
| P10-P90 coverage | 0.659 | **0.867** |
| attainable coverage | 0.896 | 0.896 |
| coverage gap | **−0.237** | **−0.029** |
| mean P10-P90 width | 12.0 | 25.3 |
| climatological width | 28.3 | 28.3 |

**Decision: no fallback, and no model change of any kind.**

The candidate wins the proper score by 21%, wins ordering, and edges MAE. What looks at first
like the baseline's advantage — a 12.0-wide interval against the candidate's 25.3 — is the
defect, not the merit: climatology on this cohort is 28.3 wide, so `R2` is claiming to know
these players more than twice as precisely as knowing nothing, and it pays for that with a
coverage of 0.659 against an attainable 0.896. It under-covers by 0.237. Were `R2` the
candidate it would fail `ros_promotion_v2` clause 4e outright.

Swapping a well-calibrated forecast for an overconfident one, on precisely the cohort with the
least information, would be the wrong trade in the direction that matters least visibly.

**Two constraints reinforce it.** First, `RC1` already carries the honest signal: the
`in_preseason_universe` indicator is a declared model input, so the model *knows* these rows are
sparse and widens accordingly — a fallback would be hand-coding what the model already does.
Second, and decisively: **a fallback would change production outputs, and there is no sealed
season left to make an honest promotion claim about the changed model.** 2025 is spent
(ADR-069). Inventing a fallback now would either be evaluated on the data that selected it or
not evaluated at all. Neither is acceptable, and the correct response to that is to not make
the change.

**On the already-published 2025 figure.** `final_holdout.md` records `in_season_arrival` MAE
1.08 → 1.69 on 315 rows, a cohort a twelfth the size of the development one. It is not an input
to this decision and was not used to reach it. Read against the development evidence it is the
same phenomenon rather than a contradiction: a baseline that predicts approximately zero with a
1.7-point interval wins MAE on a cohort that mostly scored approximately zero, and the same
baseline under-covers by 0.237 in development. Nothing here is a reason to change the model,
and if a future phase disagrees it needs a future season, not this one.

### `returning_from_absence` — a real limitation, no model change, a disclosure requirement

18,951 development rows (7.5% of the frame): players who have appeared this season but have
missed at least three consecutive weeks ending at the cutoff.

| | baseline `R2` | candidate `RC1` |
|---|---|---|
| mean pinball | 2.820 | **2.352** |
| MAE | 8.39 | **6.44** |
| Spearman | **0.294** | **0.311** |
| coverage / attainable | 0.814 / 0.864 | 0.912 / 0.864 |

`RC1` is better on every axis. **Both are close to unable to order this cohort at all.** A
Spearman of 0.311 means a rest-of-season ranking *within* the returning-from-absence group is
barely better than arbitrary — against 0.797 on the full universe. That is the measured price
of having no injury feed, and it is exactly the cohort ADR-070 predicted would be worst.

**No injury feature is added.** ADR-070's four conditions — a recorded schema, a measured
historical point-in-time coverage rate, a capture path in the daily refresh, and a fail-closed
check — are unchanged and unmet, and "the current data exists" is still not one of them.

**What Phase 12 must therefore communicate.** The model infers absence from the box score
alone: a player cleared to return this week and a player out for the season are, to it,
identical rows that have not appeared for N weeks. A rest-of-season number for such a player
is a statement about football history, not about medical status, and a reader who mistakes the
two is being misled by the product rather than by the model. Phase 12 must therefore:

1. carry a **machine-readable per-row flag** in the published artifact, set by the same
   condition this cohort is defined by — `has_played_this_season` and
   `consecutive_weeks_missed >= 3` — versioned in the artifact schema like every other public
   field;
2. publish `weeks_since_last_game` alongside it, so the claim is checkable rather than asserted;
3. state, wherever such a row is shown, that the estimate uses **no injury or practice-report
   information** and infers absence from appearances only;
4. never present the flag as a status, a designation, or medical knowledge — the honest phrasing
   is "has not appeared for N weeks", which is what the model actually knows;
5. not encode it by colour alone (`AGENTS.md` section 11), and
6. surface the measured ordering weakness rather than only the flag: within this cohort the
   board's order is close to uninformative, and the published limitation list must say so.

This ADR specifies the contract. Phase 12 implements it; Phase 11 builds no UI.

---

## ADR-077 — `RC1` is accepted for Phase 12, and what Phase 12 inherits with it

**Status.** Accepted, Phase 11.

## `RC1 ACCEPTED FOR PHASE 12`

`intrinsic-ros-v1` (`rc1_ros_hurdle_v1`) is a **production-ready rest-of-season model** under
`ros_promotion_v2`. It remains, permanently and on the record, a model that **failed**
`ros_promotion_v1` (ADR-073). Both statements are true, both are published, and neither
replaces the other.

**Why the v1 failure is a gate-specification issue and not a model defect.** ADR-075 has the
argument and the proof; in one line: v1 bounded cohort coverage against a nominal 0.80 that
only a continuous target attains, and this target is 56.8% zeros. A perfectly calibrated
forecaster with an interval of **width zero** breaches v1's ceiling — a clause written to catch
"an interval so wide it says nothing" refuses the narrowest possible correct interval. The
climatological reference confirms it across all twenty-two cohorts: calibration attains
0.843-0.926, never 0.80. On the cohort that failed v1, `RC1`'s interval is **narrower** than
the baseline's (14.5 against 17.1), its MAE is **a third** of it (2.05 against 5.82), its
pinball loss is **43% better** (0.994 against 1.754), and it sits **closer to attainable
calibration than the baseline does** (+0.039 against −0.101).

**Why this is not a threshold moved to fit a result.** The successor was committed in `5e532c7`
containing the rule and no result, and applied afterwards to the frozen prediction frame the
original run wrote — the same rows, no refit, macro metrics reproducing to the digit. It keeps
every v1 threshold that remained meaningful, adds a clause v1 did not have (4c, a proper local
score), and **tightens** the under-coverage allowance from 0.20 to 0.15.

The measured consequence of that tightening is the strongest evidence available, because it
cuts against the outcome:

| cohort | candidate coverage | attainable | gap | v2 headroom |
|---|---|---|---|---|
| `high_capital_rookie` | 0.763 | 0.898 | **−0.135** | **0.015** |
| `changed_team_in_season` | 0.782 | 0.900 | −0.118 | 0.032 |
| `extreme_uncertainty` | 0.781 | 0.880 | −0.098 | 0.052 |
| `games_played_band / no_games` | 0.964 | 0.926 | +0.039 | 0.111 |

Every one of those three near-misses is a **comfortable pass under v1** and a near-failure
under v2, and all three are on the *under*-coverage side. `RC1` passes its successor gate with
**0.015** of headroom on its tightest clause — a rule written to let it through would not have
left it hanging by a hundredth on a clause it made stricter. The cohort v1 refused it for is
now only the tenth-tightest of twenty-two.

**What Phase 12 inherits.** All of it is measured, none of it is repaired:

1. **The model is overconfident on high-draft-capital rookies.** Coverage 0.763 against an
   attainable 0.898 — the tightest clause in the gate, 0.015 from failing. A re-measurement on
   new data could push it over. This is the first thing to check on any future evidence.
2. **It cannot order the long-absence cohort.** Spearman 0.311 on 18,951 rows against 0.797 on
   the full universe. ADR-076 specifies the six-part disclosure contract this obliges.
3. **Its intervals on the zero-game cohort are conservative.** 14.5 wide against a
   climatological 4.5 — narrower than the baseline and better scored, but wider than the near
   point mass the cohort actually is. Not a gate failure; a real observation.
4. **The sealed season is spent.** 2025 was opened once, before this readiness pass began, and
   this pass changed no model output — no fallback, no retrain, no tuning, no feature — so the
   published out-of-time result still describes the model being accepted. **Any future change to
   `RC1`'s outputs invalidates that and needs a fresh sealed season.** That constraint is why
   ADR-076 declines a sparse-history fallback rather than designing one.
5. **The tiers are bands, not lines**, and the draw count is a fallback rather than a converged
   value (ADR-074). Unchanged.
6. **There is still no injury feature** (ADR-070), and the cohort that needs one is measurably
   the worst.

**What "accepted" does and does not license.** It licenses Phase 12 to build the in-season
product on `intrinsic-ros-v1` as a promoted model. It does not license publishing a number
without the ADR-076 disclosures, drawing a tier boundary as a line, changing the model's
outputs without a new sealed season, or presenting `ros_fair_rank` as comparable with the
preseason `fair_rank`.

**`ros_promotion_v2` was deliberately not applied to the sealed season.** The saved 2025
prediction frame is on disk and re-scoring it would have cost one command, so the omission is a
choice rather than an oversight. 2025 is spent: it was opened once to measure the frozen
architecture, and running a *newly written rule* against it would be using the sealed season to
evaluate the rule — a second bite at the one thing that only works once. `final_holdout.md`
therefore still carries the v1 verdict alone and is byte-identical to the version committed
before this pass. The acceptance rests on development evidence, which is where a promotion
decision belongs; the sealed season's contribution is what it always was, an out-of-time check
that every development conclusion reproduced.

**Evidence.** `docs/experiments/phase11-ros/experiment.md` (both verdicts, side by side),
`docs/experiments/phase11-ros/final_holdout.md` (the spent season, v1 verdict, unchanged),
`docs/experiments/phase11-ros-value/value_study.md`, `models/cards/intrinsic-ros-v1.md`.

---

## ADR-078 — A post-promotion production refit is not a model change: `ros_production_fit_v1`

**Status:** Accepted, Phase 12. Amends ADR-077's fourth inherited constraint by naming the one
operation it was never meant to prohibit. It **loosens nothing**: every rule about changing
`RC1` stands exactly as written.

### The problem this exists to settle

Phase 11 validated `intrinsic-ros-v1` chronologically and accepted it (ADR-077), and then
stopped. It persisted **no** `models/production/intrinsic-ros-v1`. Every prediction Phase 11
ever made came out of a fold: `RosHurdleCandidate.fit_predict` deliberately exposes no fitted
object, because fold isolation in this repository is structural rather than remembered
(`ffdraft/ros/estimators.py`). There is therefore nothing on disk for a 2026 build to load,
and no amount of care in Phase 12 conjures one.

Serving 2026 needs a fit. ADR-077 says:

> **Any future change to `RC1`'s outputs invalidates that and needs a fresh sealed season.**

Read literally and without a distinction, that sentence forbids fitting the accepted
architecture on data at all — which would mean the model accepted for Phase 12 can never be
served in Phase 12. That is not what ADR-077 decided; it is what its wording fails to
separate. ADR-077's target is unambiguous in its own text: the four things it enumerates are
*"no fallback, no retrain, no tuning, no feature"* — **design** changes, made in response to a
result, that would invalidate the claim the spent sealed season supports.

### Decision

Two operations exist and they are not the same operation.

| | **production refit** (routine) | **methodology change** (gated) |
|---|---|---|
| architecture | `rc1_ros_hurdle_v1`, byte-identical code path | changed |
| features | `ros_core_v1` (`f5ad9df207795351`) | changed |
| hyperparameters | `RC1_PARAMETERS`, `RC1_NUM_BOOST_ROUND` | changed |
| composition, copula, calibration | unchanged | changed |
| fallback behaviour | none, as ADR-076 decided | added |
| what may differ | **the labelled rows fitted on, and nothing else** | anything |
| evidence required | the frozen configuration hash matches | a fresh sealed season |
| sealed season | unaffected — the accepted claim is about the architecture | invalidated |

A **production refit** is `ros_production_fit_v1`. It is permitted, it is routine, it is the
only way a validated architecture reaches a reader, and it is exactly what
`train_production_model` already does for the preseason model — a path this repository has
run since Phase 4 without anyone calling it a model change.

A **methodology change** is everything else, and ADR-077 governs it unchanged. The rule
against actual model changes is **not weakened**: it is given the boundary it always implied.

### Why a refit does not spend the sealed season

The claim the 2025 holdout supports is a claim about an *architecture* — that
`rc1_ros_hurdle_v1`, fitted on seasons strictly before the season it scores, beats every
declared baseline out of time. That claim is evaluated by fitting the architecture on a
training window and scoring an unseen season, which is what all five development folds and
the one sealed fold did. A production fit is the *same operation with the same code* on the
widest permitted window; it produces a member of the family the holdout measured, not a new
family. Refusing it would make the holdout evidence for nothing, because no fit at all would
be permitted.

The converse is what ADR-077 forbids and what stays forbidden: choosing a different family
(a sparse-history fallback, a new feature, a tuned parameter) *after* looking at a result
means the sealed season selected the design, and no honest out-of-time claim survives that.

### The protocol — `ros_production_fit_v1`

1. **Freeze first, in code.** `ffdraft/ros/frozen.py` holds the accepted architecture as
   constants: model version, candidate version, parameters, boost rounds, composition draws,
   quantile levels, seed, feature set. `RosProductionSpec.configuration_hash()` is a digest
   over all of it, is written into the artifact, and is asserted by a test against the
   candidate class the evaluation actually ran. A refit whose hash differs is not a refit.
2. **Fit on the maximum historically permitted labelled data.** Seasons 2017-2025 inclusive:
   `ROS_TRAIN_START_SEASON` (Phase 3's inherited W2 window) through
   `ROS_PRODUCTION_LAST_TRAINING_SEASON = 2025`.
3. **2025 is included only because its holdout is spent.** It is sealed by
   `ROS_SEALED_SEASONS = "season >= 2025"`, so including it requires the same explicit
   `RosFinalEvalAuthorization` token the final evaluation required, and the artifact records
   that it was given and why. A model that could quietly widen its own window would make the
   seal decorative.
4. **2026 can never be trained on, by construction and by check.** The seal rule already
   covers it (2026 ≥ 2025), and `train_ros_production_model` additionally refuses any
   training season `>= serving_season`. Two independent barriers, because this is the one
   error that cannot be detected from the output.
5. **Persist and version everything.** One gzipped LightGBM text booster per component and
   quantile — never a pickle (`AGENTS.md` section 5) — a SHA-256 per booster, the feature-set
   and feature-schema hashes, the training seasons, the row counts, the dataset content hash
   and manifest, the library versions, the code SHA and the fit timestamp. Inference refuses
   a frame whose feature contract disagrees.
6. **Serving is not fitting.** `ffdraft build-ros` loads this artifact and never trains.
   A refresh that retrained would be a different model every day, which is the failure mode
   the whole freeze exists to prevent.

### When a refit may be run

Only these, and each is recorded in the artifact's `refit_reason`:

- **`initial_production_fit`** — the first fit after promotion. This one.
- **`new_completed_season`** — a season has completed and its labels exist, so the window
  extends by one. Routine, and still not a methodology change.
- **`reproduction`** — a byte-for-byte rebuild to verify the committed artifact.

Anything else is a methodology change and goes through ADR-077, a fresh sealed season and a
new model version.

### Consequences

- `models/production/intrinsic-ros-v1/` exists and is committed, as the preseason model is.
- The model card gains a production-fit section that is explicitly **not** an evaluation
  section: the fit reports rows, seasons and lineage, and points at Phase 11 for every
  performance number. A production fit produces no new performance claim, because it was
  scored on nothing.
- `final_holdout.md` is untouched and stays untouched. The spent season is not re-scored,
  not re-interpreted, and not cited as evidence about the production fit.
- The six inherited limitations in ADR-077 apply unchanged to the fitted artifact: it is the
  same architecture, so it has the same weaknesses, and Phase 12 publishes them.

---

## ADR-079 — The season starting and a rest-of-season board existing are two different facts

**Status:** Accepted (Phase 12, 2026-09-04)

### Context

Three rules, each correct on its own, disagreed about a window every season contains.

`season_state_v1` flips the product mode to In-Season at the season's **first kickoff**, which
is what `docs/RELEASE2_ROADMAP.md` 12.1 asks for in those words. `ros_cutoff_v1` refuses
**week 0**, because a rest-of-season snapshot needs at least one completed week — week 0 is the
preseason model's grain. `ros_source_freshness_v1` refuses a week upstream has not published.

Between the first kickoff and the first *published* week — Thursday night to the following
Tuesday or Wednesday, every year — the mode says In-Season and no board can be built. The
refresh workflow ran `build-ros` on the mode, the freshness gate returned a **critical**, the
build job failed, and a failed build job does not merely skip the in-season board: the deploy
job is downstream of it, so the **draft** board stopped refreshing too. The site would have
frozen for the first week of every season, and the cause would have looked like an outage.

The same disagreement recurs at the far end. Once the last scored week is played,
`available_through_week` is that week and `RosCutoff` refuses it — correctly, no remaining
horizon exists — by raising `ValueError`. Nothing caught it, so every refresh from the end of
the fantasy season onwards would have crashed rather than done nothing.

Neither window is a source failure. Both are lifecycle states, and both are deterministic from
a schedule published in May.

### Decision

**Separate "has the season started" from "can a rest-of-season board exist".**

1. **`season_state_v1` is unchanged.** The state still becomes `regular_season` at the first
   kickoff, and `SEASON_COMPLETE` still maps to `ProductMode.IN_SEASON`. The roadmap's literal
   semantics are preserved; what changes is that nothing downstream treats the mode as a claim
   that a board exists.
2. **`latest_snapshot_week` is the gate.** It is already `None` in both windows — before the
   first completed week, and once the horizon is spent — and it is now what the refresh
   workflow's `if:` reads, so `build-ros` is not attempted where it cannot succeed. The
   schedule alone decides this; no upstream read is needed.
3. **The freshness gate distinguishes a cadence from an outage.** Nothing buildable with at
   most one week played is `ros.awaiting_first_week`, a **warning**: the refresh stays green,
   the draft build deploys, and no board is published. Nothing buildable with **two or more**
   weeks played is still `ros.no_complete_week`, **critical** — that is not a publication lag.
4. **Season completion is a warning, not an exception.** `_resolve_week` bounds the cutoff by
   the remaining horizon and emits `ros.season_complete` rather than reaching a constructor
   that raises. The last published board is the final one. A structurally zero "week 17" board
   published to keep a tab populated would be a fiction, and is not produced.
5. **An explicitly requested week is exempt from both lifecycle refusals.** Every historical
   season is `season_complete`, so a refusal that also applied to `--through-week` would make
   replaying a finished season impossible — and replay is the only way to exercise this path
   before a season of one's own has started.
6. **The season state travels on `build_metadata.json`.** The draft build is the one thing
   that runs in every state, so its metadata is the only place the frontend can learn the
   season has started while no in-season bundle exists. The block carries the state, the
   product mode, the completed week, the latest snapshot week, a boolean
   `ros_board_expected`, and the build's own sentence about why.

### Why a block and not a season-state artifact

A separate `season_state.json` was considered and rejected. It would say the same thing in a
new file with a new schema, a new fetch, a new 404 path and a new way for two published files
to disagree about one season. `build_metadata.json` is already written by every build, already
fetched on every page load, already versioned, and already the place a reader looks for "what
is this build". The block is optional in the schema, so a build older than this ADR simply has
none and the page says only what it can prove.

### Consequences

- The product has **three** situations, not two: Draft, In-Season, and *season under way with
  no board yet*. The indicator names the third rather than calling it Draft mode, and a notice
  above the draft board states the reason in the build's own words.
- A refresh in either lifecycle window is **green** and publishes the draft bundle alone. The
  packaging gate keys on what the build actually produced rather than on the season, because
  in those windows the draft bundle alone is the correct package.
- Four states — before kickoff, after kickoff with no completed week, week 1 played but not
  published, week 1 available — plus the two at the far end have a test each, asserting the
  resolved cutoff, the gate verdict, and the value the workflow reads.
- `ros_cutoff_v1` is untouched. It still refuses week 0; this ADR routes around it rather than
  weakening it, and a test asserts the refusal directly.

---

## ADR-080 — FantasyPros stays `benchmark_only`, and that no longer blocks Release 2

**Status:** Accepted (Phase 12, 2026-09-04). Supersedes the FantasyPros half of Release 2's
definition-of-done clause 1; does not supersede ADR-064, which records the measurement.

### Context

Release 2's definition of done, clause 1, requires "independent FFC, MFL, and FantasyPros ADP
comparisons plus FantasyPros ECR without conflating the signal types". Phase 10 built the
adapter, the budget, the identity linkage and the capture, then measured what the provisioned
key actually returns (ADR-064):

- every response carries `public_api_limited: true` and `tier: "free"`;
- ten rows per call, and **40 distinct players** across QB/RB/WR/TE, against a documented
  `count` of 407 receivers and 225 tight ends;
- `limit`, `offset`, `start`, `page`, `max_results` and `ranks` all return the same ten rows;
- there is **no ADP at all**: `/json/nfl/{season}/adp` returns `403 Missing Authentication
  Token`, and `type=adp` returns the ECR row shape with no ADP field.

A 40-player consensus published as though it were a market comparison would be worse than
publishing none: it would look like a source and behave like a sample.

The owner has accepted this as an upstream entitlement limitation and does not want Release 2
held open waiting for a different vendor contract.

### Decision

1. **The original criterion is recorded as historically unmet.** It is not restated, softened,
   or marked passed. Clause 1 of the Release 2 definition of done was not met for FantasyPros.
2. **FantasyPros remains `benchmark_only`** under the current entitlement. It feeds no public
   comparison, no model, and no surface decision.
3. **Release 2's production source scope is stated positively**: FFC and MyFantasyLeague for
   draft ADP, published as independent comparisons and never conflated; Sleeper add/drop for
   in-season opportunity. That is the scope the release ships and the scope its documentation
   describes.
4. **The revisit condition is unchanged and stays tested on every capture**: a key whose
   responses omit `public_api_limited` (or set it false) and whose `count` equals the rows
   delivered. Meeting it flips `MarketSourceSpec.publishable` — one line.
5. **This entitlement no longer blocks `v2.0.0`.** A blocker is something the project can act
   on; a vendor tier is not, and holding a finished release against one converts a documented
   limitation into an indefinite hold.

### Consequences

- `docs/releases/v2.0.0.md` records clause 1 as **unmet, superseded by this ADR**, with the
  measurement and the revisit condition, and no longer lists it under release blockers.
- The one operational item that *is* still open — no live in-season week has been built,
  because the season starts on the 10th — stays open, because it is an observation the project
  will make rather than an entitlement it cannot obtain.
- If the entitlement changes, publishing FantasyPros is a Phase-13 source change under the
  ordinary rules, not a re-opening of Release 2.

---

## ADR-081 — Every retained market gets a history; a null slope is a measurement, not a gap

**Date:** 2026-09-07 (post-Release-2 correction)

**Status:** **Accepted and implemented.** No contract version changes; `market_trend_series.json`
gains records for a second source and loses none.

**Context.** A reader opened a player card, with the board's default market (FFC) selected, and
saw a current FFC ADP of 24.5 beside the sentence

> Not enough retained FFC Recent history to draw a trend yet — 0 snapshots so far.

Seven FFC snapshots were in the store at that moment, spanning 3 to 6 September. The card was
describing our own plumbing and phrasing it as a fact about the market. In the cross-market
view there was no chart at all.

Four independent defects produced it, and each had a passing test:

1. **`pipeline/market.py` loaded a trailing window for MyFantasyLeague only.** Every other
   source went through `load_extra_quotes`, which read `read_latest` and nothing else. A second
   market therefore arrived with a price and no past.
2. **`market/extra.py` built `SourceQuote`s with no `market_trend`** — the field existed and was
   never populated — so FFC's slope was `None` because nothing had computed one, which is a
   different fact from "the frozen rule declines to fit this window".
3. **`market_trend_series` was generated for the primary source alone**, so no FFC record was
   ever written, so the chart had nothing to draw whatever the store held.
4. **The frontend filled the resulting nulls in from MyFantasyLeague.** `selected?.market_trend
   ?? arbitrage.market_trend` on the card, `record.market_trend` outright in the Trend column,
   the flat V1 `rank_gap` in the identity rail. The flat fields are MyFantasyLeague's, so with
   FFC selected the reader was shown one market's price beside another market's movement.

And one structural impossibility: the App passed the *market selection* into an index keyed by
source id, so `"cross"` was looked up in a map that could never contain it.

**Decision.**

**The retained-history path is extracted, not duplicated.** `ffdraft.market.history` holds one
`RetainedHistory` per source — the trailing window, the cohort map, the trends — and both
`build_current_market` and `load_extra_quotes` build one. `phase5_trend_v1` is untouched:
`compute_trends` and `observations_from_snapshots` are the same functions Phase 5 froze, and
what changed is that a second source can reach them. Each source's window is anchored on **its
own** newest capture, because two markets are captured by two jobs hours apart and anchoring
one on the other's clock would ask the rule about days a source has no evidence for.

**A source's cohorts are read from its own rows.** A normalized row carries the scoring preset
it describes and the cohort it came from, which is the mapping. FFC resolves to one cohort per
scoring preset; MyFantasyLeague's filter-defined cohorts carry no scoring tag and keep the
ADR-039 selection rule. A scoring preset served by two cohorts is **refused and reported**, not
resolved — choosing would mix populations, which is the one thing the trend rule forbids
outright. Because FFC accepts `teams` and ignores it (ADR-056), its map repeats one cohort
across every league size; the repetition *is* the claim that the source does not observe league
size, and the published `league_size` stays null so nothing can read it as an observation.

**The frozen statistical gate is not weakened to make a chart appear.** FFC on the day this was
found had four observation days over 2.7 days of span: enough observation days,
not enough elapsed span. Its slope stays `null` and its card says `trend collecting`. What
changed is that the *chart* no longer waits for the slope.

**Drawing a history and estimating a trend are different questions.** The component refused to
draw below three points, on the reasoning that two points imply a trend the store cannot
support. That is right about the *slope* and wrong about the *history*: a retained ADP on a
Thursday is a fact whether or not a Saturday follows it. One point draws a point, two draw a
line, and the scalar stays `collecting` until `phase5_trend_v1` qualifies it, independently.

**The chart's x axis is time, and its point reduction is stated.** Captures are not evenly
spaced — the store holds three on one afternoon and none the next morning — so an index axis
would draw a cadence that never happened. Several captures on one UTC calendar day reduce to
**the latest observation of that day**: the reading that was current when the day ended, which
also makes the newest point of the series the price the board publishes. This is a
*presentation* reduction and is allowed to differ from the slope's input, which is still every
retained observation, unreduced.

**One resolution serves the whole card.** `marketView(record, selection)` returns the selected
source's comparison or nothing. The only fallback that remains is the one that was ever meant:
a Release 1 record has no `markets` array at all, and its flat fields are that single source's
own numbers, lifted into the same shape once. A selected market that did not price a player
says so — and still lists the markets that did, because "FFC does not price him" and "nothing
prices him" are different sentences.

**Cross-market mode overlays the real series and invents none.** There is no `cross` source
record, no synthetic averaged history, and no single scalar labelled "cross-market trend": the
per-source slopes are in the chart's legend, which is where a comparison belongs. A record
naming `cross` is refused by the artifact validator and ignored by the chart.

**A series belongs to the market that priced him.** The window is seven days wide and a
market's current price list is not: a player FFC quoted on Tuesday and dropped by Friday still
has observations inside it. Charting them would put a history under a card that says "no
current FFC ADP". The scope is now the published arbitrage row **per source**, which also keeps
ADR-063's market-surfaced exception charted.

**The agreement ADR-066 claimed is now checked.** ADR-066 said the series carries "the same
scalar the arbitrage row carries ... asserted equal by the cross-artifact validator". It was
not — nothing compared them, and the fixture published `market_trend: null` on the board beside
a fabricated slope in the series for two phases. `cross_artifact.trend_series_agreement` now
compares, per source: the slope, the newest point against that market's published ADP, and that
every series belongs to a market on the board. It found a real defect on its first real build
(the dropped-player case above, 20 rows).

**Why the tests missed all of it.** No fixture in this repository had ever carried a *second*
market's retained history. The Python fixture generated `market_trend_series` for the primary
source only; the TypeScript fixtures carried no series artifact at all, so the chart was
rendered by a component test and by nothing else. Both fixtures now carry two markets with
genuinely different cadences — MyFantasyLeague qualifying, FFC chartable-but-unqualified — and
`web/tests/e2e/markethistory.spec.ts` runs the whole path from published bytes to a rendered
card. This is the second time the same lesson has been recorded here (ADR-067); the difference
is that the fixture now expresses the *state*, not only the shape.

**Consequences.** `market_trend_series.json` roughly doubles: 2,232 records became 3,957 on the
2026-09-06 store. The fixture board's MyFantasyLeague rows now carry a measured trend where
they carried `null`, because the fixture's synthetic window qualifies and the artifacts have to
agree. The arbitrage table's Trend column follows the market selector, so the default FFC board
reads an em dash where it used to read MyFantasyLeague's number — that is the correction, not a
regression. `verify-real-build.mjs` opens a card per published market and compares the drawn
marks with the artifact's own bytes.

---

## ADR-082 — A status badge is not an injury report, and a check that lists today's roster codes is not a contract

**Date:** 2026-09-12 (in-season refresh failure)

**Status:** **Accepted and implemented.** No contract version changes; no artifact, schema or
rendered value moves. A verification check and the fixture it runs against do.

**Context.** The 2026-09-12 daily refresh failed its `verify:board` gate on one line:

```
"CJ Daniels: badge \"INA\" but the artifact reports no injury status"
```

The board was right. `player_status.json` carried `roster_status: "INA"` — nflverse's code for
a player declared inactive — with no Sleeper injury designation, and `statusBadge` marked him,
which is what ADR-043 asks for: a badge renders whenever the artifact carries *something*, and
`ACT`/`A01`/`DEV` is the only thing that says nothing. The check was what failed. It read:

```js
if (designation === null && row.badge !== null && !/^(RES|CUT|E14|INJU|NOTE)/.test(row.badge))
```

— an enumeration of the roster codes an August roster feed happens to publish. September
publishes `INA` every week a player is inactive, so the first in-season refresh failed a
correct board on a code nobody had written down.

**This is the third instance of one species in this file.** ADR-052's four-day note recorded the
first two — the Trend column asserted an em dash because the store was too young to have a
slope, and the tier row's name assertion stripped `IR · Knee` out of the cell because that was
the shape of the day's injury report — and stated the rule: **a verification check must assert
the contract, not the day's data.** Both earlier instances were fixed by re-deriving the
expectation from the artifact. This one was not caught by that audit because it does not read
like a pinned value; it reads like a list of valid states, which is the same mistake wearing a
different coat.

**Decision.** `verify-real-build.mjs` derives the badge condition from the bytes:

1. A badge appears **iff** the record carries an annotation — a non-empty `injury_status`,
   `injury_body_part`, `injury_notes` or `practice_participation`, a `sleeper_status` other
   than `Active`, or a `roster_status` outside `ACT`/`A01`/`DEV`. Both directions are checked;
   the old form only caught a badge with no injury behind it, so a *missing* badge on an
   annotated player was invisible unless the annotation happened to be an injury.
2. The badge's second half is compared literally with `injury_body_part`, which the artifact
   publishes verbatim and the badge quotes verbatim.
3. The abbreviation table is deliberately **not** reproduced in the checker. `Questionable`
   renders `Q` and `Injured Reserve` renders `IR` because `web/src/data/model.ts` says so;
   transcribing that into the verifier would make the check a copy of the code it checks, and
   a second place to forget. What is compared is what the artifact states in its own words.

Rows are joined to the artifact by display name, and a name the block publishes twice is now
skipped rather than guessed at — a wrong join would report a badge failure about a player the
row is not.

**Why no local gate caught it.** No fixture in this repository had ever carried a non-injury
roster code. The one reserve player, Jaylin Lane, is on IR and reports `injury_status: "IR"`,
so every badge on every fixture board had an injury designation behind it and the enumeration
was never exercised. This is the same finding as ADR-081's — *the fixture expressed the shape
and not the state* — on a different artifact. `Omarion Vance` is now `roster_status: "INA"`
with every injury field null, so `npm run e2e` and both CI `verify:board` runs meet the
in-season case before a production refresh does. On the pre-fix checker that fixture reproduces
the production failure exactly.

**Two things this deliberately does not change.**

- `FLAGGED_STATUSES` in `src/ffdraft/pipeline/current.py` names `RES`, `CUT` and `E14`, so an
  inactive player gets a badge and no `current_status_*` quality flag. Widening it changes a
  published artifact's `quality_flags`, which is a contract change and needs its own decision
  rather than riding a CI fix.
- The badge for a roster code shows the raw code — `INA`, like `RES` and `E14` before it — and
  its accessible text reads "Current status: INA". That is pre-existing and legible only to
  someone who knows the vocabulary. Worth fixing; not worth fixing silently inside a gate
  repair.

**Consequences.** The gate is strictly stronger than the one it replaces: it now fails a board
that omits a badge the artifact justifies, and one that reports a body part the artifact does
not. It cannot fail again because upstream published a status code that nobody had listed.

## ADR-083 — nflverse is the one critical source that retried nothing, and the season is what made that matter

**Date:** 2026-09-15 (first post-week-1 refresh failure)

**Status:** **Accepted and implemented.** No contract version changes; no artifact, schema,
feature or rendered value moves. One HTTP budget and the call sites that carry it do.

**Context.** The 2026-09-15 daily refresh — `daily-refresh` run 43, the first scheduled run
after week 1 completed — failed 24 seconds into the capture job:

```
ConnectionError: Failed to download
https://github.com/nflverse/nflverse-data/releases/download/players/players.parquet:
500 Server Error: Internal Server Error
```

`capture` failed, so `build` and `deploy` never ran, and the site stayed on the previous
day's board. That much is the job graph working as ADR-050 designed it. What is not
working as designed is the reason the gate fired: the same URL served its 3,386,429 bytes
correctly on the first attempt an hour later. Nothing was missing. The request was unlucky,
and one unlucky request is currently enough to cost a day's publish.

**Why it became likely now.** An nflverse-data release asset is replaced by
delete-then-upload, and how often that happens is a function of the calendar. Measured on
the afternoon of the failure:

| asset | last modified |
|---|---|
| `players/players.parquet` | 2026-09-15 13:05 UTC |
| `depth_charts/depth_charts_2026.parquet` | 2026-09-15 12:39 UTC |
| `rosters/roster_2026.parquet` | 2026-09-15 12:40 UTC |
| `combine/combine.parquet` | 2026-03-12 17:51 UTC |

The three files a current capture reads were each rewritten within the hour; the static one
had not moved since March. Week 1 finishing is what starts that churn, and the daily capture
at 11:2x UTC now runs inside it. So the user's instinct that this failure had something to
do with the season starting is right, though not in the place it looked: the season-state
resolution was correct on this run (`product_mode: in_season`, `completed_week: 1`,
`latest_snapshot_week: 1`), and the mode logic is not what broke. The season changed the
*rate of upstream writes*, and the capture path had no tolerance for any of them.

**The gap was specific, not general.** `docs/ARCHITECTURE.md` section 5 scopes an adapter
to "fetch, retry/timeout, raw schema normalization", and every other vendor honours the
retry half: `_mfl_get`, the Fantasy Football Calculator adapter and the FantasyPros adapter
each own a bounded, backing-off request loop that reads `SourceConfig.max_retries`.
nflverse was the exception, because it is reached through `nflreadpy` rather than through
`requests` directly, and `nflreadpy` downloads on a plain `requests.Session` with no retry
configured at all. The single source `config/source-registry.yaml` marks
`criticality: critical` was the only one where the first answer was the last answer.

**Decision.** `ffdraft.sources.nflverse_http` owns the transport policy and mounts it on the
session `nflreadpy` downloads through: **4 retries** after the first attempt, urllib3 backoff
of 0s / 2s / 4s / 8s, on **429, 500, 502, 503 and 504**. Every nflverse call in `ffdraft`
now asks for its loaders through `nflverse_loaders()` rather than importing `nflreadpy`, so
the budget is a property of the call site by construction rather than something the next
call site has to remember; a test asserts no module under `src/ffdraft` imports `nflreadpy`
directly.

**404 is deliberately not retried.** nflverse publishes per-season files, so asking for a
season that has not been released yet is a legitimate 404 that several loaders produce, and
a 404 on a file that used to exist is a source-contract change — exactly the thing
`AGENTS.md` section 5 wants loud and immediate. Retrying either trades a clear answer for a
slow one. Only the server-side statuses, which are transient by definition, are worth
waiting on.

**What this is not.** It is not a fallback and it is not a cache. No mirror is substituted,
no stale copy is served, and a download that still fails after the budget is spent still
fails the capture job and still stops the deploy. A refresh can only ever publish bytes a
first-try success would have published too; what changes is how many times the same URL is
asked before the day is written off. The budget is bounded at roughly 14 seconds per
download against a 30-minute job timeout.

**Two things this deliberately does not change.**

- **The capture job still has no nflverse cache.** The build job caches nflverse downloads
  per UTC day (`docs/OPERATIONS.md` section 4); the capture job downloads fresh every run.
  Extending that cache to capture would cut vendor calls, but at the cost of building the
  identity spine from an earlier-in-the-day roster, and section 4's justification was
  written for a build rather than for a capture. That is a freshness decision and deserves
  its own, not a ride on an availability fix.
- **`scripts/source_probe.py` keeps importing `nflreadpy` directly.** A Phase-0 probe exists
  to measure raw upstream behaviour; a probe that quietly retried would report an
  availability the production path does not have.

**Consequences.** A transient nflverse 5xx now costs seconds instead of a day's publish. A
persistent one still fails, with the retry count in the error. The retry budget is stated in
`config/source-registry.yaml` under the nflreadpy entry as well as in code, and
`tests/unit/test_nflverse_retry.py` fails if the two ever disagree.

**What this does not fix, and is the next thing to watch.** Run 43 failed in `capture`,
which meant `build` never ran — and 2026-09-15 would have been the **first** day the
rest-of-season board was built in production. `latest_snapshot_week` was empty on every
previous run, so the `Build the rest-of-season board` step had been skipped every day since
the season opened (run 42, 2026-09-14: skipped). ADR-079's two windows were doing their job;
the window has now closed and the step is live. It is covered by fixture tests and by
`test_ros_production.py`, but it has never run against the real store, so the next refresh
is its first production exercise rather than a repeat of a known-good one.

## ADR-084 — `auto` is not a synonym for the Tier Board, and the board the site opens was the one board nothing checked

**Date:** 2026-09-15 (the first in-season production build)

**Status:** **Accepted and implemented.** No contract version changes; no artifact, schema,
model or rendered value moves. Four verification scripts and the CI matrix they run under do.

**Context.** With ADR-083's retry in place the capture job succeeded, the rest-of-season board
built for the first time in production, and `daily-refresh` run 44 then failed its
`verify:board` gate with 82 failures on a board that was correct. The first one says all of it:

```
tier table: no column headed Rank, Exp VORP, Median VORP, P25–P75 VORP, Exp FP
  — saw ROS Rank | Player | Pos | ROS PosRk | Team | ROS Tier | ROS Exp VORP | ROS P25–P75
    | Rem FP | Rem G | Uncertainty | Δ vs preseason | Weeks since last game | Current status
```

The other 81 follow from it: `tierBoardRowsRendered: 0` and 25 "no mark for …" because the ROS
view draws no tier chart, and `badgesRendered: 0` with 57 "artifact reports … but no badge is
rendered" because the ROS table carries a `Current status` **column** where the draft board
carries a badge beside the name.

**Root cause, in one line: the verifier asked for no view and assumed it would get the Tier
Board.** `web/src/data/state.ts` defines `view` with a default of `auto`, and `resolveView`
resolves `auto` to `tiers` before kickoff and to `ros` after it — deliberately, so that one
shared link stays correct in both modes. `verify-real-build.mjs` navigated to `?tiers=…` with
no `view`, which meant "the Tier Board" for exactly as long as the season had not started. On
2026-09-15 it stopped meaning that, and every check in the file ran against the rest-of-season
board by accident.

**This is the fourth instance of one species in this file**, and the first three are already
recorded against this same script: ADR-052's two (a Trend cell asserted as an em dash because
the store was too young to have a slope; a name assertion that stripped `IR · Knee` because
that was the shape of the day's injury report), and ADR-082's (a badge checked against a list
of the roster codes an August feed publishes). The rule they all state is the same one:
**a verification check must assert the contract, not the day's data.** An omitted parameter is
a way of asserting the day's data without appearing to assert anything — and it is worse than
the other three, because while the two boards resolved to the same thing the check *passed*,
for the wrong reason.

**Why no local gate caught it.** `globalSetup` has built `web/dist-in-season` since Phase 12,
and `npm run e2e` exercises it through `inseason.spec.ts`. But `verify:board` — the script that
broke — ran in CI against exactly two builds, the root fixture and the matured-market one, and
both are draft-mode builds. The fixture that reproduces this failure was sitting on disk in
every CI run for weeks, and nothing pointed the gate at it. The ADR-082 finding was *the fixture
expressed the shape and not the state*; this one is one turn further out: **the fixture
expressed the state and no gate was aimed at it.**

**Decision, in three parts.**

1. **Every check that means the draft board says so.** `verify-real-build.mjs`,
   `verify-presets.mjs`, `verify-csv.mjs` and `verify-live.mjs` now name `view=tiers` where
   they previously relied on the default. `verify-presets.mjs` was failing all nine preset
   blocks in-season with "the tier board rendered no rows"; `verify-csv.mjs` and
   `verify-live.mjs` carried the same assumption and would have failed the next live smoke.

2. **What `auto` resolves to is now a check rather than an assumption.** The verifier reads
   whether the build published `ros_tiers.json`, opens a bare link, and asserts the board that
   comes back is the one that bundle implies — the ROS board when there is one, the draft board
   when there is not. That covers ADR-079's two windows too, where the season has started and
   no rest-of-season board exists.

3. **The ROS board is verified against its own bytes.** This is the larger gap the failure
   exposed, and fixing only (1) would have left it: from September onward the rest-of-season
   board is what a visitor sees, and it was the one published board no pre-deploy gate compared
   against the artifact it was built from. A green refresh could have shipped it wrong. The
   verifier now checks its rank, name, expected VORP, P25–P75, remaining points, remaining games,
   uncertainty and `Current status` against `ros_tiers.json`, row by row.

**Two ROS columns are deliberately not compared.** `Δ vs preseason` and `Weeks since last game`
render chosen sentences — "Played latest week", "No appearances". Restating that table in the
verifier would make the check a transcription of the code it checks and a second place to
forget it, which is the reason ADR-082 left the badge abbreviations in `web/src/data/model.ts`.
Unlike ADR-082's abbreviations, though, nothing else covers these two yet: `rankChangeLabel`
and `longAbsenceLabel` are exported from `web/src/data/ros.ts` with no unit test and the
weeks-since cell is inline in `RosTable`. That gap is recorded in `TASKS.md` rather than closed
here, because the fix is a component test and not a second copy of the label table.

**The gate is now aimed at every lifecycle state.** CI runs `verify:board` against five builds
rather than two: the root fixture, the matured-market build, the in-season build, and both
ADR-079 windows. All five pass, and the in-season one reproduces the production failure exactly
on the pre-fix script — 22 failures, opening with the same column line.

**Verified.** Three negative controls, because a check that only passes proves nothing: a
`ros_expected_vorp` moved by 11.0 and a `current_status` invented in the artifact are both
reported against the page (`ROS row 1 …: rendered 63.0, artifact 74.0`); an in-season bundle
served to a draft-mode build is reported as a default-view failure naming both boards; and the
pre-fix script on the in-season build reproduces the production failure. `npm run e2e`,
`npm run lint`, `npm run typecheck`, `npm run test -- --run` and `uv run pytest` all pass.

**Left open on purpose.** `verify-presets.mjs` treats any console error as noise, and a
pre-kickoff build legitimately 404s `ros_build_metadata.json` — the optional in-season bundle it
is correct not to publish — so that script reports noise failures against a correct draft build.
It is pre-existing, orthogonal to the view-resolution bug, and does not run in `ci.yml`; it
belongs in its own change rather than riding this one.

**Consequences.** The rendered-versus-artifact gate now covers both product modes and both
lifecycle windows, and it fails on the transition rather than through it. What made this bug
invisible — a check that agreed because two different things happened to be the same thing —
cannot recur in these four scripts, because none of them asks for a board without naming it.

## ADR-085 — The in-season product gets the design system the draft product already had

**Date:** 2026-09-15 (post-Release-2 presentation pass)

**Status:** accepted.

**Context.** The first live in-season week published on 2026-09-15 (ADR-083, ADR-084), and the
owner reviewed the deployed site rather than the test suite. Four defects, and the useful thing
about all four is that **every gate passed on every one of them**: `verify:board` compared the
rest-of-season table against its bytes and agreed, the Playwright suite was green, axe found
nothing, and the artifacts validated. They were defects of presentation, and a suite that
checks whether numbers are *right* cannot see whether a board is *there*.

| what the owner saw | what was actually built |
|---|---|
| "NO TIER CHART RENDERING" | the rest-of-season view published tiers, quantiles and a tier label and drew none of it — a legend and a facts strip sat where the board should be |
| "NO OPPORTUNITY CHART RENDERING" / "DATA IS TOO BLAND" | the Opportunity Board was a hand-rolled `<table>` with no chart, no position chips, no sort and no glyphs, beside a draft board that had all four |
| "why did this column get created?" | `Current status` had a column of its own on both in-season boards, reading `ACT` on essentially every row |
| "DRAFT MARKET IS USELESS WHEN WE ARE IN IN-SEASON MODE" | the player card led with an FFC draft ADP and an arbitrage score in week 1 |
| "too much text" | four paragraphs of disclosure and a three-sentence section note above the board, on the first screen |

**Decision — the rest-of-season board is the Tier Board, not a second chart.** `TierBoard` now
takes a neutral view model (`charts/boardModel.ts`): a rank, five quantiles, a position, some
badges, a label, and a `BoardAxis` carrying every string it prints. Both views map their own
records into it. One component, one stylesheet, one set of responsive rules, and the 2a/2b
breakpoint pair works on the in-season board because it is literally the same DOM.

The mapping is deliberately lossy. A `BoardMark` carries no field names, so the component
cannot tell a preseason VORP from a remaining one — which is the point. ADR-071 forbids the
two quantities meeting; a chart that knew which it was drawing would be one coercion away
from letting them.

**Decision — the Opportunity Board draws two tracks and never one.** A rest-of-season value in
points and a count of roster transactions over a window have no common unit, and `AGENTS.md`
already forbids a blended score. The chart holds to that literally: two tracks, each with its
own zero line, its own tick strip and its own heading, separated by a border rather than a
gap. The transaction track is diverging and symmetric about zero, bounded by the 85th
percentile of the non-zero counts on the rows shown — `movesBound`, the same rule and the same
reason as the Draft Rail's `railBound`, because one surfaced waiver pickup with 2,400 adds
would otherwise draw every other row as a hairline. A count past the bound keeps its bar at
the axis edge and takes a chevron; its real number is printed beside the track either way.

This is not a constraint worked around. The useful in-season question — *is the wire moving on
someone the model still rates?* — **is** a comparison of two separate readings, and averaging
them would destroy the only thing the picture is for.

**Decision — current status is a mark on the name, never a column.** The same treatment, in the
same place, that the draft board has carried since Phase 6. It renders only when the artifact's
code is noteworthy; `ACT`, `A01` and `DEV` render nothing, because "active" is the ordinary
case and the absence of a designation is not a report (ADR-043). The visible text is the
artifact's own code, verbatim. A short expansion table names the eight codes whose meaning is
unambiguous and anything else reads as itself — ADR-082's lesson runs in both directions, and a
renderer that guessed at an expansion would put a designation in front of a reader that the
artifact never made.

The board's own `current_status` is the source, not `player_status.json`. One board, one
account of a player, and the CSV export carries the identical string.

**Decision — the card belongs to the board, not to the calendar.** From an in-season board the
`Draft market` section is replaced by `In-season usage`: production to date, workload shares
and roster moves over the declared window, in two blocks separated for the same reason the
board's tracks are. The identity rail leads with the rest-of-season rank and carries the change
since preseason and the net adds where a market verdict and an arbitrage score used to be.

It keys off the **view**, not the mode. The draft board stays reachable all season (roadmap
12.1), and a reader who asked for it asked for its card too — a row on the Tier Board is a
draft-model row and its market comparison is the draft market, whatever month it is. Keying it
off the mode gave the draft board an in-season card in November, which `verify:board` caught on
the in-season build. It also makes ADR-079's two lifecycle windows correct with no second
condition.

**Decision — state the disclosure, do not spend the fold on it.** ADR-076 requires the
in-season board to say that the model uses no injury or practice-report information, and to
publish the measured ordering weakness. That sentence is now the always-visible summary of a
`details`; the ordering weakness, the tier-boundary statement and the flag's definition open
from it. Nothing is removed and nothing is hidden from the accessibility tree — the axe scan
runs against the board both closed and open, because a contract nobody can reach is not met.
`Data` carries all of it again in full, which is where methodology lives (ADR-058).

**What did not change.** No model, artifact, schema, feature, simulation, tier, rank, count or
CSV column. `verify:board` runs against all five builds and reports zero disagreements, which
is the check that fails if one had.

**Consequences.**

- `TierBoard`'s props changed, so any future board wanting the 2a/2b treatment implements an
  adapter rather than a chart. That is the intended cost.
- `state.board` and `state.tiers` now govern whichever board is on screen. Only one is ever
  rendered, so the URL surface stays the size it was.
- The verifier's rest-of-season status check is a **contract** — the badge exists exactly when
  the code is noteworthy, and its text is that code — rather than a cell comparison against a
  list of codes. Both directions have a negative control.
- Four axe scans and a roving-focus check were added for surfaces that had never been scanned:
  neither in-season board nor the in-season card had ever been through one, because the ROS
  board did not exist and the opportunity board was a bare table.

## ADR-086 — A number with no scale is not a reading, and the card's own artifact can give it one

**Date:** 2026-09-15 (the card-meters pass, immediately after ADR-085)

**Status:** accepted.

**Context.** ADR-085 assembled the in-season player card and every number in it is correct.
The owner then looked at the same card and asked a question no gate can:

> `ROS Uncertainty` just shows a number, e.g. `82.8`. A viewer has no idea what that means. Is
> that really uncertain? A little uncertain? Are we confident?

He is right, and the example generalises to both in-season sections. `82.1` is the artifact's
own `ros_uncertainty`; `verify:board` compares it against the published bytes and agrees; axe
has nothing to say about it; the artifact validates. It is also, on its own, unreadable — and
so were `Change in intrinsic view +185`, `Points per game 11.9`, `Snap share 91%` and
`Remaining games 12.5`. Two sections of correct digits with a scale on none of them.

This is one turn past ADR-085's finding. That ADR recorded that a suite which checks whether
numbers are *right* cannot see whether a board is *there*. This one records the step after:
a board can be there, and every number on it can be right, and a reader can still not be able
to read it.

**Decision — three micro-charts, and not one score.** `charts/CardMeters.tsx` adds `RankShift`,
`PaceRail` and `CohortStrip` to the card. Each places a published value; none invents one.

| | what it draws | the rule that makes it honest |
|---|---|---|
| `RankShift` | the preseason and rest-of-season ranks as two anchors on the board's own rank axis | two shapes, two model names, the artifact's own `fair_rank_change` — never one rank that moved |
| `PaceRail` | points per appearance scored, against points per appearance the model projects | one unit on both bars, which is the only reason they may share an axis |
| `CohortStrip` | where a value sits among the same position's rows on the same board | the denominator printed on every reading |

**Decision — a cohort reading is a description of the artifact, not a new quantity.**
`AGENTS.md` section 11 requires every value shown in the UI to originate from a versioned
public artifact contract. A rank among the published rows of one artifact is arithmetic *over*
those rows rather than a quantity beside them, which is what licenses it. `data/cohort.ts`
(`cohort_context_v1`) holds the statistics and `data/ros.ts` assembles them, so the card stays
a renderer and the population cannot quietly become the reader's current filter — a rank that
moved when someone changed the position control would be a rank about the control.

Four sub-rules, each of which is a thing that would otherwise go quietly wrong:

1. **The denominator is always carried.** `docs/UX_SPEC.md` section 7.1A already requires this
   of a bar. A rank is worse than a bar without one, because it looks exact.
2. **A rank, never a percentile.** "Ninth of ninety-six" is a fact about a finite list;
   "ninety-first percentile" implies a distribution a board of published rows is not, and would
   need a sample-size caveat this product would then have to keep repeating.
3. **Ties share the better rank**, so two identical values cannot be ordered by an accident of
   the sort.
4. **A cohort too small to be one says nothing**, rather than "1st of 2"; the quartile band is
   withheld separately and later, at eight rows, because a quartile over four numbers is two
   values pretending to be a distribution.

**Decision — the pace comparison is legitimate and the blend next door is not.** `ros_label_v1`
decomposes the rest-of-season target into exactly three parts: remaining games, remaining points
**per appearance**, and their product. So points per appearance is a quantity the model is built
on, and `points_per_game_to_date` on the same record is the identical quantity measured before
the cutoff. Two numbers, one unit, one either side of the cutoff — which is precisely the
condition the Opportunity Board fails and why that board draws two tracks and no blend
(`AGENTS.md` section 10, ADR-085). The card states what it divided: *remaining points divided by
remaining games*, never "expected points per game", because the ratio of two published
expectations is not the expectation of the ratio and the artifact publishes no per-appearance
estimate.

**What this deliberately does not build: a single "luck" or "hot" score.** The owner asked
whether there could be a lucky meter. There could be a *number* — and it would be manufactured.
The honest version of that question is answered by putting the readings side by side and letting
the reader make the call: the rate against the model's rate, the production against the
position, and the workload that produced it. Averaging a rank move, a pace gap and an add count
into one figure would be the blended score `AGENTS.md` forbids, over three quantities with no
shared unit, and it would be the most confident-looking number on the page.

**The genuine luck metric exists, in the feature table and not in the artifact.**
`points_over_expected_per_game_to_date` — "points per game minus expected points per game;
separates a player who is scoring on volume from one who is scoring on conversion" — is already
computed in `ros_core_v1` (`docs/ROS_FEATURE_DICTIONARY.md`). Publishing it is **not** a
frontend change and not a one-line one:

- it is a data-contract change (`schemas/ros_tiers.schema.json`, `docs/DATA_CONTRACTS.md`, the
  validator, the CSV, the TypeScript contract, the golden artifacts) under `AGENTS.md` §18;
- and it carries a licensing question, which is why it is an ADR and not a task.
  ffopportunity's expected-points data is **CC-BY-SA 4.0** (`docs/SECURITY_LICENSE.md` §8).
  Using it as a model input and publishing a prediction is one thing; publishing a derived
  per-player expected-points figure on a public JSON artifact is a good deal closer to
  redistributing the licensed data, and the share-alike obligation would then bind what this
  site publishes — the same question backlog item 8 records against FTN and has never resolved.

Recorded as the next decision to take, deliberately not taken here.

**Decision — `movesBound` moves to the data layer.** The card's roster-moves strip was scaled to
`max(adds, drops)` for that one player, on the reasoning that a card has no population to scale
against. It has one: the board the reader just came from. The old scale made every strip the
same picture — whoever had more adds than drops filled the right half exactly, whether that was
four transactions or four hundred thousand — so the shape carried no magnitude at all. The rule
now lives in `data/ros.ts` with one definition and two callers, each stating in its own caption
which population it bounded against.

**Decision — the tiles stay, and the duplication is the point.** Every value a meter places also
keeps a readout tile. The tile grid is the *record* and the meters are the *reading*: a board
whose position cohort is too small loses the reading and must never lose the number.

**The fixture had to carry the states, again.** This is the fifth instance of one species in
this repository (ADR-081, ADR-082, ADR-084, ADR-085): a fixture that expresses the *shape* of a
field and not its *states* leaves the states nothing is aimed at. `snap_share_last3` was `0.72`
on every row, so every cohort reading over it could only ever say "1st of 6"; every row carried
a `preseason_fair_rank`, so the rookie who was never on the preseason board — the case a
rank-move rail most needs to get right — was unexercised. The fixture now carries a breakout
with a null preseason rank scoring at twice the rate the model projects, a player the model
expects to improve, varied usage shares, and a row whose shares the feed never published.

**What did not change.** No model, artifact, schema, feature, simulation, tier, rank, count,
CSV column or Python file. `verify:board` runs against all five builds and reports zero
disagreements, which is the check that fails if one had.

**Consequences.**

- `PlayerDetailData` gains `rosCohort`, assembled in `App` from the published block. A future
  surface wanting the same readings builds the same context rather than re-deriving a rank.
- `movesBound` is imported from `data/ros` by `charts/OpportunityBoard`. A third caller adds no
  third definition.
- The card is longer. It scrolls on the desktop variant and the sheet's tab bar was already the
  answer to that on a phone; the meters stack at the sheet breakpoint, and the 320px reflow
  check now opens a card rather than only a page.
- `cohort_context_v1` is a versioned rule. Changing what a reading means — the population, the
  ranking convention, the band threshold — bumps it.

---

## ADR-087 — The player card gets a portrait, and the site's one third-party request

**Date:** 2026-09-16

**Status:** accepted.

**Context.** The owner asked for ESPN headshots on the player card, rendered as layered
overlays that blend into the HUD, and supplied both an example address and a mock-up:

> all players images are public and freely accessible; confirmed via ESPN terms. We just need
> to attribute ESPN on our 'data' tab in the Source section.
> `https://a.espncdn.com/i/headshots/nfl/players/full/4429795.png` (gibbs)

He expected the hard part to be the identity mapping, and suggested an ad-hoc scrape: the ESPN
public API, the `espn-api` package, or one of the community gists that document ESPN's athlete
endpoints.

**The mapping already existed, and it is this project's own primary identity bridge.**
`4429795` is Jahmyr Gibbs' `espn_id`, and `espn_id` is the column ADR-019 named
`espn_id_via_nflverse_rosters` — the *primary* market bridge, read off the nflverse roster,
cross-checked against the `ff_playerids` mirror with any disagreeing row rejected whole, and
already carried on every `CanonicalPlayer` in `ffdraft.identity.registry`. Verified against the
2026 roster: `gsis:00-0039139` → `espn_id 4429795`, which is the number in the owner's URL.
Coverage on the 2026 roster is **793/925 core players (85.7%)**, and **494/499 of the active
ones (99.0%)** — the players it misses are cut and practice-squad rows that no fantasy board
publishes.

So no scrape was written, no ESPN endpoint was called, and no name match was introduced.
That last point is the load-bearing one: `AGENTS.md` section 6 forbids a production join that
depends on a normalized name, and a portrait under the wrong player's name is exactly the
failure that rule exists to prevent. The crosswalk this ships is one the build already
computed and already fails closed on.

**Decision 1 — the crosswalk is a published artifact, not a vendored file.**
`player_headshots.json` (`player_headshot_record` 1.0), one row per canonical player, scoped
to the players the tier board names — the same population and the same reasoning as
`player_status` (ADR-043): a row nobody can open is payload the browser downloads for nothing.
It carries `player_id`, `provider`, `provider_player_id` and the resolved `image_url`.

A hand-maintained JSON blob under `web/public/` would have been smaller and would have been a
second source of truth that goes stale the first time a player changes teams. A crosswalk that
is regenerated by every build cannot.

**Decision 2 — the address is published, not assembled in the browser.** `image_url` is
redundant with `provider_player_id`, and the redundancy is the point: it makes *the one host
this page may reach* a property the build validates rather than a string in a JavaScript
bundle. Three independent checks read it — the record schema's own `pattern`, the validator's
`artifact.headshot_foreign_host`, and `artifact.headshot_url_disagrees_with_id`, which is the
one that catches a row carrying one player's id beside another player's picture.

**Decision 3 — hotlinked, not copied.** The owner's permission is that the images are public
and freely accessible with attribution. Copying several hundred ESPN photographs into a public
repository is *redistribution*, which is a materially stronger claim than the one he checked,
and `docs/SECURITY_LICENSE.md` section 8 draws that distinction for every other source in the
project. So the browser fetches them from ESPN and this repository stores none.

**What that costs, stated plainly.** Until today this site made **no cross-origin request at
all**. That was not an accident: ADR-059 and `docs/ARCHITECTURE.md` section 3.2 vendored the
two typefaces rather than linking them *specifically* so that no visitor's browser would
announce itself to a third party, and `board.spec.ts` turned it into a check. A reader who
opens a card now tells ESPN their IP address and which athlete id they looked at. That is a
real change to a documented property of the deployment and it is the reason this is an ADR
rather than a frontend commit.

Four things bound it, and each is enforced rather than intended:

| bound | enforced by |
|---|---|
| one host, and no other | the schema pattern, the validator, and the e2e guard's single allowance |
| never on first paint — only when a card is opened | `board.spec.ts` counts portrait requests before and after opening one |
| `referrerpolicy="no-referrer"` — an IP and a path, not a page | asserted in `playercard-portrait.test.tsx` |
| never on a board row | a portrait on 300 rows would be 300 requests for decoration |

The alternative that keeps the old property intact is vendoring, and Decision 3 rejects it on
rights. If that trade is ever reconsidered, reconsider it as a rights question, not a
performance one.

**Decision 4 — it is decoration, and it says nothing.** `alt=""`, the monogram and the veil
are `aria-hidden`, and nothing about the portrait is sortable, exportable or presented as a
fact about the player. The name, position, team, tier and status are all text within a few
pixels of the frame, so an image announcing "photo of X" would read the heading twice. This is
one step weaker than `player_status`'s "annotation only" (ADR-043): a status is at least a
measurement of something, and a picture is not.

**Decision 5 — the monogram is always in the DOM, behind the image.** A player the crosswalk
cannot reach, a blocked request, a slow network and a provider 404 then all look the same and
all reserve the same space. There is no empty frame, no broken-image glyph and no layout shift
when the picture arrives — and no opacity transition either, because the stylesheet has none
and this does not add one.

**Decision 6 — no test in this repository fetches a real portrait.** The specs route the host
to a local pixel; `verify-real-build`, `verify:board`'s engine, **blocks** it outright. A gate
that stands between a build and the deployed site may not go red because somebody else's image
server was slow. `capture-screens` is the one exception and serves a drawn silhouette, because
a design review of the card's layered treatment against a monogram would be a review of the
fallback.

**Consequences.**

- `docs/ARCHITECTURE.md` section 3.2 now has an exception, and it is named, single and
  checked. "No third party in the critical render path" is unchanged and still true: the
  portrait is not in any render path a page load takes.
- `schemas/artifact_envelope.schema.json` gains `player_headshots`; `build_metadata` gains a
  `player_headshots` provenance block naming the provider, the host and the coverage the build
  achieved. No existing record schema moved and no published number changed.
- Its absence is **not** a degradation and is not listed as one. A build without the artifact
  renders every board and every card, minus one picture.
- There is deliberately no coverage floor. A gate that could stop a deploy over a missing
  picture would be able to take the whole board down for a cosmetic reason.
- **Adding a second provider is a rights decision, not a config change.** `provider` is an
  enum of one in the schema for that reason.
- The non-commercial boundary in `docs/SECURITY_LICENSE.md` section 10 is untouched: ESPN's
  images are displayed, not redistributed, and no ESPN ranking, projection or ADP enters this
  product at any point. ESPN remains `disabled` as a *data* source in
  `config/source-registry.yaml`, which is a separate question and stays answered the same way.

---

## ADR-088 — Pick of the Week: a gate, an ordering, and the rostered share that does not exist

**Date:** 2026-09-18

**Status:** accepted.

**Context.** The owner asked for a new in-season tab showing the number-one waiver target at
each of QB, RB, WR and TE, as a "player highlight" card rather than a board row, cycleable
through up to five locked sets of four. He supplied two mock-ups — phone and desktop — and one
piece of product reasoning that turned out to be the whole design problem:

> Ideally we use Rost% because we don't want to say someone like Kyren Williams is a PotW (they
> are 99% rostered). Should be a clear cut-off for Rost%. If we can't get rost% data try to
> explore how we could, and if that fails, explore the next best route for inferring that
> (e.g., add/drop volume + add/drop momentum).

### 1. A rostered percentage is not obtainable, and the four routes are closed for four reasons

Checked before any code was written, because the answer decides the design:

| route | what it publishes | why it is closed |
|---|---|---|
| **Sleeper** | nothing | no ownership field exists anywhere in the documented API. The recorded schema of `/players/nfl` has none, and both trending endpoints return a **bare list of `{player_id, count}`** with no envelope and no metadata at all (`src/ffdraft/behavior/capture.py`) |
| **FantasyPros** | `player_owned_avg`, `player_owned_espn`, `player_owned_yahoo` | closed **twice over**. It is `benchmark_only` under ADR-014 as amended: internal comparison allowed, redistribution forbidden, so an ownership figure may not reach a public artifact *whatever key we hold*. And the provisioned key is free-tier — 40 distinct players across four positions, `public_api_limited: true` (ADR-080) |
| **ESPN** | `percentOwned` on its fantasy API | `disabled` in `config/source-registry.yaml`. Enabling it is a source decision needing a probe, a terms review and an ADR of its own under `AGENTS.md` section 5 — not something a frontend change may do on the way past |
| **sampling public leagues** | a share, by counting | a scrape, at a request volume the cadence rule in `AGENTS.md` section 5 forbids, against a source whose licence is non-commercial-use-only |

This is recorded rather than worked around. The owner's example is the right test of any
substitute and it is answered in the next section.

### 2. The add count *is* availability evidence, in the one direction that matters

The owner's named fallback is what this implements, and the reason it works is stronger than a
fallback usually is:

> A roster that added a player did not have him.

So an add count is a **lower bound on rosters that did not hold him**, measured in
transactions. A player rostered in 99% of leagues can therefore not post a large one, because
at most 1% of leagues are in a position to add him at all — and those only after somebody drops
him first. **Kyren Williams is excluded by construction, not by a threshold somebody tuned.**

What an add count cannot do is recover the *level*. "38% rostered" is not derivable from it in
any direction, so no surface in this feature prints a percentage of leagues, implies one, or
leaves room to infer one. It prints the count, its window, and the population it is compared
with. `Data` says the same thing in the reader's own words, and two tests — one component, one
over the deployed bytes in `verify-real-build.mjs` — fail on any sentence that reads as a share.

### 3. Decision — behaviour gates, the intrinsic model orders. Never a score.

`potw_selection_v1`. The rule that makes this legal under `AGENTS.md` section 10 is the
Opportunity Board's own rule, applied one level up — to a *selection* rather than to a row:

> Behaviour may decide whether a player is surfaced. It may never change his projection, his
> remaining VORP, his fair rank, or his tier.

**Six gates**, all booleans over published fields:

1. acquisition evidence exists — `behavior_available`, and `add_count` is a number;
2. the volume clears the **position's own** bar: the median of that position's non-zero add
   counts on the published board;
3. `net_add_count > 0` — the one subtraction the opportunity schema sanctions, because both
   sides are the same unit over the same window from the same feed at the same moment;
4. not `long_absence` — the model's ordering inside that cohort is measurably near-random
   (Spearman 0.311 against 0.797, ADR-076), so a confident number-one pick there would
   contradict the published limitations;
5. no severe roster code (`RES`, `INA`, `PUP`, `NFI`, `SUS`, `CUT`, `RET`);
6. `ros_expected_vorp > 0`.

**Then one ordering:** `ros_expected_vorp` descending, tie-broken on `ros_fair_rank` then
`player_id`. The add count decides membership and has no say from there.

**Gate 6 is not a threshold somebody chose.** The in-season replacement rule is
`rostered_depth` (ADR-071), which defines replacement as *the best unrostered player* — so a
remaining VORP at or below zero is the model stating, in its own units, that the player is no
better than what is already on the wire. "Add him" and "he is not worth more than the waiver
wire" cannot both be true. The strictness is the point: when nothing clears it, the view says
nobody did.

**Why the bar is a population median rather than a constant.** Sleeper's feed is a top-100 list
whose absolute counts scale with how many leagues exist that season; a hard-coded 500 would mean
something different next August. It is taken **per position** because "the most-added QB" and
"the most-added TE" are different markets with different volumes, and one cross-position bar
would be a bar on running backs and receivers only. Below three non-zero counts there is no
distribution to take a median of, so the bar falls back to "the feed saw him at all" and the
card says which case it is in — the same discipline `cohortStat` uses when it withholds a
reading rather than printing `1st of 2`.

**A set is a depth, not a tier.** Set *k* is the *k*-th ranked eligible player at each position,
capped at five. The players in one set have nothing to do with each other beyond sharing that
depth, and where a position's pool runs out the view names the position and says which of three
things happened rather than rendering an empty frame.

**Picks change daily, by construction.** The add counts are a 24-hour window and the
rest-of-season values are rebuilt every refresh, so the board is deterministic for a build and
different between builds. That is the behaviour the owner asked for rather than a caveat.

### 4. What is deliberately not built

- **No blended score, at any point.** An add count is transactions and a remaining VORP is
  points; any weighting of the two is a coefficient nobody measured wearing the authority of a
  ranking. `AGENTS.md` section 10, ADR-085 and the Opportunity Board all say so already.
  `web/tests/potw.test.ts` asserts it *behaviourally* rather than by inspection: hold the adds
  equal and the winner follows the VORP; multiply one candidate's adds two-hundred-fold and the
  winner does not move. A blend of any weight fails the second.
- **No published `potw.json`.** The selection computes no player value — every number on a card
  is copied from `inseason_opportunity.json` or `ros_tiers.json` — so it is arithmetic over
  published rows in exactly the sense ADR-086 licensed for the card's cohort readings, and it
  lives in `web/src/data/potw.ts` beside them. A new artifact would be a data-contract change
  under `AGENTS.md` section 18 that bought nothing the reader can see.
- **No preseason-rank gate.** `preseason_fair_rank` is the closest published answer to "was he
  drafted", and it was considered as a second availability clause and rejected: a star who was
  mass-dropped during an absence and is being re-added *is* a waiver target, and that clause
  would have excluded exactly him. It appears on the card as **context** — "the preseason board
  never ranked him", "up N places since preseason rank M" — and never as a gate.
- **No CSV export.** The four rows are a selection from the Opportunity Board, which exports in
  full; a second export of the same bytes under a different name is a second thing to keep
  right.

### 5. The portrait rule, extended once and bounded

ADR-087 ended with "no portrait on any board row (300 rows would be 300 third-party requests
for decoration)". That rule stands and is the reason this needs saying: **Pick of the Week is
not a board.** It is at most four cards, on a tab a reader chose to open, and the picture is
the format the owner asked for rather than decoration added to a table.

The bound is structural: only the visible set's portraits are in the DOM, so cycling sets
*replaces* four requests rather than accumulating twenty, and `PlayerPortrait` is reused
unchanged, so the published address, the `no-referrer` policy, the monogram fallback and the
one-host allowance all come along. `inseason.spec.ts` counts the requests and asserts the image
count never exceeds the card count; `docs/ARCHITECTURE.md` section 3.2 records the widened
boundary.

### 6. The mock-up was read as a claim to check, not a string to copy

Three of its readouts are not in this build, and each absence is section 1 or a missing
artifact rather than a shortcut:

| mock-up | replaced by |
|---|---|
| `38% ROSTERED` | `Adds (24h)`, with the bar it cleared and the population that set it |
| `▲ +26% LAST 3 GAMES` | `Net roster moves` over the same single window, labelled as a direction and not a trend |
| `MATCHUP vs IND (18th vs QB)` | `ROS expected VORP` with its position-cohort reading — which is *why* he is the pick |
| `ADD MOMENTUM` sparkline | the diverging adds/drops strip, on the board's own `movesBound` |

The sparkline is the one that is a *data* gap rather than a rights gap: the retained store holds
a daily behaviour snapshot per day since the season opened, and nothing publishes a series over
them. A `behavior_trend_series.json` mirroring `market_trend_series.json` would make a genuine
momentum reading possible and is recorded in the post-V1 backlog rather than built here — it is
a data-contract change, and this pass publishes no new artifact on purpose.

**Consequences.**

- One new tab, one new URL parameter (`set`), one new module, one new view. No schema moved, no
  artifact changed, no Python file changed, and no model, feature, projection, rank, tier, VORP,
  ADP or CSV column moved.
- `verify-real-build.mjs` gains a Pick-of-the-Week block: every rendered number against the
  artifact's own, plus the four properties the claim itself requires. It does **not** recompute
  the floor or the ordering — restating a rule in its own checker gives a build two
  implementations that can disagree, which Phase 9B already paid for once.
- `.section-head h2` became shrinkable. It was `flex: none`, which held while every section
  title fitted at 320px and produced 3px of silent horizontal scroll on the first one that did
  not. Shrinking engages only on a line that overflows, so no existing heading moves.

---

## ADR-089 — The retained behaviour window is published, and a direction may be stated from two observations

**Status.** Accepted, 2026-09-19. Rule `behavior_trend_v1`. Supersedes nothing; extends
ADR-088's Pick of the Week and closes `SESSION_STATE.md` backlog item 0b.

**Context.** The append-only store has held a daily Sleeper add/drop snapshot under
`behavior/` since the season opened — nine days of observations by the time this was written,
appended by every successful `daily-refresh` since 2026-09-10. Exactly one thing read them:

```
src/ffdraft/pipeline/ros.py     read_behavior_capture(...)
src/ffdraft/behavior/capture.py resolved = key or behavior_store.latest_key(source_id, season)
```

`latest_key` returns the newest directory, so the whole retained history reached the published
board as **one 24-hour number per player**. ADR-088 recorded the consequence in the product's
own words: Pick of the Week can say "net +1,120 over 24 hours" and cannot say "rising for four
days", and the mockup's `ADD MOMENTUM` sparkline was listed as the one element of that design
that was a *data* gap rather than a rights gap.

Nothing was blocking it. The market side had already built the same machinery twice —
`ffdraft/market/history.py` reads a trailing window, `phase5_trend_v1` estimates a slope over
it, `market_trend_series.json` publishes the points and `MarketTrend.tsx` draws them. Behaviour
had none of the four.

**Decision 1 — read the window, and change nothing the board publishes.** A new module,
`ffdraft/behavior/history.py`, reads every retained capture inside the trend window, projects
each onto canonical ids nflverse-first (ADR-011, once per snapshot rather than once), and hands
the result to a frozen statistic. The Opportunity Board's `add_count`, `drop_count`,
`net_add_count`, `add_rank` and `drop_rank` still come from `resolve_behavior_signals` reading
the newest capture and are untouched. `test_behavior_history.py` asserts that a store with a
week behind it and a store holding only today's snapshot resolve **byte-identical** behaviour
signals, and that the two histories genuinely differ — so the invariance is not vacuous.

**Decision 2 — `behavior_trend_v1` states a direction from two observations, and
`phase5_trend_v1` is deliberately not reused.** The market rule refuses to estimate a slope
below three observation days spanning three days. That is right for a draft price: an ADP moves
slowly, a two-point line through one is mostly noise, and a reader comparing Tuesday's board
with Friday's needs the same window on both. An add count is the opposite kind of quantity — a
count of transactions inside a declared 24-hour window, moving in hours — and a waiver edge is
gone by the time a three-day bar admits it. So:

```
add_trend = OLS slope of add_count on days elapsed, over the retained window,
            using every observation that exists
```

with two observations enough. At two points that reduces exactly to the difference over the
elapsed days, which is what makes `min_observations = 2` a continuous extension of one
statistic rather than a second rule bolted beside it. One observation carries no direction,
which is arithmetic rather than policy: a line needs two.

**What keeps that honest is the label, not suppression.** A two-point slope is a real
measurement of a short window and a bad estimate of a long one, so `span_days` and
`observations` are **required** fields and no surface may print a direction without the span it
was measured over. The artifact validator fails a record carrying a trend with fewer than two
points, or a span that disagrees with its own points; `verify-real-build.mjs` fails a rendered
`/day` figure with no span text beside it; and the component test asserts the same from the
page's side.

**Decision 3 — the sign is not negated, and must not be "fixed" to match the market module.**
`phase5_trend_v1` negates its slope because a *falling* ADP means a player is getting more
expensive. There is no such inversion here: a bigger add count is straightforwardly more
interest, so positive means rising.

**Decision 4 — an absence is not a zero.** Sleeper's trending endpoints return the 100
most-added players and nothing else, so a player outside that list on a given day has a count
somewhere in `[0, the smallest count that did appear]` — unknown, not zero. A snapshot that did
not carry the player therefore produces **no point**, the record publishes
`snapshots_in_window` beside `observations` so the difference is visible, and the strip draws a
gap mark rather than a floor-height bar. Filling those days with zero would manufacture a
collapse in interest out of a player leaving a leaderboard.

There is one place a zero *is* correct and the code takes the distinction seriously: a player
can be in the top 100 adds and outside the top 100 drops, and the feed did report on him that
day. The union is therefore taken per *capture* rather than per feed.

**Decision 5 — one record per player, not per preset.** An add count is the same set of
transactions however points are scored. `inseason_opportunity` already deduplicates its role
columns across presets for this reason; keying the series by league and scoring would publish
nine identical copies of every history.

**What is published.** `behavior_trend_series.json`, record schema `behavior_trend_series` 1.0,
keyed `(build_id, player_id)`, restricted to players the Opportunity Board publishes. No CSV —
the record is a series, a row per point would be a different artifact from the one a reader
asked to export, and the Opportunity Board's CSV already carries the day's counts. The
in-season metadata gains `behavior.history`, describing the window the series was cut from.

**Degradation, at three levels rather than one.** The behaviour feed is optional by
construction (ADR-079); a history over it is optional again; and a series for a given player is
optional a third time. An unreadable store, an empty window or a registry that cannot be built
each produce a warning and no artifact, and both in-season boards publish exactly as they
would have. On the page, the three absences are **three sentences** — the build published no
history, the feed has not carried this player, or he has one observation and therefore no
direction yet — because a reader can act on the difference.

**What this does not change.** No model, feature, projection, rank, tier, VORP, ADP, arbitrage
score or existing schema. No Release 1 or Phase 10 record moved. `AGENTS.md` section 10's ban
on blending an add count with a VORP is untouched and the new surface is inside it: today's
counts and the window behind them sit side by side, in the same unit as each other and in no
unit shared with anything intrinsic, and there is no combined score anywhere. ADR-088's rule
that no surface in this feature may print, imply or leave room to infer a share of leagues
binds the history exactly as it binds the day — a count of transactions has no denominator in
leagues however many days of it are drawn — and both a component test and the pre-deploy gate
assert it on the rendered bytes.

**Five things a future session should not re-derive.**

1. **The store was always holding this.** Nothing was blocked, no source was added and no
   rights question was reached. The only thing missing was a reader that asked for more than
   `latest_key`, and the market module had shown what that looks like since Phase 5.
2. **A two-point slope is a feature, not a tolerance.** If a future session is tempted to raise
   `min_observations` to match the market rule, the thing to change is not the bound: it is to
   ask whether the *span* is still being printed, because that is what the bound would be
   standing in for.
3. **`snapshots_in_window` is what makes a gap legible.** Without it a short series and a
   sparse one look identical, and the difference between "the season is three days old" and "he
   was outside the top 100 for four of seven days" is the whole reading.
4. **`--dist` alone cannot negative-control `verify:board`.** The gate compares the rendered
   page with the bytes that page was served, so corrupting an artifact inside the dist corrupts
   both sides and the check correctly agrees. Controls must corrupt the *checker's* copy:
   `--dist <clean> --data <corrupted>`. Five controls were run that way and all five fire — a
   moved slope, a dropped point, a nulled direction, an invented gap and a deleted series.
5. **An in-season artifact must be added to `_IN_SEASON_ARTIFACTS`, and the fixture cannot
   tell you when you forget.** Added after the fact, because this shipped wrong. See the
   correction below.
6. **The fixture carries six states and none of them is "the normal one."** A full rising
   window, a two-point one, a single observation, a gap, a falling count and a board player with
   no series at all. Six instances of the fixture species are already recorded in
   `SESSION_STATE.md` (ADR-081, 082, 084, 085, 086, 088); this was built against that list
   rather than after joining it. The frontend fixture adds a seventh state a single bundle
   cannot hold — a window that is genuinely only two snapshots deep, which is what the site
   looks like the week a season opens.

### Correction, 2026-09-19 — the bundle boundary (daily-refresh run 54)

The first production refresh on this code **failed at `validate-artifacts`**, on a build whose
numbers were all correct:

```
[critical] build_metadata.build_id_mismatch (artifacts.build_metadata):
  behavior_trend_series carries a different build_id from build_metadata
  observed: 2026w01-intrinsic-ros-v1-20260919T112638Z
  expected: 2026-intrinsic-cb-hurdle-v1-20260919T112419Z
```

**The check was right and the membership list was wrong.** `daily-refresh` runs two builds into
one directory — `build-current` stamps the draft bundle, `build-ros` stamps the in-season one
minutes later — and `_IN_SEASON_ARTIFACTS` in `ffdraft/artifacts/validate.py` is the single
place that says which artifact belongs to which. A build id is compared *inside* a bundle and
never across one. `behavior_trend_series` is written by `run_ros_build` and was not added to
that set, so `_build_metadata_checks` read it as a draft artifact and compared its ROS build id
against the draft bundle's.

**The omission cost two things, and the loud one hid the quiet one.** The draft check failed on
it; and `_ros_metadata_checks` — which filters on the same set — silently skipped it, so the
build-id and `through_week` agreement it *should* have been getting was never asserted at all.
One membership list, two directions, one line.

**Why every local gate passed.** The fixture build produces every artifact in one pass under
**one** build id, so a draft artifact and an in-season artifact trivially agree there and an
artifact filed in the wrong bundle is invisible — its id matches whichever metadata it is
compared against. Tenth instance of the species, and the first aimed at the *bundle boundary*
rather than at a rendering.

**What was added, and the trap inside it.** `tests/contract/test_two_bundle_validation.py`
builds the two-bundle shape by re-stamping the in-season half with its own build id, and
asserts three things: the production shape validates; breaking an in-season artifact's id
raises `ros_build_metadata.build_id_mismatch` and *not* the draft one; and a draft artifact
stamped with the ROS id still fails, so the fix can never become "stop comparing build ids".

The first version of that file built its fixture by iterating `_IN_SEASON_ARTIFACTS` — **the
set under test**. Reverting the fix therefore also stopped the fixture re-stamping the missing
artifact, no mismatch occurred, and the test written to reproduce the production failure passed
on the broken code. It now derives the list from `pipeline/ros.py` instead, and a fifth test
compares the two directly, so a *future* in-season artifact fails on a unit test rather than
three minutes into a refresh. **A fixture derived from the thing it is testing asserts its own
assumptions** — that is the durable lesson, not the one-line fix.

**Production was never at risk.** The job graph did what ADR-050 built it to do: `validate`
failed, every step after it skipped including the Pages upload, `deploy` was **skipped**, and
the previously deployed site stayed live and unchanged. The capture job had already committed,
so the day's behaviour snapshot is in the store and the history is not short a day.


---

## ADR-090 — A snapshot is a run, not a day, and the momentum strip draws every one of them

**Status:** accepted, 2026-09-19
**Supersedes:** nothing. **Amends:** ADR-089's rendering, not its rule.

### What happened

The refresh immediately after ADR-089's bundle fix cleared `validate-artifacts` and stopped one
step later, at `verify:board`:

```
Bryce Young: momentum strip drew 12 bar(s), artifact publishes 14 observation(s)
Jacory Croskey-Merritt: momentum strip drew 12 bar(s), artifact publishes 15 observation(s)
Caleb Douglas: momentum strip drew 12 bar(s), artifact publishes 15 observation(s)
Dalton Kincaid: momentum strip drew 12 bar(s), artifact publishes 15 observation(s)
```

`BehaviorSparkline` held `const MAX_BARS = 12` and drew `points.slice(-MAX_BARS)`. The check was
right, the component was wrong, and the number that made them disagree was **fifteen**.

### Why fifteen, when the window is seven days

Because a snapshot is a `daily-refresh` run and not a day. The schedule is `17 7 * * *` plus
`40 12 * * 2`, so an ordinary week already holds eight; the week ending 2026-09-19 held sixteen
runs, one of which died before its capture step, because a `workflow_dispatch` re-run is how this
repository gets deployed and there had been a lot of deploying. Five of those runs were inside
eight hours of one afternoon.

Nothing downstream was wrong about this. `compute_behavior_trends` already fits on **elapsed
days** rather than on sample index, and already publishes `observation_days` beside
`observations` — the docstring says "several snapshots on one calendar day all count as
observations but only one observation day". The Python side anticipated the case exactly. The
frontend did not, the fixture did not, and the two agreed with each other.

### The decision

**The strip draws every published point. No cap, in the component or anywhere else.**

A cap looks like a legible-width guard and is not one, because *nothing else in the panel
truncates*:

| what the card shows | measured over |
|---|---|
| the slope, `+40.0/day` | the whole window |
| the span, `over 7 days` | the whole window |
| the gap mark and its count | the whole window |
| the bar heights, scaled to `peak` | the whole window |
| the bars — until this ADR | the newest twelve |

So a truncating cap does not shorten the reading. It makes the picture describe a different
window from the four numbers printed beside it, and it silently rescales the y-axis against a
maximum the cap can push off-screen. The component cannot fix that by restating the reading for
the stretch it drew, because `behavior_trend_v1` is the artifact's rule and Phase 9B already
paid for restating a rule in a second language. Draw all of it, or draw none of it.

**Width is not the constraint it looked like.** Measured on the built page: the narrowest strip
is 261px at a 320px viewport, and `.momentum-bar`'s `min-width: 2px` with a 2px gap fits **65
bars** before anything overflows. A seven-day window reaches that at ~9.4 runs a day sustained
for a week. At fifteen bars the bars are 15–20px wide at every breakpoint and the page overflows
by 0px at 1440, 1024, 768, 420 and 320. `max-width: 20px` stays exactly as ADR-089 left it —
that cap is for the *short* series, and it is still the only reason one observation does not
render as the picture of maximum momentum.

### Why the gates all passed, again

`FIXTURE_BEHAVIOR_SNAPSHOTS = 7`, one snapshot per calendar day, in both the Python fixture and
the frontend one. Twelve is a generous cap for a week of daily snapshots and a miserly one for a
week of runs, so **no fixture in the repository could reach the cap**, and `momentum.test.tsx`'s
"draws one bar per retained snapshot and no more" ran only against the two-point `young` case.
Eleventh instance of the species `SESSION_STATE.md` records: a fixture carrying a feature's shape
and not its state.

The fix is therefore in the fixture first and the component second. Both fixtures now build from
`daily-refresh`'s own run history for the week ending 2026-09-19, rounded to the hour:

```
167, 151, 127, 100, 99, 97, 95, 89, 79, 73, 55, 31, 26, 7, 0   (hours before the anchor)
```

Fifteen snapshots across **eight** calendar dates, five of them in one afternoon. Three things
that had never been true of a fixture in this repository are now true of this one:

- `observations` (15) differs from `observation_days` (8), so any consumer that reads one as the
  other is wrong on the goldens rather than only in production;
- the two-point case spans **seven hours** rather than a day, which is what two runs on one
  afternoon look like and the only case that drives `spanLabel`'s hours branch through a rendered
  card;
- the counts walk per *day elapsed* rather than per sample, so the fitted slope is not a function
  of how often we happened to capture. Five samples in an afternoon now read as an afternoon's
  drift — visible in the goldens as `548, 550, 553, 557`, four near-equal bars in the middle of a
  rising window.

### Evidence

Reproduced before fixing: the fixture change alone, against the unmodified component, produces
`momentum strip drew 12 bar(s), artifact publishes 15 observation(s)` — production's message on
a local build. After the fix, `verify:board` reports zero failures.

Negative control on the new unit test: restoring `slice(-12)` fails
`a window as long as the week actually was > draws one bar per published point on every card`
with `expected …(12) to have a length of 15 but got 12`. The two fixture-state assertions beside
it still pass under that control, which is the separation they are for — one test owns the
rendering, the others own the fixture being capable of catching it. That second guard is the
lesson ADR-089 wrote down and is applied here: a test that draws every point proves nothing if
the fixture never has more points than a cap would allow.

Captured: `docs/visual-qa/2026-09-19-momentum-window/` — all 73 screens inspected, the nine
Pick of the Week ones committed, and the strips read at 3× rather than at page scale, because a
count is exactly the thing a page-scale screenshot cannot settle. One note for a future reviewer that is **not** a defect: a fifteen-bar window
reads flatter than a seven-bar one at the same slope, because the bar scale is zero-based
(ADR-086) and more samples over the same span make a smoother picture. Bijan Robinson's window
runs 437→715 adds, which is `69%`→`100%` of peak and about 11px of rise across 34px of strip. The
alternative — scaling to the series' own min — would make every small move look dramatic, so the
zero base stays.

### What this does not change

`behavior_trend_v1` is untouched: same window, same `min_observations: 2`, same sign convention,
same fields. This is a rendering fix and a fixture correction, so no sealed season is spent
(ADR-078) and no model artifact moves. `_IN_SEASON_ARTIFACTS` and ADR-089's bundle fix are
unaffected. The only published bytes that change are the committed goldens, whose behaviour
series now carries the cadence production has.

---

## ADR-091 — The in-season signal layer: observed role and the next game, published beside the model and never inside it

**Status:** accepted, 2026-09-22
**Supersedes:** nothing. **Amends:** `docs/SIGNAL_EXPANSION_EDA.md`'s framing (Part 4), and the
Pick of the Week card's secondary tile row (ADR-088). **Takes:** the EDA's §2a.3 Vegas decision,
reading 3 only.

### The question, restated by the owner

The EDA framed signal expansion as preparation for a future sealed-season retrain. The owner
corrected that framing: the objective is **current-season decision support** — whether a player
is worth a waiver claim *this week* — and the rest-of-season model is one signal among several,
not the thing to be improved. A manager deciding on a claim asks whether a role is expanding,
whether snaps rose before the box score did, whether a receiver is earning downfield looks the
catches have not caught up with, whether scoring leans on touchdowns, who he plays next, and
whether the wire's interest is following a football change or just itself. The product answered
the last question (ADR-088, ADR-089) and none of the others.

### What was already downloaded, measured rather than assumed (2026-09-22)

This sandbox reached `github.com/nflverse/nflverse-data` release assets for the first time, so
the EDA's UNVERIFIED items were probed live on the 2026 files (weeks 1–2 complete):

| feed | finding |
|---|---|
| `load_player_stats(week)` | 2,225 rows; `target_share` recomputed from the same rows matches nflverse's exactly; nflverse's `air_yards_share` does **not** (up to 9 points apart — a different denominator) |
| `load_snap_counts` | 2,994 rows; 6 of 818 skill rows fail the `pfr_id` bridge |
| `load_schedules` | spread and total posted for **weeks 3–4 only**; rest and roof populated for every future game; **temperature and wind null for every unplayed game** |
| `load_injuries` | the 2026 file is live (433 rows); the registry's "refuses seasons after 2025" was stale drift, corrected |

### Decision 1 — two artifacts, both observed context

**`player_usage.json`** (`usage_signals_v1`, one record per Opportunity Board player): every
fantasy-horizon week through the cutoff with its status (`played` / `bye` / `did_not_play`),
snap, target, carry and air-yards share, targets, carries, pass attempts and fantasy points per
preset; a change per role metric; the share of points from touchdowns per preset; and pass EPA
per dropback. Arithmetic over nflverse's weekly rows and snap counts (CC-BY 4.0), which every
in-season build already downloads.

**`team_matchups.json`** (`next_game_v1`, one record per team): the team's earliest
regular-season game in the horizon that has not kicked off at build time — opponent, venue,
neutral-site flag, kickoff, rest days for both sides, roof — and the posted spread and total,
re-expressed from the team's own side, with the two implied scores.

Neither is a model input and neither reads a model output. Both are written by `run_ros_build`
after every board exists, reading from the boards only *which players exist*, and both are in
`_IN_SEASON_ARTIFACTS` in the same change (ADR-089's lesson).

### Decision 2 — the change rule, `role_change_v1`

**Latest appearance against the average of every earlier appearance this season.**

| | |
|---|---|
| window | latest appearance at or before the cutoff vs every earlier appearance — not a fixed trailing window, because in week 2 the only comparison that exists is week 2 against week 1, and a three-week rule says nothing until week 4, after the waiver runs that matter most |
| averaging | shares counted in team units (targets, carries, air yards) are **pooled**, as `target_share_to_date` is; snap share and raw attempts are a **per-game mean**, as `snap_pct_mean_to_date` is |
| minimum | one earlier appearance with the metric defined; below it the change is null and the latest value still publishes |
| sign | `change = latest − earlier` in the metric's own unit; positive is a bigger role |
| missing | a metric undefined in the latest game (no snap row) yields a null change — it never falls back to an older game |
| rounding | `change` is the difference of the two *published, rounded* halves, so a reader subtracting them gets exactly it |

**An appearance is a stats row or an offensive snap.** nflverse writes a stats row only when a
player records a statistic, so a receiver who ran routes and was never targeted has a snap row
and no stats row — the week a role reading most needs. On that week every count is a genuine
zero. This is deliberately wider than the ROS panel's "played" (a stats row), and the difference
is documented rather than hidden: games played on the card is still the ROS definition.

Two sustainability readings, each with a declared minimum: **points from touchdowns** (null
below 10 points to date; can exceed 100% when turnovers subtracted points) and **pass EPA per
dropback** (nflverse passing EPA over attempts plus sacks; null below 20 dropbacks).

### Decision 3 — the sportsbook lines are context, and only context (EDA §2a.3, reading 3)

AGENTS.md §8 requires a written decision before a market-expectation proxy is *added as a
feature*. This ADR adds none. It takes reading 3 exactly: the spread, the total and the implied
points are **printed beside a player** and computed into nothing — no projection, VORP, rank,
tier, cohort reading or Pick of the Week selection reads them. Readings 1 and 2 (lines as an
intrinsic or ROS feature) remain unmade and carry a sealed-season cost; nothing here pre-empts
them.

The firewall is enforced, not stated:

- `ffdraft.quality.forbidden` now refuses feature names carrying `spread`, `moneyline`,
  `vegas`, `sportsbook`, `odds`, `implied`, `total_line`, `expected_margin`, `implied_team`;
- `tests/unit/test_signal_matchup.py` asserts every sportsbook field is refused by name, and
  that no field either signal artifact publishes is a feature of `ros_core_v1` or
  `intrinsic_core_v1`;
- the schedule's new columns are *context columns* (Decision 5): a feature builder that read
  one would be reading a column the contract labels context-only.

The build metadata carries `sportsbook_context_statement`, printed wherever a line is shown.

**Provenance.** nflverse does not document which sportsbook its schedule lines come from (the
nflreadr dictionary and nfldata's DATASETS.md are both silent, checked 2026-09-22). The lines
are published under nflverse's CC-BY statement with nflverse attribution; this project publishes
the consensus **spread and total only — no odds prices, no moneylines** — and no CSV of them.
Recorded as a residual rights question for the owner, not a blocker.

**Weather is not published** — no source carries it for an unplayed game.

### Decision 4 — ffopportunity stays off the published layer

Expected fantasy points, team xFP share and points over expected are the readings a waiver card
would most like to show ("scoring on volume or on conversion"). ffopportunity's expected points
are CC-BY-SA 4.0 and whether a derived per-player figure may be published is the open ADR-086
owner decision. **Nothing in either artifact derives from ffopportunity**, and the build metadata
carries `expected_points_statement` saying why. The next-best signals were taken instead: touchdown
share for sustainability, air-yards share for unrealised downfield opportunity.

### Decision 5 — context columns do not block builds

`BaseSourceAdapter.context_source_columns` declares upstream columns read **only** into
published context. A missing one is a warning (`source_schema.missing_context_columns`) that
nulls a context field; a missing required column is still critical. The weekly adapter gains
`passing_epa` and `sacks_suffered`; the schedule adapter gains `location`, `away_rest`,
`home_rest`, `roof`, `spread_line`, `total_line` (contracts 1.1, additive). A test asserts the
two sets never overlap.

### Decision 6 — position decides what leads, in one place

`web/src/data/signals.ts` holds `ROLE_METRICS_BY_POSITION`:

| position | role rails | why |
|---|---|---|
| QB | pass attempts, rush attempts | a starter's snap share is ~100% and target share ~0%; the card used to rank those constants (EDA Part 2b) |
| RB | snap, carry, target share | "is he taking over the backfield" |
| WR | snap, target, air-yards share | "is he earning downfield looks the catches have not caught up with" |
| TE | snap, target share | the field and the targets |

The card's cohort strip and tiles follow the same map: a quarterback's rows are points per game,
EPA per dropback and points from touchdowns; everyone else keeps the two three-week shares and
gains points from touchdowns. The artifact carries all six metrics for every player — which ones
lead is presentation, and a quarterback's target share is still a fact.

### Decision 7 — Pick of the Week's selection does not change

`potw_selection_v1` is untouched: six gates, one ordering on `ros_expected_vorp`. A vitest builds
every set for every preset with and without the signal artifacts and requires identical picks.
What changes is the explanation: an evidence row — **Role · observed**, **Production**,
**Next game · context** — replaces the tile row that printed two three-week shares for every
position, and "why he is the pick" gains one sentence when (and only when) his leading role grew,
because that heading makes a claim; a shrinking role is shown in the evidence row, never hidden.
ADR-088's "no matchup rating" stands: the next game is sourced now, a *rating* still is not.

### Decision 8 — add momentum reaches the player card

The in-season card now carries the same `BehaviorSparkline` Pick of the Week draws (ADR-089),
from the same `behavior_trend_series.json` record, below the roster-moves strip. It is the
*market behaviour* concept, kept in its own block beside the observed role rather than blended
with it, and it is absent — with the reason stated — for a player the trending feed never
carried. ADR-089 left the card out because it was not asked for; a waiver decision made from the
card is exactly where "is the wire's interest building or fading" belongs next to "is his role
building or fading", and the two readings sit in separate, labelled blocks.

### Two pre-existing defects the captures found

1. **A card for a player the draft board never held was headed "Player".** The header read only
   draft records (tier, arbitrage, status). The in-season records are identity sources now.
2. **A surfaced player's card was a draft-market card.** A player surfaced from beyond the ROS
   depth has no ROS row by contract, so the in-season panel — keyed on that row — fell back to
   "No current FFC ADP" in-season. The panel now renders from the Opportunity Board row, withholds
   only the projection-dependent pace and tiles, and says why.

Plus three defects in this change's own first draft that no test failed on and the first capture
showed: the evidence row landed in the portrait column, the card's momentum strip painted every
bar but the latest transparent (its colour variable is scoped to Pick of the Week cards), and a
`▼` glyph sat beside "no change" (the glyph now follows the printed rounding). And one in the
frontend fixture: the surfaced row spread its anchor's record and inherited a starter's
three-week shares, so a one-appearance card drew a 55% tile beside a single 45% rail; its shares
and appearances now come from its own weeks. And one the final capture found: in a build with
no signal artifacts, Pick of the Week's next-game block said "No next game is published for
DET" — a claim that a schedule was read and was empty. It now says the build published no
schedule context, as the card does, and a test fails on the old sentence.

### Verification

`verify-real-build.mjs` compares every rendered role value, change and bar count, the points
rail, the next game and the implied points against the artifacts, on one card per position and
on every pick, and fails a quarterback card or pick that leads with a snap or target share.
The card's momentum strip is compared against `behavior_trend_series.json` by the same function
the pick cards use (`momentumFailures`), so the two surfaces cannot drift apart. Negative-controlled
six ways (a moved change, a dropped week, moved implied points, a deleted game, a patched bundle
leading a QB with snap share, and an inflated observation count, which fires on all four
cards) — all fire. A real `build-ros` on live
2026 week-2 data validates 0 critical / 0 warning and passes the gate with zero disagreements.

### Payload

588 usage records at week 2 are 1.36 MB (≈258 bytes per week entry), projecting to about 2.6 MB
at week 17 — against 6.6 MB for `ros_tiers.json` today. No CSV for either artifact: one is a
series, and a downloadable table of sportsbook lines is a redistribution step with no reason to
take it.

### Deliberately deferred

| signal | why not now |
|---|---|
| xFP, xFP share, points over expected | the open CC-BY-SA decision (ADR-086) |
| WOPR | a fixed-weight blend of two shares the card already shows separately |
| RACR, yards per target/carry, CPOE | one efficiency reading per position is enough to start; CPOE needs a play-weighting the weekly file cannot reproduce exactly |
| red-zone / goal-line opportunity | needs play-by-play; not built for one metric |
| opponent points allowed by position | derivable from the weekly rows, but two games is not a defensive profile; revisit around week 5 |
| weather | no source for an unplayed game |
| injuries | the feed is live; its point-in-time behaviour is unprobed (AGENTS §7) |
| POTW selection using role signals | a separate, explicit design decision; not taken |

---

## ADR-092 — The Opportunity Board reads the signal layer: one join, three readings, three filters, and no score

**Status:** accepted, 2026-09-23
**Supersedes:** nothing. **Amends:** ADR-085 (the Opportunity table's columns and the chart's
fourth readout), ADR-089 (the momentum reading gains an *ended* state on the board, and one
printed precision shared with the card), ADR-091 (the board is now a consumer of the signal
layer). **Leaves untouched:** every artifact, schema, model, rule version and
`potw_selection_v1`.

### The question

ADR-091 taught the player card and Pick of the Week to read observed role, add momentum and
the next game. The Opportunity Board — the one surface a manager scans five hundred waiver
candidates on — could read none of them: it printed ROS value, adds, drops, net adds and a
generic three-week snap share (a constant ~100% for every quarterback). A reader could learn
that a back's snap share went 6% → 41% only by opening his card, which is the thing a scanning
surface exists to spare them. The owner's brief: make the board the *triage* surface for the
signal layer — scan, find interesting combinations, open the card for the evidence — without
inventing a master score and without new data.

### Decision 1 — one join, in one module, and absences are kinds

`web/src/data/candidates.ts` joins each published Opportunity row to its `player_usage` record,
its `behavior_trend_series` record and its team's `team_matchups` record, and computes nothing:
every value is a published field, the role direction is `roleReading`'s (the card's function)
and the momentum direction is `momentumDirection` (the card's strip's function, moved to
`data/ros.ts` so the two cannot drift). Each reading is a discriminated union:

| reading | kinds |
|---|---|
| role | `unpublished` · `no_record` · `no_appearance` · `no_latest_value` · `one_game` · `measured` |
| momentum | `unpublished` · `not_in_feed` · `one_observation` · `ended` · `measured` |
| next game | `unpublished` · `no_team` · `no_record` · `published` |

"The build published no file", "it published one without him" and "his latest game has no
value for this measure" stay three sentences on the page, in the export and in `verify:board`.
`InSeasonBundle.hasUsage` / `hasMatchups` / `hasBehaviorSeries` now mean *the build published
the artifact* (non-null) rather than *it holds at least one record*; the Python side never
writes an empty signal artifact, so the two agree on every real build, and the stricter one is
the right name. `signalTeam()` is now the one rule for which team's next game a player gets —
the card, Pick of the Week and the board all ask it.

No backend artifact was added. A published `opportunity_candidates.json` would duplicate three
artifacts' bytes under a fourth contract for a join the browser can make exactly.

### Decision 2 — the position's leading role metric replaces the generic snap share

The board's role reading is `ROLE_METRICS_BY_POSITION[position][0]` — pass attempts for a
quarterback, snap share for backs, receivers and tight ends — with no second map. The table's
**Role** cell prints the latest value, the card's glyph and change (`▲ +34 pts`, `▲ +20`,
`▬ no change`) and the window (`wk 8 vs 7 gms`, `wk 2 only`); the chart's fourth readout, which
printed the generic `snap_share_last3`, prints the same reading as text. It is text rather than
a bar because a change in attempts and a change in share points have no common scale.
The table's `Snap share` and `Weeks since last game` columns are gone: the first was a constant
for a quarter of the board, and the second's one useful reading is the long-absence mark on the
name plus the role window. Both remain in the filtered export, unchanged.

### Decision 3 — momentum on the scan surface, and the window that ended

The board prints the published `add_trend` with its glyph and **always** its span (ADR-089),
and never recomputes the slope. Measured on the live week-2 build's PPR 12-team board, 47 of
the 184 published slopes come from windows that **ended before the latest snapshot** — the feed carried the
player earlier in the week and has not since (T.J. Hockenson: two points on Sep 16, "rising").
The slope is correct under `behavior_trend_v1`; reading it as "interest is accelerating now"
would not be. So a board reading is `measured` only when its newest point is the build's
behaviour snapshot (`ros_build_metadata.behavior.snapshot_at_utc`, else the newest point any
series carries); otherwise it is `ended`, printed muted with `over 10 hours · to Sep 16`, passes
no filter and sorts after every current slope. Treating the silence since as zero would invent a
collapse (ADR-089 Decision 4); treating the old slope as today's would invent a surge. This is a
presentation rule over two published fields, not a change to `behavior_trend_v1`.

Slopes at or past 100/day print in whole transactions with separators (`+72,054/day`) on the
board **and** the card — Sleeper's week-two counts run to six figures — and below that to one
decimal. `verify:board` compares at the precision printed.

### Decision 4 — the next game as a line of context, never a rating

`W3 vs CHI` over `25.5 implied`, `no line yet`, or `bye W9 · no line yet`. The implied team
points are the artifact's own and are sportsbook context read by no model. The column is not
sortable: ordering the board by a sportsbook number would make it the board's loudest claim
about matchups, and there is still no opponent-strength dataset (ADR-088, ADR-091). No cell,
tooltip or sentence says easy, hard, favourable or "Nth vs WR", and a test asserts it.

### Decision 5 — three filters, each one predicate over one reading

`only=role.momentum.surfaced` (canonical order; unknown tokens dropped with a rewrite):

| chip | keeps a row when |
|---|---|
| Role rising | the leading role metric's published `role_change_v1` reads up at the printed precision |
| Momentum rising | the published add slope is positive **and** its window reaches the latest snapshot |
| Surfaced | `outside_tier_board` |

They compose by AND with each other and with position and search. A row without a reading does
not pass and is **not counted as failing**: the status line prints both (`Role rising: 175 ·
150 with no published change, not counted either way`). A chip whose artifact the build did not
publish is disabled, and a link that names it is not applied and says so — an empty board would
read as "nobody's role rose", a claim built out of a missing file. There is no chip that counts
how many signals agree ("hot", "breakout", "3 of 4"): that is a score with the arithmetic hidden.

### Decision 6 — five orderings, and magnitudes only where they share a unit

`value`, `adds`, `net` are unchanged. `momentum` orders current slopes highest first (one unit:
transactions per day), then ended slopes, then every row with none — an unknown is never placed
between a rising and a falling player. `role` is **categorical** — rising, flat, falling, no
reading — and compares the size of a change only when every row on screen is one position; across
positions it orders by ROS rank inside a category. The rule lives in `compareRole`, which checks
position and metric on both rows itself, so a permissive caller still cannot compare "+6
attempts" with "+18 pts". The table's header sort uses the same comparators, and a row without a
reading sorts last in both directions.

### Decision 7 — chart and table, by width

The chart keeps its two tracks; only its fourth readout changed. The table is the richer triage
surface. Below 1280px the team and drop count step aside (the chart draws every drop count);
below 768px the rank and value go too (the chart prints both on every row it draws) and the
player's name is pinned while the readings scroll. Nothing is shrunk into illegibility: signal
cells wrap to a second line instead. Measured: no sideways scroll at 1024, 1280, 1440 or 1600px
on the fixture or the live 507-row board, under three orderings.

### Decision 8 — the filtered export carries a flattened summary, and no line

The 29 existing columns are unchanged in order and meaning. Eighteen are appended —
`role_reading`, `role_metric`, `role_latest_week`, `role_latest`, `role_earlier`,
`role_earlier_games`, `role_change`, `momentum_reading`, `add_trend_per_day`,
`add_trend_span_days`, `add_trend_observations`, `add_trend_snapshots_in_window`,
`add_trend_last_observed_at_utc`, `next_game_reading`, `next_game_week`, `next_game_opponent`,
`next_game_home_away`, `next_game_bye_week_before` — every one a published field, with the
`*_reading` columns naming which absence an empty cell is. **No sportsbook number is exported**:
ADR-091 published the lines with no CSV on purpose, and a filtered export that quietly became one
would reverse that from the browser. No direction column either: the glyph follows the printed
rounding, and the export carries the published change itself. Row order is still the visible
table's. The artifact CSV (`inseason_opportunity.csv`) is untouched.

### Decision 9 — Pick of the Week does not move

`potw_selection_v1` is untouched and reads none of this. `candidates.test.ts` builds every set
under every filter combination × ordering × position and requires identical picks, and asserts
the published records are never mutated (frozen-record run); `verify:board` compares the pick
names with and without `only=role.momentum.surfaced&opportunity=role` on the served page.

### Verification

`verify:board` now checks every Opportunity row and every charted row: the role reading (metric,
value, change, glyph, window), the momentum reading (kind, glyph, slope at printed precision,
span, the ended date), the next game (head and detail for the team the card reads), the three
filters against the artifacts, the momentum and role orderings, and Pick-of-the-Week invariance.
Five source mutations were built and served and all five fail both `verify:board` and vitest:
a reversed role direction (42 gate failures), a missing slope read as zero, another row's next
game (34), an ended slope read as current, and role magnitudes compared across positions. Zero
disagreements on the fixture builds (in-season, no-signals, no-behaviour) and on a real
`build-ros` of live week-2 data **with** the retained behaviour window (507 rows, 4 real picks).

### What the live week-2 board showed (2026-09-22T23:50Z build)

Recorded for a future POTW-v2 design session — observations, not a mandate to tune today's rule:

| observation | players |
|---|---|
| a set-1 pick whose leading role **declined** | QB Brock Purdy (22 attempts, ▼ −12; momentum falling), TE Dalton Kincaid (snap 66%, ▼ −6 pts; momentum falling) |
| an eligible player at the same position with a sharply rising role | QB C.J. Stroud (set 4: 55 attempts, ▲ +17); TE Terrance Ferguson (set 3: ▲ +7 pts, momentum rising); RB Jonah Coleman (set 4: snap ▲ +34 pts, ROS VORP 3.8) |
| rising role and momentum, strong ROS value, **not eligible** (adds under the position's bar) | Patrick Mahomes (▲ +20 attempts, 32,822 adds vs a 107,900 QB bar), Travis Kelce (▲ +14 pts, 18,908 vs 34,073) |
| market momentum and ROS value disagree | Emanuel Wilson (2.58M adds, +265,334/day, snap ▲ +35 pts, ROS VORP −6.6); Devaughn Vele (WR set 4 pick, momentum −371,427/day); Aaron Jones Sr. (snap ▲ +35 pts, ROS VORP 55.2, 0 adds in the latest window, momentum falling) |
| next-game environment differs materially | RB pick Rachaad White vs SEA, 16.8 implied (the board's lowest is 16.75); TE pick Kincaid vs LAC, 28.8; RB set-2 Emmett Johnson @ MIA, 29.0 (the highest) |

### Deliberately not done

- **Opponent strength.** Two games is not a defensive profile; `load_team_stats` is the next data
  expansion, not this one.
- **Expected opportunity / xFP.** The ffopportunity CC-BY-SA decision (ADR-086) is still open.
- **`role_change_v1`'s window.** Unchanged. *Checkpoint:* once weeks 5–6 are complete, compare the
  season-long earlier baseline with a trailing two-to-three-game baseline on the live board and
  ask whether the long baseline is too slow to flag a multi-week takeover (a back who took over
  in week 3 still reads against weeks 1–2 in week 7).
- **The board's `add_count: 0` for a player outside Sleeper's top 100.** Pre-existing: when the
  feed is up, `inseason_opportunity` publishes 0 (with `add_rank: null`) for a player the feed
  did not list, where the series publishes no point. The board now shows "not in feed" beside a
  0; making the day count null is an artifact-contract change for its own session.
- **Two live records with `display_name: "None"`** (`gsis:00-0041326`, `gsis:00-0041436`) in
  `ros_tiers`, `inseason_opportunity` and `player_usage` — an upstream name gap serialised as a
  string. Pre-existing and pipeline-side; recorded, not fixed here.

### Correction, 2026-09-23 — the table fitted on one rasteriser (CI run 35843180505)

The post-merge `ci` run failed `Frontend end-to-end` on one test — `fits the table without a
sideways scroll at 1440px`: the Opportunity table was **8px** wider than its container on CI's
Chromium. `daily-refresh` stayed green because it runs `verify:board`, not the Playwright layout
suite, so production published normally; the defect was a real 8px sideways scroll at 1440px
on that rasteriser.

**Root cause: two defects, the second hiding the first.**

1. *The fit had no margin.* Measured as container width minus the table's `min-content` width,
   the fixture table had **1px** of slack at 1440px, 17px at 1280px and 27px at 1024px on the
   machine it was built on. Signal cells were only allowed to wrap below 1440px, so at 1440 the
   longest unwrapped cell in each column (the surfaced player's name and badge, the role reading)
   set the floor. Eleven columns of glyph-width differences between font rasterisers is more
   than a pixel.
2. *The density rules never applied.* The tighter cell padding and header rules were written as
   `.opp-sheet thead th …` and `.opp-sheet tbody td`, one element weaker than the base
   `table.sheet thead th …` / `table.sheet tbody td` they meant to override, so they lost
   silently. The first ADR-092 build shipped with the base padding and single-line headers.

**Fix.** Wrapping (player badges, a change under its value, a window under its slope, a
two-word heading onto two lines) is allowed at every width — a flex row wraps only when its
column is actually short of room, so wide screens are unchanged — and the density rules are
selected as `table.sheet.opp-sheet …`. Slack is now 251 / 326 / 479 / 575px at 1024 / 1280 /
1440 / 1600px on the fixture, and 241 / 316 / 462 / 558px on the live week-2 board.

**The test asserted the outcome and not the margin, so it passed by luck on one machine.** It
now also requires ≥ 64px of `min-content` slack at 1024, 1280 and 1440px and checks that the
density rules apply (`white-space: normal` on a heading, 8px cell padding). Negative control:
the new assertions fail against the merged CSS on the machine where the old test passed
(1px / 17px / 27px of slack).

## ADR-093 — On a phone the control bands fold behind summary rows: reachable, not resident

**Status:** accepted, 2026-09-23
**Supersedes:** nothing. **Amends:** UX spec §11 ("sticky compact controls"), §6A.10.2 (where
the Opportunity Board's orderings and chips live below 768px), ADR-085's shell layout on a
phone. **Leaves untouched:** every artifact, schema, model, rule version, URL parameter and
`potw_selection_v1`; every pixel above the sheet breakpoint.

### The question

The owner sent a screenshot of the deployed Opportunity Board on a phone with three bands
circled: the global controls (scoring, teams, position, search), the board's orderings and
depth switch, and its "Show only" filter chips. "Currently half the mobile screen is just
navbar." Measured on the fixture build at Pixel-7 size (412×839), before this change:

| | before |
|---|---|
| sticky block while the board scrolls (four controls + tabs) | **248px — 30% of the viewport, all the time** |
| season-mode band above it | 67px |
| Opportunity chart's first row on first paint | **y = 716** (85% of the way down the first screen); 743 at 390×844 |
| Arbitrage chart's first row on first paint | y = 964 — below the fold |

The controls were sticky for a real reason (UX spec §11 and the stylesheet's phone rule: the
sheet is used one-handed, and the controls have to stay reachable while the board scrolls).
The defect was that *reachable* had been implemented as *resident*.

### Decision 1 — one summary row per band, and the row prints the state it hides

Below 768px each control band folds behind a disclosure row (`PanelToggle`,
`web/src/components/primitives.tsx`) that prints what the folded controls are set to:

| row | prints | folds |
|---|---|---|
| **Settings** (sticky, above the tabs) | `PPR · 12 teams · All positions`, then the search term when there is one, then the season mode when a reader overrode `auto` | the season-mode switch, Scoring, Teams, Position, Player search |
| **Options** (Opportunity Board head) | `By ROS value · No filters · All 19` / `Top 40 of 176` | Order by, the depth button, the Show-only chips |

A folded control whose value is not on screen is a filter a reader can forget is on, so every
value a folded control holds is on its row — including a shared link's search, filters and mode
override. A filter a link names that the build cannot apply is **not** listed (the board did not
apply it; the existing notice names it). The Opportunity **census line** (`176 of 508 shown ·
Role rising: 176 · 155 with no published change…`) never folds: ADR-092 prints it so a filter is
never read as a count of the whole board, and that obligation does not depend on the width.

The season-mode switch moved *into* the settings panel rather than keeping a band of its own:
it is a rarely used override, and the masthead chip already names the mode in force. On a desktop
the band renders exactly where it did.

Items are separated by a dot for the eye (`aria-hidden`) and a visually hidden comma for a screen
reader, so the row's accessible name is its visible text read as a list ("Settings PPR, 12 teams,
All positions"). The mode goes last although its switch is first in the panel: at 320px the row
ellipsises, and a rare override should be what is cut, not the scoring.

### Decision 2 — CSS over one DOM, not a JavaScript branch

The rows are rendered at every width and are `display: none` above 767px; a panel is a
`.phone-panel` with `data-open`, hidden only below 767px when closed. The Opportunity panels are
`display: contents` wrappers, so wrapping the existing controls changes no layout until they are
closed on a phone.

- **Desktop and tablet are byte-identical.** 32 full-page screenshots (8 views × 1440, 1024, 900,
  768px) of this build and of its parent `70491d5`, compared as PNG bytes: 32 identical.
- **No first paint can be the wrong variant**, because nothing reads the viewport — unlike the
  player card, whose sheet is a different accessibility tree and has to branch in JS (Phase 9A).
  Here the tree is the same; only visibility changes.
- **Folded controls keep their state**, because they stay mounted.

767px is the sheet breakpoint the stylesheet and `PlayerDetail` already share; the fold uses the
same block, so there is still one phone breakpoint.

### Decision 3 — open/closed is chrome, not board state, and is not in the URL

`AGENTS.md` §11 requires URL state to be deterministic and shareable. A shared link names a
board; it should not open someone else's panel. Both rows start closed on every load. The
settings row's state lives in the shell (it survives a tab change); the Options row's lives in the
Opportunity view.

### Decision 4 — the behaviours a fold needs

- **Escape** inside the settings panel folds it and returns focus to its row — but only where
  there is a row (the handler checks that the row has a layout box), and only after the search
  box's own Escape, which clears a non-empty search first.
- **`/`** focuses the search box even when it is folded: `focus()` on an element that is not
  rendered is a silent no-op, so the shortcut asks the shell to open the panel synchronously
  (`flushSync`) first. Only when the box has no layout box — on a desktop nothing changes.
  *Amended by ADR-111:* the search is a dialog, and `/` opens it without unfolding the panel.
- **A short screen.** A sticky block taller than the viewport cannot be scrolled to, so the open
  settings panel is capped at `100dvh − 7rem` and scrolls inside itself (568×320, a small phone
  held sideways, is below the breakpoint and shorter than the open panel).
- **No animation.** The chevron flips instantly; the stylesheet's one rotation transition is still
  the tier chevron's, which the reduced-motion invariant depends on.

### Two defects found in capture, not by a test

1. *The Options row pushed a 320px page 231px sideways.* `.section-actions` is a flex item with
   `min-width: auto`, so it sized to its one-line `nowrap` summary instead of the line. Fixed with
   `min-width: 0` on it at phone width.
2. *Then 164px, from inside a clipped row.* The screen-reader commas are `.visually-hidden`, which
   is `position: absolute`, and an absolute box escapes an `overflow: hidden` ancestor that is not
   its containing block. Fixed with `position: relative` on the summary.

Both are now caught: the 320px reflow check in `a11y.spec.ts` measures every surface with its
panels open as well as closed.

### Result

| 390×844, Opportunity Board | before | after |
|---|---|---|
| sticky block while scrolling | 248px | **86px** |
| chart's first row on first paint | y = 743 | **y = 391** |

| 412×839 (Pixel 7), first paint | before | after |
|---|---|---|
| Tier board chart | 518 | 356 |
| ROS board chart | 665 | 429 |
| Opportunity chart | 716 | 382 |
| Pick of the Week grid | 681 | 445 |
| Arbitrage rail | 964 | 802 (the market-confidence notice above it is content, not navigation, and is unchanged) |

### Verification

- `mobile.spec.ts`: the sticky block ≤ 96px and ≤ 12% of the viewport on all five boards; the
  chart starts in the top 60% of the first screen on four; the settings row's name, open/change/
  Escape/focus; a shared link's search, filters and mode named while folded; the Options row
  folds both panels and leaves the census; the sideways phone keeps its tabs on screen.
- `board.spec.ts`: nothing folds and nothing is sticky at 1440, 1024 and 768px; everything folds
  at 767px; a panel opened on a phone shows every control once widened; `/` opens and focuses.
- `a11y.spec.ts`: axe clean at 390px folded and open on the tier and Opportunity boards; the row
  is a disclosure a keyboard drives, a folded panel's controls are out of the tab order; the 320px
  reflow check now also runs with every panel open.
- `fold.test.tsx` (vitest): both summaries, `PanelToggle`'s semantics, folding changes neither the
  URL nor the controls' state, the census is outside every fold.
- **Negative controls, run against the built CSS:** removing the closed-panel rule fails ten
  mobile tests; removing the open panel's scroll box fails the sideways test; removing the
  summary's `position: relative` or `.section-actions`' `min-width: 0` fails the 320px reflow
  check; showing the row above the breakpoint fails all three "folds nothing" tests.
- Totals: vitest **584**, `npm run e2e` **175** (the mobile project also 85/85 at
  `--repeat-each=5`), `verify:board` zero failures on seven fixture builds, lint 0 errors,
  typecheck clean; no Python changed (ruff clean, pytest 1,574).
- Two existing tests changed, both for a reason stated here and neither weakened: the draft-mode
  indicator check is scoped to the masthead (the settings row can now name an overridden mode
  too), and the 420/320px Opportunity check opens the Options row before asserting that every
  ordering fits — and now also asserts the row itself fits.

### Deliberately not done

- **Hide-on-scroll chrome** (the browser-address-bar pattern). It moves under the reader's thumb,
  needs a scroll listener and an animation this stylesheet does not have, and makes the controls'
  position depend on scroll direction. An explicit row is predictable and deterministic.
- **Folding the Tier/ROS "Expand all · Show full board" buttons and the POTW set chips.** Each is
  one short row already; a summary row would cost as much as it saves.
- **The masthead** (105px on a phone) scrolls away and carries the brand, freshness and status.
- **"ROS TIERS" wrapping onto two lines at 320px** in the tab strip is pre-existing and unchanged.

---

## ADR-094 — After the draft anchor, the draft board is priced with the draft-time market

**Status:** accepted, 2026-09-24 (owner's choice between this and an in-season gate downgrade)
**Amends:** ADR-039's "re-run the rule against the newest snapshot" and ADR-067's "every
retained market prices the board", both of which now read *the newest snapshot at or before
the board's information cutoff*. **Leaves untouched:** A0, every frozen rule version, the cohort
sufficiency rule, `TOP_BOARD_PRICED_MINIMUM` and every gate's severity, the market-capture job,
the rest-of-season build.

### What happened

The scheduled refresh [35993094874](https://github.com/jeisey/jeisey-tiers/actions/runs/35993094874)
failed `Build the arbitrage board`:

> `[critical] arbitrage.top_board_priced` — observed: worst block 89.3%; expected: >= 95%

The commit was the one that had passed the day before (`c1f7755`). What moved was the market.
MyFantasyLeague's keeper-free cohort measured **735** drafts on 2026-08-31, **78** on 2026-09-23
and **28** on 2026-09-24; 133 top-150 rows across the nine blocks had no price. Drafting is over
and the feed thins every day, so the gate would only have gone on failing. Because the build job
failed, the deploy job did not run, and the **in-season** board — the product the site opens on
in September — stopped refreshing with it: the same shape as the opening-week failure ADR-079
fixed.

### Why the gate was right and the input was wrong

The draft board's information cutoff is `min(build time, season draft anchor)`
(`current_cutoff`, ADR-021). From 2026-09-09 03:59:59Z onward, `build-current` produces the
draft-time board every day. The arbitrage stage was still comparing that frozen board with the
**newest** market snapshot — a population of late and mock-like drafts that shrinks towards zero.
A 2026-09-24 draft ADP is not the draft market the board describes. ADR-085 had already said this
about the card ("a row on the Tier Board is a draft-model row and its market comparison is the
draft market, whatever month it is"); the pipeline had not caught up.

Downgrading `top_board_priced` in season was the alternative, and it was rejected: the board
would keep publishing a market that means less each day, and every other market check
(identity, surface coverage, cohort presence) would fail next as volume reached zero.

### Decision

1. **`build-current` records its cutoff.** `build_metadata.json` gains an optional
   `information_cutoff` block: `rule_version`, `cutoff_at_utc`, `season_anchor_at_utc` and
   `anchor_binds` (true once the cutoff is the anchor rather than the build time).
2. **`draft_market_at_board_cutoff_v1`.** When `anchor_binds` is true, every market stage reads
   the newest retained snapshot **retrieved at or before `cutoff_at_utc`**
   (`SnapshotStore.latest_key(..., at_or_before=)`, `ffdraft.market.cutoff`). That covers
   `measure-market-cohorts` (so the cohort rule selects on the snapshot that will price the
   board), the MFL price, every extra source (FFC), and both trend windows, which were already
   anchored on their own snapshot and so stop at the anchor as well.
3. **Staleness is measured against the cutoff, not the build clock.** A snapshot sixteen hours
   before the anchor is current for a board that describes the anchor. `MARKET_SOURCE_MAX_AGE`
   and `EXTRA_SOURCE_MAX_AGE_HOURS` are unchanged; only the instant they are measured from moves.
4. **No pre-anchor snapshot fails closed.** If the store holds only post-anchor evidence,
   `arbitrage.no_retained_snapshot` is critical, as it always was. A post-anchor snapshot is
   not substituted.
5. **Before the anchor binds, nothing changes.** No block, or `anchor_binds: false`, means the
   newest snapshot, exactly as before. The block is optional in the schema, so an older build
   validates and prices the old way.
6. **It is published.** `build_metadata.market` carries `cutoff_rule_version` and
   `read_at_or_before_utc` (null before the anchor), and the Data view says the market is the
   last snapshot before the anchor and why it no longer moves. An `arbitrage.market_cutoff`
   check in the gate names the bound on every run where it applies.

### Consequences

- From the anchor onward the arbitrage board, its trend chart and its cohort selection are
  identical every day for the rest of the season. That is correct: they describe a draft that
  has happened.
- The capture job still retains a daily market snapshot. Nothing is deleted and the store stays
  append-only, so a later methodology can still use post-anchor evidence deliberately.
- A 2026 re-run of any build before the anchor is unaffected. `--snapshot` still overrides the
  rule for an explicit replay.

### Verification

- `test_market_pipeline.py`: once the anchor binds, the pre-anchor snapshot prices the board and
  no row is flagged stale; the trend window stops at the anchor; FFC is read at the anchor too,
  with no stale warning; before the anchor binds, and with no block at all, the newest snapshot
  still wins; only post-anchor evidence fails closed. With the rule disabled, the four anchored
  tests fail.
- `test_market_snapshot_store.py`: the bound is inclusive, returns `None` below the first
  snapshot, and leaves the unbounded behaviour alone.
- `test_current_build.py`: the block is written before the anchor with `anchor_binds: false`,
  and after it with the anchor as the cutoff.

## ADR-095 — A failed current MFL capture cannot block the anchored in-season refresh

**Status:** accepted, 2026-09-30 (daily-refresh repair requested by the owner)
**Amends:** ADR-094's unchanged capture-job failure handling. Daily market capture is still
attempted and retained; the draft pricing rule, source contracts, quality-check severities,
models, thresholds and append-only storage are unchanged.

### Evidence

Scheduled run [36708638832](https://github.com/jeisey/jeisey-tiers/actions/runs/36708638832),
job [109864840028](https://github.com/jeisey/jeisey-tiers/actions/runs/36708638832/job/109864840028),
resolved to `in_season`, completed week 3. Sleeper behaviour captured 100 adds and 100 drops.
Then MFL returned zero normalized rows across all four production cohorts, with only three
or four drafts per cohort. `market.capture_empty` correctly reported one critical failure
and `snapshot-market` exited 1. Status capture, store validation and persistence never ran;
the build and deploy were skipped. This is the next edge of the post-draft thinning ADR-094
recorded, now in capture rather than arbitrage.

### Decision

`Capture the market snapshot` in `daily-refresh.yml` uses
`continue-on-error: ${{ steps.season.outputs.mode == 'in_season' }}`. The exception applies
only to that step and only after the schedule-derived mode flips at the first kickoff. The
draft anchor is strictly before that kickoff (ADR-021), and ADR-094 reads prices at that
anchor: today's post-draft ADP is not a consumed production input. In Draft mode, or with no
resolved mode, capture failure still blocks the refresh. `skip_capture` keeps its existing
meaning and no date, new source or user input is added.

The capture command still exits nonzero and retains any response evidence it managed to
write. An explicit warning checks `steps.market.outcome`, not `conclusion`, because
`continue-on-error` changes the latter to success. The always-run capture summary includes
product mode, MFL outcome and `snapshot.log`. Failure is visible rather than relabelled as
a passing source-quality check.

Status capture, store validation, persistence, every build check and deployment remain
blocking. Empty response evidence may be retained if its hashes verify, as the capture CLI
already allows; a corrupt or partial write cannot pass the integrity check. Missing
pre-anchor prices still fail the arbitrage build. This does not implement the rejected
ADR-094 alternative of lowering `arbitrage.top_board_priced`: the draft board must still
pass that gate against the correct market.

### Verification

- Workflow tests pin the season-only exception and assert that status, retention, build and
  deploy cannot bypass their failures; warnings and summaries must use the raw step outcome.
- An integration replay drives the real capture CLI with four empty fixture responses:
  exit 1 and `market.capture_empty` remain; evidence is retained and verifies; the anchored
  board publishes from the pre-anchor snapshot and validates; corrupting the empty capture
  then fails retained-store validation.
- Existing market tests still refuse a store with only post-anchor prices. No live vendor
  was queried and no production deployment was run during this branch's validation.

## ADR-096 — The weekly start/sit model and the Start/Sit tab

**Status:** accepted, 2026-09-30 (the owner's request for a start/sit feature that beats other
sites at comparing players).
**Numbering:** drafted as ADR-095 on a branch that was not yet pushed; renumbered when
ADR-095 (above) merged first. The branch's first three commits (`4f62112` freeze, `34ad4ab`
development, `7c4d528` holdout) still say ADR-095 in their text and are left unrewritten,
because the freeze commit's value is that its timestamp precedes the evidence.
**Amends:** ADR-091's clause that no model reads a sportsbook line. The draft and
rest-of-season models still never do; this decision-layer model does, for the one game it
projects.

### The owner's data-use clarification

Several ADRs are written about what the *intrinsic* model may read, and they had been read as
limits on every in-season feature. The owner settled it: **any data that improves an
in-season start/sit, trade or waiver decision is valid to use.** This ADR applies that to a
model that is not the intrinsic model and feeds nothing that is. The invariant in AGENTS.md
section 1 still holds, because information flows one way: the weekly model reads the
rest-of-season snapshot and the week's game, and nothing upstream reads the weekly model.

### What other sites answer, and what this answers

A start/sit tool elsewhere prints two projected medians and names the higher one. That
answers "who scores more on average". The manager is asking something else: "who gives me
the best chance to **win this week**", and the answer depends on the matchup. A manager
projected to lose needs a ceiling; one projected to win needs a floor. Even in an even
matchup, the right start is the higher *mean*, not the higher median, because with a margin
uncertainty of about 31 points the chance to win is close to linear in points. A right-skewed
receiver can be the right start while losing the head-to-head more often than not.

The tab answers that question from published numbers only:

- **the pick** — maximum P(win the week) at the reader's margin, using the measured margin
  uncertainty for the slot;
- **how sure** — the head-to-head P(A outscores B) the evaluation calibrated, with the
  holdout calibration bin it falls in printed beside it;
- **the flip point** — the margin at which the other player becomes the right start, in the
  reader's words ("if you are projected to win by more than 6.5 without this slot…");
- **both halves of a skewed call** — when the pick is not the likelier to outscore, the page
  says both, never a sentence that reads as a contradiction. On the fixture week, at an even
  matchup: "Jahmyr Cook outscores him 52% of the time, but his range wins more matchups: 67.0%
  vs 66.7% chance to win the week" (Cook's mean 13.7 against Puka's 14.7, medians 13.6 and
  12.9);
- same-game teammates through the measured correlation (Gaussian copula), three or four
  players through a head-to-head matrix and P(top of the set), Out and bye players listed but
  kept off the verdict, and Questionable/Doubtful with how often that designation has meant a
  missed game.

### The model (`weekly-startsit-v1`, candidate `wc1_quantile_gbm_conformal_v1`)

Frozen in `src/ffdraft/weekly/frozen.py` before any evidence existed (commit `4f62112`),
configuration hash `692c1886548cde7f`:

- **target** — next-game fantasy points given an appearance (a stats row or an offensive
  snap), per position × scoring preset;
- **features** — the rest-of-season snapshot's features at the cutoff, plus the game
  (sportsbook total, team margin, implied team points, home, rest advantage, roof) and the
  opposing defence's allowed points to the position, point-in-time and shrunk toward the
  league over 4 games;
- **fit** — LightGBM quantile boosters at 0.05…0.95, monotone rearrangement, and
  split-conformal offsets from the last training season;
- **explanation** — grouped TreeSHAP into seven feature families plus baseline, calibration
  and rearrangement, which sum to the published median;
- **the injury report is not an input.** The target is points given that he plays, and a
  designation changes what a manager should do more than what a player scores once active. It
  is printed beside the projection with its measured appearance rate.

### Evidence (rule `weekly_promotion_v1`, frozen before evidence)

Baselines B0 season rate, B1 last-three form, B2 shrunk rate × implied team total (the strong
one: it already reads Vegas). Pairs are every same-position pair in each week's decision pool
(QB 24, RB 48, WR 60, TE 24), all three presets.

| | pinball | pair accuracy | pair Brier | P10–P90 cover |
|---|---|---|---|---|
| development 2020–2024, candidate | 1.1086 | 0.6592 | 0.2109 | 0.808 |
| development, best baseline (B2) | 1.3086 | 0.6362 | 0.2324 | 0.810 |
| **sealed 2025, candidate** | **1.0970** | **0.6656** | **0.2072** | **0.803** |
| sealed 2025, best baseline (B2) | 1.3161 | 0.6454 | 0.2279 | 0.812 |

Accuracy gain over B2, week-clustered bootstrap 95%: development +0.0230 [0.0189, 0.0272]
over 79 weeks; holdout +0.0202 [0.0094, 0.0327] over 16 weeks. The candidate wins pinball in
all five development folds. Both verdicts PASS.

### The holdout was scored twice, and why

It was consumed once (commit `7c4d528`). Afterwards, fitting the production model twice gave
different boosters from identical inputs. The cause was Polars' parallel float group-by in the
opponent reading, whose ~1e-15 order dependence moved LightGBM bin boundaries. The sums are now
integer hundredths, exact in any order: two dataset builds compare equal, and two production
fits give identical booster digests. The development and holdout reports were then regenerated
once from the committed code, with that reason recorded in the holdout report's authorization
block. No rule, threshold, parameter or feature changed; the largest moves are in the third
decimal (holdout P10–P90 coverage 0.804 → 0.803), and the verdicts are unchanged. No decision
depended on the second scoring.

### Published measurements (production fit, 2017–2025)

Margin uncertainty σ by slot (PPR) about 31.4 points: out-of-fold residual variance summed
over a standard lineup, not assumed. Same-game correlation from PIT ranks: QB–WR ρ 0.319,
QB–TE 0.267, RB–RB −0.098, opponents 0.029. Designation appearance rates: Questionable 64.1%
of 3,497 reports, Doubtful 1.25% of 400, Out 0.08% of 2,640. League startable thresholds by
league size, preset and position. All travel on the build metadata; the page computes nothing
it could not print a source for.

### Consequences

- `weekly_projections.json` (record contract 1.0) joins the in-season bundle as an optional
  artifact: withheld with a warning, never a gate, and never costing a board. `daily-refresh.yml`
  surfaces its count in the run summary and fails a build that writes it and does not package
  it (OPERATIONS §2.2, §16.5, §16.7).
- The forbidden-feature guard refuses the weekly line features under their weekly names too.
  No upstream package imports `ffdraft.weekly`, and the Opportunity and ROS records carry no
  weekly field (`tests/leakage/test_weekly_firewall.py`).
- The TypeScript arithmetic is held to a Python-written golden vector: P(A>B) to 1e-12, win
  probability to 1e-6.
- The Start/Sit view is lazy-loaded, so draft-season readers do not download it.
- **A game without a posted line is not projected.** Found while writing the model card:
  all 155,634 training rows carried a total and spread, so the boosters never learned the
  missing case, and LightGBM routes a missing value exactly as 0.0. A game with no posted line
  would have been projected as a zero-point total (receiver medians about 0.7 points low on
  the 2025 rows, measured) with nothing on the page to say so. Such a player is published as
  `game_state: lines_pending`: the game and the opponent reading, no distribution and no
  drivers, and he is listed but kept off any verdict. `weekly.record_shape` enforces the
  shape, and `test_the_committed_model_reads_a_missing_line_as_zero` pins the reason, so a
  refit that learns the missing case fails a test and the rule can be revisited. Imputing a
  line was rejected: it would be inventing a market number.
- **Found on the live 2026 week-4 build (2026-09-30).** The first live run with the weekly
  layer marked the DAL @ HOU game `lines_pending` although both lines were posted: Houston's
  retractable roof is recorded only after kickoff, and the first version of the rule required
  every game-context input. The build's gate passed, but the standalone validator refused the
  records ("lines pending but both lines are posted"), which in `daily-refresh.yml` would have
  blocked the deploy of every board. Two fixes: `lines_pending` now keys on the three line
  inputs only (a missing roof or rest difference reads as open air or equal rest, ordinary
  values), with an unannounced roof first taking the stadium's recorded state from its latest
  earlier home game; and `build-ros` now runs the validator's own weekly rules before staging,
  withholding only the weekly artifact (`ros.weekly_projections_invalid`, a warning) if they
  fail. Neither change touches a training row: every historical roof is recorded.

### Not done

Weather (no forward-looking source), in-game injury risk, and a lineup optimiser across all
slots. The last is the natural next step: it reuses these distributions and the measured
correlations unchanged.

## ADR-097 — Names, teams, surfaced values and the median on the in-season boards

**Status:** accepted, 2026-09-30 (the owner's instruction for existing features: "verify
everything, assume nothing"). Drafted as ADR-096 and renumbered with ADR-096 above.

### Evidence, from the live 2026 week-3 build

1. **Names.** An in-season arrival has no preseason block, so no preseason name, and the ROS
   board printed `str(None)`: four players, 32 rows, displayed as "None" in the table, the card,
   search and the CSV. A schema cannot see it, because "None" is a valid non-empty string.
2. **Teams.** `team_to_date` is the last team a player *played* for, so a player who had not
   appeared had none: 69 rows per preset, 17 of them on an active roster.
3. **Surfaced Opportunity rows were invented.** A player surfaced from beyond the published
   depth had `ros_position_rank` fall through `or 1` to his position's number one, and his VORP
   and uncertainty were 0.0. That is better than every negative-VORP player the board *did*
   publish.
4. **The Opportunity Board drew the mean beside a median rank.** The ROS rank orders by median
   VORP (`ranking_statistic`), but the Opportunity Board's value column and chart used expected
   (mean) VORP, so a bar could contradict the rank order printed beside it.

### Decision

1. `fill_published_identity` fills a missing name from this season's latest weekly row, then
   the current roster, then nflverse's player master, and falls back to the player id. It fills
   a missing team only when the roster places the player on exactly one club. Annotation only:
   the one team-derived model input stays exactly as the snapshot had it.
2. `surfaced_values` copies a surfaced player's values from the untruncated board the model
   valued him on, and raises `SurfacedValueMissing` rather than defaulting.
3. The Opportunity record carries `ros_vorp_p50` (contract 1.1), and the board draws and sorts
   by it ("ROS value · median"). The mean stays in the export.
4. New validator checks: `artifact.placeholder_display_name` (critical, every artifact),
   `artifact.id_as_display_name` (warning), and `opportunity.surfaced_row_outranks_the_board`
   (critical: a surfaced row must sit below the published depth on fair rank, position rank and
   median VORP).

### Verification

Negative control, re-run 2026-09-30 on the unfixed live week-3 artifacts (build
`2026w03-intrinsic-ros-v1-20260930T105314Z`) by calling the checks directly, because the
contract bump alone already fails those files at the schema: `artifact.placeholder_display_name`
is critical on all three artifacts that carry names (`ros_tiers`, `inseason_opportunity`,
`player_usage`, the same four player ids), and `opportunity.surfaced_row_outranks_the_board`
reports all 72 surfaced rows (for example "QB1 is inside the published QB1-29"). The median
clause cannot fire on those files because they predate `ros_vorp_p50`; the unit tests cover it.
Unit tests also pin the fill order, the single-club rule, the untouched model column,
fail-closed surfaced values and every placeholder spelling.

## ADR-098 — Serve the board in slices: a hashed manifest, per-block files, card shards, and payload budgets

**Status:** accepted, 2026-09-30. The owner asked for the site to survive a "Reddit hug of
death" while staying on GitHub Pages — no Cloudflare, no other host, no backend, no
serverless — for a 1–2 day burst of 60,000–80,000 readers visiting once or twice, then about
1,000 readers a day. No product feature, model, value, rank, tier or displayed number changes.

### Evidence: how Pages serves this site (measured, not assumed)

Measured from a GitHub-hosted runner against the live site with `scripts/pages_probe.mjs`
(`live-smoke.yml`, `probe_only`), runs 36776435211 and 36777661295; the sandbox cannot reach
`*.github.io`. docs/OPERATIONS.md section 17 holds the full record.

| fact | observed |
|---|---|
| compression | **gzip only**, even for `Accept-Encoding: br, gzip`; never brotli |
| gzip level | **zlib level 5**: re-compressing the served JSON at level 5 reproduces `Content-Length` to the byte on eight files |
| compressed types | HTML, JS, CSS, JSON, CSV, ICO. Not PNG or WOFF2 |
| `Cache-Control` | `max-age=600` on every file, data and hashed assets alike; no `immutable` |
| validators | weak `ETag: W/"<mtime hex>-<size hex>"` and `Last-Modified`; **both are the deploy time for every file** (all 30 probed files: `Wed, 30 Sep 2026 17:51:45 GMT`) |
| conditional requests | `If-None-Match` and `If-Modified-Since` answer **304** with an empty body |
| CDN | Fastly (`via: 1.1 varnish`, `x-served-by: cache-…`), `access-control-allow-origin: *` |
| rate limiting | 40 parallel GETs from one client: 40 × 200 |
| documented limits | published site ≤ 1 GB; **soft 100 GB/month bandwidth**; soft 10 builds/hour (not for Actions deploys); rate limits may answer 429 (GitHub Pages limits page) |

The fourth row decides the design: **every deploy invalidates every cached file**, because a
file's ETag is its deploy-time mtime, not its content. The daily refresh deploys every day, so
HTTP caching alone makes every returning reader re-download everything every day, whether or
not a byte changed. A content-addressed URL does not fix this by itself (the URL is the same,
the ETag is new); what fixes it is a copy the page keeps itself.

### Evidence: what a visit cost (real 2026 week-4 artifacts, the same bytes the site served)

The served JSON was captured from the probe run (xz, base64, in the log; checksum-verified) and
built locally with the pre-change code (`828622b`). `verify-budget.mjs` measured it exactly as
it measures the new layout (Chromium, Pages-like server, bytes counted at the server):

* a cold visit: **2,816 kB** in **21 requests**, of which **2,499 kB** is data — all fourteen
  artifacts, whatever view is open, fetched as `loadBundle → loadInSeason`, about seven
  sequential round trips;
* every other tab adds almost nothing (Start/Sit +7.9 kB, a card +0 kB), because everything is
  already downloaded;
* every deploy: the full 2,816 kB again.

The biggest files were `ros_tiers` (574 kB), `arbitrage` (421 kB), `inseason_opportunity`
(390 kB), `tiers` (344 kB), `market_trend_series` (271 kB); the nine-block artifacts carry nine
league × scoring blocks of which a reader sees one, and `display_name` was the costliest field
of both big in-season files. Of the prompt's figures, the only correction is that the
arbitrage/market-series/behaviour trio measures **0.71 MB** at Pages' level, inside its bound.

### Decision

1. **Slices.** `ffdraft package-site-data` (`src/ffdraft/artifacts/serving.py`) derives, from the
   artifacts and nothing else, a served layout under `data/serve/`: per-block files for the
   nine-block artifacts, per-scoring files for the weekly layer, whole files for the small ones,
   column-major, with per-file constants lifted into a header, uniform nested objects flattened
   to leaf columns, `display_name` resolved through one player dictionary, and build identity
   (`build_id`) restored from the manifest so an unchanged slice keeps its name across builds.
2. **The Opportunity join.** A row of the Opportunity slice whose copied fields equal the ROS
   row of the same block and player serves them once, from the ROS slice; any row that differs in
   any of them serves its own. The `cross_artifact.intrinsic_firewall` check still runs on the
   full artifacts, unchanged, and the slice validator proves every joined value equals the
   Opportunity artifact's own — so the firewall holds for what the page shows, not only for
   what is published.
3. **Card shards.** One file per block and bucket of 64 players (FNV-1a of `player_id`) holds
   every per-player record a card reads. Card-only artifacts (`projections`,
   `market_trend_series`, portraits, the weekly series) are never downloaded by a board. Two
   small per-block/whole families carry only the fields a card's cohort strips read
   (`inseason_opportunity_cohort`, `player_usage_cohort`).
4. **The manifest** (`data/manifest.json`) is the one fixed URL: every served file by the first
   16 hex digits of its SHA-256, each source envelope without records, and both metadata objects
   inline, so one request decides the mode, the refusals and the degradations.
5. **Derived, never a second source of truth.** `validate-artifacts` re-derives the whole layout
   from the artifacts, requires every served file and the manifest byte-identical to it, then
   decodes every table with an independent decoder and requires each record to serialize exactly
   as its source record does; `--require-serving` makes a missing manifest critical. The browser
   decoder is pinned to the Python encoder by a golden test over files the encoder wrote.
6. **The full artifacts stay.** They are the contract the validator, `verify:board`, the
   cross-artifact firewall checks, the CSV exports and every downstream consumer read; the page
   no longer fetches them. They cost site size (about 40 MB of a 1 GB limit), not bandwidth.
   Old URLs keep working.
7. **Lazy, parallel loading.** The page fetches the manifest with `cache: "no-cache"`, then only
   the keys the open mode, view, block and card need (`requiredKeys` in `web/src/data/store.ts`),
   all in parallel: two data round trips instead of seven. Indexes are built from exactly the
   open view's keys, so a card's shard arriving never re-renders the board under the reader's
   pointer. URL state is unchanged.
8. **Repeat visits: the Cache API, no service worker.** A hashed file is immutable, so the page
   keeps a verified copy in the Cache API and serves a later request for the same hash without
   the network. Every byte used, from network or cache, is checked against its hash; a mismatch
   drops the copy (cache) or fails the request (network). Only a manifest read with `no-cache`
   decides which hashes are current, so no file from an older deploy can be shown after a newer
   manifest has been read; `verify-budget.mjs` proves it by renaming a player in a redeploy
   while the reader holds the old files. A **service worker was rejected**: it would save only
   the shell's re-download after a deploy (~224 kB per daily reader, ~6.7 GB/month) at the cost
   of a component that can outlive the deploy it came from, which is exactly the failure this
   decision must not be able to have.
9. **The shell.** Each font family's latin file is split into a core (the characters the page
   prints) and a rest (the remainder of the original range), both clamped to the declared
   400–700 weight axis; `unicode-range` downloads the rest only for a page that prints one of its
   characters, in the same family (72 → 42 kB). The logo is served at 2× and 3× (75 → 10 kB,
   18 kB on a 3× screen). **Source maps are not deployed**: the repository is public so they
   hide nothing, but they were 2.3 MB of every upload that only an open devtools panel requests;
   `VITE_SOURCEMAP=1` builds them locally. `scripts/make_web_assets.py` derives all of it from
   the committed sources.
10. **No rounding.** The build already publishes model floats at ≤ 4 decimals; the only
    full-precision fields are two Opportunity shares (`snap_share_last3`, `target_share_last3`,
    printed as whole percentages). Rounding them would change the view's CSV export, which writes
    the value itself, and could create ties inside a cohort strip's percentile. Every budget is
    met without it, so the policy is **published precision, preserved exactly** (docs/DATA_CONTRACTS.md
    section 21.6), and the validator's byte-exact decode enforces it.
11. **Budgets, gated.** `web/tests/e2e/verify-budget.mjs` measures in Chromium against a server that
    behaves like Pages (`static-server.mjs` Pages mode: gzip-5, mtime ETags, 304s; `max-age=0`
    so a return visit revalidates at once), counting bytes at the server. CI gates it on a
    **size model** (`scripts/size_model.py`, `config/size-model.json`: the golden records cloned to
    the production board's counts, perturbed at published precision, packaged by the production
    packager) — no production data is committed. The daily refresh measures the real build with
    the same script and reports it in the summary without blocking a correct board.

### Measurements, before and after (real week-4 build, same method)

| scenario | before | after | budget |
|---|---:|---:|---:|
| first visit, in-season default — total | 2,816 kB | **285 kB** | ≤ 450 |
| first visit — data | 2,499 kB | **60 kB** | ≤ 150 |
| first visit — requests | 21 | **10** | |
| first visit, draft board (`?mode=draft`) | 2,816 kB | 284 kB | |
| then opening Start/Sit adds | 7.9 kB | **34 kB** | ≤ 60 |
| opening a player card adds | 0 | **20 kB** (worst shard 24 kB) | ≤ 30 |
| opening the Opportunity Board adds | 0 | 81 kB | |
| repeat visit, same deploy | 0 | **0** | ≈ 0 |
| next visit after a deploy of unchanged data | 2,816 kB | **240 kB** (shell 224 + manifest 16; data files 0) | |

The size model measured 285.6 / 61.1 / 35.5 / 20.4 kB on the same four budgeted rows (within
1–5% of the real build, on the high side). Served layout: 622 files, manifest 16 kB, one ROS
block 33 kB, one weekly scoring block 26 kB, player dictionary 12 kB, largest card shard 13 kB.
Node's zlib compresses about 1% tighter than Pages at level 5; every budget keeps at least
19% headroom (the worst card shard, 24.3 of 30 kB).

### Scenario math, redone

Assumptions, stated so they can be argued with: an in-season week; a *typical* session is the
first visit, Start/Sit and two cards (285 + 34 + 40 = **359 kB**); a *heavy* one adds a third card
and the Opportunity Board and Pick of the Week (**466 kB**); a second visit on the same deploy
costs ~0, and one after a deploy costs about a first visit again (shell 224 kB plus whatever data
changed, bounded by a heavy session). Before, any session cost 2.82 MB.

| | before | after |
|---|---:|---:|
| burst, low: 60,000 readers × 1 typical visit | 169 GB | **22 GB** |
| burst, high: 80,000 × 2 heavy visits, both after a deploy | 451 GB | **75 GB** |
| steady state: 1,000 readers/day × 30 days, each after a daily deploy (shell 224 + manifest 16 + changed ROS block 33 + Start/Sit 34 + 2 cards 40) | 85 GB/month | **10.4 GB/month** |

The burst fits inside one month's soft limit even at its high end, and the steady state uses a
tenth of it. Requests per first visit halve (21 → 10), which matters for the undocumented rate
limit more than bytes do.

### Consequences and risks

* The first production refresh on this code is the live proof; the local rehearsal ran
  `package-site-data`, `validate-artifacts --require-serving`, the build, `verify:board`
  (0 failures: 507 Opportunity rows, 554 Start/Sit rows, cards, Pick of the Week, arbitrage with
  trends) and `verify:budget` on the real week-4 bytes.
* A deploy that lands while a page is open can leave that page's manifest naming files the new
  deploy removed. The page says so and offers a reload; it never mixes two deploys.
* Weekly usage series grow through the season (3 weeks today); the card path has 6 kB of
  headroom on the real board, and the daily summary will show it shrinking before it binds.
* The size model is only as good as its counts. `config/size-model.json` records when they were
  measured; re-measure with the probe when the board's shape changes.

## ADR-099 — The game-day context layer, weekly-startsit-v2 in shadow, and "why this week"

**Status:** accepted, 2026-10-01. The freeze below was committed before any model-comparison
evidence about v2 existed; the development result is appended under **Evidence** by a later
commit, and the prospective result by a later session. The owner asked for weekly start/sit
projections that react to the things that move a player's week (weather, his offence's
health, the opposing defence's health) and explain themselves in plain English, ceiling
included.
**Amends:** ADR-096's clause that the injury report is not a model input: it is now a
*candidate* input of a *shadow* model (v2), never of v1, and never of anything upstream.

### What stays fixed

* **One-way flow.** The intrinsic and rest-of-season models never read any input named
  here. `tests/leakage/test_weekly_firewall.py` and the forbidden-feature guard
  (`ffdraft.features.guard`) refuse every v2 feature name upstream; only the weekly package
  imports the game-day modules.
* **v1 stays in production** (`weekly-startsit-v1`, hash `692c1886548cde7f`, unchanged) until
  v2 is promoted by the rule below. Until then v2, if development selects it, is fitted and
  served in **shadow**: predicted beside v1 into a private record the page never reads.

### Sources (docs/DATA_SOURCES.md §20; `config/source-registry.yaml`)

Probed on a runner on 2026-10-01 (the sandbox's egress policy denies every host involved),
evidence under `docs/source-probes/2026-10-01/`:

* **NWS** (`nws_api`, U.S. venues): `/points/{lat},{lon}` → `forecastGridData` and
  `forecastHourly`. Grid layers carry `uom` and ISO-8601 valid intervals; `updateTime` is the
  issue time. Open data, free for any purpose; a User-Agent is required; the rate limit is
  unpublished.
* **Open-Meteo** (`open_meteo`, non-U.S. venues): the free API, **non-commercial only**,
  under 10,000 calls a day, CC BY 4.0 with attribution. It is also the forecast archive:
  the Previous Runs API (fixed 1–7 day lead, most models from January 2024) and the
  Historical Forecast API (first hours of each run, from 2021/2022). ERA5 reanalysis is
  historical *actual* weather and is used for comparison only, never as a forecast.
* **The venue registry** `config/venues.yaml` (`venues_v2`): 45 buildings with stable ids,
  the schedule ids and stadium names that resolve to each (name first, then id, within the
  seasons it was in use; zero or two matches resolve to nothing), Wikidata P625 coordinates
  and a **fixed roof type** with provenance. `venues_v1` left the Melbourne Cricket Ground and
  the Stade de France `unverified`; `venues_v2` makes both `open` on the roof documents
  (amendment below). An `unverified` venue fails closed: no roof type, no weather. Venue type is not roof state: a
  retractable roof's state is announced only on game day, and an earlier closed-roof game is
  never taken as evidence for this one.
* **The injury report** (nflverse `load_injuries`). The point-in-time probe that
  `injuries_in_season_only` asked for: 2017–2024 rows carry `date_modified`; 24 of 44,356 were
  last modified after their team's kickoff. 2025 and 2026 carry no timestamp, so their
  pregame values are unverified; two captures of the 2026 file 1.5 hours apart were
  byte-identical. From this ADR every production refresh retains a capture
  (`gameday/nflverse_injuries`, per-week and per-row content digests) and
  `ffdraft injury-pit-report` compares captures row by row, so a revision is detected
  prospectively rather than assumed away.
* **Starters** come from snap counts, not depth charts (whose schema changed in 2025,
  ADR-015): `lagged_starters_v1` takes, per team and group, the top players by mean snap share
  over the team's last three games through the cutoff (a missed game counts as zero), with a
  0.30 floor. Out and Doubtful are confirmed absences; Questionable is uncertain and counted
  apart. A team whose report carries no game status yet is unknown (`null`), not healthy.

### The decision cutoff (`last_refresh_before_kickoff_v1`)

Every input is aligned to one instant: the last production refresh whose build finished
before the game kicked off. Lines are the schedule's at the refresh; the injury report is the
file at the refresh; the forecast is the newest capture at or before the refresh, valid at the
kickoff hour and at most 12 hours old; starters use snaps through the cutoff week. Game-day
inactives (about 90 minutes before kickoff) are not known at any refresh and are not inputs.

### Train/serve parity for weather (`weather_training_parity_v1`)

Training cannot read a forecast for 2017–2025: nobody archived NWS's at kickoff. Training
reads the game book's recorded kickoff weather and maps it to what a forecast would have said:
`F = a + b·A + e`, fitted on the day-before Open-Meteo forecast (Previous Runs API) against
the recorded value for 289 open-air games of 2024–2025 (`scripts/weather_error_model.py`,
`config/weather-forecast-error-v1.json`): wind `a = 1.96, b = 0.78`, residual SD 2.7 mph;
temperature `a = −1.60, b = 1.02`, residual SD 3.4 °F; `e` drawn from the measured residuals
by a hash of the game id. Recorded precipitation becomes "expected" with the measured hit
rate 0.50 (9 of 18; Wilson 95% 0.29–0.71) and false-alarm rate 0.037 (10 of 271) of a
short-lead probability ≥ 50%. The serving forecast is at most ~14 hours old at the refresh
before the latest kickoff, so day-before error bounds serving error from above. Differences
from the serving provider are recorded, not hidden: the archive is Open-Meteo's model blend,
serving in the U.S. is NWS's gridded forecast; the archive's precipitation indicator is a
short-lead probability, serving's is NWS's PoP. Retractable and dome games carry no weather
at training and at serving alike; every input missing at serve time is tested
(`tests/unit/test_weekly_gameday_inputs.py`, `tests/unit/test_weekly_forecast.py`) to be
`null`, which LightGBM routes as missing, never zero.

### weekly-startsit-v2, frozen (`src/ffdraft/weekly/frozen_v2.py`)

* **Families** added to v1's features unchanged: `weather` (roof type code, wind, temperature,
  precipitation expected), `lineup` (lagged OL starters out and questionable, QB out, recent
  target and carry shares vacated by ruled-out teammates, target share held by questionable
  ones), `defense` (lagged starting CBs, safeties and DL out; DBs and DL questionable).
* **Variants:** `v1` (refitted per fold), `v1+weather`, `v1+lineup`, `v1+defense`,
  `v1+weather+lineup+defense`. **Baselines:** v1, B0, B1, B2 (ADR-096).
* **Development folds:** 2020–2024, v1's folds, rows and decision pools. **2025** is
  previously examined evidence (v1's sealed season, consumed by ADR-096): scored, printed,
  decides nothing.
* **Family selection** (`weekly_family_selection_v1`): a family is selected when, against v1,
  its pooled macro pinball is lower, the week-clustered bootstrap 95% interval of the
  row-level difference is above zero, it wins at least four of five folds, and the pairwise
  decision is not worse beyond 0.002 accuracy or 0.001 Brier. Two or more selected must pass
  as a union, else the single best. None selected: **v2 is rejected at development**, no
  artifact is fitted, and each family's measured value is reported.
* **Promotion** (`weekly_promotion_v2`): the development clauses of `weekly_promotion_v1`
  against B0–B2 and the selection clauses against v1, then the **prospective holdout**: 2026
  games kicking off after the freeze, for which a production refresh retained before kickoff a
  shadow record carrying v1's and v2's quantiles and every v2 input with its retrieval time;
  never backfilled. Minimum evidence: 8 complete weeks, 6,000 scored rows, 40,000 pairs. At
  most two looks (99%, then 95% after the last scored week), unlocked by
  `PROSPECTIVE-WEEKLY-V2-2026` and taken on schedule (amendment below). Outcomes: **promote** (pinball below v1 with the interval
  above zero, P10–P90 coverage 0.75–0.85, Brier and accuracy not worse), **reject** (interval
  entirely below zero, coverage outside 0.70–0.90, or Brier worse by more than 0.005), or
  **insufficient evidence** (anything else, including a minimum not met). Insufficient
  evidence is not a rejection. Changing anything frozen is `weekly-startsit-v3`.

### "Why this week" (`typical_week_shapley_v1`, `ffdraft.weekly.explain`)

* **The reference** is his *typical week*: the same model, the same player row, with the
  game-specific inputs replaced by a deterministic, pregame-only background of at most four
  weighted reference games — home and away at even weight (scaled by his team's indoor share
  of completed home games), his team's mean lines over its completed games shrunk toward the
  league by three games (the league itself when the team has none: the limited-history
  fallback), equal rest, and a league-average opposing defence.
* **The account** at the floor (P10), median (P50) and ceiling (P90) is exact weighted
  baseline Shapley over the game groups (lines, venue, rest, roof, opponent):
  `typical + Σ terms + calibration + rearrangement = published quantile`, closed at two
  decimals, with calibration zero by construction (both sides carry the same conformal offset)
  and rearrangement the change from monotone sorting.
* **The page** shows a numeric chip only for a group whose published term at that exact
  quantile is at least 0.05 points, and its words come from published fields; every other
  fact (forecast, roof state, who is listed) is context **without points**, because v1 does
  not read it. Direction is spelled in words and a sign, colour only repeats it, and the page
  says that a term is a model attribution, not a measured cause.

### Serving and operations

The context (`weekly_context.json`, schema `weekly_game_context` 1.0) and the explanation
(`weekly_projection` 1.1) are packaged by the ADR-098 serving layer like every other field:
content-addressed slices, the Start/Sit requirement set, card shards, hash verification and
lazy loading. Forecasts and the injury report are captured each refresh into the private store
under `gameday/`; inference re-runs on new information without retraining (the news-reactive
slots in docs/OPERATIONS.md §16.8); build-ros withholds only the weekly artifacts when their
records fail validation.

### Evidence

Development run 2026-10-01 18:29 UTC, on the frozen code (`f62f849`), 155,634 rows, folds
2020–2024 (`docs/experiments/weekly-startsit-v2/experiment.{json,md}`):

| | Δ pinball (v1 − v1+f) | week-clustered 95% interval | fold wins | Δ pair accuracy | Δ pair Brier | selected |
|---|---|---|---|---|---|---|
| weather at kickoff | −0.00002 | [−0.00072, 0.00078] | 3/5 | +0.00032 | −0.00007 | no |
| **his offence's health** | **+0.00371** | **[0.00303, 0.00524]** | **5/5** | **+0.00144** | **−0.00070** | **yes** |
| opposing defence's health | +0.00003 | [−0.00035, 0.00047] | 2/5 | −0.00035 | +0.00007 | no |

* **v1 refitted per fold reproduces v1's committed development report exactly** (macro
  pinball 1.1086, pairwise accuracy 0.6592, Brier 0.2109, P10–P90 coverage 0.808), so every
  family is measured against the real v1.
* **v2 is v1 + `lineup`** (one family selected, so no union test): pooled pinball 1.1049,
  accuracy 0.6606, Brier 0.2102, coverage 0.808. It passes every `weekly_promotion_v1`
  development clause against B0–B2. The gain is concentrated where a teammate's absence moves
  volume: RB pinball 1.0786 → 1.0699, WR 1.0214 → 1.0180, TE 0.6992 → 0.6974, QB
  1.6353 → 1.6344. On the 35% of rows where the family has something to say (a starting
  lineman or the quarterback out, or ≥ 10% of targets / 20% of carries vacated), pinball is
  1.0286 → 1.0217.
* **Weather and the opposing defence's health show no value beyond noise** over a model that
  already reads the sportsbook total and spread. On the 12% of rows with wind of at least
  15 mph, a freezing kickoff or expected precipitation, pinball is unchanged (0.9877 both).
  They are not in v2, and the page publishes them as context without points. The owner's
  example (wind and rain lowering a receiver's week) is therefore a *published fact* on the
  page, not a model adjustment: the evidence did not support one.
* **2025, previously examined (decides nothing):** v1 + lineup 1.0941 vs v1 1.0970; accuracy
  0.6672 vs 0.6656; Brier 0.2064 vs 0.2072; coverage 0.800 — consistent with development.
* **Shadow artifact:** fitted on 2017–2025 (`models/shadow/weekly-startsit-v2`, 84 boosters,
  configuration `24933c290a50a74c`). Two fits give byte-identical boosters. The card is
  `models/cards/weekly-startsit-v2.{md,json}`.

**Status: implementation complete; prospective validation pending.** v1 stays in production.
v2 runs in shadow from the first production refresh on this code. The 2026 games that kick
off after that refresh are its holdout, judged by `weekly_promotion_v2` once 8 complete weeks,
6,000 rows and 40,000 pairs are retained. Until then the result is *insufficient evidence*,
which is not a rejection.

### Amendment (2026-10-01, before the first production refresh): roof labels, scheduled looks

Nothing frozen changes: no family, threshold, interval level, minimum or outcome rule. Two
things a reviewer found after the evidence commit are fixed, and one operation is automated.

**1. nflverse's roof label is wrong for three open-air games abroad.** The 2026 schedule files
the Melbourne Cricket Ground (week 1, still `dome` after the game, beside a recorded 57 °F
and 4 mph wind), the Stade de France (week 7) and the Allianz Arena (week 10) as `dome`. v1
reads its roof from the schedule, so it treated the first as indoors and would have treated
the other two the same way. In Munich's case the page would also have shown an outdoor
forecast beside v1's "Indoors (roof closed)" points, and no check caught it.

* **Evidence.** A `roofs` phase of the runner probe records whole roof paragraphs
  (`docs/source-probes/2026-10-01/weather/roof_documents.json`). The first probe's
  300-character lines had cut the Stade de France's paragraph at "It was designed to easily
  p…". Both venues are `open` in `venues_v2` (docs/DATA_SOURCES.md §20.1); every quotation in
  their provenance is checked against the documents verbatim by test.
* **The rule** (`ffdraft.weekly.venues.published_roof`). Where a game's venue has a verified
  fixed roof (`open` or `dome`) that the schedule contradicts or omits, the venue's label is
  what `team_matchups.roof` and the projection's `game.roof` publish and what v1 reads at
  serving (`game_indoors`). A retractable, unverified or unresolved venue keeps the schedule's
  value. `weekly_context`'s `roof.recorded` stays the schedule's own value, so the correction
  is visible.
* **Training is untouched.** v1's training passes no registry. The rule changes no 2017–2025
  value: all 247 recorded (stadium-season, roof) values at fixed-roof venues agree, by test,
  and a scan of every 2017–2026 regular-season game finds exactly the three games above. So
  serving now reads what v1 was trained to read: open-air international games were recorded
  `outdoors`. v1 and the v2 shadow get the same input, so the prospective comparison stays
  paired.
* **The check** `weekly_context.roof_agreement` fails a build whose projection reads a roof
  other than the venue's verified fixed one, or whose two copies of that value differ.

**2. The prospective looks are taken by a scheduled job** (`weekly-v2-prospective.yml`,
`prospective_looks_v1`, docs/OPERATIONS.md §16.9). The first version left both looks to a
person running a command with the token. That risked a look taken late, early or twice, and
nothing in the code stopped a second "first" look on more data.

* Every Wednesday the job counts the holdout against the minimum and writes the progress to
  the run summary.
* **The first look** is taken when the minimum evidence is first met and the season is not
  over.
* **The final look** is taken once every week of the fantasy horizon is complete, unless the
  first look was decisive. The first look's 99% level is an interim boundary: a `promote` or
  `reject` there ends the evaluation, and `insufficient_evidence` leaves it to the final look.
  The frozen text said "at most two" without saying whether a decisive first look ends it;
  this is the standard group-sequential reading, and it changes no threshold. A minimum first
  met only after the season is over is the final look alone.
* **A complete week** (`outcomes_complete_v1`): every game kicked off more than six hours ago,
  **and** nflverse's weekly stats and snap counts both carry rows for every team that played.
  An appearance is a stats row or a snap, so a week read before its snap counts land would
  silently drop zero-point appearances.
* **The ledger.** Every look is recorded in the private store (`gameday/weekly_v2_look`) with
  the exact rows it judged, before its verdict is shown. A look already recorded is never
  taken again, by the job or by hand; two records of one look refuse. The workflow sends the
  command's output to a file, pushes the record, and only then writes the summary and opens an
  issue. If the push fails, nobody has seen the verdict, so a later retake is not a second
  look.
* **Promotion is still a reviewed change.** A `promote` verdict opens an issue; serving v2,
  its card and v1's retirement are made by a person. Only this workflow holds the look token,
  by test; v1's final-holdout token is still held by none.

## ADR-100 — The Trade tab: comparable rest-of-season value first, the reader's preference second

**Status:** accepted, 2026-10-02. Written and committed before the engine that implements it.
The owner asked for an in-season trade target tool: offer one to three players, pick *ROS
value*, *Highest ceiling* or *Highest floor*, and explore ranked incoming packages of one to
three players. Evidence for the approximations below is appended under **Evidence** by the
commit that measures it.
**Relies on:** ADR-071 (rostered-depth replacement), ADR-076 (long-absence disclosure),
ADR-088 (Pick of the Week's eligibility precedent), ADR-096 (decision-layer tools may read any
useful published data), ADR-098 (served slices, `requiredKeys`, budgets).

### What stays fixed

* **Nothing upstream reads this.** The tool is a pure browser computation over the published
  `ros_tiers` slice of one block. No model, artifact, rank, tier, value or serving file
  changes; `intrinsic-ros-v1` and both weekly models are untouched, and v2 stays in shadow.
* **No new source and no market.** There is no current trade-price source: FantasyCalc is
  `disabled` (ADR-013) and draft ADP is a draft-time price, not a trade price, so neither is
  read. Every number is model-only. If a permitted market source is ever added, a
  market-informed comparison must be a separate, labelled mode.
* **One build, one block, one cutoff.** Every number in one search comes from the
  `ros_tiers/<league>.<scoring>` slice of the loaded build: one `build_id`, one
  `through_week`, the reader's scoring and league-size presets. Players are joined by
  canonical `player_id` only.
* **What a result is.** A *model-based target*: a combination of assets whose published
  rest-of-season value falls in a band around what the reader offers. Its players may belong
  to different managers. The tool knows no rosters, no trade prices and nobody's willingness
  to trade. It publishes no acceptance probability, no fairness verdict, no lineup gain and no
  championship odds, and says so once beside the results.

### 1. Units and the horizon

* **Value** is `ros_expected_vorp`: expected fantasy points above the rostered-depth
  replacement level (the best player nobody rosters, ADR-071), summed over the remaining
  scored weeks. It is the cross-position currency. Raw points would systematically favour
  quarterbacks, so **projected points** (`ros_expected_points`) are shown only as supporting
  information and always labelled *pts*, never *value*.
* **The horizon** is weeks `through_week + 1` to `through_week + remaining_horizon_weeks`,
  from the record (`remaining_horizon_weeks` is written on every production row). The
  versioned scoring contract (`fantasy_horizon`, DATA_CONTRACTS §5) fixes the last scored
  week at 17 from 2021 and excludes NFL week 18; `season_state_v1`'s three-week fantasy
  postseason puts weeks 15–17 inside it. The page states the horizon, that weeks 15–17 are
  included, and that there is **no playoff-only projection**; it never scales a season total
  to a fraction. A record whose horizon disagrees with the contract is shown with its own
  horizon, never the contract's.
* **Floor and ceiling** are the published `ros_vorp_p10` and `ros_vorp_p90`: the 10th and
  90th percentiles of a player's *total* remaining value, from the same 10,000 simulated
  seasons as the expectation. They are not weekly consistency and not a single game's upside.

### 2. Eligibility (`trade_eligibility_v1`)

An **incoming** candidate must:

1. have a record in the block with finite `ros_expected_vorp`, `ros_expected_points` and
   five finite, non-decreasing VORP quantiles — otherwise it is **unpriced** (missing stays
   missing; nothing is imputed);
2. not be one of the outgoing players;
3. have `ros_expected_vorp > 0` — at or below zero the model says he is no better than the
   waiver wire under `rostered_depth` (ADR-088 gate 6, same reasoning);
4. not carry `long_absence` — the model's ordering inside that cohort is near random
   (Spearman 0.311 against 0.797, ADR-076), so it must not lead recommendations on stale
   optimism;
5. carry no severe roster code: `RES`, `INA`, `PUP`, `NFI`, `SUS`, `CUT`, `RET` — the set
   ADR-088 and the board's badge already treat as "cannot take the field".

The rest-of-season model reads **no injury or practice report** (ADR-070). The tool does not
read the weekly report either: a player listed Out *this week* is not zeroed for the remaining
season, because a one-week designation says nothing verified about weeks after it. Status and
long absence are used only for eligibility, are annotations everywhere else, and never change
a value. Every positive-value player excluded by rules 4–5 (and any unpriced one) is listed
on the tab with the reason, so a reader can see who is not a target and why.

An **outgoing** player only needs a record in the block. A long-absence or reserve player can
be offered; his card carries the same disclosure as on the board. A link naming an id the
block does not hold is shown as *not on this board* and contributes nothing.

### 3. Comparable value first (`trade_band_v1`)

* `V_out = Σ ros_expected_vorp` over the outgoing players, **including** negative members — a
  below-replacement player lowers what the package is worth, and is never clamped to zero.
* **`V_out ≤ 0`**: there is no search. The page says the package is at or below replacement
  and that nothing is generated from it; adding a positive-value player is the way forward.
  No percentage of a nonpositive number is ever computed, so there is no division by zero and
  no infinite percentage.
* **The band** is `[V_out·(1 − r), V_out·(1 + r)]`, bounds inclusive, with `r` the reader's
  *value range*: ±10%, ±20% (default), ±35% or ±50%. ±20% is a **UX default**, not a measured
  trade-market rule: wide enough that a 1-for-2 can be found for most starters on a real
  board, narrow enough that every result is plausibly the same order of value. Differences
  are always printed signed, in value points, and a match is never called *fair*.
* **The band is anchored on expected value under every preset.** Switching to *Highest
  ceiling* re-ranks the same comparable pool; it never redefines what the outgoing players
  are worth.
* **Anti-padding (`member_share_v1`).** In a package of two or three, every member must carry
  at least **15%** of the package's expected value (`v_i ≥ 0.15·V_in`), and every member is
  already strictly positive (rule 3). A near-zero or negative filler can therefore never move
  a package into the band, and the ranking objectives below never reward a member that adds
  nothing. 15% is a UX constant: it admits a second asset worth a flex start and refuses a
  throw-in. There is **no consolidation premium**: asset values are summed as expectations,
  and the page shows what the sum hides — the roster spots the shape needs or frees, and each
  side's best single asset — so "three backups for one starter" is visible as exactly that.
  Without the reader's roster, an aggregate is labelled *asset value*, never usable lineup
  points.
* **The shape** is the reader's: give `g ∈ {1,2,3}`, receive `k ∈ {1,2,3}`, independently
  (all nine shapes), printed as `Give g · Receive k`. Roster spots: `k − g` needed when
  positive, freed when negative.
* **Composition** is a multiset of `k` slots, each `QB`, `RB`, `WR`, `TE` or `any`
  (default all `any`, so cross-position packages are the default). A package matches when,
  for every position, the slots that name it are no more than its members at that position.

### 4. Preference second: objectives and ranking

For a package `S` of `k` players and the outgoing package `O`:

| preset | objective `f(S)` | compared as |
|---|---|---|
| ROS value | `E[S] = Σ ros_expected_vorp` (exact: expectations add) | `f(S) − V_out` |
| Highest ceiling | `Q90(S)`, the 90th percentile of the package's total remaining value | `Q90(S) − Q90(O)` |
| Highest floor | `Q10(S)` | `Q10(S) − Q10(O)` |

The comparable pool is ranked by `f(S)` descending, then `E[S]` descending, then the
package's best single expected value descending, then the canonical key (member ids sorted
and joined) ascending. Ranks, percentiles and tier numbers are never summed; projected points
are summed only as an expectation and only as supporting text.

### 5. Package floor and ceiling (`ros_package_quantiles_v1`)

Individual P10s and P90s do not add. A **single** player's floor and ceiling are his published
values, exactly. For **two or three** players, the browser reconstructs each marginal and
combines them:

1. **Marginal** (`ros_marginal_pwl_v1`): the piecewise-linear quantile function through
   `(0.10, p10)`, `(0.25, p25)`, `(0.50, p50)`, `(0.75, p75)`, `(0.90, p90)`, with knots at
   `u = 0` and `u = 1` placed by a **tail factor `t = 1.56`**:
   `Q(0) = p10 − t·(p25 − p10)` and `Q(1) = p90 + t·(p90 − p75)`. 1.56 is not fitted: it is
   the factor at which a linear tail beyond the 10th (90th) percentile has a Gaussian's
   conditional tail mean: `(2·φ(z)/0.1 − 2z) / (z − z₀.₇₅) = 1.5597` with `z = 1.2816`,
   `z₀.₇₅ = 0.6745`. A prototype on
   synthetic skewed players compared 1.0, 1.5 and 2.0 before this was written; 1.56 is the
   derivation, not the winner of that comparison.
2. **Mean matching**: the reconstruction's mean is moved to the published
   `ros_expected_vorp` by moving **one** tail knot — the upper one when the published mean is
   higher, the lower one otherwise — by `Δ / 0.05`. Moving a tail outward cannot break
   monotonicity, and it makes every reconstruction's mean exactly the published expectation,
   so the package mean is exactly `E[S]`.
3. **Dependence**: members are treated as **independent**. The production simulation draws
   every player's points from his own seeded stream (`mc_quantile_sampler_v1`), so points are
   independent by construction; the only cross-player dependence in VORP is the per-draw
   replacement level shared by players of one position. Next-game teammate correlations
   (ADR-096) describe one game, not a remaining season, and are **not** imported.
4. **Combination**: cumulants of independent variables add. Each marginal's mean, variance and
   third central moment are computed in closed form from its linear segments; the package's
   `κ₁, κ₂, κ₃` are their sums, and the quantile is the one-term Cornish–Fisher expansion
   `Q_p ≈ κ₁ + √κ₂ · (z_p + (z_p² − 1)·γ/6)` with `γ = κ₃/κ₂^{3/2}` clamped to `±2` (inside
   the range where the expansion is monotone between the 10th and 90th percentiles; the clamp
   is recorded as part of the rule). No random numbers: the result is a pure function of the
   published fields.
5. **Labelling**: a two- or three-player floor or ceiling is printed with `~` and described as
   approximate. Its calibration is **not** inherited from the marginal calibration and is not
   claimed.

### 6. Search (`trade_search_v1`)

Exact, not sampled. Eligible players are sorted by expected value (descending, id ascending).
Pairs and triples are generated in that order with each member's index after the previous one
(so each package appears once, as a set), and the next member's admissible values form a
contiguous range found by binary search: within the band given the members so far, at most
the previous member's value, and at least the member-share floor. A loop breaks as soon as the
largest completion can no longer reach the band's lower bound. The cost is the number of
**qualifying** packages plus `O(n²)` index work, never every triple. A package containing an
outgoing player, a duplicate player, or a permutation of another cannot be generated. Every
generated package satisfies count, composition, band and share by construction and is
re-checked. The engine keeps the best **200** by the ranking above (`POOL_CAP`) and counts
all qualifying packages; a safety cap of 4,000,000 visited packages marks a result
`truncated` rather than running unbounded (never reached on a production-sized board in the
measurements below).

### 7. Exploration (`trade_explore_v1`)

* **Dealing order.** The ranked pool is re-ordered so different leading assets come first:
  each package's *lead* is its highest-value member, and packages are stable-sorted by how
  many better-ranked packages share their lead, then by rank. The first five dealt are the
  best package of the five best leads, not one star with five interchangeable fillers.
* **Five suggestions** are dealt from the start of that order. **Swap** replaces one slot
  with the next undealt package. **More targets** replaces all five. Anything swapped out has
  been dealt and is not dealt again in this search; when the order is used up the tab says so
  and offers the explicit ways to broaden. Fewer than five are shown when fewer qualify;
  nothing is padded.
* **Keep** moves a package to a shelf of at most three and deals a replacement into its slot.
  A kept package is stored by its members' ids and stays through any control or build change
  until it becomes invalid; it is then still shown, with the reason (not on this board, no
  longer eligible, outside the band, wrong count or composition, includes an outgoing player).
* **Reset** clears the dealt state and the kept shelf and returns to the first five.
* **Changing any control** (outgoing players, preset, receive count, value range, composition)
  re-deals from the start; the kept shelf is re-checked.

### 8. URL state

All shareable, defaults omitted, fixed order, normalised on parse (ADR-084 conventions):
`give` (outgoing GSIS ids, order kept, ≤ 3, duplicates and malformed ids dropped), `goal`
(`ceiling` | `floor`; default ROS value), `get` (2 | 3; default 1), `range` (10 | 35 | 50;
default 20), `comp` (k slots in canonical order, `qb.rb.wr.te` before `any`; a slot count
that differs from `get` is dropped), `keep` (≤ 3 packages, `_`-separated, members
`.`-separated), and the exploration: `shown` (dealt-order indices of the five slots), `dealt`
(how many have been dealt) and `stamp` (eight hex digits of FNV-1a over the build id, block and
every search input). A stamp that does not match the current build and inputs means the
exploration was made on another board: the tab re-deals from the start and says why. Unrelated
parameters are kept; every user action pushes a history entry, so Back undoes a swap. Which
panel is expanded is local, never in the URL.

### 9. Serving and payload

The tab needs `ros_tiers/<block>` and nothing else — the slice the default in-season view has
already loaded — so opening it costs only its lazily loaded code. A missing or incompatible
`ros_tiers` slice disables this tab's content alone; every other board is unaffected. A new
budget, **Trade adds ≤ 25 kB** after the default in-season view, joins the ADR-098 gate; no
existing budget changes.

### Consequences

* A manager gets ranked, explorable asset combinations in the shape and value range they
  chose, with every number traceable to a published field or to the rule above.
* Three limitations are stated on the tab and in the Data view: results are not offers;
  multi-player floors and ceilings are approximate and assume independence; aggregate asset
  value is not lineup value.

### Evidence (appended after implementation, 2026-10-02)

Nothing in the rule above was changed by what follows.

**Package floor and ceiling against the production draw loop.** `scripts/trade_package_fixture.py`
draws a synthetic 300-player league (gamma-per-game scores over a binomial count of remaining
games, independent per player) through `simulate_vorp` with `allocate_with_bench` on
`redraft-12`, 4,000 draws, publishes each player's fields rounded as production rounds them, and
records the true P10/P90 of 160 pairs and 160 triples from the joint draws — and from draws
shuffled per member, to isolate independence. `web/tests/trade.test.ts` holds the engine to it;
`tests/unit/test_trade_package_fixture.py` regenerates it byte for byte.

| | mean \|err\| P10 | mean \|err\| P90 | max \|err\| | mean width | summed P90s instead |
|---|---|---|---|---|---|
| pairs | 0.97 | 0.71 | 4.43 | 94.8 | 18.7 |
| triples | 1.20 | 0.98 | 5.50 | 116.7 | 40.3 |

The independent-draw truth gives nearly the same errors (pairs 0.97/0.67, triples 1.21/0.90),
so the shared replacement level costs little; P10 carries a ~−1 bias. Ceiling order agrees with
the draws on > 97% of package pairs. Single players reproduce their published values exactly.
This is approximation evidence on a synthetic league, not calibration of real outcomes.

**Search.** On 4 seeded universes × 3 outgoing counts × 3 receive counts × 3–4 compositions ×
3 presets × 3 ranges (> 400 queries), the pruned search returns exactly brute force's qualifying
count and top 200, in order: recall 100%. With more than 200 qualifying, the kept 200 are brute
force's best 200.

**Interaction cost** (`web/tests/e2e/measure-trade.mjs`, Pixel 7 viewport, CPU throttled 4×,
500 ROS rows a block with production-shaped values, 30 scenarios: five outgoing sets × receive
1–3 × ±20/±50%): worst engine search 75 ms (88,179 qualifying triples), worst preset click to
paint 131 ms, swap 97 ms, More targets 138 ms — all under the 200 ms target, so no worker. A
pathological board where all 500 players are above replacement on a gentle slope yields 3.7M
qualifying triples in about 120 ms unthrottled (≈ 0.5 s at 4×); the 4M visit cap bounds it,
and a real board's ~170–220 positive players keep it far below.

**Payload** (size model, `verify:budget`): Trade adds 11.0 kB (its chunk; 0 B data) against the
new 25 kB budget; every older budget unchanged (first visit 294.8 kB / 61.6 kB data, Start/Sit
54.9 kB, card 23.6 kB, repeat 0 B, redeploy 0 B). The entry bundle grew 2.6 kB gzip.

**Rendered checks.** `capture-trade.mjs` at 1440/820/390/320: no horizontal overflow, no clipped
or ellipsised number (a first version cut the 320px readout cells; fixed before commit by
moving each difference under its number), and the active tab fully inside the row on every
in-season tab. Two defects found by the existing suites and fixed: revealing the active tab with
`scrollIntoView` moved Chrome's sequential-focus starting point, so a fresh page's first Tab
skipped the skip link (the row is now scrolled by hand, only when the tab is out of view); and
at 480–559px the six tabs overflowed by 16px with the full "Opportunity" (the short label now
applies below 560px, so every width from 360px fits one row). `verify:board` on the in-season
fixture checks every rendered package's value
against the summed artifact bytes, band, count and eligibility (5 packages, 0 failures).

## ADR-101 — Availability governs what is recommended, never a number

**Status:** accepted, 2026-10-02 (housekeeping and public-launch readiness pass).
**Amends:** ADR-043 ("annotation only" → "never a model input"), ADR-088 gate 5 and ADR-100 §2
(the roster-code lists are replaced by one policy). **Relies on:** ADR-070/076 (the ROS model
reads no injury information), ADR-096 (decision layers may read any useful published data),
ADR-098 (served slices, `requiredKeys`).

### Context

A reader in October would see De'Von Achane — placed on injured reserve after a reported
season-ending ACL tear (NFL.com, ESPN) — as a playable Start/Sit choice with an upcoming
median of 10.8 points and no designation, and as ROS rank 35 with his full pre-injury value.
The production build of 2026-10-02 carried the evidence: nflverse `RES`, Sleeper `Inactive` /
`IR` / "Knee - ACL" / "Surgery". Nothing read it: Start/Sit honoured only the official report's
`Out` (and players on IR are not on the report), and Trade and Pick of the Week each kept their
own roster-code list. Breece Hall, ruled out week to week with a quadriceps injury, was `Out` in
Sleeper while the week-4 official report had no game status yet; Start/Sit treated him as
playable. Neither feed can say "season-ending": `RES` and `IR` are the same for two weeks and
for the year.

### Decision

1. **One policy module**, `web/src/data/availability.ts`, reads every piece of evidence the
   open view holds — the status record (`player_status`, joined by canonical `player_id`), the
   board's roster code, the official report on the weekly record, and a reviewed override — and
   returns two readings: **this week** (`available | questionable | doubtful | out |
   unavailable | uncertain`) and **the remaining season** (`available | caution |
   unavailable_now | season_over | uncertain`), with a chip, a headline and the evidence in
   words. Roster codes and injury designations stay distinct; only verified aliases are
   normalised (`IR`/`Injured Reserve`, `PUP`/`Physically Unable to Perform`, `NFI`/`Non Football
   Injury`, `Sus`/`Suspended`, `Q`, `D`, `O`).
2. **Precedence.** Retired, or a reviewed season-ending override corroborated by a reserve-list
   reading → season over. A reserve list in either feed → unavailable now, return uncertain,
   unless the other feed affirmatively clears him (a conflict). Released → unavailable now.
   Otherwise the worst game designation across the official report and Sleeper governs, both
   are shown when they disagree. `INA` alone → uncertain this week. No designation, a current
   Sleeper record and an active code → available. A missing record, a feed refusal, a record
   more than 48 hours older than the build, or another season's record → **uncertain, never
   healthy**. The status record's roster code is preferred over the board's (it carries an
   observation time); the board's is the fallback. Build ids are not compared: the draft and
   ROS builds differ by minutes, and freshness is measured by `observed_at_utc` against the
   decision build's time.
3. **Season-ending is recorded, not inferred.** `config/availability-overrides.yaml` holds
   reviewed entries — canonical id, season, `horizon: season`, a neutral summary, https sources,
   reviewer, review date and expiry — loaded strictly (`ffdraft.status.overrides`). An entry
   rides the player's status record as `availability_override` (contract 1.1, additive) and is
   honoured only while a feed still shows a reserve list; if both feeds clear him, the page says
   the sources disagree. No news scraping, no diagnosis, no inference from IR.
4. **What each surface does.**

   | Reading | Start/Sit | Pick of the Week | ROS board | Trade |
   |---|---|---|---|---|
   | Season over | unavailable; excluded from the verdict | never | held back from the default ranking; `unavail=1` or a search shows him, labelled | never a target; as your side, no search ("no trade value to match") |
   | Reserve / released | unavailable; excluded; muted | never | listed, muted, "unavailable now — return date unknown" | excluded unless "Include players expected back" (`ret=1`); as your side, searched with a warning |
   | Out this week | excluded; "OUT"; muted, sorted below choices | never | listed with a warning | still a target, marked; your side warns |
   | Doubtful | excluded from the default verdict; numbers shown "assume he plays" | never | warning | target, marked; your side warns |
   | Questionable | comparable; verdict says "If active" | allowed | caution chip | target, marked |
   | Uncertain | comparable, "?" with the reason | allowed (not inactive/conflict) | "?" chip | target; your side warns |
   | Available | normal | normal | normal | normal |

   `long_absence` stays a Trade exclusion except under the opt-in. The opt-in and `unavail` are
   URL state; the opt-in is part of the Trade exploration stamp (appended only when on, so
   every earlier stamp still verifies), and kept or shared packages are re-checked and name the
   member and reason when they no longer qualify.
5. **Nothing is renumbered or rescaled.** Ranks, projections, VORP quantiles, tiers and
   calibration figures are published as the models computed them; the ROS column is described
   as the model's rank and a held-back player leaves a gap the board explains. No conditional
   score is multiplied by an appearance rate, and no ROS total is scaled by a guessed recovery
   fraction. The Start/Sit week-board position rank is a display rank among players who can
   play; a sidelined player shows "—".
6. **Delivery.** A compact served family, `player_availability/all` (season, id, codes,
   designation, body part, observation time, flags, override — about 3.4 kB gzip on the
   2026-10-02 board, against 10.3 kB for the whole status slice), is loaded with every
   in-season view when a ROS bundle exists. After the draft anchor the status population is
   every rostered QB/RB/WR/TE (practice squad, released and retired excepted) plus any override
   id, because in-season views name players the draft board never did (53 of 500 ROS rows had
   no status row on 2026-10-02). **Only the status artifact widens**: portraits
   (`player_headshots`) stay the tier board's players, which the cross-artifact gate requires.

**Amendment (2026-10-03).** The first production refresh on this code (daily-refresh run
37069228948) failed closed at `validate-artifacts`: `run_current_build` fed the widened list to
both the status and the portrait builders, so 122 portraits named players off the tier board
(`cross_artifact.headshot_player_not_in_tiers`) and the previous site kept serving. The two
populations are now separate variables, and `tests/integration/test_current_build.py` runs a
post-anchor build with a rostered off-board player (it failed on the old code). The fixture
builds had all been timestamped before the anchor, so no local gate had exercised the widened
path. The run's own artifacts, with portraits restricted as the fix does, pass
`validate-artifacts --require-serving`, `verify:board` and the payload report.

### Consequences

* No model, artifact number, holdout or calibration changes; weekly v2 stays in shadow. The
  status artifact moves to 1.1 (additive) and gains a CSV projection for the override.
* A reviewed entry is owner-maintained data with an expiry; a stale one fails safe (ignored once
  either feed clears the player, ignored after expiry). The first entry (Achane, 2026) was
  verified against NFL.com and ESPN on 2026-10-02 and is marked for the owner to confirm.
* Limitations stay published: Sleeper may lead or lag the official report; a status captured
  once a day can be up to a day old at a news-reactive refresh; a reserve list says nothing
  about when a player returns, and the ROS value of a returning player is the model's, which
  does not know either.


## ADR-102 — Unsigned and newly signed players stay identifiable: employment is evidence, not a roster file

**Status:** accepted, 2026-10-06. **Amends:** ADR-101 (status population; the availability
policy gains two readings), ADR-055 (the player-master supplement's `last_season` filter is
documented as a draft-market scope rule, not evidence of retirement). **Relies on:** ADR-011
and ADR-019 (nflverse-first Sleeper join, fail-closed identity), ADR-063/ADR-097 (surfacing
beyond the depth copies the model's own values), PR #58 (portraits stay the tier board's).

### Context — the trace

The owner reported Tyreek Hill and Joe Mixon missing in season. Their records on 2026-10-06:

| | Hill (`00-0033040`, Sleeper 3321) | Mixon (`00-0033897`, Sleeper 4018) |
|---|---|---|
| nflverse player master | MIA, `RES`, `last_season` 2025 | HOU, `RSN`, `last_season` 2025 |
| 2025 roster | MIA `RES` (week 18), with `sleeper_id` | HOU `RES` (week 20), with `sleeper_id` |
| 2026 roster (file modified 2026-10-06 14:11 UTC) | absent | absent |
| Sleeper player map (fetched 2026-10-06) | team null, `Active` | team `SEA`, `Active` (news 2026-10-05) |
| Reporting | released by Miami in February; unsigned (CBS, NFL.com) | agreed to join Seattle's practice squad 2026-10-05, pending a physical (CBS, PFT, Yahoo) |
| Sleeper 24h adds (2026-10-06) | 660,496 (5th), drops 52,880 | 323,459 (10th) |

Neither was absent at source or dropped by a normalization in the in-season path. Both were in
the preseason universe (prior-season roster basis) and on the draft `tiers` board (flag
`no_current_roster_entry`). In season:

1. **First exclusion — the ROS publication depth** (value-based, legitimate). Hill's
   rest-of-season value is beyond the published depth in all nine blocks; Mixon's in eight
   (published once, redraft-14 PPR, rank 496, team null).
2. **The rescue that should have applied failed at a join.** Both clear the trending-add
   surface rule by three orders of magnitude, but every annotation-side registry —
   behaviour (`_opportunity`, `_behavior_series`), status (`_annotation_registry`) — was built
   from `load_rosters(2026)` alone, which omits both. Their Sleeper ids resolved to nobody:
   Hill never surfaced; Mixon's one row printed `add_count: 0`.
3. **Status:** both were in ADR-101's `status_players` (they are on the tier board), but
   `registry.get()` returned `None` for each and the builder skipped them silently.
4. **Team:** Mixon's Seattle signing reached nothing; and for a player released *during* a
   season, `team_to_date` (his last club) was the published team and the weekly layer's
   `coalesce(current_team, team_to_date)` would have handed him that club's next game.
5. `NflversePlayersAdapter`'s `last_season < season` filter only scopes the draft-market
   supplement; its comment equating it with retirement was wrong and is corrected. ADR-101's
   DEV/CUT/RET exclusion did not apply (neither had a 2026 roster row at all).

### Decision

Four questions, answered separately (`src/ffdraft/status/employment.py`):

* **Catalog membership / identity** — `identity_spine`: this season's roster plus last
  season's roster for players the current one omits, with `team`, `status` and depth nulled.
  A historical crosswalk verifies *who* a Sleeper record is; it never places him. A GSIS id
  naming two players in a prior roster is left out; a `sleeper_id` two canonical players claim
  is poisoned (ADR-019) — and the Sleeper status resolver and both behaviour joins now consult
  that poison (before, the last player iterated silently won).
* **Current employment** — `employment_evidence_v1`, in order: (1) the current-season roster
  with a code other than `CUT`/`RET` → signed, that club (a fresh Sleeper record naming another
  club or none is recorded as `employment_sources_disagree`, not acted on); (2) `RET` →
  retired; (3) off the roster or `CUT`: a Sleeper record no older than 48 hours at the build,
  joined nflverse-first and cross-checked → a club means *signed (Sleeper)*, no club with status
  `Active` means **unsigned**; (4) anything else — no record, a stale feed, `Inactive` with no
  club, an identity refusal — is **unknown**, never "FA". Never employment evidence: the
  player master's `latest_team`/`last_season`, a previous season's roster, the team at the
  anchor, the last club he appeared for.
* **Model coverage** — unchanged in meaning. A player with a model output keeps it, copied as
  ADR-097 requires. A verified off-roster player (unsigned, or signed on Sleeper evidence only)
  who clears the existing 500-add surface bar and has no board row gets an
  `inseason_opportunity` row with `model_coverage: "unprojected"` — identity, club, employment
  and behaviour, every `ros_*` value, both ranks and the tier null. The population is bounded by
  the feed's own request limit.
* **Decision eligibility** — the availability policy reads the employment reading: *unsigned*
  is "Unsigned free agent — speculative stash" (this week unavailable, rest of season
  unavailable now): never a Start/Sit verdict, Pick of the Week or trade target, even with the
  "expected back" opt-in; still listed, searchable, inspectable. A *Sleeper-only signing* is
  uncertain ("not yet on the official roster"), shows the new club, gets no weekly projection
  and is never featured. Nothing is renumbered or rescaled.

**Contracts.** `player_status` 1.2: `employment_status`, `employment_source`,
`employment_observed_at_utc`; `current_team` is the employing club or null, never a previous
club; the `player_availability` slice carries `current_team` and the employment fields.
`inseason_opportunity` 1.2: `employment_status`, `model_coverage`, nullable values on
unprojected rows only (validated both ways). The UI prints **FA** only on a verified-unsigned
reading; the Opportunity view lists unprojected rows in a separate "Not projected" table
(position and search apply; value filters cannot) whose names open the card, which says "No
rest-of-season projection" rather than showing a number.

**Populations.** After the draft anchor the status population adds the verified off-roster
players (211 unsigned and 5 Sleeper-only signings on 2026-10-06's sources). Portraits stay the
tier board's players (PR #58; `cross_artifact.headshot_player_not_in_tiers` untouched).

**Evidence precedence on refresh.** The same canonical id throughout: an unsigned player who
signs is "signed (Sleeper)" the first day Sleeper names a club, and "signed (roster)" once the
roster file lists him; the FA label and any previous club disappear by construction, and his
retained add/drop history is keyed by the same id.

### Verification on real data (2026-10-06 sources, this code)

A full `build-ros` on the live nflverse files and the day's Sleeper captures: Hill on the
Opportunity Board in all nine blocks, team null (FA), `unsigned`, 601,816 adds / 54,928 drops,
surfaced by `sleeper_trending_add` with the model's own beyond-depth values; Mixon in all nine,
team SEA, `signed` (Sleeper), 333,414 adds; 149 behaviour players matched. Employment over the
spine: 800 signed (5 on Sleeper only), 211 unsigned, 9 retired, 178 unknown, 35 roster/Sleeper
disagreements, 1 identity refusal.

### Consequences and limits

* No model, feature, training population, projection, VORP, rank, tier or calibration figure
  changes; the intrinsic firewall is untouched (employment is annotation and eligibility only;
  the structural import test still forbids `opportunity/` from importing `ffdraft.status`).
* Identity reaches back one season only. A veteran who spent all of the previous season off
  every roster cannot be identified and stays out (documented, not inferred by name).
* Sleeper is the only current source for a player off the roster file; when it is stale or
  missing, nobody off the roster is called unsigned, and they read as unknown.
* A Sleeper-only signing is shown with the new club before the official file confirms it; the
  policy keeps him out of every current-week decision until it does.

## ADR-103 — Drive breadth above expectation: one descriptive row per position, frozen before its evaluation

**Status:** accepted, 2026-10-06. Definition, window, exclusions, display minimums and the
evaluation plan below were frozen **after** the coverage inventory
(`docs/experiments/drive-breadth-2026-10-06/coverage.json`, which reads no outcome) and
**before** any outcome was computed. **Relies on:** ADR-091 (the signal layer is published
context, read by no model), ADR-025/ADR-069 (2025 is spent), ADR-098 (served slices).

### Context

The role rails say how much of the offense a player gets (snap, target, carry and air-yards
shares). They do not say whether that involvement recurs across possessions or clusters into a
few drives — a back who takes every snap of alternate series, a receiver whose targets come in
bunches, a tight end whose looks are all inside the 20. The owner asked for one position-aware
bonus reading that answers that, as a custom candidate rather than a claim of a proven or
unprecedented statistic.

### Decision — the definition (`drive_breadth_v1`)

For a completed appearance `g`: `n_d` eligible team slots in drive `d`, `N = Σ n_d`, `D` drives
with at least one slot, `K` the player's eligible opportunities, `A` drives holding at least one
of them, and `E = Σ_d [1 − C(N − n_d, K) / C(N, K)]` — the drives `K` opportunities would reach
placed uniformly at random among the game's `N` slots (an impossible combination is zero). This
is the rarefaction/occupancy expectation; Chao et al. and its binomial-coefficient correction
(*Diversity and Distributions*, 10.1111/ddi.13954 and 10.1111/ddi.70165) support the
mathematical structure only, not this football application.

Over the latest **four** completed appearances: `breadth_gap_pp = 100 · Σ(A − E) / Σ D`, with
the reference computed per game before summing. Positive: involvement reached more drives than
the reference; negative: it clustered. Neither sign is good or bad fantasy value.

**Positional variants** (player opportunity → the team slots it is one of):

| Position | Player opportunities | Eligible team slots |
|---|---|---|
| QB | rush attempts, scrambles included | every eligible offensive scrimmage play |
| RB | carries + targets | every carry and target that went to a running back (season-roster position) |
| WR | targets | every identified target |
| TE | targets snapped outside the red zone (`yardline_100 > 20`) | every identified target snapped outside the red zone |

**Eligible play:** regular season, `play_type` `pass` or `run`, with a possession team and a
`fixed_drive`. Excluded: kneels, spikes, two-point attempts, aborted snaps, special-teams plays,
deleted plays; `no_play` rows (a penalty that wiped out the snap) are not plays, while a play
that stands with a penalty on it is. A sack is a QB slot and never a target; a scramble is a
run by the quarterback; a lateral credits the original rusher or targeted receiver; a pass with
no identified receiver is a target slot for nobody. A player the season roster does not place
at a position is never an RB slot (25 plays a season in 2020–2024).

**Appearances:** a stats row or an offensive snap (ADR-091), snaps bridged by the roster's own
`pfr_id`. Every drive of his team's game with an eligible slot is in his denominator, including
drives he never touched: this is team-opportunity breadth, not route participation and not
proof he was on the field. A bye or a missed game is a missing observation, never a zero-role
game. Zero opportunities in a game he played contribute `D` drives and nothing reached.

**Edges:** `K = 0` gives `E = A = 0`; `K = 1` gives `E = A = 1` (a gap of exactly zero —
uninformative, and why the opportunity minimum exists); saturation (`E = D`) is measured and
almost never occurs (RB: 4–16 games a season, none elsewhere).

**Display minimums (provisional display rule, not established reliability):** at least three
appearances, twenty eligible drives and six player opportunities in the window. Below them the
row says which minimum is missing and shows no number — never a zero that reads as average.
Coverage under the rule, 2020–2024: QB 47–54%, RB 66–68%, WR 59–62%, TE 40–43% of windows.

**The reference is not zero for every position.** Coverage showed the RB variant centred near
−5 pp (2024 median −5.8): backs rotate by series, so a back's carries and targets cluster by
construction. The published record therefore carries each position's distribution on the
current build (p25/p50/p75 of displayed values), and the card prints the player's reading
beside his position's median rather than against zero.

### Decision — the evaluation, predeclared

* **Seasons:** development 2020–2024 only. 2025 (spent sealed season) and 2026 (the season
  shown) are not read.
* **Rows:** every displayable window with a next appearance in the same season.
* **Outcome:** a *next-appearance opportunity drought* — his next appearance's opportunities
  below half the window's per-appearance mean (same positional definition).
* **Baseline:** logistic regression (standardised, L2, C = 1) on window volume (opportunities
  per appearance), window share (`ΣK / ΣN`) and the latest game's share minus the window's.
  **Candidate:** the same plus `breadth_gap_pp`. Fitted per position.
* **Chronology:** rolling origin — 2022 predicted from 2020–2021, 2023 from 2020–2022, 2024
  from 2020–2023. No tuning on any test season.
* **Primary metric:** pooled out-of-time log loss, candidate minus baseline, with a 95%
  player-season cluster bootstrap interval (1,000 replicates, seed 20261006). Brier and AUC per
  season are reported beside it, not decided on.
* **Rules, fixed now:**
  1. A variant is *published as descriptive context* only if, in the latest development season,
     at least 25% of windows meet the display minimums, its displayed interquartile range is at
     least 2 pp, and its Spearman correlation with window share and with window volume (pooled
     2020–2024) is below 0.8 in absolute value. A variant failing any of these is omitted, and
     the omission documented.
  2. **No predictive wording anywhere** unless that position's pooled interval lies entirely
     below zero. Even then the card stays descriptive; the Data view reports the measured result
     with its interval.
  3. Confounding is reported, not corrected: sensitivity to partial games, and correlation with
     the team's drives per game.

### Not used for anything else

No model reads it (`intrinsic`, `ros`, `weekly`), no ranking or blended score includes it, Pick
of the Week and the Trade search do not see it. It rides `player_usage` as an optional block and
its failure costs that block only.

### Results (appended after the evaluation ran; nothing above was changed)

`docs/experiments/drive-breadth-2026-10-06/` holds `coverage.json`, `evaluation.json`,
`confounding.json` and `examples.json`, regenerated by `ffdraft.signals.breadth_study`.

| Position | Windows (rows) | ρ with share / volume | Pooled Δ log loss (cand − base) | 95% CI | Rule 1 | Rule 2 |
|---|---|---|---|---|---|---|
| QB | 1,502 (935 tested) | −0.24 / −0.24 | +0.0023 | [−0.0002, +0.0050] | publish | no predictive wording |
| RB | 5,141 (3,109) | 0.04 / 0.01 | −0.0006 | [−0.0015, +0.0002] | publish | no predictive wording |
| WR | 7,349 (4,428) | 0.07 / 0.06 | −0.0003 | [−0.0014, +0.0006] | publish | no predictive wording |
| TE | 2,895 (1,756) | 0.01 / −0.00 | +0.0004 | [−0.0001, +0.0008] | publish | no predictive wording |

* **Distinct information: yes.** The gap is nearly uncorrelated with window share and volume
  (|ρ| ≤ 0.07 outside QB). Same-volume, same-share 2024 pairs differ by 13–23 pp: Davante
  Adams +11.7 vs Jaxon Smith-Njigba −9.0 (8.75 targets a game, 26% share, through week 9);
  Raheem Mostert +2.0 vs Chris Rodriguez Jr. −21.0 (5.75 RB opportunities, 21% share).
* **Incremental predictive value: none shown.** No position's interval lies below zero; QB and
  TE lean slightly worse, RB and WR slightly better, all within noise. Per-season AUC moves by
  at most 0.03. The reading is therefore published as description only, and the Data view
  prints this result.
* **Confounding (reported, not corrected).** RB: 61% of games are under half the snaps, and
  those cluster harder (mean per-game gap −8.7 vs −4.0 pp); lopsided scores cluster more
  (ρ = −0.15 with |margin|); the player explains 13% of per-game variance, the opponent 3%.
  QB: the opponent explains as much as the player (η² 0.078 vs 0.075) — rushing breadth is
  weakly a property of the quarterback. WR/TE: little confounding, but little stable player
  signal per game either (η² 4–5%). Drives per game do not move the windowed gap (|ρ| ≤ 0.05).
* **What it is not.** Not route participation or proof he was on the field, not script
  independence, coach trust or safety, and not a forecast. It is not in any model, ranking,
  blended score, Pick of the Week or the Trade search.

## ADR-104 — Drive breadth, revised: a week-by-week rail like its neighbours, and a quarterback variant about the quarterback

**Status:** accepted, 2026-10-06. Frozen **before** the revised evaluation below was run.
**Amends** ADR-103: replaces its QB variant and its card presentation. ADR-103's RB, WR and TE
definitions, exclusions, four-appearance window, display minimums and evaluation plan stand
unchanged. **Relies on:** ADR-091 (the rails, `role_change_v1`), ADR-098 (served slices).

### Context — what the owner saw on the production card

1. **The row did not read as a chart.** Every other rail in "Role, week by week" is a bar per
   week on one shared axis. The breadth row's middle column was a one-off scale — a zero line,
   a hollow median tick and a solid mark — that a reader could not identify, and the hollow tick
   rendered like a missing glyph.
2. **The headline was the abstraction, the fact was small print.** Jahmyr Gibbs read
   "+2.5 pp" with "36 of 36 drives" underneath: the striking fact (the ball on every drive) was
   the footnote, and the number was a difference from a random allocation.
3. **The QB variant made no sense at quarterback.** Rushing breadth is withheld for most pocket
   passers (Jared Goff: "fewer than 6 rush attempts (5)") and, where shown, ADR-103 measured it
   as weakly a property of the quarterback (opponent η² 0.078 vs player 0.075).

### Reliability inventory for the QB replacement (2024 development season, no outcome read)

Split-half reliability (odd vs even weeks) of per-quarterback drive rates, 33 quarterbacks with
at least four games in each half:

| Candidate (share of his team's drives …) | split-half r | spread across QBs (sd) |
|---|---|---|
| with a **designed run** by him (rush attempt, `qb_scramble = 0`) | **0.92** | 12.4 pts (Mahomes 0.7%, Love 3.7%, Hurts 47.2%) |
| with any run by him, scrambles included (ADR-103's variant, as a rate) | 0.85 | 14.4 pts |
| reaching the red zone | 0.26 | 5.8 pts |

Designed-run drives is chosen: it is the most stable trait, it separates a running quarterback
from a pocket passer at a glance, and the card's "Rush attempts" rail (scrambles included) does
not already say it. Red-zone drives is rejected: mostly game and offense noise, and an outcome
rather than a role.

### Decision — `drive_breadth_v2`

1. **QB:** player opportunities are his **designed runs** — rush attempts with `qb_scramble = 0`
   (kneels were already excluded). Eligible team slots are unchanged (every eligible scrimmage
   play); a scramble stays a slot and is nobody's opportunity under this variant. One column,
   `qb_scramble`, is added to what is read from `load_pbp`. Metric id `designed_runs` replaces
   `rushing`.
2. **RB, WR, TE:** unchanged (`backfield`, `targets`, `open_field_targets`).
3. **The card row is a rail like its neighbours** (UX_SPEC §6A.14):
   * one bar per week on the shared week axis: his **drive share** that game, `A / D` — the
     drives he got an opportunity on over the team's eligible drives — on the absolute 0–100%
     axis the share rails use; a bye, a missed game and a played game without play-by-play keep
     the rails' three absence marks;
   * a **notch** on each bar at `E / D`, the share the same count would reach placed at random
     — ADR-103's reference, per game, drawn where the bar can be compared with it;
   * the reading beside it is the rails' own: the latest appearance's drive share, the change
     under `role_change_v1`'s pooled rule (`Σ A / Σ D` over earlier appearances with `D > 0`,
     latest minus earlier, both at three decimals), and "from X · week N vs M earlier games";
   * one more line carries ADR-103's windowed gap in the card's change unit — "wks 1–4:
     −23 pts vs random" — only when the window clears the unchanged display minimums;
     otherwise it says which count is too small;
   * the position median is no longer printed on the card (it stays in the build metadata):
     it was needed only while the headline was the gap.
4. **Labels, per position, in the rails' form** (a noun and the reader's question): QB
   "Designed-run drives — Are runs called for him?"; RB "Drives with a touch — Every series, or
   a rotation?"; WR "Drives targeted — A target on every drive?"; TE "Drives targeted — Between
   the 20s, every drive?".
5. **Contract:** `player_usage` 1.2. `drive_breadth.method_version` is `drive_breadth_v2`; the
   block gains `weeks` (every played week at or before the cutoff with play-by-play: `week`,
   `eligible_drives`, `reached_drives`, `drive_share`, `expected_share`) and `change` (the
   `role_change_v1` shape). The validator checks every week's arithmetic and that the change is
   the difference of its own published halves.

### The revised evaluation, predeclared

* ADR-103's evaluation is re-run **unchanged in every rule** for the QB variant under v2: same
  seasons (2020–2024), same outcome (next-appearance drought of his designed runs), baseline,
  candidate, rolling origin, bootstrap and seed, and the same publication rules 1–3.
* RB, WR and TE are re-run as a regression check: their definitions did not change, so their
  coverage and evaluation must reproduce ADR-103's figures exactly.
* Rule 1 now governs **the windowed-gap line** only. A position failing it shows no gap line;
  its drive-share bars still publish, because a game's drive share is an exact count of drives
  and needs no minimum to be a fact.
* Reported beside it, with no rule attached: the Spearman correlation of a game's drive share
  with that game's opportunity share and volume, per position — how much the new headline
  repeats the share rails already on the card.

### Not used for anything else

Unchanged from ADR-103: no model, ranking, blended score, Pick of the Week or Trade search reads
any part of it.

### Results (appended after the revised evaluation ran; nothing above was changed)

`docs/experiments/drive-breadth-v2-2026-10-06/` holds the re-run. **Regression check: passed** —
every RB, WR and TE figure reproduces ADR-103's exactly; every difference is under `QB`.

**QB, designed-run variant:**

| Check | Result | Rule |
|---|---|---|
| Windows clearing the display minimums, 2024 | 19.4% (2020–2024: 17.9–25.4%) | rule 1 needs ≥ 25%: **fails** |
| Displayed IQR, 2024 | 3.9 pts | passes |
| Spearman with window share / volume | −0.22 / −0.22 | passes |
| Pooled Δ log loss (cand − base), 371 rows | +0.0014, 95% CI [−0.0021, +0.0052] | no incremental evidence |
| Opponent vs player η² of the per-game gap | 0.184 vs 0.084 | reported |

**Consequence, by the rule fixed above:** a quarterback's rail publishes his designed-run drive
share and its change, with **no notch and no gap line** — the notch is the same comparison drawn
per game. The block carries `compares_with_random: false` for QB, `true` for RB, WR and TE, and
the validator holds it to this. The designed-run share itself is a stable trait (split-half
r = 0.92) the card did not otherwise show.

**What the new headline repeats.** A game's drive share correlates 0.95–0.99 (Spearman) with
that game's opportunity share and volume at every position: the bar mostly restates volume. The
information the share rails do not carry is the bar's distance from its notch — the per-game
gap correlates at most 0.18 with share or volume. The card therefore keeps the notch and the
four-game line for RB, WR and TE; the bar is there so the row reads like its neighbours and
states a count a reader can check ("5 of 9 drives").

## ADR-105 — Season-to-date actuals beside rest-of-season value: one definition, one artifact, its own lane

**Status:** accepted, 2026-10-09. **Relies on:** ADR-071 (the RoS board's quantity), ADR-091
(the usage layer's appearance definition), ADR-098 (served slices and card shards), ADR-101
(availability governs eligibility, never a number), ADR-102 (unprojected players).

### Context

A manager reading the RoS board asks two questions the site answered only one of: *what is he
worth from here* (the model) and *what has he actually done* (the box score). The motivating
case, verified on a live `build-ros` of 2026-10-09 (cutoff week 4): Tyler Shough has 85.32
points in 4 games (21.33 per game) — **QB5** by season points in every preset, behind Allen,
Purdy, Young and Goff — and is **QB15** by rest-of-season value in Half-PPR (every league size),
QB13–QB14 in PPR and QB14 in Standard. The owner's "QB4 vs QB15" was approximately this. The board published `points_to_date` for its own rows and no rank;
any rank computed in the browser would have been a rank over the published depth, the search
box and the page — not over the league. A gap between the two orderings, unexplained, reads as
either a model error or a decline.

Two appearance definitions already existed: the RoS panel counts a game when nflverse writes a
weekly stats row (`games_to_date`, a model input), and the usage layer counts a stats row **or**
an offensive snap (`usage_signals_v1`). They differ on a snaps-only week — on the field, no
statistic, zero points.

### Decision — `season_actuals_v1`

1. **One computation, at build time** (`src/ffdraft/signals/actuals.py`), consumed by every
   surface: total points, games played, points per game and a positional season rank, per
   scoring preset.
   * **Points**: the scoring engine (`scoring_v1`) over nflverse weekly player rows, regular
     season, inside the fantasy horizon, weeks `1..through_week` — the board's own cutoff, so a
     Thursday game of the next week already in the upstream file is never mixed in.
   * **Games played**: a week with a weekly stats row **or** at least one offensive snap — the
     usage layer's definition, so the card's week strip and its games count agree. Byes and
     missed weeks are not games. The model's `games_to_date` (stats rows only) is **not
     changed**; the build metadata states the difference and the card prints it when it applies.
   * **Points per game**: points ÷ games; null with no appearances.
   * **Season rank**: competition rank (1, 2, 2, 4) of points, descending, among every player at
     the position with an appearance, per scoring preset. Points are rounded to 0.01 — exact for
     every declared rule — **before** ranking. League size is not an input.
2. **The population is the league.** Every QB/RB/WR/TE who appeared is ranked — and published —
   before any board's depth, model eligibility, availability, search, filter or page. An
   injured or unprojected player's points count. Position is the board's (RoS snapshot, then
   identity registry, then box score, then snap row), so QB4 and RB4 are separate standings on
   the basis the site prints. Ids are canonical `gsis:`; a traded player is one season; a snap
   row with no canonical id is excluded (fail closed) and counted.
3. **Three states, never merged.** Ranked; *no appearances* (a record with 0 games, 0 points,
   null rate and rank, published for every board player who has not played); *unavailable* (no
   record, or no artifact). A missing value never falls back to the model's to-date fields or to
   preseason numbers.
4. **Incomplete data withholds; it never shrinks.** Every scheduled team-week through the cutoff
   must appear in both the weekly rows and the snap counts. Otherwise no record is published,
   `ros_build_metadata.season_actuals.status` is `withheld` with the reason, and every surface
   prints actuals as unavailable — never ranks over a smaller population. A warning, not a
   critical: the boards are unaffected.
5. **Contract.** New artifact `season_actuals` (`season_actuals_record` 1.0, JSON + CSV), one
   record per player per scoring preset. New optional `ros_build_metadata.season_actuals` block:
   rule, status, cutoff and weeks, the definition sentences, the ranked population per position
   and source coverage. The validator re-derives every rank and rate from the artifact's own
   rows, checks the block against the artifact, and holds the boards to it: same points as
   `ros_tiers.points_to_date` (±0.0051), same position, games ≥ the model's stats-row games and
   equal to the usage layer's appearances, and a record for every board player.
6. **Exports.** `ros_tiers.csv` and `inseason_opportunity.csv` append four columns after their
   schema columns — `season_position_rank`, `season_points`, `season_games_played`,
   `season_points_per_game` — joined from `season_actuals.json` (empty when unpublished); one row
   per record, existing columns unchanged. The filtered exports append the same four names.
7. **Serving.** One `season_actuals/<scoring>` slice (no names; season ranks do not depend on
   league size). Required by the RoS, Opportunity and Start/Sit views and by every in-season
   card, so a direct link to any of them, or a card opened from one, has complete standings.
   Start/Sit additionally reads the league's `ros_tiers` block for the RoS positional rank.

### Decision — presentation

1. **RoS chart: a comparison lane, not the VORP axis.** Each RoS row gains a lane on its own
   labelled, logarithmic positional-rank scale (1 at the left; the end is the next round number
   past the deepest rank on the **whole published block**, so a mark never moves when the reader
   searches, filters or collapses). Square = RoS positional rank on the upper track, triangle =
   season rank on the lower track, a hairline between them; equal ranks stack, large gaps draw
   whole. Words beside it: `■ RoS QB15` / `▲ Szn QB4`. **In this variant only**, the value lane's
   median is a vertical tick, so the square means one thing; the draft board's glowing-square
   median is unchanged (the lane is opt-in on `TierBoard`). Tiers and ordering stay the model's.
2. **Tables.** `Szn rank`, `Total pts`, `Avg pts/g`, beside the RoS positional rank, identical
   in the RoS table, the Opportunity table (and its "Not projected" list, which shows genuine
   actuals beside "No RoS projection") and the Start/Sit week board. Positional ranks sort
   grouped by position; missing values sort last; default orderings are unchanged. Start/Sit's
   existing weekly rank is relabelled **Week rank** and kept; **RoS rank** is added beside the
   season columns, and on phones both ranks also print under the name.
3. **Card.** In the identity block — visible on a phone without opening a tab — two equal
   readouts, **RoS rank QB15** and **Season rank QB5**, with the scoring preset, the cutoff,
   the population ("of 53 QBs") and a neutral sentence: "RoS is 10 places below his
   season-to-date rank." (Shough, Half-PPR, week 4.) The hero overall rank is relabelled **ROS overall rank**. "Production
   so far" reads the actuals (games, total, rate, season rank) and the PaceRail's scored side is
   the actuals' rate; a short context box says what each rank measures, that different pace,
   expected remaining appearances and the model's wider history can make them differ, that the
   gap is not a fall over time or by itself a model error, and prints his two published rates.
   No player-specific cause is asserted, and the weekly "why this week" is not reused.

### Consequences

* No model, feature, training row, projection, VORP, rank, tier, calibration figure, Pick of
  the Week rule, trade search or availability decision changes. The rest-of-season model reads
  none of this.
* The card's cohort "Points per game" strip now places the actuals' rate among the board's
  same-position rows; with actuals unavailable it is absent rather than borrowed.
* A Tuesday refresh whose snap counts lag the weekly stats publishes no actuals for that build
  (stated on every surface) rather than a rank over fewer players.
* Measured on the live week-4 build: 53 QB, 123 RB, 200 WR and 122 TE ranked; 641 records per
  preset (143 of them board players with no appearance); 183 snaps-only appearances among the
  ranked players (the whole difference from the model's games count); 4 unbridged snap rows;
  `season_actuals/<scoring>` 4.7 kB gzip. Every board player's points equal
  `ros_tiers.points_to_date`, and every validator and `verify-real-build` check passed.
* On real data the lane's scale ends at 200 (the deepest WR season rank), so a quarterback-only
  view uses the left part of the lane; that is the price of coordinates that do not move with a
  filter, and every row prints both ranks in words.

### Amendment — 2026-10-09: card fit, a signed gap column, a sortable week board

Reviewed live after merge. Four corrections; no artifact, model or ordering changes.

1. **The headshot never gives way.** The wide rail is a fixed-height scrolling flex column,
   and flex items shrink by default. The portrait is the only one whose box is set by
   `aspect-ratio` rather than by text, so when the season readouts made an in-season rail
   overflow the 48rem dialog, the portrait absorbed it. On the live card, which also carries
   *Net adds*, it shrank to a ~50px strip. On the wide variant, the portrait is now the only
   item that yields, and only down to a 9rem floor, where `cover` still shows the whole face.
   Past the floor, the rail scrolls.
   * An in-season rail that carries the season tags has a **square** portrait and the tighter
     gaps of the narrow variants (wide variant only). At the dialog's full 48rem, the whole
     rail fits with the headshot square and the status line on screen; it does on the fixture
     with *Net adds*.
   * At 1280×720, both rails fit, with the headshot between its floor and its full size.
   * The draft rail keeps its 5:6 portrait.
2. **The phone sheet caps in `dvh`.** The sheet is anchored to the bottom edge with a `96vh`
   cap. On a phone, `vh` is the viewport with its toolbars hidden. Once the season readouts
   made the sheet reach its cap, its top (name, close control) sat under the address bar. The
   cap is now `96dvh`, with `vh` kept as the fallback; the desktop dialog's cap is the same.
3. **The two ranks are tags.** `■ ROS QB15` and `▲ SZN QB5` sit in the identity row in the
   `.detail-posrank` style (0.6rem, hairline, uppercase), replacing the row's bare RoS tag.
   * A screen reader hears "RoS rank QB15" and "Season rank QB5".
   * Under the row, one small line keeps the preset, the cutoff and the neutral sentence.
   * The population ("of 53 QBs who have appeared") moves to the season tag's title and to
     the context box.
4. **`RoS vs Szn`, a signed gap column**, sits between `Szn rank` and `Total pts` in the RoS
   table, the Opportunity table and the Start/Sit week board.
   * Its value is season rank minus RoS positional rank, in places. `+7` means RoS ranks him
     7 places higher than his production so far, the card's "7 places above"; Shough is `−10`.
   * The value is a dash when either rank is missing (no projection, no appearances, no
     actuals), never 0.
   * It sorts as one number across positions, largest first on the first click, with blanks
     last both ways. The sign and hidden words carry the meaning, not colour.
   * The filtered RoS and Opportunity exports append `ros_vs_season_places` after the four
     season columns. The full CSVs are unchanged: they carry both ranks.
   * The "Not projected" list has no RoS rank, so it has no gap column.
5. **Every Start/Sit week board column sorts**, the compare toggle aside.
   * Each heading is a button with `aria-sort` and the other tables' ▲/▼ mark.
   * Numbers read largest first. Ranks, names, kickoff time and "Opp. allows" (1st = most
     generous) read from the top.
   * P10–P90 sorts by the range's width, as the RoS table's interval column does.
   * Blanks (byes, missing ranks) sort last in either direction, and ties keep the
     "Order by" order.
   * On this-week columns, a player who cannot play this week (out, reserve list) sorts with
     the blanks, keeping the board's rule that he is not one of the choices. Season and RoS
     columns sort everyone by value.
   * The board is sorted **before** it is paged, so the first 40 rows of a sort are the top
     of the whole board.
   * An "Order by" choice, or the status line's "Back to … order", restores the board's own
     order. With no column clicked, the Startable or Median heading carries the mark when
     that is the order, and a click on it reverses that order.
   * Headings may wrap to two lines and cells pad 8px, as on the Opportunity Board. The range
     column takes a fifth of the width rather than a third.
   * From 1100 to 1439px, the range bar's floor is 7rem and the "of 32" after the opponent's
     rank (the same on every row) moves to screen-reader text.
   * The board therefore fits at 1280px with the new column and the sort marks, with at least
     32px of slack (it scrolled at 1280px before). A first version fitted with 12px of slack
     locally and overflowed by 6px on CI's Chromium.
   * The board's scroll box is now positioned, as `.table-scroll` already was. Its cells'
     screen-reader-only spans had escaped it and widened a phone page by 210px.

## ADR-106 — My Leagues: three saved leagues in this browser, an exact weekly lineup, slot-relative upgrades and Rising Stars

**Status:** accepted, 2026-10-13. The owner asked for a workspace where a reader saves up to three
leagues in their own browser, enters their own roster, and gets the week's best lineup, matchup
detail, upgrade ideas and rising players, with the site staying free, static and login-free.
The request explicitly authorises **browser-local persistence** of those leagues and
**configurable starter counts** inside the workspace. Those two items revise the Part A non-goals
and CR-001 (PRD CR-028). **Relies on:** ADR-001 (static runtime), ADR-092 (the Opportunity
Board's signals and filters), ADR-096 and ADR-099 (`weekly-startsit-v1`, its startable thresholds
and "why this week"), ADR-098 (served slices, `requiredKeys`, budgets), ADR-100 (the trade
engine), ADR-101 (availability policy), ADR-102 (unprojected players) and ADR-105 (season
actuals).

### What stays fixed

* **Nothing upstream reads this.** Every computation runs in the browser over files the build
  already publishes. No model, artifact, schema, rank, tier, threshold or served file changes.
  `intrinsic-ros-v1` and `weekly-startsit-v1` are untouched, v2 stays in shadow and is never
  read, and no new preset combination is published.
* **The firewall.** The workspace is a decision layer (PRD A2.2). It reads intrinsic outputs and
  the Opportunity Board's behaviour signals and feeds nothing back.
* **No blended score.** The lineup sum, the rest-of-season package values and the
  role/add readings are printed as separate quantities. Nothing divides season value into weeks
  or combines units.
* **Availability governs eligibility, never a number** (ADR-101). No projection is rescaled for
  an injury designation.
* **Static.** No backend, account, upload, analytics, vendor call or league-in-URL. A share
  link never carries a saved league, and every existing link works unchanged, with or without
  saved leagues.

### 1. The saved-leagues contract (`jeisey-tiers.my-leagues`, version 1)

* **One localStorage key per deployment:** `jeisey-tiers:my-leagues@<base path>`, so a fork or
  scenario build under another path never reads this site's leagues.
* **The document** is `{format, version, revision, activeId, leagues[]}`, with at most **3**
  leagues. Each league holds:
  * `id` (`lg-…`), `name` (≤ 40 characters) and `season`;
  * `scoring` (`std`/`half`/`ppr`) and `teams` (10/12/14) — published presets only;
  * `slots` and `roster`, keyed by group;
  * `prefs` — Rising Stars on/off and the lineup mode;
  * `rev` and `updatedAt`.
* **Roster entries** are canonical player ids or null, in fixed-length arrays per group. No
  name, value or projection is stored. Every visit resolves ids against the current build's
  weekly projections, ROS block and season actuals, and never joins by name.
* **Slot counts** are bounded per group (default in brackets):

  | QB | RB | WR | TE | FLEX (RB/WR/TE) | Bench | IR |
  |---|---|---|---|---|---|---|
  | 1–2 [1] | 1–4 [2] | 1–4 [2] | 0–2 [1] | 0–3 [1] | 0–10 [5] | 0–4 [2] |

  The defaults are the request's 1 QB, 2 RB, 2 WR, 1 TE, 1 FLEX, 5 bench and 2 IR. DST and K
  are shown, disabled, as "Not supported". Superflex, custom scoring and any unpublished preset
  are refused, never mapped to something close.
* **The boundary is validated** (`parseLeagueDocument`). A read answers with one of four
  results:
  * **empty**;
  * **ok**, with any invalid leagues set aside and a migration applied;
  * **future**, a newer version: the page shows it read-only and never writes over it;
  * **malformed**, with the reason.

  Before anything is written over an unreadable or partly set-aside payload, it is copied to
  `<key>:backup`. If even that fails, the store is **protected** and writes nothing until the
  reader chooses "Replace the unreadable data". Migrations are a registry keyed by version;
  version 1 has none, and the test suite proves an older payload migrates and a newer one is
  refused.
* **Write rules** (`leagueStore.ts`):
  * Only a reader's edit writes; a render, a data load or a recommendation never does.
  * A failed write (storage blocked, quota) keeps the edit in memory and shows "Not saved".
  * Every edit names the league revision it was made against. The store re-reads storage
    first, and an edit to a league another tab has moved on is refused and reported, not
    applied. Edits to different leagues merge.
  * Other tabs' writes arrive through `storage` events. A tab holding unsaved edits does not
    adopt them silently: it offers "Load the saved version".
  * Which league is open is per tab, and the next visit opens the last one chosen.
* **Old seasons and unknown ids are kept.** A league saved for another season shows a notice
  and a one-click "Mark as <season>"; its roster is untouched. An id the build cannot resolve
  keeps its slot, shows the dictionary name when there is one, and is never optimised or
  valued.

### 2. Configurable roster, preset authority

* **The selected league's preset is authoritative on My Leagues.** The shell loads that block
  and scoring, brings the URL's `scoring`/`teams` into step, and locks those two controls with
  "Set by <league>". Other tabs keep their own URL state. "Open on <preset>" links take the
  other tools to the league's preset.
* **Custom counts govern this workspace only:** slot eligibility, the lineup, its gaps, and
  Improve's rest-of-season line (teams × the league's own starters at the position).
* **Published values stay preset-based.** ROS values, ranks, tiers and the weekly startable
  thresholds assume the published preset lineup (1 QB, 2 RB, 2 WR, 1 TE, 2 FLEX). The workspace
  says so whenever a league's starters differ, and nothing is recomputed.
* **Editing** (`roster.ts`, all pure):
  * add, replace, remove, move and swap, each by click or tap — no drag;
  * one assignment per player per league; the same player may be in another league;
  * starter slots accept only their positions; a swap must be legal in both directions;
  * an unresolved id may only sit on the bench or IR.

  Shrinking a group in the settings dialog lists the players who no longer fit. Each must be
  moved or removed before the settings save; nothing is dropped silently. Incomplete rosters
  are allowed.

### 3. Auto Start/Sit (`lineup_assignment_v1`)

* **The objective.** Maximise the sum over starter slots of the chosen published quantile of
  `weekly-startsit-v1`: q50 (Median, the default), q10 (Floor) or q90 (Ceiling). The total is
  labelled a **sum of individual medians/floors/ceilings**, not the team's joint quantile and
  not a win probability.
* **Who may start.** Each player's week is read once:
  * **Candidate** — an upcoming game in the target week, a distribution, a known future
    kickoff, and the availability policy allows a start. Questionable and uncertain players
    are candidates "if active".
  * **Sidelined** — bye, out, doubtful, a reserve list, released or unsigned. Never started.
  * **Locked** — the game kicked off at build time, or by the reader's clock (checked every
    30 s). A locked starter stays put, and a locked bench player is never promoted.
  * **Pinned** — no record, another week's record, a pending line, an unknown kickoff or an
    unresolved id. Left where it is: unknown schedule data never becomes a confident move.
  * **IR** is never read.
* **The solver.** One exact assignment (Hungarian algorithm) of every movable player to every
  free starter and bench slot. The objective is lexicographic, encoded as exact integers, in
  this order:
  1. place every player;
  2. fill the most starter slots;
  3. maximise the sum of chosen quantiles, in published hundredths;
  4. keep a sidelined starter with no replacement rather than empty the slot;
  5. keep current slots;
  6. break remaining ties by id.

  Newcomers take the lowest free index in a group, so one roster always yields one proposal. A
  400-roster exhaustive oracle checks every mode.
* **Nothing is applied automatically.** The proposal shows the changes and per-player values.
  Apply writes atomically and offers Undo; Undo is valid only while the league's revision is
  unchanged. A reload or mode change never rewrites a lineup. Unfillable slots are listed with
  reasons (best partial lineup), and players left in place are listed with theirs.

### 4. Week detail per filled slot

Each slot opens to show:

* the target week and the opponent, with home, away or neutral;
* kickoff in ET;
* the posted game total and the team's implied points;
* q10, q50 and q90, "given that he plays";
* the startable chance against the published threshold;
* the opponent's points allowed to the position, and its rank among the defenses;
* availability;
* the rest-of-season positional rank;
* "why this week", ADR-099's own component.

Model attribution and non-model context (weather, venue, matchup) stay separate, as on
Start/Sit. A bye is shown as a bye, not as the next game. Each part degrades on its own: "No
line posted yet", "No distribution published", "No status record", or a dash. Names open the
player card. "Compare in Start/Sit" opens that tab prefilled with the occupant and up to three
bench players who fit the slot.

### 5. Improve (`improve_v1`)

* **Weakness is slot-relative:**
  * **This week:** the occupant's chance of reaching the published startable threshold for his
    position, league size and scoring. A slot below 50% is a weekly need. An empty slot or a
    sidelined occupant counts as 0. An unknown week is not rated.
  * **Rest of season:** the published positional rank outside teams × the league's starters
    at that position. For FLEX, the rank among RB/WR/TE against teams × all RB/WR/TE/FLEX
    starters. Outside that line, or no published value, is a roster need.

  A weekly need inside the rest-of-season line is **temporary**. Both benchmarks are labelled
  preset-based.
* **Suggestions, in order:**
  1. **The bench**, when the median lineup would start someone else.
  2. **Targets** off this roster (starters, bench and IR all excluded) that fit the slot, pass
     the trade engine's eligibility and the availability policy, and fix the need. Ordered by
     expected ROS VORP; ownership is unknown and never claimed.
  3. **Packages**, "Give A (+ B); receive C (+ D)":
     * outgoing players only from this roster, priced by the trade engine inside its ±20%
       band, with its 15% member share;
     * each package is evaluated by removing the outgoing players, adding the incoming ones and
       re-optimising the median lineup;
     * rejected when the roster would exceed starters + bench, when any starter group ends
       with more holes than it had (a hole moved is not a hole fixed), or when it does not fix
       the need without creating another.

     Kept packages print the before/after lineup sum, the affected slots, both sides' ROS
     values (with the engine's approximation marks), the change in needs, and any extra roster
     moves.
* **Bounds.** At most 3 needs, 6 targets each, 1–2 players a side and 1,500 re-optimisations,
  with an "evaluated / rejected" line, memoised by roster, block and clock minute. When nothing
  defensible exists, it says so.

### 6. Rising Stars (`rising_stars_v1`)

* **Membership** is the Opportunity Board's own conjunction (`passesFilter` role AND momentum):
  * a measured upward role change on the position's leading metric, **and**
  * a measured rising add slope whose window reaches the latest snapshot.

  Rostered players and players the trade-target availability block holds back are excluded.
  A missing signal shows "Not available on this build", never "nobody".
* **Order:**
  * **Single position:** by the published role-change magnitude, then projected before
    unprojected, then ROS rank, then id.
  * **FLEX (RB/WR/TE):** compares only snap-share changes, the one shared metric
    (`flexRoleMagnitudeOrder`). A quarterback's attempts are never compared with snap share.

  The Opportunity Board's mixed-position guard and its own ordering are unchanged.
* **Display.** Three names per group, with role gain, add momentum and their windows shown
  separately. The toggle is remembered per league. The page never claims waiver availability.

### 7. Shell, loading and navigation

* "My Leagues" is an in-season tab after ROS tiers and before Start/Sit. It reads "Leagues"
  below 1024px.
* **The workspace is a lazy chunk:** 21.2 kB, plus 2.9 kB of CSS and a 0.9 kB shared player
  combobox extracted from Trade. Improve is a second lazy chunk (5.7 kB), sharing the trade
  engine's chunk (4.6 kB) with Trade.
* **The shell learns the active league's preset from a tiny signal module**
  (`leagueSignal.ts`). The store, validation and migrations load with the workspace. Until the
  workspace publishes, no preset file is fetched, and an empty workspace fetches none.
* **What the workspace loads:** the active preset's weekly projections, `weekly_context`, the
  ROS block and season actuals. Rising Stars adds the block's Opportunity rows,
  `player_usage/all` and `behavior_trend_series/all`, only when on. Nothing gates the lineup.
* **A league is drawn only on its own preset's files.** Just after a switch, the shell still
  holds the previous preset until the workspace publishes the new one, and the workspace shows
  "Loading" rather than draw a league on another's numbers.
* **Derived caches are bounded:**
  * the player index — one per bundle and block, in a WeakMap;
  * Rising Stars' candidate pool — one per bundle and block, in a WeakMap;
  * Improve — the last three results;
  * the store's bundles — one per key set requested, as on every other tab (with Rising Stars
    on, two per preset).

### Evidence (2026-10-13)

* **Bytes.** Size model, Pages-like gzip, measured by `verify:budget`; deltas are against the
  base commit's shell on the same data:

  | scenario | measured | budget |
  |---|---:|---:|
  | first visit, default view — all | 324.5 kB (+1.4) | 450 |
  | first visit — data | 74.5 kB (±0) | 150 |
  | then Start/Sit adds | 56.3 kB (+0.002) | 60 |
  | then Trade adds | 12.9 kB (+1.1, engine and combobox now shared chunks) | 25 |
  | card adds | 23.8 kB (±0) | 30 |
  | repeat visit, data · redeploy, served | 0 · 0 | 1 kB · 0 |
  | **My Leagues** opened from the default view | 71.6 kB (25.1 code, 46.4 data) | **80** |
  | then **Rising Stars** on | 120.7 kB | **130** |
  | then **Improve** run | 10.3 kB (code only) | **12** |
  | then a league on a preset not yet loaded | 85.1 kB | **95** |
  | then switching among the three again | 0 B | **0** |
  | **cold visit straight to My Leagues** — all · data | 396.1 · 120.8 kB | **450 · 150** |
  | reported: Opportunity tab from the default view | 121.7 kB | — |
  | reported: cold visit to an empty My Leagues — all · data | 308.0 · 32.8 kB | — |

  **Why those budgets.**
  * My Leagues reads the same weekly file Start/Sit reads (43.4 kB). It costs about Start/Sit
    plus its own code.
  * Rising Stars costs what the Opportunity tab costs (it reads the same files, 102.7 kB of
    them `player_usage/all`), and it is off until a reader turns it on.
  * A direct link must meet the default view's first-visit envelope.
  * The other budgets are the measured cost plus a 10–15% margin. No existing budget changed.
  * Start/Sit's path moved by 2 bytes, so the real build's 0.6 kB Start/Sit headroom
    (2026-10-09) is unaffected. The real build was not re-measured here.
* **Interaction.** `measure-leagues.mjs` on a Pixel 7 viewport, CPU throttled 4×, with a
  production-shaped board and three full 16-player leagues (PPR/12, Half/10, Std/14). Ranges
  cover the final three runs:
  * optimiser 6–16 ms;
  * mode click 66–103 ms;
  * picker keystroke 32–79 ms;
  * roster edit 116–182 ms;
  * Improve's bounded run 155–319 ms (424 packages evaluated; 123 rejected for roster room,
    141 for not fixing the need);
  * Rising Stars toggled with its files held: 79–141 ms;
  * repeated league switches: median 181–193 ms, worst 258–270 ms;
  * a first switch to a new preset: 513–545 ms, including its 85 kB.

  The heap after GC is 11.6–11.7 MB and grows ≤ 0.15 MB across four further three-league
  cycles. For reference, the same profile measures 320–380 ms for Start/Sit's own scoring
  control. The ROS board's PPR re-render takes 4.4–5.6 s, identically on the base commit, so it
  predates this change.

  Two fixes came from this measurement:
  * The Rising Stars candidate pool is now cached per bundle and block. It cost about 17 ms of
    every switch at 4×.
  * `easternIsoDate` reuses one formatter. The shell rebuilt one on every render.
* **Tests.** Vitest covers:
  * storage — 25 tests: failure, quota, malformed, future, migration, cross-tab, cap and
    isolation;
  * the optimiser — 16, including the oracle;
  * Rising Stars — 10;
  * Improve — 14;
  * UI — 9.

  Playwright covers:
  * 10 My Leagues flows;
  * one cross-engine smoke test in `smoke.spec.ts`: storage across a reload, the modal
    dialog's focus, and the `:has()` layout;
  * a11y scans of the empty and full workspace, the dialogs and the keyboard switcher;
  * the phone layout;
  * screens at 320, 390 (and 390×600), 768, 1024, 1280 and 1440
    (`docs/visual-qa/2026-10-13-my-leagues/`).

### Limitations

* **Ownership is unknown.** Targets and packages are hypothetical, value-matched ideas, not
  waiver claims or acceptance odds.
* **Benchmarks are preset-based.** A custom starter count changes the workspace's lineup and
  lines, not any published value or threshold.
* **The lineup total is a sum of individual quantiles.**
* **Rising Stars is opt-in because of its cost:** roughly 121 kB, the Opportunity tab's.
* **Leagues live only in this browser.** There is no sync, export or import. Clearing site data
  deletes them, and the page says so.

## ADR-107 — The Skill Tree: a positional statistical profile on the player card, described and never scored

**Status:** accepted, 2026-10-14 (frozen before implementation; the *Evidence* section is
appended after the build). **Relies on:** ADR-091 (`usage_signals_v1`: appearances, pooled
shares, `pass_epa_per_dropback`), ADR-098 (served slices, manifest, budgets), ADR-103/104
(play-by-play reduced through the cached loader), ADR-105 (the board's position, the
population, completeness withholds), ADR-086 (CC-BY-SA publication is an open owner decision).
**Evidence:** `docs/experiments/skill-tree-2026-10-14/` (EDA, metric inventory, decisions).

### Context

The owner asked for a "Skill Tree" inside the player card: a Halo 2 HUD crossed with a World of
Warcraft talent tree that shows a player's fine-grained positional profile — connected branches,
illustrated stat nodes, the actual football numbers readable at a glance — with genuinely
different trees for QB, RB, WR and TE. The card already shows role rails (ADR-091/104) and
season actuals (ADR-105); it shows no efficiency, depth, red-zone or tracking statistic.

The EDA (live nflverse through the board's 2026 week-5 cutoff, plus 2023–2025) settled what is
possible: workload, shares and red-zone roles are covered for every player and stable from
week 1; efficiency rates are covered but noisy early (RB yards per carry and receiving EPA per
target barely persist from weeks 1–5 to the rest of a season); three Next Gen Stats readings
are reliable only through the week-0 season summary; routes, FTN charting and any current-speed
measurement are not available or not publishable.

### Decision — what the tree is

1. **Descriptive enrichment, read by nothing.** `skill_tree_v1` is computed at build time,
   after every board, from the same cached source frames, and published beside them. No model,
   feature, training row, projection, VORP, rank, tier, Start/Sit verdict, trade search, Pick of
   the Week, Improve or Rising Stars computation reads it, in Python or in the browser (enforced
   by an import test on both sides).
2. **The metaphor describes observations.** Nodes are statistics, not talents: nothing is
   spent, unlocked, required or earned; connectors show category and reading order only. There
   is **no overall rating, branch score or blend** of any kind. Every node is one statistic with
   its own value, sample and (when qualified) its own peer rank.
3. **One window.** The regular season, weeks `1..through_week` — the board's own cutoff — of
   the board's season. No recent window (EDA §3: worse than season to date in 34–41 of 46
   readings each season), no carry-over from last season, no extension backward through an
   absence. Historical athletic testing is a separate, dated archive plaque.

### Decision — shared definitions

* **Appearance** = a regular-season week with a weekly stats row **or** an offensive snap
  (ADR-091/105). His **games** are those weeks, each keyed by the club he played for that week.
* **Position** = the board's (rest-of-season snapshot → identity registry → season roster →
  box score), exactly as `season_actuals_v1` assigns it. Peer cohorts are by that position.
* **Population** = every QB/RB/WR/TE who appeared through the cutoff, before any board depth,
  filter or availability rule; plus a presence record for every board player who has not
  appeared. Ids are canonical `gsis:`; identity is never resolved by name.
* **Official totals stay official.** Attempts, completions, yards, touchdowns, interceptions,
  sacks, carries, targets, receptions, air yards and YAC are nflverse's weekly player totals
  summed over his games. Efficiency universes may drop clock plays; they never rewrite a total.
* **Play-by-play universes** (REG, week ≤ cutoff, two-point tries always excluded; nflverse
  attributes laterals to the original passer, rusher or receiver):
  * *dropback* = `pass_attempt = 1` with him as passer — sacks and spikes included. Equals
    official attempts + sacks for every player in 2023–2026 (EDA §2);
  * *carry* = `rush_attempt = 1` with him as rusher, **excluding `qb_kneel`** — equals official
    carries − kneels for every player. Kneels stay in official carries and rushing yards;
  * *target* = `pass_attempt = 1`, `sack = 0`, him as receiver — equals official targets;
  * *scramble* = `rush_attempt = 1` and `qb_scramble = 1`; *designed rush* = a carry (kneels
    excluded) with `qb_scramble = 0`. nflverse has no designed-run flag; this is the derivation;
  * *red zone* = `yardline_100 ≤ 20` at the snap; *goal line* = `yardline_100 ≤ 5`;
    *end-zone target* = a target with `air_yards ≥ yardline_100` (the throw reaches the goal
    line). All three are derived, not nflverse fields;
  * *EPA* = nflverse `epa`; *success* = `epa > 0` (identical to nflverse `success`; not a
    down-and-distance formula). QB EPA per dropback is nflverse's `passing_epa` (`qb_epa`-based)
    as ADR-091 defines it, so the card's two EPA-per-dropback readings are one quantity.
* **Pooled, never averaged.** Every rate is Σ numerator ÷ Σ denominator over his games; CPOE is
  Σ `cpoe` ÷ the attempts that carry one (nflverse's weekly `passing_cpoe` is a per-week mean and
  differs by up to 34 pp). A share's denominator is the sum of his team's totals **in the games
  he played**, keyed by the club he played for that week — a traded player's earlier games stay
  with his earlier club.
* **Snap share** (`offense_snap_share`, new) = Σ his offensive snaps ÷ Σ his team's offensive
  snaps in his games, pooled. Team snaps = the snaps ÷ share of the team-game's highest-share
  player (100% in 99.4% of 2026 team-games). A game where the snap file has no row for him is
  left out of both sides and counted. This differs from the usage layer's per-game mean, so it
  has its own id.

### Decision — the trees

`node` = drawn in the tree; `detail` = shown when its parent node is selected, with its own
value, sample and rank. Kind: **V** volume, **S** share/opportunity, **R** rate/efficiency,
**C** context (no better direction). Direction: ↑ higher ranks first, ↓ lower ranks first,
○ neutral (positioned, never praised). Minimum = the sample below which a value prints unranked.

**QB** — 4 branches, 13 nodes.

| branch | node (detail) | definition | kind | dir | minimum | source |
|---|---|---|---|---|---|---|
| Passing volume | `pass_attempts` (`completions`) | official attempts (completions) | V | ↑ | — | stats |
| | `passing_yards` | official | V | ↑ | — | stats |
| | `passing_tds` (`passing_td_rate`) | official (TDs ÷ attempts) | V (R) | ↑ | — (50 att) | stats |
| Accuracy & depth | `cpoe` (`completion_pct`) | pooled CPOE, pp (completions ÷ attempts) | R | ↑ | 50 att with CPOE (50 att) | pbp (stats) |
| | `yards_per_attempt` | passing yards ÷ attempts | R | ↑ | 50 att | stats |
| | `intended_air_yards` | passing air yards ÷ attempts | C | ○ | 50 att | stats |
| Efficiency & ball security | `pass_epa_per_dropback` (`dropback_success_rate`) | `passing_epa` ÷ (att + sacks) (dropbacks with EPA > 0 ÷ dropbacks) | R | ↑ | 50 dropbacks | stats (pbp) |
| | `sack_rate` (`avg_time_to_throw`) | sacks ÷ dropbacks (NGS time to throw, s) | R (C) | ↓ (○) | 50 dropbacks (NGS) | stats (ngs) |
| | `interception_rate` | INTs ÷ attempts | R | ↓ | 50 att | stats |
| Legs & scoring | `designed_rushes` | designed rushes | V | ↑ | — | pbp |
| | `scrambles` (`scramble_rate`) | scrambles (÷ dropbacks + scrambles) | V (C) | ↑ (○) | — (50) | pbp |
| | `rushing_yards` (`rushing_tds`) | official, kneels included | V | ↑ | — | stats |
| | `red_zone_rushes` (`goal_line_rushes`, `red_zone_dropbacks`) | his non-kneel rushes inside the 20 (inside the 5; dropbacks inside the 20) | V | ↑ | — | pbp |

**RB** — 4 branches, 13 nodes.

| branch | node (detail) | definition | kind | dir | minimum | source |
|---|---|---|---|---|---|---|
| Ground workload | `carries` (`rushing_yards`, `rushing_tds`) | official | V | ↑ | — | stats |
| | `carry_share` | his carries ÷ all his team's official carries in his games (every position; QB scrambles and kneels included) — ADR-091's definition | S | ↑ | 2 games | stats |
| | `offense_snap_share` | pooled, above | S | ↑ | 2 games | snaps |
| Rushing efficiency | `yards_per_carry` (`rush_epa_per_carry`) | official yards ÷ carries (Σ EPA ÷ non-kneel carries) | R | ↑ | 25 carries | stats (pbp) |
| | `rush_success_rate` | non-kneel carries with EPA > 0 ÷ non-kneel carries | R | ↑ | 25 | pbp |
| | `explosive_run_rate` (`explosive_runs`) | carries gaining ≥ 10 yards ÷ non-kneel carries | R | ↑ | 25 | pbp |
| | `rush_yards_over_expected_per_att` | NGS RYOE per attempt | R | ↑ | NGS cohort | ngs |
| Receiving | `targets` (`receptions`, `catch_rate`) | official (receptions ÷ targets) | V (R) | ↑ | — (10 tgt) | stats |
| | `receiving_yards` (`receiving_tds`, `yards_per_target`) | official | V | ↑ | — (10 tgt) | stats |
| | `target_share` | ADR-091's pooled target share | S | ↑ | 2 games | stats |
| Scoring role | `red_zone_carries` (`red_zone_carry_share`) | non-kneel carries inside the 20 (÷ all his team's non-kneel carries inside the 20 in his games) | V (S) | ↑ | — (2 games) | pbp |
| | `goal_line_carries` (`goal_line_carry_share`) | inside the 5, likewise | V (S) | ↑ | — (2 games) | pbp |
| | `red_zone_targets` (`red_zone_target_share`) | targets snapped inside the 20 (÷ team's) | V (S) | ↑ | — (2 games) | pbp |

**WR** — 4 branches, 14 nodes.

| branch | node (detail) | definition | kind | dir | minimum | source |
|---|---|---|---|---|---|---|
| Target earning | `targets` (`receptions`) | official | V | ↑ | — | stats |
| | `target_share` (`air_yards_share`) | ADR-091's pooled shares | S | ↑ | 2 games | stats |
| | `receiving_yards` (`receiving_tds`) | official | V | ↑ | — | stats |
| | `offense_snap_share` | pooled | S | ↑ | 2 games | snaps |
| Depth & big plays | `adot` | receiving air yards ÷ targets | C | ○ | 15 tgt | stats |
| | `yards_per_reception` | official yards ÷ receptions | R | ↑ | 10 rec | stats |
| | `explosive_catches` (`explosive_catch_rate`) | receptions gaining ≥ 20 yards (÷ targets) | V (R) | ↑ | — (15 tgt) | pbp |
| Catch & contribution | `catch_rate` | receptions ÷ targets | R | ↑ | 15 tgt | stats |
| | `rec_epa_per_target` (`yards_per_target`) | Σ EPA on his targets ÷ targets (official yards ÷ targets) | R | ↑ | 15 tgt | pbp (stats) |
| | `yac_per_reception` | official YAC ÷ receptions | R | ↑ | 10 rec | stats |
| | `yac_over_expected` | NGS YAC above expectation, yards per reception | R | ↑ | NGS cohort | ngs |
| | `avg_separation` (`avg_cushion`) | NGS yards to the nearest defender at catch or incompletion, on targets (cushion at the snap) | C | ○ | NGS cohort | ngs |
| Scoring role | `red_zone_targets` (`red_zone_target_share`) | above | V (S) | ↑ | — (2 games) | pbp |
| | `end_zone_targets` | targets whose air yards reach the goal line | V | ↑ | — | pbp |

**TE** — 4 branches, 13 nodes, ordered around role and reliability: *Usage* — `offense_snap_share`,
`target_share` (`air_yards_share`), `targets` (`receptions`); *Reliability* — `catch_rate`,
`yards_per_target`, `yac_per_reception`, `yac_over_expected`; *Production* — `receiving_yards`
(`receiving_tds`), `rec_epa_per_target`; *Scoring & depth* — `red_zone_targets`
(`red_zone_target_share`), `end_zone_targets`, `adot` (C), `avg_separation` (C). Definitions and
minimums as for WR (yards per target 15 targets).

**Archive plaque (every position)** — `combine_forty`: his NFL Scouting Combine 40-yard dash
(seconds), the test year, and its percentile among every tester at the **same combine position**
2000–present with a recorded time (faster ranks first). Labelled *historical athletic context,
not current speed*. Linked through nflverse's PFR → GSIS bridge only; a PFR id claiming two GSIS
ids, or a GSIS id with two combine rows, has no plaque (fail closed).

### Decision — cohorts, ranks, states

* **Cohorts** are deterministic per metric × position over the whole population: volume —
  every appearing player at the position (zeros included); share — at least 2 games and a team
  denominator above 0; rate/context — the metric's minimum; NGS — every player at the position
  with a reconciled NGS season row (NGS's own qualification is the minimum); combine — testers at
  the same combine position since 2000. A cohort smaller than **5** publishes values and no ranks.
* **Rank and percentile** are computed on the value **as published** (rounded), so a visible
  tie is a tie. Rank is a competition rank (1, 2, 2, 4) in the metric's direction (↑ highest
  first, ↓ lowest first, ○ highest value first, worded as position not merit). Percentile =
  100 × (players strictly behind + (ties − 1) / 2) ÷ (cohort − 1): the best is 100, the worst 0,
  the median 50, ties share one value.
* **Seven states, never merged:** `ranked`; `below_minimum` (value and sample shown, no rank);
  `small_cohort` (qualified, cohort < 5); `no_opportunity` (denominator 0 — no value); `not_covered`
  (the source has no reading for him: NGS did not qualify him or his NGS volume does not match
  his official volume, or no combine time); `unavailable` (the source was withheld or failed for
  this build); and, on the presence record only, `no_appearances`. A missing value is never 0 and
  a 0 is never missing.

### Decision — sources and gates

* **Official totals** (`load_player_stats`, week) and **snaps** (`load_snap_counts`, bridged)
  are the frames every in-season build already loads. If any scheduled team-week through the
  cutoff lacks weekly rows (or snap rows), the stats-based (or snap-based) metrics are
  `unavailable` for that build — never computed over a smaller league (ADR-105's rule).
* **Play-by-play** is loaded **once** per build and shared by drive breadth (ADR-103) and the
  skill tree. Every completed regular-season game through the cutoff must be present, else the
  play-by-play metrics are `unavailable`.
* **Next Gen Stats** (`load_nextgen_stats`, three files; a new adapter, optional): only the
  `week == 0`, `season_type == "REG"` season-summary row is used. It is used only when the
  file's REG weekly rows end **exactly** at the board's cutoff (none beyond it), and for a player
  only when his NGS volume (attempts / rush attempts / targets) is within one of his official
  volume through the cutoff. Weekly rows are never summed (they cover only qualifying weeks).
  Any failure → NGS metrics `unavailable` (whole build) or `not_covered` (that player).
  Licensing: nflverse distributes NGS under its broadly CC-BY 4.0 data with the NFL as the
  underlying owner — the same posture as every NFL-originated statistic the site already
  publishes; there is no NGS-specific licence. Only per-player season aggregates are published,
  attributed "NFL Next Gen Stats via nflverse"; no raw row is served. Recorded in the source
  registry for owner review; one constant (`NGS_PUBLISHED`) removes them.
* **Combine** (`load_combine`, already loaded by the feature pipeline).
* **Deferred** (EDA §4): routes per route run and route participation (no live route
  denominator; `load_participation` refuses 2026; FTN-supplied, post-season, CC-BY-SA);
  FTN charting (CC-BY-SA, ADR-086); PFR advanced stats (terms unreviewed); NGS CPOE and
  aggressiveness (a second CPOE model; niche); a recent-game window.

### Decision — contract and serving

* **`player_skill_tree`** (`player_skill_metric` 1.0, JSON, no CSV): one record per player per
  metric — `season`, `through_week`, `player_id`, `position`, `metric_id`, `state`, `value`,
  `numerator`, `denominator`, `rank`, `percentile`, `cohort_size`, `games`, `source_season`
  (combine test year, else null), `reason` (why a reading is not covered or unavailable). Every
  population player has an `appearances` record (`value` = games) and nothing else when he has
  not appeared. Scoring- and league-independent: published once, never per preset.
* **`skill_tree_definitions`** (`skill_tree_definition` 1.0): one record per position × metric —
  role (node/detail/archive), branch id/label/order, order, parent, label, short label, kind,
  direction, unit, decimals, source id and fields, formula, numerator and denominator labels,
  minimum and its unit, cohort rule, definition, interpretation, limitations, window, and this
  build's source status. Every word the tree prints about a metric comes from here, not from
  frontend copy.
* **`ros_build_metadata.skill_tree`**: rule version, status, cutoff, per-source status (with
  reason) and population per position — small, because the manifest carries it on every visit.
* **Validator** (`artifacts/skilltree_checks.py`): every rank, percentile and cohort size
  re-derived from the artifact's own rows; state ↔ value/sample consistency; minimums; one
  presence record per population player and per board player; totals equal the season actuals'
  games; a definition for every metric record; no metric outside its position's tree.
* **Serving**: two new families — `skill_tree/<bucket>` (64 buckets, the card's FNV-1a, so the
  browser finds a player's shard with no lookup) and `skill_tree_definitions/<position>`. Neither
  is in the card shard or in any view's `requiredKeys`: **opening a card fetches nothing new.**

### Decision — presentation

* **Where.** A new card section, **Skill tree**, immediately after *In-season usage* (it
  deepens the same observed-role story) and before *Current status*; in-season cards only, and
  only when the build published the artifact. Desktop and tablet: the section's heading carries
  an explicit **Show skill tree** button (`aria-expanded`); nothing loads until it is pressed. A
  phone: an extra tab, **Skill tree**, in the card's tab list; nothing loads until it is chosen.
  Once open, it stays open for the next player in the same dialog and loads only his shard.
* **Shape.** A core emblem (the position, framed) on a circuit trunk; four named branches, each a
  vertical chain of nodes joined by right-angled connectors. Four columns where the pane is at
  least ~620px wide (desktop 1c and tablet 1a), two from ~400px, and **one column on phones**:
  the branches reflow vertically; nothing shrinks to fit and nothing needs pinch zoom.
* **A node** = a bronze octagonal frame around a position-specific football glyph, the label,
  the value in the card's mono numerals with its unit, a short sample line, a kind tag
  (VOL/SHARE/RATE/CTX, at the end of the meter row — amended), and a five-segment meter for its percentile (segment *k* lit for
  percentiles ≥ 20(k − 1); the 80–100 segment glows). ↓ metrics are already direction-adjusted.
  ○ context metrics draw a position marker on a neutral track instead of a fill and say "deeper
  than 72% of qualified WRs", never "better". Unranked readings draw an empty dashed track with
  the reason in words. **Unavailable / not covered / no opportunity** use a neutral dashed frame,
  a desaturated glyph and the state in words — never a lock, never a low meter.
* **Selection.** Tap, click, Enter or Space selects a node; an inline detail area (below the
  tree; directly under the node on a phone — amended after the build, see *Evidence*) gives the
  definition, value, numerator ÷ denominator or
  sample, rank and percentile in its cohort when qualified, window, source and fields, formula,
  limitations, and the node's detail metrics with their own samples and ranks. The selected
  branch's connectors light from the trunk to that node — a reading path, not a progression.
  Arrow keys move between nodes (↑↓ within a branch, ←→ across), Home/End jump; hover is never
  required. Every node's accessible name carries label, value, state and rank; colour never
  carries meaning alone.
* **Legend** (one line plus a disclosure): what the meter encodes, the kind tags, the window, and
  "No overall rating: each node is one statistic, ranked only against qualified players at his
  position."
* **Style.** The card's own tokens: metallic panel gradients from `--panel`/`--tile`, cyan
  `--accent` connectors at the token alphas, a bronze frame tone introduced for the tree only,
  Exo 2 / JetBrains Mono, cut corners, no radius. Original SVG glyphs drawn for this tree (no
  game assets, no image pack, no audio, no canvas, no graph library). One 160 ms transition on
  selection; none under `prefers-reduced-motion`; no continuous animation.
* **Budgets.** The ordinary card-open budget (≤ 30 kB) and every My Leagues budget are
  unchanged. A new **Skill tree activation** budget (code, styles, definitions and one shard)
  and a **player switch** budget are set from measurement on the size model plus a margin, as
  ADR-106 did, and gated in CI; a repeat activation costs 0 B.

### Evidence (after the build, 2026-10-14)

**Implementation.**
* Python:
  * `ffdraft.signals.skilltree_catalog` holds the trees, definitions and minimums;
    `ffdraft.signals.skilltree` holds the play universes, pooling, cohorts, ranks and states.
  * `ffdraft.sources.nextgen` adds three Next Gen Stats adapters with recorded live schemas.
  * `ffdraft.artifacts.skilltree_checks` is the validator, wired into `validate-artifacts`.
  * `pipeline/ros.py` loads play-by-play once for drive breadth and the tree.
  * `artifacts/serving.py` adds the `bucket` and `position` partitions.
  * Two schemas: `player_skill_metric` and `skill_tree_definition`.
* Frontend:
  * `data/skilltree.ts` (view model); `app/SkillTree.tsx`, `app/skillTreeGlyphs.tsx` and
    `styles/skilltree.css` (lazy chunk and stylesheet);
  * `DataStore.skillTreeSource` (hash-checked, cached, outside `requiredKeys`);
  * a `PlayerDetail` section with the desktop button and the phone tab.

**Unchanged outputs.** The fixture build's artifacts are byte-identical to before the change,
apart from the two new artifacts, the manifest and `ros_build_metadata.json`'s new block. That
covers `tiers`, `arbitrage`, `projections`, `ros_tiers`, `inseason_opportunity`, `player_usage`,
`weekly_projections`, `weekly_context` and `season_actuals`. The import firewall (Python and
TypeScript) keeps every model, board and decision module away from the tree.

**Real data** (live `build-ros`, 2026-10-14, cutoff week 5, with the live draft artifacts):
* Quality gate: 0 critical. The 4 warnings are the known operational ones (no Sleeper or
  behaviour capture without the store; tier stability; convergence).
* Volume: 12,161 readings for 646 players (526 appearing — QB 58, RB 131, WR 210, TE 127 — and
  120 board players without an appearance). Every source was published: 13,054 plays; Next Gen
  Stats through week 5 (37 / 42 / 118 summary rows), with 0 volume mismatches and 197 players
  covered; 304 combine-linked players.
* Validation: `validate-artifacts --require-serving` passes with 0 critical and 0 warnings.
  `verify:board` on the real site passes with 0 failures.
* Independent cross-check: `eda.py --check-artifact` re-derived **all 12,161 readings** from the
  raw loaders. It found 0 mismatches and no appearing player missing, plus 1 explained
  difference: D.J. Moore's snap share. His PFR id `MoorD.00` contains a period that the shared
  id normaliser refuses, so production publishes "not covered" where the script, which bridges
  raw ids, ranks him. The shared rule also feeds model features, so it was left alone, recorded
  (registry `known_issues.pfr_id_with_period_refused`) and proposed as a separate task.
  *Resolved by ADR-108 (2026-10-15):* with the widened rule, the same check over a fresh
  week-5 build compares 12,162 readings with 0 mismatches and 0 explained differences.
* Store: the served tree is 64 shards totalling 157.6 kB gzip (largest 4.3 kB) plus 4
  definition files (largest 4.2 kB).

**Tests.**
* Python: 37 new tests. 29 are hand-computed builder cases: formulas and pooled weighting,
  play universes (kneels, spikes, two-point tries), REG/POST and the cutoff, trades, NGS
  coverage and the summary-only rule (weekly rows present and never summed), identity
  collisions (combine and snap bridges fail closed), sparse and small cohorts, tie and
  direction rules, every state, source failures, the core-font rule and reason sentences. The
  other 8 are pipeline and serving round trips (5 and 3). The NGS adapters were added to the
  contract tests. Laterals need no rule of their own: nflverse credits them to the original
  player, and official totals are kept as published (EDA §2).
* Vitest: 16 new (view model, component, card integration, and the TypeScript side of the
  import firewall).
* Playwright: 24 new (`skilltree.spec.ts`): four trees, sparse player, keyboard, focus ring,
  Escape and focus return, phone tab with touch, player switch, lazy requests, the no-tree
  build, geometry at eight sizes, axe and reduced motion.

**Payload** (size model, gating; real build report-only in brackets).

| path | measured | budget |
|---|---:|---:|
| showing the tree | 16.5 kB [16.6] | 25 kB |
| a repeat (hide/show, reopen) | 0 B [0] | 0 B |
| another player at another position | 6.6 kB [7.6] | 10 kB |
| card open | 23.9 kB [23.6], unchanged | 30 kB |

Start/Sit, Trade and every My Leagues path are unchanged. The first visit grew 2.5 kB: the
entry bundle +1.7 kB, and the manifest +1.5 kB for the two families and this block (only the
reason sentences a build uses are carried).

**Interaction** (`measure-skilltree.mjs`; Pixel 7, size model, real taps, Event Timing).

| | 4× CPU | 1× CPU |
|---|---:|---:|
| card's own tab switch (baseline, non-first), median · range | 168 · 144–336 ms | 56 · 40–104 ms |
| node detail | 184–248 ms | 56–64 ms |
| cold activation: tap · tree on screen | 184 · 727 ms | 40 · 398 ms |
| repeat activation: tap · tree | 328 · 393 ms | 56 · 86 ms |
| another player's tree: tap · tree | 544–720 · 828–1,072 ms | 120–152 · 174–215 ms |
| fresh card's first tap on its own tab (baseline for the line above) | 592–672 ms | 152–248 ms |
| heap growth over four six-player cycles | +65 kB | +79 kB |

A node tap costs about 1.2–1.3× a card tab switch. The first tap in any freshly opened card is
slow whichever tab it lands on: a 0.75 s long task between touch and click at 4×, the same
without the tree. That is a property of the card, recorded as a separate observation.
*Resolved by ADR-109 (2026-10-15):* the cost was the opening tap's stale caret. The card now
drops it, and the first tap measures 160–208 ms at 4× (40–56 ms at 1×). Another player's tree
then measures 136–192 ms to the tap and 333–459 ms to the tree.

**Amendments made during the build.** Each was measured, and none changed a definition.
1. **Detail placement.** On a phone, the detail opens directly under its node. Below the branch,
   it opened off screen.
2. **Kind tag.** The tag ends the meter row. In the corner it forced labels to break mid-word
   in the four-column card.
3. **Formulas in core-font characters** (`sum(...)`, `/`, `<=`, `>=`), with a test. A `÷` in a
   formula downloaded a second font file mid-tap, measured at 2 s on the throttled phone.
4. **Reason sentences.** The metadata carries only the sentences a build uses, and the
   validator requires one for every published reason.
5. **No store notification.** The store does not notify its subscribers when Skill Tree files
   arrive. Notifying re-rendered the whole board behind the card, doubling cold and switch
   times.
6. **Rendering.** The tree caches built views per player, renders an arrived view in a
   transition, and memoises its nodes (one render per tap).
7. **Six-tab card row.** The card's tab row keeps every label whole (`min-width: min-content`)
   and tightens below 380px. A sixth tab had widened the card by 26px at 320px; the row is now
   measured clean from 320 to 767px.
8. **Snap-row reason.** The no-snap-row sentence names both causes: no row, or a row whose PFR
   id could not be linked.


## ADR-108 — PFR ids keep their name punctuation; the committed models serve the corrected inputs

**Status:** accepted, 2026-10-15. **Relies on:** ADR-019 (an id bridge fails closed), ADR-077
(the sealed 2025 season is spent), ADR-078 (a production refit carries no performance claim of its
own), ADR-107 (whose artifact cross-check found the gap). **Treated as a model change** under
AGENTS.md §8: the rule feeds model features, so its effect on training rows, development metrics
and every published output was measured before the decision below.

### Context

`ffdraft.identity.ids.normalize_id` accepted a Pro Football Reference id only as letters and
digits. PFR keeps a name's own punctuation inside the id: `MoorD.00` (D.J. Moore), `St.BEq00`
(Equanimeous St. Brown), `O'ShJa00`, `Ya-SRo00`, `Cox_Mi20`. Every such id was refused as
malformed, so every row carrying one fell out before any join. Snap counts are keyed by PFR id
alone, so those players had no snap share anywhere. Their combine rows were lost the same way,
and draft rows lost the PFR id that stands in when GSIS is missing. ADR-107's cross-check found
it through D.J. Moore's snap share.

**Survey** (2026-10-15, every nflverse PFR id: player master, rosters and snap counts 2012–2026,
draft picks, combine; 23,161 distinct). Besides letters and digits only `. ' - _` occur, and
never as the first or last character. Lengths run from 7 to 10. The old rule refused:

| source | refused by the old rule |
|---|---|
| player master | 232 of 22,688 ids |
| rosters | 46 ids (333 roster rows) |
| snap counts | 101 ids; 5,770 of 331,982 rows (1.7%), 35 of them in 2026 |
| draft picks | 128 of 11,176 rows |
| combine | 102 of 7,437 rows |

The historical build's snap-count bridge coverage was 0.9774 (6,733 of 6,889 player-seasons);
the remaining 2.3% was almost entirely this gap.

### Decision

1. **The rule.** A PFR id is 4–12 characters of letters, digits and `. ' - _`, begins and ends
   with a letter or digit, and contains a letter. Every observed id passes unchanged. Still
   refused: any other character (a space, `:`, `/`), punctuation first or last, a bare number, a
   float rendered as text (`12.0`), anything shorter or longer. Outer whitespace is still trimmed
   with its quality flag. The bridge's own rule is untouched: a PFR id claiming two GSIS ids is
   dropped (ADR-019).
2. **No retrain.** `intrinsic-cb-hurdle-v1`, `intrinsic-ros-v1` and `weekly-startsit-v1` keep
   serving, and from this build on they receive the corrected inputs for the affected players:
   * the feature schema is unchanged (no column added, renamed or re-typed), so the committed
     artifacts' feature-schema hashes still match and both builds run as before;
   * each model learned its features from the 95–98% of rows whose ids bridged. An affected
     player now enters with the values every other player has, not with the missing values the
     models associate with players who have no snap history. That corrects an input; it does not
     change a model;
   * a refit would change every player's published values in mid-season for a gap in 2–5% of
     training rows, and would replace three production artifacts with fits whose only evidence
     is the development comparison below. The sealed 2025 season is spent (ADR-077), so no
     out-of-time evidence exists for such a refit;
   * ADR-077 (§4) holds that any change to `RC1`'s outputs needs a fresh sealed season. That
     constraint governs the model: a refit, a feature, a fallback, a tuning. This change touches
     none of them. The fitted artifacts, feature definitions and code paths are unchanged. What
     changed is an identity step upstream of every feature, the same kind of correction a
     revised nflverse file makes. The sealed results are not re-scored. Their rows carried the
     gap at 1.1% (preseason, 12 of 1,103; rest of season, 576 of 53,259) and 0.4% (weekly, 75 of
     18,192), and each card says so.
3. **The training-data gap is on each card.** Every affected card states how many of its
   training rows lacked the snap, combine or role values (below), and that its next production
   refit trains on corrected data. The weekly-startsit-v2 shadow inherits the weekly gap. v1 and
   v2 read the same corrected rows from this build on, so the prospective comparison stays
   paired.
4. **Regression fixtures.** Real punctuated ids are accepted unchanged, and malformed ones are
   still refused (`tests/unit/test_identity_ids.py`). A punctuated id's snap rows survive the
   adapter and bridge to GSIS, and combine and draft rows keep theirs
   (`tests/contract/test_source_adapters.py`).

### Evidence

Two builds, A (old rule) and B (new rule), on the same cached nflverse frames with code otherwise
identical (a worktree of `main`). The live builds are as of 2026-10-15T12:00Z (week 5).

**Training data.**

| dataset | rows changed | what changed |
|---|---|---|
| historical (preseason) 2014–2025 | 520 of 11,604 (4.5%) | 148 rows gain a prior-season snap share and snaps per game; 134 gain combine measurements; `prior_season_role_rank` changes on 489 (148 newly known, the rest teammates re-ranked); depth context state on 147. Labels unchanged. |
| rest of season 2017–2025 | 19,218 of 455,109 (4.2%), 228 players | the preseason block as above, plus in-season snap share (mean, last 3, trend) on 3,933 rows |
| weekly 2017–2025 | 2,805 of 155,976 (1.8%) | 342 new rows: 16 players whose snap-only appearances never bridged (C.J. Ham, J.P. Holtz, C.J. Uzomah, Equanimeous St. Brown and others); 2,463 rows with changed snap features |

Snap-count bridge coverage in the historical quality report: 0.9774 → **0.9980** (6,875 of
6,889).

**Development evaluation** (rolling-origin development folds only; the sealed season is not
touched).

Same seeds, rules and code on both sides; only the datasets differ.

| | A (old rule) | B (new rule) |
|---|---:|---:|
| rest of season, `RC1` macro MAE | 9.862 | 9.851 |
| `RC1` macro pinball | 3.635 | 3.632 |
| `RC1` macro Spearman | 0.797 | 0.798 |
| `RC1` P10–P90 coverage · width | 0.869 · 32.5 | 0.868 · 32.2 |
| `RC1` − `R2` pinball, 95% CI | −0.8089 [−0.8326, −0.7865] | −0.8119 [−0.8361, −0.7900] |
| `high_capital_rookie` coverage (tightest v2 clause; attainable 0.898) | 0.766 | 0.763 |
| `ros_promotion_v2` | promoted | promoted |
| weekly, WC1 pinball | 1.1086 | 1.1062 |
| WC1 pair accuracy (lead over B2, bootstrap CI) | 0.6590 (+0.0228 [0.0188, 0.0269]) | 0.6594 (+0.0232 [0.0191, 0.0274]) |
| `weekly_promotion_v1` | pass, 6 of 6 | pass, 6 of 6 |
| preseason, `CB` macro MAE · pinball · Spearman | 21.980 · 8.148 · 0.749 | 21.993 · 8.151 · 0.749 |
| `CB` P10–P90 coverage | 0.803 | 0.800 |
| Phase-4 stage-B verdicts | identical | identical |

* **Rest of season and weekly.** A reproduces the committed reports. In Phase 11, three `RC1`
  columns differ in the last printed digit (top-K 0.558 against 0.557, P25–P75 coverage
  0.714 against 0.715, width 32.5 against 32.6), from nflverse revisions since. Weekly
  reproduces exactly on pinball and MAE. B moves every headline metric by thousandths, each in the
  improving direction, and changes no verdict. B's `high_capital_rookie` coverage, 0.763, is the
  committed value exactly, so the clause keeps its published 0.015 of headroom. The
  rest-of-season baselines are identical on A and B. The weekly baselines move too, because B
  scores 342 more rows (the snap-only appearances).
* **Preseason** (`evaluate-distribution`, the Phase-4 stage-B study). A and B reach the same
  verdict on every rule, and `CB` moves by thousandths (pinball +0.003, MAE +0.013).
  * *Both sides differ from the committed Phase-4 report, for a reason this change did not
    introduce.* On today's historical dataset the frozen rules select `A1`: calibration is
    decisive, and `CB`'s pinball lead is no longer decisive. The 2026-08-19 run selected `CB`.
  * Seed, rules, feature set, configuration, row counts, anchors and labels are all identical.
    Only the feature *values* differ, since `features.parquet`'s content hash has changed
    since `4e2fb4b`.
  * Whether that is nflverse revisions or builder changes is not isolated here. It is recorded
    as a separate investigation. It does not bear on this rule: the old and new rules agree.

This is the evidence for decision 2. The corrected data do not move any evaluated architecture
by more than its own noise, and no gate verdict changes. A refit would therefore buy no
measured accuracy to set against a mid-season change to every published value.

**Published outputs** (`build-current` and `build-ros`; both `build-ros` runs read the same live
preseason board, so the in-season comparison isolates the in-season layer).

* **Draft board.** D.J. Moore's expected points fall by 2.1 in half PPR, 4.4 in PPR and 4.3 in
  standard; he moves from 54th to 60th in the 12-team PPR preset. Five Bears teammates move by at
  most 0.31 points. Every other player moves by at most 0.07 expected VORP, through replacement
  level. Tier segmentation re-runs on the new values:
  * four presets are unchanged;
  * in three, one boundary moves by one rank;
  * 10-team PPR and 10-team standard each lose one deep tier (11 → 10 and 14 → 13), which
    relabels the tiers below it.
* **Rest of season.** D.J. Moore falls by 1.6–6.3 rest-of-season points (12-team PPR: rank
  118 → 128). His teammates move by at most 0.24 points. Rest-of-season tiers re-segment in 4 of
  9 presets.
* **Week 6.** Only D.J. Moore's projection changes: PPR median 9.23 → 8.42.
* **Usage and actuals.** Only D.J. Moore's usage changes: his five weeks now carry a snap share.
  Season actuals are unchanged.
* **Skill Tree.** D.J. Moore's snap share (0.514, 51.9th percentile) and 40-yard dash (4.42,
  79.2nd) are published where they read "not covered". The cohort gains him, so 183 other
  players' snap-share percentiles shift. `eda.py --check-artifact` compares 12,162 readings with
  0 mismatches and **0 explained differences**; ADR-107's one explained difference is gone.

Both builds pass their quality gates with 0 critical issues. The `malformed_pfr_id` and
`snap_rows_without_key` warnings no longer appear in the source metadata. In the live build,
games without a snap row fall from 9 to 5, and combine-linked players rise from 304 to 305.

### Consequences

* Registry `known_issues.pfr_id_with_period_refused` is resolved, and DATA_SOURCES §22's
  "Known identity gap" is closed.
* A draft board built before this change and one built after differ for the affected players.
  That is the correction, not drift.
* Fuzzy or name matching is still never used for PFR rows. The widened rule only stops
  refusing ids that nflverse itself publishes.

## ADR-109 — A player card forgets the caret its opening tap left

**Status:** accepted, 2026-10-15. **Relies on:** ADR-107, which measured the first-tap cost and
held the Skill Tree to it.

### Context

ADR-107 measured a long task of about 0.6–0.75 s, at 4× CPU, on the first tap inside any freshly
opened player card. It hit whichever tab the tap landed on, with or without the tree, and later
taps never paid it. ADR-107 recorded it as a property of the card.

A trace with input, editing and GC categories found the cause. A tap is a gesture, and it
places a collapsed selection (a caret) where it lands. The tap that opens a card lands on a
board row, leaving the caret in the board under the modal. On the next tap, the first inside the
card, Chromium's editing code re-canonicalises that stale caret: `canonicalPosition` →
`nextCandidate` walks the document for a valid position, and this board has about 37,000 nodes.
That walk took about 320 ms of the long task under the trace. The first tap replaces the caret,
so later taps pay nothing.

Variants measured on the same build (4×, under the same background load; long task · tap latency):

| | long task | tap latency |
|---|---:|---:|
| as is | 599 ms | 664 ms |
| `user-select: none` on the tabs, or on the board | 511–589 ms | about the same |
| the stale caret removed before the tap | 190 ms | 264 ms |

`user-select` does not help, because the caret is already placed when the card opens.

### Decision

When the card opens (right after `showModal()`), a collapsed caret in the document is removed
(`Selection.type === "Caret"` → `removeAllRanges()`). A range the reader selected on purpose is
never touched. Nothing else changes: no published value, layout, focus order or dialog behaviour.

### Evidence

`measure-skilltree.mjs` on the size model (Pixel 7, real taps, Event Timing). "Before" is `main`
at `88709a2`, built from the same source data.

| | 4× before | 4× after | 1× before | 1× after |
|---|---:|---:|---:|---:|
| fresh card's first tap on its own tab (5 cards), range · median | 592–672 · 616 ms | 160–208 · 168 ms | 120–176 · 136 ms | 40–56 · 40 ms |
| another player's tree (a fresh card's first tap): tap | 544–640 ms | 136–192 ms | 112–160 ms | 32–48 ms |
| another player's tree: tree on screen | 772–958 ms | 333–459 ms | 158–209 ms | 82–95 ms |
| card's own tab switch (non-first), median | 152 ms | 176 ms | 40 ms | 40 ms |
| cold activation: tap · tree | 176 · 672 ms | 168 · 676 ms | 40 · 391 ms | 40 · 395 ms |
| repeat activation: tap · tree | 192 · 247 ms | 176 · 204 ms | 48 · 61 ms | 48 · 58 ms |
| node detail | 168–208 ms | 160–200 ms | 48–56 ms | 48–56 ms |

The first tap now costs what any other tap costs. Every other row is unchanged within run-to-run
noise, and every target passes in all four runs.

Two tests guard it:
* Vitest: a caret is dropped on open and a real range is kept. The test fails when the call is
  removed.
* Playwright (mobile): a card opened by tap leaves no caret, and its first tab tap works. The test
  fails on the pre-fix build.

### Consequences

* The measurement script's rule is unchanged. A switch to another player's tree is still held to
  1.25× a fresh card's first tap on its own tab, and that baseline is now about 170 ms at 4×. The
  limit therefore falls from about 770 ms to about 210 ms, a tighter target the tree meets.
* ADR-107's "property of the card" note is resolved, not deleted.

## ADR-110 — Win My Matchup: a seeded joint simulation of two entered lineups, ranked lineup changes, and an opt-in ceiling-first waiver mode

**Status:** accepted, 2026-10-15, frozen before implementation. The owner asked for a weekly
matchup workspace inside My Leagues: enter the opponent's team, compare both starting lineups,
find actionable changes, optionally chase weekly upside with waiver pickups ("YOLO"), and press
Simulate for an understandable probability picture — static, lightweight, no login.
**Relies on:** ADR-096 and ADR-099 (`weekly-startsit-v1`, `quantile_distribution_v1`, the
measured same-game correlations), ADR-098 (served slices, `requiredKeys`, budgets), ADR-101
(availability), ADR-092 (the Opportunity Board's role predicate), ADR-106 (My Leagues, its store
rules, `lineup_assignment_v1`), ADR-107–109 (quiet loading, the card's performance fixes).

### What stays fixed

* **Nothing upstream reads this.** No model, artifact, schema, served file, rank, tier,
  threshold or projection changes. Win My Matchup (WMM) is a decision layer (PRD A2.2) over files
  the build already publishes.
* **The distributions are used as published.** Every player outcome comes from his own seven
  published quantiles under the metadata's tail rule. The weekly projections already contain
  their published game inputs (lines, opponent, venue), so no Vegas or opponent modifier is
  applied again.
* **No new predictive inputs.** The Skill Tree stays behind its firewall (ADR-107): WMM imports
  none of it. Role and net-add readings are eligibility evidence for YOLO only and never move a
  projection.
* **Availability governs eligibility, never a number** (ADR-101). No projection is multiplied by
  an appearance rate. Questionable and uncertain players are simulated "if active", labelled.
* **Existing tools are untouched.** `lineup.ts` (sums of individual quantiles, not team
  quantiles), `startsit.ts` (two-to-four-player `bestOfSet`), Rising Stars' conjunction, the
  leagues contract and every ADR-107–109 fix keep their behaviour. WMM reuses their functions; it
  does not stretch `bestOfSet` into a team simulator.
* **Static.** No backend, account, upload or vendor call. Nothing about a league or an opponent
  enters a URL.

### 1. Where it lives

A sub-view of the active league's workspace, chosen by a two-tab row (*Lineup* · *Win My
Matchup*) and carried in the URL as `panel=wmm` (no league data). It is not a top-level tab. Its
code, stylesheet and worker are lazy chunks: opening My Leagues downloads none of them, and the
worker loads on the first simulation.

### 2. Inputs and completeness

* **The league:** its scoring and size presets, starter counts and the reader's roster
  (ADR-106). **The week:** the build's weekly target week. Both lineups use the league's starter
  slots (QB, RB, WR, TE, ordinary RB/WR/TE FLEX; DST and K are not modelled).
* **My baseline** is my current starting lineup, imported from the saved roster.
* **The opponent** is entered slot by slot through the shared player picker: positional and FLEX
  eligibility, slot counts and unique assignment are enforced. Bench/IR entry is optional (it
  only removes known-owned players from YOLO). A player cannot be on both teams; a later roster
  edit that creates an overlap blocks simulation until it is resolved. **The opponent's lineup is
  simulated exactly as entered — never optimised.**
* **Each starter slot is in one state.** Only the first five may enter a simulation:

  | state | when | contributes |
  |---|---|---|
  | modelled | a published distribution for the target week and scoring (upcoming, or locked with its pregame distribution) | a draw from his distribution; "if active" when questionable/uncertain |
  | final | locked (kicked off) and the reader entered a confirmed final score, in the *with finals* scenario | that score, exactly once |
  | bye | his team is on bye | 0, printed as a known zero |
  | confirmed zero | out, doubtful or unavailable under the policy, and the reader chose *Count as 0* | 0 |
  | confirmed empty | an empty slot the reader chose *Leave empty (0)* for | 0 |
  | **blocking** | an empty slot not confirmed; out/doubtful/unavailable not confirmed; no record, another week's record, no line posted, unknown kickoff, an unresolved id, locked without a distribution and no final; a player on both teams | nothing — Simulate is disabled and the slot is named |

  An unknown player, a missing distribution or an unfilled slot is never an unnoticed zero.
  Missing projections never fall back to rest-of-season points or last week's statistics.

### 3. The simulation (`matchup_sim_v1`)

* **Marginals.** `quantile_distribution_v1` knots (the seven quantiles, sorted, plus a knot at 0
  and 1 extended by `tail_lower_factor` and `tail_upper_factor` from the build metadata), read as
  a piecewise-linear inverse CDF at `u ∈ (0, 1)`. q90 is an upside percentile, not a maximum: a
  draw reaches the upper knot. Negative values are kept. No normal or uniform substitute.
* **Joint.** A Gaussian copula per NFL game (`game.game_id`), across both fantasy teams.
  * The latent correlation is the metadata's `correlation.pairs[key].rho` — the latent value
    the build converted from its Spearman measurement by `2 sin(π r / 6)` — never `spearman`.
  * Key: same NFL team → `teammates:<positions sorted>`; same game, other team →
    `opponents:any` (Start/Sit's `pairCorrelation` rule). An unmeasured key is 0, and the result
    says which pairs were unmeasured. Different games are independent.
  * **Validation, no repair.** A game block's matrix must be finite, symmetric, unit-diagonal,
    `|ρ| < 1`, and factor by Cholesky with every pivot > 1e-9. A block that fails is simulated
    **independently**, and the result names the game. There is no nearest-PSD projection,
    shrinkage or invented value.
* **Randomness.** A fixed seed and a counter-based generator: player `p`'s innovation in draw `d`
  is a function of `(seed, p's canonical id, d)` only. Pressing Simulate again gives the same
  answer; reordering slots or players changes nothing.
* **One draw.** One outcome per unique active player. Each team total sums its slots once each
  (a FLEX occupant is counted only in FLEX), plus fixed contributions. The margin is mine minus
  the opponent's. Disjoint slot-group totals (QB, RB, WR, TE, FLEX) come from the same draw.
* **Ties.** Team totals are compared at 0.01 points (each total rounded to hundredths). Equal is
  a tie. Win, tie and loss are reported separately; nothing splits a tie into a half-win.
* **Not used:** `marginSigma` (two fully simulated lineups already carry that uncertainty;
  adding it would double-count), appearance rates, and products of group probabilities.
* **Draws.** Start at **8,192**; the engine refuses more than **65,536** (the hard cap). The
  frozen count and convergence rule are decided by this measurement, recorded below **before**
  any recommendation example is evaluated:
  1. the headline's 95% numerical half-width (binomial, worst case p = 0.5) is ≤ 1.1 points,
     and the seed-to-seed SD on realistic lineups is within 20% of the binomial SE;
  2. the median paired SE of a single-swap ΔP(win) is ≤ 0.5 points;
  3. the rounded headline equals a 1,048,576-draw reference (offline only) within ±1 point for
     ≥ 95% of test lineups.

  If any fails, the count doubles (up to the cap) while the CPU targets hold.
* **Outputs.** P(win/tie/loss) and the win's numerical SE; a margin histogram on fixed bins
  shared by every variant of one run; team totals p10/p25/p50/p75/p90 and mean; per slot group,
  each side's p10/p50/p90 and P(my group outscores theirs) and P(tie); for proposals, the paired
  ΔP(win) with its paired SE and Δ of my total's p50 and p90.
* **Wording.** Headlines are whole percents ("<1%", ">99%" at the extremes); ties print to 0.1.
  Simulation noise is printed as ±1.96·SE, and kept apart from model uncertainty: the numbers
  assume the published distributions and correlations are right. A proposal's change is
  reported as a difference only when |Δ| > 1.96·SE_paired **and** |Δ| ≥ 0.5 points; otherwise
  it is "within simulation noise".

### 4. Scenarios, locks and finals

This is not live scoring. **Pregame** simulates every starter, locked or not, from his published
pregame distribution. **With finals** replaces a locked starter's distribution with the final
score the reader confirmed. Each scenario is its own simulation with its own fingerprint, and
the result says which it is. An in-progress game is never conditioned on its current score, and
the page says so: there is no remaining-game model.

### 5. Proposals and common random numbers

* **Normal mode** evaluates the three `lineup_assignment_v1` proposals (Median, Floor, Ceiling)
  and bounded single bench swaps (per bench candidate, its best starting slot by q50 gain and by
  q90 gain: ≤ 20), deduplicated, with the baseline. Locks, pinned players, IR and roster capacity
  are respected because only candidate-kind players move. Ranked by P(win). The label is "best of
  N evaluated lineups", never "optimal".
* **Coupling.** Every variant reuses the baseline's draws. In each game, the variant's block is
  the baseline's active players (canonical order) followed by the variant's new players, so the
  baseline players' latent values are the leading Cholesky block — bit-identical across
  variants. If the extended block fails validation, that block is independent in that variant
  only, and the variant is flagged "coupling reduced".
* **Bounds.** ≤ 32 variants per run (baseline, ≤ 23 normal, ≤ 8 YOLO); ≤ 48 unique players;
  per-group detail only for the baseline and a previewed variant.
* **Applying.** Simulating, previewing, toggling modes, refreshing data or switching leagues
  never changes a roster. *Apply* commits one roster edit through the league store (with its
  revision check) and offers *Undo*.

### 6. YOLO (`yolo_ceiling_v1`)

Opt-in per league, off by default. It prioritises weekly upside; it does not promise a better
chance to win. A potential pickup must pass **every** gate:

1. **This week.** `readWeek` says `candidate` (a distribution for this week and scoring, an
   upcoming game, a known future kickoff, start-eligible), and `featureable` holds (Pick of the
   Week's policy: not out, doubtful, reserve, released, unsigned, inactive, contradicted or
   season-over).
2. **Rising role.** The Opportunity Board's own predicate, `passesFilter(candidate, "role")`: a
   measured upward `role_change_v1` on his position's leading metric.
3. **High net adds** from the current behaviour snapshot. The population is the league block's
   published Opportunity rows (projected and unprojected) at his position with
   `behavior_available` and `net_add_count > 0`. The threshold is the ceiling of that
   population's median (`quantileAt`, linear). The population must hold ≥ 5 rows, and the
   snapshot must be ≤ 48 hours old at the reader's clock. A missing or stale feed, a small pool or
   a missing count qualifies nobody: none is a positive signal. This is **not** Rising Stars'
   momentum (`behavior_trend_v1`), which YOLO neither reads nor changes.
4. **Ceiling.** His q90 is above the q90 of the incumbent at a starting slot he can legally fill
   whose occupant can move (a locked or pinned occupant cannot). A confirmed-zero or confirmed
   empty slot's incumbent counts as 0.
5. **Not known to be owned.** Not on my roster (any group), not among the opponent's starters,
   bench or IR, and not marked unavailable by the reader.

Qualifiers are ranked by ceiling gain (his q90 minus the incumbent's), then his q90, then id: ≤ 3
per position and ≤ 8 in all are simulated. Each shows the incumbent and target, both q50 and q90,
the net-add count beside the threshold, the pool size and the window, the role change and its
weeks, and ΔP(win). When the ceiling rises and P(win) falls, the page says so plainly.

**Measured coverage, frozen with the rule** (live build of 2026-10-15, target week 6, 24-hour
Sleeper window, `redraft-12`/PPR; identical in every block that day). Positive net-add pool sizes
QB 10, RB 20, WR 18, TE 5. Thresholds QB 49,065, RB 57,568, WR 55,110, TE 42,482. At or above
the threshold: QB 5, RB 10, WR 9, TE 3. Of those, with a rising role: QB 2, RB 7, WR 5, TE 3,
all with a week-6 distribution. A 75th-percentile rule left QB 1, RB 4, WR 2, TE 2 and was
rejected as too narrow for a waiver list. The TE pool sat exactly at the minimum of 5 that day,
so a quieter day leaves TE without YOLO candidates — the intended, stated outcome.

Ownership elsewhere in the league is unknown, so results read "potential pickups — availability
unverified". The reader may mark a player *Available* or *Unavailable*. *Apply* requires
*Available*, and a drop when the incumbent has no free bench slot. It is one atomic roster edit
with *Undo*; no platform transaction is implied. Bench players with a higher ceiling are listed
separately as bench upgrades.

### 7. Persistence (`jeisey-tiers.win-my-matchup`, version 1)

* **A separate document** under `jeisey-tiers:win-my-matchup@<base path>`. It cannot erase or
  rewrite the leagues document, and an older build that knows nothing of it is unaffected.
* **Contents:** `{format, version, revision, entries[], prefs}`.
  * An entry is keyed by league id, season and week. It holds the opponent's name (≤ 40
    characters), starters by slot, and others (bench/IR, ≤ 14). It also holds the confirmed-empty
    slots for both sides, count-as-zero player ids, finals (≤ 30, |points| ≤ 100, two decimals),
    availability marks (≤ 24), and `rev` and `updatedAt`.
  * `prefs` holds YOLO on/off per league (≤ 6).
  * No results, projections or player names are stored.
* **Bounds:** ≤ 4 weeks per league and ≤ 12 entries, oldest week first out.
* **ADR-106's store rules, unchanged in substance:**
  * strict validation;
  * a backup before anything unreadable is replaced, and *protected* when no backup can be kept;
  * a newer version is read-only;
  * per-entry revisions refuse a stale tab's edit;
  * `storage` events, so other tabs follow;
  * only edits write;
  * blocked or full storage keeps edits in memory and says "Not saved".
* **Week rollover.** Only the entry for the build's target week is current. If none exists and
  an earlier week's does, the page names that opponent and week and offers *Reuse for week N*
  (starters and others are copied; finals, confirmations and marks are not) or *Start fresh*.
  Results are never stored, so no earlier week's result can be shown as current.

### 8. Execution

* One lazy, dedicated module Worker runs the engine. It receives compact, validated numeric input
  (knots, game and team codes, slot lists), never the DataStore.
* Every run carries a request id and an input fingerprint. The fingerprint covers the engine
  version, seed, draws, build id, model version, distribution rule, correlation table, scoring,
  week, league id, both lineups, fixed contributions and the scenario.
* A superseded or cancelled run is terminated, and a response whose id or fingerprint is not
  current is dropped.
* Results are cached in memory (≤ 6, by fingerprint) and never re-rendered by the global
  board. Unmount and league switches terminate the worker.
* Without a working Worker, a sliced main-thread run (≤ 512 draws per slice, yielding between
  slices) is used, or the page says simulation is unavailable. *(Amended after measurement:
  slices are time-budgeted and the summary is sliced too — see the implementation evidence.)*
* Nothing simulates during render, per keystroke or in the background: only *Simulate*,
  *Find changes* and *Preview* start a run.

### 9. Performance targets (frozen before implementation)

These are measured on the repository's throttled phone benchmark: Pixel 7 viewport, 4× CPU, the
production-shaped board.

| | target |
|---|---|
| baseline simulation, click to painted result (code loaded) | ≤ 500 ms |
| bounded recommendation run (≤ 32 variants), click to painted | ≤ 1,500 ms |
| WMM-induced main-thread long task during a run | none > 50 ms |
| *Cancel* to controls usable | ≤ 100 ms |
| opponent picker keystroke, opponent pick | ≤ 200 ms (My Leagues' target) |
| maximum lineups (15 starters a side) baseline run | ≤ 500 ms |
| retained heap growth over repeated simulate / switch cycles | ≤ 2 MB |
| worker transient memory per run | ≤ 4 MB of result arrays (32 × draws × 4 B + group detail) |

Byte budgets — opening WMM, the first simulation (worker), turning YOLO on, and repeats at 0 B —
are the measured cost plus a margin, as ADR-106 set them, recorded in Evidence. No existing
budget changes.

### 10. Limitations, stated on the page

* **Not calibrated as a team probability.** Player distributions and pairwise head-to-head
  accuracy were evaluated; whole-lineup sums and matchup probabilities were not. The build
  saves no out-of-fold weekly predictions, so a development-only aggregation diagnostic is not
  practical here. WMM's figures are estimated scenario probabilities under these assumptions:
  * the published marginals;
  * the same-game Gaussian copula with pairwise correlations measured on PPR starters;
  * independence across games.

  Numerical stability does not prove forecast accuracy.
* **Covers the modelled offensive lineup only.** Kickers and team defenses are not modelled, so
  this is not a full fantasy-team win probability.
* Conditional on appearing: "if active" players are simulated as playing.
* No in-game conditioning.
* Ownership is unknown.
* The behaviour feed is one 24-hour snapshot.

### Evidence — the draw count, frozen before any recommendation example (2026-10-15)

`web/tests/matchup-convergence.test.ts` (offline; skipped unless pointed at a build) on the live
2026-10-15 build (`2026w05-intrinsic-ros-v1-20261015T113222Z`, target week 6, PPR). The setup:
* 60 random matchups, 1 QB, 2 RB, 2 WR, 1 TE and 1 FLEX a side, from each position's weekly
  decision pool (QB 24, RB 48, WR 60, TE 24), with real games, teams and latent correlations;
* one single-player swap per matchup;
* 20 seeds per draw count;
* a 1,048,576-draw reference built from 16 independent 65,536-draw runs, so the engine's cap is
  never lifted.

The reference P(win) ranged 0.08–0.87 (median 0.55), and the swaps' |ΔP(win)| had median 4.7
points and maximum 18.3. Report: `docs/experiments/win-my-matchup-2026-10-15/convergence.json`.

| draws | 95% half-width, worst case | seed SD ÷ binomial SE, median (range) | paired SE of a swap, median | rounded headline within ±1 of reference | ms per 2-lineup run (Node, unthrottled) |
|---:|---:|---:|---:|---:|---:|
| **8,192** | **1.08 pts** | **0.96** (0.58–1.50) | **0.38 pts** | **99.2%** | 33 (23 after the engine work below) |
| 16,384 | 0.77 pts | 0.94 (0.72–1.26) | 0.27 pts | 100% | 69 (46) |
| 32,768 | 0.54 pts | 1.01 (0.65–1.36) | 0.19 pts | 100% | 137 (93) |

Every rule passes at 8,192:
1. The half-width is ≤ 1.1 points, and the median SD ratio is within 20% of 1. The range is
   wide because each SD is estimated from 20 seeds, whose own SD is about 16%.
2. The median paired SE is ≤ 0.5 points.
3. At least 95% of rounded headlines are within ±1 point.

**`MATCHUP_DRAWS` is frozen at 8,192**, the cap stays at 65,536, and the page prints the
numerical noise beside every headline and difference. This was decided before any recommendation
example was evaluated.

### Evidence — implementation, performance and budgets (2026-10-15)

**Amendments made after measurement.** None changes a published number or the method. Each was
needed because a frozen target was missed on the first measurement.

* **Execution (§8).** Without a Worker, the run takes slices of about 8 ms of work, in 64-draw
  steps, instead of fixed 512-draw slices, and the summary is built piece by piece
  (`Run.summarize`: the bins, then each lineup, then each slot group). The first 512-draw slice
  ran on cold code, and the one-piece summary was a single task, measuring 87–164 ms at 4×.
* **Paint.** A new result paints in three frames: the headline first, then the chart and totals,
  then the slot groups and lineup changes. YOLO's evaluated evidence follows one frame after the
  change list. The lineups and finals editor are memoized, so a result arriving no longer
  re-renders them. The chart draws each side's bars as one path, and starts at the last measured
  width rather than drawing once at 640 px and again a frame later.
* **Preparation.** Lineup changes are built in pieces (`normalProposalSteps`; YOLO proposals one
  at a time), yielding whenever 8 ms of work is spent.
* **Engine.** `matchup_sim_v1` keeps its definition and got faster:
  * Acklam's coefficients are hoisted out of `normalQuantile` (shared with Start/Sit; it
    allocated four arrays and a closure per call);
  * each draw's word is computed once;
  * typed arrays are copied with `slice`;
  * a same-game block's first player reads his own uniform. His Cholesky row is exactly `[1]`,
    so Φ(Φ⁻¹(u)) = u: exact, with one Φ fewer per block per draw.

  Re-running the convergence experiment reproduced every statistic. The report changed only in
  run times and in three values at the sixth decimal. 8,192 draws now take 23 ms.

**Interaction cost and memory.** `web/tests/e2e/measure-wmm.mjs` measured on the size model. The
setup:
* the production-shaped board, with the behaviour snapshot re-stamped current;
* Pixel 7 viewport, 4× CPU through CDP;
* the largest legal matchup: 15 starters a side (2 QB, 4 RB, 4 WR, 2 TE, 3 FLEX) and a 10-player
  bench, all playable players from the build.

There were three runs on a shared VM, whose speed varied ±30% between runs (the same loop took
162–263 ms). **CDP's CPU throttle does not reach a dedicated worker:** the same loop took 38–63
ms in the worker against 162–263 ms on the page. So beside each measured time the table gives a
stricter estimate, which adds 3× the worker's own compute time, as if the worker ran at the
page's throttled speed.

| | target | measured (3 runs) | with the worker scaled to 4× |
|---|---|---|---|
| open the tab, click to painted | — | 450–543 ms | — |
| first *Simulate* (worker created, cold code), click to the whole result painted | ≤ 500 ms | **323–418 ms** | 584–754 ms ✗ |
| later *Simulate* after an opponent edit (12 runs) | ≤ 500 ms | **166–367 ms** | 292–616 ms (11 of 12 ≤ 500) |
| *Evaluate changes and pickups* (12 lineups: baseline, 10 changes, 1 YOLO pickup) | ≤ 1,500 ms | **252–296 ms** | 579–763 ms |
| preview a proposal | — | 43–59 ms | — |
| *Cancel* to *Simulate* usable | ≤ 100 ms | **42–78 ms** | |
| picker keystroke · pick | ≤ 200 ms | **18–66 · 87–193 ms** | |
| main-thread long tasks during a run (21 run windows) | none > 50 ms | **none in 17; 53–61 ms in 4** ✗ | |
| retained heap growth over 4 switch-and-simulate cycles | ≤ 2 MB | **115–140 kB** | |
| workers alive after a league switch · before the first *Simulate* | 0 · 0 | **0 · 0** | |
| performance entries before anything was asked | 0 | **0** | |
| no-Worker fallback: *Simulate* · *Evaluate* | — | 696–760 · 893–1,058 ms; long task none, 51 or 59 ms | |

Results against the frozen targets:
* **Every time target holds as measured** on the repository's benchmark.
* **Two misses.**
  * Under the stricter worker estimate, the cold first simulation is 584–754 ms. On a phone,
    the first press after opening the tab will probably take longer than 500 ms. Later presses
    stay within target (11 of 12, all but one run on a contended VM).
  * Four of 21 run windows still had one long task of 53–61 ms, 3–11 ms over the target. Each
    was one frame of style, layout and paint, or a React commit, inserting a result piece.
    Before the work above, most windows had one of 74–117 ms, and the fallback had 87–164 ms.
* **Memory.** Worker memory per run is within §9 by construction: 12 lineups use about 1.3 MB of
  result arrays, and the 32-lineup cap about 2.4 MB plus 330 kB for each detailed lineup.

**Byte budgets** (`verify-budget.mjs`, size model; CI gates them):

| | measured | budget |
|---|---:|---:|
| opening WMM (its chunk and stylesheet; no data) | 26,320 B | 30,000 |
| first *Simulate* (the worker) | 5,447 B | 7,000 |
| repeat simulation | 0 B | 0 |
| turning YOLO on (`inseason_opportunity/<block>`, `player_usage/all`) | 112,525 B | 125,000 |
| a first visit that opens WMM, total · data | 425,646 · 121,958 B | 450,000 · 150,000 |

The engine is not in the view's chunk; it is fetched only by the no-Worker fallback (4.7 kB
gzip). Every existing budget is unchanged and passes. The entry bundle grew by 78 B, for one
shared rule: a disabled primary button now looks disabled. That defect also affected My Leagues'
settings *Save* and *New league*.

**Tests.**
* Vitest: 1,022 tests pass (one offline experiment skipped). WMM's are:
  * `matchup.test.ts`, 36 tests: validation, the generator, invariance, oracles, Start/Sit
    agreement, tails, correlation and its fallback, CRN, slicing and the block leader;
  * `wmm-storage.test.ts`, 21;
  * `wmm-setup.test.ts`, 19: slot conditions, proposals, YOLO gates and the 17 → 22 acceptance
    fixture;
  * `matchup-client.test.ts`, 8: worker, cancellation, stale answers, fallback and its yields;
  * `wmm-ui.test.tsx`, 7.
* Playwright: 300 tests pass on chromium, mobile and a11y, including `wmm.spec.ts` (lazy
  loading, the full flow through Undo, reload and league switch, rollover, Sunday's locks and
  finals) and WMM's axe scans at 1280 and 390 px. `smoke-chromium` passes (15).
* `verify:board` passes on all six fixture builds.
* The Pages-path build passes.
* Ruff, mypy and pytest pass (2,030 tests), and the fixture pipeline and `validate-artifacts`
  pass with 0 critical.

**Visual QA.** `web/tests/e2e/capture-wmm.mjs` captured 51 screens of the fixture build:
* widths 320, 390, 768, 1024, 1280 and 1440 px;
* short heights 390×600 and 1280×720;
* the Sunday finals scenario at 390 and 1440 px.

None overflowed, clipped, truncated or logged a console error
(`docs/visual-qa/2026-10-15-win-my-matchup/fixture`). Review by eye found the disabled-button
and "Best of 0 evaluated lineups" wording defects, both fixed.

**Follow-ups, not done here.**
* Remove the remaining 53–61 ms frames, for example by memoizing the YOLO panel's props.
* Measure on a real phone whether the cold first worker run exceeds 500 ms.
* Regenerate development-fold out-of-fold weekly predictions, so a team-aggregation calibration
  diagnostic becomes possible (§10).


## ADR-111 — One player search in a dialog, Start/Sit's empty cards as add buttons, and a compact phone card header

**Status:** accepted, 2026-10-15. **Amends:** ADR-093 decision 4 (`/` and Escape), ADR-096 §6A.11
(the deck's empty slots), the Phase 9A sheet (the verdict row on a phone). **Relies on:** ADR-106
(the dialog shell and the shared combobox), ADR-109 (the dropped caret).

A frontend usability pass. No model, value, artifact, contract, URL parameter, saved league or
Win My Matchup document changed.

### Context

* **Search.** The control strip's search was an inline box. It pushed to the URL on a 220 ms
  debounce, so the board behind it re-filtered while a reader typed, and a pause mid-name
  applied a half-typed query. It offered no list of players, so a reader could not tell two
  namesakes apart or see that a position filter was hiding the one they meant. On a phone it was
  inside the folded settings panel. My Leagues already had the pattern the owner preferred: a
  dialog with the query and its results together (ADR-106).
* **Start/Sit.** The A–D placeholders were inert. The only way to add a player was the week
  board's + button, below the fold on a phone.
* **The card on a phone.** Everything above the tabs — portrait, rank chips, rank sentence, hero
  rank, verdict row — took 288 px of a 390 px-wide screen and 352 px at 320 px. On a 390×560
  screen the tab's own panel was 134 px tall.

### Decision

1. **One search component.** `components/PlayerPickerDialog.tsx` is the shared `Modal` (moved to
   `components/`, its rules moved from `leagues.css` to `base.css`) around the shared
   `PlayerCombobox`, extended with `persistent` (results stay on screen), `autoActive`,
   `onSubmit` (Enter with nothing highlighted), `initialQuery` and disabled options. My Leagues,
   Win My Matchup and Trade keep their pickers as they were; the board search and Start/Sit's
   picker are the same component.
2. **The board search is a dialog.** A **Search players** trigger replaces the box, on the five
   boards a search filters (not on Trade, POTW, Data or My Leagues, where it filtered nothing).
   * The pool is the open board's rows for the reader's preset, already loaded
     (`data/boardSearch.ts`); no request is made and no other preset is loaded.
   * Results use the boards' own `matchesSearch`, so the dialog's count is the board's count
     (`data/playerSearch.ts`): names starting with the query first, then the board's order.
   * Choosing a player resolves him by canonical id and applies his name as `search`. A position
     filter (or an Opportunity *Show only* filter) that would hide him is cleared and the change
     is stated on the board; nothing else changes. Enter with nothing highlighted, or *Show all N
     matches*, applies the query as typed.
   * One `pushState` per applied search; cancel, close, backdrop and Escape apply nothing.
   * The applied search is shown above the board with *Change* and *Clear search*.
   * `/` opens the dialog (no longer unfolds the phone panel to focus a box), never in a form
     control, an editable element or while any dialog is open.
3. **Empty deck cards are buttons** that open the same dialog over this week's projections. A
   choice is appended once (`addToDuel`, which never removes). Players already chosen, or with no
   distribution this week, are listed with the reason and cannot be chosen. A comparison whose
   last places are held by ids this build has no projection for disables the card and offers
   *Remove it/them from the link*. Below 768 px with two players chosen, the empty card is a
   44 px full-width row rather than hidden.
4. **The card's header on a phone opens compact.** Name, position, club, a status worth stating,
   close, and *Expand details*. The rest of the rail is behind the toggle, capped at half the
   screen when open. The choice persists across tabs and players and resets on close. The sheet
   is full height on a phone, as artboard 1b specified, so the tabs do not move between tabs.
   Above 767 px nothing changes.

### Alternatives considered

* **Keep the inline box and add a dropdown.** Rejected: the board still re-renders per
  keystroke, and a dropdown under a box inside a folded phone panel is the finicky interaction
  being replaced.
* **A new `player=` URL parameter** so a choice names exactly one player. Rejected for this pass:
  it changes the public URL contract, and a name search already reveals the player; a namesake
  whose name contains his stays visible beside him, which the page does not hide.
* **Lazy-load the dialog.** Rejected: it costs a loading flash on the most frequent action for
  3.8 kB, and every budget has room.
* **Keep the verdict row on the compact phone header.** Rejected by the owner's brief: the
  compact header is a couple of rows, and the verdict is one tap away beside the tabs.

### Evidence

Captures (`docs/visual-qa/2026-10-15-search-and-header/`, in-season fixture, Puka Nightingale's
card):

| viewport | header before → compact | tab panel before → compact |
|---|---:|---:|
| 390×844 | 288 → 81 px | 401 → 617 px |
| 390×560 | 288 → 81 px | 134 → 345 px |
| 320×640 | 352 → 81 px | 147 → 422 px |
| 820×1180 (tablet), 1440×900 | unchanged (209 px, 766 px rail) | unchanged |

No horizontal overflow at any capture, and no console error.

Payload budgets on the size model (`verify:budget`, all met): first visit 327.4 → 331.2 kB of
450 (the dialog and combobox now in the entry bundle; data unchanged at 76.0 of 150); Start/Sit
+56.4 of 60; My Leagues +70.5 of 80; card +23.9 of 30; Skill Tree +16.5 of 25; Win My Matchup
+26.3 of 30; cold My Leagues 401.7 of 450.

### Consequences

* The search no longer has a debounce; nothing reaches the URL until a choice or an apply.
* Tests that typed into the old box now drive the dialog. New: `player-search.test.ts`, the
  ADR-111 blocks in `controls.test.tsx`, `app.test.tsx`, `startsit-view.test.tsx` and
  `skilltree.test.tsx`; Playwright `search.spec.ts` and the header block in `mobile.spec.ts`.

## ADR-112 — ESPN's public roster and start percentages: captured daily, published beside the boards, never a value

**Status:** accepted, 2026-10-17. **Amends:** ADR-087 (ESPN was `disabled` as a data source;
headshots unchanged), ADR-088 and ADR-089 (the claim that no rostered percentage could be
sourced), `docs/DATA_SOURCES.md` §16.4 and §17. **Relies on:** ADR-011 (nflverse-first joins),
ADR-019 (the poisoned crosswalk index), ADR-038 (the append-only store), ADR-092 (the
Opportunity Board's filters), ADR-098 (the serving layout), ADR-107 (lazy bucket families).

### Context

Waiver research needs two things the site could not show: how widely a player is already
rostered, and whether interest in him is rising. Sleeper's add counts measure transactions,
so a large count can mean heavy churn at any roster level, and they say nothing about the
level itself. ADR-088 checked four routes to a rostered share and found all four closed; one
was ESPN, then `disabled`. The owner asked for ESPN's public roster and start percentages
end to end and authorized revisiting that decision.

**What the probe established** (`docs/source-probes/2026-10-17/espn-ownership/`, reproducible
with `scripts/probe_espn_ownership.py`):

* ESPN's fantasy read API answers without a login. The global `/seasons/2026/players` route
  ignores the contents of `X-Fantasy-Filter`. With any filter it returns all 11,618 players (45 MB
  decoded for the full view); without one it returns 50. The league-default route honours
  `limit`, `sortPercOwned` and the stats/rank filters. Its count equals its own
  `X-Fantasy-Filter-Player-Count` (1,052), and it covers exactly the global list's
  QB/RB/WR/TE/K/DST players carrying an ownership object, with 0 value disagreements.
* With stats and per-period ranks filtered out server side, one request is 463 kB on the wire
  and 2.5 MB decoded. It yields 962 QB/RB/WR/TE rows, and every one carries both `percentOwned`
  and `percentStarted`.
* The scale is percent, 0–100, at two decimals. `percentStarted` ≤ `percentOwned` on every row.
* `scoringPeriodId` changes nothing: 0, 1, 5, 6, 7 and omitted returned byte-identical ownership.
  The season object's `currentScoringPeriod` was 6.
* `ownership.date` is per player and clusters at :30 past the hour. 31 low-roster rows were
  stamped more than a day before the probe. That is consistent with "last changed", but not
  verified.
* 885 of 962 rows resolve through the verified `espn_id` crosswalk (nflverse 2026 + 2025 rosters).
  **All 268 rows rostered ≥ 1% resolve**, none is ambiguous, and the 77 that do not resolve are
  all under 1%.

**What the probe could not establish:** the denominator of `percentStarted`, which week's
lineups it counts, what `ownership.date` means, and the window of `percentChange`.

**Rights.** ESPN links the Disney Terms of Use (last updated 2024-05-24). §2.A and §3.G limit use
to personal, noncommercial use. §2.B.x prohibits automated access or extraction "using a robot,
spider, script, or other automated means", data mining and web scraping. §2.A grants "no right to
reproduce, distribute, communicate to the public". No sanctioned public API exists.
`lm-api-reads.fantasy.espn.com/robots.txt` answers 403. The project owner reviewed these
clauses on 2026-10-17 and chose to enable the capture and public display for this
non-commercial project, with attribution. **This is recorded as an owner decision, not as legal
clearance and not as a reading that the terms permit it.**

### Decision

1. **Source.** `espn_fantasy_ownership`, `allowed_optional`, `non_commercial_only`, with the
   terms, the owner decision and the revisit conditions in `config/source-registry.yaml`. Its
   forbidden roles are intrinsic, rest-of-season and weekly features, DraftValue, tier and
   replacement-level inputs, and any critical dependency. The forbidden-feature guard refuses
   its field names and its lineage.
2. **Capture** (`ffdraft capture-espn-ownership`, `src/ffdraft/sources/espn.py`,
   `src/ffdraft/ownership/capture.py`).
   * The run makes two requests: the league-default universe with the verified filter, and the
     201-byte season object for context.
   * Transfer is bounded: 8 MB on the wire, 40 MB decoded, 3 attempts with 2 s / 4 s backoff, and
     no retry on a non-429 4xx.
   * A response is refused when its rows differ from ESPN's own count or reach the requested
     limit. That is how an ignored filter, a truncated list and an empty body are each caught.
   * Only the id, position, a diagnostics-only name, `percentOwned`, `percentStarted`,
     `percentChange`, `leagueType` and `date` are normalized. ADP, auction values, ranks,
     projections, stats and outlooks never leave the adapter.
   * Each row is validated: a percentage outside [0, 100] or non-finite is nulled and flagged, a
     missing start share stays null, conflicting duplicate ids fail closed, and a future stamp
     is nulled.
   * The capture is validated before it is written, as an append-only, hashed snapshot under
     `ownership/espn_fantasy_ownership/{season}/`. A capture that fails leaves the previous one
     newest.
   * There is at most one capture per America/New_York day. A valid capture already retained
     today is reused without calling ESPN, and it keeps its own key and time.
3. **Workflow.** One `daily-refresh` step: in season only, never on a news slot, honouring
   `skip_capture`, `continue-on-error`. It runs before the store is validated and pushed.
   `validate-market-history` re-hashes the new prefix, and the summary carries the step's
   outcome and log.
4. **`espn_ownership_v1`** (`src/ffdraft/ownership/history.py`).
   * Identity runs from each Opportunity Board player through his registry `espn_id` and never
     from ESPN or by name. ESPN adds no player.
   * Every board player gets one state: `observed`, `stale` (latest capture older than 36 h at
     build time; values kept and labelled, never refreshed), `not_published`, `invalid`,
     `no_espn_id` or `ambiguous_espn_id`.
   * The start state is independent of the roster state: `observed`, `not_published`, `invalid`
     or `no_reading`.
   * A change is current minus a retained baseline, in **percentage points**. The baseline is
     the capture nearest the target age inside 18–30 h (1-day) or 156–180 h (7-day), the earlier
     one on a tie. Its value, its time and the actual span are published. Without a qualifying
     capture the state is `insufficient_history`. When that capture lacks the player it is
     `no_baseline_reading`, and when the league type changed it is `incomparable`. Nothing is
     interpolated, backfilled or carried forward.
   * No start-share change and no started-among-rostered ratio is published: neither the
     denominator nor the week is stated by ESPN, and lineup cadence would read as a trend.
5. **Artifacts.** `espn_ownership.json` is one record per Opportunity Board player.
   `espn_ownership_series.json` holds one record per player with a point, at most 28 days, one
   point per retained capture, with ESPN's reported period on each point.
   * Both are preset-independent, schema-validated (`espn_ownership_record`,
     `espn_ownership_series`, both 1.0) and in-season-bundle members.
   * There is no server-side CSV of ESPN values.
   * `ros_build_metadata.espn_ownership` reports the status (`published` / `unavailable` /
     `failed`), the rule, the read time and age, coverage by state, change states, capture
     times, baselines and the three statements every surface prints.
   * The validator checks state/value agreement, change arithmetic, spans inside windows, no
     future instant, series order and counts. Across artifacts it checks that ESPN records equal
     the board's players and that each series ends on its summary.
6. **Serving.** The `espn_ownership` slice (`all`) is read by the Opportunity Board only. The
   record rides in the card shard. `espn_ownership_series` is split by the card's bucket and
   fetched only when a card's In-season usage section is activated, through a quiet family like
   the Skill Tree's. The chart's code is a lazy chunk fetched with it.
7. **Opportunity Board.**
   * One **ESPN rost** column: rostered %, 7-day change, start share and 1-day change. It sorts
     by rostered % with no current reading last in both directions.
   * Two orderings, `opportunity=espn` and `opportunity=espn7`.
   * An **ESPN rostered** ceiling: All, <10%, <25%, <50%, <75%, strictly below, as `espn=lt50`.
     Only a current reading passes. Rows without one are counted apart in the status line.
   * A build that cannot apply it (older, unavailable, stale, incompatible) disables it, says
     why, and leaves the board whole when a shared link names it.
   * With Role rising, the board prints **"Role rising + rostered below N% on ESPN"**, with each
     condition's census. Two separately labelled supporting-evidence counts (rising on ESPN over
     7 days; positive Sleeper net adds) are never combined or ranked.
   * The CSV export appends twelve ESPN columns after every earlier column.
8. **Card.** A *Rostered on ESPN* block in In-season usage.
   * It shows the sentence ("Rostered on ESPN: 18% → 31% in 7 days (+13 percentage points)."),
     four readouts and the population and start-context statements.
   * On activation it adds two aligned small multiples, Rostered % and Started %, on one dated
     axis with explicit percent scales. Missed reads draw as gaps, and ESPN period changes as
     labelled rules.
   * Points are focusable, and an *Exact readings* table lists every read.
   * Sleeper counts never go on the percent axis. A single point renders, and one read says so.
9. **Pick of the Week is unchanged.** `potw_selection_v1` does not read ESPN. Changing who is
   picked would be a new rule and its own decision.

### Alternatives considered

* **Request a scoring period.** Rejected: it changes nothing, so naming one would be a claim.
* **The light `players_wl` view.** Rejected: it carries no start share.
* **The global route plus trimming.** Rejected: 45 MB decoded per call, trimmed after download.
* **A blended "waiver score"** of ESPN, Sleeper and value. Rejected: three populations in three
  units. AGENTS.md §10.
* **Dividing Sleeper adds by ESPN's unrostered share.** Rejected: different populations.
* **A start-share change or a started/rostered ratio.** Withheld until ESPN's definition is known.
* **A server-side ESPN CSV.** Rejected: the Opportunity export already carries what a reader looked at.
* **Keep ESPN disabled.** That was the owner's call to make, and the owner chose otherwise with
  the terms in view.

### Evidence

* **Capture cost** (live, 2026-10-17): 2 requests; 463,301 B on the wire; 2,490,153 B decoded;
  0.68–1.12 s per request; 1.2 s end to end; peak RSS 178.5 MB against an import-only baseline
  of 144.5 MB. The retained snapshot is 20,962 B gzipped per day plus a 2.3 kB manifest.
  Same-day reuse made no request.
* **Payload** (`verify:budget` on the size model, `main` 912a299 → this change; all budgets met):
  * First visit total 331.2 → 339.9 kB of 450; first visit data 76.0 → 77.9 kB of 150.
  * Card +23.9 → +24.3 kB of 30.
  * **ESPN trend activation +4.96 kB** (2.57 kB data, 2.39 kB chart code; target 15) and **0 B**
    on repeat.
  * Opportunity view +121.7 → +135.3 kB, of which the ESPN slice is 13.6 kB (reported, not
    budgeted).
  * Cold Win My Matchup 428.0 → 436.6 kB of 450; cold My Leagues 401.7 → 410.3 kB of 450.
  * Repeat and redeploy 0.
* **Invariance:** `tests/integration/test_ownership_invariance.py` (every other artifact
  byte-identical with and without ESPN, non-vacuous), the import-graph firewall in
  `tests/contract/test_architecture_boundary.py`, and a vitest comparing the Opportunity rows
  and the picks with and without ESPN.

### Consequences

* The capture depends on an unsanctioned, undocumented endpoint whose terms restrict automated
  use. It can change or close without notice. When it does, the step fails, the readings go
  stale and then unavailable, the filter disables itself, and no board is affected.
* Re-verify with the probe script if ESPN changes the route or its count header, and revisit on
  any contact from ESPN or Disney, a commercial deployment, or a documented definition of
  `percentStarted` or `percentChange`.
* `percentChange` is retained privately so its window can later be checked against our own
  captures. Nothing publishes it.

## ADR-113 — Recent form on the Opportunity Board: calendar windows over the whole population, and three descriptive breakout categories with their evidence

**Status:** accepted, 2026-10-21. **Amends:** ADR-092 (the board's "no combined signal" rule, by
one narrow, categorical exception stated below), ADR-112 (column priority below 1440px).
**Relies on:** ADR-091 (observed role, `usage_signals_v1`), ADR-098 (served slices), ADR-105
(`season_actuals_v1`: scoring, appearances, competition ranks, the completeness check).

### Context

A manager scanning the wire asks: *whose recent production and role are substantially better
than his season-long rank suggests — and is it sustained, or one big game?* The board showed the
season rank (ADR-105), the rest-of-season rank and a one-metric role direction (ADR-092). It did
not show a rank over recent weeks, and a reader who wanted one could only open cards and add up
week strips — over the board's own rows, which is a rank over the page rather than the league.

### Decision — `recent_form_v1`

1. **Windows are calendar weeks, common to everyone.** Last *N* ∈ {1, 2, 3, 4, 6} is the
   completed regular-season weeks `max(1, W − N + 1)..W`, where *W* is the board's cutoff
   (season actuals' cutoff, clipped to the fantasy horizon). At cutoff 5, Last 3 is W3–W5 for
   every player. It is never "each player's last three games". Early in the season a window is
   shorter than requested and the metadata publishes its real first week, last week and count;
   the page prints `W1–W2 (2 of 3 wks)`.
2. **The standing is season actuals' over the window.** Points are the scoring engine's;
   an appearance is a stats row or an offensive snap; the rank is the competition rank of points
   rounded to 0.01, among **every** QB/RB/WR/TE who appeared in the window — the same population
   rule, sources and completeness check as ADR-105, computed from the same scoped frames, with
   positions, names and season ranks read from the season-actuals result of the same build. A
   zero or negative game is an observation; no appearance is no rank. Byes (`B`), missed games
   (`D`) and played weeks (`P`) are distinct in a six-week `span_status`. League size is not an
   input. Recent form is withheld whenever season actuals are.
3. **Total points, not points per game, ranks.** It matches the season basis. Games and points
   per game print beside the rank so a bye or a missed game is visible rather than silently
   normalised away.
4. **Artifact.** `recent_form` (`recent_form_record` 1.0): per scoring preset and player, the
   season rank, the span's status, points and weekly positional ranks, and for each window its
   points, games, rate, rank, games before the window, and the breakout verdict with its
   evidence. Records exist for every player who appeared in the span and every board player.
   No CSV: the filtered export writes the selected window. Served as `recent_form/<scoring>`,
   fetched only by the Opportunity Board.

### Decision — `breakout_v1`, the rule table

Constants are versioned in `BreakoutRule` and published whole in
`ros_build_metadata.recent_form.breakout_rule`, so the page explains a badge from the artifact.
They are **editable heuristics, not a calibrated probability** and not a statistical change in
talent; no threshold was tuned to produce any player's outcome.

Gates, checked in this order; the first that decides, decides:

| # | Predicate | Fails → |
|---|---|---|
| 1 | At least one appearance in the window (so a window rank exists) | `insufficient` / `no_games` |
| 2 | Recent rank inside the band: QB ≤ 12, RB ≤ 24, WR ≤ 24, TE ≤ 12 (a 12-team starter) | `none` / `outside_band` |
| 3 | At least 2 appearances before the window's first week (the season rank is a baseline) | `insufficient` / `no_baseline` |
| 4 | Recent rank better than season rank | `none` / `not_improved` |
| 5 | Gain ≥ 3 places **and** gain ≥ 30% of the season rank (`100·(S−R) ≥ 30·S`, integers) | `none` / `gain_too_small` |
| 6 | No missed team game (`D`, never a bye) after his latest appearance, through the cutoff | `none` / `stale` |
| 7 | His latest appearance is a strong week: weekly positional rank ≤ the band, over every player who appeared that week | `none` / `latest_not_strong` |

Then, with *streak* = consecutive strong appearances inside the window counted from the latest
(byes and missed weeks are not appearances and do not break it; capped at 3):

| Category | Production | Role | Otherwise |
|---|---|---|---|
| **Takeover** | streak ≥ 3: the three latest appearances in the window are strong | confirmed over those 3 | role facts missing → `insufficient` / `role_unavailable`; role fails → try Sneaking |
| **Sneaking** | streak ≥ 2 | confirmed over the 2 latest | missing → `insufficient` / `role_unavailable`; fails → Eyebrow |
| **Eyebrow** | streak ≥ 1 | not required | — (reason `one_strong`, or `role_not_confirmed` when 2+ strong weeks lacked a role) |

**Role confirmation** passes when *any* of the position's measures passes, each rounded to its
published precision (0.001 for a share, 0.1 for attempts) before it is compared:

| Position | Measure (averaging) | Substantial ≥ | or Emerging ≥ **and** rise ≥ |
|---|---|---|---|
| QB | snap share (per-game mean) | 0.80 | — |
| QB | pass attempts per game | 25 | — |
| RB | snap share (mean) | 0.55 | 0.40, +0.15 |
| RB | carry share (pooled over team carries) | 0.45 | 0.30, +0.15 |
| WR | target share (pooled over team targets) | 0.22 | 0.16, +0.06 |
| WR | snap share (mean) | 0.80 | 0.65, +0.15 |
| TE | target share (pooled) | 0.18 | 0.13, +0.05 |
| TE | snap share (mean) | 0.70 | 0.55, +0.15 |

* A measure is evaluated only when every evidence game has it; the pre-window baseline pools the
  pre-window appearances that have it and needs at least two. A role is **unknown** (and the
  category `insufficient`) when no measure passes and at least one is undefined — missing data
  never masquerades as `none` or as a weaker badge.
* A quarterback's targets are never his role. Growth from a tiny baseline to a still-small role
  fails (the emerging floor); a sustained, already-large role passes (the substantial floor).
  Team shares pool real numerators over real denominators (team totals from the same weekly
  rows, as `usage_signals_v1` does); snap share and attempts are per-game means.
* Last 1 can reach Eyebrow at most and Last 2 Sneaking at most, by construction; a three-week
  window holding a bye has two games and can reach Sneaking at most.

**Tradeoffs, stated.** Two pre-window games make every badge `insufficient` in weeks 1–3 of a
season and for a player returning from a long absence; that is the price of never reading a
missed-games gap as a rise. Zero tolerance for a missed game after the latest appearance drops a
badge the week a player is hurt, even if he was rising. A per-game snap share mean lets one high
game carry a weak one; production is checked game by game, so a single outlier still cannot reach
Sneaking. The strong-week cutoff equals the band, a modest bar; three of them in a row is not.

### The narrow extension of ADR-092's rule

ADR-092 forbids a quantity derived from more than one reading on the board. A breakout category
is such a summary, and it is allowed **only** in this form: a categorical label decided by
explicit, ordered predicates over observed production and role, each published with its value
and threshold, never a weighted sum, a count of agreeing signals, or a hidden score. It reads no
add count, ESPN share, rest-of-season value or rank, tier, ownership or market quantity. The
existing filters (Role rising, Momentum rising, Surfaced, the ESPN ceiling) and their meanings are
unchanged; the breakout filter is one more AND-ed predicate over one published field.

### Evidence

* **Fixture behaviour** (`tests/unit/test_recent_form.py`, 38 tests): a synthetic TE19 → TE6 riser
  with three strong games and a 35% target share is a Takeover over W3–W5, Sneaking over W4–W5
  and an Eyebrow over W5; the same production at 30% snaps and 1 target a game is an Eyebrow
  (`role_not_confirmed`); a 3-touchdown game after nothing is an Eyebrow in Last 1 and
  `outside_band` in Last 3; a TE2 → TE1 move is `gain_too_small`; a 70 → 40 fringe rise is
  `outside_band`; a debut inside the window is `no_baseline`; a run ending in a missed game is
  `stale`; missing snap and team facts are `role_unavailable`.
* **Browser fixture** (`web/tests/fixtures/recent.ts`): twelve off-board tight ends who faded
  late make the board's third tight end TE15 for the season in PPR and TE3 over W6–W8 — the rule
  gives him a Takeover in Last 3, 4 and 6 and an Eyebrow in Last 1 and 2; in Standard scoring
  he is TE3 for the season and has no badge.
* **Invariance:** the golden fixture rebuild changes only `ros_build_metadata.json` (the new
  block), `manifest.json` and the new `recent_form` files; every other artifact is
  byte-identical, and `test_recent_form_invariance.py` proves it with the builder withheld.
* **Payload** (size model, `verify:budget`, main `09d54f0` → this change; all budgets met):
  first visit 339.9 → 345.7 kB of 450 (+4.2 kB JS gzip in the main chunk, +1.0 kB of manifest
  metadata); first-visit data 77.9 → 78.9 kB of 150; card +24.3 kB (unchanged) of 30; Start/Sit,
  Trade, Skill Tree, Rising Stars, YOLO unchanged; cold My Leagues 410.3 → 416.1 kB and cold Win
  My Matchup 436.6 → 442.4 kB of 450; Opportunity view +135.3 → +169.2 kB, of which the recent
  slice is **33.9 kB** (new budget `recentSlice` 40 kB) on a projected late-season count of 700
  records per preset; **window switch 0 B** (new budget `recentWindowSwitch` 0). No view but the
  Opportunity Board fetches the slice (asserted). The evidence dialog is a lazy 2.2 kB chunk.
* **Interaction** (`web/tests/e2e/measure-recent.mjs`, size model, Pixel 7): at 1× CPU a window
  switch's input-to-paint is 868 ms median (max 1,144 ms) against the board's own *Order by*
  at 896–1,144 ms; at 4× throttling 4.3 s median against *Order by* at 4.2–6.3 s. Window taps
  ran no task longer than the baseline's longest, made **0 data requests**, and the heap moved
  +0.2 MB over 24 switches. Measured on main at 4×, *Order by* took 3.4–4.7 s: the added Recent
  column and badge make that existing re-render roughly 10–15% slower on this profile. The
  re-render of every row on any selection change predates this change and dominates both.
  Recorded in `docs/visual-qa/2026-10-21-recent-form/perf-*.json`.
* **Layout:** table slack 99 / 117 / 82 px at 1024 / 1280 / 1440 (≥ 64 required); 0 page
  overflow and 0 clipped controls at 320, 390, 390×560, 820, 1024 and 1440
  (`docs/visual-qa/2026-10-21-recent-form/`).

### Consequences

* The UI never ranks or classifies: a window switch re-reads build-time fields from one cached
  slice, and the validator (`recent_form.rank_not_rederivable`,
  `recent_form.category_not_rederivable`, `recent_form.disagrees_with_season_actuals`)
  re-derives every weekly rank, window rank and category independently.
* No model, rank, tier, value, Pick of the Week, Trade, My Leagues or Win My Matchup output reads
  it: `tests/contract/test_architecture_boundary.py` (no value package reaches
  `ffdraft.signals.recent`; it reaches no market, ownership or behaviour module) and
  `tests/integration/test_recent_form_invariance.py` (every other artifact byte-identical with it
  withheld).
* Column priority: with a window on, the board's Recent column is one column with two sort
  buttons (rank, gap), and Net adds steps aside from 768 to 1439px (it is Adds − Drops; the chart
  draws every drop count and the export keeps it), so every laptop width keeps ≥ 64px of slack.
* Not validated as predictive. No backtest was run, by design; the badges describe, they do not
  forecast. Revisit the thresholds only with a stated reason and a version bump.

## ADR-114 — Sleeper add and drop counts are observed one side at a time: no zero for an absence, an exact net only with both sides

**Status:** accepted, 2026-10-21. **Amends:** ADR-089 (`behavior_trend_v1` → `behavior_trend_v2`),
ADR-088 (Pick of the Week's direction gate), ADR-110 (the YOLO net-add bar), ADR-063/ADR-079 (the
Opportunity Board's behaviour columns). **Evidence:** `docs/source-probes/2026-10-21/sleeper-trending-coverage/`,
`docs/DATA_SOURCES.md` §24.

### Context

The owner saw Tyler Allgeier on 2026-10-17 with +549,030 net adds — an implied zero drops — and
the same shape on many players. Traced through the private retained store: the 11:24:45Z capture
had him first in the add feed and absent from the drop feed, whose smallest count was 17,444.
Two defects turned that absence into a zero: `opportunity/board.py` defaulted a missing count to
0 whenever the feed was available (projected and unprojected rows), and `behavior/history.py`
took the union of the two feeds and wrote `adds.get(id, 0)` / `drops.get(id, 0)`, with a comment
claiming the zero was "the one place a zero is correct". It is not: each feed is a separate list.
The zero reached every net, every net slope, and — for a drop-only player — the add slope.
Across all 76 retained captures 73.7% of player-snapshot rows were one-sided.

The capture asks for `limit=100`. The 2026-10-21 probe found 100 to be a ceiling on both feeds and
every window, with no working pagination or filter, so complete counts cannot be had (§24).

### Decision

1. **Per-side state on every Opportunity row** (`inseason_opportunity_record` 1.3):
   `add_state` / `drop_state` ∈ `observed`, `not_in_feed`, `no_sleeper_id`,
   `ambiguous_sleeper_id`, `stale`, `unavailable`. A count is published exactly when its side is
   `observed` (a real zero is possible and is a count); otherwise it is null.
2. **The floor is a bound, labelled as one.** For `not_in_feed`, `*_count_max` is that feed's
   smallest count. It rests on each feed being a descending top-N list (a shorter limit returns an
   exact prefix). `net_add_count` is exact or null; with one side observed the page prints
   `≥ +531,586` (adds known) or `≤ −62,556` (drops known), sorts by the printed bound, and labels
   it; with neither there is no net.
3. **Capture** (manifest 1.1): each feed is requested separately and records its status,
   retrieval time, rows, floor and truncation; one failing feed keeps the other side (it was
   refused before), and a capture with neither is refused. 1.0 manifests read as both feeds
   retrieved — their retention guaranteed it — with floors derived from the rows. Rows are never
   rewritten; old captures are read under the same rule because they made the same request.
4. **`behavior_trend_v2`** (`behavior_trend_series` 2.0): a point exists when either feed carried
   the player; each side is null when its feed did not. `add_trend` is fitted over observed add
   counts (`add_observations`, `add_span_days`), `net_trend` over points with both sides
   (`net_observations`, `net_span_days`); flag `one_sided_points`. No gap is filled.
5. **Selections.** Pick of the Week's direction gate is *provably positive*: an exact net above 0,
   or a bound whose floor is above 0. The YOLO net-add bar and gate use the exact net or the
   bound's floor. Surfacing and the unprojected-row rule use observed adds only (unchanged in
   effect). Audited on the live 2026-10-21 build: Pick of the Week is identical in all five sets;
   the YOLO bars move at every position (`selection-audit.json`).
6. **Validation.** `opportunity.behavior_side_state` fails a count without an observed state, a
   bound off `not_in_feed`, a rank on an unobserved side, a net without both sides, more than one
   floor per side, or a floor above an observed count; the series checks count each side's points
   and spans and refuse a net without both sides.
7. **Metadata** `ros_build_metadata.behavior` gains `coverage_rule` (`sleeper_top_n_v1`),
   `feed_ceiling`, per-side availability, floors and retrieval times, and `coverage` — the
   published players by state on each side and how many carry an exact net. Raw-feed completeness
   and coverage of this board's universe are reported separately.

### Consequences

* 100% coverage is **not** achieved and is not claimed. Most board players read "not in the top
  100" on both sides; that is the honest state of the source.
* A 1.2 artifact is read honestly by the page: a 0 with no feed rank is an absence with no bound.
* No intrinsic, ROS, weekly, tier or DraftValue number reads behaviour; nothing in them changes.

### Amendment — 2026-10-22: an add trend is printed, exported and verified over its own span

The first production `daily-refresh` after this ADR failed at `verify:board` with 50 Opportunity
rows reading `momentum: a direction printed with span "over 1 day", artifact over 7 days`. The
page was right: from series 2.0 the add trend is fitted over the add side's own points, so a
player who entered the add list late has `add_span_days` (and `add_observations`) below the
series' `span_days` (and `observations`), and the board prints the former. The verifier still
derived the span from `span_days`, and no fixture had a player whose adds began later than his
drops, so CI could not see the difference. Fixed together:

* `verify-real-build.mjs` expects `add_span_days ?? span_days`;
* the momentum sentence names `add_observations ?? observations`, and the filtered export's
  `add_trend_span_days` / `add_trend_observations` carry the add side's span and count (a 1.0
  record falls back, as its sides were always whole) — column names and order unchanged;
* both fixtures carry one player outside the add list on the five oldest snapshots and inside the
  drop list throughout (`add_late`), so `verify:board` on the in-season fixture reproduces the
  production failure against the old verifier and passes on the new one.

No artifact contract, model or number changed.

## ADR-115 — Three quality-of-life changes: the phone card's controls, a bye-week filter, and methodology on the Data tab

**Status:** accepted, 2026-10-21. **Amends:** ADR-111 (the phone card header), ADR-085 and
ADR-092 (what each board prints about itself).

### 1. The card's close and Expand controls never touch

Below 768px the card's head is absolutely placed in the card's corner (the ≤1099px rule), but the
phone rule re-added the head's old in-flow padding, pushing the 40px close control 12px further in
than the rail's 3.6rem gutter allowed. On a Pixel 7 viewport the compact Expand control and the ✕
overlapped by 6.41 × 25.77 px (reproduced on main at ee863cc in Chromium 141; also at 320 and
390px, and in the expanded state for a long name). The head's phone padding is now 0, and the
rail's right gutter is `--space-3 + --detail-close-size + --space-2`, derived from the control it
keeps clear of. Every measurement across seven viewports, three cards (including the longest name
and an Out badge), both header states, all six tabs and scrolled panels now has a gap ≥ 8px.
`mobile.spec.ts` asserts non-intersecting rectangles with a ≥ 4px gap and an unshrunk target; it
fails on main (−6.4px).

### 2. Hide bye-week players (ROS and Start/Sit)

A checkbox in the controls strip (`nobye=1`, off by default, named in the phone's folded row). A
bye is the build's schedule for its target week (`through_week + 1`), never a missing projection,
a pending line, an injury, a null opponent or a next-game date; unknown stays visible.

* **Start/Sit** reads its weekly record's `game_state === "bye"` (a record for another week is
  unknown). The comparison is never filtered; its bye explanation is unchanged.
* **ROS** reads the team's `team_matchups` record — fetched only while the filter is on (about
  4 kB on the live build), so no ordinary ROS visit pays for it. `upcoming_bye_weeks` is computed
  from the whole schedule, so a team whose Thursday game is over is not on a bye; a record from
  another cutoff, a missing team or an unsigned player is unknown. A build with no schedule, or
  whose weekly target differs, disables the control with its reason and hides nobody.
* Applied in the row selectors before the actionable split, the chart's preview cut, paging, the
  table, the row counts and the filtered export; ranks are never renumbered. A search does not
  override it: the board says how many it hid ("“Deebo” matches only 1 week 9 bye player…") with
  *Show bye-week players*.

No new artifact or contract: the rule reuses published schedule facts.

### 3. Methodology moves to the Data tab

The boards repeated their methodology in captions and paragraphs — the ROS caption alone was six
sentences above every table. Those passages now live once, grouped by board, in Data → *Reading
the boards* (lazy, like *How it works*). Boards keep a short semantic caption (their accessible
name), units, time horizons, attribution, glyph keys and state-specific lines (a stale feed, a
bound, a disabled filter, a bye). The audit list is in the PR and `docs/UX_SPEC.md` §6A.22.
Copy-placement tests now assert the meaning in its new home.

## ADR-116 — Insights: deterministic weekly stories over published evidence, one validated contract for the feed and the shared image

**Status:** accepted, 2026-10-27. **Relies on:** ADR-091 (`usage_signals_v1`: pooled shares,
appearances), ADR-099 (the weekly model's typical-week explanation), ADR-101 (the availability
policy), ADR-105 (`season_actuals_v1`), ADR-112 (ESPN rostered %), ADR-113 (`recent_form_v1`,
`breakout_v1`), ADR-098 (served slices and budgets). **Amends:** PRD A2 invariant 4 (a story is a
categorical, published reading like ADR-113's badges, never a score).

### Context

Managers ask questions between the boards: *is my disappointing starter still getting the ball;
who has a real route to a big week at low roster share; whose role just opened; is that streak
backed by usage; what does this season look like per game?* The Opportunity Board answers parts of
these as columns; it does not combine independent observations into a reading, say what could
undermine it, or produce something a manager can screenshot and share.

**Capability matrix** (verified in code and on the live week-7 build of 2026-10-27,
`2026w07-intrinsic-ros-v1-20261027T164851Z`):

| Evidence | Source / field | Grain | Denominator | Status |
|---|---|---|---|---|
| Points per preset; played / bye / did not play | `player_usage.weeks[]`, `recent_form.span_*`; frames via `recent._season_games` | week | — | published |
| Targets, carries, pass attempts; snap share | the same | week | team totals from the same player rows; snaps `offense_pct` | published |
| Receptions, yards, touchdowns, touchdown points | nflverse weekly rows × the scoring engine | week | — | derivable (in memory, CC-BY 4.0) |
| Red-zone (≤ 20) and inside-five (≤ 5) carries and targets | `drive_plays(pbp)` (drive breadth's reduction) | week | the team's from the same plays | derivable when play-by-play is complete |
| Weekly P10/P50/P90 and the typical week | `weekly_projections.quantiles`, `.explanation` | target week | — | published |
| Target-week absences | `weekly_context.lineup.listed` (Out/Doubtful), board `current_status` (reserve) | target week | — | published (reports appear midweek) |
| ESPN rostered % | `espn_ownership` (`reading_state`) | daily | ESPN leagues | published, optional |
| Season points, games, rank | `season_actuals` | season | appearances | published |
| Breakout categories | `recent_form.windows["3"].breakout` | Last 3 | — | published |
| Historical positional ranks | — | — | — | **unsupported**: the in-season build loads one season |
| Routes, TPRR, first reads, situational snaps | participation feed refuses 2026 (ADR-107) | — | — | **unsupported** |
| xFP, xFP share, points over expected | ffopportunity | — | — | **blocked** (ADR-086/091 undecided) |
| Archived pregame projections | not retained per week | — | — | **unsupported** ("below projection" is never claimed) |

### Decision — the artifact and the rules

1. **`insights` (`insight_story` 1.0), built last in `run_ros_build`** (`ffdraft.insights`), from
   the records every other in-season artifact published plus the frames the build already holds.
   Nothing reads it back: `tests/contract/test_architecture_boundary.py` forbids every value
   package from reaching `ffdraft.insights`, forbids `ffdraft.insights` from reaching market,
   ownership or behaviour code, and forbids the validator from importing the builder. The golden
   rebuild changes only `manifest.json`, `ros_build_metadata.json` and the new insights files.
2. **Fixed windows, never a search.** The window is recent form's Last 3 (W−2..W, the same calendar
   weeks for everyone); the baseline is every earlier week. Appearances, points and team totals are
   season actuals' and usage's definitions, reused through their own functions.
3. **Six families, explicit predicates** (`InsightRule`, published whole in
   `ros_build_metadata.insights.rule`; every threshold is an existing rule's constant where one
   exists — `breakout_v1`'s bands, *emerging* and *increase* levels):

| Family / variant | Qualifies when (in order) | Effect threshold | Ordering |
|---|---|---|---|
| `volume_vs_results` / `lagging` (RB/WR/TE) | ≥ 2 window and ≥ 2 baseline games; workload rank (opportunities a game: targets, + carries for RB) ≤ the band among every position player with 2+ window games; window rate ≥ 90% of the earlier rate | points-a-game rank − workload rank ≥ 12 places (TE 6) | most ESPN-rostered first (unknown last), gap, id |
| `volume_vs_results` / `shrinking` | same samples; earlier pooled share ≥ the *emerging* level; opportunities a game below 90% of the earlier rate (a falling share on more targets is a busier offence, not a smaller role) | share fell by ≥ *increase* (WR .06, TE .05, RB carry .15) | most rostered, drop, id |
| `weekly_upside` / `ceiling` | upcoming target-week game after the build; observed ESPN reading < 50% (also ranked under 25% and 10%); `breakout_v1` role confirmed over his latest 2 appearances (latest inside the window, no missed game since); build-time pre-screen | top 3 in his position under some ceiling | P90, P50, id within position; positions interleave WR, RB, TE, QB |
| `opportunity_opening` / `prospective` | a teammate with ≥ 2 games and a substantial share (targets .18, carries .45, QB pass attempts .80) is listed Out/Doubtful for the target week or on a reserve list, and any absence began inside the window; the next player is current and available | his share (without him, else the window) ≥ the weekly context's notable share (.10 / .20 / .50) | share left open, team, id |
| `opportunity_opening` / `observed` | the same teammate missed his team's latest games, the absence beginning inside the window, and nothing documents the target week; the next player is current and available | share without him ≥ *emerging* and ≥ *increase* above his share with him | the same |
| `role_battle` / `backfield`, `receiving` | ≥ 2 team games each side; the riser has ≥ 2 games each side and played the team's latest game | share of the **team's** carries/targets rose by ≥ *increase* to ≥ *emerging* | rise, team; identical in every preset |
| `streak_watch` / `breakout` | `breakout_v1` Takeover or Sneaking over Last 3, as published | — | Takeover first, least rostered, window rank |
| `streak_watch` / `production_without_role` | `breakout_v1` Eyebrow with `role_not_confirmed` (2+ strong weeks, role failed) | — | streak, least rostered |
| `streak_watch` / `quiet_role_growth` (not QB) | 2 + 2 games, no missed game since, window points rank outside the band | a `breakout_v1` role measure rose by ≥ *increase* to ≥ *emerging* | least rostered, growth |
| `pace_perspective` / `per_game_hidden` | ≥ 3 games; points-a-game rank ≤ the band among every position player with 3+ games; missed ≥ 1 team game | season-total rank − per-game rank ≥ 8 | per-game rank, id |
| `pace_perspective` / `overlooked` | the same per-game rank; observed ESPN reading < 50% | — | per-game rank, id |

   A subject — and an opening's next player — is always a player a card can open (a published
   usage record), with current evidence (no missed team game since his latest appearance), and not
   on a reserve list, released, retired or unsigned (`subject_unavailable`); cohorts are every
   player who appeared. A **QB change** is the passing room of the opening family: the starter's share of
   team pass attempts and the attempts that moved — never a claim about receivers' fit.
4. **Selection (`insights_select_v1`), never a score.** Within a family, variant groups are
   ordered, capped at 8 and interleaved. One story per player per preset: the first family in
   editorial order (`weekly_upside`, `opportunity_opening`, `volume_vs_results`, `streak_watch`,
   `role_battle`, `pace_perspective`) keeps him; the others are listed in `also_qualifies`. The
   lead walks the families round-robin with caps (3, 2, 3, 2, 2, 1), at most 2 stories per team
   and 12 in all — a ceiling, not a quota.
5. **Words from numbers.** `ffdraft.insights.text` renders the headline, dek, two to four facts
   (each tagged `observed`, `model` or `market`), a counterpoint only when a rule finds one, and the
   caveat a reader needs — from the story's evidence alone. The validator checks that every number
   in the text is an evidence, chart or window value in a published format and refuses forbidden
   claims (due, regression, luck, xFP/expected points, points over expected, routes, first reads,
   TPRR, coverage, confidence, guarantee, lock, boom score).
6. **Time.** The edition is `{season}w{through_week}`; only completed weeks are read (rows after the
   cutoff change nothing — tested). A `this_week` story carries the target week and its kickoff,
   which the validator requires to be after the build; the **build-time pre-screen** removes Out,
   Doubtful, reserve, released and unsigned players — a strict subset of ADR-101's exclusions — and
   **the page re-applies the full availability policy and the kickoff at the reader's clock**,
   withdrawing a story in place when a page is left open across kickoff. Game-day refreshes rebuild
   the stories from the same completed weeks with fresh designations and game states; they never
   pretend to have newer completed games.
7. **Degradation.** Season actuals or usage missing withholds every story (`status: withheld`). ESPN
   missing makes `weekly_upside` unavailable and drops ESPN facts elsewhere; weekly projections
   missing makes `weekly_upside` unavailable; recent form missing makes `streak_watch` unavailable;
   no official report leaves openings observed-only; incomplete play-by-play withholds red-zone
   counts (never partial). Each family states `published`, `empty` or `unavailable` with its reason
   and suppression counts; a family failure costs that family only.
8. **Serving.** Two slices per scoring preset (no story depends on league size): the feed
   (`insights/<scoring>`: everything a card and its image print, plus top-level copies of the ESPN
   share, the ceiling ranks and the official designation) and the evidence
   (`insight_evidence/<scoring>`: evidence, qualification, `also_qualifies`), fetched only when a
   reader expands a story. No other view and no card shard fetches either. The manifest — which
   every visit fetches — keeps only the status, withheld reason, edition, cutoff, target week and
   build time of `ros_build_metadata.insights`; the whole block (family states, counts, rule,
   definitions, limitations, unsupported claims, sources) rides in each feed slice as `meta`, and
   a published edition serves that slice for every preset — with zero rows when no story
   qualified — so the tab always has it. A withheld edition serves no slice.

### Decision — the page and the shared image

An in-season **Insights** tab (after My Leagues), lazy, with `ins` (family filter), `ceil` (ESPN
ceiling for upside stories), `story` + `ed` (deep link to a story of an edition) and `share`
(`land`/`port`) in the URL. Each story card is self-contained for a screenshot: kicker, headline,
player and team, window and scoring (or "same in every scoring"), the visual its family needs
(aligned workload and points strips with TD/non-TD split, a P10–P90 interval against the typical
week, with/without bars, a room's aligned rows, a stat line), the counterpoint, the caveat,
attribution and branding. The share view renders the same validated record into an SVG laid out
for 1200×675 or 1080×1350 and rasterises it with the self-hosted fonts embedded; *Download PNG*,
*Copy link* and *Copy summary* never read evidence. A link from an older edition says so and shows
the current version of the same story id, or that it is no longer published; old editions are not
retained. Details: `docs/UX_SPEC.md` §6A.23.

### Evidence

* **Real data** (the live week-7 records, decoded from the deployed slices, with 2026 nflverse
  weekly rows, snap counts, schedule and play-by-play loaded through the project's adapters; run
  outside the pipeline, nothing committed): 72 / 75 / 79 stories (PPR / HALF / STD), 12 in each
  lead, every family published, every source available; 226 records pass the JSON Schema, the
  record checks, the cross-checks against usage, actuals, recent form, projections and ESPN, and
  the metadata checks. Representative PPR lead: an upside receiver at 40% rostered with a 19.9-point
  P90; a documented backfield opening (a 45%-carry back on a reserve list); a WR5-in-targets,
  WR22-in-points lag (with the counterpoint that his yards per target trail the WR median, so the
  gap is not only touchdowns); three top-24 RB weeks on a 36% snap share; a backfield whose new
  lead went from 19% to 53% of carries; a QB4-per-game, QB21-in-total pace. Reviewing that run
  changed rules before they were frozen — observed openings must begin inside the window (a
  four-week absence is a role, not an opening), every watch story needs current evidence and an
  available subject, streak and quiet-growth stories order the least-rostered first, ESPN shares
  under 10% print one decimal, a documented QB change became the passing room, and a shrinking
  role needs fewer opportunities a game, not only a smaller share (a falling share on more targets
  was a busier offence) — and caught two
  defects the validator then refused (an unprinted derived number; a forbidden-phrase list that
  flagged its own negation). It is not evidence of predictive value: no story is a forecast and
  none was backtested.
* **Fixtures.** The golden build publishes 8 stories per preset (upside, a shrinking role,
  overlooked pace) and red-zone counts from the synthetic plays; 54 unit tests build hand-checkable
  leagues for every family and guard (`tests/unit/test_insights.py`); the ESPN and recent-form
  invariance tests now also assert the families that read them say why they are unavailable.
* **Adversarial review** (a read-only reviewer with repro scripts, before the PR): nine confirmed
  defects, all fixed with regression tests — a QB opening counted carries as pass attempts; an
  opening's next player was not checked for currency or availability; opening text confused the
  club's games without the absentee with the player's and said "rose" without a prior share; a
  long reserve stint resurfaced as a new opening every week; the shrinking text always said
  "down"; the validator trusted `passed: true` instead of re-checking each predicate; the
  forbidden-claim check missed word variants and would have refused a player named Lock; the
  number check accepted chart series; a story listed itself in `also_qualifies`. Plausible ones
  fixed too: a family failing in one preset now publishes in none, touchdown share is bounded,
  pace text no longer names a traded player's current club for his old games.
* **Payload** (size model, `verify:budget`, both builds measured on the same machine: `main` at
  `6f7e617` → this change; all budgets met, none raised). Shared paths — the cost every visit pays
  for the tab existing: first visit 346,628 → 347,634 B (+1,006); cold Win My Matchup 443,390 →
  444,404 B of 450,000 (+1,014; headroom 6,610 → 5,596 B); cold My Leagues +1,011. Of that,
  +139 B is the manifest (six hashed slice names, the envelope header and a six-field summary)
  and ~870 B the app shell (the tab, its URL parameters, the store's loader and the lazy
  import); no Insights constant, parser or chart code is in the shell. Opening a tab other than
  Insights adds 0–5 B. A first cut measured +1,505 B on the WMM path; two changes took it to
  +1,014: the manifest keeps six fields instead of nine (family states and counts moved into the
  slice, which is now served for every preset, empty when no story qualified), and Insights keeps
  its own copy of the 12-line clock hook, because sharing My Leagues' split it into a third chunk
  that My Leagues and WMM fetched too. New, Insights only: opening the tab adds 45.3 kB (budget
  50), the feed slice 21.1 kB (25; the live week-7 feed is ~17 kB with its `meta`), expanding
  evidence 10.8 kB (15), the share view's code 6.0 kB (8).

### Consequences

* Stories are descriptive readings with caveats. Thresholds are editable heuristics, versioned
  (`insights_v1`), and changed only with a stated reason and a version bump.
* The pre-screen is deliberately weaker than the policy; the policy at the reader's clock decides.
* ESPN shares appear in exported images under ADR-112's owner decision and obligations
  (attribution, "ESPN leagues, not yours"); this is recorded in the source registry, not a new
  clearance.
* Deferred: historical comparisons (needs a comparable published cohort), expected-points
  readings (ADR-086), any route-based or QB–receiver-fit claim, threshold-exceedance probabilities.

## ADR-117 — Skill Tree comparisons over the exact ranking cohort, portraits for every reachable card, and weekly lines that survive an upstream blank

**Status:** accepted, 2026-11-06. **Relies on:** ADR-098 (served slices, budgets), ADR-107 (the
Skill Tree, its percentile convention), ADR-087 (portraits), ADR-096 (weekly start/sit and
`lines_pending`), ADR-099 (game-day captures), ADR-101/102 (availability, employment), ADR-110
(Win My Matchup). **Amends:** ADR-107 (meter rule and legend), ADR-087 (portrait population),
ADR-096 (line provenance, `unmodelled`), UX_SPEC §6A.17 and §6A.18.

Three owner reports from the 2026-11-06 review (baseline `main` at `ce9fe82`), each reproduced on
retained `daily-refresh` artifacts before any change: run `40690404597`
(`refresh-build-40690404597`, Oct 28) and run `42217730020` (`refresh-build-42217730020`, Nov 6).

### 1. Skill Tree — the percentile audit

**Evidence.** Dameon Pierce (`gsis:00-0037258`), RB yards per carry: nflverse weekly stats give
weeks 5–7 with PHI at 11 carries/14 yards, 12/35, 14/47 and no week-8 row, so 37 carries and 96
yards = 2.594, published 2.59 on both builds. Oct 28 (through week 7): 60 qualified backs (25+
carries), Pierce the unique last — rank 60, percentile 0.0. Nov 6 (through week 8): his reading is
unchanged, but Josh Jacobs (75 on 32 = 2.34) crossed the minimum below him; rank 65 of 66,
percentile 100 × 1 / 65 = 1.5. Both cohorts are committed verbatim as regression fixtures
(`tests/fixtures/skill_tree/rb_yards_per_carry_2026w0{7,8}.json`) and every member's published
rank and percentile re-derives from them. A changed qualified cohort legitimately changes a
percentile; historical ranks are not frozen.

**Finding.** The convention (`100 × (strictly behind + (ties − 1) / 2) ÷ (cohort − 1)`,
competition ranks on published values, cohort ≥ 5) is implemented correctly and is kept. One
defect in the checking, not the numbers: `skilltree_checks` re-derived ranks with the builder's
own `percentile_ranks`, so a defect in the convention would have validated itself. The validator
now has its own `rederive_ranks` — pairwise counts over each value's published decimal text, exact
rationals, compared with the one-place published percentile within half a unit — and the cohort
slices below are checked with it. Tests cover unique extremes (0 and 100), tied first and tied last
(a tied last group is above 0), lower-is-better, values that publish alike tying, insufficient
cohorts, and a corrupted rank, percentile or cohort size being caught.

### 2. Skill Tree — the comparison's data: one metric's cohort, behind an index

A ranked KPI is compared against the **exact** cohort its published rank was computed over. The
card's bucket shard is not that cohort, and fetching every bucket is not acceptable, so the build
serves each position × metric cohort as its own slice of `player_skill_tree` (`skill_cohort`
family, partition `position_metric`): every reading of that position and metric with a value —
`ranked`, `below_minimum` or `small_cohort` — and the fields `player_id`, `state`, `value`,
`numerator`, `denominator`, `rank`, `percentile`, `cohort_size`, `games` plus the build's
`build_id`, `season`, `through_week`, `position`, `metric_id` (lifted into constants). Archive
readings (the combine 40) are never served: they rank among the position's historical combine
testers, a cohort the build does not publish, and today's players are not a substitute.

Measured on the Nov 6 build: one file per metric is 0.4–3.3 kB gzip; one per position would be
8–24 kB. Listing ~90 per-metric files in the manifest would cost every visit about 1.3 kB, so
they are named instead in a per-position **index** (`skill_cohort_index/<POS>`, the only manifest
entries: four). Opening a comparison fetches the position's index and the one slice it names,
both hash-verified; a second metric at the same position reuses the index; the files never notify
the store's subscribers; the cache pruner keeps files a cached index of the current deploy names.

**Identity.** Every cohort member is named through the served player dictionary.
`player_skill_metric` 1.1 adds `display_name`, resolved by `season_actuals`' own rule (the boards'
name, then the identity registry's, then his latest box-score or snap row's), and the tree is the
dictionary's lowest-precedence source: a member no board publishes (one on Nov 6, of 666) gets a
name, and no board's name changes. The bucket slices leave the field out, so showing a tree costs
the same; `player_skill_tree.actuals_disagree` now also holds the tree's names equal to the
actuals'. A first cut named members through `season_actuals` and fed the Python fixture's
synthetic peer clubs into the fixture actuals; that moved fixture season ranks, recent form and
Insights goldens, and the payload size model, which clones golden records, then measured the
recent-form slice at 69.6 kB (real Nov 6 slices are ~36 kB) and crashed on a missing story type.
It was replaced before review; every non-tree golden is back to `main`'s bytes.

**Validation** (`serving._skill_cohort_problems`, critical through `serving.slice_not_subset`):
every slice decodes to exactly its artifact rows; members are exactly the tree's cohort readings
for that position and metric; unique players; one position, metric, build and cutoff (the tree's);
every ranked row's `cohort_size` equals the ranked count; ranks and percentiles re-derive with the
validator's own function; every member has a dictionary name; every cohort the tree has is served.
Index files name only served files whose bytes match their hashes.

### 3. Weekly lines — what failed on 2026-11-06, and the fix

**Evidence.** Same code (`ce9fe82`) lined 30 of 30 teams on Nov 4, Nov 5 12:31Z and Nov 5 22:53Z,
then 2 of 30 on Nov 6 12:32Z — only the completed Thursday game (JAX @ BAL). The upstream history
explains it: `nflverse/nfldata` commit `63cbbc1` at 2026-11-06T11:45:17Z blanked the whole odds
block (moneylines, spread, total, odds) of all 14 unplayed week-9 games, and `13d8e46` at
11:55:20Z restored them. The 12:32Z refresh read the `nflverse-data` schedules release built from
the blank state through its day-keyed cache and published, per preset, 33 `kicked_off`, 38 `bye`
and 479 `lines_pending` (1,437 across presets); the deploy passed. The source does supply pregame
lines; this was a transient blank that nothing detected because nothing remembered the lines.

**Decision.**

* **`capture-schedule-lines`** (capture job, before every in-season build, `continue-on-error`):
  every REG game kicking off within 15 days with the total and spread nflverse's schedule posts at
  that moment — a blank kept as a blank — from a fresh download that never goes through the build's
  cache, retained under `gameday/schedule_lines/` with the ADR-099 discipline (append-only,
  content-hashed, re-verified by `validate-market-history`).
* **`pregame_line_reuse_v1`.** A target-week game whose schedule row lacks a total or a spread
  takes the newest retained observation of the **same** game (same `game_id`, season, week, home
  and away team) carrying **both** lines, observed strictly before the scheduled kickoff (which must
  have a published time), at or before the build, and at most 48 hours before it. Otherwise it
  stays `lines_pending`. The schedule always wins when it has both lines; nothing is imputed,
  averaged or carried across games or weeks, and only the serving build's target week passes
  through the rule — never training or evaluation rows. The reused value is the source's own
  pregame number, exactly what the build would have read had it run at the capture.
* **Provenance in the contract.** `weekly_projection` 1.2 and `weekly_game_context` 1.1 add
  `line_source` (`schedule` · `retained` · null exactly when there is no total) and
  `lines_observed_at_utc` to every game; `ros_build_metadata.weekly.lines` records the rule, the
  counts from each source, the unlined game ids, every reused observation's time and the captures
  read. The validator requires provenance to agree with the lines, a retained observation to
  precede kickoff, and the context to print the projection's lines and provenance.
* **`unmodelled`.** A row whose prediction is not finite is now published as `unmodelled` (game
  and opponent, no distribution) instead of being dropped, so a page can tell "the model produced
  nothing" from "no record of him".
* **Detection.** Two build warnings (`ros.weekly_lines_retained`, `ros.weekly_lines_unavailable`)
  and a "Start/Sit lines" section in the refresh summary with the counts and, when any game is
  unlined, a bold line naming them.

**Replay.** See Evidence: the Nov 6 build re-run with the upstream blank and the previous evening's
capture.

**Not done.** No second line source: nflverse's schedule is the documented source
(`docs/DATA_SOURCES.md`) and a retained observation of it fixes the observed failure without a
new rights decision. If nflverse stops publishing pregame lines, the honest state is still
`lines_pending` with its reason, and a new source needs its own ADR.

### 4. Skill Tree — ten ticks, a meaningful tint, and the comparison

**The meter.** A ranked `higher`/`lower` reading lights `0` of ten ticks at percentile 0 and
otherwise `min(10, ceil(p / 10))`, with `p` read at its published one-decimal precision (so 0.1–10
lights one, 10.1–20 two, 90.1–100 all ten). Under ADR-107's five segments a zero-percentile reading
lit one segment, which is what the owner saw for Pierce. Lit ticks, the frame ring and the glyph
take one of five percentile bands — below 20, 20–<40, 40–<60, 60–<80, 80–100, lower bounds
inclusive — on a restrained bronze ramp derived from the HUD's own `--st-bronze` and `--st-gold`
(`--st-band-1` `#b47b45` … `--st-band-5` `#fee5b3`; OKLCH lightness 0.63 → 0.93, monotone, hue
spread 22°; contrast against the node plate 4.31–12.55, unlit tick 3.02). No text takes a band
colour, so text contrast is unchanged. Published percentiles are already direction-adjusted and are
never inverted again. Context metrics keep a neutral marker on a neutral track; the archive lights
ticks untinted; unranked readings with a value are neutral steel; readings with no value keep the
dashed frame and say why. A ranked zero is a solid empty track in band 1 with "0 pct · 66th of
66" — never the dashed "missing" frame. Standing words print the exact published percentile, and
the accessible name adds "Meter: k of 10 ticks, band …". The gradient and top-segment glow went.

**The comparison** (a lazy chunk loaded from inside the tree's chunk). A ranked node's detail
offers *Compare with all N ranked {position}*; only pressing it fetches the position's index and the
metric's slice. It draws a dot plot on the metric's raw axis — equal values stack deterministically,
negative values get a zero line, an all-equal cohort a padded domain — with the focal player as a
labelled diamond, the axis direction in words, the window, sample and qualification rule; a
searchable same-position selector pins up to three players (a fourth is refused) with value,
sample, standing and a signed, unit-labelled difference at published precision; an unranked
player may be pinned and is drawn in a separate lane outside the ranking; *Show all N as a table*
is the keyboard and screen-reader alternative, with his row marked. It **refuses to draw** when any
row's build, season, cutoff, position or metric differs from his reading, when the ranked count
differs from `cohort_size`, or when his own cohort row disagrees with his tree reading. The archive
is never compared: its rank is among historical combine testers, whose rows are not published, and
today's players are not put in their place. State resets on a player or metric change; a response
that arrives after the reader moved on is dropped; a checked cohort is cached per source. Older
builds say the comparison is unavailable. Comparisons are descriptive and feed nothing (the import
firewall now lists the two new modules).

### 5. Portraits — one population over every card surface (amends ADR-087 Decision 1)

**Evidence.** Kirk Cousins (`gsis:00-0029604`, ESPN 14880, unique among 1,257 registry players)
was on the Nov 6 ROS board, Opportunity board, week-9 projections and season actuals but had no
portrait: `build-current` built portraits for the tier board only, and `build-ros` never touched
the file. Serving lost nothing (0 omissions in 5,175 card-shard checks); the row never existed.
Over the 729 players a card can be opened for, 575 had a portrait — 115 missing only because they
were outside the tier board, 39 with no ESPN id on the roster. `build_metadata` printed 575/614, a
different denominator. `_annotation_registry` builds from the current and prior rosters; contrary to
the old docstring it applies no `ff_playerids` mirror.

**Decision.**
* **`portrait_population_v1`** (`headshots.portrait_population`): the union of `tiers`,
  `arbitrage`, `ros_tiers`, `inseason_opportunity` (Opportunity, Pick of the Week, Rising Stars,
  YOLO), `weekly_projections` (Start/Sit, My Leagues, Win My Matchup), `season_actuals` (My Leagues
  roster search) and `insights`. Card sections and columns (`player_usage`, `projections`,
  `player_status`, `recent_form`, `espn_ownership`) are not surfaces.
* **Who writes it.** `build-current` writes the set over the tier board (the only surface it sees);
  in season `build-ros` rewrites it last, over every surface, under its own build id, and describes
  it in `ros_build_metadata.player_headshots`; `build_metadata`'s block then describes a superseded
  draft-time set, which the validator reports as such. Preseason is unchanged.
* **Bridges.** The roster crosswalk, then — only for a registry player with no roster ESPN id —
  nflverse's player master by exact GSIS id, refused if any other roster or master row holds that
  ESPN id (the master agreed with the 2026 roster on 817 of 818 players that have both). An ESPN id
  held by two players is refused for both. No name join, no override, and nothing reaches a model.
* **Validator.** `cross_artifact.headshot_player_not_in_tiers` becomes
  `headshot_player_outside_card_surfaces` (the union recomputed from the files, never from
  metadata); new `artifact.headshot_provider_id_shared` and `headshot_metadata_disagrees`
  (critical), `headshot_metadata_missing` (warning) and four informational checks. There is still
  no coverage floor: a missing portrait never fails a refresh.
* **Two measurements, kept apart.** Metadata reports crosswalk coverage by surface and position with
  `unresolved_reasons`; whether an address serves an image is a separate one-off audit
  (`docs/source-probes/2026-11-06/headshots/`), never a pipeline request.

The frontend was already right (`PlayerPortrait` resets on a player switch, never retries a failed
image, and makes no request for a null address); new tests pin those properties.

### 6. Win My Matchup — data gaps are not decisions

**Evidence.** On the Nov 6 build every upcoming week-9 player was `lines_pending`; WMM's readiness
mapped each to a blocking slot with the fix "replace" and the sentence "No line is posted for his
game yet … Left where you put him", so a Friday reader with finals entered was told Simulate needed
11 decisions. My Leagues also claimed every game had kicked off (`kicked_off > 0 && upcoming == 0`).

**Decision.** Every week and slot reading carries a typed cause. **Data causes** — `lines_pending`,
`unmodelled`, `no_record`, `other_week`, `other_build` (a weekly record from a build other than
the page's), `kickoff_unknown`, `unresolved` — are the build's, are never counted as decisions, are
grouped and explained once with the build's time, cutoff, target week and (when published) the line
provenance from `weekly.lines`, and offer *Reload* without promising the next build fixes the
source. They still block Simulate: no zero, no mean line, no rest-of-season points, no final for a
future game and no invented quantile stands in. **Decision causes** — `empty`, `absent`,
`final_needed`, `overlap`, `position`, and overflow — are the only things counted as decisions.
Mixed final/projected semantics are unchanged and now pinned: in "With final scores" each entered
final replaces its starter's draw exactly once (zero and negative finals are finals), upcoming
starters on both teams simulate from their distributions, a kicked-off starter with no final uses
his pregame distribution and says so, kickoff is never taken as completion, and Thursday starters
never move through Auto Start/Sit or a proposal. Change proposals and previews go stale when any
rostered player's week kind changes, and the engine fingerprint covers each modelled record's
build, game, team and quantiles and the lock flag, so a data refresh, a kickoff, a final edit or a
scenario switch invalidates a result. `line_source: "retained"` is labelled wherever a projection is
shown ("Lines as of … ET (retained; the schedule had none at this build)"); absent provenance reads
as unknown. `unmodelled` is pending in Start/Sit and "No projection", never "bye", on the card and in
search; the false all-kicked-off notice now also requires no pending or unmodelled rows.

### Evidence

* **Real data.** The Nov 6 refresh replayed with the upstream blank and one retained capture
  (`docs/source-probes/2026-11-06/weekly-lines/`): 0 `lines_pending` (was 1,437), 482 upcoming
  players with distributions per preset, all 15 week-9 games projected. Replayed again on the merged
  code: lines unchanged, and portraits 719 of 728 card-surface players (the replay reads Nov 7's
  nflverse data; the agent's Nov 6 audit measured 720 of 729), Cousins covered, all 553 weekly
  players covered.
* **Tests.** Python: percentile audit (15, on the two published Pierce cohorts), line rule (21,
  from the two `nfldata` states), weekly serve/validator/summary additions, cohort serving and
  validation, portrait population, bridges, validator and two-bundle ownership (`test_headshots`
  57, `test_two_bundle_validation` 22); full suite 2,369 collected, exit 0. Vitest: 1,261 passed,
  1 skipped (cohort store 5, comparison 16, Skill Tree 27, WMM readiness 13 + 6 UI, portrait 7).
  Playwright chromium + mobile + a11y: 369 passed (Skill Tree comparison, WMM outage scenario
  `in-season-lines-outage`, axe on the open comparison).
* **Payload** (size model, `main` → this change, one machine; all budgets met, none raised):
  first visit 347,634 → 348,619 B (+985: entry +621, manifest +365); card 24,903 → 25,037;
  showing the tree 16,478 → 18,188 (budget 25,000); another position 6,573 → 6,730; Start/Sit
  56,244 → 56,619; My Leagues 70,475 → 71,510; WMM open 26,295 → 27,211; WMM cold 444,404 → 447,340
  of 450,000 (headroom 5,596 → 2,660); recent form unchanged at 33,923. New: opening a comparison
  9,690 B (6,735 code, 1,695 style, 541 index, 719 slice; budget 15,000, sized for the largest real
  slice, 3.3 kB), reopening it 0 B. Pick of the Week's portrait file grows ~1.6 kB gzip on real data.
* **Visual QA.** `docs/visual-qa/2026-11-06-skill-tree-compare/` (comparison at 320–1440 and two
  short heights, plus 25 tree screens) and `docs/visual-qa/2026-11-06-wmm-readiness/` (32 outage,
  lineup and retained-label screens); every capture reports 0 problems.

### Consequences

* A slate is lost to an upstream blank only if no capture within 48 hours had its lines; the
  summary says so either way. A second line source remains a separate rights decision.
* The WMM cold-visit headroom is now 2.7 kB; the next shared-path addition must pay for itself.
* Not done: preseason arbitrage-only players (3 on Nov 6) get no portrait until a later stage
  re-scopes; nine deep tight ends have no ESPN id on any nflverse bridge; two provider addresses
  404 (Jack Strand, Kevin Foelsch) and draw the monogram.

## ADR-118 — The Scorecard: how often each model's ranking turned out right, beside the simple rule it has to beat

**Status:** accepted, 2026-12-23. PRD CR-038. Contract: DATA_CONTRACTS §31. Screen: UX_SPEC §6A.24.

### Context

The owner asked how accurate the draft, rest-of-season and Start/Sit models have been this season,
and for a tab that keeps answering it daily in plain words. The model cards state sealed-season
metrics (pinball loss, Spearman, calibration): right for promotion, and unreadable for a manager.

### Decision

**One measure for all three: the right call** (`right_calls_v1`). Take two players at the same
position; a right call is the higher-ranked one scoring more. It needs no unit, works for a rank, a
projection and an ADP alike, and has a fixed floor anyone knows: a coin flip is 50%. Pairs that
scored the same are dropped; a level ranking is half right.

**Always beside a simple rule, on the same pairs.** 67% means nothing alone. Each model is shown with
what a manager could do without it:

| model | the ranking | graded on | simple rule |
|---|---|---|---|
| draft | the published 12-team fair rank | points from week 1 through each finished week | ADP at the draft cutoff |
| rest of season | the board made after each finished week | points in every finished week since | points through that week |
| Start/Sit | the last projection saved before each kickoff | that game | points per game so far (the weekly model's own B0) |

**The simple rule picks the players**: its top 24 QB, 48 RB, 60 WR and 24 TE, the decision pool the
weekly model was judged on. No model chooses its own exam. A player who did not play scored zero for
the two season-long rankings, and is not graded for Start/Sit, which projects a game he plays in.

**A verdict needs evidence.** The players are re-drawn 1,000 times (seeded, within position); a model
is `ahead` or `behind` only when the 95% interval of the gap is on one side of zero, and never on
fewer than 100 pairs. Otherwise the page says "too close to call".

**Past rest-of-season boards are rebuilt**, because the store does not keep them: the frozen
`intrinsic-ros-v1` artifact is replayed at each finished week from data that existed at that cutoff,
ranked by median points remaining. The newest rebuild must order at least 95% of the graded pairs as
the published board does, or that model is withheld (`scorecard.rebuilt_board_differs`); on
2026-12-23 it ordered 99.1%.

**A standalone artifact.** `build-scorecard` runs daily after both boards and before packaging,
on `mode` rather than `snapshot_week`, under its own build id. It belongs to neither bundle, because
after week 17 the in-season bundle is not built (ADR-079) and that is when the final grades arrive;
draft mode shows the tab whenever a Scorecard is published. Any failure is a warning that withholds
the file and removes an earlier one, and costs no board.

**It grades and nothing else.** No model, rank, tier, pick, story or promotion reads it; import-graph
tests hold that. It is not a promotion metric: each model keeps the one its card declares.

**The shadow is not graded.** `weekly_promotion_v2` allows `weekly-startsit-v2` two looks at 2026
outcomes. A daily score of it would be a look a day, so the build never reads the `v2` half of a
retained row, and a test fails if it does.

### Evidence

First real build, 2026 weeks 1–15, PPR, right calls (ours / simple rule / 95% interval of the gap):

* **Rest of season** 71.1% / 67.5% / +1.4 to +5.8 → ahead (48,087 pairs, weeks 1–14).
* **Start/Sit** 67.6% / 64.9% / +1.4 to +4.0 → ahead (41,133 pairs, weeks 4–15; nothing was retained
  before week 4).
* **Draft** 65.3% / 67.7% / −6.8 to +1.5 → too close to call (3,448 pairs). Our draft board has
  trailed ADP after every week so far in every scoring preset. One season is one draft, so this does
  not show ADP is better, and it is not evidence the model is. The page says so in its first line.

The numbers were computed twice, by the build and by a separate script, with equal pair counts.

### Consequences

* A losing model is shown losing. The tab has no switch to hide it.
* Start/Sit's grade is on players who appeared. It does not measure predicting who will be active.
* The daily build gains about a minute (one replay of the frozen model per finished week).
* First visit +0.4 kB; opening the tab 11.8 kB of a new 15 kB budget; nothing raised. The Win My
  Matchup cold-visit headroom is now 2.3 kB.

## ADR-119 — Draft model v2: the team at the draft, a blended model, and one sealed comparison with v1

**Status:** proposed, 2026-12-23; the holdout passed. **Relies on:** ADR-002 (no market input), ADR-018/022 (no
week-1 files), ADR-029 and ADR-036 (the promotion gate, the spent 2025 holdout), ADR-037 (the
artifact format). **Changes nothing served:** v1 stays in production.

**Context.** The owner asked for a 2027 draft model shown to beat the 2026 one on completed 2026
points. Reading v1's errors on past folds showed where it was blind: it did not know which team a
player was on at the draft, or whether he had one. The 20 players it projected above 80 PPR
points while they were unsigned in late August (2020–2025) averaged 126 projected and 9 scored.

### Decisions

1. **Read each player's team at the draft from a dated public record.** The last commit of the
   `dynastyprocess` player-id file before each anchor, pinned by digest, 2020 on (DATA_SOURCES
   §27). An id may come from the draft slot or an earlier file, never a later one. The first
   version allowed later files, and that told training which players had lasted.
2. **Average two kinds of model.** v1's hurdle orders players better; a bagged direct model has
   lower error on the players who get drafted. Each gets half the weight.
3. **Correct for the depth chart in a small separate stage**, because only 2025 on has one at the
   anchor. It learns differences between slots; that year's scoring level is removed first.
4. **Resample players, not rows, for every interval.** The existing bootstrap counts one player
   three times, once per scoring preset.
5. **Seal 2026 until everything was committed.** The protocol, the code, the artifact and the
   digest of both models' 2026 predictions precede the first read of a 2026 result in the
   branch's history. 2026 is scored once.

### Rejected

* **Win totals or any betting line.** Forbidden by ADR-002, and a trial kept outside the
  code found no measurable gain.
* **Consensus rankings as an input.** Forbidden. They were read only to compare against, outside
  the repository, and no comparison with them is published (ADR-014).
* **More lagged statistics, a linear member, a bagged hurdle.** No gain or a loss on the folds.
* **College production.** Not tried: what the survey found suggested little beyond draft slot.

### Evidence

`docs/experiments/draft-v2-2026-12-23/`. Frozen in `70d76ac`, then scored once.

* **2026, weeks 1–15: every clause passed.** All players, MAE 18.59 → 16.93 (95% interval of the
  change −2.21 to −1.09) and pinball 6.66 → 6.10; drafted pool, MAE 50.19 → 45.16 (−7.33 to −2.85).
* **2018–2025 folds:** all players, MAE 21.94 → 21.62 (−0.47 to −0.18); drafted pool, 54.21 → 53.77
  (−0.98 to +0.10), better in six of eight seasons. A typical year should look more like this.
* **Against ADP**, on the Scorecard's test: v1 65.3% right, v2 66.4%, ADP 67.7%.

### Consequences

* v2 is stored in `models/shadow/` (44 MB) and nothing reads it. It needs four steps before it
  can serve the 2027 draft (OPERATIONS §16.17): the full-season check, a refit that includes
  2026, a 2027 team snapshot, and an owner decision to switch.
* 2026 is spent. It can train the 2027 model and can no longer judge one.
* v2 depends on a weekly file kept by volunteers. Without that season's snapshot the build stops
  rather than running blind.
* The depth stage has seen one season. The refit gives it a second.
