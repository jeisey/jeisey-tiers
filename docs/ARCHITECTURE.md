# Architecture

## 1. Architectural thesis

The product is a **build-time data application**, not a runtime web service.

All expensive, failure-prone, or licensed data access occurs in Python jobs. The browser receives only validated public artifacts needed to render the current experience. This makes the deployment cheap, reproducible, cacheable, and easy to host on GitHub Pages.

## 2. High-level system

```mermaid
flowchart LR
    A[nflverse / nflreadpy] --> S[Source adapters]
    B[ffopportunity] --> S
    C[MFL ADP] --> S
    D[Sleeper] --> S
    E[Optional permitted market sources] --> S

    S --> R[Raw normalized snapshots]
    R --> I[Identity resolution / canonical entities]
    I --> F[Feature engineering]

    F --> M1[Intrinsic probabilistic model]
    M1 --> MC[Monte Carlo outcome simulation]
    MC --> V[VORP / fair ranks by league preset]
    V --> T[Natural contiguous tier segmentation]

    R --> MK[Market normalization + daily snapshots]
    V --> A2[Arbitrage baseline / learned model]
    MK --> A2

    T --> Q[Quality gates + artifact serializer]
    A2 --> Q
    Q --> P[Static JSON / CSV / metadata]

    P --> UI[React + TypeScript + D3 + TanStack Table]
    UI --> BUILD[Vite production build]
    BUILD --> GH[GitHub Pages]
```

## 3. Hard boundaries

### 3.1 Intrinsic boundary

Allowed into intrinsic features:

- football performance and opportunity history
- age/experience
- roster/team movement
- depth-chart information available at the anchor
- draft capital / combine measures
- injury/status information available at the anchor
- legally usable advanced metrics

Forbidden:

- ADP
- ECR/expert rank
- FantasyCalc market values
- market-derived ownership/trade value
- any arbitrage output

Enforce the boundary in code by keeping market-source modules outside the intrinsic feature package and adding a forbidden-feature test.

**Phase-5 implementation.** The boundary is now checked by walking the import graph, not by inspection. `tests/contract/test_architecture_boundary.py` parses every module under `ffdraft.features`, `ffdraft.labels`, `ffdraft.modeling`, `ffdraft.simulation`, `ffdraft.tiers` and `ffdraft.scoring`, follows first-party imports transitively — function-local imports included, since a deferred import is still an import — and fails on any path that reaches `ffdraft.market`, `ffdraft.sources.market` or `ffdraft.arbitrage`. It also asserts the *allowed* direction exists, so a market layer that touched nothing could not pass by being inert.

That test found a real edge on its first run: the Sleeper status capture imported the market snapshot store for its append-only primitives, which pulled `pipeline.current` and `modeling.frozen` across the line. The retention mechanism — immutable timestamped directories, content hashes, deterministic bytes — is a filesystem discipline rather than market data, so it moved to `ffdraft.retention`, which both packages build on without either importing the other.

### 3.2 Browser boundary

The frontend may load only generated public files under `public/data/` (or Vite-equivalent asset paths). It must not directly call MFL/Sleeper/FantasyCalc/nflverse in the critical render path.

> **Phase-9A note.** "No third party in the critical render path" includes assets, not only data.
> The design source links its two typefaces from Google Fonts; they are vendored under
> `web/src/assets/fonts/` instead, referenced by relative `url()` so Vite fingerprints them and
> rewrites the paths under any base. `web/tests/e2e/board.spec.ts` fails any request that leaves
> localhost, which is what turns this section into a check rather than a convention — and is
> what made the decision for us.

> **2026-09-16 note (ADR-087).** The rule now has exactly one exception, and it is named,
> single and checked: the player card's portrait, fetched from `a.espncdn.com` **when a reader
> opens a card**. The sentence above is unchanged — the portrait is in no render path a page
> load takes, and a board loads without requesting one. What changed is that "no cross-origin
> request at all", which was true until this ADR, is now "no cross-origin request except this
> one, from this host, on this interaction".
>
> The guard moved to `web/tests/e2e/boundary.ts` so the allowance exists once rather than in
> three hand-copied `beforeEach` blocks. It still fails on every other host; a negative
> control was run against a foreign host and the guard caught it. `board.spec.ts` additionally
> counts portrait requests *before* and *after* a card is opened, because a host allowance
> alone would be satisfied by a board that fetched three hundred pictures on first paint,
> which is precisely what this section forbids.
>
> The address the browser requests is published in `player_headshots.json` rather than
> assembled in the bundle, so the one reachable host is a property the build validates. No
> test in this repository fetches a real portrait: the specs serve a local pixel and
> `verify-real-build.mjs` blocks the host outright, because a gate standing between a build
> and the deployed site may not depend on a third party's uptime.

> **2026-09-18 note (ADR-088).** The allowance is unchanged in kind and now has a second
> caller: Pick of the Week renders at most four `PlayerPortrait`s, one per position, on a tab
> a reader chose to open. The rule above still holds — no portrait on a board row, and no
> portrait fetched by arriving at the site — and the bound here is structural rather than
> promised: only the visible set is in the DOM, so cycling sets replaces four requests instead
> of accumulating twenty. `inseason.spec.ts` counts the requests after the cards render and
> asserts the image count never exceeds the card count; the host allowance in
> `web/tests/e2e/boundary.ts` is untouched, so every other origin is still a failure.

> **2026-10-13 note (ADR-106).** The browser now keeps one thing of the reader's own: My
> Leagues' saved leagues, in `localStorage` under `jeisey-tiers:my-leagues@<base path>`. They are
> compact settings and canonical player ids, validated on every read (`leagueContract.ts`), and
> never sent anywhere: no request carries them and no URL holds them. Every number the workspace
> shows still comes from the published files, resolved by id on each visit. The boundary on
> *what is fetched* is unchanged.

> **2026-10-15 note (ADR-110).** Win My Matchup adds a second browser-only document beside it,
> `jeisey-tiers:win-my-matchup@<base path>`: the opponent's ids by slot and the reader's own
> confirmations, finals and availability marks (DATA_CONTRACTS §26). It is versioned
> separately, so neither contract migrates the other. It stores no result, and like the
> leagues it is never sent or put in a URL.

