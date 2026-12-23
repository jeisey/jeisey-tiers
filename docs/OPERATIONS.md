# Operations, GitHub Actions, and Deployment

## 1. Operational objective

The public site should refresh daily without a server and should fail **safe**, not fail **fresh**. A stale correct site is preferable to a newly deployed corrupt one.

## 2. Workflows

### 2.1 `ci.yml`

Triggers:

- pull requests
- pushes to default branch where source/config/code paths matter
- manual dispatch optional

Permissions: read-only contents unless a specific test requires more (it should not).

Jobs:

1. Python setup via `uv` + frozen lock.
2. Python lint/format/type/tests.
3. Fixture mini pipeline + schema validation.
4. Node setup + `npm ci`.
5. frontend lint/type/unit.
6. build with fixture/public sample data.
7. optional Playwright smoke.

No live data vendor access in normal PR CI.

> **Phase-7 status: complete, three jobs.**
>
> - `python` — uv sync --frozen, `ruff check`, `ruff format --check`, `mypy`, `pytest` (with a JUnit report so the summary can count), `ffdraft config-check`, the fixture mini-pipeline, `validate-artifacts`, and a staleness check on the committed golden artifacts.
> - `web` — npm ci, lint, typecheck, vitest, a root build, and a project-Pages base-path build that asserts both that assets resolve under `/jeisey-tiers/` **and** that no absolute `/assets/` or `/data/` path survived.
> - `e2e` — Playwright over the built sites (root, `/jeisey-tiers/`, and the degraded-artifact and lifecycle scenarios), then `verify:board` against five of them: the root build, the matured-market build, the in-season build and both ADR-079 windows. The matured build is the only fixture with a non-null `market_trend`, so it is the only one that exercises the Trend column and the chart's slope readout; the in-season build is the only one where `view=auto` resolves to the ROS board rather than the Tier Board, which is the transition the 2026-09-15 refresh met in production because no gate had been aimed here (ADR-084).
>
> Caching: `~/.cache/uv` keyed on the lockfile, npm through `setup-node`, and the Playwright browser keyed on `package-lock.json` so a client upgrade can never pair with an old browser build. Each job writes a step summary.
>
> **ADR-098 additions.** The fixture sites are laid out by the production packager, so the `e2e` and cross-browser jobs install uv and the locked Python environment before `globalSetup` runs; the golden check uses `git status --porcelain`, because a stale served layout appears as new content-hashed files as well as deletions; and `e2e` ends with the **payload budget gate** — `npm run e2e:size-model` then `npm run verify:budget` on the size model — which fails the run on any budget miss (section 17.3).
>
> Permissions are `contents: read` with no per-job elevation, and three properties are pinned by `tests/unit/test_workflows.py` rather than left to review: CI never references `MARKET_DATA_REPO_TOKEN` or checks out the retained store, never runs a command that needs a vendor, and never requests a `pages:` scope. A pull request from a fork therefore cannot reach private data, and a MyFantasyLeague outage cannot turn a pull request red.

### 2.2 `daily-refresh.yml`

Triggers:

- `workflow_dispatch`
- daily schedule

Schedule: **07:17 America/New_York**. The non-round minute is deliberate — GitHub documents that scheduled workflows can be delayed during high load at the start of an hour — and the hour comes from Phase-0 evidence: 2026 depth-chart snapshots land at roughly 07:25-08:25 UTC, so this run reads a same-day snapshot (section 2.4).

**Current syntax, verified 2026-08-22.** GitHub Actions added an optional `timezone` field on `on.schedule` entries in March 2026, taking an IANA timezone name. The workflow therefore declares the wall-clock time and the zone, and daylight saving is handled upstream instead of being encoded as a UTC offset that would need editing twice a year:

```yaml
on:
  schedule:
    - cron: "17 7 * * *"
      timezone: America/New_York
```

`tests/unit/test_workflows.py` asserts the minute, the hour and the zone, so a future edit that silently reverts to a UTC offset fails a test.

**The implementation is three jobs plus a report, and the shape is the point (ADR-050).**

```text
capture ──▶ build ──▶ deploy          report (needs all three, if: always())
```

`capture` — the only job that contacts a vendor, and the only irreversible one:

1. check out the application source and the **private** retained store (`.github/actions/market-data-store`, with `persist-credentials: true` because this job pushes);
2. `ffdraft snapshot-market` — MFL cohorts plus the player directory, normalized and identity-resolved into the store. Required in Draft mode. In In-Season mode only, `continue-on-error` lets a failed capture proceed with an explicit warning and the raw step outcome in the summary: ADR-094 reads the draft market at the retained draft anchor, so today's ADP is evidence rather than a build input (ADR-095). The command still fails on an empty feed, and the store-integrity check remains required;
3. `ffdraft capture-market-source fantasyfootballcalculator_adp` — the second ADP market, retained under the same append-only discipline. `continue-on-error`: a second market is an enrichment, so an FFC outage degrades the board to one market rather than failing the refresh that publishes the intrinsic tiers (ADR-067);
4. `ffdraft capture-status` — the Sleeper current-status capture;
5. `ffdraft validate-market-history` — re-hash the whole store **before** anything is pushed, so a corrupt write is caught in the workspace rather than committed;
6. commit and push to the private store.

`build` — entirely offline; it reads retained bytes and the committed production model:

7. check out the store **at the exact commit `capture` pushed**, read-only (`persist-credentials: false`);
8. `ffdraft build-current --full-board` — loads the production model, does **not** retrain, and refuses to run if the feature-set or feature-schema hash disagrees (ADR-037). It publishes at `TIER_DEPTH_RULE.depth`, which is the *publication* rule and not Phase 4's frozen `TIER_BOARD_DEPTH`, and writes the untruncated fair-ranked board to `${RUNNER_TEMP}` for the next stage. Nothing uploads that file;
9. `ffdraft measure-market-cohorts` — re-runs the frozen selection rule against the newest snapshot (ADR-039), writing outside the checkout. Once the draft anchor binds, "newest" means newest at or before the board's `information_cutoff`, so from the anchor onward the selection stops moving (ADR-094);
10. `ffdraft build-arbitrage --full-board` — the deterministic A0 board against that selection, priced by every retained market rather than only MFL, and surfacing market-relevant players from beyond the published depth using the untruncated board from step 8 (ADR-063, ADR-067). After the anchor every market is read at the board's cutoff, so a thinning post-draft feed cannot fail `arbitrage.top_board_priced` (ADR-094);
11. `ffdraft build-ros` — only when the capture job resolved a `snapshot_week` (section 16.1.1). The in-season bundle: rest-of-season tiers, the Opportunity Board, the signal layer and the weekly start/sit projections, from the committed `intrinsic-ros-v1` and `weekly-startsit-v1` artifacts. Never trains, and not `continue-on-error`: the bundle is all-or-nothing inside the command, except that the weekly layer is withheld with a warning rather than costing a board (section 16.7, ADR-096);
12. `ffdraft package-site-data` — the served layout (manifest, slices, card shards) derived from whatever the steps above wrote (ADR-098, section 17.2);
13. `validate-artifacts --require-serving` — the pre-deploy gate, which now also proves the served layout exact and fails without it;
14. `npm ci`, then `npm run build` at `VITE_BASE_PATH=/jeisey-tiers/`, asserting the asset URLs and that every artifact reached `web/dist/data/`: the draft bundle always, the in-season bundle whenever `ros_tiers.json` was written, `weekly_projections.json` whenever it was written, and the manifest with every file it names;
15. `npm run verify:board` — the rendered board cross-checked against the artifact bytes, on the real board rather than fixtures. The page renders from the served slices and the check reads the full artifacts, so a pass is also the proof that serving changed no displayed value;
16. `npm run verify:budget --report-only` — the payload budgets on the real build, as warnings and in the summary (section 17.3);
17. assert the Pages artifact boundary, then `actions/upload-pages-artifact` as the **last** step.

`deploy` — `actions/configure-pages` and `actions/deploy-pages`, nothing else.

`report` — renders `scripts/workflow_summary.py` into the step summary whatever happened, so a failed refresh explains itself in the same place a successful one does. The run facts include the product mode, the rest-of-season board's week and rows, and the Start/Sit week and projection count, so a refresh that withheld the weekly layer on a warning says so on the page an operator reads (section 10). Since ADR-098 it also renders a **Served payload** section: every served family's file count, raw and level-5 gzip bytes and largest file, and the budget measurements beside their limits.

**Manual dispatch inputs.** `season` and `cohorts` override the defaults. `skip_capture` rebuilds and redeploys from retained history without calling a vendor — the intended way to re-run a deploy after a code fix, because MFL asks that the player database be requested at most once a day (ADR-017). `force_validation_failure` is the proof run described in section 8.

### 2.3 `retrain.yml`

Triggers:

- weekly schedule during active draft season, e.g. Sunday off-the-hour;
- manual dispatch always;

Offseason cadence can be reduced or schedule disabled/documented.

Steps:

1. build/reuse historical feature dataset;
2. run baseline and candidate folds;
3. calibrate candidate;
4. run leakage/feature audits;
5. generate metrics/model card;
6. compare candidate vs incumbent;
7. save candidate artifacts;
8. promote only if automated gate is fully deterministic and approved by spec, otherwise emit artifact/PR for review.

Retraining does not directly deploy the website unless followed by a normal validated inference/build path.

> **Phase-7 status: implemented, and it mostly declines to run (ADR-051).**
>
> The weekly schedule is kept — Sunday 06:43 America/New_York — but the first job is an **evidence gate**, not a build. `scripts/retrain_gate.py` asks whether there is a season after the model's last training season whose *fantasy horizon* is complete in the upstream weekly statistics. An unplayed season (nflverse answers 404) is "no"; an in-progress season whose weekly file stops short of the horizon is "no". Only a finished season is "yes". "Nothing to retrain" exits **0** and says which season it checked and why it did not qualify.
>
> That matters in August 2026 specifically: `intrinsic-cb-hurdle-v1` is trained through 2025, **2025 is the spent final holdout** (ADR-036) and cannot be re-sealed, and 2026 has not been played. A literal weekly retrain would either rebuild the same artifact or quietly consume partial in-season 2026 outcomes.
>
> When the gate does pass, the candidate job builds the historical dataset **with the independence proof on**, validates it, and runs `evaluate-intrinsic` on development folds. Its output is a workflow artifact and nothing else: the job asserts `models/` is unchanged before it finishes.
>
> `retrain.yml` holds `contents: read` everywhere, has no `pages:` scope, contains no Pages action and never pushes — all asserted by `tests/unit/test_workflows.py`. `ffdraft train-production` is deliberately absent: it needs a confirmation token and a written reason, and that token must never become a repository secret, because a token in a secret is a token a scheduled job can use.
>
> **Promotion path, in order:** a new evaluation/holdout protocol (2025 is spent) → `ffdraft train-production`, run deliberately → `ffdraft model-card` regenerated → an ordinary `daily-refresh`, which is the only path to Pages.

### 2.4 `source-probe.yml` (Phase-0 infrastructure)

Triggers: `workflow_dispatch`, plus pushes to `claude/phase-0-**` that touch the probe, its lockfile or the workflow itself.

Permissions: `contents: read` at workflow level, elevated to `contents: write` only in the probe job, which commits its report to the working branch.

Purpose: run `scripts/source_probe.py` in an environment with unrestricted egress and record what each source actually returns. It exists because source verification cannot be trusted to a development sandbox behind an egress policy (ADR-009). It is **not** part of the production refresh path and must never gate a deploy.

Re-run it before a launch, before promoting a model that depends on a source contract, or whenever an adapter starts failing in a way that smells like upstream drift.

Cadence facts confirmed by the probe and worth designing to:

- 2026 depth-chart snapshots land daily at roughly 07:25–08:25 UTC, so the recommended 07:17 America/New_York refresh (11:17/12:17 UTC) reads a same-day snapshot.
- MFL asks that the player database be requested no more than once per day and throttles over-limit clients with HTTP 429; the adapter needs backoff, and the player export needs a daily cache.
- Sleeper's player map is ~14.6 MB; fetch at most daily and stay well under the documented 1000 calls/minute.

### 2.5 `live-smoke.yml` (Phase-9B)

Triggers: `workflow_dispatch` only, with an optional `url` input defaulting to
<https://jeisey.github.io/jeisey-tiers>.

Permissions: `contents: read`, at workflow level and in its one job. It needs no secret at all:
everything it reads, including the artifacts it compares the rendered page against, is
downloaded from the public site itself.

Purpose: check the site **after** `actions/deploy-pages` has run. `daily-refresh.yml` verifies
the build it is about to publish, which is the right place for a gate — a failure there means
no deploy and the previous site keeps serving (ADR-050). What nothing checked before this was
the deployment: a build correct on disk can still be served from the wrong base path or miss a
file the packager never copied, and every gate in the refresh would have been green.

Four steps, each a script that also runs locally against a static server:

| step | what it proves |
|---|---|
| `verify-live.mjs` | the document, every script/stylesheet/icon href **under the deployed base path** and answering 200, the vendored fonts, the logo's decoded `naturalWidth`, all five JSON artifacts and four CSVs, the three views, a player card, a shared query-state link across a reload, a phone reflow, and that no request leaves the site's origin |
| `verify:board` | every rendered tier row, chart mark, arbitrage row, status badge, **the rest-of-season row where a build published one**, and the player card's retained market history — per published market, plus the cross-market overlay — against the bytes the site served |
| `verify:presets` | all nine scoring × league-size blocks resolve, in the artifact and in the browser |
| `verify:csv` | all four exports downloaded and parsed |

