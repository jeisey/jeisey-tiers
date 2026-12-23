"""The network-free fixture mini-pipeline.

This is the Phase-1 exit gate made executable (`docs/IMPLEMENTATION_PLAN.md` Phase 1,
`docs/TEST_STRATEGY.md` 2.3). It drives synthetic fixtures through every contract boundary
the production build will use::

    source fixture -> adapter normalization -> canonical identity -> internal contracts
      -> deterministic stub valuation -> artifact serialization -> schema validation

**The valuation in this module is not a model.** It is a serialization exerciser, and it is
deliberately parked here rather than in ``ffdraft/modeling``, ``ffdraft/simulation`` or
``ffdraft/tiers`` so that nothing can mistake it for the real thing:

* projections are *read from a fixture file*, not estimated;
* replacement value is "the last startable player at the position", clamped to the fixture
  pool - not the Monte Carlo starter/FLEX allocation Phase 4 owes;
* tiers come from a fixed VORP-gap threshold, not the change-point segmentation Phase 4
  owes;
* the arbitrage score is the **real** Phase-5 A0 baseline (ADR-040): the stub transform is
  gone, and the fixture now exercises production arbitrage code against fixture inputs.

Every artifact it writes records ``intrinsic_model_version="fixture-stub-0"`` so a stub
build can never be mistaken for production output. Phases 4 and 5 replace the stub sections;
the identity, contract, quality and serialization code they feed is production code.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import polars as pl

from ffdraft.arbitrage.build import build_arbitrage_records
from ffdraft.arbitrage.frozen import ARBITRAGE_CONFIDENCE_VERSION, ARBITRAGE_METHOD_VERSION
from ffdraft.artifacts import (
    ARTIFACT_SCHEMA_VERSION,
    record_schema_version,
    validate_artifact_directory,
    write_artifact,
    write_build_metadata,
)
from ffdraft.artifacts.csv_flatten import actuals_index
from ffdraft.artifacts.serialize import write_json_artifact
from ffdraft.artifacts.serving import MANIFEST_FILENAME, package_serving
from ffdraft.artifacts.validate import ROS_BUILD_METADATA_FILENAME
from ffdraft.behavior.capture import BEHAVIOR_COVERAGE_RULE
from ffdraft.config import AppConfig, LeaguePreset, ScoringPreset, load_app_config
from ffdraft.contracts import (
    CORE_POSITIONS,
    CanonicalPlayer,
    EntityKind,
    Position,
    QualityCheck,
    ResolutionOutcome,
    Severity,
    SourceBatch,
    SurfaceReason,
)
from ffdraft.contracts.enums import MarketSignalType
from ffdraft.headshots import (
    build_player_headshot_records,
    crosswalk_from_registry,
    portrait_population,
)
from ffdraft.identity import (
    CanonicalRegistry,
    build_registry,
    coverage_checks,
    outcomes_to_frame,
    resolve_market_quotes,
    resolve_sleeper_status,
    summarize,
)
from ffdraft.identity.aliases import AliasMap
from ffdraft.identity.resolver import FLAG_SECONDARY_ONLY
from ffdraft.market.cohorts import COHORT_RULE_VERSION, CohortAssignment, widest_cohort
from ffdraft.market.comparison import SourceQuote
from ffdraft.market.current import (
    LOW_MARKET_SAMPLE,
    LOW_SAMPLE_THRESHOLD,
    SECONDARY_IDENTITY_BRIDGE_ONLY,
    WIDE_MARKET_RANGE,
    CurrentMarket,
    MarketPrice,
)
from ffdraft.market.surface import (
    SURFACE_RULE_VERSION,
    SurfaceEntry,
    SurfaceUniverse,
)
from ffdraft.market.trend import (
    INSUFFICIENT_TREND_HISTORY,
    TREND_RULE,
    TrendObservation,
    TrendResult,
    compute_trends,
    trend_series_records,
)
from ffdraft.opportunity.board import (
    BehaviorSignals,
    behavior_coverage,
    surfaced_values,
    unprojected_candidates,
    unprojected_record,
)
from ffdraft.pipeline.fixture_season import (
    FIXTURE_INSEASON_AS_OF,
    FixtureSeason,
    PlayerFacts,
    build_fixture_season,
)
from ffdraft.quality import QualityGate, check_source_freshness
from ffdraft.quality.forbidden import (
    audit_intrinsic_feature_names,
    audit_intrinsic_source_lineage,
)
from ffdraft.quality.thresholds import MARKET_SOURCE_MAX_AGE
from ffdraft.retention import snapshot_key
from ffdraft.scoring.horizon import fantasy_horizon
from ffdraft.season.state import SEASON_STATE_RULE_VERSION
from ffdraft.signals import (
    EXPECTED_POINTS_STATEMENT,
    MATCHUP_RULE_VERSION,
    SPORTSBOOK_CONTEXT_STATEMENT,
    USAGE_RULE,
)
from ffdraft.signals.actuals import SeasonActualsResult, build_season_actuals
from ffdraft.sources import (
    SLEEPER_SOURCE_ID,
    NflverseDepthChartAdapter,
    NflversePlayerIdsAdapter,
    NflverseRosterAdapter,
    SleeperPlayerAdapter,
)
from ffdraft.sources.ffc import FFC_SOURCE_ID
from ffdraft.sources.market import (
    MFL_SOURCE_ID,
    MflAdpAdapter,
    MflPlayerDirectory,
    MflPlayerDirectoryAdapter,
)
from ffdraft.sources.nflverse import NFLVERSE_SOURCE_ID
from ffdraft.sources.sleeper import TRENDING_FEED_CEILING
from ffdraft.status.build import PlayerStatusResult, build_player_status_records
from ffdraft.status.capture import StatusCapture
from ffdraft.status.employment import (
    EmploymentResult,
    build_identity_registry,
    employment_catalog,
    resolve_employment,
)
from ffdraft.timeutil import isoformat_utc, parse_utc

__all__ = [
    "FIXTURE_IDENTITY_COVERAGE_MINIMUM",
    "FIXTURE_MODEL_VERSION",
    "FIXTURE_SEASON",
    "FixtureInputs",
    "FixturePipelineResult",
    "build_fixture_artifacts",
    "load_fixture_inputs",
    "run_fixture_pipeline",
    "weekly_serve_inputs",
]

#: Stamped into every artifact this module produces. Never promote it.
FIXTURE_MODEL_VERSION = "fixture-stub-0"
FIXTURE_METHODOLOGY_VERSION = "phase1-fixture-0"
FIXTURE_SEASON = 2026
#: Deterministic default so two runs of the fixture pipeline are byte-identical.
FIXTURE_GENERATED_AT = "2026-08-18T12:00:00Z"
FIXTURE_BUILD_ID = "fixture-20260818T120000Z"

#: New tier whenever expected VORP drops by more than this between adjacent fair ranks.
TIER_GAP_THRESHOLD = 15.0
#: The fixture set is *deliberately adversarial*: 16 canonical players carrying two planned
#: identity failures (one bridge disagreement, one priced-but-unrostered prospect), which is
#: a 12.5% miss rate by construction. It therefore cannot - and must not be made to - meet
#: the production launch threshold in :mod:`ffdraft.quality.thresholds`. That constant stays
#: at 95% for the real pipeline; this one exists so the exerciser can run its failure cases
#: without either weakening the production gate or hiding the failures.
FIXTURE_IDENTITY_COVERAGE_MINIMUM = 0.80
FIXTURE_SLEEPER_COVERAGE_MINIMUM = 0.80

_LAUNCH_PRESETS = ("redraft-10", "redraft-12")
_SCORING_PRESET = ScoringPreset.PPR


@dataclass(frozen=True, slots=True)
class _HistoryPlan:
    """A deterministic synthetic capture cadence for one fixture market.

    The fixture has one capture, so its retained history is generated. What it must *not* be
    is generated the same way for both markets: a fixture whose two sources had the same
    history could not tell a consumer reading the wrong one from a consumer reading the right
    one, which is how the second market shipped with no chart at all (ADR-081).
    """

    #: Hours before the fixture snapshot at which this source was "captured", newest last.
    hours: tuple[float, ...]
    #: Picks per day the walk drifts. Different per source, so the two lines differ in shape
    #: as well as in length.
    drift_per_day: float


#: MyFantasyLeague: six daily captures spanning five days. Clears `phase5_trend_v1` — three
#: observation days spanning three days — so the fixture carries a market **with** a slope.
_MFL_HISTORY = _HistoryPlan(hours=(120.0, 96.0, 72.0, 48.0, 24.0, 0.0), drift_per_day=0.25)

#: Fantasy Football Calculator: five captures, two of them on one calendar day, spanning
#: 62 hours. Four observation days — enough — over 2.58 days of span, which is **not**.
#:
#: This is the production state on the day the bug was found: a real retained history whose
#: elapsed span had not yet reached three days. The chart must draw those five observations
#: and the scalar must stay null, and a fixture in which both markets qualified could not
#: express the difference between "no evidence" and "not yet enough elapsed time".
_FFC_HISTORY = _HistoryPlan(hours=(62.0, 55.0, 38.0, 19.0, 0.0), drift_per_day=0.4)

_FIXTURE_HISTORY_PLANS: Mapping[str, _HistoryPlan] = {
    MFL_SOURCE_ID: _MFL_HISTORY,
    FFC_SOURCE_ID: _FFC_HISTORY,
}


def _fixture_history(
    *,
    source_id: str,
    player_id: str,
    cohort_id: str,
    latest_adp: float,
    snapshot_at: datetime,
) -> tuple[list[TrendObservation], TrendResult | None]:
    """One player's synthetic retained walk for one source, and its frozen trend.

    The walk ends **on** the fixture snapshot at the published ADP, so the chart's latest
    reading and the card's ADP readout are the same number by construction — which is what
    the artifact verifier compares. The slope is not fabricated: it comes from the real
    :func:`~ffdraft.market.trend.compute_trends` over these points, so the fixture cannot
    claim a trend the frozen rule would refuse.
    """
    plan = _FIXTURE_HISTORY_PLANS.get(source_id)
    if plan is None:
        return [], None
    # Signed from the player id, so the fixture contains both directions and neither is the
    # one a test happens to look at first.
    rising = sum(ord(char) for char in player_id) % 2 == 0
    step = plan.drift_per_day if rising else -plan.drift_per_day
    observations = [
        TrendObservation(
            player_id=player_id,
            cohort_id=cohort_id,
            observed_at=snapshot_at - timedelta(hours=offset),
            market_adp=max(0.1, round(latest_adp + step * (offset / 24.0), 2)),
        )
        for offset in sorted(plan.hours, reverse=True)
    ]
    trends = compute_trends(observations, now=snapshot_at, cohort_id=cohort_id, rule=TREND_RULE)
    return observations, trends.get(player_id)


@dataclass(frozen=True, slots=True)
class FixtureInputs:
    """Raw fixture payloads, exactly as an adapter would receive them upstream."""

    roster: list[dict[str, Any]]
    player_ids: list[dict[str, Any]]
    sleeper_players: dict[str, dict[str, Any]]
    mfl_directory: list[dict[str, Any]]
    mfl_adp: dict[str, Any]
    depth_snapshot: list[dict[str, Any]]
    depth_weekly: list[dict[str, Any]]
    projection_inputs: dict[str, Any]
    #: The previous season's roster, identity only (ADR-102): it carries the fixture's
    #: unsigned and Sleeper-only-signed players, whom the current roster does not list.
    prior_roster: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class FixturePipelineResult:
    """Everything the pipeline produced, for tests and the CLI to inspect."""

    registry: CanonicalRegistry
    batches: dict[str, SourceBatch] = field(default_factory=dict)
    market_outcomes: list[ResolutionOutcome] = field(default_factory=list)
    sleeper_outcomes: list[ResolutionOutcome] = field(default_factory=list)
    records: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    build_metadata: dict[str, Any] = field(default_factory=dict)
    #: The in-season bundle's own metadata, written to its own file (roadmap 12.5).
    ros_build_metadata: dict[str, Any] = field(default_factory=dict)
    gate: QualityGate = field(default_factory=QualityGate)
    written: list[Path] = field(default_factory=list)

    @property
    def resolution_frame(self) -> pl.DataFrame:
        return outcomes_to_frame([*self.market_outcomes, *self.sleeper_outcomes])


def load_fixture_inputs(directory: Path) -> FixtureInputs:
    """Read the committed fixture payloads."""

    def read(name: str) -> Any:
        return json.loads((directory / name).read_text(encoding="utf-8"))

    return FixtureInputs(
        roster=read("nflverse_rosters.json"),
        player_ids=read("nflverse_ff_playerids.json"),
        sleeper_players=read("sleeper_players.json"),
        mfl_directory=read("mfl_players.json"),
        mfl_adp=read("mfl_adp.json"),
        depth_snapshot=read("nflverse_depth_charts_2026.json"),
        depth_weekly=read("nflverse_depth_charts_2024.json"),
        projection_inputs=read("expected_points.json"),
        prior_roster=(
            read("nflverse_rosters_2025.json")
            if (directory / "nflverse_rosters_2025.json").is_file()
            else []
        ),
    )


def run_fixture_pipeline(
    inputs: FixtureInputs,
    *,
    config: AppConfig | None = None,
    generated_at: datetime | None = None,
    build_id: str = FIXTURE_BUILD_ID,
    git_sha: str | None = None,
    aliases: AliasMap | None = None,
) -> FixturePipelineResult:
    """Run every stage in memory and return the records plus the quality gate."""
    app = config or load_app_config()
    now = generated_at or parse_utc(FIXTURE_GENERATED_AT)
    gate = QualityGate()

    # -- 1. adapters -------------------------------------------------------------------
    batches: dict[str, SourceBatch] = {}

    roster_adapter = NflverseRosterAdapter()
    gate.extend(roster_adapter.check_source_schema(inputs.roster))
    roster_batch = roster_adapter.normalize(inputs.roster, season=FIXTURE_SEASON, retrieved_at=now)
    gate.extend(roster_adapter.validate_raw(roster_batch).checks)
    batches["nflverse_rosters"] = roster_batch

    ids_adapter = NflversePlayerIdsAdapter()
    gate.extend(ids_adapter.check_source_schema(inputs.player_ids))
    ids_batch = ids_adapter.normalize(inputs.player_ids, retrieved_at=now)
    gate.extend(ids_adapter.validate_raw(ids_batch).checks)
    batches["nflverse_ff_playerids"] = ids_batch

    depth_adapter = NflverseDepthChartAdapter(season=FIXTURE_SEASON)
    gate.extend(depth_adapter.check_source_schema(inputs.depth_snapshot))
    depth_batch = depth_adapter.normalize(inputs.depth_snapshot, retrieved_at=now)
    gate.extend(depth_adapter.validate_raw(depth_batch).checks)
    batches["nflverse_depth_charts"] = depth_batch

    sleeper_adapter = SleeperPlayerAdapter()
    sleeper_batch = sleeper_adapter.normalize(inputs.sleeper_players, retrieved_at=now)
    gate.extend(sleeper_adapter.validate_raw(sleeper_batch).checks)
    batches["sleeper_players"] = sleeper_batch

    directory_adapter = MflPlayerDirectoryAdapter()
    gate.extend(directory_adapter.check_source_schema(inputs.mfl_directory))
    directory_batch = directory_adapter.normalize(inputs.mfl_directory, retrieved_at=now)
    gate.extend(directory_adapter.validate_raw(directory_batch).checks)
    directory = MflPlayerDirectory(frame=directory_batch.frame)
    batches["mfl_players"] = directory_batch

    # The fixture prices one cohort: the unfiltered aggregate, which is what ADR-012 calls
    # the widest reliable cohort. It is approximate for every preset, and the assignment
    # below says so rather than the quote rows claiming a preset they do not describe.
    cohort = widest_cohort()
    assignment = CohortAssignment(
        scoring_preset=str(_SCORING_PRESET),
        league_size=app.league.default_preset.teams,
        cohort=cohort,
        exact=False,
        sufficient=True,
        reason="the fixture prices one cohort; sufficiency is not measured here",
    )
    adp_adapter = MflAdpAdapter()
    adp_rows = inputs.mfl_adp["adp"]["player"]
    gate.extend(adp_adapter.check_source_schema(adp_rows))
    market_batch = adp_adapter.normalize(
        inputs.mfl_adp,
        season=FIXTURE_SEASON,
        cohort=cohort,
        directory=directory,
        retrieved_at=now,
    )
    gate.extend(adp_adapter.validate_raw(market_batch).checks)
    gate.extend(
        check_source_freshness(
            market_batch.metadata.retrieved_at_utc,
            now=now,
            max_age=MARKET_SOURCE_MAX_AGE,
            source_id=market_batch.source_id,
            stage="sources",
        ),
    )
    batches["mfl_adp"] = market_batch

    # -- 2. canonical identity ---------------------------------------------------------
    registry = build_registry(roster_batch.frame, player_ids=ids_batch.frame)
    gate.extend(registry.checks)

    espn_by_mfl = _mapping(directory_batch.frame, "mfl_id", "espn_id")
    gsis_by_mfl = _mapping(ids_batch.frame, "mfl_id", "gsis_id")
    names_by_mfl = _mapping(directory_batch.frame, "mfl_id", "name")

    market_outcomes = resolve_market_quotes(
        market_batch.frame,
        registry=registry,
        espn_by_mfl_id=espn_by_mfl,
        gsis_by_mfl_id=gsis_by_mfl,
        names_by_mfl_id=names_by_mfl,
        aliases=aliases or AliasMap.empty(),
        source_id=market_batch.source_id,
    )
    market_summary = summarize(market_outcomes, source_id=market_batch.source_id)
    gate.extend(
        coverage_checks(
            market_summary,
            minimum_coverage=FIXTURE_IDENTITY_COVERAGE_MINIMUM,
            stage="identity.market",
            # Ambiguity is fatal for *published* output; at the resolution stage it is the
            # expected, correct response to a conflicting fixture, and it is excluded below.
            ambiguous_severity=Severity.WARNING,
        ),
    )

    sleeper_outcomes = resolve_sleeper_status(
        sleeper_batch.frame,
        registry=registry,
        source_id=sleeper_batch.source_id,
        positions=CORE_POSITIONS,
    )
    sleeper_summary = summarize(sleeper_outcomes, source_id=sleeper_batch.source_id)
    gate.extend(
        coverage_checks(
            sleeper_summary,
            minimum_coverage=FIXTURE_SLEEPER_COVERAGE_MINIMUM,
            stage="identity.sleeper",
            ambiguous_severity=Severity.WARNING,
        ),
    )

    # -- 3. the intrinsic boundary -----------------------------------------------------
    # The stub consumes only football inputs. Auditing that here means the boundary is
    # checked by the build, not only by review (ADR-002, docs/TEST_STRATEGY.md 2.5).
    intrinsic_features = ("expected_points", "position", "team", "years_exp", "rookie_season")
    gate.extend(audit_intrinsic_feature_names(intrinsic_features))
    gate.extend(
        audit_intrinsic_source_lineage(
            {name: ["nflreadpy"] for name in intrinsic_features},
            registry=app.registry,
            stage="intrinsic.fixture_stub",
        ),
    )

    # -- 4. deterministic stub valuation and serialization -----------------------------
    projections = _projection_records(
        inputs.projection_inputs,
        registry=registry,
        build_id=build_id,
        generated_at=now,
    )
    tiers: list[dict[str, Any]] = []
    for preset_id in _LAUNCH_PRESETS:
        tiers.extend(
            _tier_records(
                inputs.projection_inputs,
                registry=registry,
                preset=app.league.preset(preset_id),
                build_id=build_id,
            ),
        )
    market_records = _market_snapshot_records(
        market_batch,
        outcomes=market_outcomes,
        assignment=assignment,
    )
    arbitrage = _arbitrage_records(
        tiers,
        market_batch=market_batch,
        outcomes=market_outcomes,
        assignment=assignment,
        build_id=build_id,
        snapshot_at=now,
    )
    trend_series = _trend_series_records(arbitrage, build_id=build_id, snapshot_at=now)

    published_players = [str(row["player_id"]) for row in tiers]
    # ADR-102: the annotation side identifies players from this season's roster and last
    # season's (identity only), and reads current employment from the roster, then Sleeper.
    prior_frame = (
        NflverseRosterAdapter()
        .normalize(inputs.prior_roster, season=FIXTURE_SEASON - 1, retrieved_at=now)
        .frame
        if inputs.prior_roster
        else None
    )
    identity = build_identity_registry(roster_batch.frame, [prior_frame])
    status_capture = _status_capture(sleeper_batch, generated_at=now)
    employment = resolve_employment(
        registry=identity,
        current_roster=roster_batch.frame,
        capture=status_capture,
        as_of=now,
    )
    gate.add(employment.check(stage="fixture.employment"))
    status = _player_status_records(
        registry=identity,
        roster=roster_batch.frame,
        capture=status_capture,
        build_id=build_id,
        generated_at=now,
        published=[*published_players, *employment_catalog(employment)],
        gate=gate,
        employment=employment,
    )
    # The fixture registry deliberately holds a player the crosswalk cannot bridge, so the
    # artifact ships with a hole in it and the card's no-portrait path is exercised by the
    # default fixture rather than only by a unit test (ADR-087). The crosswalk is production's:
    # the annotation-side identity registry (this season's roster plus last season's, ADR-102).
    # This is the set the draft build writes over its own board; production's in-season build
    # rewrites it over every card surface, which the fixture does below once they all exist.
    portrait_crosswalk = crosswalk_from_registry(identity)
    draft_headshots = build_player_headshot_records(
        crosswalk=portrait_crosswalk,
        population=portrait_population({"tiers": tiers}),
        build_id=build_id,
    )

    # The in-season half reads one synthetic season of weekly rows (ADR-091): the signal
    # layer is built from them through the real builders, and the rest-of-season fixture's
    # to-date fields are read off the same rows, so a card's weekly bars sum to the points
    # to date printed beside them.
    season = _fixture_season(tiers, app)
    ros_tiers = _ros_tier_records(tiers, build_id=build_id, facts=season.facts)
    opportunity = _opportunity_records(
        ros_tiers,
        build_id=build_id,
        facts=season.facts,
        employment=employment,
        identity=identity,
    )
    behavior_series = _behavior_series_records(opportunity, build_id=build_id)
    espn = _espn_ownership_layer(opportunity, identity=identity, build_id=build_id)
    gate.extend(espn.checks)
    usage, matchups = _signal_records(opportunity, season=season, app=app, build_id=build_id)
    weekly, weekly_block, weekly_context = _weekly_records(
        opportunity,
        usage,
        season=season,
        app=app,
        build_id=build_id,
    )

    records = {
        "projections": projections,
        "tiers": tiers,
        "arbitrage": arbitrage,
        "market_trend_series": trend_series,
        "market_snapshot": market_records,
        "player_status": status.records,
        "ros_tiers": ros_tiers,
        "inseason_opportunity": opportunity,
        "behavior_trend_series": behavior_series,
        "player_usage": usage,
        "team_matchups": matchups,
        "weekly_projections": weekly,
        "weekly_context": weekly_context,
    }
    if espn.latest:
        records["espn_ownership"] = espn.latest
    if espn.series:
        records["espn_ownership_series"] = espn.series
    # ADR-105: the real builder over the same synthetic rows, so the actuals agree with the
    # points to date the boards print and with every week the card draws.
    actuals = _season_actuals(records, season=season, app=app, identity=identity, build_id=build_id)
    gate.extend(actuals.checks)
    if actuals.records:
        records["season_actuals"] = actuals.records
    # ADR-113: recent windows and breakout categories over the same rows and population.
    recent = _recent_form(
        records,
        season=season,
        app=app,
        identity=identity,
        actuals=actuals,
        build_id=build_id,
    )
    gate.extend(recent.checks)
    if recent.records:
        records["recent_form"] = recent.records
    # ADR-107: the real builder over synthetic play-by-play, Next Gen Stats and combine
    # testers derived from the same rows, so every state the card draws is in the fixture.
    skill_tree = _skill_tree(records, season=season, identity=identity, build_id=build_id)
    gate.extend(skill_tree.checks)
    if skill_tree.records:
        records["player_skill_tree"] = skill_tree.records
        records["skill_tree_definitions"] = skill_tree.definitions
    # ADR-116: the production story builder over every in-season record above.
    insights = _insights(records, season=season, app=app, build_id=build_id, generated_at=now)
    gate.extend(insights.checks)
    if insights.records:
        records["insights"] = insights.records
    # ADR-118: the production grader over the same synthetic season.
    records["scorecard"] = _scorecard(records, season=season, app=app, build_id=build_id)
    # Portraits over every card surface (`portrait_population_v1`), as the in-season build
    # writes them: the off-roster players the Opportunity Board and the season actuals name
    # (last season's roster identifies them) get the picture the tier board never asked for.
    headshots = build_player_headshot_records(
        crosswalk=portrait_crosswalk,
        population=portrait_population(records),
        build_id=build_id,
        gate=gate,
    )
    records["player_headshots"] = headshots.records
    gate.extend(_published_identity_checks(records, market_outcomes))

    metadata = _build_metadata(
        app,
        batches=batches,
        gate=gate,
        build_id=build_id,
        generated_at=now,
        git_sha=git_sha or _git_sha(),
        presets=_LAUNCH_PRESETS,
        status=status,
        # The draft-time set, as production's draft build describes it; the in-season block in
        # `ros_build_metadata` describes the file this build publishes.
        headshots=draft_headshots,
        market={
            "source_id": market_batch.source_id,
            "snapshot_key": snapshot_key(now),
            "snapshot_at_utc": isoformat_utc(now),
            "source_as_of_utc": None,
            "cohort_rule_version": COHORT_RULE_VERSION,
            "confidence_rubric_version": ARBITRAGE_CONFIDENCE_VERSION,
            "trend_rule_version": TREND_RULE.version,
            "trend_available": False,
            "assignments": [
                {
                    "scoring_preset": assignment.scoring_preset,
                    "league_size": assignment.league_size,
                    "cohort_id": assignment.cohort.cohort_id,
                    "exact": assignment.exact,
                    "sufficient": assignment.sufficient,
                    "source_format_detail": assignment.source_format_detail,
                },
            ],
        },
    )

    return FixturePipelineResult(
        registry=registry,
        batches=batches,
        market_outcomes=market_outcomes,
        sleeper_outcomes=sleeper_outcomes,
        records=records,
        build_metadata=metadata,
        ros_build_metadata=_ros_build_metadata(
            app,
            ros_tiers=ros_tiers,
            opportunity=opportunity,
            usage=usage,
            matchups=matchups,
            weekly=weekly_block,
            season_actuals=actuals.metadata,
            recent_form=recent.metadata,
            skill_tree=skill_tree.metadata,
            espn_ownership=espn.metadata,
            insights=insights.metadata,
            player_headshots=headshots.summary(),
            build_id=build_id,
            generated_at=now,
            git_sha=git_sha or _git_sha(),
        ),
        gate=gate,
    )


def build_fixture_artifacts(
    *,
    fixture_dir: Path,
    out_dir: Path,
    config: AppConfig | None = None,
    generated_at: datetime | None = None,
    build_id: str = FIXTURE_BUILD_ID,
    git_sha: str | None = None,
) -> FixturePipelineResult:
    """Run the pipeline and write validated artifacts into ``out_dir``."""
    inputs = load_fixture_inputs(fixture_dir)
    result = run_fixture_pipeline(
        inputs,
        config=config,
        generated_at=generated_at,
        build_id=build_id,
        git_sha=git_sha,
    )
    now = generated_at or parse_utc(FIXTURE_GENERATED_AT)

    written: list[Path] = []
    actuals = actuals_index(result.records.get("season_actuals", ()))
    for artifact, records in result.records.items():
        paths, checks = write_artifact(
            artifact,
            records,
            out_dir=out_dir,
            build_id=build_id,
            generated_at=now,
            arbitrage_mode=(
                result.build_metadata["arbitrage_mode"] if artifact == "arbitrage" else None
            ),
            actuals=actuals,
        )
        result.gate.extend(checks)
        written.extend(paths)

    # The gate summary has to reflect everything decided before it is serialized.
    result.build_metadata["quality_gate"] = result.gate.summary()
    result.build_metadata["warnings"] = result.gate.warning_messages()
    paths, checks = write_build_metadata(result.build_metadata, out_dir=out_dir)
    result.gate.extend(checks)
    written.extend(paths)

    result.ros_build_metadata["quality_gate"] = result.gate.summary()
    result.ros_build_metadata["warnings"] = result.gate.warning_messages()
    paths, checks = write_json_artifact(
        result.ros_build_metadata,
        path=out_dir / ROS_BUILD_METADATA_FILENAME,
        schema_name="ros_build_metadata",
    )
    result.gate.extend(checks)
    written.extend(paths)

    # Written means packaged (ADR-098): the site reads only the manifest and the files it
    # names, so a directory of artifacts without its served layout is not a site. Packaged
    # before the directory is validated, so the validator also proves the layout exact.
    if result.gate.passed:
        layout = package_serving(out_dir)
        written.extend(out_dir / path for path in sorted(layout.files))
        written.append(out_dir / MANIFEST_FILENAME)
    result.gate.extend(validate_artifact_directory(out_dir, require_serving=True).checks)
    result.written = written
    return result


# --------------------------------------------------------------------------------------
# Stub valuation. Replaced by Phases 4 and 5 - see the module docstring.
# --------------------------------------------------------------------------------------


def _projection_records(
    projection_inputs: Mapping[str, Any],
    *,
    registry: CanonicalRegistry,
    build_id: str,
    generated_at: datetime,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for player_id, player, values in _fixture_players(projection_inputs, registry):
        records.append(
            {
                "schema_version": ARTIFACT_SCHEMA_VERSION,
                "build_id": build_id,
                "model_version": FIXTURE_MODEL_VERSION,
                "season": FIXTURE_SEASON,
                "as_of_utc": isoformat_utc(generated_at),
                "player_id": player_id,
                "display_name": player.display_name,
                "team": player.team,
                "position": str(player.position),
                "scoring_preset": str(_SCORING_PRESET),
                "expected_points": values["expected_points"],
                "p10_points": values["p10_points"],
                "p25_points": values["p25_points"],
                "p50_points": values["p50_points"],
                "p75_points": values["p75_points"],
                "p90_points": values["p90_points"],
                "uncertainty_points": round(
                    (values["p90_points"] - values["p10_points"]) / 2.0,
                    2,
                ),
                "expected_games": values.get("expected_games"),
                "quality_flags": _player_flags(player),
            },
        )
    return records


@dataclass(frozen=True, slots=True)
class _ScoredPlayer:
    """One player's stub valuation, before ranking. Typed so the sort keys are checkable."""

    player_id: str
    player: CanonicalPlayer
    values: Mapping[str, float]
    expected_vorp: float
    vorp_quantiles: Mapping[str, float]

    @property
    def p50_points(self) -> float:
        return float(self.values["p50_points"])

    @property
    def spread(self) -> float:
        return float(self.values["p90_points"]) - float(self.values["p10_points"])


