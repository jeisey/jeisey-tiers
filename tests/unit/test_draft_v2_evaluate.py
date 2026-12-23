"""The arithmetic of the v1-v2 comparison and of the depth stage."""

from __future__ import annotations

import numpy as np
import polars as pl
import pytest

from ffdraft.draft_v2.evaluate import (
    HOLDOUT_PROTOCOL,
    clustered_bootstrap,
    compare,
    draft_pool,
    paired_cells,
    right_call_rate,
    scale_quantiles,
)
from ffdraft.draft_v2.model import (
    DEPTH_COLUMN,
    QUANTILE_COLUMNS,
    DepthStage,
    fit_depth_stage,
)
from ffdraft.modeling.bootstrap import paired_bootstrap
from ffdraft.modeling.dataset import TARGET_COLUMN

PRESETS = ("HALF", "PPR", "STD")
PLAYERS = 90


def _frames(noise: float, *, seed: int = 3) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """``(baseline, candidate, outcomes)``: the candidate's error is ``noise`` of the other's."""
    generator = np.random.default_rng(seed)
    rows, base, challenger = [], [], []
    for position in ("QB", "RB", "TE", "WR"):
        skill = np.sort(generator.gamma(1.5, 60.0, PLAYERS))[::-1]
        actual = np.maximum(skill + generator.normal(0, 25, PLAYERS), 0.0)
        wrong = generator.normal(0, 45, PLAYERS)
        for preset in PRESETS:
            for index in range(PLAYERS):
                key = {
                    "season": 2025,
                    "position": position,
                    "scoring_preset": preset,
                    "player_id": f"{position}{index:03d}",
                }
                rows.append({**key, TARGET_COLUMN: float(actual[index])})
                for target, scale in ((base, 1.0), (challenger, noise)):
                    centre = float(skill[index] + scale * wrong[index])
                    target.append(
                        key
                        | {
                            name: centre + 20.0 * step
                            for step, name in enumerate(QUANTILE_COLUMNS, start=-2)
                        },
                    )
    return pl.DataFrame(base), pl.DataFrame(challenger), pl.DataFrame(rows)


def test_a_better_model_passes_and_the_reverse_does_not() -> None:
    base, challenger, outcomes = _frames(0.2)
    won = compare(base, challenger, outcomes, model_id="x", window="w")
    lost = compare(challenger, base, outcomes, model_id="x", window="w")
    assert won.passed
    assert won.right_calls["candidate"] > won.right_calls["baseline"]
    assert not lost.passed


def test_identical_models_do_not_pass() -> None:
    base, _, outcomes = _frames(1.0)
    assert not compare(base, base, outcomes, model_id="x", window="w").passed


def test_a_missing_prediction_is_an_error_not_a_dropped_row() -> None:
    base, challenger, outcomes = _frames(0.5)
    with pytest.raises(ValueError, match="lack a prediction"):
        paired_cells(base, challenger.head(challenger.height - 1), outcomes)


def test_the_interval_treats_three_presets_as_one_player() -> None:
    """The presets here are copies, so tripling them must not narrow the interval."""
    base, challenger, outcomes = _frames(0.7)
    every = paired_cells(base, challenger, outcomes)
    one = [cell for cell in every if cell.key.endswith("PPR")]

    def width(delta) -> float:
        return delta["mae"].ci_high - delta["mae"].ci_low

    assert width(clustered_bootstrap(every)) == pytest.approx(width(clustered_bootstrap(one)))
    # What the existing bootstrap does with the same cells, and why it is not used here.
    assert width(paired_bootstrap(every, seed=1)) < 0.75 * width(clustered_bootstrap(every))


def test_the_pool_is_what_either_model_would_draft() -> None:
    base, challenger, _ = _frames(0.2)
    pool = draft_pool([base, challenger], HOLDOUT_PROTOCOL.pool_depth)
    alone = draft_pool([base], HOLDOUT_PROTOCOL.pool_depth)
    assert alone.height == 3 * sum(HOLDOUT_PROTOCOL.pool_depth.values())
    assert pool.height > alone.height
    assert alone.join(pool, on=alone.columns, how="anti").is_empty()