### 3.3 Benchmark boundary

Benchmark-only source data must never be serialized into public artifacts unless its current license/terms explicitly permit redistribution.

## 4. Target repository structure

```text
.
├── AGENTS.md
├── CLAUDE.md
├── PRD.md
├── TASKS.md
├── SESSION_STATE.md
├── README.md
├── pyproject.toml
├── uv.lock
├── package.json
├── package-lock.json                 # or one consistently chosen JS lockfile
├── vite.config.ts
├── tsconfig.json
├── config/
│   ├── league-defaults.yaml
│   └── source-registry.yaml
├── schemas/
│   ├── player_projection.schema.json
│   ├── market_snapshot.schema.json
│   ├── tier_record.schema.json
│   ├── arbitrage_record.schema.json
│   └── build_metadata.schema.json
├── src/
│   └── ffdraft/
│       ├── cli.py
│       ├── config.py
│       ├── identity/
│       ├── sources/
│       ├── contracts/
│       ├── features/
│       ├── scoring/
│       ├── modeling/
│       ├── simulation/
│       ├── tiers/
│       ├── arbitrage/
│       ├── artifacts/
│       └── quality/
├── tests/
│   ├── fixtures/
│   ├── unit/
│   ├── integration/
│   ├── data_quality/
│   ├── leakage/
│   └── model/
├── models/
│   ├── production/
│   ├── cards/
│   └── metrics/
├── data/
│   ├── fixtures/
│   └── README.md                     # real daily market snapshots may live on data branch
├── web/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── charts/
│   │   ├── tables/
│   │   ├── data/
│   │   ├── state/
│   │   └── styles/
│   ├── tests/
│   └── public/data/                  # generated in build; normally gitignored on main
├── scripts/
│   ├── source_probe.py
│   ├── build_historical.py
│   ├── train_intrinsic.py
│   ├── train_arbitrage.py
│   └── build_public.py
├── docs/
│   └── ...
└── .github/workflows/
    ├── ci.yml
    ├── daily-refresh.yml
    └── retrain.yml
```

The implementation agent may make modest naming changes, but subsystem boundaries must remain recognizable.

> **Phase-1 deltas from the sketch above**, all additive:
>
> - `src/ffdraft/pipeline/` holds pipeline wiring, currently the network-free fixture mini-pipeline. Its deterministic stub valuation lives there rather than in `modeling/`, `simulation/` or `tiers/` precisely so it cannot be mistaken for the real thing.
> - `src/ffdraft/paths.py`, `secret.py` and `timeutil.py` are small cross-cutting utilities.
> - TypeScript configuration is split into `tsconfig.json` (project references), `tsconfig.app.json` (the browser sources) and `tsconfig.node.json` (the build tooling), which is the standard Vite layout.
> - `tests/` grew `contract/`, `data_quality/` and `leakage/` alongside `unit/` and `integration/`, matching `docs/TEST_STRATEGY.md` section 2.
> - `config/identity-aliases.yaml` holds human-reviewed identity aliases (ADR-019).
> - `schemas/artifact_envelope.schema.json` describes the shared artifact wrapper (ADR-020).
>
> **Phase-2 deltas**, also additive:
>
> - `src/ffdraft/anchors.py` — the draft-time anchor rule (ADR-021). It sits at the package root rather than inside `features/` because the leakage tests, the labels and the quality report all key off it.
> - `src/ffdraft/scoring/` — the one authoritative fantasy scoring engine and the season horizon.
> - `src/ffdraft/features/` — dictionary, eligibility, lagged aggregates, assembly, source loading and the data-quality report.
> - `src/ffdraft/labels/` — actual fantasy points and realized VORP.
> - `src/ffdraft/simulation/allocation.py` — starter/FLEX allocation and replacement baselines, written now so Phase 4 wraps a sampler around it rather than reimplementing it.
> - `src/ffdraft/leakage.py` — the ten automated leakage audits, production code because the build runs them before writing and `validate-historical` runs them again over a dataset on disk.
> - `src/ffdraft/quality/semantic.py` — the semantic/domain drift layer.
> - `src/ffdraft/pipeline/historical.py` — the historical build, alongside the Phase-1 fixture pipeline.
> - `scripts/capture_source_schemas.py` — records upstream schemas for the Phase-2 loaders in the Phase-0 format.
> - `scripts/make_favicon.py` (Phase 9B) — generates `web/public/favicon.{ico,png}` and `apple-touch-icon.png` from `web/src/assets/jt_logo.png`, with a `--check` mode CI runs so the committed bytes cannot drift from the generator.
> - `docs/FEATURE_DICTIONARY.md` — generated from the dictionary module, with a test asserting it is current.
>
> **Phase-3 deltas**, also additive:
>
> **Phase-4 additions.**
>
> - `src/ffdraft/modeling/rules.py` — every frozen Phase-4 decision rule in one module,
>   committed before its evidence existed (ADR-030).
> - `src/ffdraft/modeling/calibration.py` — the isotonic monotonicity projection, the
>   split-conformal quantile shift, and the horizon target scale.
> - `src/ffdraft/modeling/gaussian.py` — the normal CDF and its inverse, written against
>   NumPy for the copula (ADR-024 keeps SciPy out of production).
> - `src/ffdraft/modeling/distribution.py` — the stage-B study that chose the production
>   predictive distribution.
> - `src/ffdraft/modeling/production.py` — training, serializing and serving a versioned
>   model artifact. Text boosters plus JSON metadata; no pickle anywhere.
> - `src/ffdraft/modeling/frozen.py` — the freeze checkpoint: the production system as
>   constants, committed before the final holdout was opened.
> - `src/ffdraft/modeling/cards.py` — the generated model card and tier-method report.
> - `src/ffdraft/pipeline/current.py` — the current-season build, whose information cutoff is
>   the build timestamp rather than a future draft anchor.
>
> - `src/ffdraft/modeling/` — the evaluation harness: the sealed holdout, the fold generator and window policies, the versioned core feature set, fold-local preprocessing and residual quantiles, the B0/B1 baselines, the Q1 LightGBM quantile candidate, metrics, the paired bootstrap, the frozen promotion gate, and experiment orchestration and reporting. It knows how to *evaluate* a model on the Phase-2 dataset; it fetches nothing, writes no public artifact and does not know what a tier is.
> - `tests/model/` — the Phase-3 suite, driven by a synthetic modelling table so it runs without the gitignored historical dataset.
> - `docs/experiments/phase3-intrinsic-baselines/` — the machine-readable and human-readable experiment reports, committed as evidence in the same way `docs/source-probes/` holds the Phase-0 probe.