def _tier_records(
    projection_inputs: Mapping[str, Any],
    *,
    registry: CanonicalRegistry,
    preset: LeaguePreset,
    build_id: str,
) -> list[dict[str, Any]]:
    pool = list(_fixture_players(projection_inputs, registry))
    replacement = _replacement_points(pool, preset)

    scored = [
        _ScoredPlayer(
            player_id=player_id,
            player=player,
            values=values,
            expected_vorp=round(values["expected_points"] - replacement[player.position], 2),
            vorp_quantiles={
                f"{quantile}_vorp": round(
                    values[f"{quantile}_points"] - replacement[player.position],
                    2,
                )
                for quantile in ("p10", "p25", "p50", "p75", "p90")
            },
        )
        for player_id, player, values in pool
    ]

    # Documented tie-break (docs/DATA_CONTRACTS.md section 7): VORP, then P50 points, then
    # lower uncertainty, then a stable id. Deterministic at every step.
    scored.sort(key=lambda row: (-row.expected_vorp, -row.p50_points, row.spread, row.player_id))

    position_counts: dict[Position, int] = {}
    records: list[dict[str, Any]] = []
    tier_ordinal = 0
    previous_vorp: float | None = None
    for index, row in enumerate(scored, start=1):
        if previous_vorp is not None and (previous_vorp - row.expected_vorp) > TIER_GAP_THRESHOLD:
            tier_ordinal += 1
        previous_vorp = row.expected_vorp
        player = row.player
        position_counts[player.position] = position_counts.get(player.position, 0) + 1
        records.append(
            {
                "schema_version": ARTIFACT_SCHEMA_VERSION,
                "build_id": build_id,
                "league_preset_id": preset.preset_id,
                "scoring_preset": str(_SCORING_PRESET),
                "player_id": row.player_id,
                "display_name": player.display_name,
                "team": player.team,
                "position": str(player.position),
                "fair_rank": index,
                "position_rank": position_counts[player.position],
                "tier_ordinal": tier_ordinal,
                "tier_label": f"Tier {tier_ordinal + 1}",
                "expected_vorp": row.expected_vorp,
                **row.vorp_quantiles,
                "expected_points": row.values["expected_points"],
                "uncertainty": round(row.spread / 2.0, 2),
                "quality_flags": _player_flags(player),
            },
        )
    return records