It is deliberately **outside** the production job graph: dispatch-only, gating nothing,
deploying nothing. `tests/unit/test_workflows.py` pins that — no `pages:` scope, no write
permission, no credential, no schedule, and not referenced by `daily-refresh.yml` or `ci.yml`.
A schedule would make an observation look like a gate.

Run it after a release deploy, and whenever the live site is suspected of disagreeing with the
build that produced it.

## 3. Public repository cost

The architecture assumes a public repository using standard GitHub-hosted runners and GitHub Pages. GitHub's current documentation states standard hosted runners are free for public repositories and Pages is available for public repositories on GitHub Free. Avoid larger runners or paid services unless a future benchmark proves necessary.

> **Resolved in Phase 7 (2026-08-22).** `jeisey/jeisey-tiers` is now **public**, so the free-runner and Pages assumptions above hold. The Phase-0 observation and the ADR-016 deferral that replaced it are closed.
>
> The visibility change forced a storage change rather than following from one. The retained capture store used to be a branch of this repository, and GitHub visibility is a property of a repository, not of a branch — there is no private branch inside a public repository. The store therefore moved to a **separate private repository** first, and only then was visibility changed (**ADR-049**). Section 5.3 records the topology and the credential.
>
> Two obligations travel with publicity rather than with the deploy. The retained MFL and Sleeper payloads stay a private research cache, not a redistribution; and Sleeper's non-commercial terms bind what the site *publishes*, so the free, ad-free, non-commercial character of the deployment is a licence condition (`docs/SECURITY_LICENSE.md` section 10).

## 4. Caching

Cache:

- `uv`/Python package downloads
- npm cache
- nflreadpy download/cache where license and cache keys allow
- historical feature intermediates keyed by source/schema/config hashes

Do not cache:

- secrets
- mutable production model under an ambiguous key
- outputs in a way that can mix scoring/season/configs

Cache misses must be correct, only slower.

> **Phase-7 implementation.** Four caches, and the key of each is chosen so a hit and a miss cannot differ.
>
> | cache | path | key context | why the key is enough |
> |---|---|---|---|
> | uv | `~/.cache/uv` | runner OS, Python minor, `uv.lock` hash | a different lockfile is a different key, so a hit restores the same resolved set |
> | npm | handled by `setup-node` | `package-lock.json` | same argument, upstream |
> | Playwright browser | `~/.cache/ms-playwright` | runner OS, `package-lock.json` hash | the lockfile pins `@playwright/test`, so a client upgrade cannot pair with an old browser build |
> | nflverse downloads | `$RUNNER_TEMP/nflreadpy-cache` | runner OS, `uv.lock`, season, `config/source-registry.yaml` hash, **UTC date** | see below |
>
> The nflverse cache is the one that needed thought, and it has **no `restore-keys`** on purpose. The obvious pattern — a unique key plus a prefix fallback — would restore *yesterday's* release on a fresh key, which means a cache hit would serve staler rosters than a cache miss. That is precisely the failure this section forbids. With the UTC date in the key and no fallback, a hit can only ever be the same day's release; a miss re-downloads and is merely slower. `NFLREADPY_CACHE=filesystem` and `NFLREADPY_CACHE_DIR` point the client at it.
>
> Nothing caches a credential, a model artifact, or the private store. The store is a git checkout made fresh in each job that needs it, at a named commit.

> **The browser's caches (ADR-098).** GitHub Pages sends `max-age=600` and an ETag that is the
> deploy time, so HTTP caching keeps a file for one deploy at most (section 17.1). The page adds
> one cache of its own: every content-addressed file under `data/serve/` is kept in the Cache API
> (`jeisey-tiers-data-serving-v1`), verified against its hash on every read, and pruned to the
> files the current manifest names. The manifest itself is always revalidated. There is no
> service worker.

## 5. Market snapshot persistence

Recommended separate `data` branch job has narrowly scoped `contents: write` permission and only runs after market validation.

Snapshot manifest includes:

- date/time
- source
- scoring/league cohort
- record count
- hash
- schema version
- retrieval source metadata

If snapshot persistence fails after current public output was otherwise computed, decide whether this is critical. Recommended: during draft season, treat failure as **critical for arbitrage deployment** because losing history undermines future modelability; Tier deployment may proceed independently if workflow architecture supports separate artifacts safely.

### 5.1 Phase-5 implementation

`.github/workflows/market-capture.yml` is the live mechanism, and it is deliberately the *minimum* Phase 5 needed: a manual `workflow_dispatch` plus a push trigger on a single request file, `.github/market-capture.request`. Editing market code never spends a runner or appends a snapshot; bumping `revision:` in the request file (and saying why) does. Scheduling remains a Phase-7 deliverable.

It runs on a GitHub runner for the reason ADR-009 recorded — the development sandbox answers 403 to `CONNECT` for `api.myfantasyleague.com` and `api.sleeper.app`, so verification there is impossible by construction — and it writes to the dedicated long-lived `market-data` branch, never to a code branch.

> **Phase-7 change (ADR-049).** That branch now lives in a separate private repository; see section 5.3. The commands, the order of operations and the idempotency argument below are unchanged. `market-capture.yml` is no longer the only capture mechanism either: `daily-refresh.yml` takes a capture every morning, and this workflow is now the deliberate out-of-band one — an extra snapshot before a rules change, a wide `study` capture for a cohort re-measurement, or a re-run of a failed capture.

Order of operations, and why:

1. `ffdraft snapshot-market` retrieves the requested cohorts plus the player directory, normalizes, resolves identity and writes the snapshot into a checkout of `market-data`;
2. `ffdraft capture-status` retrieves and retains the Sleeper current-status capture;
3. `ffdraft validate-market-history` re-hashes the whole store **before** anything is pushed, so a corrupt write is caught locally rather than committed;
4. only then does the job commit and push.

The job is serialized against itself with a `concurrency` group: two concurrent captures could race on the same push, and an append-only store would rather not find out.

**Idempotency is the retry story.** A re-run that produces identical bytes is a no-op, so a failed push can simply be re-run. A re-run that produces *different* bytes for an existing timestamp fails closed — take a new snapshot instead.

### 5.2 Phase-5 commands

```bash
# network, runner only
uv run ffdraft snapshot-market --season 2026 --cohorts study --store ../market-data
uv run ffdraft capture-status  --season 2026 --store ../market-data

# offline, reproducible from retained bytes
uv run ffdraft validate-market-history ../market-data --season 2026   # market and status
uv run ffdraft measure-market-cohorts --store ../market-data     # writes docs/market-cohorts/
uv run ffdraft build-current --store ../market-data              # tiers + player_status
uv run ffdraft build-arbitrage --store ../market-data            # A0 board, merges metadata
uv run ffdraft arbitrage-card
```

`--cohorts` takes `production` (the three cohorts a routine capture retains), `study` (every candidate, for a cohort measurement) or an explicit id list. `build-current --store` reads the retained Sleeper capture instead of calling Sleeper live, which is what makes the status artifact reproducible offline; without it the artifact degrades to nflverse-only and the Tier board is unaffected.

**"Offline" here means network-independent replay from the Git-backed store, not local-only state.** `../market-data` is a clone of this repository's `market-data` branch, sitting beside the working tree; see `docs/ARCHITECTURE.md` section 6.3 for the topology and the exact clone command. Everything in the second block above reads retained bytes and calls no vendor.

### 5.3 The private retained-data repository (Phase 7, ADR-049)

The store lives in **`jeisey/jeisey-tiers-market-data`**, a private repository whose default and only branch is `market-data`. The application repository is public; a public repository has no private branch, so the store could not stay where ADR-038 put it.

The address is written down **once**, in `config/source-registry.yaml`:

```yaml
decisions:
  market_history_repository: jeisey/jeisey-tiers-market-data
  market_history_repository_visibility: private
  market_history_repository_secret_name: MARKET_DATA_REPO_TOKEN
  market_history_branch: market-data
```

`.github/actions/market-data-store` reads those keys and checks the store out. No workflow contains the literal, and `tests/unit/test_workflows.py` fails if one grows it — so moving the store again is one edit to one file.

**The credential.** A workflow in the public repository cannot use its ordinary `GITHUB_TOKEN` to write another repository's contents. `MARKET_DATA_REPO_TOKEN` is a fine-grained personal access token scoped to `jeisey/jeisey-tiers-market-data` **alone**, with Contents: Read and write, held as a repository secret on `jeisey/jeisey-tiers`.

To provision or rotate it:

1. GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token.
2. Resource owner `jeisey`; **Only select repositories** → `jeisey/jeisey-tiers-market-data` and nothing else.
3. Repository permissions → **Contents: Read and write**. Nothing else — not Actions, not Metadata beyond the mandatory read, not Workflows.
4. Set an expiry and put the renewal in the calendar; see the failure mode below.
5. `jeisey/jeisey-tiers` → Settings → Secrets and variables → Actions → New repository secret, named `MARKET_DATA_REPO_TOKEN`.

Three rules bound its use, and all three are enforced rather than remembered:

- it is passed to `actions/checkout` through its `token:` input and **never** interpolated into a URL, a log line or a shell variable — the pre-Phase-7 workflow built `https://x-access-token:${GH_TOKEN}@github.com/...` in a shell block, and that construction is gone;
- read-only jobs check out with `persist-credentials: false`, so no credential survives into a frontend build or a Pages artifact;
- `ci.yml` never references it, so a pull request from a fork cannot reach the store.

**When the token expires**, the daily refresh fails at its first job with a message naming the secret, the deploy job is never reached, and the previously deployed site stays live and stale. That is the intended failure: loud, early, and non-destructive.

**What a contributor without access can still do:** everything except rebuild the production board. The whole Python suite, the whole frontend suite, the end-to-end run and the fixture pipeline are network-free and store-free by construction.

### 5.4 Phase-6 commands

```bash
# the whole frontend gate, all offline
npm ci
npm run lint
npm run typecheck
npm run test -- --run
npm run build                                    # root path
VITE_BASE_PATH=/jeisey-tiers/ npm run build      # project Pages path
npm run e2e                                      # builds six sites, then 62 Playwright tests
npm run e2e:browsers                             # the three-engine smoke — RUNNER ONLY, see below

# review aids
npm run e2e:build                                # just the sites + fixture artifacts
npm run e2e:screens -- docs/visual-qa/<date>     # the visual-QA screens
npm run verify:board                             # rendered board vs artifact bytes, live build
node web/tests/e2e/measure-performance.mjs       # timings on a production-scale synthetic board
node web/tests/e2e/measure-performance.mjs --css <file>   # …with one motif neutralised
```

**The fixture builds include a second market condition, and two markets with different
retained histories.** `/scenario/matured/` serves the same board priced by a sufficient cohort,
with medium confidence and a measured trend, because the default fixture is the launch
condition — uniformly `low`, null trend — and Phase 8 found that a suite bound to only that had
frozen a state production had already left.

The same build now also carries what ADR-081 found missing: **MyFantasyLeague's window
qualifies for `phase5_trend_v1` and FFC's does not**, so one card shows a slope and the other
shows a chart beside `trend collecting`. `/scenario/no-ffc-history/` removes FFC's series
entirely, which is the state a newly enabled source is in on its first morning.
`verify:board` can be pointed at the matured build, which is the only way to check the Trend
column and the chart against artifact bytes:

```bash
node web/tests/e2e/static-server.mjs &
node web/tests/e2e/verify-board.mjs \
  --url http://localhost:4173/scenario/matured/ --data web/dist-matured/data
```

**Comparing frontend performance across sessions does not work.** Three runs of identical code in
the development sandbox varied by up to 9×. A comparison has to be an interleaved A/B on one
machine: build the other arm in a `git worktree`, symlink `node_modules`, and alternate the runs.
`--css` neutralises one motif so a cost can be attributed to it — on a quiet machine.

**`npm run e2e:browsers` cannot run in a development sandbox behind an egress policy.** It
needs Firefox and WebKit, and Playwright downloads those from `cdn.playwright.dev`, which the
sandbox blocks — Chromium is preinstalled there, the other two are not and cannot be fetched.
`ci.yml`'s `browsers` job is where the three-engine smoke actually runs, the same shape as the
source probes under ADR-009. `npm run e2e` deliberately excludes it so the local gate is
green-or-red on things the local machine can actually decide (ADR-059).

`npm run e2e` produces its own builds through `globalSetup`, so it needs no prior `npm run build`; `E2E_SKIP_BUILD=1` reuses what is on disk while iterating on a spec. The end-to-end server is `web/tests/e2e/static-server.mjs`, which maps URLs to files under `web/dist*` and serves nothing else — every spec additionally fails on a request that leaves localhost.