## 5. Python package boundaries

### `sources/`

One adapter per source. Responsibilities:

- network call / file download
- retry/timeouts
- raw schema normalization
- retrieval timestamp
- source metadata

Not responsible for cross-source identity or model feature engineering.

> **The retry half, for nflverse (ADR-083).** MFL, Fantasy Football Calculator and
> FantasyPros each own their request loop because each one calls `requests` directly.
> nflverse is reached through `nflreadpy`, which downloads on a session that retries
> nothing, so the budget lives in `sources/nflverse_http.py` and is mounted on that session
> instead. It is transport only — how a download is attempted, never what the payload
> means — and every nflverse call in the package asks for its loaders through
> `nflverse_loaders()` so a new call site cannot silently opt out.

Suggested interface:

```python
class SourceAdapter(Protocol):
    source_id: str
    def fetch(self, *, as_of: datetime, config: SourceConfig) -> SourceBatch: ...
    def validate_raw(self, batch: SourceBatch) -> ValidationReport: ...
```

### `identity/`

Crosswalk canonical IDs. Must emit unresolved/ambiguous diagnostics.

### `contracts/`

Typed internal entities and schema constants. Centralize names/types to avoid accidental dataframe coupling.

### `features/`

Pure-ish transforms from canonical historical snapshots to model matrices. No source HTTP calls here.

> **Phase-2 exception, deliberate.** `features/sources.py` *is* the historical pipeline's only I/O, and it does nothing else: it fetches, hands each payload to its adapter's pure `normalize`, and returns frames. Keeping it here rather than in `sources/` puts the season-window logic next to the feature dictionary that determines it, and `features/build.py` still receives frames with no idea where they came from — which is what lets the whole builder run from fixtures with no network.

### `modeling/`

Includes `build_config.py`, which holds the current build's frozen parameter shape. It lives here rather than in `pipeline/` because `modeling/frozen.py` names it, and importing it from the pipeline dragged the whole current-build dependency tree — the Sleeper status package included — onto the intrinsic side of the import graph.

Training, fold generation, metrics, calibration, artifact versioning. Separate intrinsic and arbitrage subpackages.

### `simulation/`

Sample outcomes from production model distributions, calculate roster allocation/replacement baselines, produce simulated VORP.

> **Phase-4 contents.** `allocation.py` is unchanged from Phase 2 and is still the only
> implementation of who a league starts. `sampler.py` builds the monotone quantile function
> and the deterministic per-player draw streams; `vorp.py` is the draw loop that hands each
> sampled season to the allocation and summarises the result; `study.py` is the development
> study that chose the draw count and the fair-ranking statistic.

### `tiers/`

Contiguous segmentation only. It consumes ranked intrinsic distribution summaries/samples, never market data.

> **Phase-4 contents.** `segmentation.py` (PELT over standardized VORP summaries, plus
> boundary diagnostics), `stability.py` (the draw-resampling bootstrap and the adjusted Rand
> index), `labels.py` (ordinal to letter) and `study.py` (penalty selection and the stability
> gate). Nothing in the package imports a market source, and nothing in it knows what a
> market is.

### `market/`

Cohort catalogue and the frozen sufficiency rule, point-in-time capture, the snapshot manifest, cohort measurement, market trend, and the current price layer. **Market data only**; the boundary in 3.1 is enforced against this package by name.

`history.py` is the retained-history path, and it is deliberately **one** path for every ADP
source: store → trailing window → observations per cohort → `phase5_trend_v1`. `current.py`
(MyFantasyLeague) and `extra.py` (every other enabled source) both build a `RetainedHistory`
through it, so a second market cannot end up with a price and no past — which is exactly what
happened while `extra.py` read only the newest snapshot (ADR-081). Adding a third ADP source
needs a capture adapter and nothing here.

### `retention/`

The append-only, content-addressed capture store: immutable timestamped directories, fail-closed rewrites, deterministic gzip and JSON. Source-neutral on purpose, so market snapshots and status captures share one mechanism without importing each other.

### `arbitrage/`

The frozen A0 baseline (`rank_gap`, `regional_value_gap`, the within-preset percentile score), the data-quality confidence rubric, the board build, and the generated method card. Realized-surplus targets and a learned model remain out of scope until ADR-010's revisit condition is met.

### `status/`

Current player status: the Sleeper capture, its retention, and the annotation-only `player_status` artifact. Nothing here may enter a prediction (ADR-043).

### `signals/`

> **2026-09-22 addition (ADR-091).** Observed in-season context, published beside the model and
> never inside it. `usage.py` builds `player_usage.json` from the weekly stats rows and snap
> counts (`usage_signals_v1`, `role_change_v1`); `matchup.py` builds `team_matchups.json` from the
> schedule (`next_game_v1`), including the sportsbook spread and total as context. Both read
> the boards only to learn *which players exist*, run after every board is written, and are
> wrapped so a failure degrades to a warning. Nothing in `ros/`, `features/` or `modeling/`
> imports this package, and `quality/forbidden.py` refuses the sportsbook tokens by name so a
> feature builder cannot quietly start reading a line.

### `artifacts/`

Convert internal outputs to strict public schemas, JSON, CSV, and metadata.

### `quality/`

Reusable checks, severity levels, source freshness, record completeness, drift, deploy gate.

## 6. Storage strategy

### 6.0 Historical modelling dataset (ADR-023)