# --------------------------------------------------------------------------------------
# The in-season fixture bundle.
#
# A stub in exactly the sense the rest of this module is: it derives a rest-of-season shape
# from the fixture's own tier rows rather than running `intrinsic-ros-v1`, because what these
# fixtures exist to exercise is the *contract* - the schemas, the CSV projection, the
# validators, the cross-artifact firewall check and every frontend consumer - without a
# network, a model artifact or a season.
#
# Three shapes are deliberately present, because each one is a case that only misbehaves in
# production: a long-absence row carrying the full ADR-076 disclosure fields, a player
# surfaced from beyond the tier depth with no tier and a declared reason, and an opportunity
# row whose intrinsic columns are copied byte-for-byte from the rest-of-season row so the
# firewall check has something true to verify.
# --------------------------------------------------------------------------------------

#: The fixture's cutoff week. Late enough that a three-week absence is expressible.
FIXTURE_THROUGH_WEEK = 8

#: The fixture's behaviour window, mirroring the production request.
FIXTURE_BEHAVIOR_LOOKBACK_HOURS = 24


def _ros_tier_records(
    tiers: Sequence[Mapping[str, Any]],
    *,
    build_id: str,
    facts: Mapping[str, PlayerFacts],
) -> list[dict[str, Any]]:
    """A rest-of-season shape derived from the fixture tier rows.

    The remaining-season quantities are the season ones scaled by the share of the horizon
    that is left, which is arithmetic rather than a model — and that is the point: this
    exercises the contract, and `intrinsic-ros-v1` is exercised by the real build.

    The to-date fields — games, points, weeks since the last game, the long-absence flag —
    are read off the fixture's synthetic weekly rows (:mod:`ffdraft.pipeline.fixture_season`)
    by the definitions the real build uses. Until ADR-091 they were a function of each row's
    *index*, which gave ten players a long absence in one league preset and not the other; a
    player's appearances are a fact about the player, and are one fact on every block now.
    """
    from ffdraft.pipeline.ros import LONG_ABSENCE_MIN_CONSECUTIVE_WEEKS

    horizon = fantasy_horizon(FIXTURE_SEASON)
    remaining_weeks = horizon.last_week - FIXTURE_THROUGH_WEEK
    share = remaining_weeks / horizon.week_count

    records: list[dict[str, Any]] = []
    for row in tiers:
        fact = facts[str(row["player_id"])]
        weeks_since = fact.weeks_since_last_game(FIXTURE_THROUGH_WEEK)
        absent = fact.games > 0 and weeks_since >= LONG_ABSENCE_MIN_CONSECUTIVE_WEEKS
        played = float(fact.games)
        points_to_date = fact.points[str(row["scoring_preset"])]
        scale = round(share, 4)
        records.append(
            {
                "schema_version": ARTIFACT_SCHEMA_VERSION,
                "build_id": build_id,
                "season": FIXTURE_SEASON,
                "through_week": FIXTURE_THROUGH_WEEK,
                "league_preset_id": row["league_preset_id"],
                "scoring_preset": row["scoring_preset"],
                "player_id": row["player_id"],
                "display_name": row["display_name"],
                "team": row["team"],
                "position": row["position"],
                "ros_fair_rank": row["fair_rank"],
                "ros_position_rank": row["position_rank"],
                "ros_tier": row["tier_ordinal"],
                "ros_tier_label": row["tier_label"],
                "ros_expected_vorp": round(float(row["expected_vorp"]) * scale, 4),
                "ros_vorp_p10": round(float(row["p10_vorp"]) * scale, 4),
                "ros_vorp_p25": round(float(row["p25_vorp"]) * scale, 4),
                "ros_vorp_p50": round(float(row["p50_vorp"]) * scale, 4),
                "ros_vorp_p75": round(float(row["p75_vorp"]) * scale, 4),
                "ros_vorp_p90": round(float(row["p90_vorp"]) * scale, 4),
                "ros_expected_points": round(float(row["expected_points"]) * scale, 4),
                "ros_points_p10": round(float(row["expected_points"]) * scale * 0.7, 4),
                "ros_points_p50": round(float(row["expected_points"]) * scale, 4),
                "ros_points_p90": round(float(row["expected_points"]) * scale * 1.3, 4),
                "ros_expected_games": round(remaining_weeks * (0.6 if absent else 0.9), 4),
                "ros_uncertainty": round(float(row["uncertainty"]) * scale, 4),
                "remaining_horizon_weeks": remaining_weeks,
                "team_remaining_scheduled_games": float(remaining_weeks - 1),
                "preseason_fair_rank": int(row["fair_rank"]),
                "fair_rank_change": 0,
                "games_played_to_date": played,
                "points_to_date": points_to_date,
                "points_per_game_to_date": (
                    round(points_to_date / played, 4) if played > 0 else None
                ),
                "weeks_since_last_game": weeks_since,
                "consecutive_weeks_missed": weeks_since,
                "has_played_this_season": played > 0,
                "long_absence": absent,
                "in_preseason_universe": True,
                "current_status": None,
                "outside_tier_board": False,
                "surface_reasons": [str(SurfaceReason.INTRINSIC_TOP_TIER_DEPTH)],
                "quality_flags": (["long_absence"] if absent else []),
            },
        )
    return records


def _opportunity_records(
    ros_tiers: Sequence[Mapping[str, Any]],
    *,
    build_id: str,
    facts: Mapping[str, PlayerFacts],
    employment: EmploymentResult | None = None,
    identity: CanonicalRegistry | None = None,
) -> list[dict[str, Any]]:
    """The opportunity rows, with every intrinsic column copied rather than recomputed.

    One synthetic surfaced player per block, exactly as the draft fixture rescues one: a row
    the tier board does not publish, carrying a fair rank, a declared in-season surface
    reason and **no tier**. That is the shape the cross-artifact firewall check has to
    tolerate, and the shape a fabricated tier would break.
    """
    records: list[dict[str, Any]] = []
    blocks = sorted({(str(r["league_preset_id"]), str(r["scoring_preset"])) for r in ros_tiers})
    for index, row in enumerate(ros_tiers):
        records.append(
            {
                "schema_version": record_schema_version("inseason_opportunity_record"),
                "build_id": build_id,
                "season": FIXTURE_SEASON,
                "through_week": FIXTURE_THROUGH_WEEK,
                "league_preset_id": row["league_preset_id"],
                "scoring_preset": row["scoring_preset"],
                "player_id": row["player_id"],
                "display_name": row["display_name"],
                "team": row["team"],
                "position": row["position"],
                # Copied, never recomputed. The firewall check compares these to the board.
                "ros_fair_rank": row["ros_fair_rank"],
                "ros_position_rank": row["ros_position_rank"],
                "ros_expected_vorp": row["ros_expected_vorp"],
                "ros_vorp_p50": row["ros_vorp_p50"],
                "ros_expected_points": row["ros_expected_points"],
                "ros_expected_games": row["ros_expected_games"],
                "ros_uncertainty": row["ros_uncertainty"],
                "ros_tier": row["ros_tier"],
                "behavior_source_id": SLEEPER_SOURCE_ID,
                "behavior_available": True,
                "behavior_snapshot_at_utc": FIXTURE_GENERATED_AT,
                "behavior_lookback_hours": FIXTURE_BEHAVIOR_LOOKBACK_HOURS,
                "behavior_request_limit": 100,
                **_fixture_behavior(index),
                "long_absence": row["long_absence"],
                "weeks_since_last_game": row["weeks_since_last_game"],
                "games_played_to_date": row["games_played_to_date"],
                "snap_share_last3": facts[str(row["player_id"])].snap_share_last3,
                "target_share_last3": facts[str(row["player_id"])].target_share_last3,
                "current_status": row["current_status"],
                "outside_tier_board": False,
                "surface_reasons": [str(SurfaceReason.INTRINSIC_TOP_TIER_DEPTH)],
                "quality_flags": list(row["quality_flags"]),
                **_employment_fields(employment, str(row["player_id"])),
            },
        )

    for preset_id, scoring in blocks:
        block = [r for r in ros_tiers if str(r["league_preset_id"]) == preset_id]
        if not block:
            continue
        anchor = min(block, key=lambda r: int(r["ros_fair_rank"]))
        deepest = max(int(r["ros_fair_rank"]) for r in block)
        surfaced = facts[f"{anchor['player_id']}-surfaced"]
        # The surfaced row goes through the production copy rule, from a board row shaped
        # exactly like the one `build_ros_board_records` writes: below the depth, so below
        # every published median, with his own interval (ADR-097). Before this, the fixture
        # hand-wrote 0.0 for his value and uncertainty — the same invention production made.
        values = surfaced_values(
            f"{anchor['player_id']}-surfaced",
            {
                "position_rank": int(anchor["ros_position_rank"]) + 40,
                "expected_vorp": round(min(float(r["ros_expected_vorp"]) for r in block) - 6.25, 4),
                "p50_vorp": round(min(float(r["ros_vorp_p50"]) for r in block) - 6.0, 4),
                "expected_points": 31.5,
                "expected_games": 4.25,
                "uncertainty": round(float(anchor["ros_uncertainty"]), 4),
            },
        )
        records.append(
            {
                "schema_version": record_schema_version("inseason_opportunity_record"),
                "build_id": build_id,
                "season": FIXTURE_SEASON,
                "through_week": FIXTURE_THROUGH_WEEK,
                "league_preset_id": preset_id,
                "scoring_preset": scoring,
                "player_id": f"{anchor['player_id']}-surfaced",
                "display_name": f"{anchor['display_name']} (surfaced)",
                "team": anchor["team"],
                "position": anchor["position"],
                "ros_fair_rank": deepest + 40,
                **values,
                # No tier: the segmentation never saw him, and inventing one is the exact
                # thing the surface rule refuses to do (ADR-063).
                "ros_tier": None,
                "behavior_source_id": SLEEPER_SOURCE_ID,
                "behavior_available": True,
                "behavior_snapshot_at_utc": FIXTURE_GENERATED_AT,
                "behavior_lookback_hours": FIXTURE_BEHAVIOR_LOOKBACK_HOURS,
                "behavior_request_limit": 100,
                # Surfaced by his adds and outside the drop feed's top 100: the shape of the
                # 2026-10-17 case ADR-114 traced, where drops were published as zero.
                "add_state": "observed",
                "drop_state": "not_in_feed",
                "add_count": 1450,
                "drop_count": None,
                "add_count_max": None,
                "drop_count_max": FIXTURE_DROP_FEED_FLOOR,
                "net_add_count": None,
                "add_rank": 1,
                "drop_rank": None,
                "long_absence": False,
                "weeks_since_last_game": 0.0,
                "games_played_to_date": float(surfaced.games),
                "snap_share_last3": surfaced.snap_share_last3,
                "target_share_last3": surfaced.target_share_last3,
                "current_status": None,
                "outside_tier_board": True,
                "surface_reasons": [str(SurfaceReason.SLEEPER_TRENDING_ADD)],
                "quality_flags": [],
                "employment_status": None,
                "model_coverage": "projected",
            },
        )

    # ADR-102: the fixture's off-roster players, through the production rule and record
    # builder. Darnell Ashby is verified unsigned and Corey Halvorsen signed on Sleeper
    # evidence only; neither has a model output, both clear the trending-add bar, so each
    # block gets one unprojected row per player — identity, club, behaviour, no numbers.
    if employment is not None and identity is not None:
        signals = BehaviorSignals(
            available=True,
            source_id=SLEEPER_SOURCE_ID,
            snapshot_at_utc=parse_utc(FIXTURE_GENERATED_AT),
            lookback_hours=FIXTURE_BEHAVIOR_LOOKBACK_HOURS,
            request_limit=100,
            add_counts=FIXTURE_OFF_ROSTER_ADDS,
            drop_counts=FIXTURE_OFF_ROSTER_DROPS,
            add_ranks={
                player_id: rank for rank, player_id in enumerate(FIXTURE_OFF_ROSTER_ADDS, 1)
            },
            drop_ranks={
                player_id: rank for rank, player_id in enumerate(FIXTURE_OFF_ROSTER_DROPS, 1)
            },
            add_available=True,
            drop_available=True,
            add_floor=FIXTURE_ADD_FEED_FLOOR,
            drop_floor=FIXTURE_DROP_FEED_FLOOR,
            reachable=frozenset(FIXTURE_OFF_ROSTER_ADDS),
        )
        catalog = {
            player_id: {"display_name": player.display_name, "position": str(player.position)}
            for player_id, player in identity.players.items()
        }
        for preset_id, scoring in blocks:
            on_board = {
                str(r["player_id"])
                for r in records
                if r["league_preset_id"] == preset_id and r["scoring_preset"] == scoring
            }
            for player_id in unprojected_candidates(
                employment=employment.readings,
                catalog=catalog,
                signals=signals,
                on_board=on_board,
            ):
                records.append(
                    unprojected_record(
                        player_id=player_id,
                        entry=catalog[player_id],
                        reading=employment.readings[player_id],
                        signals=signals,
                        build_id=build_id,
                        season=FIXTURE_SEASON,
                        through_week=FIXTURE_THROUGH_WEEK,
                        league_preset_id=preset_id,
                        scoring_preset=scoring,
                    ),
                )
    return records


