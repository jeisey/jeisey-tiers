"""What each public artifact is: its files, its record schema, its keys and its sort order.

Sort order is part of the contract, not a convenience. `docs/ARCHITECTURE.md` section 13
requires reproducibility within deterministic tolerance, and an artifact whose row order
changes between identical builds produces a different file hash and a noisy diff for no
reason. Every artifact therefore has a total ordering with an id-based final tie-break.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

__all__ = ["ARTIFACT_SPECS", "ArtifactSpec", "spec_for"]


@dataclass(frozen=True, slots=True)
class ArtifactSpec:
    """One serialized public artifact."""

    artifact: str
    schema_name: str
    json_filename: str
    csv_filename: str | None
    key_fields: tuple[str, ...]
    sort_fields: tuple[str, ...]
    description: str = ""

    def sort_key(self, record: Mapping[str, Any]) -> tuple[Any, ...]:
        """A total ordering. ``player_id`` closes any remaining tie."""
        return tuple(_sortable(record.get(field)) for field in self.sort_fields)

    def sorted_records(
        self,
        records: Sequence[Mapping[str, Any]],
    ) -> list[Mapping[str, Any]]:
        return sorted(records, key=self.sort_key)


def _sortable(value: Any) -> tuple[int, Any]:
    """Sort ``None`` last without comparing ``None`` to a number."""
    if value is None:
        return (1, "")
    if isinstance(value, bool):
        return (0, int(value))
    if isinstance(value, int | float):
        return (0, float(value))
    return (0, str(value))


ARTIFACT_SPECS: Mapping[str, ArtifactSpec] = {
    "tiers": ArtifactSpec(
        artifact="tiers",
        schema_name="tier_record",
        json_filename="tiers.json",
        csv_filename="tiers.csv",
        key_fields=("build_id", "league_preset_id", "scoring_preset", "player_id"),
        sort_fields=("league_preset_id", "scoring_preset", "fair_rank", "player_id"),
        description="Intrinsic tier board: fair rank, tier and VORP distribution per preset",
    ),
    "arbitrage": ArtifactSpec(
        artifact="arbitrage",
        schema_name="arbitrage_record",
        json_filename="arbitrage.json",
        csv_filename="arbitrage.csv",
        key_fields=("build_id", "league_preset_id", "scoring_preset", "player_id"),
        sort_fields=("league_preset_id", "scoring_preset", "fair_rank", "player_id"),
        description="Market-vs-model gap per preset",
    ),
    "projections": ArtifactSpec(
        artifact="projections",
        schema_name="player_projection",
        json_filename="projections.json",
        csv_filename="projections.csv",
        key_fields=("build_id", "scoring_preset", "player_id"),
        sort_fields=("scoring_preset", "player_id"),
        description="Per-player point projections with quantiles",
    ),
    "market_trend_series": ArtifactSpec(
        artifact="market_trend_series",
        schema_name="market_trend_series",
        json_filename="market_trend_series.json",
        # No CSV. The record is a series, and a row per point would be a different artifact
        # from the one a reader asked to export; the scalar `market_trend` is already in the
        # arbitrage CSV, which is where a spreadsheet wants it.
        csv_filename=None,
        key_fields=(
            "build_id",
            "market_source_id",
            "league_preset_id",
            "scoring_preset",
            "player_id",
        ),
        sort_fields=("league_preset_id", "scoring_preset", "market_source_id", "player_id"),
        description="Retained per-player ADP history, so the trend chart needs no vendor call",
    ),
    "player_status": ArtifactSpec(
        artifact="player_status",
        schema_name="player_status",
        json_filename="player_status.json",
        csv_filename="player_status.csv",
        key_fields=("build_id", "player_id"),
        sort_fields=("player_id",),
        description=(
            "Current roster/injury/practice status, one row per canonical player. "
            "Annotation only: Phase 6 joins it by player_id and no field here can move a "
            "projection, a fair rank, a tier or an arbitrage score (ADR-043)."
        ),
    ),
    "ros_tiers": ArtifactSpec(
        artifact="ros_tiers",
        schema_name="ros_tier_record",
        json_filename="ros_tiers.json",
        csv_filename="ros_tiers.csv",
        key_fields=("build_id", "league_preset_id", "scoring_preset", "player_id"),
        sort_fields=("league_preset_id", "scoring_preset", "ros_fair_rank", "player_id"),
        description=(
            "Rest-of-season tier board at an explicit through-week cutoff: ros_fair_rank, "
            "ros_tier and the remaining-value distribution per preset"
        ),
    ),
    "inseason_opportunity": ArtifactSpec(
        artifact="inseason_opportunity",
        schema_name="inseason_opportunity_record",
        json_filename="inseason_opportunity.json",
        csv_filename="inseason_opportunity.csv",
        key_fields=("build_id", "league_preset_id", "scoring_preset", "player_id"),
        sort_fields=("league_preset_id", "scoring_preset", "ros_fair_rank", "player_id"),
        description=(
            "In-season opportunity board: intrinsic rest-of-season value beside documented "
            "add/drop behaviour, which is never a price and never a rank"
        ),
    ),
    "player_headshots": ArtifactSpec(
        artifact="player_headshots",
        schema_name="player_headshot_record",
        json_filename="player_headshots.json",
        # No CSV. A CSV is the export a reader opens in a spreadsheet, and a column of image
        # addresses is not a fantasy-football quantity; publishing one would also put the
        # provider's URLs into a file this site hands out, which is a distribution question
        # the portrait itself does not raise (ADR-087).
        csv_filename=None,
        key_fields=("build_id", "player_id"),
        sort_fields=("player_id",),
        description=(
            "Where each published player's public portrait lives, one row per canonical "
            "player. Decoration only: no field here can move a projection, a fair rank, a "
            "tier or an arbitrage score, and the id is the crosswalk the identity registry "
            "already holds rather than a new one (ADR-087)."
        ),
    ),
    "behavior_trend_series": ArtifactSpec(
        artifact="behavior_trend_series",
        schema_name="behavior_trend_series",
        json_filename="behavior_trend_series.json",
        # No CSV, for the same reason the market series has none: the record is a series, and
        # a row per point would be a different artifact from the one a reader asked to
        # export. The Opportunity Board's CSV already carries the day's counts, which is what
        # a spreadsheet wants.
        csv_filename=None,
        key_fields=("build_id", "player_id"),
        sort_fields=("player_id",),
        description=(
            "Retained per-player add/drop history, so the in-season momentum sparkline "
            "needs no vendor call. Keyed by player alone: an add count is the same "
            "transactions however points are scored, so a per-preset copy would be eight "
            "identical duplicates (ADR-089)."
        ),
    ),
    "player_usage": ArtifactSpec(
        artifact="player_usage",
        schema_name="player_usage",
        json_filename="player_usage.json",
        # No CSV, for the reason neither series has one: the record *is* a week-by-week
        # series, and flattening it would be a different artifact from the one a reader
        # asked to export (ADR-091).
        csv_filename=None,
        key_fields=("build_id", "player_id"),
        sort_fields=("player_id",),
        description=(
            "Observed role and production week by week under usage_signals_v1: snap, target, "
            "carry and air-yards share, attempts, fantasy points, the latest-game change rule "
            "and two sustainability readings. Observed facts from nflverse, never a model "
            "input or output (ADR-091)."
        ),
    ),
    "team_matchups": ArtifactSpec(
        artifact="team_matchups",
        schema_name="team_matchup",
        json_filename="team_matchups.json",
        # No CSV. The matchup is read beside a player on a card; a downloadable table of
        # sportsbook lines would be a redistribution step this project has no reason to
        # take while their upstream book is undocumented (ADR-091).
        csv_filename=None,
        key_fields=("build_id", "team"),
        sort_fields=("team",),
        description=(
            "Each team's next unplayed game under next_game_v1: opponent, venue, rest, and "
            "the posted spread and total as published context only. Never a model input "
            "(AGENTS.md section 8, ADR-091)."
        ),
    ),
    "weekly_projections": ArtifactSpec(
        artifact="weekly_projections",
        schema_name="weekly_projection",
        json_filename="weekly_projections.json",
        # No CSV. A row is a distribution plus a driver account, read by the Start/Sit tab;
        # flattening it would publish the sportsbook lines it carries as a table (ADR-096).
        csv_filename=None,
        key_fields=("build_id", "scoring_preset", "player_id"),
        sort_fields=("scoring_preset", "position", "player_id"),
        description=(
            "The weekly start/sit model's next-game distribution per player and scoring "
            "preset: seven quantiles given an appearance, an additive driver account of the "
            "median, the opponent reading and the official injury report beside it. A "
            "decision-layer model that reads sportsbook lines; no intrinsic model reads it "
            "(ADR-096)."
        ),
    ),
    "weekly_context": ArtifactSpec(
        artifact="weekly_context",
        schema_name="weekly_game_context",
        json_filename="weekly_context.json",
        # No CSV, like the weekly projections it sits beside (ADR-099).
        csv_filename=None,
        key_fields=("build_id", "team"),
        sort_fields=("team",),
        description=(
            "Each team's target-week game as published facts: the registry venue and its "
            "fixed roof type, the kickoff forecast with its provider, times and status, the "
            "listed lagged starters and notable skill players, and the typical-week reference "
            "the weekly explanations are measured against (ADR-099)."
        ),
    ),
    "season_actuals": ArtifactSpec(
        artifact="season_actuals",
        schema_name="season_actuals_record",
        json_filename="season_actuals.json",
        # A CSV, because these are the plainest numbers on the site and a spreadsheet is
        # where a reader checks them (ADR-105).
        csv_filename="season_actuals.csv",
        key_fields=("build_id", "scoring_preset", "player_id"),
        sort_fields=("scoring_preset", "position", "season_position_rank", "player_id"),
        description=(
            "Season-to-date actual fantasy points, games played, points per game and the "
            "positional rank by points over every appearing player, per scoring preset, "
            "through the in-season cutoff. Observed facts; no model reads them (ADR-105)."
        ),
    ),
    "recent_form": ArtifactSpec(
        artifact="recent_form",
        schema_name="recent_form_record",
        json_filename="recent_form.json",
        # No CSV (ADR-113): a record is a six-week span and five windows with their evidence.
        # The Opportunity Board's filtered export writes the selected window's columns for
        # the rows on screen; the full board CSV carries season columns only, and says so.
        csv_filename=None,
        key_fields=("build_id", "scoring_preset", "player_id"),
        sort_fields=("scoring_preset", "position", "player_id"),
        description=(
            "Recent form per player and scoring preset: points, games and positional rank in "
            "the last 1, 2, 3, 4 and 6 completed calendar weeks over every appearing player, "
            "each span week's status, points and weekly rank, and a descriptive breakout "
            "category with its evidence. Observed facts and fixed heuristic thresholds; no "
            "model reads them (ADR-113)."
        ),
    ),
    "insights": ArtifactSpec(
        artifact="insights",
        schema_name="insight_story",
        json_filename="insights.json",
        # No CSV (ADR-116): a story is prose, a chart payload and its evidence. The numbers it
        # prints are the published usage, actuals, projections and ESPN readings, each of
        # which already has its own artifact.
        csv_filename=None,
        key_fields=("build_id", "scoring_preset", "story_id"),
        sort_fields=("scoring_preset", "family", "variant", "family_rank", "story_id"),
        description=(
            "Insights stories per scoring preset: deterministic findings over the build's "
            "published evidence with their qualification, numbers, chart payload, counterpoint "
            "and caveat. Downstream only; no model, value, rank, tier or decision reads them "
            "(ADR-116)."
        ),
    ),
    "scorecard": ArtifactSpec(
        artifact="scorecard",
        schema_name="scorecard_record",
        json_filename="scorecard.json",
        # No CSV (ADR-118): 45 rows a season-week, each with its own series, already printed as
        # a table by the one tab that reads them.
        csv_filename=None,
        key_fields=("build_id", "scoring_preset", "model", "position"),
        sort_fields=("scoring_preset", "model", "position"),
        description=(
            "How often each served model's ranking turned out right, beside the simple rule on "
            "the same pairs, per scoring preset and position. Observed accuracy; no model reads "
            "it (ADR-118)."
        ),
    ),
    "player_skill_tree": ArtifactSpec(
        artifact="player_skill_tree",
        schema_name="player_skill_metric",
        json_filename="player_skill_tree.json",
        # No CSV: a long table of readings with states, read by the card's Skill Tree.
        csv_filename=None,
        key_fields=("build_id", "player_id", "metric_id"),
        sort_fields=("position", "player_id", "metric_id"),
        description=(
            "The Skill Tree's readings: one record per player per metric, regular season "
            "through the cutoff, with each value's sample, state and (when qualified) its rank "
            "and percentile among qualified players at his position. Descriptive context; no "
            "model reads it (ADR-107)."
        ),
    ),
    "skill_tree_definitions": ArtifactSpec(
        artifact="skill_tree_definitions",
        schema_name="skill_tree_definition",
        json_filename="skill_tree_definitions.json",
        csv_filename=None,
        key_fields=("build_id", "position", "metric_id"),
        sort_fields=("position", "branch_order", "role", "order", "metric_id"),
        description=(
            "What each Skill Tree metric is at each position: its place in the tree, formula, "
            "source fields, minimum, cohort rule, interpretation and limitations, and this "
            "build's source status (ADR-107)."
        ),
    ),
    "espn_ownership": ArtifactSpec(
        artifact="espn_ownership",
        schema_name="espn_ownership_record",
        json_filename="espn_ownership.json",
        # No CSV of ESPN's numbers (ADR-112): the Opportunity Board's own export carries the
        # columns a reader looked at, beside the board's rows, and nothing more.
        csv_filename=None,
        key_fields=("build_id", "player_id"),
        sort_fields=("player_id",),
        description=(
            "ESPN's latest public roster and start percentages for each Opportunity Board "
            "player, with 1- and 7-day roster changes in percentage points and every absence "
            "a named state. Crowd interest in ESPN's leagues; never a model input (ADR-112)."
        ),
    ),
    "espn_ownership_series": ArtifactSpec(
        artifact="espn_ownership_series",
        schema_name="espn_ownership_series",
        json_filename="espn_ownership_series.json",
        csv_filename=None,
        key_fields=("build_id", "player_id"),
        sort_fields=("player_id",),
        description=(
            "Each player's retained ESPN roster/start readings over at most 28 days, one point "
            "per retained capture, for the card's trend chart (ADR-112)."
        ),
    ),
    "market_snapshot": ArtifactSpec(
        artifact="market_snapshot",
        schema_name="market_snapshot",
        json_filename="market_snapshot.json",
        csv_filename=None,
        key_fields=("source_id", "season", "scoring_preset", "league_size", "player_id"),
        sort_fields=("scoring_preset", "league_size", "market_adp", "player_id"),
        description=(
            "Point-in-time market prices. Phase 5 owns append-only retention (ADR-006); "
            "Phase 1 only proves the record contract round-trips."
        ),
    ),
}

#: ``build_metadata.json`` is a single object rather than an envelope of records, so it has
#: no :class:`ArtifactSpec`; it is serialized directly against its own schema.
BUILD_METADATA_FILENAME = "build_metadata.json"
BUILD_METADATA_SCHEMA = "build_metadata"


def spec_for(artifact: str) -> ArtifactSpec:
    try:
        return ARTIFACT_SPECS[artifact]
    except KeyError as exc:
        raise KeyError(f"unknown artifact {artifact!r}; known: {sorted(ARTIFACT_SPECS)}") from exc