`ffdraft build-historical` writes `data/historical/` — three Parquet tables, a JSON and Markdown quality report, a build manifest and a rendered feature dictionary — and that directory is gitignored. The dataset is reproducible from code plus source releases; the manifest records the code SHA, config versions, feature-schema hash, season windows and a content hash per table, so a rebuild that disagrees is detectable. `ffdraft validate-historical` re-runs the leakage and semantic audits over a written dataset and fails if the tables no longer match their manifest.

### 6.1 Main branch

Store:

- code/docs/config
- fixtures
- schemas
- small production model artifacts
- model cards/metrics

Do not store:

- repeated large raw nflverse downloads
- caches
- huge generated browser artifacts if they can be reproduced

### 6.2 Historical market snapshots

Daily ADP history is analytically valuable and may not be reconstructable later. Recommended design:

- use an orphan or dedicated `data` branch containing compact partitioned Parquet/CSV snapshots and a manifest;
- write only after source validation;
- use a bot commit message that does not trigger unrelated CI;
- never force-push/rewrite published snapshot history;
- include source terms decision and schema version in manifest.

Alternative acceptable designs: versioned GitHub release assets or another free append-only artifact store, provided history survives workflow retention and remains reproducible. Normal transient GitHub Actions artifacts alone are not sufficient as the sole historical market store.

**Phase-5 implementation (ADR-038), as amended in Phase 7 (ADR-049).** Captures live on a dedicated long-lived branch named **`market-data`**, never merged into a code branch and never rebased. Phase 7 moved that branch out of this repository and into a **separate private repository**, `jeisey/jeisey-tiers-market-data`, where it is the default and only branch — because the application repository became public and GitHub visibility is a property of a repository, not of a branch. Nothing else about the store changed; a checkout is byte-identical to what the old branch held. The layout is:

```text
market/<source_id>/<season>/<YYYY-MM-DDTHH-MM-SSZ>/
    manifest.json                        # provenance, filters, hashes, resolution counts
    players.raw.json.gz                  # exact MFL player-directory payload bytes
    cohorts/<cohort_id>/adp.raw.json.gz  # exact MFL ADP payload bytes, one per cohort
    market.normalized.json.gz            # normalized, identity-resolved quotes
status/<source_id>/<season>/<YYYY-MM-DDTHH-MM-SSZ>/
    manifest.json
    status.normalized.json.gz            # normalized Sleeper current-status rows
```

A retained directory is immutable: a new timestamp appends, an identical re-capture is an idempotent no-op, and a differing rewrite fails closed and writes nothing. Every file carries a SHA-256 in its manifest, and `ffdraft validate-market-history` re-hashes them. `source_as_of_utc` is always null for MyFantasyLeague — its response `timestamp` is generation time, retained as vendor metadata and never promoted to a data-as-of claim.

The `status/` prefix applies the same discipline to Sleeper captures, for a different reason: not as future training data, which ADR-044 forbids, but so a status artifact can be rebuilt offline and byte-for-byte from evidence rather than from a feed that has since moved. Only the normalized rows are retained; the 14.6 MB raw player map is not.

The store is never included in a release archive or a Pages publish, and it now cannot be: it is not in this repository. `daily-refresh.yml` asserts the Pages artifact's contents before uploading it, so the boundary is a check rather than a promise.

The repository address is recorded in exactly one place — `config/source-registry.yaml`'s `market_history_repository` — and read from there by `.github/actions/market-data-store`, which is the only way any workflow checks the store out. `tests/unit/test_workflows.py` fails if a workflow grows the literal or touches the credential outside that action.

### 6.3 What "offline" means in this repository

Used throughout `docs/OPERATIONS.md` and `SESSION_STATE.md`, and worth stating once rather than implying:

> **Offline** means *the computation does not call a vendor, because it consumes source bytes that were already retained.* It does not mean local-only, and it does not mean unreproducible.

There is exactly one durable source-history store and it is in Git. The topology is:

```text
jeisey/jeisey-tiers                PUBLIC
  main                             source code, schemas, the production model, the frontend
                                   -> GitHub Pages at /jeisey-tiers/

jeisey/jeisey-tiers-market-data    PRIVATE
  market-data                      immutable timestamped MFL captures and Sleeper captures

a build workspace                  a checkout of both, side by side
  -> web/public/data/              deterministic artifact generation (gitignored output)
  -> web/dist/                     the Vite build, and the whole of the Pages artifact
```

Only two commands touch a vendor: `snapshot-market` and `capture-status`, both of which write into `market-data`. Everything downstream — cohort measurement, `build-current`, `build-arbitrage`, the method cards, artifact validation and the whole frontend build — reads retained bytes and runs with no network at all. That is why a session behind an egress policy can still build and validate the entire product, and why every report can be regenerated and diffed against its committed evidence.

The store is **not** laptop-local state. It is a branch in a repository, cloned beside the working tree:

```bash
git clone https://github.com/jeisey/jeisey-tiers-market-data ../market-data
uv run ffdraft build-current   --store ../market-data
uv run ffdraft build-arbitrage --store ../market-data
```

The store repository is private, so that clone needs an account with access to it — which is the point of ADR-049 rather than a friction to work around. A contributor without that access can still run every fixture-based gate, the whole frontend and the entire test suite; what they cannot do is rebuild the production board, which needs retained vendor bytes.

Phase 7 automates exactly these operations on a clean GitHub runner: check out `main`, check out the store, capture, build, validate, deploy. Nothing about the commands changed when the store moved — only the address `.github/actions/market-data-store` resolves.

## 7. Model registry strategy

Production model directory contains only explicitly promoted artifacts, e.g.:

```text
models/production/intrinsic/
  manifest.json
  qb_ppr.txt
  rb_ppr.txt
  ...
models/production/arbitrage/
  manifest.json
  model.txt                 # only if learned model promoted
```

Manifest fields:

- model family/version
- trained-through season
- training code Git SHA
- feature schema version/hash
- config version
- seed(s)
- fold definition
- primary validation metrics
- calibration summary
- promotion date

