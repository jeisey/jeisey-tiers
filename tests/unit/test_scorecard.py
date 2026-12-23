"""The Scorecard (ADR-118): what counts as a right call, on whom, and against what."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from ffdraft.artifacts import scorecard_checks
from ffdraft.artifacts.scorecard_checks import scorecard_cross_checks, scorecard_record_checks
from ffdraft.contracts import CheckStatus
from ffdraft.pipeline import scorecard as pipeline
from ffdraft.quality import QualityGate
from ffdraft.scorecard import grade_exams, rules
from ffdraft.scorecard.exams import (
    POINTS_SCHEMA,
    contiguous_weeks,
    draft_exams,
    ros_exams,
    saved_projections,
    season_average,
    start_sit_exams,
)
from ffdraft.weekly.frozen import DECISION_POOL_DEPTH
from ffdraft.weekly.prospective import _b0

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "artifacts"
VERSIONS = {"draft": "d", "ros": "r", "start_sit": "s"}


def _exams(rows: list[tuple[str, int, str, str, float, float, float]]) -> pl.DataFrame:
    return pl.DataFrame(
        [
            {
                "model": model,
                "week": week,
                "scoring_preset": "PPR",
                "position": position,
                "player_id": player,
                "ours": ours,
                "yardstick": yardstick,
                "actual": actual,
            }
            for model, week, position, player, ours, yardstick, actual in rows
        ],
    )


def _grade(exams: pl.DataFrame, through_week: int = 9) -> dict[tuple[str, str], dict[str, Any]]:
    result = grade_exams(
        exams,
        season=2026,
        through_week=through_week,
        model_versions=VERSIONS,
        build_id="b",
        schema_version="1.0",
    )
    return {(record["model"], record["position"]): record for record in result.records}


def _points(rows: list[tuple[str, int, float]], preset: str = "PPR") -> pl.DataFrame:
    return pl.DataFrame(
        [
            {"player_id": player, "week": week, "scoring_preset": preset, "points": points}
            for player, week, points in rows
        ],
        schema=dict(POINTS_SCHEMA),
    )


def _saved(player: str, built: str, kickoff: str, q50: float, **extra: Any) -> dict[str, Any]:
    return {
        "player_id": player,
        "scoring_preset": "PPR",
        "position": "WR",
        "target_week": 5,
        "as_of_utc": built,
        "kickoff_utc": kickoff,
        "v1": {"q50": q50},
        "b0_inputs": {"games_to_date": 4.0, "ppg_to_date": 10.0},
        **extra,
    }


# ------------------------------------------------------------------------------ the measure


def test_a_right_call_is_the_higher_ranked_player_scoring_more():
    grade = _grade(
        _exams(
            [
                ("start_sit", 5, "WR", "a", 20, 1, 30.0),
                ("start_sit", 5, "WR", "b", 15, 2, 10.0),
                ("start_sit", 5, "WR", "c", 10, 3, 20.0),
            ],
        ),
    )[("start_sit", "WR")]
    # Ours: a>b right, a>c right, b>c wrong. The simple rule has c>b>a: only c>b is right.
    assert (grade["calls"], grade["right_calls"], grade["yardstick_right_calls"]) == (3, 2.0, 1.0)
    assert (grade["right_rate"], grade["yardstick_rate"], grade["gap"]) == (0.6667, 0.3333, 0.3333)


def test_level_scores_are_not_graded_and_a_level_ranking_is_half_right():
    grade = _grade(
        _exams(
            [
                ("start_sit", 5, "WR", "a", 12, 3, 10.0),
                ("start_sit", 5, "WR", "b", 12, 2, 8.0),
                # The same score to the cent as `b`: the pair decides nothing.
                ("start_sit", 5, "WR", "c", 5, 1, 8.0 + 1e-9),
            ],
        ),
    )[("start_sit", "WR")]
    assert (grade["calls"], grade["right_calls"], grade["yardstick_right_calls"]) == (2, 1.5, 2.0)


def test_the_simple_rule_picks_the_players_and_both_are_graded_on_them():
    depth = rules.POOL_DEPTH["QB"]
    rows = [
        ("start_sit", 5, "QB", f"p{index:02d}", float(index), float(100 - index), float(index))
        for index in range(depth + 5)
    ]
    grade = _grade(_exams(rows))[("start_sit", "QB")]
    # Our top five are outside the simple rule's 24 and are not graded for either.
    assert grade["calls"] == depth * (depth - 1) // 2
    assert grade["right_rate"] == 1.0
    assert grade["yardstick_rate"] == 0.0


def test_positions_are_never_compared_and_all_is_their_sum():
    grades = _grade(
        _exams(
            [
                ("start_sit", 5, "WR", "a", 2, 1, 30.0),
                ("start_sit", 5, "WR", "b", 1, 2, 10.0),
                ("start_sit", 5, "RB", "c", 2, 2, 5.0),
                ("start_sit", 5, "RB", "d", 1, 1, 50.0),
            ],
        ),
    )
    assert [grades[("start_sit", position)]["calls"] for position in ("ALL", "RB", "WR")] == [
        2,
        1,
        1,
    ]
    assert grades[("start_sit", "ALL")]["right_calls"] == 1.0


def test_weekly_models_add_their_weeks_up_and_the_draft_is_graded_once():
    rows = []
    for model in ("draft", "ros", "start_sit"):
        rows += [
            (model, 1, "WR", "a", 2, 1, 1.0),
            (model, 1, "WR", "b", 1, 2, 2.0),
            (model, 2, "WR", "a", 2, 1, 9.0),
            (model, 2, "WR", "b", 1, 2, 2.0),
        ]
    grades = _grade(_exams(rows))
    assert grades[("ros", "WR")]["calls"] == grades[("start_sit", "WR")]["calls"] == 2
    assert grades[("ros", "WR")]["right_rate"] == 0.5
    # One draft, one grade: the season to date, not week 1 and week 2 added together.
    assert (grades[("draft", "WR")]["calls"], grades[("draft", "WR")]["right_rate"]) == (1, 1.0)
    assert [week["right_rate"] for week in grades[("draft", "WR")]["weeks"]] == [0.0, 1.0]


def test_a_verdict_needs_a_clear_interval_and_enough_calls():
    assert rules.verdict_for(0.01, 0.2, 500) == "ahead"
    assert rules.verdict_for(-0.2, -0.01, 500) == "behind"
    assert rules.verdict_for(-0.01, 0.2, 500) == "too_close"
    assert rules.verdict_for(0.01, 0.2, rules.MIN_CALLS_FOR_VERDICT - 1) == "too_close"


def test_a_clear_edge_is_called_and_the_grade_is_reproducible():
    rows = [
        (
            "start_sit",
            week,
            "QB",
            f"p{index:02d}",
            float(index),
            float(index * 7 % 24),
            float(index),
        )
        for week in (4, 5, 6)
        for index in range(24)
    ]
    first, again = _grade(_exams(rows)), _grade(_exams(list(reversed(rows))))
    assert first == again
    assert first[("start_sit", "QB")]["verdict"] == "ahead"
    assert first[("start_sit", "QB")]["gap_low"] > 0


def test_an_incomplete_or_repeated_exam_row_is_refused():
    row = ("ros", 1, "WR", "a", 1.0, 1.0, 1.0)
    with pytest.raises(ValueError, match="once"):
        _grade(_exams([row, row]))
    with pytest.raises(ValueError, match="needs"):
        _grade(_exams([row]).with_columns(pl.lit(None, dtype=pl.Float64).alias("yardstick")))


def test_a_position_with_nothing_decided_has_no_record():
    grades = _grade(
        _exams(
            [
                ("draft", 1, "TE", "a", 2, 1, 4.0),
                ("draft", 1, "TE", "b", 1, 2, 2.0),
                ("draft", 2, "TE", "a", 2, 1, 6.0),
                ("draft", 2, "TE", "b", 1, 2, 6.0),
                ("draft", 2, "WR", "c", 2, 1, 6.0),
                ("draft", 2, "WR", "d", 1, 2, 1.0),
            ],
        ),
    )
    # The tight ends are level after week 2, so the draft has no season-to-date grade there.
    assert set(grades) == {("draft", "ALL"), ("draft", "WR")}


# --------------------------------------------------------------------------------- the exams


def test_a_late_week_holds_the_ones_after_it_back():
    assert contiguous_weeks([1, 2, 3, 5], first_week=1, last_week=17) == [1, 2, 3]
    assert contiguous_weeks([2, 3], first_week=1, last_week=17) == []
    assert contiguous_weeks(range(1, 19), first_week=1, last_week=17)[-1] == 17


def test_the_draft_exam_is_the_published_board_and_a_missed_season_scores_zero():
    def record(
        player: str, rank: int, adp: float | None, league: str = "redraft-12"
    ) -> dict[str, Any]:
        return {
            "player_id": player,
            "scoring_preset": "PPR",
            "position": "RB",
            "league_preset_id": league,
            "fair_rank": rank,
            "market_adp": adp,
        }

    exams = draft_exams(
        [
            record("a", 1, 9.0),
            record("hurt", 2, 1.5),
            record("unpriced", 3, None),
            record("a", 7, 9.0, league="redraft-10"),
        ],
        points=_points([("a", 1, 10.0), ("a", 2, 5.0), ("unpriced", 1, 40.0)]),
        weeks=[1, 2],
    ).sort("week", "player_id")
    assert exams.select("week", "player_id", "ours", "yardstick", "actual").rows() == [
        (1, "a", -1.0, -9.0, 10.0),
        (1, "hurt", -2.0, -1.5, 0.0),
        (2, "a", -1.0, -9.0, 15.0),
        (2, "hurt", -2.0, -1.5, 0.0),
    ]


def test_a_rest_of_season_board_is_graded_only_on_what_came_after_it():
    board = pl.DataFrame(
        [
            {"player_id": player, "scoring_preset": "PPR", "position": "WR", "projected": value}
            for player, value in (("a", 90.0), ("b", 80.0))
        ],
    )
    exams = ros_exams(
        {1: board, 2: board, 3: board},
        points=_points([("a", 1, 7.0), ("a", 2, 3.0), ("b", 3, 11.0), ("a", 4, 99.0)]),
        weeks=[1, 2, 3],
    ).sort("week", "player_id")
    assert exams.select("week", "player_id", "yardstick", "actual").rows() == [
        (1, "a", 7.0, 3.0),
        (1, "b", 0.0, 11.0),
        (2, "a", 10.0, 0.0),
        (2, "b", 0.0, 11.0),
    ], "week 3 is the newest board and week 4 has not finished"


def test_start_sit_uses_the_last_projection_saved_before_kickoff():
    kickoff = "2026-10-11T17:00:00Z"
    saved = saved_projections(
        [
            _saved("a", "2026-10-07T12:00:00Z", kickoff, 11.0),
            _saved("a", "2026-10-11T16:59:59Z", kickoff, 13.0),
            _saved("a", kickoff, kickoff, 99.0),
            _saved("a", "2026-10-12T12:00:00Z", kickoff, 98.0),
            _saved("no-kickoff", "2026-10-07T12:00:00Z", kickoff, 5.0, kickoff_utc=None),
        ],
    )
    assert [(row["player_id"], row["ours"]) for row in saved] == [("a", 13.0)]


def test_a_player_traded_mid_week_is_graded_once():
    saved = saved_projections(
        [
            _saved("a", "2026-10-07T12:00:00Z", "2026-10-09T00:15:00Z", 11.0, game_id="old"),
            _saved("a", "2026-10-09T12:00:00Z", "2026-10-11T17:00:00Z", 14.0, game_id="new"),
        ],
    )
    assert [row["ours"] for row in saved] == [14.0]


def test_a_player_who_did_not_appear_is_not_graded_on_a_start():
    saved = saved_projections(
        [
            _saved(player, "2026-10-07T12:00:00Z", "2026-10-11T17:00:00Z", 11.0)
            for player in ("played", "sat")
        ],
    )
    exams = start_sit_exams(saved, points=_points([("played", 5, 0.0)]), weeks=[4, 5])
    assert exams.get_column("player_id").to_list() == ["played"]


def test_the_shadow_challenger_is_never_read():
    """ADR-099 allows v2 two looks. A daily score of it would be a look every day."""

    class Untouchable:
        def __getattr__(self, name: str) -> Any:
            raise AssertionError(f"the shadow model was read: {name}")

    row = _saved("a", "2026-10-07T12:00:00Z", "2026-10-11T17:00:00Z", 11.0)
    assert saved_projections([{**row, "v2": Untouchable()}]) == saved_projections([row])
    package = Path(rules.__file__).parent
    assert not [path for path in package.glob("*.py") if '"v2"' in path.read_text("utf-8")]


@pytest.mark.parametrize("preset", ["STD", "HALF", "PPR"])
@pytest.mark.parametrize(
    "inputs",
    [
        {"games_to_date": 3.0, "ppg_to_date": 12.5, "prev1_fantasy_ppg_ppr": 9.0},
        {"games_to_date": 0.0, "prev1_fantasy_ppg_ppr": 9.0, "prev1_fantasy_ppg_std": 6.0},
        {"games_to_date": 0.0, "prev1_fantasy_ppg_ppr": 9.0, "prev1_fantasy_ppg_std": None},
        {},
    ],
)
def test_the_season_average_is_the_weekly_models_own_baseline(preset, inputs):
    row = {"scoring_preset": preset, "b0_inputs": inputs}
    assert season_average(row) == _b0(row)


# --------------------------------------------------------------------------------- the checks


def _fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def _failed(checks: list[Any]) -> list[str]:
    return [check.check_id for check in checks if check.status is CheckStatus.FAIL]


def test_the_graded_pool_is_the_one_the_weekly_model_was_judged_on():
    """Restated, not imported: only the orchestration layer may import the weekly package."""
    assert dict(rules.POOL_DEPTH) == dict(DECISION_POOL_DEPTH)


def test_the_checks_restate_the_builders_constants():
    assert dict(rules.POOL_DEPTH) == scorecard_checks._POOL_DEPTH
    assert dict(rules.YARDSTICKS) == scorecard_checks._YARDSTICKS
    assert scorecard_checks._DRAFT_LEAGUE == rules.DRAFT_LEAGUE_PRESET
    assert scorecard_checks._MIN_CALLS_FOR_VERDICT == rules.MIN_CALLS_FOR_VERDICT


def test_the_fixture_scorecard_passes_and_re_derives_from_the_site():
    envelopes = {name: _fixture(name) for name in ("scorecard", "arbitrage", "season_actuals")}
    assert _failed(scorecard_record_checks(envelopes["scorecard"]["records"], "s")) == []
    [check] = scorecard_cross_checks(envelopes)
    assert check.status is CheckStatus.PASS
    assert not (check.observed or "").startswith("0 ")


@pytest.mark.parametrize(
    "change",
    [
        {"right_rate": 0.99},
        {"right_calls": 0.25},
        {"calls": 10_000},
        {"gap": 0.5},
        {"gap_low": 0.4, "gap_high": -0.4},
        {"verdict": "ahead"},
        {"yardstick": "season_average"},
        {"pool_size": 24},
        {"through_week": 3},
    ],
)
def test_a_number_that_does_not_follow_from_the_counts_is_critical(change):
    records = copy.deepcopy(_fixture("scorecard")["records"])
    target = next(row for row in records if row["model"] == "draft" and row["position"] == "WR")
    target.update(change)
    assert _failed(scorecard_record_checks(records, "s")) == ["scorecard.arithmetic"]


def test_a_week_with_more_pairs_than_its_pool_holds_is_critical():
    records = copy.deepcopy(_fixture("scorecard")["records"])
    target = next(row for row in records if row["model"] == "ros" and row["position"] == "QB")
    target["weeks"][0]["calls"] = 277  # 24 quarterbacks make 276 pairs
    [check] = scorecard_record_checks(records, "s")
    assert check.status is CheckStatus.FAIL
    assert "from a pool that holds 276" in str(check.observed)


def test_a_draft_grade_the_published_board_does_not_support_is_critical():
    envelopes = {name: _fixture(name) for name in ("scorecard", "arbitrage", "season_actuals")}
    record = next(row for row in envelopes["arbitrage"]["records"] if row["position"] == "WR")
    for row in envelopes["season_actuals"]["records"]:
        if row["player_id"] == record["player_id"]:
            row["points"] = 999.0 if row["season_position_rank"] != 1 else 0.0
    assert _failed(scorecard_cross_checks(envelopes)) == ["scorecard.disagrees_with_sources"]


def test_the_scorecard_outlives_the_in_season_bundle():
    """After week 17 only the draft boards are built (ADR-079); the final grades still ship."""
    assert scorecard_cross_checks({"scorecard": _fixture("scorecard")}) == []


# ------------------------------------------------------------------------------- the pipeline


@pytest.fixture
def published(tmp_path: Path) -> Path:
    for name in ("arbitrage", "ros_tiers", "build_metadata"):
        (tmp_path / f"{name}.json").write_text(json.dumps(_fixture(name)), encoding="utf-8")
    (tmp_path / "scorecard.json").write_text("{}", encoding="utf-8")
    return tmp_path


NOW = datetime(2026, 11, 3, 12, tzinfo=UTC)


def _held(weeks: list[int]) -> Any:
    players = sorted({row["player_id"] for row in _fixture("arbitrage")["records"]})
    points = pl.concat(
        [
            _points(
                [
                    (player, week, float((index * 7 + week) % 23))
                    for index, player in enumerate(players)
                    for week in weeks
                ],
                preset,
            )
            for preset in ("STD", "HALF", "PPR")
        ],
    )
    return pipeline._Season(loaded=None, points=points, weeks=weeks)


def test_a_build_writes_its_own_bundle(published, monkeypatch):
    monkeypatch.setattr(pipeline, "_load_season", lambda *args: _held([1, 2, 3]))
    result = pipeline.run_scorecard_build(season=2026, out_dir=published, as_of=NOW)
    assert result.gate.passed
    envelope = json.loads((published / "scorecard.json").read_text(encoding="utf-8"))
    assert envelope["build_id"] == "2026w03-scorecard-20261103T120000Z"
    assert {record["model"] for record in envelope["records"]} == {"draft"}


@pytest.mark.parametrize(
    ("season", "expected"),
    [
        (lambda *args: _held([]), "scorecard.no_finished_week"),
        (lambda *args: 1 / 0, "scorecard.failed"),
    ],
)
def test_a_build_with_nothing_to_say_withholds_the_file_and_never_blocks_a_board(
    published,
    monkeypatch,
    season,
    expected,
):
    monkeypatch.setattr(pipeline, "_load_season", season)
    result = pipeline.run_scorecard_build(season=2026, out_dir=published, as_of=NOW)
    assert result.gate.passed
    assert _failed(result.gate.checks) == [expected]
    assert not (published / "scorecard.json").exists()


def test_a_draft_board_from_another_season_is_not_graded(published, monkeypatch):
    monkeypatch.setattr(pipeline, "_load_season", lambda *args: _held([1, 2]))
    result = pipeline.run_scorecard_build(season=2027, out_dir=published, as_of=NOW)
    assert _failed(result.gate.checks) == ["scorecard.failed"]


def test_a_rebuilt_board_that_is_not_the_published_one_is_not_graded(published):
    ranks = [
        row for row in _fixture("ros_tiers")["records"] if row["league_preset_id"] == "redraft-12"
    ]
    week = ranks[0]["through_week"]

    def rebuilt(sign: int) -> dict[int, pl.DataFrame]:
        return {
            week: pl.DataFrame(
                [
                    {
                        "player_id": row["player_id"],
                        "scoring_preset": row["scoring_preset"],
                        "position": row["position"],
                        "projected": float(sign * row["ros_position_rank"]),
                    }
                    for row in ranks
                ],
            ),
        }

    held = _held([1, 2, 3])
    gate = QualityGate()
    assert pipeline._boards_agree(rebuilt(-1), ranks, held, gate)
    assert _failed(gate.checks) == []
    assert not pipeline._boards_agree(rebuilt(1), ranks, held, gate)
    assert _failed(gate.checks) == ["scorecard.rebuilt_board_differs"]
    assert gate.passed