#: The fixture feed's add and drop counts for its off-roster players (ADR-102). Both clear
#: `SURFACE_ADD_COUNT_MINIMUM`; Ashby's are on the scale of a released star's real ones.
FIXTURE_OFF_ROSTER_ADDS: Mapping[str, int] = {"gsis:00-0000020": 2400, "gsis:00-0000021": 950}
#: Halvorsen is outside the drop feed's top 100 (ADR-114): an unknown drop count, not a zero.
FIXTURE_OFF_ROSTER_DROPS: Mapping[str, int] = {"gsis:00-0000020": 35}

#: Each fixture feed's smallest count (ADR-114). The feeds also carry players off this board,
#: which is why a floor sits below every board player's observed count rather than at one.
FIXTURE_ADD_FEED_FLOOR = 60
FIXTURE_DROP_FEED_FLOOR = 4


def _fixture_behavior(index: int) -> dict[str, Any]:
    """One board row's behaviour columns, covering every per-side state ADR-114 publishes.

    Most real board players are in neither top-100 feed and many are in exactly one, so the
    fixture's deep rows are in neither, and the top of the board mixes both-observed rows
    with each one-sided case and a player the feed cannot reach.
    """
    adds = 900 - index * 37
    drops = 120 - index * 5
    if index >= 24:
        add_state, drop_state = "not_in_feed", "not_in_feed"
    elif index == 7:
        add_state, drop_state = "no_sleeper_id", "no_sleeper_id"
    elif index % 6 == 3:
        add_state, drop_state = "observed", "not_in_feed"
    elif index % 6 == 5:
        add_state, drop_state = "not_in_feed", "observed"
    else:
        add_state, drop_state = "observed", "observed"
    add_count = adds if add_state == "observed" else None
    drop_count = drops if drop_state == "observed" else None
    return {
        "add_state": add_state,
        "drop_state": drop_state,
        "add_count": add_count,
        "drop_count": drop_count,
        "add_count_max": FIXTURE_ADD_FEED_FLOOR if add_state == "not_in_feed" else None,
        "drop_count_max": FIXTURE_DROP_FEED_FLOOR if drop_state == "not_in_feed" else None,
        "net_add_count": (
            None if add_count is None or drop_count is None else add_count - drop_count
        ),
        "add_rank": index + 1 if add_count is not None else None,
        "drop_rank": index + 1 if drop_count is not None else None,
    }


def _employment_fields(employment: EmploymentResult | None, player_id: str) -> dict[str, Any]:
    reading = employment.get(player_id) if employment is not None else None
    return {
        "employment_status": None if reading is None else str(reading.status),
        "model_coverage": "projected",
    }


#: Hours before the fixture's anchor at which the window retained a snapshot, oldest first.
#:
#: **Production's cadence rather than a tidy one, and that is the whole point.** A snapshot is
#: one `daily-refresh` run, not one day. The schedule fires once most mornings and a second
#: time on Tuesdays, and any day somebody re-runs the workflow contributes however many runs
#: they clicked. These fifteen offsets are `daily-refresh`'s own run history for the week
#: ending 2026-09-19, rounded to the hour: a quiet start, five runs inside eight hours on one
#: afternoon of debugging, then a pair most days.
#:
#: Before ADR-090 this was seven evenly spaced days, and the tidiness cost a production
#: failure. Twelve bars is a generous cap for "a week of daily snapshots" and a miserly one
#: for the fifteen a real week held, so the strip silently dropped the three oldest and the
#: pre-deploy check that compares bars with points failed a correct build.
FIXTURE_BEHAVIOR_SNAPSHOT_HOURS = (167, 151, 127, 100, 99, 97, 95, 89, 79, 73, 55, 31, 26, 7, 0)

#: How many retained snapshots the fixture window holds. Read off the cadence rather than
#: stated beside it, so the two cannot drift apart.
FIXTURE_BEHAVIOR_SNAPSHOTS = len(FIXTURE_BEHAVIOR_SNAPSHOT_HOURS)


def _behavior_series_records(
    opportunity: Sequence[Mapping[str, Any]],
    *,
    build_id: str,
) -> list[dict[str, Any]]:
    """The retained behaviour window, as a fixture that expresses its *states* (ADR-089).

    Six instances of one species are recorded in `SESSION_STATE.md` — a fixture that carried
    the shape of a feature and not its states, so a gate passed against a condition
    production reached weeks later. This fixture is built against that list, and every case
    below is one a real window produces on an ordinary day:

    * a **full** series across every retained snapshot, rising;
    * a series that **falls**, so a consumer cannot hard-code a direction;
    * a series with exactly **two** points — the smallest window `behavior_trend_v1` will
      state a direction over, and the case the whole rule exists for;
    * a **single observation**, which must carry no direction at all;
    * a series with a **gap**, where the window held snapshots the player was outside the
      feed's top N for — `sparse_feed_coverage`, and the case where "absent" must not be
      drawn as zero;
    * a board player with **no series whatsoever**, because the feed has never carried him.
      Nothing in the artifact marks this one; it is an absence, and the card has to handle it.

    The newest point of every full-length series is the Opportunity Board's own count at the
    same instant, because the cross-artifact check compares exactly that. A fixture that drew
    a different last bar from the readout beside it would be the defect ADR-081 recorded,
    reproduced in the evidence meant to catch it.
    """
    from ffdraft.artifacts import record_schema_version
    from ffdraft.behavior.trend import (
        BEHAVIOR_TREND_RULE,
        BehaviorObservation,
        behavior_series_records,
        compute_behavior_trends,
    )

    anchor = parse_utc(FIXTURE_GENERATED_AT)
    stamps = [anchor - timedelta(hours=hours) for hours in FIXTURE_BEHAVIOR_SNAPSHOT_HOURS]

    # Behaviour is preset-independent, so one row per player answers for every block. The
    # first block's ordering is deterministic and is what decides which player gets which
    # case, so the fixture is reproducible.
    by_player: dict[str, Mapping[str, Any]] = {}
    for row in opportunity:
        by_player.setdefault(str(row["player_id"]), row)
    players = sorted(by_player)

    #: player index -> which snapshots carry him. Everything not listed gets the full window.
    special: dict[int, list[int]] = {
        1: [13, 14],  # two points: the rule's own minimum
        2: [14],  # one point: no direction anywhere
        3: [0, 1, 2, 12, 13, 14],  # a gap: outside the top N for nine of the fifteen
    }
    #: player index -> whether his count rises or falls across the window.
    falling = {4}
    #: player index -> outside the drop feed on the two oldest snapshots (ADR-114).
    one_sided = {0}
    #: player index -> outside the *add* feed on the five oldest snapshots, inside the drop
    #: feed throughout (ADR-114): his add trend is fitted over a shorter span than the series',
    #: which is what every surface printing that trend must state (the production shape that
    #: `verify:board` first met on 2026-10-22).
    add_late = {5}
    #: The last player on the board is deliberately given no series at all.
    absent = set(players[-1:])

    observations: list[BehaviorObservation] = []
    for index, player_id in enumerate(players):
        if player_id in absent:
            continue
        row = by_player[player_id]
        # ADR-114: a side the board did not observe is not observed on the newest point
        # either, and a player in neither feed today has no newest point at all.
        add_seen = row.get("add_count") is not None
        drop_seen = row.get("drop_count") is not None
        if not (add_seen or drop_seen):
            continue
        final_adds = int(row.get("add_count") or 0)
        final_drops = int(row.get("drop_count") or 0)
        indices = special.get(index, list(range(FIXTURE_BEHAVIOR_SNAPSHOTS)))
        newest = max(indices)
        for position in indices:
            # Walk backwards from the board's own published count, so the series' last point
            # and the readout beside it are one number rather than two.
            #
            # **Per day elapsed, never per snapshot.** An add count drifts with time and not
            # with how often we happened to sample it, so five captures inside one afternoon
            # have to read as one afternoon's drift rather than five days of it. Walking per
            # index would make the fitted slope a function of the capture cadence, which is
            # the confusion this fixture now exists to reproduce rather than to commit.
            elapsed = (stamps[newest] - stamps[position]).total_seconds() / 86400.0
            rate = 40 + (index % 5) * 15
            drift = round(elapsed * rate)
            adds = final_adds + drift if index in falling else final_adds - drift
            drops = final_drops + round(elapsed * 3)
            # One-sided days: a player observed on both sides today was outside the drop
            # feed on two older snapshots, so his add slope has points his net slope lacks.
            older_drop_gap = index in one_sided and position in (0, 1)
            older_add_gap = index in add_late and position < 5
            observations.append(
                BehaviorObservation(
                    player_id=player_id,
                    observed_at=stamps[position],
                    add_count=max(0, adds) if add_seen and not older_add_gap else None,
                    drop_count=(max(0, drops) if drop_seen and not older_drop_gap else None),
                ),
            )

    trends = compute_behavior_trends(
        observations,
        now=anchor,
        snapshot_times=stamps,
        rule=BEHAVIOR_TREND_RULE,
    )
    return behavior_series_records(
        observations,
        trends=trends,
        build_id=build_id,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        behavior_source_id=SLEEPER_SOURCE_ID,
        lookback_hours=FIXTURE_BEHAVIOR_LOOKBACK_HOURS,
        request_limit=100,
        window_days=BEHAVIOR_TREND_RULE.window_days,
        schema_version=record_schema_version("behavior_trend_series"),
        players={str(row["player_id"]) for row in opportunity},
    )


#: ESPN ownership captures, as hours before the fixture's anchor (ADR-112). Roughly daily, as
#: `capture-espn-ownership` retains them, with one missed day (no 122 h capture) so the series
#: carries a real gap; 24.5 h and 170 h qualify as the 1-day and 7-day baselines.
FIXTURE_ESPN_CAPTURE_HOURS = (230.0, 196.0, 170.0, 146.0, 98.0, 74.0, 50.0, 24.5, 1.0)
#: Captures at or after this age read ESPN's current period as the next one: a week rollover.
FIXTURE_ESPN_ROLLOVER_HOURS = 98.0
#: Each player's latest roster share, by sorted index. Boundary values on purpose: exactly
#: 10, 25 and 50 must fail "below 10/25/50%", and 0.0 is a valid reading.
FIXTURE_ESPN_FINAL_ROSTERED = (
    31.0,
    4.2,
    66.5,
    0.0,
    22.4,
    48.9,
    12.0,
    9.99,
    7.1,
    50.0,
    88.6,
    25.0,
    10.0,
    74.99,
    99.1,
    3.3,
    40.2,
    1.5,
    60.0,
)