def test_right_calls_on_a_perfect_order() -> None:
    base, challenger, outcomes = _frames(0.5)
    perfect = outcomes.select(
        "season",
        "position",
        "scoring_preset",
        "player_id",
        *[pl.col(TARGET_COLUMN).alias(name) for name in QUANTILE_COLUMNS],
    )
    rate = right_call_rate(paired_cells(base, perfect, outcomes))
    assert rate["candidate"] == 1.0
    assert 0.5 < rate["baseline"] < 1.0


def test_scaling_is_the_same_for_every_quantile() -> None:
    base, _, _ = _frames(0.5)
    scaled = scale_quantiles(base, 15 / 17)
    for name in QUANTILE_COLUMNS:
        assert np.allclose(scaled[name].to_numpy(), base[name].to_numpy() * 15 / 17)


# -- the depth stage --------------------------------------------------------------------


def _depth_rows(season: int) -> pl.DataFrame:
    """RB1s score 40% more than stage 1 said and RB3s half as much."""
    generator = np.random.default_rng(9)
    rows = []
    for index in range(180):
        slot = 1 + index % 3
        median = float(generator.uniform(40, 200))
        rows.append(
            {
                "season": season,
                "player_id": f"p{index:03d}",
                "position": "RB",
                "scoring_preset": "PPR",
                DEPTH_COLUMN: slot,
                TARGET_COLUMN: median * {1: 1.4, 2: 1.0, 3: 0.5}[slot],
                **{
                    name: median * factor
                    for name, factor in zip(QUANTILE_COLUMNS, (0.3, 0.6, 1, 1.4, 1.8), strict=True)
                },
            },
        )
    return pl.DataFrame(rows)


def test_the_depth_stage_moves_starters_up_and_backups_down() -> None:
    stage = fit_depth_stage(_depth_rows(2025))
    quantiles = np.tile([30.0, 60.0, 100.0, 140.0, 180.0], (3, 1))
    moved = stage.apply(quantiles, np.array([1, 2, 3]), "RB", "RB-PPR")
    # Measured against that season's starters, most of whom are RB1s and RB2s.
    assert moved[0, 2] > moved[1, 2] + 15 > moved[2, 2] + 45
    assert (np.diff(moved, axis=1) >= 0).all()


def test_a_season_that_simply_scored_more_moves_nobody() -> None:
    """Every slot 30% above its projection is a high-scoring year, not a depth effect."""
    rows = _depth_rows(2025).with_columns(
        (pl.col(QUANTILE_COLUMNS[2]) * 1.3).alias(TARGET_COLUMN),
    )
    quantiles = np.tile([30.0, 60.0, 100.0, 140.0, 180.0], (3, 1))
    moved = fit_depth_stage(rows).apply(quantiles, np.array([1, 2, 3]), "RB", "RB-PPR")
    assert np.allclose(moved, quantiles, atol=1.0)


def test_a_season_without_an_anchor_depth_chart_teaches_nothing() -> None:
    assert not fit_depth_stage(_depth_rows(2024)).fitted


def test_an_unfitted_stage_and_an_unseen_group_change_nothing() -> None:
    quantiles = np.array([[1.0, 2.0, 3.0, 4.0, 5.0]])
    slot = np.array([1])
    assert DepthStage().apply(quantiles, slot, "RB", "RB-PPR") is quantiles
    fitted = fit_depth_stage(_depth_rows(2025))
    assert fitted.apply(quantiles, slot, "WR", "WR-PPR") is quantiles


def test_a_downward_correction_never_raises_a_negative_quantile() -> None:
    stage = fit_depth_stage(_depth_rows(2025))
    moved = stage.apply(np.array([[-4.0, 10.0, 60.0, 90.0, 120.0]]), np.array([3]), "RB", "RB-PPR")
    assert moved[0, 0] == -4.0
