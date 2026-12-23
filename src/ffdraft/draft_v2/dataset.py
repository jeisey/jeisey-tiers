"""Assemble the v2 modelling frame, with outcomes kept out of the feature path.

:func:`load_inputs` never requests the target season's statistics when that season is not
finished, so a frame for the current season cannot contain them. Outcomes for a season in
progress come only from :func:`outcomes_through_week`, which the evaluation calls after every
prediction has been made.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import polars as pl

from ffdraft.anchors import build_season_anchors
from ffdraft.config import AppConfig, load_app_config
from ffdraft.draft_v2.anchor_teams import load_raw_snapshots, load_snapshot_registry
from ffdraft.draft_v2.features import add_engineered, build_v2_features
from ffdraft.draft_v2.model import DEPTH_COLUMN
from ffdraft.features.build import HistoricalSources, build_feature_table
from ffdraft.features.sources import load_historical_sources
from ffdraft.labels import build_fantasy_labels
from ffdraft.modeling.dataset import TARGET_COLUMN
from ffdraft.modeling.features import core_feature_selection
from ffdraft.scoring.horizon import fantasy_horizon
from ffdraft.sources.nflverse_history import NflverseWeeklyStatsAdapter
from ffdraft.sources.nflverse_http import nflverse_loaders

__all__ = [
    "SnapshotCoverageError",
    "V2Inputs",
    "assemble_features",
    "attach_outcomes",
    "load_inputs",
    "outcomes_through_week",
]

FIRST_SEASON = 2014
_KEYS = ("season", "player_id", "gsis_id", "display_name", "position", "rookie_flag")


class SnapshotCoverageError(ValueError):
    """A season that will be predicted has no anchor-team snapshot."""


@dataclass(frozen=True)
class V2Inputs:
    """Feature rows for every season, one per player and scoring preset; no outcomes."""

    frame: pl.DataFrame
    sources: HistoricalSources
    config: AppConfig
    #: The one season whose statistics were not loaded, if any.
    unfinished_season: int | None


def assemble_features(
    sources: HistoricalSources,
    raw_snapshots: dict[int, pl.DataFrame],
    *,
    config: AppConfig,
    seasons: Sequence[int],
) -> pl.DataFrame:
    """v1's feature table, the v2 columns and one row per scoring preset."""
    table = build_feature_table(sources, config=config, seasons=seasons).features
    extra = build_v2_features(table, sources, raw_snapshots, config=config)
    columns = dict.fromkeys((*_KEYS, DEPTH_COLUMN, *core_feature_selection().included))
    wide = table.select(list(columns)).join(
        extra,
        on=["season", "player_id"],
        how="left",
        validate="1:1",
    )
    presets = pl.DataFrame({"scoring_preset": sorted(str(p) for p in config.league.scoring)})
    frame = add_engineered(wide.join(presets, how="cross"))
    return frame.sort("season", "scoring_preset", "position", "player_id")


def load_inputs(
    *,
    last_season: int,
    unfinished: bool,
    snapshot_cache: Path,
    first_season: int = FIRST_SEASON,
    as_of: datetime | None = None,
) -> V2Inputs:
    """Fetch sources and build features for ``first_season`` through ``last_season``."""
    config = load_app_config()
    seasons = list(range(first_season, last_season + 1))
    sources = load_historical_sources(
        target_seasons=seasons,
        as_of=as_of,
        include_target_statistics=not unfinished,
    ).sources
    anchors = build_season_anchors(sources.schedule, seasons)
    snapshots = load_raw_snapshots(load_snapshot_registry(), anchors, snapshot_cache)
    if last_season not in snapshots:
        raise SnapshotCoverageError(
            f"no anchor-team snapshot is pinned for {last_season}; add one to "
            "config/anchor-team-snapshots.yaml (docs/OPERATIONS.md, draft model v2)",
        )
    return V2Inputs(
        frame=assemble_features(sources, snapshots, config=config, seasons=seasons),
        sources=sources,
        config=config,
        unfinished_season=last_season if unfinished else None,
    )


def attach_outcomes(inputs: V2Inputs, seasons: Sequence[int]) -> pl.DataFrame:
    """Rows of finished ``seasons`` with their season totals. Refuses the unfinished one."""
    if inputs.unfinished_season is not None and inputs.unfinished_season in set(seasons):
        raise ValueError(f"season {inputs.unfinished_season} is not finished; it has no label")
    rows = inputs.frame.filter(pl.col("season").is_in(list(seasons)))
    return _label(rows, inputs.sources.weekly_stats, inputs.config)


def _label(rows: pl.DataFrame, weekly: pl.DataFrame, config: AppConfig) -> pl.DataFrame:
    eligible = rows.select("season", "player_id", "gsis_id", "position").unique()
    labels = build_fantasy_labels(eligible, weekly, config.league.scoring)
    return rows.join(
        labels.select(
            "season",
            "player_id",
            "scoring_preset",
            pl.col("actual_fantasy_points").alias(TARGET_COLUMN),
            "actual_games_played",
        ),
        on=["season", "player_id", "scoring_preset"],
        how="inner",
        validate="1:1",
    )


def outcomes_through_week(inputs: V2Inputs, season: int, last_week: int) -> pl.DataFrame:
    """``season`` rows with points scored through ``last_week``, a completed week.

    Raises unless every game of every week up to ``last_week`` has a final score in the
    schedule and every team that played has player rows: a partial week would credit some
    players with a game others have not had yet.
    """
    if not 1 <= last_week <= fantasy_horizon(season).last_week:
        raise ValueError(f"week {last_week} is outside the {season} fantasy horizon")
    loaders = nflverse_loaders()
    schedule = loaders.load_schedules([season]).filter(
        (pl.col("game_type") == "REG") & (pl.col("week") <= last_week),
    )
    unplayed = schedule.filter(pl.col("home_score").is_null()).height
    if unplayed or schedule.is_empty():
        raise ValueError(f"{unplayed} game(s) through week {last_week} have no final score")
    raw = loaders.load_player_stats(seasons=[season], summary_level="week")
    batch = NflverseWeeklyStatsAdapter().normalize(raw, retrieved_at=datetime.now().astimezone())
    weekly = batch.frame.filter(pl.col("week") <= last_week)
    played = pl.concat(
        [
            schedule.select("week", pl.col(side).alias("team"))
            for side in ("home_team", "away_team")
        ],
    ).with_columns(pl.col("week").cast(pl.Int32))
    absent = played.join(weekly.select("week", "team").unique(), on=["week", "team"], how="anti")
    if not absent.is_empty():
        raise ValueError(f"no player statistics for {absent.height} team-week(s)")
    return _label(inputs.frame.filter(pl.col("season") == season), weekly, inputs.config)