def _espn_ownership_layer(
    opportunity: Sequence[Mapping[str, Any]],
    *,
    identity: Any,
    build_id: str,
) -> Any:
    """Synthetic retained ESPN captures through the real metric (ADR-112).

    Every state a real window produces, each on a named player (sorted index):

    * ``0`` the documented riser, 18% → 31% over the 7-day baseline, started share rising too;
    * ``1`` **first seen today**: only in the newest capture, so both changes are
      ``no_baseline_reading`` and the series is one point;
    * ``2`` **roster-only**: ESPN never publishes a start share for him (never a zero);
    * ``3`` a valid **0%** reading, rostered and started;
    * ``4`` a **gap**: absent from three captures inside the window, changes still measured;
    * ``5`` **falling**;
    * ``6`` ESPN **publishes nothing** for his (verified) ESPN id;
    * ``7`` an **invalid** newest value (failed validation, so no reading and no change);
    * ``8`` **two points** only: the 1-day change is measured, the 7-day one is not;
    * the surfaced players and the player the crosswalk cannot bridge: **no ESPN id**.
    """
    from ffdraft.ownership.capture import OwnershipCapture
    from ffdraft.ownership.publish import ownership_layer
    from ffdraft.retention import snapshot_key
    from ffdraft.sources.espn import CORE_POSITION_IDS, ESPN_SOURCE_ID

    anchor = parse_utc(FIXTURE_GENERATED_AT)
    by_player: dict[str, Mapping[str, Any]] = {}
    for row in opportunity:
        by_player.setdefault(str(row["player_id"]), row)
    players = sorted(by_player)
    position_ids = {name: number for number, name in CORE_POSITION_IDS.items()}
    newest = len(FIXTURE_ESPN_CAPTURE_HOURS) - 1
    carried: dict[int, set[int]] = {1: {newest}, 4: {0, 1, 2, 6, 7, 8}, 8: {7, 8}}

    captures: list[OwnershipCapture] = []
    for position, hours in enumerate(FIXTURE_ESPN_CAPTURE_HOURS):
        observed = anchor - timedelta(hours=hours)
        rows: list[dict[str, Any]] = []
        for index, player_id in enumerate(players):
            player = identity.players.get(player_id) if identity is not None else None
            espn_id = None if player is None else player.crosswalk.espn_id
            if not espn_id or index == 6:
                continue
            if position not in carried.get(index, set(range(len(FIXTURE_ESPN_CAPTURE_HOURS)))):
                continue
            final = FIXTURE_ESPN_FINAL_ROSTERED[index % len(FIXTURE_ESPN_FINAL_ROSTERED)]
            days = (hours - FIXTURE_ESPN_CAPTURE_HOURS[-1]) / 24.0
            rate = 13.0 / 7.0 if index == 0 else (-0.9 if index == 5 else 0.35 + 0.1 * (index % 4))
            value = 0.0 if index == 3 else round(min(100.0, max(0.0, final - rate * days)), 2)
            rostered: float | None = value
            started: float | None = (
                None if index == 2 else round(value * (0.42 + 0.03 * (index % 5)), 2)
            )
            flags = ""
            if index == 7 and position == newest:
                rostered, started, flags = None, None, "invalid_percent_rostered"
            rows.append(
                {
                    "source_id": ESPN_SOURCE_ID,
                    "external_player_id": str(espn_id),
                    "position_id": position_ids[str(by_player[player_id]["position"])],
                    "full_name": None,
                    "percent_rostered": rostered,
                    "percent_started": started,
                    "espn_percent_change": None,
                    "league_type": 0,
                    "source_updated_at_utc": isoformat_utc(observed - timedelta(minutes=47)),
                    "snapshot_at_utc": isoformat_utc(observed),
                    "quality_flags": flags,
                },
            )
        captures.append(
            OwnershipCapture(
                source_id=ESPN_SOURCE_ID,
                season=FIXTURE_SEASON,
                snapshot_key=snapshot_key(observed),
                observed_at_utc=observed,
                adapter_version="1.0",
                source_policy_version="espn-owner-decision/2026-10-17",
                espn_current_period=(
                    FIXTURE_THROUGH_WEEK + 1
                    if hours < FIXTURE_ESPN_ROLLOVER_HOURS
                    else FIXTURE_THROUGH_WEEK
                ),
                request={"rows_returned": len(rows), "universe_count_header": len(rows)},
                rows=rows,
            ),
        )
    return ownership_layer(
        opportunity_records=opportunity,
        registry=identity,
        store=None,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        build_id=build_id,
        generated_at=anchor,
        captures=captures,
    )


