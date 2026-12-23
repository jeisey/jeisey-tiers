"""Grade rankings against results under ``right_calls_v1`` (:mod:`ffdraft.scorecard.rules`).

Pure: a frame of exam rows in, records out. An *exam* is one ranking graded once — one model,
one week, one scoring preset, one position.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt
import polars as pl

from ffdraft.scorecard.rules import (
    ALL_POSITIONS,
    BOOTSTRAP_DRAWS,
    BOOTSTRAP_INTERVAL,
    BOOTSTRAP_SEED,
    MODELS,
    POOL_DEPTH,
    POSITIONS,
    SCORECARD_RULE_VERSION,
    YARDSTICKS,
    verdict_for,
)

__all__ = ["EXAM_SCHEMA", "GradeResult", "count_right_calls", "grade_exams"]

FloatArray = npt.NDArray[np.float64]

#: One row per player per exam. ``ours`` and ``yardstick`` are scores: higher is ranked higher.
EXAM_SCHEMA: Mapping[str, Any] = {
    "model": pl.String,
    "week": pl.Int64,
    "scoring_preset": pl.String,
    "position": pl.String,
    "player_id": pl.String,
    "ours": pl.Float64,
    "yardstick": pl.Float64,
    "actual": pl.Float64,
}


@dataclass
class GradeResult:
    records: list[dict[str, Any]] = field(default_factory=list)
    #: ``model -> weeks graded``, for the build log.
    weeks: dict[str, list[int]] = field(default_factory=dict)


@dataclass
class _Exam:
    """One graded ranking: its pair matrices over the pool, and which players they are."""

    week: int
    players: list[str]
    decided: FloatArray
    ours: FloatArray
    yardstick: FloatArray


def _agreement(score: FloatArray, order: FloatArray) -> FloatArray:
    """1 where ``score`` puts the pair in the order that happened, 0.5 where it is level."""
    called = np.sign(score[:, None] - score[None, :])
    return np.where(called == 0, 0.5, (called == order).astype(np.float64))


def _exam(week: int, block: pl.DataFrame, depth: int) -> _Exam:
    pool = block.sort("yardstick", "player_id", descending=[True, False]).head(depth)
    actual = np.round(pool.get_column("actual").to_numpy().astype(np.float64), 2)
    order = np.sign(actual[:, None] - actual[None, :])
    decided = (order != 0).astype(np.float64)
    return _Exam(
        week=week,
        players=pool.get_column("player_id").to_list(),
        decided=decided,
        ours=_agreement(pool.get_column("ours").to_numpy().astype(np.float64), order) * decided,
        yardstick=_agreement(pool.get_column("yardstick").to_numpy().astype(np.float64), order)
        * decided,
    )


def count_right_calls(exam: _Exam) -> tuple[int, float, float]:
    """``(pairs, ours right, the simple rule's right)``. The matrices hold every pair twice."""
    return (
        round(float(exam.decided.sum()) / 2),
        float(exam.ours.sum()) / 2,
        float(exam.yardstick.sum()) / 2,
    )


def _gap_draws(exams: list[_Exam], seed: int) -> tuple[FloatArray, FloatArray]:
    """Bootstrap draws of ``(right calls gained, pairs)`` over one position's players."""
    players = sorted({player for exam in exams for player in exam.players})
    index = {player: position for position, player in enumerate(players)}
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(
        len(players),
        np.full(len(players), 1.0 / len(players)),
        size=BOOTSTRAP_DRAWS,
    ).astype(np.float64)
    gained = np.zeros(BOOTSTRAP_DRAWS)
    pairs = np.zeros(BOOTSTRAP_DRAWS)
    for exam in exams:
        drawn = weights[:, [index[player] for player in exam.players]]
        gained += ((drawn @ (exam.ours - exam.yardstick)) * drawn).sum(axis=1) / 2
        pairs += ((drawn @ exam.decided) * drawn).sum(axis=1) / 2
    return gained, pairs


def _interval(gained: FloatArray, pairs: FloatArray) -> tuple[float, float]:
    held = pairs > 0
    if not held.any():
        return (0.0, 0.0)
    low, high = np.quantile(gained[held] / pairs[held], BOOTSTRAP_INTERVAL)
    return (round(float(low), 4), round(float(high), 4))


def _rates(calls: int, ours: float, yardstick: float) -> dict[str, Any]:
    return {
        "calls": calls,
        "right_calls": ours,
        "yardstick_right_calls": yardstick,
        "right_rate": round(ours / calls, 4),
        "yardstick_rate": round(yardstick / calls, 4),
    }


def grade_exams(
    exams: pl.DataFrame,
    *,
    season: int,
    through_week: int,
    model_versions: Mapping[str, str],
    build_id: str,
    schema_version: str,
) -> GradeResult:
    """One record per scoring preset, model and position, plus the pooled ``ALL`` row.

    A rest-of-season or Start/Sit grade pools every week's exam. The draft was one ranking, so
    its grade is the season to date — the last week's exam — and its earlier weeks are how that
    grade got there, never added together.
    """
    result = GradeResult()
    if exams.is_empty():
        return result
    frame = exams.select([pl.col(name).cast(kind) for name, kind in EXAM_SCHEMA.items()])
    if frame.null_count().sum_horizontal().item():
        raise ValueError("an exam row needs a ranking, a simple-rule score and a result")
    keys = ["model", "week", "scoring_preset", "position", "player_id"]
    if frame.select(keys).is_duplicated().any():
        raise ValueError("a player may sit one exam once")

    grouped: dict[tuple[str, str, str], list[_Exam]] = {}
    for (preset, model, position, week), block in frame.sort(keys).group_by(
        "scoring_preset",
        "model",
        "position",
        "week",
        maintain_order=True,
    ):
        exam = _exam(int(str(week)), block, POOL_DEPTH[str(position)])
        if exam.decided.any():
            grouped.setdefault((str(preset), str(model), str(position)), []).append(exam)

    for preset in sorted({key[0] for key in grouped}):
        for model in MODELS:
            by_position = {
                position: sorted(grouped[(preset, model, position)], key=lambda exam: exam.week)
                for position in POSITIONS
                if (preset, model, position) in grouped
            }
            if not by_position:
                continue
            weeks = sorted({exam.week for held in by_position.values() for exam in held})
            result.weeks[model] = weeks
            draws: dict[str, tuple[FloatArray, FloatArray]] = {}
            for order, position in enumerate(POSITIONS):
                headline = _headline(model, by_position.get(position, []), weeks)
                if headline:
                    draws[position] = _gap_draws(headline, BOOTSTRAP_SEED + order)
            draws[ALL_POSITIONS] = (
                np.sum([gained for gained, _ in draws.values()], axis=0),
                np.sum([pairs for _, pairs in draws.values()], axis=0),
            )
            for position in (ALL_POSITIONS, *by_position):
                held = (
                    [exam for exams_ in by_position.values() for exam in exams_]
                    if position == ALL_POSITIONS
                    else by_position[position]
                )
                headline = _headline(model, held, weeks)
                if not headline:
                    continue
                low, high = _interval(*draws[position])
                totals = _rates(*_sum(headline))
                result.records.append(
                    {
                        "schema_version": schema_version,
                        "build_id": build_id,
                        "season": season,
                        "through_week": through_week,
                        "scoring_preset": preset,
                        "model": model,
                        "position": position,
                        "rule_version": SCORECARD_RULE_VERSION,
                        "model_version": model_versions[model],
                        "yardstick": YARDSTICKS[model],
                        "pool_size": (
                            sum(POOL_DEPTH[name] for name in by_position)
                            if position == ALL_POSITIONS
                            else POOL_DEPTH[position]
                        ),
                        **totals,
                        "gap": round(
                            (totals["right_calls"] - totals["yardstick_right_calls"])
                            / totals["calls"],
                            4,
                        ),
                        "gap_low": low,
                        "gap_high": high,
                        "verdict": verdict_for(low, high, totals["calls"]),
                        "weeks": [
                            {
                                "week": week,
                                **_rates(*_sum([exam for exam in held if exam.week == week])),
                            }
                            for week in weeks
                            if any(exam.week == week for exam in held)
                        ],
                    },
                )
    return result


def _headline(model: str, exams: list[_Exam], weeks: list[int]) -> list[_Exam]:
    """The exams a grade adds up: every one, or only the latest for the one draft."""
    return [exam for exam in exams if exam.week == weeks[-1]] if model == "draft" else exams


def _sum(exams: list[_Exam]) -> tuple[int, float, float]:
    counts = [count_right_calls(exam) for exam in exams]
    return (
        sum(pairs for pairs, _, _ in counts),
        sum(ours for _, ours, _ in counts),
        sum(yardstick for _, _, yardstick in counts),
    )
