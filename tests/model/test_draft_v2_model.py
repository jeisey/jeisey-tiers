"""``intrinsic-anchor-blend-v2``: train, blend, store and refuse."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from ffdraft.draft_v2 import model as model_module
from ffdraft.draft_v2.features import (
    ANCHOR_FEATURES,
    ENGINEERED_FEATURES,
    STATUS_FEATURES,
    feature_set_hash,
    v2_feature_names,
)
from ffdraft.draft_v2.model import (
    DEPTH_COLUMN,
    DIRECT_BAGS,
    QUANTILE_COLUMNS,
    AnchorBlendModel,
    member_specs,
    train_anchor_blend,
    train_members,
)
from ffdraft.modeling.dataset import TARGET_COLUMN
from ffdraft.modeling.features import core_feature_selection
from ffdraft.modeling.frozen import PRODUCTION_SPEC
from ffdraft.modeling.production import FeatureSchemaMismatch


@pytest.fixture(scope="module")
def frame(synthetic_modeling_dataset) -> pl.DataFrame:
    generator = np.random.default_rng(5)
    base = synthetic_modeling_dataset.frame.filter(
        pl.col("position").is_in(["QB", "RB"]) & (pl.col("scoring_preset") == "PPR"),
    ).sort("season", "scoring_preset", "position", "player_id")
    return base.with_columns(
        *[
            pl.Series(name, generator.normal(size=base.height))
            for name in (*ANCHOR_FEATURES, *STATUS_FEATURES, *ENGINEERED_FEATURES)
        ],
        pl.Series(DEPTH_COLUMN, generator.integers(1, 6, base.height)),
    )


def _small(specs):
    return tuple(replace(spec, num_boost_round=15, composition_draws=200) for spec in specs)


@pytest.fixture(scope="module")
def trained(frame) -> AnchorBlendModel:
    patch = pytest.MonkeyPatch()
    patch.setattr(model_module, "member_specs", lambda: _small(member_specs()))
    train = frame.filter(pl.col("season") <= 2022)
    try:
        model = train_anchor_blend(train, out_of_fold=train.head(0))
    finally:
        patch.undo()
    return replace(
        model,
        depth=model_module.fit_depth_stage(
            train.filter(pl.col("season") == 2022).with_columns(
                pl.lit(2025).alias("season"),
                *[
                    # Starters were projected at half of what everyone else was.
                    (
                        pl.col(TARGET_COLUMN)
                        * factor
                        * pl.when(pl.col(DEPTH_COLUMN) == 1).then(0.5).otherwise(1.0)
                    ).alias(name)
                    for name, factor in zip(QUANTILE_COLUMNS, (0.2, 0.4, 0.6, 0.8, 1), strict=True)
                ],
            ),
        ),
    )


def _rows(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.filter(pl.col("season") == 2023)


def test_the_members_are_one_hurdle_and_bagged_directs() -> None:
    specs = member_specs()
    assert [spec.is_hurdle for spec in specs] == [True] + [False] * DIRECT_BAGS
    assert len({spec.seed for spec in specs}) == len(specs)
    # The hurdle is v1's architecture; only its inputs differ.
    first, v1 = specs[0], PRODUCTION_SPEC
    assert replace(first, model_version=v1.model_version) == v1


def test_stage_one_is_the_weighted_mean_of_its_members(trained, frame) -> None:
    rows = _rows(frame)
    stage_one = trained.predict_stage_one(rows, season=2023)
    members = [
        member.predict(rows, season=2023).sort("scoring_preset", "player_id")
        for member in trained.members
    ]
    median = [member[QUANTILE_COLUMNS[2]].to_numpy() for member in members]
    expected = 0.5 * median[0] + 0.5 * np.mean(median[1:], axis=0)
    assert np.allclose(stage_one[QUANTILE_COLUMNS[2]].to_numpy(), expected)


def test_quantiles_never_cross(trained, frame) -> None:
    quantiles = trained.predict(_rows(frame), season=2025).select(QUANTILE_COLUMNS).to_numpy()
    assert (np.diff(quantiles, axis=1) >= 0).all()


def test_the_depth_stage_needs_a_season_that_has_a_depth_chart(trained, frame) -> None:
    rows = _rows(frame)
    assert trained.predict(rows, season=2023).equals(trained.predict_stage_one(rows, season=2023))
    corrected = trained.predict(rows, season=2025)
    plain = trained.predict_stage_one(rows, season=2025)
    assert corrected["player_id"].to_list() == plain["player_id"].to_list()
    assert not np.allclose(corrected[QUANTILE_COLUMNS[2]], plain[QUANTILE_COLUMNS[2]])


def test_a_saved_model_predicts_the_same(trained, frame, tmp_path: Path) -> None:
    trained.save(tmp_path / "model")
    loaded = AnchorBlendModel.load(tmp_path / "model")
    assert loaded.depth == trained.depth
    assert loaded.training_seasons == trained.training_seasons
    rows = _rows(frame)
    before = trained.predict(rows, season=2025).select(QUANTILE_COLUMNS).to_numpy()
    after = loaded.predict(rows, season=2025).select(QUANTILE_COLUMNS).to_numpy()
    assert np.allclose(before, after)


def test_another_feature_set_is_refused(trained, frame) -> None:
    with pytest.raises(FeatureSchemaMismatch):
        replace(trained, feature_hash="0" * 16).predict(_rows(frame), season=2023)
    assert trained.feature_hash == feature_set_hash()


def test_the_depth_stage_refuses_seasons_the_model_did_not_train_on(frame) -> None:
    with pytest.raises(ValueError, match="outside training"):
        train_anchor_blend(
            frame.filter(pl.col("season") <= 2021),
            out_of_fold=frame.filter(pl.col("season") == 2022),
        )


def test_worker_processes_change_nothing(frame) -> None:
    train = frame.filter(pl.col("season") <= 2022)
    specs = _small(member_specs())[:1]
    rows = _rows(frame)
    one, two = (
        train_members(train, specs, v2_feature_names(), workers=workers)[0].predict(
            rows,
            season=2023,
        )
        for workers in (1, 2)
    )
    assert one.equals(two)


def test_v2_adds_to_v1s_inputs_and_removes_none() -> None:
    core = core_feature_selection().included
    assert v2_feature_names()[: len(core)] == tuple(core)
