"""What each model said, beside what then happened (ADR-118).

Three pure builders, one per model, each returning rows of
:data:`ffdraft.scorecard.grade.EXAM_SCHEMA`. ``points`` is one row per appearance — the
project's scoring of nflverse's weekly rows, plus a zero for a player with an offensive snap and
no statistic — and ``weeks`` the finished weeks, contiguous from week 1.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import polars as pl

from ffdraft.scorecard.grade import EXAM_SCHEMA
from ffdraft.scorecard.rules import DRAFT_LEAGUE_PRESET, POSITIONS
from ffdraft.timeutil import parse_utc

__all__ = [
    "POINTS_SCHEMA",
    "contiguous_weeks",
    "draft_exams",
    "ros_exams",
    "saved_projections",
    "season_average",
    "start_sit_exams",
]

POINTS_SCHEMA: Mapping[str, Any] = {
    "player_id": pl.String,
    "week": pl.Int64,
    "scoring_preset": pl.String,
    "points": pl.Float64,
}


def contiguous_weeks(complete: Iterable[int], *, first_week: int, last_week: int) -> list[int]:
    """The finished weeks from the first one on, stopping at the first gap.

    A season-to-date total over weeks 1-6 and 8 is not season to date, so a late week holds the
    ones after it back until it lands.
    """
    held = set(complete)
    weeks: list[int] = []
    for week in range(first_week, last_week + 1):
        if week not in held:
            break
        weeks.append(week)
    return weeks


def _totals(points: pl.DataFrame, first: int, last: int) -> pl.DataFrame:
    return (
        points.filter(pl.col("week").is_between(first, last))
        .group_by("player_id", "scoring_preset")
        .agg(pl.col("points").sum().alias("actual"))
    )


def _exam_rows(frame: pl.DataFrame, *, model: str, week: int) -> pl.DataFrame:
    return (
        frame.with_columns(pl.lit(model).alias("model"), pl.lit(week).alias("week"))
        .filter(pl.col("position").is_in(POSITIONS))
        .select([pl.col(name).cast(kind) for name, kind in EXAM_SCHEMA.items()])
    )


def _concat(frames: Sequence[pl.DataFrame]) -> pl.DataFrame:
    return pl.concat(frames) if frames else pl.DataFrame(schema=dict(EXAM_SCHEMA))


def draft_exams(
    arbitrage: Sequence[Mapping[str, Any]],
    *,
    points: pl.DataFrame,
    weeks: Sequence[int],
) -> pl.DataFrame:
    """The published draft board against season-to-date points, once per finished week.

    ``arbitrage`` are the published records, which hold both rankings: ``fair_rank`` and the
    average draft position at the draft cutoff. A player with no ADP has no simple-rule rank
    and is not graded. One who has not played has scored nothing, and is.
    """
    rows = [
        {
            "player_id": str(record["player_id"]),
            "scoring_preset": str(record["scoring_preset"]),
            "position": str(record["position"]),
            "ours": -float(record["fair_rank"]),
            "yardstick": -float(record["market_adp"]),
        }
        for record in arbitrage
        if record.get("league_preset_id") == DRAFT_LEAGUE_PRESET
        and record.get("fair_rank") is not None
        and record.get("market_adp") is not None
    ]
    if not rows:
        return _concat([])
    board = pl.DataFrame(rows)
    return _concat(
        [
            _exam_rows(
                board.join(
                    _totals(points, weeks[0], week),
                    on=["player_id", "scoring_preset"],
                    how="left",
                ).with_columns(pl.col("actual").fill_null(0.0)),
                model="draft",
                week=week,
            )
            for week in weeks
        ],
    )


def ros_exams(
    boards: Mapping[int, pl.DataFrame],
    *,
    points: pl.DataFrame,
    weeks: Sequence[int],
) -> pl.DataFrame:
    """Each week's rest-of-season board against everything scored since.

    ``boards`` maps a cutoff week to its board: ``player_id``, ``scoring_preset``, ``position``
    and ``projected`` — the model's median points remaining. The simple rule is points scored
    through the cutoff. The newest board has nothing to be graded on yet.
    """
    frames = []
    for week in weeks[:-1]:
        board = boards.get(week)
        if board is None or board.is_empty():
            continue
        frames.append(
            _exam_rows(
                board.join(
                    _totals(points, weeks[0], week).rename({"actual": "yardstick"}),
                    on=["player_id", "scoring_preset"],
                    how="left",
                )
                .join(
                    _totals(points, week + 1, weeks[-1]),
                    on=["player_id", "scoring_preset"],
                    how="left",
                )
                .with_columns(
                    pl.col("projected").alias("ours"),
                    pl.col("yardstick").fill_null(0.0),
                    pl.col("actual").fill_null(0.0),
                ),
                model="ros",
                week=week,
            ),
        )
    return _concat(frames)


def saved_projections(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The last Start/Sit projection saved before each player's kickoff, one per week.

    ``rows`` are the retained weekly records. Only the **served** model's median is read; the
    shadow challenger beside it in the same record is not looked at here or anywhere in this
    package, because its prospective evaluation allows two looks and a daily score would be a
    look every day (``frozen_v2.PROSPECTIVE_HOLDOUT``).

    One row per player and week, not per game: a player traded mid-week has a record for each
    club's game and played in one of them.
    """
    best: dict[tuple[str, str, int], tuple[Any, dict[str, Any]]] = {}
    for row in rows:
        served, kickoff = row.get("v1"), row.get("kickoff_utc")
        if kickoff is None or not isinstance(served, Mapping) or served.get("q50") is None:
            continue
        built = parse_utc(str(row["as_of_utc"]))
        if built >= parse_utc(str(kickoff)):
            continue
        key = (str(row["player_id"]), str(row["scoring_preset"]), int(row["target_week"]))
        held = best.get(key)
        if held is not None and held[0] >= built:
            continue
        best[key] = (
            built,
            {
                "player_id": key[0],
                "scoring_preset": key[1],
                "week": key[2],
                "position": str(row["position"]),
                "ours": float(served["q50"]),
                "yardstick": season_average(row),
            },
        )
    return [best[key][1] for key in sorted(best)]


def season_average(row: Mapping[str, Any]) -> float:
    """Points per game so far; before a first game, last season's; else zero.

    The weekly model's own B0 baseline, from the inputs saved with the projection
    (``frozen.BASELINE_IDS``), so the pool is the one that model was judged on.
    """
    inputs = row.get("b0_inputs") or {}
    if inputs.get("games_to_date") and inputs.get("ppg_to_date") is not None:
        return float(inputs["ppg_to_date"])
    std, ppr = inputs.get("prev1_fantasy_ppg_std"), inputs.get("prev1_fantasy_ppg_ppr")
    preset = row.get("scoring_preset")
    if preset == "HALF":
        return 0.0 if std is None or ppr is None else (float(std) + float(ppr)) / 2
    prior = std if preset == "STD" else ppr
    return 0.0 if prior is None else float(prior)


def start_sit_exams(
    projections: Sequence[Mapping[str, Any]],
    *,
    points: pl.DataFrame,
    weeks: Sequence[int],
) -> pl.DataFrame:
    """Each finished week's saved projections against that week's points, for those who played."""
    if not projections:
        return _concat([])
    board = pl.DataFrame(list(projections)).with_columns(pl.col("week").cast(pl.Int64))
    joined = board.join(
        points.rename({"points": "actual"}),
        on=["player_id", "scoring_preset", "week"],
        how="inner",
    )
    return _concat(
        [
            _exam_rows(joined.filter(pl.col("week") == week), model="start_sit", week=week)
            for week in weeks
        ],
    )