`npm run verify:board` is the one command that needs the **real** generated artifacts rather than fixtures: build the site with `web/public/data/` populated and it serves the build itself, then cross-checks rendered tier rows, chart-mark labels, arbitrage rows and status badges against the artifact bytes. A badge is checked in both directions and against the record's own words — it must appear for exactly the players whose status record carries an annotation, injury or not, and its body part must be the artifact's (ADR-082); the roster codes themselves are never enumerated, because the in-season feed publishes ones an August feed does not. It also opens a player card once per market in `market_trend_series.json` and compares the drawn marks, the latest reading and the legend's slope with that market's own record — the check that would have caught a second market shipping with a price and no history (ADR-081). In season it opens one card per position and compares every role rail's latest value, change and bar count, the points rail, the next game, the implied points and the add-momentum strip with `player_usage.json`, `team_matchups.json` and `behavior_trend_series.json`, does the same for every Pick of the Week evidence row, and fails any quarterback card or pick that leads with a snap or target share (ADR-091). That is the check behind the Phase-6 exit gate's "chart values agree with the table" clause, and `daily-refresh.yml` runs it on every production build before uploading the Pages artifact. Every navigation names its view: `view` defaults to `auto`, which resolves to the ROS board once the season has started, so a bare link stopped meaning "the Tier Board" on 2026-09-15 and took the whole gate with it (ADR-084). Which board `auto` opens is itself checked against whether the build published `ros_tiers.json`, and where it did, the rest-of-season rows are compared with that artifact — the board a visitor actually sees in season, and until then the one published board no pre-deploy gate looked at.

Phase 7 made it self-contained — Phase 6 needed a server started by hand — and gave it three options:

```bash
npm run verify:board                                    # serve web/dist at /, check it
npm run verify:board -- --base-path /jeisey-tiers/      # what the production build runs
npm run verify:board -- --url https://jeisey.github.io/jeisey-tiers --data web/public/data
```

With `--url` no server is started and the check runs against a site somebody else is serving. That is the **deployed** production smoke test: the page comes from GitHub Pages, the numbers it is compared against come from the artifacts the build produced.

Two environment variables matter in a sandbox: `PLAYWRIGHT_CHROMIUM_EXECUTABLE` points at a preinstalled Chromium when the image's build number does not match the pinned Playwright release, and `E2E_PORT` moves the static server.

## 6. Least-privilege permissions

Suggested separation:

### CI

`contents: read`

### Pages build/deploy

Use official documented permissions, typically:

- `contents: read`
- `pages: write`
- `id-token: write`

plus Pages environment.

### Data snapshot writer

`contents: write` only in the job that actually commits to data branch; avoid giving the whole workflow broad write access if job separation can prevent it.

> **Phase-7 implementation.** Every workflow declares `permissions: contents: read` at the top. What each job actually holds:
>
> | workflow | job | permissions |
> |---|---|---|
> | `ci.yml` | all three | `contents: read` |
> | `daily-refresh.yml` | `capture` | `contents: read` |
> | `daily-refresh.yml` | `build` | `contents: read` |
> | `daily-refresh.yml` | `deploy` | `contents: read`, `pages: write`, `id-token: write`, environment `github-pages` |
> | `daily-refresh.yml` | `report` | `contents: read` |
> | `retrain.yml` | both | `contents: read` |
> | `market-capture.yml` | `capture` | `contents: read` |
> | `daily-refresh.yml` | `retain-shadow` | `contents: read` (pushes to the store through `MARKET_DATA_REPO_TOKEN`) |
> | `weekly-v2-prospective.yml` | `look` | `contents: read`, `issues: write` (store token, persisted, pushes the look) |
> | `release.yml` | `release` | `contents: write` (creates a tag and a release) |
> | `phase10-linkage.yml`, `source-probe.yml`, `source-probe-weather.yml` | their one job | `contents: write` at job level only (commit evidence to the dispatching branch) |
> | `live-smoke.yml`, `source-probe-ffc.yml`, `source-probe-phase10.yml` | all | `contents: read` |
>
> **Updated 2026-10-02 (`docs/SECURITY_REVIEW_2026-10-02.md`).** `phase10-linkage.yml` was the one
> workflow whose top-level default was `contents: write`; it is now `contents: read` like every
> other, and its job elevates itself. No workflow expands a dispatch input, event payload or ref
> name inline into a `run:` block any more: such values reach the shell through `env:`, and a
> season/cohort input is validated before it becomes a step output that later blocks expand.
> `tests/unit/test_workflow_security.py` asserts both, the job write allow-list above, and the
> store-token boundaries, over every file in `.github/`.
>
> **The capture jobs got narrower, not wider.** They used to need `contents: write` on this repository to push to a branch here; they now need `contents: read` here plus a token scoped to one other repository. Separating the data from the code made this repository's own permissions strictly smaller.
>
> `actions/configure-pages` lives in the deploy job rather than the build job for the same reason: it is the only step that needs a `pages:` scope for its own sake, and putting it upstream would have meant widening the build job for an output nothing consumes.
>
> The whole table is asserted by `tests/unit/test_workflows.py`, including the environment name and the absence of any `pages:` scope from `ci.yml` and `retrain.yml`.

## 7. Concurrency

Daily production workflow should use a concurrency group so two refreshes cannot race and deploy out of order.

Recommended semantics:

- group: production refresh
- cancel older in-progress run when a newer manual/scheduled run supersedes it **only if** cancellation cannot interrupt an irreversible snapshot write; order steps accordingly.

Pages deploy should never publish an older build after a newer one.

> **Phase-7 implementation (ADR-050).** Two groups, neither of which cancels.
>
> - Workflow level: `group: production-refresh`, `cancel-in-progress: false`. Cancelling is the dangerous option, because a cancellation between `git commit` and `git push` in the capture job drops a validated snapshot on the floor. Queueing also *supplies* the ordering this section asks for: a superseding run waits for the run it supersedes, so it deploys after it rather than racing it, and an older build can never land on top of a newer one.
> - Deploy job: `group: pages`, `cancel-in-progress: false`, so the publish serializes against any other Pages publisher.
>
> The two groups cannot deadlock. The workflow-level group is held before any job starts, so a queued run has not begun and therefore cannot be holding `pages`.
>
> `market-capture.yml` keeps its own `market-capture` group, also without cancellation, so an out-of-band capture cannot race a scheduled one on the same append.
>
> One consequence worth stating plainly: if a refresh is queued behind a long one, it starts late. That is the trade this project wants — a late deploy is recoverable, a lost capture is not.

## 8. Last-known-good behavior

GitHub Pages deployment occurs only after validation and frontend build success. A failed workflow simply performs no Pages deployment, leaving previous deployment live.

Do not have an early step delete/replace production branch contents before validation.

> **Phase-7 implementation (ADR-050).** Last-known-good is the job graph, not a set of `if:` guards. `deploy` `needs: build`, `build` `needs: capture`, and the deploy job's only content is `actions/configure-pages` and `actions/deploy-pages`. A failed gate anywhere leaves the deploy job unreached, and nothing anywhere clears, empties or replaces the live site — so "no deploy" and "the previous site is still serving" are the same event rather than two things that have to agree.
>
> `actions/upload-pages-artifact` is the **last** step of the build job, after artifact validation, the frontend build, `verify:board` and the artifact-boundary assertion. There is no window in which a build that failed a gate exists as a deployable artifact.
>
> **The forced-failure proof.** `workflow_dispatch` carries `force_validation_failure`, default false. It is unreachable from the schedule — `inputs` is empty on a scheduled run, and the step also asserts `github.event_name == 'workflow_dispatch'` — and `tests/unit/test_workflows.py` asserts that guard.
>
> When set, the run does **not** call `exit 1`. It corrupts a generated artifact so that VORP quantiles are no longer non-decreasing, then runs the ordinary `validate-artifacts` gate. What rejects the build is `artifact.non_monotonic_quantiles`, a production critical check from `docs/ARCHITECTURE.md` section 12 — not a switch added for the test. A proof that only shows `exit 1` works would prove nothing about the gate.
>
> Note what the proof run deliberately does *not* undo: the capture job runs first and its snapshot is committed to the private store. That is correct. A retained snapshot records what was observed; a failed build downstream of it is a reason not to publish a page, not a reason to forget the day's prices.
>
> The recorded proof and its run evidence are in `docs/PHASE7_DEPLOYMENT.md`.

## 9. Freshness thresholds

Configurable per source.

Initial approach:

- current roster/depth/source expected daily: warn after expected interval, critical after materially stale threshold (e.g. > 48h during draft season, to be tuned in Phase 0);
- market ADP: warning/critical thresholds aligned to source cadence;
- historical sources: freshness less important; validate version/completeness.

Thresholds belong in config, not code.

## 10. Workflow summary

Every daily run publishes a summary like:

```text
Build ID / Git SHA
Season / presets generated
Intrinsic model version
Arbitrage mode/version
Source status:
  nflverse players  PASS  as-of ... records ...
  depth charts      PASS  as-of ...
  Sleeper           WARN  ...
  MFL ADP           PASS  ...
Identity coverage
Tier record counts
Arbitrage record counts
Quality warnings
Pages deployment URL/status
```

Never put secrets/raw tokens in summaries/logs.

> **Phase-7 implementation.** `scripts/workflow_summary.py` renders it, so the numbers come from JSON that already exists and a mistake is a red test rather than a malformed summary. The script reads only generated artifacts and the retained store's own manifests; the workflow passes the handful of run-scoped facts it knows (trigger, run URL, code SHA, store commit before and after, whether the store was appended, season state, product mode, the rest-of-season board's week and row count, the Start/Sit week and projection count, deploy result, Pages URL) through `--fact`. It never reads an environment variable holding a secret.
>
> `RUN_FACTS` is an allow-list: a fact the workflow passes and the list does not name is parsed and dropped. Until ADR-096 the season state, product mode and both rest-of-season facts were dropped that way on every run. `tests/unit/test_workflow_summary.py` now fails if `daily-refresh.yml` passes a fact the summary does not print.
>
> A daily refresh summary carries: build id, generated-at, season, intrinsic model version, methodology version, arbitrage mode and method version; a per-source table with status, retrieval time, source-as-of and record count; the market snapshot key, cohort rule version and trend availability; **the cohort selected per preset with its failed clauses**; the confidence distribution and median per-player draft sample; per-cohort identity coverage read from the capture's own manifest; record counts for all four artifacts and the player-status match count; and the quality gate with its warnings in a collapsed block.
>
> When a gate before the artifact build failed, the summary says so in the shape that matters — *nothing was generated, so nothing could be deployed, and the previously deployed site is still live* — rather than rendering an empty table.

## 11. Failure triage

### Source HTTP/schema failure

- mark source failure;
- save diagnostic metadata/log excerpt;
- no production deploy if critical;
- do not auto-edit adapter blindly in the workflow.

> **What counts as a failure (ADR-083).** A single transient response no longer does. Every
> vendor adapter carries a bounded retry budget, nflverse included: 4 retries with
> 0s/2s/4s/8s backoff on 429 and 5xx, declared in `config/source-registry.yaml` and applied
> by `ffdraft.sources.nflverse_http`. Triage begins once that budget is spent, or
> immediately on a 404 — which is not retried, because an nflverse per-season file that has
> not been published yet answers 404 legitimately and a file that has moved is a contract
> change. The retry changes when the refresh gives up, never what it publishes: no mirror is
> substituted and no cached copy is served, so a spent budget still fails the job and still
> leaves the previous site live.
>
> **A 200 with a broken body counts as transient too (2026-12-01).** Both refreshes that day
> failed in the build job with `parquet: File out of specification: The file must end with
> PAR1` — two different nflverse files, five hours apart, each answering 200 with a body that
> was not the file. The same budget now covers that, and a connection dropped mid-body. If the
> error still appears (`HTTP 200 with N bytes that are not a complete parquet file; gave up
> after 5 attempt(s)`), the upstream asset itself is broken: wait for nflverse and re-run.

### Model artifact mismatch

Critical. Stop.

### Model/current feature drift

If required feature absent or incompatible, stop. Do not silently fill with zero unless that behavior is explicitly trained/tested.

### Optional source failure

Continue only through documented fallback path.

### Frontend build failure

No deploy; previous site remains.

## 12. Scheduled workflow inactivity caveat

GitHub documents that scheduled workflows in public repositories can be automatically disabled after long repository inactivity. Market snapshot commits may naturally keep activity present, but do not rely on that as a guarantee. Document how to re-enable schedules and include a release/offseason checklist.

> **Phase-7 note.** The hazard got slightly worse when the store moved (ADR-049): the daily capture now commits to the *private data* repository, so it no longer creates activity in the public application repository at all. Nothing about a run of `daily-refresh.yml` pushes a commit here.
>
> **How to re-enable a disabled schedule:** Actions → the workflow → the banner GitHub shows on a disabled scheduled workflow → *Enable workflow*. Then run it once with `workflow_dispatch` to confirm it still works before trusting the next scheduled fire.
>
> **Offseason checklist**, once the draft season ends:
>
> 1. decide whether a daily capture is still worth it — ADR-010 wants three draft seasons of snapshots, and the off-season aggregate barely moves;
> 2. if reducing cadence, edit the `cron` rather than disabling the workflow, so the run history stays continuous;
> 3. check `MARKET_DATA_REPO_TOKEN`'s expiry before the next preseason (section 5.3);
> 4. re-run `scripts/source_probe.py` before the next launch — source-schema drift is detected, not prevented.

## 13. Branch protection recommendation

Default branch:

- require CI status checks before manual merges where practical;
- no direct workflow bot writes except explicitly designed data/model promotion process;
- protect production model changes from accidental automatic overwrite.

## 14. Dependency maintenance

Enable Dependabot or equivalent for Python/GitHub Actions/npm if it does not create excessive noise. Pin official GitHub Actions by major version or commit according to current security best practice; use trusted official actions for Pages.

## 15. Observability without external services

Use:

- GitHub Actions run history
- step summaries
- uploaded small diagnostic artifacts/model reports
- public `build_metadata.json`
- optional automatically opened GitHub issue after repeated scheduled failures only if implemented carefully to avoid issue spam

Do not add paid observability for V1.


---

## Phase-2 commands

The historical modelling dataset is built and checked with three commands. Only the first touches the network.

```bash
# Build the dataset for target seasons 2014 through the last completed season, and write
# data/historical/ (tables, quality report, manifest, feature dictionary). Takes a few
# minutes of nflverse downloads plus the leakage proof, which rebuilds each season with its
# own statistics deleted.
uv run ffdraft build-historical --last-season 2025 --git-sha "$(git rev-parse --short HEAD)"

# Re-run the table-level leakage and semantic audits over a dataset already on disk, and
# check it still matches the content hashes in its manifest. No network.
uv run ffdraft validate-historical data/historical

# Print the feature dictionary. docs/FEATURE_DICTIONARY.md is this output; a test asserts
# the committed copy matches the code.
uv run ffdraft feature-dictionary
```

Useful flags:

- `--first-season` defaults to 2014, the first season whose *previous* season has snap counts.
- `--league-preset` is repeatable and defaults to the launch presets; each extra preset multiplies the VORP label count.
- `--no-write` builds and validates without writing anything, for checking a change.
- `--skip-independence-check` skips the rebuild-with-target-season-deleted leakage proof. It roughly triples build time, so the flag exists for iteration — never for a dataset anything downstream will use.

**Nothing is written when the gate fails.** As with the public artifacts (section 8), a failed critical check leaves whatever was there before intact, so a bad run cannot replace a good dataset with a broken one.

`scripts/capture_source_schemas.py` re-records the upstream schemas the Phase-2 adapters are written against. Run it from an environment with egress to the nflverse release hosts (ADR-009) and review the diff before committing: a changed fixture is a changed upstream contract.

CI does not build the historical dataset — it needs live vendor access, which `ci.yml` deliberately avoids. What CI does run is the full network-free suite, including the fixture-driven historical mini-pipeline and every leakage audit.

---

## Phase-3 commands

The evaluation harness runs entirely offline against the dataset `build-historical` wrote.

```bash
# Rolling-origin development experiment over both training windows, writing
# docs/experiments/phase3-intrinsic-baselines/{experiment.json,experiment.md}.
uv run ffdraft evaluate-intrinsic --git-sha "$(git rev-parse --short HEAD)"
```

Useful flags:

- `--window` is repeatable and defaults to both policies (`W1_all_history`, `W2_modern_era`).
- `--model` is repeatable and defaults to `B0 B1 Q1`.
- `--validation-season` is repeatable and defaults to 2020-2024. Passing a sealed season is refused, not filtered.
- `--no-diagnostic-folds` skips the W1-only 2017-2019 folds.
- `--bootstrap-replicates` defaults to 1000; `--seed` defaults to 20260819. Both are recorded in the report.
- `--write-predictions` additionally writes row-level predictions as Parquet for offline inspection. They are gitignored.

**The final holdout is sealed.** Season 2025 is dropped from the modelling frame at load time, so an ordinary run does not have the rows. Evaluating it requires all three of `--final-eval`, `--confirm-final-eval RELEASE-FINAL-HOLDOUT-2025` and `--final-eval-reason "<why>"`, plus a single `--window`; anything less exits 2 with a refusal. Running it consumes the holdout, and the command says so. Phase 3 never ran it.

Exit status is the usual contract: 0 when the gate passes, 1 when a critical check fails — including "no candidate passed the frozen promotion gate", which is a red build rather than a quiet note.

CI does not run the experiment: it needs the historical dataset, which needs live vendor access. What CI runs is `tests/model/`, which drives the same folds, models, metrics, bootstrap and gate over a synthetic table.

---

## Phase-4 commands

Phase 4 runs in four stages, in this order. Each writes a committed experiment report, and
each stage's decision is made by a rule frozen in `ffdraft.modeling.rules` before its
evidence existed (ADR-030). Every development command runs offline against the dataset
`build-historical` wrote; none of them can reach the sealed season.

```bash
# Stage B — the predictive distribution: calibration, horizon sensitivity, Candidate A vs B.
# Writes docs/experiments/phase4-intrinsic-distribution/ and the promoted architecture's
# out-of-fold predictions to data/phase4/ for stage C. ~25 minutes.
uv run ffdraft evaluate-distribution --git-sha "$(git rev-parse --short HEAD)"

# Stage C — the Monte Carlo draw count and the fair-ranking statistic.
uv run ffdraft evaluate-simulation --git-sha "$(git rev-parse --short HEAD)"

# Stage C — the tier penalty and the bootstrap stability gate. Reads the draw count and
# ranking statistic from the simulation report unless --draws/--statistic override them.
uv run ffdraft evaluate-tiers --git-sha "$(git rev-parse --short HEAD)"
```

Then the freeze checkpoint (`ffdraft.modeling.frozen`) is committed, and **only then**:

```bash
# Stage E — the sealed final holdout, run exactly once against the frozen architecture.
uv run ffdraft evaluate-intrinsic \
  --final-eval \
  --confirm-final-eval RELEASE-FINAL-HOLDOUT-2025 \
  --final-eval-reason "<why>" \
  --window W1_all_history \
  --model B0 --model CB \
  --out docs/experiments/phase4-final-holdout
```

After the holdout passes:

```bash
# Train the frozen architecture on 2014-2025 and write models/production/<version>/.
# The seal still has to be opened deliberately, with the same token.
uv run ffdraft train-production \
  --allow-unsealed \
  --confirm-final-eval RELEASE-FINAL-HOLDOUT-2025 \
  --final-eval-reason "<why>" \
  --git-sha "$(git rev-parse --short HEAD)"

# Build the current season's board and write the public artifacts.
uv run ffdraft build-current --git-sha "$(git rev-parse --short HEAD)"
uv run ffdraft validate-artifacts web/public/data

# Regenerate the model card and the tier-method report from the committed reports.
uv run ffdraft model-card --git-sha "$(git rev-parse --short HEAD)"
```

Three operational notes.

**`build-current`'s information cutoff is the build timestamp**, not the target season's
draft anchor, and the two are recorded separately in the quality report. A build running in
August 2026 stands before the 2026 anchor, so pretending that anchor had occurred would be
claiming knowledge of roster moves that have not happened. The cutoff is
`min(as_of, anchor)`, which also means a current row can never see more than a training row
would have. The rule version travels on the row: `current_build_as_of_v1` when the build
timestamp binds, the ADR-021 rule when the anchor does.

**Current roster status is metadata, never a model input.** A player the current roster
records as retired is excluded from the board; every other status - reserve, cut, exempt, or
absent from the roster entirely - annotates the row and leaves it in place, because absence
from a roster in August is not evidence of absence from the league in September.

**Model/feature compatibility fails closed.** `build-current` refuses to run when the model
artifact's feature-set hash or feature-schema hash disagrees with the build's, rather than
serving a model on a contract it was never validated against.

CI runs none of these: they need the historical dataset and live vendor access. What CI runs
is `tests/model/`, `tests/unit/` and `tests/integration/`, which drive the same rules,
sampler, allocation, segmentation, artifact writers and seal over synthetic and fixture data.

---

## Phase-7 commands

Deployment has no new *data* commands. What Phase 7 added is a way to run the deployed
product's own checks from a terminal, and two gate scripts the workflows call.

```bash
# The retained store, now a separate private repository (ADR-049).
git clone https://github.com/jeisey/jeisey-tiers-market-data ../market-data
uv run ffdraft validate-market-history ../market-data --season 2026

# The production build, exactly as daily-refresh.yml runs it.
uv run ffdraft build-current          --store ../market-data --git-sha "$(git rev-parse --short HEAD)"
uv run ffdraft measure-market-cohorts --store ../market-data --out /tmp/market-cohorts
uv run ffdraft build-arbitrage        --store ../market-data --selection /tmp/market-cohorts/cohorts.json
uv run python -m ffdraft.cli validate-artifacts web/public/data

VITE_BASE_PATH=/jeisey-tiers/ npm run build
npm run verify:board -- --base-path /jeisey-tiers/

# The deployed site, against the artifacts the build produced.
npm run verify:board -- --url https://jeisey.github.io/jeisey-tiers --data web/public/data

# Would a retrain be legitimate right now? Exits 0 either way.
uv run python scripts/retrain_gate.py

# Render a refresh summary locally, from artifacts already on disk.
uv run python scripts/workflow_summary.py --artifacts web/public/data --store ../market-data

# Regenerate the favicon from the owner's logo; --check compares the committed bytes instead
# of writing, which is what ci.yml runs (Phase 9B).
uv run python scripts/make_favicon.py
uv run python scripts/make_favicon.py --check
```

## Phase-9B verification commands

Three verifiers added for the launch checklist. Each takes either a local build or a deployed
`--url`, so the same check runs in a sandbox and on a runner.

```bash
# All nine scoring x league-size blocks, in the artifacts and in the browser.
npm run verify:presets
npm run verify:presets -- --dist web/dist --base-path /jeisey-tiers/

# All four CSV exports, downloaded and parsed.
npm run verify:csv
npm run verify:csv -- --base-path /jeisey-tiers/

# The deployed site. Downloads what it serves into --out, so the three checks above can then
# be pointed at the same bytes. Not reachable from this sandbox; run it through live-smoke.yml.
npm run verify:live -- --url https://jeisey.github.io/jeisey-tiers --out live-artifacts
npm run verify:board   -- --url https://jeisey.github.io/jeisey-tiers --data live-artifacts
npm run verify:presets -- --url https://jeisey.github.io/jeisey-tiers --data live-artifacts
npm run verify:csv     -- --url https://jeisey.github.io/jeisey-tiers --data live-artifacts
```

`build-current`, `measure-market-cohorts` and `build-arbitrage` need retained bytes and, for
the first, live nflverse access. Everything else in the list is offline.

## Phase-11 commands

The rest-of-season model is an **offline** subsystem in Phase 11: nothing below runs in the
daily refresh, and no artifact it produces is published. Phase 12 is what exposes it.

```bash
# Build the rest-of-season snapshot dataset. Performs network I/O, and needs the Phase-2
# historical dataset for its preseason feature block.
uv run ffdraft build-historical --last-season 2025
uv run ffdraft build-ros-dataset --last-season 2025

# The frozen development comparison: four declared baselines, one candidate, five
# chronological folds. 2025 is sealed and the command cannot reach it.
uv run ffdraft evaluate-ros

# The value study: the replacement decision, Monte Carlo convergence and tier stability.
uv run ffdraft evaluate-ros-value

# Offline per-player attribution, by model component. Diagnostics only; nothing is published.
uv run ffdraft ros-attribution --season 2024 --through-week 8 --position WR

# The sealed evaluation. Run once, after the architecture and the promotion rule are frozen.
uv run ffdraft evaluate-ros \
  --final-eval \
  --confirm-final-eval RELEASE-ROS-FINAL-HOLDOUT-2025 \
  --final-eval-reason "the frozen rest-of-season architecture is being evaluated once"

# The published in-season feature dictionary, regenerated from the code.
uv run ffdraft feature-dictionary --ros
```

### The weekly availability rule

`ros_cutoff_v1` says a week-N snapshot may read weeks `1..N`. That is an **availability**
statement, not a calendar one: a production week-N snapshot may only be built once the upstream
weekly release covering week N exists. Building on Monday morning against a Sunday-night release
that has not landed yet would produce a snapshot whose "through week N" is missing most of week
N — a silently different quantity from every historical row the model was trained on.

nflverse's own publication cadence is the constraint (`docs/DATA_SOURCES.md`). **Phase 12
implements the check** — see section 16 below.

---

## 16. In-season operations (Phase 12)

### 16.1 The season decides the product, and the schedule decides the season

`season_state_v1` (`ffdraft.season.state`) is a pure function of the published NFL schedule
and a timestamp. There is no date anywhere in the code, because a constant would be correct
for exactly one season and silently wrong afterwards.

| state | when | product mode |
|---|---|---|
| `preseason_draft` | before the season's first regular-season kickoff | Draft |
| `regular_season` | from that kickoff | In-Season |
| `fantasy_postseason` | the horizon's last three scored weeks | In-Season |
| `season_complete` | every scored week played; no remaining horizon | In-Season |

Two properties are worth knowing when reading a run:

- **The mode flips at kickoff, not at the first completed week.** For the several days in
  week 1 when the draft is over and no game has finished, the mode is In-Season and
  `completed_week` is 0 — which is the correct shape, and why the in-season board legitimately
  does not exist yet.
- **A week is played six hours after its last scheduled kickoff.** Derived from kickoff times
  rather than from a schedule row's `result`, because a result lands whenever nflverse
  publishes it and a state machine reading one would change its mind about the past.

```bash
# The rule, applied. Network I/O: it reads the published schedule.
uv run ffdraft season-state
uv run ffdraft season-state --as-of 2026-11-03T12:00:00Z --json
```

### 16.1.1 The mode is not a promise that a board exists (ADR-079)

`product_mode` answers *which product the site is*. **`latest_snapshot_week`** answers
*whether a rest-of-season board can exist at all*, and they disagree in two windows every
season contains:

| window | mode | `latest_snapshot_week` | what runs |
|---|---|---|---|
| before the first kickoff | Draft | `null` | draft build only |
| kickoff → first completed week | In-Season | `null` | draft build only |
| a completed week, published | In-Season | the week | draft build **and** ROS build |
| after the last scored week | In-Season | `null` | draft build only |