Prefer provider-native safe/text model formats where possible over arbitrary pickle deserialization.

## 8. Build artifacts

Two acceptable shapes:

### Shape A — bundled per product

- `tiers.json`
- `arbitrage.json`
- `build_metadata.json`

Each record contains scoring/league preset.

### Shape B — partitioned by preset

- `tiers/ppr-12.json`
- `tiers/half-12.json`
- `arbitrage/ppr-12.json`
- etc.

Choose after measuring browser payload. Keep CSV export paths stable.

> **2026-09-30 (ADR-098): both.** The artifacts stay Shape A — one file per product, the
> contract every validator, CSV and verifier reads — and the site is served a Shape-B-style
> derivation of them: per-block and per-scoring slices, card shards and a hashed manifest under
> `data/serve/`, measured first as this section always asked. See section 14.
>
> **Chosen for V1: Shape A** (ADR-020). There is no payload to measure yet, and one file per product keeps the loader, the export path and the validator simple; a preset switch is a client-side filter rather than a fetch. Each JSON file is wrapped in the envelope described in `docs/DATA_CONTRACTS.md` section 13.1. Moving to Shape B later changes only the envelope, not the record contracts, so CSV export paths survive the migration.
>
> Phase 1 also emits `projections.json`/`.csv` and `market_snapshot.json` alongside the PRD's minimum set, so every schema in `schemas/` has a serializer and a validator rather than only a definition.

## 9. Configuration strategy

YAML config is declarative; Python validates it at startup.

League configuration controls:

- teams
- scoring preset
- starting slots
- flex eligibility
- supported positions

Source configuration controls:

- allowed state
- criticality
- max staleness
- URL/docs metadata
- attribution
- retry/timeouts

Never hide production-critical constants deep in notebooks/scripts.

## 10. Frontend architecture

React manages:

- app state
- URL state
- artifact loading
- controls
- tables
- accessible details/tooltips

D3 manages:

- scales
- geometry
- layout calculations
- axes where needed

Prefer React-rendered SVG elements driven by D3 scales, rather than opaque D3-owned DOM, unless a chart becomes materially simpler otherwise.

No routing library is required for V1. A single page with tabs and `URLSearchParams` avoids GitHub Pages SPA fallback complexity.

> **ADR-098.** `bundle.ts` no longer loads artifacts. `openSite` reads `data/manifest.json` and
> opens a `DataStore` (`store.ts`), which fetches only the served files the open view, block and
> card need (`requiredKeys`, section 14) and builds `ArtifactIndex` and `InSeasonBundle` from
> exactly those; `serving.ts` is the format — the decoder, the content-hash check and the Cache
> API. The indexes and every view are unchanged in shape, and "published" (from the manifest)
> is kept apart from "loaded".
>
> **Phase-6 implementation (ADR-048).** `web/src/data/` is the whole data layer: `contracts.ts` mirrors the JSON Schemas, `load.ts` fetches and version-checks, `bundle.ts` splits critical (`build_metadata`, `tiers`) from degradable (`arbitrage`, `player_status`, `projections`), `model.ts` builds the indexes and the joins, and `market.ts`, `flags.ts`, `format.ts`, `csv.ts` and `state.ts` hold the derivations, the flag vocabulary, the number formats, the export and the URL state. `web/src/app/` composes; `web/src/charts/` holds the bespoke charts, which take D3 scales and render React-owned SVG. `ros.ts` is the in-season sibling of `model.ts`, deliberately not an extension of it (ADR-071), and `charts/boardModel.ts` is the one place the two meet: a neutral view model that lets the draft board and the rest-of-season board share `TierBoard` without either quantity learning the other's field names (ADR-085).
>
> URL state is read through `useSyncExternalStore` rather than mirrored into component state, so the address bar and the board cannot disagree for a frame. Every chart is one tab stop with arrow-key movement between marks (`useRovingMarks`), because three hundred tab stops in front of a table is not accessibility.
>
> Added dependencies: TanStack Table v8, `d3-scale`, `d3-array`, `@playwright/test`. Nothing else.

> **2026-09-18 addition (ADR-088).** `data/potw.ts` is the Pick-of-the-Week selection, and it
> is a `data/` module rather than an artifact for the reason ADR-086 gave `cohort.ts`: it
> computes no player value. Every number a card prints is copied from `inseason_opportunity`
> or `ros_tiers`; what the module decides is *which rows to render*, by a set of boolean gates
> over published fields followed by an ordering on one published quantity. There is no line in
> it where a transaction count and a points value appear on the same side of an operator, and
> the test suite asserts that behaviourally rather than by inspection. `app/PotwView.tsx`
> renders it and writes nothing but the shared URL state.

> **2026-09-22 addition (ADR-091).** `data/signals.ts` is the signal layer's presentation module:
> `ROLE_METRICS_BY_POSITION` (the one place position decides which role metrics lead), the
> formatting of published shares and changes, and the reading of a matchup record. It selects
> and formats; it never recomputes a change, a share or an implied score, and `verify:board`
> compares its output with the bytes. `charts/UsageRails.tsx` and `charts/MatchupPanel.tsx`
> draw it. `player_usage` and `team_matchups` are optional in `bundle.ts`, below the boards.

> **Phase-8 revision (ADR-058, ADR-059).** Both bespoke charts moved off SVG. The Tier Board is
> a CSS grid of HUD rows with the P25-P75 interval drawn as a positioned bar, and the Draft
> Rail is the signed rank gap on a symmetric bar; neither needs a continuous scale function, so
> `d3-scale` and `d3-array` were **removed**. The section above still describes the rule for a
> chart that *does* need one — React owns the elements, D3 would own the geometry, and no D3
> selection touches a React-managed node — and that rule is why nothing broke when the
> geometry moved into CSS.
>
> The property that replaced the shared D3 scale is a shared **grid**: the board's axis, each
> tier header's band and each player's interval bar all occupy the same grid column, driven by
> three custom properties on `.tier-board`. That is load-bearing rather than tidy — "adjacent
> tier bands overlap" is a claim about the measurement (ADR-035), and it is only a true
> statement about the picture if all three tracks are the same pixels.
>
> Dependencies now: TanStack Table v8, `@playwright/test`, `@axe-core/playwright`. The
> production bundle is React, ReactDOM and TanStack Table.