def _in_season_players(tiers: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Every player the in-season fixture describes: the tier rows plus each surfaced one.

    The surfaced player's id is the one `_opportunity_records` mints for its block, read
    here from the same anchor so the two cannot disagree.
    """
    players: dict[str, dict[str, Any]] = {}
    for row in tiers:
        players.setdefault(
            str(row["player_id"]),
            {
                "player_id": str(row["player_id"]),
                "display_name": row["display_name"],
                "position": row["position"],
                "team": row["team"],
            },
        )
    for preset_id in sorted({str(row["league_preset_id"]) for row in tiers}):
        block = [row for row in tiers if str(row["league_preset_id"]) == preset_id]
        anchor = min(block, key=lambda row: int(row["fair_rank"]))
        surfaced = f"{anchor['player_id']}-surfaced"
        players.setdefault(
            surfaced,
            {
                "player_id": surfaced,
                "display_name": f"{anchor['display_name']} (surfaced)",
                "position": anchor["position"],
                "team": anchor["team"],
            },
        )
    return [players[key] for key in sorted(players)]


def _fixture_season(tiers: Sequence[Mapping[str, Any]], app: AppConfig) -> FixtureSeason:
    from ffdraft.scoring.engine import score_weekly_frame

    return build_fixture_season(
        _in_season_players(tiers),
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        scoring_presets=[str(preset) for preset in sorted(app.league.scoring)],
        score=lambda frame: score_weekly_frame(frame, app.league.scoring),
    )


def _season_actuals(
    records: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    season: FixtureSeason,
    app: AppConfig,
    identity: Any,
    build_id: str,
) -> SeasonActualsResult:
    """``season_actuals`` from the fixture season's rows, by the production builder (ADR-105)."""
    from ffdraft.pipeline.ros import season_actuals_inputs

    catalog = {
        player_id: {"display_name": player.display_name, "position": str(player.position)}
        for player_id, player in (identity.players.items() if identity is not None else ())
    }
    positions, names, include = season_actuals_inputs(
        records,
        snapshot_frame=pl.DataFrame(),
        catalog=catalog,
    )
    return build_season_actuals(
        weekly=season.weekly,
        snap_counts=season.snap_counts,
        schedule=season.schedule,
        scoring=app.league.scoring,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        positions=positions,
        names=names,
        include=include,
        build_id=build_id,
        schema_version=record_schema_version("season_actuals_record"),
    )


def _recent_form(
    records: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    season: FixtureSeason,
    app: AppConfig,
    identity: Any,
    actuals: SeasonActualsResult,
    build_id: str,
) -> Any:
    """``recent_form`` (ADR-113) from the fixture season, by the production builder."""
    from ffdraft.pipeline.ros import season_actuals_inputs
    from ffdraft.signals.recent import build_recent_form

    catalog = {
        player_id: {"display_name": player.display_name, "position": str(player.position)}
        for player_id, player in (identity.players.items() if identity is not None else ())
    }
    _, _, include = season_actuals_inputs(records, snapshot_frame=pl.DataFrame(), catalog=catalog)
    return build_recent_form(
        weekly=season.weekly,
        snap_counts=season.snap_counts,
        schedule=season.schedule,
        scoring=app.league.scoring,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        actuals=actuals,
        include=include,
        build_id=build_id,
        schema_version=record_schema_version("recent_form_record"),
    )


def _insights(
    records: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    season: FixtureSeason,
    app: AppConfig,
    build_id: str,
    generated_at: datetime,
) -> Any:
    """``insights`` (ADR-116) from the fixture season, by the production builder.

    The Skill Tree's synthetic plays carry no drive or game columns, so they are given one
    drive per team-game here — enough for the drive reduction the red-zone counts share with
    drive breadth — without changing what the Skill Tree reads.
    """
    from ffdraft.insights import build_insights
    from ffdraft.pipeline.fixture_season import fixture_skill_plays

    plays = fixture_skill_plays(season.weekly, through_week=FIXTURE_THROUGH_WEEK)
    extra = {
        "fixed_drive": pl.lit(1, dtype=pl.Int32),
        "qb_kneel": pl.lit(0.0),
        "qb_spike": pl.lit(0.0),
        "aborted_play": pl.lit(0.0),
        "special_teams_play": pl.lit(0.0),
        "play_deleted": pl.lit(0.0),
    }
    plays = plays.with_columns(
        [expr.alias(name) for name, expr in extra.items() if name not in plays.columns]
        + (
            [
                pl.format("{}_{}_{}", pl.col("season"), pl.col("week"), pl.col("posteam")).alias(
                    "game_id"
                )
            ]
            if "game_id" not in plays.columns
            else []
        ),
    )
    return build_insights(
        weekly=season.weekly,
        snap_counts=season.snap_counts,
        schedule=season.schedule,
        scoring=app.league.scoring,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        records=records,
        plays=plays,
        plays_error=None,
        generated_at=generated_at,
        build_id=build_id,
        schema_version=record_schema_version("insight_story"),
    )


def _scorecard(
    records: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    season: FixtureSeason,
    app: AppConfig,
    build_id: str,
) -> list[dict[str, Any]]:
    """``scorecard`` (ADR-118) from the fixture season, by the production exams and grader.

    The draft board and ADP are the fixture's own. The fixture holds no past rest-of-season
    boards and no retained projections, so both are stand-ins made from what it does hold: a
    preseason rate and the season average, mixed. Start/Sit begins at week 4, as the retained
    2026 record does.
    """
    from ffdraft.scorecard.exams import draft_exams, ros_exams, start_sit_exams
    from ffdraft.scorecard.grade import grade_exams
    from ffdraft.weekly.context import scored_position_rows
    from ffdraft.weekly.frozen import WEEKLY_MODEL_VERSION

    weeks = list(range(1, FIXTURE_THROUGH_WEEK + 1))
    points = scored_position_rows(
        season.weekly,
        app.league.scoring,
        [FIXTURE_SEASON],
    ).select(
        (pl.lit("gsis:") + pl.col("gsis_id")).alias("player_id"),
        pl.col("week").cast(pl.Int64),
        "scoring_preset",
        pl.col("points").cast(pl.Float64),
    )
    preseason = pl.DataFrame(
        [
            {
                "player_id": str(record["player_id"]),
                "scoring_preset": str(record["scoring_preset"]),
                "position": str(record["position"]),
                "rate": float(record["expected_points"])
                / fantasy_horizon(FIXTURE_SEASON).week_count,
            }
            for record in records["projections"]
        ],
    )
    boards: dict[int, pl.DataFrame] = {}
    saved: list[dict[str, Any]] = []
    for week in weeks[:-1]:
        board = (
            preseason.join(
                points.filter(pl.col("week") <= week)
                .group_by("player_id", "scoring_preset")
                .agg(pl.col("points").mean().alias("average")),
                on=["player_id", "scoring_preset"],
                how="left",
            )
            .with_columns(pl.col("average").fill_null(0.0))
            .with_columns((0.5 * pl.col("rate") + 0.5 * pl.col("average")).alias("blend"))
            .sort("scoring_preset", "player_id")
        )
        boards[week] = board.select(
            "player_id",
            "scoring_preset",
            "position",
            pl.col("blend").alias("projected"),
        )
        if week >= 3:
            saved.extend(
                board.select(
                    "player_id",
                    "scoring_preset",
                    "position",
                    pl.lit(week + 1).alias("week"),
                    pl.col("blend").alias("ours"),
                    pl.col("average").alias("yardstick"),
                ).to_dicts(),
            )
    return grade_exams(
        pl.concat(
            [
                draft_exams(records["arbitrage"], points=points, weeks=weeks),
                ros_exams(boards, points=points, weeks=weeks),
                start_sit_exams(saved, points=points, weeks=weeks),
            ],
        ),
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        model_versions={
            "draft": FIXTURE_MODEL_VERSION,
            "ros": "intrinsic-ros-v1",
            "start_sit": WEEKLY_MODEL_VERSION,
        },
        build_id=build_id,
        schema_version=record_schema_version("scorecard_record"),
    ).records


def _skill_tree(
    records: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    season: FixtureSeason,
    identity: Any,
    build_id: str,
) -> Any:
    """The Skill Tree (ADR-107) from the fixture season, by the production builder."""
    from ffdraft.pipeline.fixture_season import (
        fixture_combine,
        fixture_nextgen,
        fixture_skill_peers,
        fixture_skill_plays,
    )
    from ffdraft.pipeline.ros import season_actuals_inputs
    from ffdraft.signals.skilltree import build_skill_tree

    catalog = {
        player_id: {"display_name": player.display_name, "position": str(player.position)}
        for player_id, player in (identity.players.items() if identity is not None else ())
    }
    positions, names, include = season_actuals_inputs(
        records,
        snapshot_frame=pl.DataFrame(),
        catalog=catalog,
    )
    # Six peer clubs so every position's cohort can be ranked; their rows reach this builder
    # and nothing else.
    peer_weekly, peer_snaps = fixture_skill_peers(
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
    )
    weekly = pl.concat([season.weekly, peer_weekly], how="vertical_relaxed")
    snaps = pl.concat([season.snap_counts, peer_snaps], how="vertical_relaxed")
    testers, bridge = fixture_combine(weekly)
    return build_skill_tree(
        weekly=weekly,
        snap_counts=snaps,
        schedule=season.schedule,
        pbp=fixture_skill_plays(weekly, through_week=FIXTURE_THROUGH_WEEK),
        nextgen=fixture_nextgen(weekly, through_week=FIXTURE_THROUGH_WEEK),
        combine=testers,
        pfr_bridge=bridge,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        positions=positions,
        include=include,
        build_id=build_id,
        metric_schema_version=record_schema_version("player_skill_metric"),
        definition_schema_version=record_schema_version("skill_tree_definition"),
        names=names,
    )


def _signal_records(
    opportunity: Sequence[Mapping[str, Any]],
    *,
    season: FixtureSeason,
    app: AppConfig,
    build_id: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """`player_usage` and `team_matchups`, through the real builders (ADR-091)."""
    from ffdraft.artifacts import record_schema_version
    from ffdraft.signals import build_player_usage_records, build_team_matchup_records
    from ffdraft.weekly.venues import load_venue_registry, published_roofs

    players: dict[str, dict[str, Any]] = {}
    for row in opportunity:
        players.setdefault(
            str(row["player_id"]),
            {"display_name": row["display_name"], "position": row["position"]},
        )
    usage = build_player_usage_records(
        players=players,
        weekly=season.weekly,
        snap_counts=season.snap_counts,
        schedule=season.schedule,
        scoring=app.league.scoring,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        build_id=build_id,
        schema_version=record_schema_version("player_usage"),
    )
    # ADR-103 through the production reduction and aggregation, on synthetic play-by-play
    # built from the same weekly rows (one week past the cutoff, which must be ignored).
    from ffdraft.pipeline.fixture_season import fixture_drive_plays
    from ffdraft.signals.drive_play import drive_plays, position_map, usage_breadth_blocks

    roster = season.weekly.select(
        pl.col("season"),
        pl.col("gsis_id"),
        pl.col("position"),
    ).unique()
    blocks, _ = usage_breadth_blocks(
        usage,
        drive_plays(fixture_drive_plays(season.weekly, through_week=FIXTURE_THROUGH_WEEK)),
        position_map([roster]),
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
    )
    for record in usage:
        record["drive_breadth"] = blocks.get(str(record["player_id"]))
    as_of = parse_utc(FIXTURE_INSEASON_AS_OF)
    matchups = build_team_matchup_records(
        schedule=season.schedule,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        as_of=as_of,
        build_id=build_id,
        schema_version=record_schema_version("team_matchup"),
        lines_source_id=NFLVERSE_SOURCE_ID,
        lines_retrieved_at=as_of,
        roofs=published_roofs(
            load_venue_registry(),
            list(season.schedule.filter(pl.col("season") == FIXTURE_SEASON).iter_rows(named=True)),
        ),
    )
    return usage, matchups


#: Two designations on the week-9 report, so the golden carries the injury block in both
#: severities the page words differently. Keyed by the fixture's own gsis ids.
_FIXTURE_INJURIES: tuple[tuple[str, str, str, str], ...] = (
    ("Questionable", "Limited Participation in Practice", "Hamstring", "RB"),
    ("Out", "Did Not Participate In Practice", "Knee", "WR"),
)


def _weekly_records(
    opportunity: Sequence[Mapping[str, Any]],
    usage: Sequence[Mapping[str, Any]],
    *,
    season: FixtureSeason,
    app: AppConfig,
    build_id: str,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None, list[dict[str, Any]]]:
    """`weekly_projections` through the **production** serve path and the committed model.

    The fixture's rest-of-season rows are arithmetic, but its weekly rows go through
    :func:`ffdraft.weekly.serve.build_weekly_projection_records` with the real artifact — the
    lesson of ADR-097, whose surfaced-row defect lived in a production function the fixture
    had bypassed by writing the row by hand. Only the snapshot is synthetic: the handful of
    to-date features the fixture's weekly rows can honestly supply (games, rate, recent rate,
    shares, volume), every other input null, which LightGBM routes like any missing value.
    """
    from ffdraft.artifacts import record_schema_version
    from ffdraft.paths import repo_root
    from ffdraft.pipeline.ros import DEFAULT_WEEKLY_MODEL_DIR, weekly_metadata
    from ffdraft.weekly.model import WeeklyModel
    from ffdraft.weekly.serve import build_weekly_projection_records
    from ffdraft.weekly.venues import load_venue_registry

    model_dir = repo_root() / DEFAULT_WEEKLY_MODEL_DIR
    if not (model_dir / "metadata.json").is_file():
        return [], None, []
    model = WeeklyModel.load(model_dir)
    snapshot, players, reports = weekly_serve_inputs(opportunity, usage, app=app)
    as_of = parse_utc(FIXTURE_INSEASON_AS_OF)
    # ADR-117: the production line rule with no retained capture — the fixture's unlined game
    # stays lines_pending, and every game says where its lines came from.
    from ffdraft.weekly.lines import apply_retained_lines, lines_summary

    schedule, line_provenance = apply_retained_lines(
        season.schedule,
        [],
        season=FIXTURE_SEASON,
        week=FIXTURE_THROUGH_WEEK + 1,
        as_of=as_of,
        schedule_observed_at=as_of,
    )
    lines = {**lines_summary(line_provenance, schedule_observed_at=as_of), "captures_read": []}
    result = build_weekly_projection_records(
        model=model,
        snapshot=snapshot,
        players=players,
        current_teams={},
        weekly=season.weekly,
        schedule=schedule,
        scoring=app.league.scoring,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        as_of=as_of,
        build_id=build_id,
        schema_version=record_schema_version("weekly_projection"),
        injury_reports=reports,
        venues=load_venue_registry(),
        line_provenance=line_provenance,
    )
    if not result.records:
        return [], None, []
    context, context_summary = _weekly_context_records(
        season=season,
        usage=usage,
        reports=reports,
        as_of=as_of,
        build_id=build_id,
    )
    return (
        result.records,
        weekly_metadata(
            model,
            result.summary,
            through_week=FIXTURE_THROUGH_WEEK,
            injuries_retrieved_at=as_of,
            context=context_summary,
            lines=lines,
        ),
        context,
    )


def _weekly_context_records(
    *,
    season: FixtureSeason,
    usage: Sequence[Mapping[str, Any]],
    reports: Mapping[str, Mapping[str, Any]],
    as_of: datetime,
    build_id: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """`weekly_context` through the production builder, with synthetic game-day inputs.

    The schedule names real registry venues; the forecasts cover every published status
    (a windy, wet open-air game; a retractable roof; a dome; a stale and an unavailable
    reading); and two teams' lines and secondaries carry designations, so every chip the
    page can draw has a fixture case.
    """
    from ffdraft.artifacts import record_schema_version
    from ffdraft.weekly.gameday import build_weekly_context_records
    from ffdraft.weekly.venues import load_venue_registry

    target = FIXTURE_THROUGH_WEEK + 1
    games = season.schedule.filter(pl.col("week") == target).sort("game_id")
    retrieved = as_of - timedelta(hours=1)
    forecasts: dict[str, dict[str, Any]] = {}
    for index, game in enumerate(games.iter_rows(named=True)):
        status = ("ok", "roof_unknown", "ok", "stale", "indoors", "ok", "unavailable", "ok")[
            index % 8
        ]
        windy = index == 0
        forecasts[str(game["game_id"])] = {
            "provider": "nws",
            "status": status,
            "wind_mph": None
            if status in ("stale", "indoors", "unavailable")
            else (18.0 if windy else 7.0),
            "gust_mph": None
            if status in ("stale", "indoors", "unavailable")
            else (29.0 if windy else 12.0),
            "temp_f": None
            if status in ("stale", "indoors", "unavailable")
            else (38.0 if windy else 61.0),
            "precip_probability": None
            if status in ("stale", "indoors", "unavailable")
            else (70.0 if windy else 10.0),
            "precip_in": None
            if status in ("stale", "indoors", "unavailable")
            else (0.12 if windy else 0.0),
            "short_forecast": "Rain And Breezy"
            if windy
            else ("Partly Sunny" if status == "ok" else None),
            "valid_from_utc": "2026-11-08T18:00:00Z" if status in ("ok", "roof_unknown") else None,
            "valid_to_utc": "2026-11-08T19:00:00Z" if status in ("ok", "roof_unknown") else None,
            "provider_updated_utc": "2026-11-03T10:14:00+00:00"
            if status in ("ok", "roof_unknown")
            else None,
            "retrieved_at_utc": isoformat_utc(retrieved),
        }
    teams = sorted(
        {str(team) for team in games.get_column("home_team")}
        | {str(team) for team in games.get_column("away_team")}
    )
    lined_teams = teams[:2]
    snaps = season.snap_counts.with_columns(
        pl.lit(None, dtype=pl.Float64).alias("defense_snaps")
        if "defense_snaps" not in season.snap_counts.columns
        else pl.col("defense_snaps"),
        pl.lit(None, dtype=pl.Float64).alias("defense_pct")
        if "defense_pct" not in season.snap_counts.columns
        else pl.col("defense_pct"),
    )
    extra: list[dict[str, Any]] = []
    for team in lined_teams:
        for week in range(FIXTURE_THROUGH_WEEK - 2, FIXTURE_THROUGH_WEEK + 1):
            for slot, position in enumerate(("T", "G", "C", "G", "T")):
                extra.append(_fixture_snap(team, week, f"OL{slot}", position, offense=0.98))
            for slot in range(3):
                extra.append(
                    _fixture_snap(team, week, f"CB{slot}", "CB", defense=0.95 - 0.1 * slot)
                )
    if extra:
        snaps = pl.concat(
            [snaps, pl.DataFrame(extra).select(snaps.columns).cast(snaps.schema)],
            how="vertical_relaxed",
        )
    report_rows = [
        {
            "season": FIXTURE_SEASON,
            "week": target,
            "gsis_id": gsis,
            "team": next(
                (str(row["team"]) for row in usage if str(row["player_id"]).endswith(gsis)), None
            ),
            "position": None,
            "report_status": report["designation"],
            "practice_status": report["practice_status"],
            "primary_injury": report["primary_injury"],
            "full_name": next(
                (str(row["display_name"]) for row in usage if str(row["player_id"]).endswith(gsis)),
                None,
            ),
        }
        for gsis, report in reports.items()
    ]
    for team, gsis, position, designation, name in (
        (lined_teams[0], f"fx-{lined_teams[0]}-OL1", "G", "Out", "Fixture Guard"),
        (lined_teams[0], f"fx-{lined_teams[0]}-OL3", "T", "Questionable", "Fixture Tackle"),
        (lined_teams[1], f"fx-{lined_teams[1]}-CB0", "CB", "Out", "Fixture Corner"),
    ):
        report_rows.append(
            {
                "season": FIXTURE_SEASON,
                "week": target,
                "gsis_id": gsis,
                "team": team,
                "position": position,
                "report_status": designation,
                "practice_status": "Did Not Participate In Practice",
                "primary_injury": "Ankle",
                "full_name": name,
            },
        )
    injuries = pl.DataFrame(
        report_rows,
        schema={
            "season": pl.Int32,
            "week": pl.Int32,
            "gsis_id": pl.String,
            "team": pl.String,
            "position": pl.String,
            "report_status": pl.String,
            "practice_status": pl.String,
            "primary_injury": pl.String,
            "full_name": pl.String,
        },
    )
    return build_weekly_context_records(
        schedule=season.schedule,
        season=FIXTURE_SEASON,
        through_week=FIXTURE_THROUGH_WEEK,
        as_of=as_of,
        build_id=build_id,
        schema_version=record_schema_version("weekly_game_context"),
        registry=load_venue_registry(),
        forecasts=forecasts,
        injuries=injuries,
        snaps=snaps,
        weekly=season.weekly,
    )


def _fixture_snap(
    team: str,
    week: int,
    slot: str,
    position: str,
    *,
    offense: float = 0.0,
    defense: float = 0.0,
) -> dict[str, Any]:
    gsis = f"fx-{team}-{slot}"
    return {
        "season": FIXTURE_SEASON,
        "week": week,
        "game_type": "REG",
        "pfr_player_id": gsis,
        "player_name": f"Fixture {slot}",
        "position": position,
        "team": team,
        "offense_snaps": round(offense * 64),
        "offense_pct": offense,
        "defense_snaps": round(defense * 64),
        "defense_pct": defense,
        "gsis_id": gsis,
    }


def weekly_serve_inputs(
    opportunity: Sequence[Mapping[str, Any]],
    usage: Sequence[Mapping[str, Any]],
    *,
    app: AppConfig,
) -> tuple[pl.DataFrame, dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """The synthetic snapshot, the player identities and the injury reports the serve reads."""
    from ffdraft.weekly.frozen import WEEKLY_FEATURES

    presets = [str(preset) for preset in sorted(app.league.scoring)]
    rows: list[dict[str, Any]] = []
    for record in usage:
        played = [week for week in record["weeks"] if week["status"] == "played"]
        recent = [week for week in played if week["week"] > FIXTURE_THROUGH_WEEK - 3]

        def mean(values: Sequence[float | None]) -> float | None:
            present = [float(value) for value in values if value is not None]
            return None if not present else sum(present) / len(present)

        for preset in presets:
            points = [float((week["fantasy_points"] or {}).get(preset, 0.0)) for week in played]
            last = max((week["week"] for week in played), default=None)
            row: dict[str, Any] = dict.fromkeys(WEEKLY_FEATURES)
            row.update(
                {
                    "player_id": record["player_id"],
                    "gsis_id": str(record["player_id"]).split(":", 1)[1],
                    "position": record["position"],
                    "scoring_preset": preset,
                    "display_name": record["display_name"],
                    "team_to_date": record["team"],
                    "through_week": FIXTURE_THROUGH_WEEK,
                    "games_to_date": len(played),
                    "games_last3": len(recent),
                    "active_last_week": 1.0 if last == FIXTURE_THROUGH_WEEK else 0.0,
                    "weeks_since_last_game": (
                        None if last is None else float(FIXTURE_THROUGH_WEEK - last)
                    ),
                    "ppg_to_date": mean(points),
                    "ppg_last3": mean(
                        [float((week["fantasy_points"] or {}).get(preset, 0.0)) for week in recent],
                    ),
                    "snap_pct_mean_to_date": mean([week["snap_share"] for week in played]),
                    "snap_pct_last3": mean([week["snap_share"] for week in recent]),
                    "target_share_to_date": mean([week["target_share"] for week in played]),
                    "target_share_last3": mean([week["target_share"] for week in recent]),
                    "carry_share_to_date": mean([week["carry_share"] for week in played]),
                    "targets_per_game_to_date": mean([week["targets"] for week in played]),
                    "carries_per_game_to_date": mean([week["carries"] for week in played]),
                    "pass_attempts_per_game_to_date": mean(
                        [week["pass_attempts"] for week in played],
                    ),
                },
            )
            rows.append(row)
    snapshot = pl.DataFrame(rows, infer_schema_length=None)
    players = {
        str(row["player_id"]): {"display_name": row["display_name"], "position": row["position"]}
        for row in opportunity
    }
    reports: dict[str, dict[str, Any]] = {}
    for designation, practice, injury, position in _FIXTURE_INJURIES:
        match = next(
            (
                row
                for row in usage
                if row["position"] == position
                and str(row["player_id"]).split(":", 1)[1] not in reports
                and row["appearances"] > 0
            ),
            None,
        )
        if match is not None:
            reports[str(match["player_id"]).split(":", 1)[1]] = {
                "week": FIXTURE_THROUGH_WEEK + 1,
                "designation": designation,
                "practice_status": practice,
                "primary_injury": injury,
            }
    return snapshot, players, reports


def _ros_build_metadata(
    app: AppConfig,
    *,
    ros_tiers: Sequence[Mapping[str, Any]],
    opportunity: Sequence[Mapping[str, Any]],
    usage: Sequence[Mapping[str, Any]],
    matchups: Sequence[Mapping[str, Any]],
    weekly: Mapping[str, Any] | None,
    build_id: str,
    generated_at: datetime,
    git_sha: str,
    season_actuals: Mapping[str, Any] | None = None,
    skill_tree: Mapping[str, Any] | None = None,
    espn_ownership: Mapping[str, Any] | None = None,
    recent_form: Mapping[str, Any] | None = None,
    insights: Mapping[str, Any] | None = None,
    player_headshots: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The in-season bundle's metadata, carrying the disclosures the UI renders from."""
    from ffdraft.pipeline.ros import (
        LONG_ABSENCE_DEFINITION,
        LONG_ABSENCE_ORDERING_WEAKNESS,
        LONG_ABSENCE_STATEMENT,
        ROS_LIMITATIONS,
        ROS_METHODOLOGY_VERSION,
        TIER_BOUNDARY_STATEMENT,
    )
    from ffdraft.ros.cutoff import ROS_CUTOFF_RULE_VERSION
    from ffdraft.ros.frozen import ROS_BUILD_CONFIG, ROS_MODEL_VERSION
    from ffdraft.season.state import SEASON_STATE_RULE_VERSION

    return {
        "schema_version": ARTIFACT_SCHEMA_VERSION,
        "build_id": build_id,
        "generated_at_utc": isoformat_utc(generated_at),
        "git_sha": git_sha,
        "season": FIXTURE_SEASON,
        "through_week": FIXTURE_THROUGH_WEEK,
        "season_state": {
            "rule_version": SEASON_STATE_RULE_VERSION,
            "season_state": "regular_season",
            "product_mode": "in_season",
            "completed_week": FIXTURE_THROUGH_WEEK,
            "latest_snapshot_week": FIXTURE_THROUGH_WEEK,
            "next_transition_utc": None,
        },
        "ros_model_version": ROS_MODEL_VERSION,
        "ros_model_configuration_hash": None,
        "production_fit_rule_version": None,
        "model_fitted_at_utc": None,
        "model_training_seasons": [],
        "model_refit_reason": None,
        "cutoff_rule_version": ROS_CUTOFF_RULE_VERSION,
        "feature_set_version": None,
        "feature_set_hash": None,
        "methodology_version": ROS_METHODOLOGY_VERSION,
        "simulation": {**ROS_BUILD_CONFIG.to_dict(), "tier_depth": 500},
        "source_freshness": {
            "rule_version": "ros_source_freshness_v1",
            "available_through_week": FIXTURE_THROUGH_WEEK,
            "schedule_completed_week": FIXTURE_THROUGH_WEEK,
            "blocking_week": None,
            "buildable": True,
        },
        "behavior": {
            "source_id": SLEEPER_SOURCE_ID,
            "available": True,
            "snapshot_at_utc": FIXTURE_GENERATED_AT,
            "lookback_hours": FIXTURE_BEHAVIOR_LOOKBACK_HOURS,
            "request_limit": 100,
            "add_rows": 100,
            "drop_rows": 100,
            "matched_players": len(
                {
                    str(row["player_id"])
                    for row in opportunity
                    if row.get("add_count") is not None or row.get("drop_count") is not None
                },
            ),
            "age_hours": 0.0,
            "degraded_reason": None,
            "coverage_rule": BEHAVIOR_COVERAGE_RULE,
            "feed_ceiling": TRENDING_FEED_CEILING,
            "add_available": True,
            "drop_available": True,
            "add_feed_floor": FIXTURE_ADD_FEED_FLOOR,
            "drop_feed_floor": FIXTURE_DROP_FEED_FLOOR,
            "add_retrieved_at_utc": FIXTURE_GENERATED_AT,
            "drop_retrieved_at_utc": FIXTURE_GENERATED_AT,
            "coverage": behavior_coverage(opportunity),
            "signal_semantics": (
                "add and drop COUNTS over the requested lookback window; never an ADP, "
                "never a rank, never differenced against one. Each feed is a top-100 list: "
                "a side the feed did not carry is unknown, never zero."
            ),
        },
        "surface": None,
        "signals": {
            "usage_rule": USAGE_RULE.to_dict(),
            "usage_records": len(usage),
            "matchup_rule_version": MATCHUP_RULE_VERSION,
            "matchup_records": len(matchups),
            "lines_source_id": NFLVERSE_SOURCE_ID,
            "lines_retrieved_at_utc": FIXTURE_INSEASON_AS_OF,
            "lines_posted_teams": sum(1 for row in matchups if row["total_line"] is not None),
            "sportsbook_context_statement": SPORTSBOOK_CONTEXT_STATEMENT,
            "expected_points_statement": EXPECTED_POINTS_STATEMENT,
        },
        "weekly": None if weekly is None else dict(weekly),
        "season_actuals": None if season_actuals is None else dict(season_actuals),
        "recent_form": None if recent_form is None else dict(recent_form),
        "insights": None if insights is None else dict(insights),
        "skill_tree": None if skill_tree is None else dict(skill_tree),
        "espn_ownership": None if espn_ownership is None else dict(espn_ownership),
        "player_headshots": None if player_headshots is None else dict(player_headshots),
        "disclosures": {
            "uses_injury_information": False,
            "long_absence_definition": LONG_ABSENCE_DEFINITION,
            "long_absence_statement": LONG_ABSENCE_STATEMENT,
            "long_absence_ordering_weakness": LONG_ABSENCE_ORDERING_WEAKNESS,
            "status_is_annotation_only": True,
            "long_absence_players": sum(1 for row in ros_tiers if row["long_absence"]),
            "tier_boundary_statement": TIER_BOUNDARY_STATEMENT,
        },
        "limitations": list(ROS_LIMITATIONS),
        "supported_presets": sorted(app.league.presets),
        "sources": [],
        "quality_gate": {"status": "pass", "critical_failures": 0, "warnings": 0},
        "warnings": [],
    }


def _replacement_points(
    pool: Sequence[tuple[str, CanonicalPlayer, Mapping[str, float]]],
    preset: LeaguePreset,
) -> dict[Position, float]:
    """Points of the last startable player at each position.

    Clamped to the fixture pool, so with a 16-player fixture the baseline lands on the last
    player at each position and every preset yields the same VORP. That is the arithmetically
    correct answer for a pool this small, and it is another reason this is not a model:
    Phase 4 replaces it with simulated starter/FLEX allocation.
    """
    by_position: dict[Position, list[float]] = {}
    for _player_id, player, values in pool:
        by_position.setdefault(player.position, []).append(values["expected_points"])
    replacement: dict[Position, float] = {}
    for position, points in by_position.items():
        ordered = sorted(points, reverse=True)
        slots = preset.starters.get(str(position), 0) * preset.teams
        index = min(max(slots, 1), len(ordered))
        replacement[position] = ordered[index - 1]
    return replacement


def _arbitrage_records(
    tiers: Sequence[Mapping[str, Any]],
    *,
    market_batch: SourceBatch,
    outcomes: Sequence[ResolutionOutcome],
    assignment: CohortAssignment,
    build_id: str,
    snapshot_at: datetime,
) -> list[dict[str, Any]]:
    """The fixture's arbitrage rows, computed by the production A0 baseline.

    Phase 1 used a stub percentile here because Phase 5 did not exist. It does now, so the
    fixture drives the real thing: `ffdraft.arbitrage` computes the gaps, the score and the
    confidence, and this function only assembles the market prices to feed it. That means a
    change to A0 shows up in the golden artifacts, which is exactly what a contract fixture
    is for.
    """
    resolved = {
        outcome.external_player_id: outcome
        for outcome in outcomes
        if outcome.resolved and outcome.player_id
    }
    quotes: dict[str, tuple[Mapping[str, Any], ResolutionOutcome]] = {}
    for row in market_batch.frame.iter_rows(named=True):
        outcome = resolved.get(str(row["external_player_id"]))
        if outcome and outcome.player_id:
            quotes[outcome.player_id] = (row, outcome)

    prices: dict[tuple[str, int, str], MarketPrice] = {}
    league_sizes: dict[str, int] = {}
    for tier in tiers:
        player_id = str(tier["player_id"])
        found = quotes.get(player_id)
        if found is None:
            # An intrinsic player with no market price simply has no arbitrage row; the
            # tier board is unaffected (docs/TEST_STRATEGY.md 2.9).
            continue
        quote_row, outcome = found
        scoring = str(tier["scoring_preset"])
        league_size = assignment.league_size
        league_sizes[str(tier["league_preset_id"])] = league_size
        prices[(scoring, league_size, player_id)] = _fixture_price(
            player_id=player_id,
            scoring=scoring,
            league_size=league_size,
            row=quote_row,
            outcome=outcome,
            assignment=assignment,
            snapshot_at=snapshot_at,
        )

    # The rescued player needs a price of his own. A surfaced row only becomes an arbitrage
    # record when the priced market has an opinion about him — which is exactly why the ten
    # players that broke the first refresh were on the board at all — so the fixture prices
    # him before the market is sealed rather than surfacing someone nobody quoted.
    surfaces, surfaced_rows = _fixture_surface(tiers, assignment, snapshot_at)
    for row in surfaced_rows:
        prices[(str(row["scoring_preset"]), assignment.league_size, str(row["player_id"]))] = (
            _surfaced_price(row, assignment=assignment, snapshot_at=snapshot_at)
        )

    market = CurrentMarket(
        season=FIXTURE_SEASON,
        source_id=market_batch.source_id,
        snapshot_key=snapshot_key(snapshot_at),
        snapshot_at_utc=snapshot_at,
        prices=prices,
        assignments={(assignment.scoring_preset, assignment.league_size): assignment},
    )
    # A second market, and a player the market rescued from beyond the tier depth.
    #
    # Until this existed, *no* fixture in the repository carried either — every local gate
    # ran against a single-market bundle with no surfaced rows, so every consumer that only
    # misbehaves on the real shape was invisible until a production refresh hit it. Three
    # consecutive refreshes failed that way (ADR-067). The fixture is the check now: the
    # golden artifact has the shape production actually produces.
    extra_quotes = _fixture_ffc_quotes(tiers, prices)
    result = build_arbitrage_records(
        tiers,
        market=market,
        league_size_by_preset=league_sizes,
        build_id=build_id,
        season=FIXTURE_SEASON,
        generated_at=snapshot_at,
        gate=QualityGate(),
        extra_quotes={FFC_SOURCE_ID: extra_quotes} if extra_quotes else None,
        surfaces=surfaces or None,
        surfaced_rows=surfaced_rows,
    )
    return result.records


def _trend_series_records(
    arbitrage: Sequence[Mapping[str, Any]],
    *,
    build_id: str,
    snapshot_at: datetime,
) -> list[dict[str, Any]]:
    """A synthetic retained history **per market**, for the fixture board (ADR-066/081).

    Derived from the published arbitrage records rather than from the market objects that
    produced them, so what this artifact says about a source is exactly what that source's
    entry in ``markets`` says: same ADP, same cohort, same slope. The earlier version of this
    function generated a series for the primary source only, which is why a whole second
    market could ship with no chart and every test still pass.

    The walk is deterministic per player and per source, so the golden artifact is
    byte-stable: a fixture that changed on every build would make the golden comparison
    worthless.
    """
    from ffdraft.artifacts import record_schema_version

    schema_version = record_schema_version("market_trend_series")
    records: list[dict[str, Any]] = []
    for row in arbitrage:
        # A Release 1 row carries no `markets` array; its one source is the flat pair.
        quotes: list[tuple[str, str, float]] = [
            (
                str(entry["source_id"]),
                str(entry["market_cohort_id"]),
                float(entry["market_adp"]),
            )
            for entry in row.get("markets") or ()
            if entry.get("market_signal_type") == str(MarketSignalType.ADP)
            and entry.get("market_adp") is not None
        ] or [
            (
                str(row["market_source_id"]),
                str(row["market_cohort_id"]),
                float(row["market_adp"]),
            ),
        ]
        for source_id, cohort_id, latest_adp in quotes:
            observations, trend = _fixture_history(
                source_id=source_id,
                player_id=str(row["player_id"]),
                cohort_id=cohort_id,
                latest_adp=latest_adp,
                snapshot_at=snapshot_at,
            )
            if not observations:
                continue
            records.extend(
                trend_series_records(
                    observations,
                    trends={str(row["player_id"]): trend} if trend is not None else {},
                    build_id=build_id,
                    market_source_id=source_id,
                    scoring_preset=str(row["scoring_preset"]),
                    league_preset_id=str(row["league_preset_id"]),
                    cohort_id=cohort_id,
                    window_days=TREND_RULE.window_days,
                    schema_version=schema_version,
                ),
            )
    return records


def _fixture_ffc_quotes(
    tiers: Sequence[Mapping[str, Any]],
    prices: Mapping[tuple[str, int, str], MarketPrice],
) -> dict[tuple[str, str], SourceQuote]:
    """A second ADP market for the fixture, derived from the first but never equal to it.

    The two markets must genuinely *disagree*, because agreement is what hid the bug: a
    fixture whose second market repeated the first would render the same number whichever
    source the page selected, and a consumer reading the wrong one would still look right.
    FFC's seven-day window prices a riser earlier than MyFantasyLeague's season aggregate,
    so the offset leans that way — and it is deterministic, because a golden artifact that
    moved between runs would be worthless to diff.

    Every third player is left unpriced on purpose: a source that covers only part of the
    board is the normal case, and the cross-market summary has to say "one market" for him
    rather than inventing a spread.
    """
    quotes: dict[tuple[str, str], SourceQuote] = {}
    for index, (key, price) in enumerate(sorted(prices.items())):
        if index % 3 == 2:
            continue
        scoring, _league_size, player_id = key
        # Deterministic, signed, and never zero: a fixed fraction of the price plus a small
        # alternating term, so some rows are cheaper on FFC and some dearer.
        offset = round(price.market_adp * 0.08 + (1.5 if index % 2 else -2.5), 1)
        adp = max(1.0, round(price.market_adp - offset, 1))
        cohort_id = f"ffc-{scoring.lower()}"
        # FFC's own retained walk, under the same frozen rule. It has five real observations
        # over four calendar days and 2.58 days of span, so the slope is `None` while the
        # chart has something to draw — the state production was in, and the state no
        # fixture in this repository could previously express (ADR-081).
        _observations, trend = _fixture_history(
            source_id=FFC_SOURCE_ID,
            player_id=player_id,
            cohort_id=cohort_id,
            latest_adp=adp,
            snapshot_at=price.snapshot_at_utc,
        )
        quotes[(scoring, player_id)] = SourceQuote(
            source_id=FFC_SOURCE_ID,
            signal_type=MarketSignalType.ADP,
            player_id=player_id,
            scoring_preset=scoring,
            market_adp=adp,
            sample_size=1794,
            # FFC publishes a genuine standard deviation and no order statistics; MFL is the
            # other way round. Keeping that asymmetric in the fixture is what stops the
            # Dispersion column being written against one source's shape.
            adp_sd=round(2.0 + (index % 5), 1),
            league_size=None,
            aggregation_window_type="rolling",
            aggregation_window_days=7,
            cohort_id=cohort_id,
            cohort_detail=f"format={scoring.lower()}",
            snapshot_at_utc=isoformat_utc(price.snapshot_at_utc),
            market_trend=trend.trend if trend is not None else None,
            quality_flags=(
                trend.quality_flags if trend is not None else (INSUFFICIENT_TREND_HISTORY,)
            ),
        )
    return quotes


def _fixture_surface(
    tiers: Sequence[Mapping[str, Any]],
    assignment: CohortAssignment,
    snapshot_at: datetime,
) -> tuple[dict[tuple[str, str], SurfaceUniverse], list[dict[str, Any]]]:
    """One player rescued from beyond the published tier depth, per block.

    Synthetic on purpose. The fixture board is far shallower than production's, so there is
    no genuine player past the depth to rescue; what matters is that the *shape* reaches the
    artifact, because it is the shape that broke three refreshes — an arbitrage row with no
    tier row, carrying `outside_tier_board` and a reason.
    """
    surfaces: dict[tuple[str, str], SurfaceUniverse] = {}
    surfaced: list[dict[str, Any]] = []
    blocks = sorted(
        {(str(row["league_preset_id"]), str(row["scoring_preset"])) for row in tiers},
    )
    for preset_id, scoring in blocks:
        block = [row for row in tiers if str(row["scoring_preset"]) == scoring]
        if not block:
            continue
        deepest = max(int(row["fair_rank"]) for row in block)
        anchor = min(block, key=lambda row: int(row["fair_rank"]))
        player_id = f"{anchor['player_id']}-surfaced"
        fair_rank = deepest + 40
        universe = SurfaceUniverse(
            scoring_preset=scoring,
            league_preset_id=preset_id,
            rule_version=SURFACE_RULE_VERSION,
            tier_depth=deepest,
            board_is_complete=True,
        )
        universe.entries[player_id] = SurfaceEntry(
            player_id=player_id,
            fair_rank=fair_rank,
            reasons=(SurfaceReason.MARKET_TOP300_FFC_ADP,),
            outside_tier_board=True,
        )
        surfaces[(preset_id, scoring)] = universe
        surfaced.append(
            {
                "player_id": player_id,
                "fair_rank": fair_rank,
                "display_name": f"{anchor.get('display_name', 'Player')} (surfaced)",
                "position": anchor.get("position"),
                "team": anchor.get("team"),
                "league_preset_id": preset_id,
                "scoring_preset": scoring,
            },
        )
    return surfaces, surfaced


def _surfaced_price(
    row: Mapping[str, Any],
    *,
    assignment: CohortAssignment,
    snapshot_at: datetime,
) -> MarketPrice:
    """The market's price for a player the model ranks past the published tier depth.

    Drafted far earlier than his fair rank, which is the whole reason the surface rule
    rescues him: a large positive `rank_gap` is what makes him worth showing.
    """
    adp = float(int(row["fair_rank"]) - 30)
    # A surfaced player keeps his chart: ADR-066 scopes the series by *published row* rather
    # than by tier depth precisely so a market-surfaced exception is not the one card with
    # no history.
    _observations, trend = _fixture_history(
        source_id=MFL_SOURCE_ID,
        player_id=str(row["player_id"]),
        cohort_id=assignment.cohort.cohort_id,
        latest_adp=adp,
        snapshot_at=snapshot_at,
    )
    trend_flags = trend.quality_flags if trend is not None else (INSUFFICIENT_TREND_HISTORY,)
    return MarketPrice(
        player_id=str(row["player_id"]),
        scoring_preset=str(row["scoring_preset"]),
        league_size=assignment.league_size,
        market_adp=adp,
        market_rank=int(row["fair_rank"]) - 30,
        sample_size=420,
        adp_low=float(int(row["fair_rank"]) - 45),
        adp_high=float(int(row["fair_rank"]) - 12),
        adp_sd=None,
        source_id=MFL_SOURCE_ID,
        cohort_id=assignment.cohort.cohort_id,
        cohort_detail=assignment.source_format_detail,
        cohort_exact=assignment.exact,
        cohort_sufficient=assignment.sufficient,
        snapshot_at_utc=snapshot_at,
        snapshot_stale=False,
        secondary_bridge_only=False,
        market_trend=trend.trend if trend is not None else None,
        trend_flags=tuple(trend_flags),
        # The same cohort flags every other price carries. A surfaced player is priced from
        # the same snapshot and the same cohort as everyone else — only his *visibility* is
        # decided differently — so a row of his that dropped `cohort_approximate` would be
        # claiming a cohort exactness the build never had.
        quality_flags=tuple(sorted({*trend_flags, *assignment.quality_flags})),
    )


def _fixture_price(
    *,
    player_id: str,
    scoring: str,
    league_size: int,
    row: Mapping[str, Any],
    outcome: ResolutionOutcome,
    assignment: CohortAssignment,
    snapshot_at: datetime,
) -> MarketPrice:
    low = row["min_pick"]
    high = row["max_pick"]
    sample = row["sample_size"]
    secondary = FLAG_SECONDARY_ONLY in outcome.quality_flags
    flags = {*_split_flags(row["quality_flags"]), *assignment.quality_flags}
    if sample is not None and int(sample) < LOW_SAMPLE_THRESHOLD:
        flags.add(LOW_MARKET_SAMPLE)
    if low is not None and high is not None and (float(high) - float(low)) / league_size >= 5.0:
        flags.add(WIDE_MARKET_RANGE)
    if secondary:
        flags.add(SECONDARY_IDENTITY_BRIDGE_ONLY)
    # The trend the fixture's own synthetic retained window produces, under the real frozen
    # rule. Earlier this was hardcoded null while `market_trend_series.json` published a
    # fabricated slope for the same player — two fixture artifacts disagreeing about one
    # number, which is precisely what the cross-artifact check now refuses (ADR-081).
    _observations, trend = _fixture_history(
        source_id=str(row["source_id"]),
        player_id=player_id,
        cohort_id=assignment.cohort.cohort_id,
        latest_adp=float(row["average_pick"]),
        snapshot_at=snapshot_at,
    )
    trend_flags = trend.quality_flags if trend is not None else (INSUFFICIENT_TREND_HISTORY,)
    flags.update(trend_flags)
    return MarketPrice(
        player_id=player_id,
        scoring_preset=scoring,
        league_size=league_size,
        market_adp=float(row["average_pick"]),
        market_rank=row["market_rank"],
        sample_size=None if sample is None else int(sample),
        adp_low=None if low is None else float(low),
        adp_high=None if high is None else float(high),
        adp_sd=None,
        source_id=str(row["source_id"]),
        cohort_id=assignment.cohort.cohort_id,
        cohort_detail=assignment.source_format_detail,
        cohort_exact=assignment.exact,
        cohort_sufficient=assignment.sufficient,
        snapshot_at_utc=snapshot_at,
        snapshot_stale=False,
        secondary_bridge_only=secondary,
        market_trend=trend.trend if trend is not None else None,
        trend_flags=tuple(trend_flags),
        quality_flags=tuple(sorted(flags)),
    )


def _status_capture(sleeper_batch: SourceBatch, *, generated_at: datetime) -> StatusCapture:
    """The fixture's Sleeper rows as a retained capture, observed at the build."""
    return StatusCapture(
        source_id=sleeper_batch.source_id,
        season=FIXTURE_SEASON,
        snapshot_key=snapshot_key(generated_at),
        observed_at_utc=generated_at,
        adapter_version=SleeperPlayerAdapter.adapter_version,
        source_policy_version=SleeperPlayerAdapter.license_policy_version,
        rows=[
            {
                **row,
                "observed_at_utc": isoformat_utc(row["observed_at_utc"]),
            }
            for row in sleeper_batch.frame.iter_rows(named=True)
        ],
    )


def _player_status_records(
    *,
    registry: CanonicalRegistry,
    roster: pl.DataFrame,
    capture: StatusCapture,
    build_id: str,
    generated_at: datetime,
    published: Sequence[str],
    gate: QualityGate,
    employment: EmploymentResult | None = None,
) -> PlayerStatusResult:
    """The fixture's status artifact, built by the production Phase-5 code.

    The fixture's Sleeper payload deliberately includes an id whose reported ``gsis_id``
    contradicts the canonical one, so this exercises the fail-closed cross-check as well as
    the happy path (ADR-019).
    """
    return build_player_status_records(
        registry=registry,
        roster=roster,
        capture=capture,
        build_id=build_id,
        season=FIXTURE_SEASON,
        generated_at=generated_at,
        player_ids=sorted(dict.fromkeys(published)),
        gate=gate,
        employment=employment,
    )


def _market_snapshot_records(
    market_batch: SourceBatch,
    *,
    outcomes: Sequence[ResolutionOutcome],
    assignment: CohortAssignment,
) -> list[dict[str, Any]]:
    resolved = {
        outcome.external_player_id: outcome.player_id
        for outcome in outcomes
        if outcome.resolved and outcome.player_id
    }
    records: list[dict[str, Any]] = []
    for row in market_batch.frame.iter_rows(named=True):
        player_id = resolved.get(str(row["external_player_id"]))
        if not player_id:
            continue
        records.append(
            {
                "schema_version": ARTIFACT_SCHEMA_VERSION,
                "source_id": row["source_id"],
                "snapshot_at_utc": isoformat_utc(row["retrieved_at_utc"]),
                "source_as_of_utc": None,
                "season": row["season"],
                # A quote belongs to a cohort; the preset it *serves* comes from the
                # assignment, which also records that the match is approximate (ADR-039).
                "league_size": assignment.league_size,
                "scoring_preset": assignment.scoring_preset,
                "player_id": player_id,
                "market_adp": float(row["average_pick"]),
                "market_rank": row["market_rank"],
                "sample_size": row["sample_size"],
                "adp_sd": None,
                "adp_low": row["min_pick"],
                "adp_high": row["max_pick"],
                "source_format_detail": assignment.source_format_detail,
                "quality_flags": sorted(
                    {*_split_flags(row["quality_flags"]), *assignment.quality_flags},
                ),
            },
        )
    return records


# --------------------------------------------------------------------------------------
# Metadata and helpers
# --------------------------------------------------------------------------------------


def _published_identity_checks(
    records: Mapping[str, Sequence[Mapping[str, Any]]],
    outcomes: Sequence[ResolutionOutcome],
) -> list[QualityCheck]:
    """`docs/DATA_CONTRACTS.md` section 12: zero ambiguous identities in public output.

    Ambiguity is expected at the resolution stage - the fixtures create it on purpose. What
    must never happen is an ambiguous record reaching a published artifact.
    """
    ambiguous_ids = {
        outcome.external_player_id for outcome in outcomes if outcome.status.value == "ambiguous"
    }
    if not ambiguous_ids:
        return [
            QualityCheck.ok(
                "public.no_ambiguous_identities",
                stage="artifacts",
                message="no ambiguous identities were produced",
                observed="0",
            ),
        ]
    leaked = [
        f"{artifact}:{record.get('player_id')}"
        for artifact, rows in records.items()
        for record in rows
        if str(record.get("player_id", "")).split(":", 1)[-1] in ambiguous_ids
    ]
    if leaked:
        return [
            QualityCheck.fail(
                "public.ambiguous_identity_published",
                stage="artifacts",
                message="an ambiguous identity reached a public artifact",
                observed="; ".join(leaked[:10]),
                expected="0",
            ),
        ]
    return [
        QualityCheck.ok(
            "public.no_ambiguous_identities",
            stage="artifacts",
            message="ambiguous identities were excluded from public artifacts",
            observed=f"{len(ambiguous_ids)} excluded",
        ),
    ]


def _build_metadata(
    app: AppConfig,
    *,
    batches: Mapping[str, SourceBatch],
    gate: QualityGate,
    build_id: str,
    generated_at: datetime,
    git_sha: str,
    presets: Sequence[str],
    status: PlayerStatusResult | None = None,
    headshots: Any | None = None,
    market: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    seen: dict[str, dict[str, Any]] = {}
    for batch in batches.values():
        entry = batch.metadata.build_metadata_entry()
        existing = seen.get(entry["source_id"])
        if existing is None:
            seen[entry["source_id"]] = entry
        else:
            # One source can contribute several resources; report the aggregate.
            existing["record_count"] += entry["record_count"]
            existing["warnings"] = sorted({*existing["warnings"], *entry["warnings"]})
            if entry["status"] != "pass":
                existing["status"] = entry["status"]
            # Keep the most recent genuine data-as-of time rather than whichever resource
            # happened to be loaded first; several resources share one source_id and only
            # some of them publish one at all.
            candidates = [
                value
                for value in (existing["source_as_of_utc"], entry["source_as_of_utc"])
                if value
            ]
            existing["source_as_of_utc"] = max(candidates) if candidates else None
    return {
        "schema_version": ARTIFACT_SCHEMA_VERSION,
        "build_id": build_id,
        "generated_at_utc": isoformat_utc(generated_at),
        "git_sha": git_sha,
        "season": FIXTURE_SEASON,
        # The fixture publishes an in-season bundle, so its season block has to agree with
        # it: a build claiming the season had not started beside a week-8 board would be the
        # exact inconsistency ADR-079's block exists to prevent.
        "season_state": {
            "rule_version": SEASON_STATE_RULE_VERSION,
            "state": "regular_season",
            "product_mode": "in_season",
            "completed_week": FIXTURE_THROUGH_WEEK,
            "latest_snapshot_week": FIXTURE_THROUGH_WEEK,
            "ros_board_expected": True,
            "note": (f"the rest-of-season board is current through week {FIXTURE_THROUGH_WEEK}"),
        },
        "intrinsic_model_version": FIXTURE_MODEL_VERSION,
        "arbitrage_mode": app.arbitrage_mode,
        "arbitrage_model_version": None,
        "arbitrage_method_version": ARBITRAGE_METHOD_VERSION,
        "market": dict(market) if market is not None else None,
        "player_status": status.summary() if status is not None else None,
        "player_headshots": headshots.summary() if headshots is not None else None,
        "supported_presets": list(presets),
        "sources": [seen[key] for key in sorted(seen)],
        "quality_gate": gate.summary(),
        "warnings": gate.warning_messages(),
        "methodology_version": FIXTURE_METHODOLOGY_VERSION,
    }


def _fixture_players(
    projection_inputs: Mapping[str, Any],
    registry: CanonicalRegistry,
) -> list[tuple[str, CanonicalPlayer, dict[str, float]]]:
    """Fixture projections joined to canonical players, in deterministic id order."""
    scoring = str(_SCORING_PRESET)
    rows: list[tuple[str, CanonicalPlayer, dict[str, float]]] = []
    for gsis_id, by_preset in sorted(projection_inputs["players"].items()):
        player_id = f"gsis:{gsis_id}"
        player = registry.get(player_id)
        if player is None or player.entity_kind is not EntityKind.PLAYER:
            continue
        values = by_preset.get(scoring)
        if values is None:
            continue
        rows.append((player_id, player, dict(values)))
    return rows


def _player_flags(player: CanonicalPlayer) -> list[str]:
    flags: list[str] = []
    if player.status and player.status != "ACT":
        flags.append(f"roster_status_{player.status.lower()}")
    if player.rookie_season == FIXTURE_SEASON:
        flags.append("rookie")
    if not player.crosswalk.sleeper_id:
        flags.append("no_sleeper_status")
    return flags


def _split_flags(value: str | None) -> list[str]:
    if not value:
        return []
    return [flag for flag in value.split(",") if flag]


def _mapping(frame: pl.DataFrame, key: str, value: str) -> dict[str, str]:
    return {
        str(row[key]): str(row[value])
        for row in frame.select(key, value).iter_rows(named=True)
        if row[key] is not None and row[value] is not None
    }


def _git_sha() -> str:
    """Best-effort repository SHA. Falls back to a placeholder outside a checkout."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return "0000000"
    return result.stdout.strip() or "0000000"
