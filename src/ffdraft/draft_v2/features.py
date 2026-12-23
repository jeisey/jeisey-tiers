"""The features ``intrinsic-anchor-blend-v2`` reads beyond v1's ``intrinsic_core_v1``.

For a row of target season Y every input is one of:

* a statistic from a season before Y;
* the final roster status of season Y-1;
* the season-Y NFL draft, held in April;
* the pinned anchor-team snapshot of season Y, committed before Y's anchor.

Season-Y statistics are filtered out by :func:`build_v2_features` before anything is computed,
so passing a frame that contains them changes nothing. ``tests/leakage/test_draft_v2_leakage.py``
proves that by perturbing them.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence

import polars as pl

from ffdraft.config import AppConfig, ScoringPreset
from ffdraft.contracts.enums import CheckStatus
from ffdraft.draft_v2.anchor_teams import FREE_AGENT, anchor_team_frame, normalize_team
from ffdraft.features.build import HistoricalSources
from ffdraft.features.lagged import (
    expected_points_by_season,
    horizon_filter,
    player_season_usage,
    team_season_context,
)
from ffdraft.modeling.features import core_feature_selection
from ffdraft.quality.forbidden import audit_intrinsic_feature_names

__all__ = [
    "ANCHOR_FEATURES",
    "ENGINEERED_FEATURES",
    "FEATURE_SET_VERSION",
    "STATUS_FEATURES",
    "add_engineered",
    "build_v2_features",
    "feature_set_hash",
    "v2_feature_names",
]

FEATURE_SET_VERSION = "intrinsic_anchor_v2"

#: Null for every season without a pinned snapshot; ``anchor_team_seen`` says which.
ANCHOR_FEATURES: tuple[str, ...] = (
    "anchor_team_seen",
    "anchor_free_agent",
    "anchor_team_changed",
    "anchor_room_rank",
    "anchor_room_size",
    "anchor_room_share",
    "anchor_room_others_xfp",
    "anchor_qb_xfp",
    "anchor_vacated_xfp",
    "anchor_team_prev_pass_attempts_pg",
    "anchor_team_prev_carries_pg",
    "anchor_team_prev_offense_tds_pg",
)

#: Final roster status of the previous season.
STATUS_FEATURES: tuple[str, ...] = (
    "prev_status_active",
    "prev_status_reserve",
    "prev_status_practice_squad",
    "prev_status_cut",
    "prev_status_retired",
)

#: Computed per scoring preset by :func:`add_engineered`, from columns already on the row.
ENGINEERED_FEATURES: tuple[str, ...] = (
    "shrunk_ppg",
    "shrunk_xfp",
    "neg_log_draft_slot",
    "age_from_26_sq",
    "inverse_prior_role",
)

#: Season weights and regression constant for the shrunk rates: 5/4/3 on the last three
#: seasons (Marcel's weights) against 40 weighted games of zero, i.e. eight games of the most
#: recent season. The trees learn the scale, so only the *relative* shrinkage matters.
_SEASON_WEIGHTS: Mapping[int, float] = {1: 5.0, 2: 4.0, 3: 3.0}
_SHRINKAGE_GAMES = 40.0
#: A player's strength inside his position room: the same rate, floored at a full season of
#: evidence so three good games cannot outrank a starter.
_ROOM_GAMES_FLOOR = 60.0
#: Draft capital, on the same scale: pick 1 is worth ~4 expected points per game, pick 50 ~1.5.
_ROOKIE_ROOM_VALUE = 4.0
_DRAFT_DECAY_PICKS = 50.0
_UNDRAFTED_SLOT = 300

_CARRIED = (
    "_weighted_points_std",
    "_weighted_points_ppr",
    "_weighted_xfp",
    "_weighted_games",
)
#: Later statuses lose to earlier ones when a traded player has several roster rows.
_STATUS_PRIORITY = {"ACT": 0, "INA": 1, "RES": 2, "DEV": 3, "RET": 4, "CUT": 5}


def v2_feature_names() -> tuple[str, ...]:
    """Every model input, in order. The forbidden-name audit runs over the result."""
    names = (
        *core_feature_selection().included,
        *ANCHOR_FEATURES,
        *STATUS_FEATURES,
        *ENGINEERED_FEATURES,
    )
    checks = audit_intrinsic_feature_names(names)
    blocked = [check for check in checks if check.status is CheckStatus.FAIL]
    if blocked:
        raise ValueError(f"forbidden model input: {blocked[0].message}")
    return names


def feature_set_hash() -> str:
    payload = {
        "version": FEATURE_SET_VERSION,
        "core": core_feature_selection().fingerprint(),
        "features": v2_feature_names(),
        "season_weights": sorted(_SEASON_WEIGHTS.items()),
        "constants": [
            _SHRINKAGE_GAMES,
            _ROOM_GAMES_FLOOR,
            _ROOKIE_ROOM_VALUE,
            _DRAFT_DECAY_PICKS,
            _UNDRAFTED_SLOT,
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def _season_rates(sources: HistoricalSources, config: AppConfig) -> pl.DataFrame:
    """Per ``(season, gsis_id)``: games, points per game, expected points and last team."""
    weekly = sources.weekly_stats
    usage = player_season_usage(weekly, config.league.scoring)
    expected = expected_points_by_season(sources.expected_points)
    last_team = (
        horizon_filter(weekly)
        .filter(pl.col("team").is_not_null())
        .sort("season", "gsis_id", "week")
        .group_by(["season", "gsis_id"], maintain_order=True)
        .agg(pl.col("team").last().alias("last_team"))
        .with_columns(normalize_team("last_team"))
    )
    return (
        usage.select(
            "season",
            "gsis_id",
            pl.col("games").cast(pl.Float64),
            pl.col(f"fantasy_points_{ScoringPreset.STD}").alias("points_std"),
            pl.col(f"fantasy_points_{ScoringPreset.PPR}").alias("points_ppr"),
        )
        .join(
            expected.select(
                "season",
                "gsis_id",
                (pl.col("expected_points") / pl.col("xfp_games")).alias("xfp_pg"),
            ),
            on=["season", "gsis_id"],
            how="left",
        )
        .join(last_team, on=["season", "gsis_id"], how="left")
    )


def _weighted_history(rates: pl.DataFrame, season: int) -> pl.DataFrame:
    weighted = rates.filter(pl.col("season").is_between(season - 3, season - 1)).with_columns(
        (season - pl.col("season"))
        .replace_strict(dict(_SEASON_WEIGHTS), return_dtype=pl.Float64)
        .alias("_w"),
    )
    return weighted.group_by("gsis_id").agg(
        (pl.col("points_std") * pl.col("_w")).sum().alias("_weighted_points_std"),
        (pl.col("points_ppr") * pl.col("_w")).sum().alias("_weighted_points_ppr"),
        (pl.col("xfp_pg") * pl.col("games") * pl.col("_w")).sum().alias("_weighted_xfp"),
        (pl.col("games") * pl.col("_w")).sum().alias("_weighted_games"),
    )


def _previous_status(roster: pl.DataFrame | None) -> pl.DataFrame:
    schema = {"gsis_id": pl.String, **dict.fromkeys(STATUS_FEATURES, pl.Float64)}
    if roster is None or roster.is_empty():
        return pl.DataFrame(schema=schema)
    one = (
        roster.filter(pl.col("status").is_not_null())
        .with_columns(
            pl.col("status")
            .replace_strict(_STATUS_PRIORITY, default=9, return_dtype=pl.Int64)
            .alias("_order"),
        )
        .sort("gsis_id", "_order", "team", nulls_last=True)
        .unique("gsis_id", keep="first", maintain_order=True)
    )
    status = pl.col("status")
    flags = {
        "prev_status_active": status.is_in(["ACT", "INA"]),
        "prev_status_reserve": status == "RES",
        "prev_status_practice_squad": status == "DEV",
        "prev_status_cut": status == "CUT",
        "prev_status_retired": status == "RET",
    }
    return one.select(
        "gsis_id",
        *[flags[name].cast(pl.Float64).alias(name) for name in STATUS_FEATURES],
    )


def _anchor_context(
    season: int,
    snapshot: pl.DataFrame,
    *,
    history: pl.DataFrame,
    rates: pl.DataFrame,
    positions: pl.DataFrame,
    drafted: pl.DataFrame,
    team_context: pl.DataFrame,
) -> pl.DataFrame:
    """What the anchor team implies for each player in the snapshot."""
    strength = snapshot.join(history, on="gsis_id", how="left").join(
        drafted,
        on="gsis_id",
        how="left",
    )
    strength = strength.with_columns(
        (
            (pl.col("_weighted_xfp") / pl.max_horizontal("_weighted_games", _ROOM_GAMES_FLOOR))
            .fill_null(0.0)
            .fill_nan(0.0)
            + _ROOKIE_ROOM_VALUE * pl.col("_draft_value").fill_null(0.0)
        ).alias("_strength"),
    )
    signed = strength.filter(pl.col("anchor_team") != FREE_AGENT).sort(
        ["anchor_team", "anchor_position", "_strength", "gsis_id"],
        descending=[False, False, True, False],
    )
    room = ["anchor_team", "anchor_position"]
    total = pl.col("_strength").sum().over(room)
    rooms = signed.with_columns(
        pl.int_range(1, pl.len() + 1).over(room).cast(pl.Float64).alias("anchor_room_rank"),
        pl.len().over(room).cast(pl.Float64).alias("anchor_room_size"),
        (total - pl.col("_strength")).alias("anchor_room_others_xfp"),
        (pl.col("_strength") / (total + 1e-6)).alias("anchor_room_share"),
    ).select(
        "gsis_id",
        "anchor_room_rank",
        "anchor_room_size",
        "anchor_room_others_xfp",
        "anchor_room_share",
    )
    quarterback = (
        signed.filter(pl.col("anchor_position") == "QB")
        .group_by("anchor_team")
        .agg(pl.col("_strength").max().alias("anchor_qb_xfp"))
    )
    # Expected points per scheduled game that last season's players produced for this team and
    # position and who are not on it any more: released, traded, retired or unsigned.
    previous = rates.filter(pl.col("season") == season - 1)
    departed = (
        previous.join(positions, on="gsis_id", how="left")
        .join(snapshot.select("gsis_id", "anchor_team"), on="gsis_id", how="left")
        .filter(pl.col("anchor_team").is_null() | (pl.col("anchor_team") != pl.col("last_team")))
        .group_by(
            pl.col("last_team").alias("anchor_team"),
            pl.col("position").alias("anchor_position"),
        )
        .agg(((pl.col("xfp_pg") * pl.col("games")).sum() / 17.0).alias("_vacated"))
    )
    volume = team_context.filter(pl.col("season") == season - 1).select(
        normalize_team("team").alias("anchor_team"),
        pl.col("team_pass_attempts_pg").alias("anchor_team_prev_pass_attempts_pg"),
        pl.col("team_carries_pg").alias("anchor_team_prev_carries_pg"),
        pl.col("team_offense_tds_pg").alias("anchor_team_prev_offense_tds_pg"),
    )
    signed_now = pl.col("anchor_team") != FREE_AGENT
    return (
        snapshot.join(previous.select("gsis_id", "last_team"), on="gsis_id", how="left")
        .join(rooms, on="gsis_id", how="left")
        .join(quarterback, on="anchor_team", how="left")
        .join(departed, on=room, how="left")
        .join(volume, on="anchor_team", how="left")
        .with_columns(
            pl.lit(1.0).alias("anchor_team_seen"),
            (~signed_now).cast(pl.Float64).alias("anchor_free_agent"),
            pl.when(signed_now & pl.col("last_team").is_not_null())
            .then((pl.col("anchor_team") != pl.col("last_team")).cast(pl.Float64))
            .alias("anchor_team_changed"),
            pl.when(signed_now).then(pl.col("_vacated").fill_null(0.0)).alias("anchor_vacated_xfp"),
        )
        .select("gsis_id", *ANCHOR_FEATURES)
    )


def build_v2_features(
    eligible: pl.DataFrame,
    sources: HistoricalSources,
    raw_snapshots: Mapping[int, pl.DataFrame],
    *,
    config: AppConfig,
    seasons: Sequence[int] | None = None,
) -> pl.DataFrame:
    """One row per ``(season, player_id)`` of ``eligible`` with the v2-only columns."""
    targets = sorted(set(eligible["season"].to_list()) if seasons is None else set(seasons))
    rates = _season_rates(sources, config)
    context = team_season_context(sources.weekly_stats, sources.schedule)
    positions = sources.player_master.select("gsis_id", "position").unique(
        "gsis_id",
        keep="none",
    )
    blocks: list[pl.DataFrame] = []
    for season in targets:
        rows = eligible.filter(pl.col("season") == season).select(
            "season",
            "player_id",
            "gsis_id",
        )
        # Nothing from the target season or later survives this line.
        past = rates.filter(pl.col("season") < season)
        history = _weighted_history(past, season)
        drafted = (
            sources.draft_picks.filter(
                (pl.col("draft_year") == season) & pl.col("gsis_id").is_not_null(),
            )
            .unique("gsis_id", keep="none")
            .select(
                "gsis_id",
                (-pl.col("draft_overall").cast(pl.Float64) / _DRAFT_DECAY_PICKS)
                .exp()
                .alias("_draft_value"),
            )
        )
        snapshot = anchor_team_frame(season, raw_snapshots, sources.draft_picks)
        block = rows.join(history, on="gsis_id", how="left").join(
            _previous_status(sources.rosters.get(season - 1)),
            on="gsis_id",
            how="left",
        )
        if snapshot is None:
            block = block.with_columns(
                *[pl.lit(None, dtype=pl.Float64).alias(name) for name in ANCHOR_FEATURES],
            )
        else:
            block = block.join(
                _anchor_context(
                    season,
                    snapshot,
                    history=history,
                    rates=past,
                    positions=positions,
                    drafted=drafted,
                    team_context=context.filter(pl.col("season") < season),
                ),
                on="gsis_id",
                how="left",
            )
        blocks.append(
            block.with_columns(
                pl.col("anchor_team_seen").fill_null(0.0),
                *[pl.col(name).fill_null(0.0) for name in _CARRIED],
            ).select("season", "player_id", *ANCHOR_FEATURES, *STATUS_FEATURES, *_CARRIED),
        )
    return pl.concat(blocks).sort("season", "player_id")


def add_engineered(frame: pl.DataFrame) -> pl.DataFrame:
    """Per-preset shrunk rates and three transforms, on a frame with ``scoring_preset``."""
    std, ppr = pl.col("_weighted_points_std"), pl.col("_weighted_points_ppr")
    points = (
        pl.when(pl.col("scoring_preset") == str(ScoringPreset.STD))
        .then(std)
        .when(pl.col("scoring_preset") == str(ScoringPreset.PPR))
        .then(ppr)
        .otherwise((std + ppr) / 2.0)
    )
    games = pl.col("_weighted_games") + _SHRINKAGE_GAMES
    return frame.with_columns(
        (points / games).alias("shrunk_ppg"),
        (pl.col("_weighted_xfp") / games).alias("shrunk_xfp"),
        (-pl.col("draft_overall").fill_null(_UNDRAFTED_SLOT).cast(pl.Float64).log()).alias(
            "neg_log_draft_slot",
        ),
        (pl.col("age_at_anchor") - 26.0).pow(2).alias("age_from_26_sq"),
        (1.0 / pl.col("prior_season_role_rank").fill_null(9).cast(pl.Float64)).alias(
            "inverse_prior_role",
        ),
    )