> **The card-meters pass (ADR-086).** `charts/CardMeters.tsx` adds three micro-charts to the
> player card and `data/cohort.ts` (`cohort_context_v1`) adds the statistics behind one of them.
> The layering is the point: `cohort.ts` knows nothing about football and holds only ranks,
> quantiles and axis arithmetic; `data/ros.ts` assembles a `RosCohortContext` from the published
> block; `App` hands it to the card; the card renders it. A component that reached into the
> bundle itself would be a component that could compute a rank over the reader's current filter
> instead of over the published board, which is a rank about the filter.
>
> `movesBound` moved from `charts/OpportunityBoard` to `data/ros` in the same pass. It is a rule
> over published counts rather than a geometry, and two surfaces now draw the same strip from
> it — the moment a rule like that exists twice is the moment two pictures of one player start
> disagreeing. No dependency was added; the production bundle is still React, ReactDOM and
> TanStack Table.

> **Phase-9A revision.** The shared grid above is unchanged and is now *measured* rather than
> asserted: `board.spec.ts › draws the tier band on exactly the track the player bars use`
> compares the axis, the tier band and a player's bar at three viewports. It exists because the
> reskin broke that identity twice — once by numbering the strip's grid columns off by one, and
> once with `grid-area: span`, where `span` is a reserved grid keyword, so the declaration was
> dropped silently and two implicit columns appeared. Neither had any other symptom.
>
> The axis is now built as a *lane* — an empty gutter cell plus a body carrying the row grid —
> rather than as a grid restating `gutter + columns`. Restating it dropped the rows' column gap
> and put the ticks 22px wider than the bars they label. If a fourth thing ever has to sit on
> that scale, build it the same way rather than re-deriving the geometry.
>
> Below 768px the same DOM becomes the design source's tier *stack*, and that switch is CSS
> only. The player card's third variant is not: a tab bar is a different accessibility tree, so
> `useMediaQuery` reads the same breakpoint the stylesheet uses and `PlayerDetail` branches on
> it. Those two must move together.
>
> No production dependency was added. Two OFL-licensed font files were vendored (section 3.2).

> **2026-10-13 addition (ADR-106).** My Leagues is split so the shell pays almost nothing for it.
>
> * **The shell's part** is a tab, URL parsing and `data/leagueSignal.ts`, a few dozen lines
>   holding the active league's preset. It lives in the entry bundle.
> * **The lazy workspace** (`app/MyLeaguesView.tsx` and `app/leagues/`, with its stylesheet)
>   owns the rest:
>   * `data/leagueContract.ts`, the contract and its validation;
>   * `data/leagueStore.ts`, the storage side effects, cross-tab events and conflicts;
>   * `data/roster.ts`, the pure roster edits;
>   * `data/lineup.ts`, the exact assignment (`lineup_assignment_v1`);
>   * `data/rising.ts`, Rising Stars over `candidates.ts`'s predicates;
>   * `data/leagueUniverse.ts`, id resolution and search.
> * **Improve** (`app/leagues/ImprovePanel.tsx`, `data/improve.ts`) is a second lazy chunk. It
>   shares the trade engine's chunk with the Trade tab. `components/PlayerCombobox.tsx` is the
>   ARIA combobox extracted from Trade's picker, which both tabs use.
>
> The workspace publishes its active league to the signal. `App` reads the signal and loads that
> league's block and scoring, replacing the URL's `scoring`/`teams` so every other surface agrees.
> The workspace draws a league only once the files loaded are for that league's own preset.

> **2026-10-15 addition (ADR-110).** Win My Matchup is a third lazy chunk inside the workspace,
> and the site's first Web Worker.
>
> * **The view** (`app/leagues/WinMyMatchup.tsx`, `MatchupLineups.tsx`, `MatchupResults.tsx`,
>   `MatchupChanges.tsx`, and the lazy `styles/wmm.css`) loads when its tab opens. It holds:
>   * `data/wmmContract.ts` and `data/wmmStore.ts`: the document and its store, under ADR-106's
>     rules;
>   * `data/matchupSetup.ts`: slot conditions, proposals and the engine's compact input, with
>     its fingerprint;
>   * `data/yolo.ts`: the YOLO gates, over `candidates.ts`'s predicates.
> * **The engine** (`data/matchupEngine.ts`, contract types in `data/matchup.ts`) is pure,
>   seeded and versioned (`matchup_sim_v1`). It runs inside a module worker
>   (`data/matchup.worker.ts`), created on the first *Simulate* and terminated on cancel,
>   unmount or league switch. `data/matchupClient.ts` owns that lifecycle:
>   * request ids;
>   * one run at a time;
>   * stale answers dropped;
>   * a main-thread fallback in time-budgeted slices, which is the only path that loads the
>     engine as a main-thread chunk.
> * **YOLO's data.** The view asks for YOLO's two files through the signal
>   (`publishYoloFiles`), and `App` loads them beside — never gating — the lineup. That only
>   happens while YOLO is on.
> * **Shared math.** The engine reuses Start/Sit's `interp`, `normalCdf` and `normalQuantile`,
>   so a two-player matchup agrees with Start/Sit's arithmetic, and that agreement is tested.

> **2026-10-15 addition (ADR-111).** One player search for the site, in the entry bundle.
>
> * `components/Modal.tsx` (moved from `app/leagues/`) is the dialog shell, and its rules moved
>   from `styles/leagues.css` to `base.css`. `components/PlayerPickerDialog.tsx` puts the shared
>   `PlayerCombobox` in it. `data/playerSearch.ts` ranks a pool with the boards' own
>   `matchesSearch`; `data/boardSearch.ts` builds the open board's pool and the state change for
>   a choice.
> * The board search's open state is `App`'s, not the URL's; the search it applies is the URL's
>   `search`, unchanged. Start/Sit's add-player picker lives in the lazy Start/Sit chunk and
>   reuses the same dialog. No artifact, request or contract changed.

