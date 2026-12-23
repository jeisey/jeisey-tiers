"""Validation of ``scorecard`` (ADR-118): the counts add up, and the draft grade re-derives.

Independent of the builder: nothing here imports :mod:`ffdraft.scorecard`. The record checks
re-derive every rate, gap and verdict from the published counts, and hold ``ALL`` to the sum of
its positions. The cross check re-grades the draft board from two other published artifacts —
``arbitrage`` for the two rankings and ``season_actuals`` for the points — so a scorecard that
disagrees with the site's own numbers cannot ship. The pool depths and the graded league are
restated below and pinned to the builder's by ``tests/unit/test_scorecard.py``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import combinations
from math import comb
from typing import Any

from ffdraft.contracts import QualityCheck

__all__ = ["scorecard_cross_checks", "scorecard_record_checks"]

_STAGE = "artifacts.scorecard"
_POOL_DEPTH = {"QB": 24, "RB": 48, "WR": 60, "TE": 24}
_DRAFT_LEAGUE = "redraft-12"
_YARDSTICKS = {"draft": "adp", "ros": "season_points", "start_sit": "season_average"}
#: A rate is rounded to 0.0001 from exact counts.
_TOLERANCE = 0.00005 + 1e-9
_MIN_CALLS_FOR_VERDICT = 100
_COUNTS = ("calls", "right_calls", "yardstick_right_calls")


def _fail(check_id: str, message: str, offenders: Sequence[str], expected: str) -> QualityCheck:
    return QualityCheck.fail(
        check_id,
        stage=_STAGE,
        message=message,
        observed="; ".join(offenders[:8]) + (" …" if len(offenders) > 8 else ""),
        expected=expected,
    )


def _name(record: Mapping[str, Any]) -> str:
    return f"{record.get('scoring_preset')}/{record.get('model')}/{record.get('position')}"


def _rate_problems(name: str, row: Mapping[str, Any]) -> list[str]:
    problems = []
    calls = int(row["calls"])
    for count, rate in (("right_calls", "right_rate"), ("yardstick_right_calls", "yardstick_rate")):
        value = float(row[count])
        if value > calls or value * 2 != int(value * 2):
            problems.append(f"{name}: {count} {value} of {calls}")
        elif abs(float(row[rate]) - value / calls) > _TOLERANCE:
            problems.append(f"{name}: {rate} {row[rate]} is not {value}/{calls}")
    return problems


def _record_problems(record: Mapping[str, Any]) -> list[str]:
    name = _name(record)
    problems = _rate_problems(name, record)
    calls = int(record["calls"])
    gap = (float(record["right_calls"]) - float(record["yardstick_right_calls"])) / calls
    if abs(float(record["gap"]) - gap) > _TOLERANCE:
        problems.append(f"{name}: gap {record['gap']} is not {gap:.4f}")
    low, high = float(record["gap_low"]), float(record["gap_high"])
    if low > high:
        problems.append(f"{name}: interval {low} to {high}")
    verdict = "ahead" if low > 0 else "behind" if high < 0 else "too_close"
    if calls < _MIN_CALLS_FOR_VERDICT:
        verdict = "too_close"
    if record["verdict"] != verdict:
        problems.append(f"{name}: verdict {record['verdict']} for {low} to {high}")
    if record["yardstick"] != _YARDSTICKS[str(record["model"])]:
        problems.append(f"{name}: compared with {record['yardstick']}")

    weeks = list(record["weeks"])
    if record["position"] != "ALL":
        pool = _POOL_DEPTH[str(record["position"])]
        if int(record["pool_size"]) != pool:
            problems.append(f"{name}: pool of {record['pool_size']}, not {pool}")
        problems += [
            f"{name} week {week['week']}: {week['calls']} pairs from a pool that holds {most}"
            for most in (comb(pool, 2),)
            for week in weeks
            if int(week["calls"]) > most
        ]
    numbers = [int(week["week"]) for week in weeks]
    if numbers != sorted(set(numbers)):
        problems.append(f"{name}: weeks {numbers} are not ascending and distinct")
    # A rest-of-season board needs a finished week after it to be graded on.
    latest = int(record["through_week"]) - (1 if record["model"] == "ros" else 0)
    if numbers and numbers[-1] > latest:
        problems.append(f"{name}: week {numbers[-1]} graded with results through {latest}")
    for week in weeks:
        problems += _rate_problems(f"{name} week {week['week']}", week)
    counted = weeks[-1:] if record["model"] == "draft" else weeks
    for count in _COUNTS:
        total = sum(float(week[count]) for week in counted)
        if abs(total - float(record[count])) > 1e-6:
            problems.append(f"{name}: {count} {record[count]} but its weeks give {total}")
    return problems


def scorecard_record_checks(
    records: Sequence[Mapping[str, Any]],
    stage: str,
) -> list[QualityCheck]:
    """Rates, gaps, verdicts and totals, re-derived from the published counts."""
    del stage
    try:
        problems = [problem for record in records for problem in _record_problems(record)]
        grouped: dict[tuple[str, str], dict[str, Mapping[str, Any]]] = {}
        for record in records:
            key = (str(record["scoring_preset"]), str(record["model"]))
            grouped.setdefault(key, {})[str(record["position"])] = record
        for (preset, model), rows in sorted(grouped.items()):
            pooled = rows.get("ALL")
            parts = [row for position, row in rows.items() if position != "ALL"]
            if pooled is None or not parts:
                problems.append(f"{preset}/{model}: needs an ALL row and its positions")
                continue
            for count in ("pool_size", *_COUNTS):
                total = sum(float(row[count]) for row in parts)
                if abs(total - float(pooled[count])) > 1e-6:
                    problems.append(f"{preset}/{model}/ALL: {count} {pooled[count]} != {total}")
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        problems = [f"{type(exc).__name__}: {exc}"]
    if problems:
        return [
            _fail(
                "scorecard.arithmetic",
                "every rate, gap, verdict and total must follow from the published counts",
                problems,
                "rate = right / calls; ALL = the sum of its positions",
            ),
        ]
    return [
        QualityCheck.ok(
            "scorecard.records_valid",
            stage=_STAGE,
            message="every scorecard rate, gap, verdict and total follows from its counts",
            observed=f"{len(records)} record(s)",
        ),
    ]


def scorecard_cross_checks(envelopes: Mapping[str, Mapping[str, Any]]) -> list[QualityCheck]:
    """Re-grade the draft board from ``arbitrage`` and ``season_actuals``, where both ran."""
    scorecard = envelopes.get("scorecard")
    arbitrage = envelopes.get("arbitrage")
    actuals = envelopes.get("season_actuals")
    if scorecard is None:
        return []
    if arbitrage is None or actuals is None:
        # After the last scored week there is no in-season bundle to compare with (ADR-079).
        return []
    points = {
        (record["scoring_preset"], record["player_id"]): float(record["points"])
        for record in actuals.get("records", ())
    }
    actuals_weeks = {record.get("through_week") for record in actuals.get("records", ())}
    problems: list[str] = []
    compared = 0
    for record in scorecard.get("records", ()):
        if record.get("model") != "draft" or record.get("position") == "ALL":
            continue
        if {record.get("through_week")} != actuals_weeks:
            continue
        preset, position = record["scoring_preset"], record["position"]
        pool = sorted(
            (
                (float(row["market_adp"]), str(row["player_id"]), int(row["fair_rank"]))
                for row in arbitrage.get("records", ())
                if row.get("league_preset_id") == _DRAFT_LEAGUE
                and row.get("scoring_preset") == preset
                and row.get("position") == position
                and row.get("market_adp") is not None
            ),
        )[: _POOL_DEPTH[position]]
        calls, ours, market = 0, 0.0, 0.0
        for (adp_a, player_a, rank_a), (adp_b, player_b, rank_b) in combinations(pool, 2):
            scored_a = points.get((preset, player_a), 0.0)
            scored_b = points.get((preset, player_b), 0.0)
            if round(scored_a, 2) == round(scored_b, 2):
                continue
            calls += 1
            first = scored_a > scored_b
            ours += 0.5 if rank_a == rank_b else float((rank_a < rank_b) == first)
            market += 0.5 if adp_a == adp_b else float((adp_a < adp_b) == first)
        compared += 1
        observed = tuple(float(record[count]) for count in _COUNTS)
        if observed != (float(calls), ours, market):
            problems.append(f"{_name(record)}: {observed}, re-graded {(calls, ours, market)}")
    if problems:
        return [
            _fail(
                "scorecard.disagrees_with_sources",
                "the draft grade must follow from the published board, ADP and season points",
                problems,
                "the same calls, right calls and simple-rule right calls",
            ),
        ]
    return [
        QualityCheck.ok(
            "scorecard.agrees_with_sources",
            stage=_STAGE,
            message="the draft grade re-derives from the published board, ADP and season points",
            observed=f"{compared} grade(s) re-derived",
        ),
    ]
