# Product Requirements — Jeisey Tiers

**Status:** Living document. Part A is the current product scope; Part B is the V1 launch
specification, kept as a historical record.  
**Last revised:** 2026-10-27  
**Live site:** <https://jeisey.github.io/jeisey-tiers/>  
**Deployment:** static GitHub Pages site refreshed by GitHub Actions

Where Part A and Part B disagree, Part A governs. Part B's section numbers are cited by code,
tests and ADRs, so they are kept unchanged.

---

# Part A — Current product scope

## A1. Product summary

Jeisey Tiers is a free, public, zero-backend fantasy-football site for redraft leagues with two
modes:

- **Draft mode** (before the season's first regular-season kickoff): an intrinsic Tier Board and
  a draft-market comparison (Arbitrage board / Draft Rail) against published ADP.
- **In-season mode** (from that kickoff): rest-of-season tiers, My Leagues (the reader's own saved
  leagues, kept in their browser, with Win My Matchup for the week's opponent), a weekly
  Start/Sit comparison, a Trade explorer, the Opportunity Board, Pick of the Week and Insights
  (deterministic weekly stories with shareable images).

The season state is derived from the published NFL schedule (`season_state_v1`, ADR-079); the
reader can override the mode, and the draft board stays reachable all season.

## A2. Binding invariants

These hold for every feature, current or future.

1. **The intrinsic firewall.** The preseason intrinsic model (`intrinsic-cb-hurdle-v1`) and the
   rest-of-season model (`intrinsic-ros-v1`) estimate football value without market or expert
   inputs: no ADP, ECR, expert or consensus rank, FantasyCalc value, sportsbook line used as a
   market proxy, add/drop behaviour, or output of any downstream layer. Information flows from
   the intrinsic models to the market and decision layers, never back (`AGENTS.md` sections 1
   and 8).
2. **Decision layers are downstream.** In-season decision tools (My Leagues, Start/Sit, Trade,
   Pick of the Week, the Opportunity Board) may use any permitted data that improves a start/sit, trade or
   waiver call — including sportsbook lines for the weekly model (ADR-096) — and they consume
   intrinsic outputs without feeding them.
3. **Availability governs eligibility, never value.** Injury and roster status may decide whether
   a player is offered by a decision surface (Start/Sit, Pick of the Week, the rest-of-season
   actionable lists, Trade, My Leagues) under the availability policy (ADR-101, `docs/UX_SPEC.md`). It never enters the
   intrinsic models and never changes a published intrinsic number.
4. **No blended scores across units.** Behaviour counts (adds, drops) and model value are shown
   side by side and may gate membership; they are never combined into one score (ADR-085,
   ADR-088, ADR-092). The one categorical summary allowed is the Opportunity Board's breakout
   label (CR-033): ordered, published predicates over observed production and role only, each
   shown with its value and threshold — never weighted, counted or scored (ADR-113). An
   Insights story (CR-036) is the same kind of reading: it qualifies by explicit predicates,
   orders by one published quantity and prints each number with its source; never a score.
5. **Tiers** are contiguous in fair-rank order, discovered rather than fixed per position, never
   hand-edited, and drawn as bands while their boundaries fail the declared stability bar
   (ADR-035, ADR-074).
6. **The draft-market comparison is labelled as a baseline** (`a0_rank_gap_v1`) until a learned
   model passes the historical-coverage and out-of-time promotion gates of Part B section 11.4.
7. **Static runtime.** Every number shown comes from versioned, schema-validated public
   artifacts; no backend, database, account or runtime vendor call (ADR-098 for the served
   layout). The only reader data is My Leagues' saved leagues and Win My Matchup's entered
   opponents, kept in the reader's own browser as compact settings, player ids and the reader's
   own confirmations, never uploaded or put in a link (CR-028, CR-030, ADR-106, ADR-110).
8. **Identity and time.** Canonical `gsis_id` joins, fail-closed ambiguity, and leakage-tested
   point-in-time features (`AGENTS.md` sections 6 and 7).

## A3. Current requirements

### Shared

- **CR-001 League presets.** Standard, Half-PPR and PPR at 10, 12 and 14 teams; 1 QB, 2 RB,
  2 WR, 1 TE, 2 FLEX, 5 bench (`config/league-defaults.yaml`). QB/RB/WR/TE only. Every published
  value, rank, tier and threshold is computed for these presets. My Leagues (CR-028) lets a
  saved league set its own starter, bench and IR counts within documented bounds. Those counts
  govern that workspace's lineup and rest-of-season lines only. They never recompute or
  multiply the published presets.
- **CR-002 Refresh.** A daily scheduled refresh, a post-week refresh on Tuesdays and game-day
  refreshes on Thursday, Friday and Sunday (`docs/OPERATIONS.md` sections 2.2 and 16). A failed
  critical gate deploys nothing and leaves the last-known-good site serving. Models are not
  retrained by the refresh.
- **CR-003 URL state.** Tab, mode, preset, filters, search, open tiers, the Start/Sit comparison
  and the Trade exploration are serialised deterministically into the query string.
- **CR-004 Export.** Full and filtered CSV for every table board (Tiers, Arbitrage, ROS tiers,
  Opportunity).
- **CR-005 Provenance.** The Data view exposes build time and age (flagged stale past 48
  hours), model versions, source status, degraded artifacts, build notes, methodology,
  limitations and required attribution; the header shows the build time beside the logo and
  nothing else (revised 2026-10-06: the header's status chip and season-mode label were removed;
  Part B section 18's "site header must display last successful production refresh" still
  holds).
- **CR-006 Player card.** One accessible player-detail dialog reachable from every board, with
  model numbers, range, market history, status and, in season, the next game.
- **CR-007 Accessibility and performance.** Part B FR-009 and FR-010 continue to apply, with
  payload budgets enforced by `verify:budget` (ADR-098).

### Draft mode

- **CR-010 Tier Board** — Part B FR-003 and section 10.
- **CR-011 Arbitrage board and Draft Rail** — Part B FR-004 and section 11, with a market
  selector over the published ADP sources (MyFantasyLeague and Fantasy Football Calculator) and a
  cross-market spread view. After the draft anchor the board is priced with the last snapshot
  captured before it (ADR-094).

### In-season mode

- **CR-020 ROS tiers.** Rest-of-season value above replacement and tiers from
  `intrinsic-ros-v1`, from an explicit cutoff week, with in-season replacement defined as the best
  unrostered player (ADR-071). It is never averaged with the preseason fair rank, and the
  long-absence cohort's weak ordering is disclosed where those rows appear (ADR-076).
- **CR-021 Start/Sit.** Compare two to four players for one slot by the probability each gives
  the reader of winning the week at their matchup margin, from `weekly-startsit-v1`'s next-game
  quantiles (points given that the player appears), with the calibrated head-to-head probability,
  the flip margin, same-game correlation, injury-designation appearance rates, and an additive
  "why this week" explanation (ADR-096, ADR-099). `weekly-startsit-v2` runs in shadow and drives
  nothing until its prospective holdout passes.
- **CR-022 Trade.** Offer one to three players; rank incoming packages of one to three players
  whose expected rest-of-season value falls within a band around the outgoing value, by expected
  value, approximate package ceiling or approximate package floor (ADR-100).
- **CR-023 Opportunity Board.** Rest-of-season value beside Sleeper add/drop behaviour and the
  observed-role signal layer, as separate orderings and single-signal filters (ADR-091, ADR-092).
- **CR-024 Pick of the Week.** One waiver target per position: add volume gates eligibility,
  rest-of-season value orders the eligible players, and each card prints the threshold it cleared
  (ADR-088).
- **CR-025 Availability.** One shared policy reads the roster code, Sleeper status, the official
  game designation and reviewed season-ending entries, and distinguishes this week from the rest
  of the season: a player out for the season, on a reserve list, or out or doubtful this week is
  never a Start/Sit verdict, Pick of the Week or suggested trade target; he stays listed and
  inspectable with the reason. Season-ending is never inferred from IR; missing, stale or
  contradictory evidence is shown as uncertain, never healthy; no rank is renumbered and no
  projection is rescaled (ADR-101).
- **CR-027 Season to date beside rest of season.** Every in-season surface that shows a
  rest-of-season positional rank shows the season-to-date one beside it — total points, points
  per game and the positional rank by points over every player at the position who has
  appeared, per scoring preset, through the board's cutoff (`season_actuals_v1`, ADR-105). The
  RoS chart draws the two ranks on their own labelled lane (square RoS, triangle season), never
  on the value axis; the card states the gap neutrally and says what each rank measures. The
  tables also print that gap as a signed number of places (`RoS vs Szn`), so a reader can sort
  by it, and the Start/Sit week board sorts by any column. Descriptive only: no model, value, tier or decision reads it, and incomplete source data
  withholds it rather than ranking a smaller population.
- **CR-026 Home.** The logo is a link to the season-aware default view under the configured base
  path.
- **CR-028 My Leagues.** An in-season tab after ROS tiers where a reader keeps up to three of their
  own leagues in their browser (ADR-106).
  * **Storage.** A versioned, validated localStorage contract per deployment path. It holds
    only the league's name, season, published scoring and team presets, starter/bench/IR
    counts, canonical player ids by slot, and two preferences. No sign-in, upload, analytics or
    league-in-URL.
  * **What it gives.** For the selected league:
    * an exact best-lineup proposal (`lineup_assignment_v1`) that maximises the sum of the
      chosen `weekly-startsit-v1` quantiles, with locks, byes, availability and IR respected,
      applied only on request and undoable;
    * each slot's matchup detail;
    * Improve (`improve_v1`): slot-relative needs, bench moves, targets and value-matched
      packages from the reader's roster, re-optimised before they are shown;
    * opt-in Rising Stars (`rising_stars_v1`): the Opportunity Board's role-AND-momentum rule,
      minus the roster.
  * **Limits.** Superflex, custom scoring, DST and K are not supported. Ownership in the reader's
    league is unknown, and every trade idea is hypothetical.
- **CR-029 Skill Tree.** An in-season player-card section that shows a QB's, RB's, WR's or TE's
  season so far as a position-specific tree of statistics (`skill_tree_v1`, ADR-107): four
  branches, 13–14 nodes. Each node is an official total or a pooled rate over his
  regular-season games through the board's cutoff, with its sample. When qualified, it also shows
  a competition-ranked percentile among his position's qualified players. Next Gen Stats season
  summaries are used where they reconcile, and a historical combine 40 is labelled as such.
  * **Descriptive only.** No model, value, rank, tier or decision reads it; there is no overall
    rating or branch score; zero, missing, unranked and unavailable readings stay distinct.
  * **Lazy.** Opening a card fetches nothing new; the tree loads on its button (desktop) or tab
    (phone) under its own measured budget, and the ≤ 30 kB card budget is unchanged.
  * **Deferred.** Per-route metrics (no live route source), FTN charting (CC-BY-SA, ADR-086), PFR
    advanced stats, a recent-game window (measured worse than season to date) and any
    current-speed claim.
- **CR-030 Win My Matchup.** A tool inside My Leagues, beside *Lineup*, that answers "how likely
  am I to win this week, where am I ahead or behind, and which changes or pickups could help?"
  for the active league's target week (ADR-110).
  * **Inputs.** The reader's current starters are the baseline. The opponent's starters are
    entered through the player picker, never from the reader's roster; their bench is optional.
    Slot counts, eligibility, FLEX and unique assignment are enforced. A slot counts 0 only when
    the reader confirms it. QB, RB, WR, TE and FLEX only; kickers and defenses are not modelled
    and the page says so.
  * **The simulation** (`matchup_sim_v1`) runs only on *Simulate*, in a lazy worker. 8,192
    draws, a fixed seed, and the published seven quantiles with the tail convention. A Gaussian
    copula on the latent same-game correlations holds within each NFL game, across both teams;
    different games are independent. Shown:
    * win, tie and loss, with the simulation's noise beside them;
    * both totals' ranges and the margin distribution, as a chart and a table;
    * QB, RB, WR, TE and FLEX group comparisons, labelled as groups, not paired contests.

    These are estimated scenario probabilities, not calibrated team probabilities.
  * **Locks and finals.** Locked starters are never moved. The reader may enter a completed
    starter's final score, used only in a separate *With final scores* scenario.
  * **Changes.** Auto Start/Sit's proposals and bounded single bench swaps, evaluated on the same
    simulated games and ranked by win probability. Labelled "best of N evaluated lineups";
    previewed, applied only on request, and undoable.
  * **YOLO** (`yolo_ceiling_v1`). A per-league toggle, off by default. It lists potential
    pickups — availability unverified — that pass four gates:
    * a rising role, by the Opportunity Board's rule;
    * net adds at or above the median of the position's positive-net-add players;
    * not on either roster;
    * a 90th-percentile week above an eligible incumbent's.

    Ranked by ceiling gain. Each shows its evidence and its simulated change in win probability,
    including when that falls. It is added only after the reader confirms availability and any
    drop, atomically and undoably.
  * **Storage.** A separate versioned localStorage document (`jeisey-tiers.win-my-matchup` v1):
    opponent ids by slot, the reader's confirmations, finals, availability marks and the YOLO
    preference, bounded, by league, season and week. Results are never stored, and a new week
    never shows last week's numbers; the old opponent can be reused.
- **CR-031 Search and card quality of life.** A usability pass with no model, data or contract
  change (ADR-111, UX_SPEC §6A.19):
  * **Player search** is one dialog for the site: the query and the open board's matching players
    together, by name, position, club and availability. Choosing a player shows him on the board
    (clearing a filter that would hide him, and saying so); Enter applies a partial query. One
    URL change per search; cancel applies nothing; `/` opens it.
  * **Start/Sit's empty cards** open the same dialog and add the chosen player once, within the
    four-player cap.
  * **The player card on a phone** opens with a compact header and *Expand details*, so the
    tabs get the screen.
- **CR-032 ESPN roster and start percentages.** Waiver research can tell heavy transaction
  volume from low roster penetration (ADR-112, UX_SPEC §6A.20, DATA_CONTRACTS §27):
  * **Source.** ESPN's public rostered % and started %, captured once a day in season, retained
    privately and published for Opportunity Board players. It is enabled on an owner decision
    with ESPN's terms in view, not a licence.
  * **Opportunity Board.** An ESPN column (rostered, started, 7- and 1-day roster change in
    percentage points), two orderings, and an ESPN roster ceiling (All/<10/<25/<50/<75%) that
    composes with every filter. With Role rising it reads "Role rising + rostered below N% on
    ESPN", each condition inspectable. Missing readings never pass and are counted apart.
  * **Card.** The latest reading and sentence in *In-season usage*, and a lazily loaded 28-day
    trend of roster and start share, on separate percent axes, with gaps and ESPN period
    boundaries.
  * **Never** a model input, a blended score, a start-share change, or a ratio of Sleeper adds
    to ESPN shares. Pick of the Week is unchanged.
- **CR-034 Sleeper adds and drops, one side at a time** (ADR-114, DATA_CONTRACTS §29,
  DATA_SOURCES §24). Sleeper's trending feeds are two top-100 lists, a measured ceiling with no
  working pagination, so a player outside a list has an unknown count. Every surface shows an
  observed count, *not in the top 100* (with the list's floor as a labelled bound), *no Sleeper
  id*, *stale* or *unavailable*, per side; a net is exact only with both counts and otherwise a
  labelled bound (`≥ +531,586`) or a dash. Complete daily coverage is not achieved and not
  claimed. Pick of the Week's direction gate requires a provably positive net.
- **CR-035 Three quality-of-life changes** (ADR-115, UX_SPEC §6A.22): the phone card's close and
  Expand controls never touch; *Hide bye-week players* on the ROS and Start/Sit boards (`nobye=1`,
  off by default, by the build's schedule for its target week, unknown stays visible); and each
  board's methodology moves to Data → *Reading the boards*, so the boards lead with players,
  values and controls.
- **CR-033 Recent form and breakout categories.** "Whose recent production and role are
  substantially better than his season rank suggests — sustained, or one big game?" (ADR-113,
  UX_SPEC §6A.21, DATA_CONTRACTS §28):
  * **Recent weeks** on the Opportunity Board: Season or the last 1/2/3/4/6 completed calendar
    weeks (default 3), the same weeks for everyone. The recent rank is by total points over every
    appearing player at the position, built at build time, with games and points per game beside
    it and the signed gap to the season rank. It changes no value, rank, tier or reading.
  * **Takeover / Sneaking / Eyebrow**, plus explicit *none* and *insufficient evidence*: a
    descriptive heuristic needing an upward, in-band, ≥ 3-place and ≥ 30% rank gain over a real
    pre-window baseline, current evidence, consecutive strong weekly finishes and — for the two
    stronger badges — a confirmed role. Every badge opens its evidence. A breakout filter
    composes with every other filter.
  * **Never** a model input, a prediction, or read by Pick of the Week, Trade, My Leagues or Win
    My Matchup; it reads no adds, ESPN share, RoS value or market.

- **CR-036 Insights.** An in-season tab of deterministic weekly stories — what changed, the
  evidence, why it might matter, what could undermine it — each a self-contained visual that
  exports as a 1200×675 or 1080×1350 PNG (ADR-116, UX_SPEC §6A.23, DATA_CONTRACTS §30):
  * **Six families**, each with fixed calendar windows (recent form's Last 3 against every earlier
    week), explicit predicates, minimum samples, an effect threshold and an ordering: workload
    against results (a lagging or a shrinking role), this week's upside under an ESPN roster
    ceiling (50%, with 25% and 10%), opportunity openings (a documented or observed absence,
    including a quarterback change), role battles, breakout and streak readings (recent form's own
    categories, hot streaks without the role, quiet role growth), and per-game perspective.
  * **Selection** is editorial and published: one story per player, round-robin across families,
    at most 12 lead stories and 2 per team, the rest listed as more findings; empty families are
    legitimate and say why.
  * **Words from numbers**: template text from validated evidence; every printed number is
    checked against it; no "due", luck, expected points, route, first-read or confidence claim.
  * **Time**: completed weeks only; this-week stories carry their kickoff and are withdrawn at the
    reader's clock by the shared availability policy and the kickoff, including on a page left
    open; game-day refreshes rebuild them without new completed games.
  * **Never** a model input, a value, a rank, a tier, a Pick of the Week or decision-tool input,
    and independent of league size. ESPN percentages describe ESPN leagues.
- **CR-037 Trustworthy comparisons, portraits and weekly inputs** (ADR-117, 2026-11-06):
  * **Skill Tree.** A ten-tick meter (0 percentile lights none) tinted by five percentile bands,
    the exact percentile and place in words; a ranked KPI opens a comparison against the exact
    positional cohort its rank was computed over (dot plot, up to three pinned same-position
    players, a table alternative), fetched only when asked. Descriptive only; it feeds nothing.
  * **Portraits** for every player a card can be opened for, by verified id bridges only.
  * **Weekly inputs.** A game's posted lines survive a transient upstream blank (a retained pregame
    observation of the same game, at most 48 hours old, with provenance); a slate with no lines is
    reported in the refresh summary. Win My Matchup separates data gaps from the reader's decisions
    and explains an outage once, with the build's freshness, instead of asking for decisions.
- **CR-038 Scorecard** (ADR-118, 2026-12-23, UX_SPEC §6A.24, DATA_CONTRACTS §31): a tab, rebuilt by
  every daily refresh, that says in plain words how often each model's ranking turned out right this
  season — the draft board against season points to date, each week's rest-of-season board against
  everything since, Start/Sit against each week's points.
  * **One measure**, the right call: of two players at a position, the one ranked higher scored more.
    A coin flip is 50%.
  * **Always beside the simple rule** a manager would otherwise use (ADP, points so far, season
    average), on the same pairs, with a verdict only when the difference is clear of chance.
  * Shown whether a model is winning or losing. It feeds no model, value, rank or promotion, and
    never scores the shadow start/sit challenger.

## A4. Current non-goals

- Live draft-room synchronisation or automated picks.
- User accounts, authentication, cloud database or persistent server state. (Revised 2026-10-13:
  saved leagues kept in the reader's own browser are in scope, CR-028.)
- Dynasty, keeper, best-ball, DFS, superflex, IDP or custom scoring. Configurable starter counts
  with an ordinary RB/WR/TE FLEX exist only inside My Leagues (CR-028), never as a published
  preset.
- Live scoring or in-game win probability. Win My Matchup (CR-030) is a pregame scenario; a
  final score enters only when the reader types it.
- Kicker and team-defense rankings.
- Betting or prop recommendations.
- A rostered percentage (no permitted source publishes one; ADR-088).
- Natural-language news sentiment models.
- Paid-data dependency, or scraping a source whose terms do not permit the use.
- Marketing copy, articles, community features, ads or affiliate links.

---

# Part B — V1 launch requirements (historical, 2026-09-01)

This is the specification V1 was built and released against (`v1.0.0`, 2026-09-01). It is kept
for its acceptance criteria, rationale and section numbering. Where it describes scope — notably
the section 4 non-goal of weekly start/sit, since superseded by CR-021 — Part A governs.

## 1. Executive summary

Build a public, zero-backend fantasy-football draft intelligence product with two complementary analytical systems:

- **Tier Board:** estimate each player's intrinsic fantasy value and uncertainty from football data only, translate that into league-aware value above replacement, then discover natural contiguous tiers and render them as a clean interactive S-tier-style draft board.
- **Arbitrage Board:** independently observe what the fantasy market is paying for players, then identify and rank discrepancies between intrinsic value and market cost. When sufficient historical market data exists, predict realized draft surplus out-of-time; otherwise launch a transparent deterministic market-gap baseline until the ML gate is passed.

The product must be useful as a draft-day sheet: fast, readable, sortable, filterable, exportable, explainable, and fresh. The website must remain static at runtime. Data acquisition, feature engineering, model training/inference, validation, artifact generation, and deployment occur in GitHub Actions.

## 2. Problem statement

A tier list built from consensus rank summarises expert opinion; it does not independently estimate player outcomes, positional replacement value, or market mispricing.

This product should answer two different questions without conflating them:

1. **Intrinsic question:** "Given the football evidence available today, what is this player worth in my league?"
2. **Market question:** "Given that intrinsic value, is the current draft market overpaying or underpaying for him?"

The separation is non-negotiable. Market information entering the intrinsic model would weaken the causal/analytical distinction and make arbitrage circular.

## 3. Goals

### 3.1 Product goals

- Produce daily-updated pre-draft rankings and natural tiers for QB/RB/WR/TE.
- Produce daily-updated arbitrage rankings using at least one verified market ADP source.
- Support Standard, Half-PPR, and PPR scoring at launch.
- Support at least 10-, 12-, and 14-team 1QB redraft presets; 8-team support is desirable.
- Let users explore the visualizations, search/filter/sort tables, and export data.
- Make every public number traceable to a build timestamp, model version, league configuration, and source status.
- Keep recurring infrastructure cost at $0 for the default public deployment.
- Make the repository reproducible and highly legible to future coding agents and human contributors.

### 3.2 Analytical goals

- Produce calibrated probabilistic player outcome estimates, not only point estimates.
- Compute positional scarcity from modeled outcomes and league roster structure, not ADP.
- Discover tiers from the modeled value distributions without preselecting a fixed number of tiers.
- Validate models with rolling, time-aware holdouts.
- Prevent all temporal and market leakage through automated tests.
- Demonstrate that the final model beats declared naive baselines and that the arbitrage model beats a simple rank-gap baseline before claiming ML superiority.

### 3.3 UX goals

- Utility-first, minimalist interface; no decorative dashboard clutter.
- Immediate readability at laptop/tablet draft-table distance.
- Charts must expose useful structure that a normal ranked list hides.
- Tables must be first-class, not an afterthought.
- Mobile must be usable, but desktop/tablet draft use is the primary layout target.

## 4. Non-goals for V1

*Historical. Weekly start/sit was a V1 non-goal and has since shipped (Part A, CR-021; ADR-096).*

- Live draft-room synchronization or automated picks.
- User accounts, authentication, cloud database, or personalized persistent server state.
- Dynasty rankings.
- DFS optimization.
- Weekly start/sit rankings.
- Betting/prop recommendations.
- Natural-language news sentiment models.
- Paid-data dependency.
- Scraping sites whose terms or robots/usage policy do not permit the intended use.
- Marketing copy, articles, community features, ads, or social features.

Kicker and D/ST rankings are desirable compatibility additions but must not delay the core QB/RB/WR/TE launch.

## 5. Personas and jobs to be done

### Primary persona: prepared redraft manager

Needs a trustworthy draft sheet that goes beyond consensus, quickly shows tier cliffs, highlights value pockets, and can be exported or kept open during a draft.

Key jobs:

- "Show me who belongs in the same decision set at my current pick."
- "Show me where a tier cliff is coming."
- "Show me which players the market is meaningfully undervaluing."
- "Show me the uncertainty so I know whether the model has conviction."
- "Let me filter to a position and scoring format instantly."
- "Let me download the current table before my draft."

### Secondary persona: analytically curious fantasy player

Needs methodology, model performance, source freshness, and transparent explanation without requiring a notebook.

## 6. Functional requirements

### FR-001 — League configuration

The UI must expose at minimum:

- scoring: `STD`, `HALF`, `PPR`
- league size: `10`, `12`, `14` teams; `8` if supported by final artifact size/performance
- position filter: `ALL`, `QB`, `RB`, `WR`, `TE`

The default configuration is defined in `config/league-defaults.yaml`.

V1 does not allow arbitrary scoring rules. The architecture must not prevent a future custom-scoring calculator.

### FR-002 — Daily data refresh

A scheduled workflow must:

1. fetch/refresh permitted current sources;
2. validate schemas and source freshness;
3. resolve player identity;
4. build current features;
5. run production model inference;
6. perform deterministic Monte Carlo simulation;
7. compute VORP and tiers for supported presets;
8. fetch/normalize market data;
9. compute arbitrage outputs;
10. validate public artifacts;
11. build the frontend;
12. deploy only if all critical gates pass.

If a critical source fails, the last-known-good production site stays live. Never deploy corrupt, empty, or partially joined data just to satisfy cadence.

### FR-003 — Intrinsic Tier Board

The board must display natural contiguous tiers using visual labels beginning with `S`, then `A`, `B`, `C`, etc.

Each player mark/card must expose:

- player name
- team
- position and positional rank
- overall fair rank
- tier
- median or mean DraftValue/VORP
- floor and ceiling indicators (at least P25/P75; P10/P90 in detail view)
- uncertainty/volatility indicator
- model confidence/data-quality flag if applicable

The visualization must communicate distance within a tier, not merely place equal-sized cards in rows.

### FR-004 — Arbitrage Board

The board must compare intrinsic fair cost to market draft cost and visually encode the size and direction of the pricing gap.

At minimum expose:

- player
- position
- fair/model rank or fair pick
- market ADP
- market ADP spread if source provides it
- raw rank gap
- expected surplus VORP if the ML model passes promotion gates
- arbitrage score percentile 0–100
- probability of positive surplus when available
- confidence
- trend/change versus previous daily snapshot when enough snapshots exist

Positive value must be visually distinguishable from overvalued players without relying on color alone.

### FR-005 — Data tables

Both Tier and Arbitrage views must have associated sortable/filterable tables.

Required behaviors:

- stable multi-column sort
- text search
- position filter
- league/scoring preset filter
- numeric range filtering for key value columns where practical
- sticky table header
- column tooltips or concise glossary
- deterministic default sort
- no pagination requirement for <= 400 rows; virtualization optional

### FR-006 — Export

Users must be able to:

- download the full current tier dataset as CSV;
- download the full current arbitrage dataset as CSV;
- export the currently filtered table view as CSV client-side;
- see model/build date in exported files or accompanying metadata.

### FR-007 — Methodology and provenance

The site must expose a compact methodology/source panel with:

- last successful refresh timestamp
- production model version(s)
- public build SHA if available
- source status/freshness summary
- concise explanation of Tier Board vs Arbitrage Board
- explicit statement that ADP/ECR are not intrinsic-model features
- links/attributions required by data licenses

### FR-008 — URL state

Scoring format, league size, primary tab, position filter, and optional player search should be serializable into URL query parameters so a view can be bookmarked/shared without a backend.

### FR-009 — Accessibility

- Keyboard-accessible interactive controls.
- WCAG AA contrast target for text and important marks.
- Do not encode tier or arbitrage direction by hue alone; use labels, position, line direction, icons, or pattern/weight as secondary channels.
- Tooltips must have an accessible equivalent.
- Respect `prefers-reduced-motion`.

### FR-010 — Performance

Target on a normal broadband desktop:

- initial compressed JS/CSS/data payload kept intentionally modest; avoid shipping raw historical data to the browser;
- chart interactions remain responsive with at least 300 player records;
- no runtime API calls are required for the core experience;
- Lighthouse performance/accessibility regressions should be monitored in CI if stable enough.

## 7. Data requirements

### 7.1 Required data categories

**Football performance/history**

- weekly/season player statistics
- play-by-play-derived opportunity where useful
- rosters/team status
- historical/current depth charts
- draft capital
- combine/athletic measures where available
- age/experience
- Next Gen / advanced statistics where legally and temporally available
- expected fantasy opportunity (`ffopportunity`) where available

**Current-state context**

- current roster/team
- current depth-chart position
- current injury/status data from an allowed source

**Market data**

- current ADP with sample size and dispersion where possible
- daily snapshots retained during draft season
- historical ADP/draft-cost coverage sufficient for arbitrage ML training, or transparent fallback to a deterministic gap model

### 7.2 Source priority

Primary free stack target:

1. nflverse/nflreadpy
2. ffopportunity through nflreadpy/ffverse
3. verified MyFantasyLeague ADP endpoint(s)
4. Sleeper public API for current player/status sanity and optional trending
5. FantasyCalc only if its current terms fit the deployment's non-commercial status and the access method is permitted

FantasyPros-derived ECR may be used for internal benchmarking only if current terms permit the exact usage. It must not become a hidden production dependency.

See `docs/DATA_SOURCES.md`.

### 7.3 Identity requirement

Never join datasets solely on player name in a production transformation.

Preferred canonical ID is `gsis_id` where available. Maintain crosswalks for Sleeper/MFL/ESPN/etc. Name-based fuzzy matching may exist only in an explicit staging resolver that emits unresolved/ambiguous records for review; it must never silently choose among ambiguous players.

## 8. Intrinsic model requirements

Binding rules:

- market/expert data are prohibited features;
- all training examples must represent a reproducible draft-time information cutoff;
- validation is rolling/time-aware, never random player-season splitting across future/past;
- output must be probabilistic or quantile-based;
- direct total-points baseline and more sophisticated availability × performance candidate must both be evaluated before choosing production complexity;
- model choice is metric-driven, not architecture-driven;
- deterministic seeds and versioned feature schemas are required;
- model artifact promotion requires published validation metrics and leakage checks.

Core outputs per player/scoring preset:

- expected fantasy points
- P10/P25/P50/P75/P90 fantasy points or equivalent simulated quantiles
- expected/median VORP
- VORP quantiles
- fair overall rank
- positional rank
- uncertainty
- optional games-played distribution

## 9. Replacement value and DraftValue requirements

Replacement value must derive from modeled outcomes and the league's roster structure, not ADP.

For each simulation and league preset:

1. allocate required starting QB/RB/WR/TE slots across all teams;
2. allocate FLEX slots to the best eligible remaining RB/WR/TE outcomes;
3. define positional replacement baseline from the best player remaining after starter/FLEX allocation (with a documented deterministic tie rule);
4. compute each player's VORP against the position-appropriate replacement baseline for that simulation.

Overall intrinsic ranking defaults to expected/median VORP. Any future risk-adjusted ranking must be explicit and user-selectable rather than silently embedding subjective upside preference.

## 10. Tiering requirements

Tiers must be contiguous in fair-rank order and derived from the simulated VORP distributions.

The production algorithm may use multidimensional change-point segmentation (recommended initial candidate: PELT/RBF on normalized distribution summaries) or another statistically defensible contiguous segmentation method.

The number of tiers must not be manually fixed per position.

Promotion requirements:

- bootstrap stability test;
- sensitivity test to reasonable penalty/hyperparameter perturbations;
- monotonic tier ordering on holdout actual VORP;
- no pathological singleton proliferation; legitimate statistically isolated S-tier singletons are allowed;
- documented minimum/maximum display handling for deep ranks.

See `docs/MODELING.md`.

## 11. Arbitrage model requirements

### 11.1 Strict separation

The arbitrage pipeline may consume intrinsic model outputs and market data. The intrinsic pipeline may not consume arbitrage/market data.

### 11.2 Historical target

Preferred realized target:

`realized_surplus_vorp = actual_player_vorp - expected_actual_vorp_for_players_drafted_near_that_market_cost`

The expected market-cost curve must be estimated only from information/training seasons allowed by the rolling evaluation fold.

### 11.3 Historical intrinsic features

When training the arbitrage model, historical intrinsic predictions must be **out-of-fold / rolling-origin predictions**. Never feed a historical player a DraftValue prediction produced by a model trained on that player's target season.

### 11.4 ML feasibility gate

Before calling the arbitrage system "ML":

- verify sufficient historical ADP coverage and stable identifiers;
- define at least three chronological holdout seasons when available;
- compare against simple `ADP - fair_rank` and fair-value-only baselines;
- require improvement on declared metrics.

If the historical market dataset fails this gate, V1 launches a transparent deterministic arbitrage score using fair rank vs market ADP, ADP dispersion, and market trend. It must be labeled baseline/heuristic, not ML.

### 11.5 Output

- fair rank / fair pick
- market ADP
- ADP spread/sample size where possible
- fair-vs-market gap
- expected surplus VORP (only after ML promotion)
- `p_positive_surplus` (only after calibrated model promotion)
- arbitrage percentile score
- market trend
- confidence/data sufficiency flag

## 12. Evaluation framework

### 12.1 Intrinsic ranking/projection metrics

At minimum:

- MAE/RMSE on fantasy points for point-estimate baselines
- pinball loss for modeled quantiles
- interval coverage for P10–P90 / P25–P75
- Spearman rank correlation of predicted DraftValue vs realized VORP
- Kendall tau as a secondary rank metric
- NDCG or top-K utility metric for the most draft-relevant ranks
- positional calibration/error slices
- rookie vs veteran slices
- bootstrap confidence intervals around material comparisons

### 12.2 Tier metrics

- tier bootstrap stability (e.g. adjusted Rand index or boundary agreement)
- holdout actual-VORP monotonicity by tier
- within-tier vs between-tier separation
- rate of unstable boundaries under perturbation

### 12.3 Arbitrage metrics

- Spearman/information coefficient between predicted and realized surplus
- MAE/RMSE if predicting continuous surplus
- Brier/log loss and calibration if predicting positive-surplus probability
- top-decile realized surplus uplift versus all drafted players
- top-decile uplift versus simple `ADP - fair_rank` baseline
- year-by-year results, not only pooled metrics

### 12.4 Comparison to consensus

Where legally permitted, use historical FantasyPros ECR as a **benchmark only**. Any public claim that this product "beats consensus" requires a reproducible out-of-time table and confidence interval. If it does not beat consensus, say so.

## 13. Technical stack

### Data/model

- Python 3.12+
- `uv` for dependency and lockfile management
- Polars + PyArrow
- nflreadpy
- scikit-learn
- LightGBM as initial boosted-tree candidate
- `ruptures` as initial tier change-point candidate
- Pydantic or dataclasses for typed internal contracts where useful
- Pandera or explicit Polars schema/data-quality checks
- pytest
- ruff
- mypy or pyright if compatible with chosen stack

Do not add heavyweight orchestration frameworks.

### Frontend

- React
- TypeScript strict mode
- Vite
- D3 for bespoke visualizations
- TanStack Table for interactive tables
- lightweight CSS approach; no heavy design system required
- Vitest + Testing Library
- Playwright for critical E2E paths

### CI/CD/hosting

- GitHub Actions
- GitHub Pages using official Pages actions
- standard GitHub-hosted Linux runners
- no runtime server/database

## 14. Public artifact contracts

The build must emit versioned, schema-validated static artifacts, including at minimum:

- `public/data/tiers.json`
- `public/data/tiers.csv`
- `public/data/arbitrage.json`
- `public/data/arbitrage.csv`
- `public/data/build_metadata.json`

Optional per-preset files are allowed if total payload and complexity improve. The browser must not receive raw proprietary/benchmark-only datasets.

See `schemas/` and `docs/DATA_CONTRACTS.md`.

## 15. Repository/reproducibility requirements

- One public Git repository.
- All handwritten source, config, schemas, docs, lockfiles, model cards, and production model artifacts needed for deterministic inference are versioned.
- Raw nflverse historical datasets should be re-fetched/cached rather than duplicated into Git unless needed for a legal, small snapshot fixture.
- Daily market snapshots should be retained in a dedicated strategy (recommended `data` branch or another append-only Git-managed store) because point-in-time market history is analytically valuable.
- Tests must use small committed fixtures and should not require live network access by default.
- Every production build records Git SHA, model version, source timestamps, and config version.

## 16. GitHub Actions requirements

At least three workflows:

### `ci.yml`

On pull request / relevant push:

- Python lint/type/tests
- frontend lint/type/tests
- fixture-based mini pipeline
- JSON Schema validation
- frontend production build
- optional Playwright smoke test

### `daily-refresh.yml`

Scheduled daily at an off-the-hour minute using `America/New_York` timezone, plus manual dispatch.

- source refresh
- validation
- inference
- tier/arbitrage generation
- artifact validation
- site build
- Pages deploy
- optional safe market-snapshot persistence

Deploy only after every production gate passes.

### `retrain.yml`

Weekly during draft season plus manual dispatch:

- reconstruct historical training feature sets
- train baselines and candidates
- rolling validation
- leakage checks
- generate model card/metrics
- promote only when declared gates pass; otherwise retain incumbent

Automatic promotion is permitted only when all gates are machine-verifiable and deterministic. Otherwise produce a candidate artifact for review.

## 17. UX architecture

Single-page utility app with three main surfaces:

1. **Tiers** — S-tier-style distribution-aware board + table
2. **Arbitrage** — Draft Rail visualization + table
3. **Methodology/Data** — concise metrics, definitions, freshness, sources

Global controls stay visually compact. Avoid dashboards full of cards. A draft user should be able to understand the first screen in seconds.

See `docs/UX_SPEC.md`.

## 18. Failure and freshness behavior

- Critical data-contract failure: stop pipeline; do not deploy.
- Optional source failure: continue only if the output explicitly records degradation and core outputs remain valid.
- Intrinsic source stale beyond configured threshold: stop production deploy.
- Market source stale: Tier Board may update, but Arbitrage must show stale/degraded state or remain last-known-good; never present old market data as current.
- Site header must display last successful production refresh.
- Workflow summary must list source status and record counts.

## 19. Security and licensing

- No secrets committed.
- Prefer unauthenticated public endpoints for V1.
- GitHub token permissions must be least privilege; Pages deployment gets only required permissions.
- Never execute downloaded source content as code.
- Attribute datasets according to current licenses.
- FantasyCalc/non-commercial or other restricted sources require a legal/terms re-check before monetization.
- FantasyPros-derived data must not be redistributed unless explicit current terms permit it.

See `docs/SECURITY_LICENSE.md`.

## 20. Phase gates

The coding agent must build in the following order:

0. Source/legal/feasibility proof
1. Repository scaffold + contracts + identity + source adapters
2. Historical feature dataset + leakage-safe snapshots
3. Intrinsic baselines + evaluation harness
4. Production probabilistic DraftValue + VORP + natural tiers
5. Market snapshots + arbitrage baseline + ML feasibility/promotion
6. Frontend Tier Board, Draft Rail, tables, export
7. GitHub Actions + Pages production deployment
8. Hardening, performance, accessibility, model cards
9. Launch validation and release

Exact exit criteria are in `docs/IMPLEMENTATION_PLAN.md` and `TASKS.md`.

## 21. Launch acceptance criteria

The V1 launch is complete only when all of the following are true:

### Data

- All required free sources have documented terms/usage decision and verified adapter tests.
- >= 95% of model-eligible current QB/RB/WR/TE records have resolved canonical identity.
- No ambiguous name-only production joins.
- Critical source freshness gates pass.

### Intrinsic model

- Rolling holdout evaluation exists for every modeled position.
- Production model beats declared naive baseline on the preselected primary rank/probabilistic metrics overall and does not catastrophically regress a position without documented reason.
- Quantile intervals meet declared calibration tolerance or are post-calibrated.
- Leakage tests pass.
- Model card is generated and shipped.

### Tiers

- Tier boundaries are algorithmic and not manually authored.
- Bootstrap/sensitivity stability is measured.
- Holdout tier value is directionally monotonic.
- UI renders tiers legibly for at least top 150 overall players.

### Arbitrage

- At least one verified current market source works in production.
- Daily market snapshots are retained.
- If labeled ML, historical coverage and out-of-time promotion gates pass and the ML model beats the simple gap baseline on the declared primary metric(s).
- Otherwise the site clearly labels arbitrage as a deterministic baseline and does not claim learned surplus prediction.

### Product

- Tier and Arbitrage visualizations are interactive.
- Tables sort/filter/search correctly.
- Full and filtered CSV exports work.
- URL state works.
- Desktop/tablet primary flows and mobile smoke tests pass.
- Accessibility smoke tests pass.

### Operations

- PR CI is green from a clean clone.
- Manual daily refresh succeeds from a clean runner.
- Scheduled workflow is enabled.
- Production deploy uses GitHub Pages.
- A deliberately failed data-quality test proves bad output cannot overwrite the last-known-good site.
- Public metadata exposes build SHA, model version, config, and refresh timestamp.

## 22. Decision principles for coding agents

When a detail is not explicitly specified:

1. Preserve the intrinsic-vs-market separation.
2. Prefer reproducibility and leakage prevention over extra model complexity.
3. Prefer verified public sources over clever scraping.
4. Prefer a simple baseline with measured evidence over an unvalidated sophisticated model.
5. Prefer static artifacts over a backend.
6. Prefer clear, typed contracts over implicit dataframe conventions.
7. Prefer utility and legibility over visual decoration.
8. Document material architectural deviations as an ADR before implementing them.