## 11. Pages base path

The Vite build must work for both:

- project Pages path (`/<repo>/`)
- optional custom domain/root path later

Derive base path from an environment/config value or Vite base. Test generated asset URLs in CI.

> **Phase-6 verification.** `vite.config.ts` reads `VITE_BASE_PATH`, and the end-to-end run builds the site twice — at `/` and at `/jeisey-tiers/` — and serves both from one static server. A test asserts that under the base path the JS and CSS load, `data/*.json` resolves to `/jeisey-tiers/data/...`, the full-CSV link points inside the base path, query state survives a reload, and **no request is made to an absolute `/data/...`**. Phase 7 therefore inherits a proven base path rather than discovering one after a deploy. Nothing here deploys anything.

## 12. Quality gate architecture

Quality checks emit structured records:

```text
check_id
severity: critical|warning|info
status: pass|fail
source_or_stage
observed
expected
message
```

Critical failures block serialization/deploy. Warnings are recorded in `build_metadata.json` and workflow summaries.

Examples of critical checks:

- empty core source
- schema break
- duplicate canonical player-season key
- identity resolution below threshold
- forbidden intrinsic feature found
- model artifact/schema mismatch
- non-monotonic quantiles
- tier missing/duplicate fair ranks
- stale critical source
- JSON Schema validation failure

## 13. Reproducibility

Given:

- repository SHA
- model artifacts
- league/source config versions
- a retained market snapshot
- source historical releases

an agent should be able to regenerate public artifacts within deterministic numeric tolerance.

All stochastic components use recorded seeds. Sort keys/tie behavior must be deterministic.

## 14. What each view loads (ADR-098)

The page reads `data/manifest.json` (always revalidated) and then only the served files the open
mode, view, block and card need. This table is `requiredKeys` in `web/src/data/store.ts`, in
prose; the files are laid out by `src/ffdraft/artifacts/serving.py` and their contract is
`docs/DATA_CONTRACTS.md` section 21. `<block>` is the reader's league × scoring preset
(`redraft-12.PPR`), `<scoring>` the scoring preset alone.

**Every view.** The manifest carries `build_metadata` (masthead freshness and sources, footer,
season state, market cohort, the Data panel) and `ros_build_metadata` (the mode, the week, the
ADR-076 disclosures, the behaviour, signal and weekly blocks) inline, so the mode, the refusals
and the degradations are decided before any data file is fetched. `players` — the name
dictionary every slice resolves `display_name` through — comes with the first view.