**The refresh gates the ROS build on `snapshot_week`, not on `mode`.** Gating on the mode ran
`build-ros` in both empty windows, where it failed deterministically — and because the deploy
job is downstream of the build job, a failure there stopped the **draft** board refreshing
too. The site would have frozen for the first week of every season with something that looked
like an outage.

Four states, and the deliberate outcome of each:

| # | state | `mode` | `snapshot_week` | ROS build | job |
|---|---|---|---|---|---|
| A | one minute before the first kickoff | `draft` | — | skipped | green |
| B | after kickoff, `completed_week=0` | `in_season` | — | skipped | green |
| C | week 1 played, upstream silent | `in_season` | `1` | runs, publishes nothing | green |
| D | week 1 available | `in_season` | `1` | runs, publishes | green |

State C is the one the schedule cannot decide: only a read of the weekly statistics can tell
whether the week landed. The build runs, the freshness gate returns `ros.awaiting_first_week`
as a **warning**, and nothing is written. Two or more weeks played with nothing available is
`ros.no_complete_week` and stays **critical** — that is not a publication cadence.

`tests/unit/test_ros_lifecycle.py` walks all four, plus the two at the far end.

### 16.1.2 The end of the season

At `season_complete` the deepest available week is the last **scored** week, and `ros_cutoff_v1`
refuses it — correctly, since no remaining horizon exists to estimate. That refusal used to
arrive as an uncaught `ValueError` from the `RosCutoff` constructor, which would have crashed
every refresh from January onwards.

The cutoff is now bounded by the remaining horizon before the constructor sees it, and the
refusal is `ros.season_complete`, a **warning**. The scheduled refresh is green and
intentionally does nothing in-season; the last published board is the final one. A
structurally zero "week 17" board published to keep a tab populated would be a fiction and is
not produced.

An explicitly requested week is exempt from both lifecycle refusals — every historical season
is `season_complete`, so `--through-week 8 --season 2024` has to keep working, and it does.

### 16.2 "Played" and "available" are different questions

The clock says the games are over. `ros_source_freshness_v1`
(`ffdraft.ros.freshness`) says whether the rows arrived, by comparing the clubs the schedule
says played a week against the clubs present in that week's weekly player statistics.

That comparison is a **set** comparison, not a count. Both sides go through
`normalize_team_code`, so a relocated franchise's older abbreviation is the same club rather
than a missing one; the diagnostic names the missing and unexpected clubs rather than
reporting how many. A week that lost one club and gained a stray row for another has the right
total and the wrong membership, and every cumulative feature over it would be quietly short by
one club's games.

A week is available only when **both** are true, and the build takes the deeper-of-nothing
answer:

- the deepest buildable cutoff is the last week with **no gap behind it** — if week 5 is
  complete and week 4 is not, the answer is 3, because a rest-of-season feature is a
  cumulative quantity and a missing interior week is a silently smaller total, not a gap;
- a requested week deeper than the sources support is **refused**, not built, because a board
  from six weeks of data labelled week 9 is wrong in a way nothing downstream can detect;
- games over but data incomplete is a **warning**: building at the previous cutoff is correct,
  merely shallower. Nothing published is wrong.

### 16.3 The in-season refresh

Two schedule slots, one job graph:

```text
07:17 America/New_York, daily     the ordinary refresh
12:40 America/New_York, Tuesdays  the post-week refresh
```

The Tuesday slot exists because Monday night football finishes late and the completed week
lands afterwards; it gives the week a second chance the same day. It is deliberately the
**same** workflow — a separate post-week pipeline would be a second description of the same
build, and the two would drift. A run that finds the week still incomplete rebuilds at the
previous cutoff and says so, which is a no-op rather than a wrong board.

The in-season half of the job graph:

```text
capture ──▶ build ──▶ deploy
   │          │
   │          ├─ build-current      the draft board (always)
   │          ├─ build-arbitrage    the draft market comparison (always; at the anchor, ADR-094)
   │          ├─ build-ros          the in-season bundle (a snapshot week exists), including
   │          │                       the weekly start/sit layer (ADR-096, section 16.7)
   │          └─ build-scorecard    how the models are doing (in_season, ADR-118, section 16.16)
   │
   ├─ capture-status     the full Sleeper player map, at most once a day
   └─ capture-behavior   the two trending endpoints (in_season only)
```

`build-ros` **never trains**. It loads the committed `models/production/intrinsic-ros-v1`
artifact, checks its feature-set and feature-schema hashes against the build's, and refuses a
contract it was not fitted against. Retraining is a separate, gated act (ADR-078):

```bash
# The production fit. Run after a promotion, or when a completed season extends the window.
uv run ffdraft train-ros-production   --allow-sealed   --confirm-final-eval RELEASE-ROS-FINAL-HOLDOUT-2025   --final-eval-reason "why the sealed season is inside the window"

# The in-season build. Offline apart from the nflverse releases it reads (weekly stats,
# schedule, rosters and, for the weekly layer, the week's injury report).
uv run ffdraft build-ros --store market-data --preseason-board web/public/data/tiers.json
```

The same holds for the weekly start/sit layer: `build-ros` loads the committed
`models/production/weekly-startsit-v1` artifact (every booster's digest and the specification
hash are checked at load) and never fits it. `tests/unit/test_workflows.py` fails if
`daily-refresh.yml` ever runs `build-weekly-dataset`, `evaluate-weekly` or
`train-weekly-production`, or if any workflow carries the weekly promotion token.

### 16.4 Sleeper cadence

Unchanged from ADR-038's discipline, extended to the behaviour feed:

- the full `/players/nfl` map is fetched **at most once per day**, by `capture-status`, and the
  normalized rows are retained; nothing else re-fetches it;
- the two trending endpoints are two requests per refresh, against a documented ceiling of
  1000 calls per minute;
- every behaviour snapshot records the **requested** lookback window and limit, because
  Sleeper publishes neither a window nor an observation time of its own;
- both feeds are captured under one snapshot key. A capture missing one of them is refused
  rather than retained: a drop count is only interpretable against the add count from the same
  moment.

### 16.5 What degrades, and what fails closed

| failure | effect |
|---|---|
| MFL ADP capture fails in In-Season mode | warning and failed step outcome in the capture summary; status/behaviour persistence and builds continue using retained draft-anchor prices (ADR-094, ADR-095); a corrupt store or missing draft-anchor evidence still blocks publication |
| MFL ADP capture fails in Draft mode | capture job fails; build and deploy are skipped |
| behaviour capture fails or is > 48h old | Opportunity Board's behaviour columns are empty and say why; **every intrinsic value is unchanged** |
| the opportunity artifact is absent | the ROS tab is unaffected; the Opportunity tab says the build published none |
| the preseason board is absent | the "change in intrinsic view" column is omitted; no rest-of-season value changes |
| the weekly model is absent, fails to load (digest or specification mismatch), or raises while serving | warning (`ros.weekly_model_absent` / `ros.weekly_projections_failed`); `weekly_projections.json` is withheld, the Start/Sit tab says none was published, **every board is unchanged**; the summary shows `Start/Sit projections 0` |
| no game in the week after the cutoff (the season's last scored week is complete) | warning `ros.weekly_projections_empty`; same effect |
| the league injury report cannot be read | warning `ros.injury_report_unavailable`; projections publish without designations (the model never reads the report) |
| a game's sportsbook lines are not posted yet | its players publish as `lines_pending`: the game and opponent, null lines (never a pick'em) and **no distribution**. Every training row had a line, so the model reads a missing line as a zero-point total; projecting it would be about 0.7 points low for a typical receiver and silently wrong. The summary's gate line counts them |
| a retractable roof is not announced yet | the projection is published; the model's roof input takes the home stadium's recorded state from its latest earlier home game this season (the published `roof` stays null) |
| a weekly record would fail the artifact validator | warning `ros.weekly_projections_invalid`; `build-ros` runs the validator's own weekly rules before staging and withholds only `weekly_projections.json`, so a weekly defect can never reach `validate-artifacts` and block the deploy of every board |
| a scheduled team-week through the cutoff is missing from the weekly stats or the snap counts (snap counts can lag the stats by a day) | warning `season_actuals.incomplete_sources` naming the clubs; `season_actuals.json` is withheld and `ros_build_metadata.season_actuals.status` is `withheld`; every surface prints season actuals as unavailable rather than ranks over fewer players, and **every board is unchanged** (ADR-105) |
| the season-actuals builder raises | warning `ros.season_actuals_failed`; same effect |
| season actuals are withheld or failed, or there is no completed week | warning `recent_form.withheld`; `recent_form.json` is not published, `ros_build_metadata.recent_form.status` is `withheld` (or the block is null); the Opportunity Board shows season columns only, disables the recent-weeks and breakout controls with the reason, and names a shared link's breakout filter rather than applying it (ADR-113) |
| the recent-form builder raises | warning `ros.recent_form_failed`; same effect; every board, value and season actual is unchanged |
| season actuals or usage records are withheld | warning `insights.withheld`; `insights.json` is not published and `ros_build_metadata.insights.status` is `withheld` with the reason; the Insights tab says so; **every board, value and signal is unchanged** (ADR-116) |
| ESPN readings, weekly projections, recent form, the official injury report or complete play-by-play are unavailable | only the dependent Insights family or fact degrades: `weekly_upside` (ESPN or projections) and `streak_watch` (recent form) are `unavailable` with the reason, openings are observed-only without the report, red-zone counts are withheld without complete play-by-play; every other story publishes and the metadata's `sources` and `families` blocks say which |
| one Insights family's detector raises | warning `insights.family_failed`; that family is `unavailable` with the error, every other family publishes |
| the Insights builder raises | warning `ros.insights_failed`; `insights.json` is withheld; every board is unchanged |
| a game-day refresh (no new completed week) | Insights is rebuilt from the same completed weeks with the refreshed designations, game states and ESPN readings: a this-week story whose player is now ruled out or whose game kicked off is withdrawn, never re-dated; the edition (`{season}w{through_week}`) is unchanged |
| no week has finished, or the Scorecard build raises | warning `scorecard.no_finished_week` / `scorecard.failed`; no `scorecard.json` (an earlier one is removed), the tab says there are no grades yet, the run summary's *Scorecard* line says `not published`, and every board is unchanged (ADR-118) |
| the newest rest-of-season board cannot be rebuilt as published (under 95% of graded pairs in the same order) | warning `scorecard.rebuilt_board_differs`; the rest-of-season model is left off the Scorecard and the other two are graded |
| a game kicks off before the next build | its projections stay published as `kicked_off`; the page locks them out of a new decision |
| week N's upstream data is incomplete | the board is built at the last complete week, with a warning naming the blocking week |
| no complete week at all | **critical**; nothing in-season is published |
| any critical in-season check | **nothing in the in-season bundle is written** — it is staged to a sibling directory and moved into place only once every artifact *and* the metadata validate |
| the whole build job fails | no Pages deployment; the previously deployed site stays exactly as it is |

The all-or-nothing publish is the part worth stating twice. Writing artifacts straight into the
output directory would satisfy "no partial board" for the artifacts — the serializer validates
before it writes — and would miss it for the metadata, which would otherwise be written *after*
a failed artifact and describe a bundle that is not there.

### 16.6 Independent validation

The two bundles carry different build ids and are validated separately, because they are
produced by different models at different cutoffs on different cadences:

```bash
# Validates whichever bundles are present. A draft-only directory, an in-season-only
# directory, and a directory holding both are all legitimate shapes.
uv run ffdraft validate-artifacts web/public/data
```

The in-season checks that only exist here:

- `ros.long_absence_definition` — the flag is set on exactly the rows ADR-076 defines, and
  `weeks_since_last_game` is published beside it;
- `ros_build_metadata.injury_claim` — the artifact states that no injury or practice-report
  information is used;
- `ros_build_metadata.long_absence_count` — the disclosed count matches the published rows;
- `ros_build_metadata.cutoff_mismatch` — every row shares the bundle's declared cutoff week;
- `cross_artifact.intrinsic_firewall` — every intrinsic column on the Opportunity Board is
  identical to the rest-of-season board's. This is the market-firewall audit in its in-season
  form: behaviour changed visibility and nothing else, verified over the published bytes.

The signal layer's checks (ADR-091), both artifacts optional in the in-season bundle:

- `player_usage.*` — weeks contiguous from 1 to the cutoff (`weeks_not_contiguous`), a bye or
  a missed game never carries a value (`absence_published_as_a_value`), appearances agree with
  the weeks (`appearances_disagree`), every change equals the difference of its published
  halves (`change_is_not_the_difference`), weekly points sum to the published total
  (`points_do_not_sum`), and no reading publishes below its declared minimum
  (`reading_below_minimum`);
- `team_matchups.*` — implied points agree with the spread and total
  (`implied_points_disagree`), no line without a source and retrieval time
  (`line_without_provenance`), the two teams' records mirror each other (`sides_disagree`),
  and no team plays itself;
- `cross_artifact.usage_*` — every usage player is on the Opportunity Board and points to date
  agree with the rest-of-season row (tolerance 0.05), both blocking; `usage_matchup_coverage`
  is informational and names any usage team with no published next game (a team with no game
  left in the horizon legitimately has none).