| mode | view | served files | fields the view reads from them |
|---|---|---|---|
| draft | Tier board (`tiers`, the preseason default) | `tiers/<block>`, `player_status/all` | fair and position rank, tier, VORP quantiles, expected points, uncertainty, flags; status badges |
| draft | Arbitrage | `arbitrage/<block>`, `tiers/<block>`, `player_status/all` | market ADP, rank gap, score, confidence, every market and the cross-market summary, trend; the tier column and the unpriced list; badges |
| both | Data | `arbitrage/<block>`, `tiers/<block>`, `player_status/all` | metadata, degradations, the block's market rows for its counts |
| in-season | every in-season view (ADR-101) | `player_availability/all` — loaded once, with the first in-season view, when a ROS bundle exists | roster code, Sleeper status and designation, body part, observation time, flags and the reviewed override: the availability policy's evidence (`data/availability.ts`) |
| in-season | ROS tiers (`ros`, the in-season default) | `ros_tiers/<block>`, `season_actuals/<scoring>` | every ROS field, including `current_status` (the policy's fallback roster code) and `long_absence` with the manifest's disclosures; season points, games, rate and positional rank (ADR-105) for the chart's comparison lane and the table |
| in-season | Start/Sit | `weekly_projections/<scoring>`, `weekly_context/all`, `ros_tiers/<block>`, `season_actuals/<scoring>` | quantiles, drivers, explanation accounts, game, opponent, injury; each team's venue, forecast, listed players, typical and this-week lines (ADR-099); the weekly block's thresholds from the manifest; the RoS positional rank and the season actuals beside the week board (ADR-105) |
| in-season | My Leagues (ADR-106) | nothing preset-specific until the workspace has said which league is active (none at all with no saved league); then, for the active league's preset, `weekly_projections/<scoring>`, `weekly_context/all`, `ros_tiers/<block>`, `season_actuals/<scoring>` — Start/Sit's files; with Rising Stars on, also `inseason_opportunity/<block>`, `player_usage/all`, `behavior_trend_series/all` (fetched beside, never gating, the lineup) | quantiles, game, opponent, kickoff and lock state, thresholds, availability; ROS rank and value for Improve and the slot detail; the Opportunity Board's role and momentum readings for Rising Stars; Improve's engine and the trade engine load as code only |
| in-season | Win My Matchup (ADR-110), a tool inside My Leagues | nothing beyond My Leagues' files when its tab opens (its code only); the worker's code on the first *Simulate*; with YOLO on, `inseason_opportunity/<block>` and `player_usage/all` | the same week's quantiles, games, teams, kickoffs and lock state, availability and the build's latent same-game correlations (`weekly.correlation`); for YOLO, the Opportunity Board's role reading and the net-add snapshot |
| in-season | Trade (ADR-100) | `ros_tiers/<block>` — the slice the default view already loaded | expected VORP, the five VORP quantiles, expected points, `remaining_horizon_weeks`, `long_absence`, `current_status`, identity; the lazily loaded engine (`data/trade.ts`) does the rest in the browser |
| in-season | Opportunity | `ros_tiers/<block>`, `season_actuals/<scoring>`, `inseason_opportunity/<block>`, `player_usage/all`, `behavior_trend_series/all`, `team_matchups/all`, `espn_ownership/all` (ADR-112), `recent_form/<scoring>` (ADR-113) | the board's own fields (its copied ROS fields joined from the ROS slice); the leading role metric's change and weekly series; add momentum and its last point; the next game; ESPN's rostered and started share, their states and 1- and 7-day roster changes; every recent window's rank, points, games and breakout verdict with its evidence (one slice serves every window, so a window switch fetches nothing) |
| in-season | Pick of the Week | as Opportunity, plus `player_headshots/all` | the same readings, and the four picks' portrait addresses |
| in-season | Insights (ADR-116) | `insights/<scoring>` (the feed) and `player_availability/all` (shared with every in-season view); on a story's *Evidence*, `insight_evidence/<scoring>` (one fetch per preset); on *Share*, the lazy share/export chunk and the self-hosted font files (already cached by the page) | every story's text, chart payload, window, edition, sources and source times, the top-level ESPN share, ceiling ranks and official designation (the availability policy's evidence with the status record, re-applied at the reader's clock with the kickoff); on *Evidence*, the exact values and the qualification predicates. No league-specific file: no story depends on league size |
| both | Scorecard (ADR-118) | `scorecard/<scoring>` | each model's right calls, its simple rule's, the interval, the verdict and the weekly counts; league size changes nothing |
| both | player card | `card/<block>/<bucket>` — one file | the player's own row in every per-player artifact: tier, arbitrage, market history, projection, status, portrait, ROS, Opportunity, next-game distribution, usage, momentum |
| in-season | player card, cohorts | from an in-season board: `inseason_opportunity_cohort/<block>`, `player_usage_cohort/all`, `team_matchups/all`, `weekly_context/all` (the ROS block is already loaded); from a draft board in season: `ros_tiers/<block>`, `inseason_opportunity_cohort/<block>`; always in season, `season_actuals/<scoring>` (ADR-105: the card's rank pair, production readouts and the rate cohort) | the block's share and transaction fields and the position's touchdown share and pass EPA, which the cohort strips place one player among; the next game; his team's and the opponent's game-day context for the "This week" explanation |
| in-season | player card, ESPN history (ADR-112) | nothing when the card opens (its latest ESPN record rides in `card/<block>/<bucket>`); on **Show ESPN trend** (or the phone's *In-season usage* tab) the lazy `EspnOwnershipChart` chunk and `espn_ownership_series/<bucket>` — never part of `requiredKeys`, a quiet family whose arrival re-renders nothing else | the player's retained reads inside 28 days: read times, ESPN's stamps and reported periods, rostered and started shares |
| in-season | player card, Skill Tree (ADR-107) | nothing when the card opens; on **Show skill tree** (or the phone's *Skill tree* tab) the lazy `SkillTree` chunk and stylesheet, `skill_tree_definitions/<position>` and `skill_tree/<bucket>` (the card's bucket) — never part of `requiredKeys`, and their arrival re-renders nothing else on the page | every reading of the player's tree and every word about each metric (definitions); the build's per-source status and reason sentences from the manifest's `ros_build_metadata.skill_tree` |
| in-season | player card, Skill Tree comparison (ADR-117) | nothing when the tree or a node's detail opens; on **Compare with all N ranked** the lazy `SkillCompare` chunk and stylesheet, `skill_cohort_index/<position>` (named by the manifest) and the one `skill_cohort/<position>.<metric>` its index names — never part of `requiredKeys`, quiet families, and reopening re-uses all four | every reading of that position and metric with a value (the exact cohort the published rank was computed over, plus unranked readings to pin), named through the player dictionary |
| both | search, filters, sort | nothing new | the open view's rows |
| both | CSV export | nothing new | the view export writes the loaded rows; "Download full CSV" is a static link to the full artifact's CSV |
| both | mode or block switch | the new mode's or block's files | as the view |

A card's bucket is FNV-1a of `player_id` modulo the manifest's `card_buckets` (64). Card-only
artifacts — projections, market history, portraits outside Pick of the Week, weekly usage
series outside the Opportunity tabs — are never downloaded by a board.

Measured on the week-4 board (level-5 gzip, as Pages serves it): a first in-season visit is 285 kB
in 10 requests, 60 kB of it data; Start/Sit adds 34 kB, a card 20 kB, the Opportunity Board
81 kB; a repeat visit to the same deploy costs nothing (ADR-098). The Trade tab adds only its
code — 11.0 kB on the size model, no data (ADR-100). ADR-101 adds the compact
`player_availability/all` slice (about 3.4 kB gzip on the 2026-10-02 board) to the first
in-season view; every later in-season tab reuses it. ADR-105 adds one `season_actuals/<scoring>`
slice to the first in-season view, reused by Start/Sit, Opportunity and every in-season card.
ADR-106, on the size model: My Leagues adds 71.6 kB after the default view (25.1 kB of it code).
Rising Stars adds 120.7 kB, the Opportunity tab's own files. Improve adds 10.3 kB of code. A
league on a not-yet-loaded preset adds 85.1 kB, and switching back among loaded leagues costs
0 B. A cold link to My Leagues is 396.1 kB, 120.8 kB of it data. ADR-107, on the size model:
opening a card costs what it did (23.9 kB); showing the Skill Tree adds 16.5 kB (7.5 kB code,
2.5 kB style, 4.2 kB definitions, 2.2 kB shard), another player at another position 6.6 kB, and
a repeat 0 B. The manifest grew by the two families' file entries and the tree's metadata block.
ADR-117, on the size model: opening a ranked KPI's comparison adds 9.7 kB (8.4 kB lazy code and
style, a 0.5 kB index and a 0.7 kB slice), reopening it 0 B; the manifest gains four index entries
(about 100 B), not one per metric. ADR-110, on the size model: opening Win My Matchup adds 26.3 kB (its code and stylesheet; no
data), the first simulation 5.4 kB (the worker), a repeat 0 B, and YOLO 112.5 kB. A cold first
visit that opens it is 425.6 kB, 122.0 kB of it data. ADR-112, on the size model: the first visit
339.9 kB (+8.7, mostly the Opportunity Board's ESPN code in the entry bundle and the manifest's
new entries), a card +24.3 kB (+0.5), the ESPN trend on a card +5.0 kB (2.6 kB data, 2.4 kB lazy
chart code) and 0 B on repeat; the Opportunity Board's ESPN slice is 13.6 kB of its 135.3 kB.