**If the signal layer fails in a refresh**, the build still publishes: the failure is caught
and recorded as a warning (`ros.player_usage_failed` or `ros.team_matchups_failed`, with the
exception text) and the two artifacts are simply absent, which the site renders as "This build
published no week-by-week role series" / "no schedule context". A missing *context* column
upstream (`passing_epa`, `spread_line`, …) is `source_schema.missing_context_columns`, a
warning that nulls the fields it feeds. Neither is a reason to hold a deploy; both are a reason
to read the source schema the next morning.

The weekly layer's and ADR-097's checks:

- `weekly.quantiles_monotonic`, `weekly.driver_account_closes` (the ten parts sum to the
  median within 0.011) and `weekly.record_shape` (the target week is the week after the
  cutoff; a bye carries no game, distribution, drivers or opponent; a `lines_pending` record
  carries the game and opponent only, and a game with a missing line; a projected record
  carries all four) — all blocking;
- `cross_artifact.weekly_projection_unpublished` — every projected player is on the
  Opportunity Board, at the board's cutoff. Blocking;
- `artifact.placeholder_display_name` — no published row, in any artifact, carries `None`,
  `null`, `NaN` or an empty string where a name belongs. Blocking; `artifact.id_as_display_name`
  (the build's declared last resort) is a warning;
- `opportunity.surfaced_row_outranks_the_board` — a surfaced Opportunity row sits below the
  published depth on fair rank, on position rank and on median VORP. Blocking: this is the
  check that would have caught every surfaced player being published as his position's number
  one with 0.0 VORP.

### 16.7 The weekly start/sit model (ADR-096)

`weekly-startsit-v1` is served by every in-season refresh and fitted by none. Its lifecycle
runs locally and offline against nflverse history, in this order, and each step refuses to run
out of order:

```bash
# Prerequisites: the historical and rest-of-season datasets (section "Phase-11 commands").
uv run ffdraft build-historical --last-season 2025
uv run ffdraft build-ros-dataset --last-season 2025

# 1. One labelled row per player, week and preset: the ROS snapshot at the cutoff joined to
#    the next game's environment and the opponent's point-in-time allowed rate. Writes
#    data/weekly/ (git-ignored), including the injury and appearance tables the published
#    base rates are measured from. Byte-reproducible (integer-hundredth sums).
uv run ffdraft build-weekly-dataset --last-season 2025

# 2. Rolling-origin development evaluation, 2020-2024, against the frozen rule
#    weekly_promotion_v1 (src/ffdraft/weekly/frozen.py). Writes
#    docs/experiments/weekly-startsit/experiment.{json,md}. Cannot read 2025.
uv run ffdraft evaluate-weekly

# 3. The sealed 2025 holdout. Needs its own token and a written reason, and the reason is
#    recorded in the report. It has been consumed; re-running it is a documented event, not
#    a routine step.
uv run ffdraft evaluate-weekly --final-eval \
  --confirm-final-eval RELEASE-WEEKLY-FINAL-HOLDOUT-2025 --final-eval-reason "why"

# 4. The production fit, 2017-2025. Refuses unless both committed reports say PASS.
#    Deterministic: two runs give byte-identical boosters.
uv run ffdraft train-weekly-production --confirm-final-eval RELEASE-WEEKLY-FINAL-HOLDOUT-2025
```

**Refit cadence.** Once a season, after the last scored week is complete, to extend the window
by a season; never in season. A refit changes the artifact's `training_seasons` and its
measurements (margin uncertainty, correlations, startable thresholds, designation base rates),
and it is committed like any production model. A change to anything in `frozen.py` is a new
model version with a new rule and a new sealed season, not a refit.

**What the refresh reads for it.** Everything `build-ros` already loads (the season's weekly
rows, the schedule with its posted lines, the current roster) plus nflverse's injury report
for the target week, through the same day-keyed `NFLREADPY_CACHE_DIR` as every other nflverse
read (section 4). The report is printed beside a projection and read by no model. A cache hit
is the same UTC day's release, so the designation shown is at most a day old, and the
metadata records when it was retrieved.

**Triage.** A `Start/Sit projections 0` row in the refresh summary means the layer was
withheld; `build-ros.log` in the build record names the warning. None of the causes in section
16.5 is a reason to hold a deploy, because no board depends on the layer. A digest or
specification mismatch at load is the one that needs a person: someone changed the committed
artifact or `frozen.py` without refitting, and the fix is to restore the committed files or to
run step 4.

### 16.8 The game-day context layer and the weekly v2 shadow (ADR-099)

**What every in-season refresh adds.** The capture job retains two more sources in the private
store under `gameday/`. Both are context, and both feed the shadow model. Neither is a gate:
each step is `continue-on-error`, and a failure shows up in the summary as `Forecast capture`
or `Injury-report capture`.

- `ffdraft capture-forecasts` fetches the kickoff-hour forecast for every game in the next
  eight days, once per venue: NWS for U.S. venues, Open-Meteo for the rest. Fixed domes are
  skipped.
- `ffdraft capture-injury-report` retains the season's nflverse report with per-week and
  per-row content digests.
- `ffdraft capture-schedule-lines` (ADR-117) retains the total and spread nflverse's schedule
  posts for every REG game kicking off within 15 days, blanks included, from a fresh download
  that bypasses the build's day cache. Summary row: `Schedule-lines capture`.

`validate-market-history` re-hashes the `gameday/` prefix along with `market/`, `status/` and
`behavior/`, before anything is pushed.

**When a week has no lines (ADR-117).** `build-ros` applies `pregame_line_reuse_v1` to the target
week: a game the schedule left without a total or spread takes its newest retained pregame
observation (at most 48 h old). The summary's **Start/Sit lines** table shows how many games came
from the schedule, from a retained capture, or had none; `ros.weekly_lines_retained` and
`ros.weekly_lines_unavailable` are the build-log warnings. Unlined games publish their players as
`lines_pending`, and Start/Sit and Win My Matchup say the source has no line rather than asking the
reader to decide anything. To recover: check the upstream file
(`https://github.com/nflverse/nfldata/commits/master/data/games.csv` — an automated update can
blank and then restore lines), then re-run `daily-refresh` (`workflow_dispatch`) once it has lines
again. A news-reactive run uses an hourly cache key; any run's capture step reads fresh, so a re-run
recovers even when the day's cached schedule is the blank one. Nothing here may be fixed by hand:
no line is ever typed in, imputed or carried from another week.

**What the build adds.** `build-ros` publishes `weekly_context.json`: the venue, the roof,
the forecast with its status, the lagged starters listed on either team's report, and the
typical-week reference. Every projection also carries its `explanation`. `ros.weekly_context_failed`
withholds only the context; `ros.weekly_projections_invalid` withholds only the weekly layer.

When `models/shadow/weekly-startsit-v2` exists, the build also writes the private shadow
record (`--shadow-out`): v1's and v2's quantiles side by side, with every v2 input. The
`retain-shadow` job appends it to `gameday/weekly_shadow` and pushes. That job holds the store
token; the build does not, so the build hands the file over as a one-day workflow artifact.
The artifact carries model outputs and inputs derived from public sources only, and the public
build record never contains it. The prospective holdout scores only records retained before
kickoff (docs/MODELING.md §35.6). A refresh that is late, or has failed, for a game simply
leaves that game out of the holdout; nothing is backfilled.

**The news-reactive cadence.** Three extra schedule slots (America/New_York):

| slot | why |
|---|---|
| Thursday 17:47 | after Thursday's practice report; before Thursday night's kickoff |
| Friday 17:47 | after Friday's report, which carries the final game statuses for Sunday |
| Sunday 10:23 | the freshest forecast before the 1 pm kickoffs |

These runs are `refresh_kind=news`. They capture only forecasts, the schedule's lines (ADR-117)
and the injury report. MFL's
player database is asked for at most once a day (ADR-017), and Sleeper's status map and
trending feeds once a day, so the news runs skip all of those. The build rebuilds from the
retained store and the committed models: inference only, never a fit. Its nflverse cache key
is the UTC hour rather than the day, so it reads the afternoon's report, not the morning's.
Game-day inactives, published about 90 minutes before kickoff, arrive after every slot and are
not inputs.

**Commands that are not part of the refresh.** All offline except the last.

```bash
# The v2 development dataset: v1's rows plus the three candidate families. Needs the weekly
# dataset (16.7 step 1); downloads play-by-play for the game-book weather text.
uv run ffdraft build-weekly-v2-dataset --last-season 2025

# The frozen development comparison (frozen_v2.py): each family's value over v1, the
# selection, and the 2025 re-examination. Writes docs/experiments/weekly-startsit-v2/.
uv run ffdraft evaluate-weekly-v2

# Fit the selected v2 on 2017-2025 for shadow serving. Refuses unless development selected
# a family. Writes models/shadow/weekly-startsit-v2 (never production).
uv run ffdraft train-weekly-v2-shadow

# The prospective holdout's progress: counts, complete weeks and the look that is due. Shows
# no accuracy and takes no look. The looks are taken by weekly-v2-prospective.yml (16.9).
uv run ffdraft evaluate-weekly-v2-prospective --store market-data --season 2026

# Copy the recorded looks' verdicts into docs/experiments/weekly-startsit-v2/ for the model
# card (after a promote or a closed evaluation). Takes nothing.
uv run ffdraft evaluate-weekly-v2-prospective --store market-data --season 2026 --export

# Point-in-time evidence: compare the retained injury-report captures row by row.
uv run ffdraft injury-pit-report --store market-data --season 2026

# The runner probe for venues, forecasts and the archive (network; normally dispatched).
gh workflow run source-probe-weather.yml -f phases=all
```

**Triage.**

| symptom | meaning | action |
|---|---|---|
| `Forecast capture: failure` | a provider failed | weather reads `unavailable` until the next refresh; nothing else changes |
| `Shadow record retained: no` with status `shadow` | the retaining job failed | the games of that refresh are missing from the holdout |
| Status `failed` | the shadow could not be built | `build-ros.log` names `ros.weekly_shadow_failed`; nothing public moved |

**Venue registry upkeep.** A stadium name the registry does not know resolves to no venue,
which means no weather and no roof type, and the validator lists it. To fix it, add the name as
an alias, with provenance, in `config/venues.yaml`. A new building gets a new entry split by
season. Dispatch the venue-resolution probe (`gh workflow run source-probe-weather.yml -f
phases=resolve`) for the evidence; a venue whose roof the articles do not settle gets its own
pages in `ROOF_DOCUMENTS` and the `roofs` phase, which a push to the probe script runs. Never
type coordinates or roof types from memory. A registry `open` or `dome` overrides the
schedule's roof label (DATA_SOURCES 20.1), so a wrong registry roof is a wrong model input:
`weekly_context.roof_agreement` and `tests/unit/test_weekly_context.py` (history must agree)
are the guards.

### 16.9 The prospective looks of weekly-startsit-v2 (`weekly-v2-prospective.yml`)

Nothing to run by hand. Every Wednesday at 10:17 New York the job:

1. checks out the private store and counts what production retained before each kickoff:
   complete weeks (`outcomes_complete_v1`), scored rows and decision-pool pairs against the
   minimum (8 / 6,000 / 40,000);
2. takes the look that is due, if any (`prospective_looks_v1`, MODELING 35.6): the first when
   the minimum is first met, the final once the season's last week is complete unless the
   first was decisive;
3. records the look in the store (`gameday/weekly_v2_look`, the rows it judged and the
   verdict), validates the store and pushes it;
4. only then writes the run summary and opens an issue titled
   "weekly-startsit-v2: <look> prospective look, <outcome>". That issue is the notification.

Every run's summary shows the progress table even when no look is due. Once the evaluation is
over (a final look, or a decisive first), runs return at once without downloading anything.

| summary or issue says | meaning | action |
|---|---|---|
| progress only, "No look was due" | still collecting | none |
| first look, **insufficient evidence** | not decided; not a rejection | none; the final look follows after week 17, the last fantasy week |
| **promote** | v2 beat v1 under the frozen rule | a reviewed change: `--export` the verdicts, regenerate the v2 card, serve v2 with v1 as challenger |
| **reject** | v2 is worse than v1 | retire the v2 shadow; v1 stays |
| final look, **insufficient evidence** | the season ended undecided | v1 stays; the evaluation is closed |
| job red at "Validate and push" | the look was judged but not recorded | nobody has seen the verdict; re-run the workflow (it takes the look again and records it) |
| job red at "Count, and take…" | outcomes or the store could not be read | re-run after nflverse recovers; nothing was recorded |

The token `PROSPECTIVE-WEEKLY-V2-2026` lives only in this workflow (`tests/unit/test_workflows.py`).
A look already in the ledger refuses to be taken again, by the job or by hand.

### 16.10 Availability: reviewing a season-ending report (ADR-101)

The decision tabs read player status through one policy (`web/src/data/availability.ts`).
Nothing in it needs a workflow change: status is captured once a day by `capture-status`, the
official report at every refresh including the news-reactive slots, and both reach the page
through the `player_status` artifact (`player_availability/all` in the served layout) and the
weekly records.

Neither feed can say "out for the season". When reliable reporting says a player's season is
over:

1. Confirm it in at least one primary or major outlet (the team, the league's news service, a
   national reporter) and that a feed shows a reserve list (`RES`, or Sleeper `IR`/`PUP`/…).
2. Add an entry to `config/availability-overrides.yaml`: canonical `player_id` (from
   `player_status.json`, never matched by name), `season`, `horizon: season`, a neutral
   summary that states only what the sources state, https `sources` with publishers,
   `reviewed_by`, `reviewed_at`, and `expires_at` no later than the end of that season's
   fantasy weeks.
3. `uv run pytest tests/unit/test_availability_overrides.py` (the loader is strict) and commit.
   The next refresh carries it.

An entry fails safe: it is ignored once both feeds list the player active (the page says the
sources disagree — remove the entry), and ignored after `expires_at`. Remove expired entries
at season end. A missing, stale (> 48 h at build time) or refused status reading is shown as
uncertain, never as healthy; a Sleeper outage therefore turns marks to "?" rather than
clearing them.

### 16.11 Unsigned players and drive breadth (ADR-102, ADR-103)

No workflow changed. `build-ros` now also reads the day's `capture-status` snapshot from the
store (for the employment reading) and the season's play-by-play through the cached nflverse
loader (for drive breadth); both are inputs it already had access to.

- `employment.sleeper_not_current` (build warning): the status capture is older than 48 h at
  build time, so no player can be called unsigned or signed on Sleeper evidence; every
  off-roster player reads `unknown` and nobody is shown as FA. Fix the `capture-status` run;
  the next refresh recovers on its own.
- `ros.drive_breadth_failed` (build warning): play-by-play could not be read or parsed. The
  breadth row is omitted from every card for that build and nothing else changes — it is
  descriptive and feeds no model, verdict or ranking. Re-run after nflverse recovers.
- A player the page lists as FA is never corrected by hand. If a signing is real but missing,
  check that Sleeper reports the club (`player_status.json`: `employment_source`); the
  official roster file catches up on its own and the same canonical player is updated.

### 16.12 The Skill Tree (ADR-107)

No workflow changed. `build-ros` builds the tree after every board, from the frames it already
loaded — play-by-play is now loaded **once** and shared with drive breadth — plus the three Next
Gen Stats files and the raw combine file through the cached nflverse loader. It publishes
`player_skill_tree.json`, `skill_tree_definitions.json` and `ros_build_metadata.skill_tree`;
`package-site-data` serves them as `skill_tree/<bucket>` and `skill_tree_definitions/<position>`.

- `ros.skill_tree_failed` (build warning): the builder raised. Both artifacts are withheld, the
  metadata block says `failed`, the card has no Skill tree section, and every board, value and
  rank is unchanged. Re-run after the cause is fixed; nothing else depends on it.
- A source that fails or is incomplete does not fail the build. Its readings publish as
  `unavailable` with the reason in `ros_build_metadata.skill_tree.sources` (and on the card):
  a scheduled team-week missing from the weekly stats or snap counts, a completed game missing
  from play-by-play, a Next Gen Stats file that does not end exactly at the cutoff, or an
  unreadable combine file. The next refresh recovers on its own.
- `validate-artifacts` fails the deploy on any `player_skill_tree.*`,
  `skill_tree_definitions.inconsistent` or `ros_build_metadata.skill_tree_*` check (they are
  internal-consistency checks: a failure is a code defect, not a data outage).
- Never edit a reading by hand. `docs/experiments/skill-tree-2026-10-14/eda.py --check-artifact`
  recomputes every published reading from the raw loaders independently of the builder and
  names any difference.

### 16.13 Win My Matchup (ADR-110)

No workflow and no published file changed. WMM reads files the build already publishes:
* the week's `weekly_projections`, with `ros_build_metadata.weekly.correlation`'s latent
  same-game correlations and the distribution rule;
* availability;
* for YOLO, the Opportunity Board's role reading and the behaviour snapshot's net adds.

What a refresh can change for a reader:

- **A new target week** starts a fresh, empty matchup. The page offers to reuse last week's
  opponent and never shows last week's result.
- **A missing or renamed correlation pair** is simulated as independent and named on the page
  (*Unmeasured pairs*). A same-game block whose measured correlations do not form a valid
  matrix is simulated independently and named (*Independent games*). Neither fails anything. If
  either becomes common, look at `weekly.correlation` in the build's metadata.
- **A behaviour snapshot older than 48 hours** turns YOLO into a stated "stale" notice instead
  of a list. Fewer than five positive-net-add players at a position gives that position no bar.
- **Diagnostics, not CI gates.** Re-run them when the engine, the view or the YOLO rule changes:
  - `node web/tests/e2e/measure-wmm.mjs --dist web/dist-size-model --base-path /jeisey-tiers/`
    measures interaction cost (§17.3). `--profile dir` adds Chrome traces.
  - `node web/tests/e2e/capture-wmm.mjs <dir>` captures the visual QA set, with the fixture
    server running.
  - `MATCHUP_CONVERGENCE=…/weekly_projections.json MATCHUP_METADATA=…/ros_build_metadata.json
    MATCHUP_REPORT=… npx vitest run tests/matchup-convergence.test.ts` re-measures the draw
    count against ADR-110's rule, offline, in about five minutes.

### 16.14 ESPN roster and start percentages (ADR-112)

**Capture.** `daily-refresh`'s capture job runs `ffdraft capture-espn-ownership --store
market-data` with `continue-on-error`:

* only when `mode == in_season`;
* never on a news slot;
* never with `skip_capture`.

It makes two requests (the ownership universe, about 463 kB, and ESPN's 201-byte season object)
and appends one validated snapshot under `ownership/espn_fantasy_ownership/{season}/`. The log
(`espn.log`, in the run summary) prints the requests, rows against ESPN's own count, bytes,
duration, attempts, core-row coverage, ESPN's reported period and peak RSS.

**Once a day.** A valid capture already retained for today's America/New_York date is reused
and ESPN is not called (`reused : <key>`), so the Tuesday second slot, a re-run and a redeploy
cost nothing. `--force` captures anyway. Do not use it to retry within a day unless the retained
capture is known bad.

**Failure handling.**

| what happened | what the store and the site do |
|---|---|
| ESPN down, timeout, 5xx | 3 attempts (2 s, 4 s), then the step fails; nothing written; yesterday's capture stays newest |
| filter ignored / list truncated (rows ≠ `X-Fantasy-Filter-Player-Count`, or rows ≥ 2000) | refused as incomplete; nothing written |
| fewer than 500 core rows, an out-of-range value, duplicate ids | refused by `capture_problems`; nothing written |
| a 4xx other than 429 | not retried; the step fails; investigate the route (ESPN may have changed it) |
| newest capture older than 36 h at build time | every reading `stale`; values kept and labelled; the ESPN filter disabled with a sentence |
| no capture in 28 days, or a store/registry the build cannot read | `espn_ownership.status = unavailable` or `failed`; neither artifact written; every surface says unavailable |

No ESPN failure fails a build, holds a deploy or moves a board value. `validate-market-history`
re-hashes the `ownership/` prefix with the others and fails the capture job on a corrupt
snapshot before anything is pushed. A corrupt snapshot inside the window is skipped by the
build (`ros.espn_ownership_capture_skipped`) rather than fatal.

**Replay and offline.** `build-ros --store <dir>` reads the retained window offline. The
fixture build carries synthetic captures with every state (`_espn_ownership_layer`). Live
probes stay opt-in: `uv run python scripts/probe_espn_ownership.py --season <y> --out <dir>`
re-verifies the route, the count header, the period insensitivity and identity coverage in
eight paced requests.

**When to look.**

* `espn.log` says `incomplete`, or HTTP 400/404: the route or filter changed. Run the probe
  before touching the adapter.
* Matched coverage (`espn_rows_matched`) falls well below the probe's 885 of 962: the crosswalk
  or ESPN's ids changed.
* `started_above_rostered` warnings: ESPN's start-share definition may have changed. Re-read
  ADR-112 before publishing anything derived from it.

### 16.15 Sleeper add/drop coverage (ADR-114)

`capture-behavior` requests both trending feeds (24 h, limit 100) separately. The log prints each
feed's status, rows and floor. **One feed failing** is retained with that side marked
`unavailable` (stderr says "partial capture"); the board publishes the other side's counts and no
nets. **Both failing** retains nothing and exits 1 (the step is `continue-on-error`). The manifest
(1.1) records each feed's status, retrieval time, rows, floor and truncation; 1.0 manifests read as
two retrieved feeds. `ros_build_metadata.behavior.coverage` counts the published players per side
state — expect most to be `not_in_feed`; a sudden rise of `no_sleeper_id` means the crosswalk
broke. Every capture so far is truncated at 100 rows: that is the source's ceiling, not a fault.
Re-run `scripts/probe_sleeper_trending_coverage.py` before changing the request.

### 16.16 The Scorecard (ADR-118)

Nothing to run by hand: every in-season `daily-refresh` regrades all three models over the finished
weeks. The numbers move when a week finishes, and after nflverse corrects a box score.

```bash
# Locally, after build-current, build-arbitrage and build-ros. About a minute.
uv run ffdraft build-scorecard --season 2026 --store market-data --no-write   # check only
uv run ffdraft build-scorecard --season 2026 --store market-data
```

* It runs on `mode == in_season`, not on a snapshot week, so the refreshes after week 17 publish the
  season's final grades beside the draft bundle. The draft tab row then shows *Scorecard* too.
* Start/Sit starts at the first week the store retained a projection for (week 4 in 2026).
* **Do not use a grade to change a model.** It is this season's outcomes, which are held out. In
  particular never extend it to the shadow `v2`: that is a look outside section 16.9's two.

### 16.17 Draft model v2 for 2027 (ADR-119)

`intrinsic-anchor-blend-v2` is a shadow model; no workflow runs it. Its commands perform
network I/O and keep intermediates in `--work` (use `data/draft-v2/`, which is git-ignored).

```bash
# 1. The rolling folds, and the out-of-fold predictions the depth stage learns from (~15 min on 4 cores).
uv run python -m ffdraft.draft_v2 develop --work data/draft-v2 --workers 4
# 2. The artifact, models/shadow/intrinsic-anchor-blend-v2. Deterministic.
uv run python -m ffdraft.draft_v2 train --work data/draft-v2 --workers 4
# 3. The 2026 holdout. Consumed on 2026-12-23: running it again reproduces, it decides nothing.
uv run python -m ffdraft.draft_v2 holdout --work data/draft-v2
# 4. The model card, from the two reports and the artifact.
uv run python -m ffdraft.draft_v2 card
```

**Before it can serve the 2027 draft**, in order:

1. After week 17 is final, re-score the holdout over the whole season as a check (a change of
   verdict is a finding to record, not a reason to tune).
2. Refit on 2014–2026 once `scripts/retrain_gate.py` says 2026 is complete: `develop` and then
   `train`, both with `--last-season 2026` and with their own `--report` and `--output` so the
   evidence and the scored artifact are kept. The depth stage then learns from two seasons.
3. In the last days before the 2027 anchor, pin that week's `db_playerids.csv` commit and
   digest in `config/anchor-team-snapshots.yaml`. The loader refuses a commit after the anchor
   and a season with no pin.
4. Wire it into `ffdraft build-current` behind an owner decision, with the page budget and
   board checks a change of served model needs. Until then v1 serves.

## 17. Serving the site under load (ADR-098)

### 17.1 How GitHub Pages serves this site — verified 2026-09-30

Measured from a runner, because the development sandbox cannot reach `*.github.io`:
`live-smoke.yml` dispatched with `probe_only: true` runs `scripts/pages_probe.mjs headers`
(every document, asset, font and data file under three `Accept-Encoding` values, then
conditional re-requests) and `fields` (per-file raw/gzip/brotli, per-block and per-field byte
cost). `dump_data: true` also prints the served JSON (xz, base64, one checksum) into the log so a
sandbox can measure the exact public bytes. Runs 36776435211 and 36777661295.

| | observed |
|---|---|
| compression | gzip only. `Accept-Encoding: br, gzip` is answered with gzip; no file was ever brotli |
| gzip level | zlib level 5. Re-compressing eight served JSON files at level 5 reproduces each `Content-Length` to the byte (levels 4 and 6 do not) |
| what is compressed | `text/html`, JavaScript, CSS, JSON, CSV and `image/vnd.microsoft.icon`; PNG and WOFF2 are sent as they are |
| `Cache-Control` | `max-age=600` on everything, with a matching `Expires`; nothing is `immutable` |
| `ETag` / `Last-Modified` | weak `W/"<mtime hex>-<size hex>"`; the mtime is the **deploy time for every file** (the 17:51:45 UTC deploy stamped all 30 probed files) |
| conditional requests | `If-None-Match` and `If-Modified-Since` both answer 304 with an empty body |
| edge | Fastly (`via: 1.1 varnish`, `x-served-by: cache-…`, `x-cache`), `Vary: Accept-Encoding`, `access-control-allow-origin: *` |
| a 404 | an HTML page (`text/html`), gzip, no `Cache-Control` |
| 40 parallel GETs from one client | 40 × 200, no 429 |

GitHub's documented limits (the GitHub Pages limits page, confirmed 2026-09-30): a published site
is at most 1 GB; bandwidth has a **soft limit of 100 GB per month**; builds have a soft limit of
10 per hour, which does not apply to a custom Actions workflow such as `daily-refresh.yml`;
rate limits may apply and answer **429** with an HTML body. No numeric rate limit is published.

What follows from these facts, and is why ADR-098 is shaped the way it is:

* **Every deploy invalidates every cached file.** An ETag is the deploy's mtime, so a file whose
  bytes did not change still revalidates to a 200 after a deploy. Only a copy the page keeps
  itself (the Cache API, keyed by content hash) survives one.
* **Within one deploy, a repeat visit is free**: fresh for ten minutes, then 304s with no body.
* **Size budgets are gzip-5 budgets.** Brotli numbers do not apply to this host.

### 17.2 The served layout in operation

`ffdraft package-site-data <dir>` derives `manifest.json` and `serve/` from the artifacts in
`<dir>` and prints their sizes (level-5 gzip). Run it after the **last** artifact write — in the
daily refresh, after `build-ros`, whichever bundles exist. `validate-artifacts --require-serving`
then re-derives the layout, fails if a byte differs or a slice is not exactly its subset, and
fails if the manifest is missing. `build-fixture-artifacts` packages its own output.

```bash
uv run ffdraft package-site-data web/public/data
uv run python -m ffdraft.cli validate-artifacts --require-serving web/public/data
```

Failure triage:

| check | meaning | fix |
|---|---|---|
| `serving.manifest_missing` | the deploy gate found no manifest | run `package-site-data` after the builds |
| `serving.manifest_stale` / `serving.file_unlisted` | an artifact changed after packaging | re-run `package-site-data`; never edit a served file |
| `serving.file_differs` / `serving.file_missing` | a served file was edited, truncated or lost | re-run `package-site-data` |
| `serving.slice_not_subset` | the encoder produced a file that does not decode to its source | a code defect in `serving.py`; do not deploy |

A reader who sees "This part of the board could not be loaded" had a page open across a deploy:
the old manifest names files the new deploy removed. Reloading reads the new manifest.

### 17.3 Payload budgets

`npm run verify:budget -- --dist <site> --base-path <base>` measures, in Chromium against
`static-server.mjs` in Pages mode (gzip-5, mtime ETags, 304s, `max-age=0` so a return visit
revalidates at once), bytes counted at the server:

| scenario | budget |
|---|---:|
| first visit, in-season default view — everything | ≤ 450 kB |
| first visit — data | ≤ 150 kB |
| then opening Start/Sit adds | ≤ 60 kB |
| then opening Trade adds (ADR-100) | ≤ 25 kB |
| opening a player card adds | ≤ 30 kB |
| repeat visit to the same deploy — data | ≤ 1 kB |
| redeploy of unchanged data — served data files | 0 B |
| My Leagues opened from the default view adds (ADR-106) | ≤ 80 kB |
| then turning Rising Stars on adds | ≤ 130 kB |
| then running Improve adds | ≤ 12 kB |
| then a saved league on a preset not yet loaded adds | ≤ 95 kB |
| then switching among the three saved leagues again | 0 B |
| a cold first visit straight to My Leagues — everything · data | ≤ 450 kB · ≤ 150 kB |
| showing the Skill Tree on an open card (ADR-107) adds | ≤ 25 kB |
| then hiding and showing it, or reopening that player's tree | 0 B |
| then another player's tree, at another position | ≤ 10 kB |
| opening a ranked KPI's cohort comparison (ADR-117) adds | ≤ 15 kB |
| then hiding and reopening that comparison | 0 B |
| opening Win My Matchup inside a saved league (ADR-110) adds | ≤ 30 kB |
| then the first *Simulate* (the worker) adds | ≤ 7 kB |
| then simulating again | 0 B |
| then turning YOLO on adds | ≤ 125 kB |
| a cold first visit that opens Win My Matchup — everything · data | ≤ 450 kB · ≤ 150 kB |
| showing the ESPN trend on an open card (ADR-112) adds | ≤ 15 kB |
| then hiding and showing it, or reopening the card and showing it again | 0 B |
| opening the Scorecard from the default view (ADR-118) adds — its one slice is the only data | ≤ 15 kB |

and that a redeploy which renames a player is shown at once to a reader holding the old files.

* **CI** (`ci.yml`, e2e job) builds the size model (`npm run e2e:size-model`:
  `scripts/size_model.py` with `config/size-model.json`) and **fails** on any budget miss.
* **The daily refresh** runs it on the real build with `--report-only` and renders the result,
  and every served family's size, in the run summary; a miss is a warning, because a correct
  board a few kilobytes over should still reach readers — the regression is blocked where it is
  introduced.
* When the board's shape changes (a new block, a longer series), re-measure the counts with the
  probe and update `config/size-model.json`.
* **ADR-099 moved the Start/Sit path.** Every weekly record now carries three explanation
  accounts, and the tab and the card read `weekly_context` (one file, 3.3 kB gzip). Measured
  2026-10-01, with every other path unchanged:

  | build | Start/Sit adds | card adds | headroom on Start/Sit |
  |---|---:|---:|---:|
  | size model, 32 teams of context (worst case) | 54.9 kB | 23.6 kB | ≈ 5 kB |
  | real 2026 week-4 build, 550 players a preset | 49.2 kB (was 34 kB) | 20.4 kB | ≈ 11 kB |

  The weekly slice is the one to watch: a longer explanation (more groups, a promoted v2's
  families) or more players a preset adds bytes at about 37 kB gzip per 550 players.
* **ADR-101 adds one small file to the first in-season view**: `player_availability/all`, the
  status fields the availability policy reads (≈ 3.4 kB gzip on the 2026-10-02 board; the size
  model's status count moved 545 → 720 for the in-season population). Start/Sit, Trade and the
  Opportunity tabs reuse it, so their "adds" budgets are unchanged.
* **ADR-100 added the Trade budget** rather than loosening an old one. The tab reads the ROS
  block the default view has already loaded, so it adds only its lazily loaded code: 11.0 kB on
  the size model (2026-10-02), 0 B of data. 25 kB leaves room for the engine and view to grow
  without letting the tab start pulling data files. Every other measured path was unchanged
  (Start/Sit 54.9 kB, card 23.6 kB); the entry bundle grew 2.6 kB gzip for the URL state,
  tab row and Data method. A cold visit straight to a Trade link is reported, not budgeted
  (305.8 kB, 61.6 kB data, on the size model).
* **Trade interaction cost** is measured by `node web/tests/e2e/measure-trade.mjs` (Pixel 7
  viewport, CPU throttled 4×, a production-shaped board over the size model's rows; target
  200 ms). It is a diagnostic, not a CI gate. Re-run it when the engine changes.
* **ADR-106 added My Leagues' budgets** and changed no existing one.
  * **The seed.** The script saves three leagues in the browser before the page loads. One is
    on the default preset, and the others are on 10-team Half PPR and 14-team Standard. Each is
    a full roster taken from the build's own board.
  * **Measured on the size model** (2026-10-13), each scenario against its budget:

    | scenario | measured | budget |
    |---|---:|---:|
    | My Leagues opened from the default view | 71.6 kB (21.2 view, 2.9 CSS, 0.9 combobox; 43.4 weekly projections, 2.9 weekly context) | 80 kB |
    | Rising Stars turned on | 120.7 kB (the Opportunity tab's own files: 10.1 + 102.7 `player_usage/all` + 7.9) | 130 kB |
    | Improve run | 10.3 kB of code | 12 kB |
    | a league on a not-yet-loaded preset | 85.1 kB | 95 kB |
    | switching among loaded leagues | 0 B | 0 B |
    | a cold link to My Leagues | 396.1 kB, 120.8 kB of it data | 450 kB · 150 kB |
  * **Reported, not budgeted:** the Opportunity tab from the default view (121.7 kB) and a cold
    visit to an empty My Leagues (308.0 kB, 32.8 kB data — no preset file).
  * **Existing paths.** The entry grew 1.4 kB and Trade's path 1.1 kB (its engine and combobox
    are now chunks shared with My Leagues). Start/Sit moved by 2 B. The card, repeat-visit and
    redeploy paths did not move.
  * **On the real build** the scenarios run report-only, as the others do. If one cannot run,
    it is listed as a failure rather than crashing the step.
* **My Leagues' interaction cost** is measured by `node web/tests/e2e/measure-leagues.mjs`, on
  the same profile and board as Trade, with three full leagues. It is a diagnostic, not a CI
  gate. Targets:
  * 200 ms for a click or keystroke;
  * a league switch: 200 ms median, 400 ms worst;
  * 1 s for Improve's bounded run;
  * ≤ 2 MB of heap growth across repeated three-league cycles.

  ADR-106 records the measurements. Re-run it when the optimiser, Improve or Rising Stars
  changes.

* **ADR-117 added the comparison's budgets** and changed no existing one. Measured on the size
  model (2026-11-07, `main` → this change): opening a ranked node's comparison 9.7 kB (6.7 kB
  code, 1.7 kB style, a 0.5 kB position index and a 0.7 kB QB slice); the largest real slice (a WR
  metric, Nov 6 build) is 3.3 kB, so the worst case is about 12.3 kB and the budget 15 kB.
  Reopening costs 0 B. The scenario also fails if showing a tree or opening a node's detail
  fetches any cohort file. Existing paths moved within their budgets: first visit +985 B (entry
  code +621, manifest +365), card +134 B, showing the tree +1.7 kB (18.2 of 25 kB), WMM cold +2.9
  kB (447.3 of 450 kB). The size model now ranks each cloned Skill Tree cohort as the builder
  does, so its slices are consistent and the comparison, which refuses an inconsistent cohort,
  draws.
* **ADR-107 added the Skill Tree's budgets** and changed no existing one. Opening a card
  fetches none of it; the tree's code, stylesheet, the position's definitions and the player's
  bucket shard load only on *Show skill tree* (or the phone's tab). Measured on the size model
  (2026-10-14; counts from the live week-5 build: 646 players, 120 without an appearance):

  | scenario | measured | budget |
  |---|---:|---:|
  | showing the tree on an open card | 16.5 kB (7.5 code, 2.5 CSS, 4.2 definitions, 2.2 shard) | 25 kB |
  | hiding and showing it, closing and reopening that player | 0 B | 0 B |
  | another player's tree at another position | 6.6 kB (4.1 definitions, 2.5 shard) | 10 kB |
  | the first player's tree again | 0 B | — |

  Existing paths: the card (23.9 kB), Start/Sit, Trade and every My Leagues path are unchanged;
  the first visit grew 2.5 kB (entry bundle +1.7 kB for the section, store and contract code;
  manifest +1.5 kB for the two families and the metadata block). On the real week-5 build
  (report-only): showing the tree 16.6 kB, a switch 7.6 kB, a repeat 0 B, the card 23.6 kB.
* **The Skill Tree's interaction cost** is measured by `node web/tests/e2e/measure-skilltree.mjs`
  (Pixel 7, CPU throttled 4×, the size model; real taps; latency from the browser's Event Timing
  entries). It is a diagnostic, not a CI gate, and measures the card's own tabs in the same run as
  the baseline. Targets: every tap within 200 ms or the card's own slowest tab switch; a fresh
  card's first tap within 1.25× the same first tap on one of the card's own tabs; time to tree
  1.5 s cold, 0.5 s repeat, and a switch within that first tap plus 0.5 s; heap growth < 1 MB.
  ADR-107 records the measurements. ADR-109 removed the fresh card's first-tap long task (the
  opening tap's stale caret), so a first tap now costs what any tap costs. A first tap that
  slows back towards 0.6 s at 4× means a stray caret has returned.
* **ADR-110 added Win My Matchup's budgets** and changed no existing one. The seed is one saved
  league and its opponent, drawn from the build's own playable players (`wmm-seed.mjs`).
  Measured on the size model (2026-10-15):

  | scenario | measured | budget |
  |---|---:|---:|
  | opening Win My Matchup | 26.3 kB (24.3 view, 2.0 CSS; no data) | 30 kB |
  | the first *Simulate* | 5.4 kB (the worker) | 7 kB |
  | simulating again | 0 B | 0 B |
  | turning YOLO on | 112.5 kB (10.1 `inseason_opportunity/<block>`, 102.4 `player_usage/all`) | 125 kB |
  | a cold first visit that opens it | 425.6 kB, 122.0 kB of it data | 450 kB · 150 kB |

  The engine is not in the view's chunk; only the no-Worker fallback fetches it (4.7 kB gzip).
  Existing paths are unchanged, except the entry bundle: +78 B for the disabled-button rule.
* **Win My Matchup's interaction cost** is measured by `measure-wmm.mjs`:
  * Pixel 7, 4× CPU, the production-shaped board;
  * the largest legal matchup, 15 starters a side;
  * the behaviour snapshot re-stamped current.

  It is a diagnostic, not a CI gate. Targets (ADR-110 §9):
  * a baseline run within 500 ms;
  * the recommendation run within 1.5 s;
  * no long task over 50 ms during a run;
  * *Cancel* within 100 ms;
  * a picker keystroke or pick within 200 ms;
  * heap growth within 2 MB;
  * no worker left after a league switch.

  CDP's throttle does not slow a dedicated worker, so the script also reports each run with the
  worker's compute scaled to the throttle. ADR-110 records the measurements, including the cold
  first run, which misses under that scaling.

### 17.4 Bandwidth arithmetic (re-do it when the numbers move)

A typical in-season session is the first visit, Start/Sit and two cards (≈ 359 kB); a heavy one
adds a card, the Opportunity Board and Pick of the Week (≈ 466 kB). A reader returning after the
daily deploy pays the shell again (≈ 224 kB, because the deploy reset its ETags), the manifest
(16 kB) and whichever data slices changed. ADR-098 has the table: the 60–80k-reader burst is
22–75 GB (it was 169–451 GB) and 1,000 daily readers are about 10 GB a month (it was 85 GB),
against the 100 GB soft limit.
