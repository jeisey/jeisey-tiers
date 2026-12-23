"""``intrinsic-anchor-blend-v2``: two architectures averaged, then a depth-chart stage.

**Stage 1** averages predictive quantiles across five members, all fitted by the same code
that trains v1 (:func:`ffdraft.modeling.production.train_production_model`):

* one availability x performance hurdle, v1's architecture, on the v2 features (weight 1/2);
* four direct-total quantile models that differ only in seed (weight 1/2 between them).

The hurdle orders players better; the bagged direct model has lower error on the players who
get drafted. Bagging the hurdle as well was tried and bought nothing.

**Stage 2** corrects stage 1 for the depth chart as it stood at the anchor. Only seasons from
2025 on have one (ADR-018), too few to teach a boosted tree, so the stage is a ridge-penalised
median regression on the square-root scale with two coefficients per depth slot. It is fitted
on **out-of-fold** stage-1 predictions, and with no eligible season it is the identity.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
from numpy.typing import NDArray

from ffdraft.contracts.enums import DepthChartEra
from ffdraft.draft_v2.features import FEATURE_SET_VERSION, feature_set_hash, v2_feature_names
from ffdraft.modeling.calibration import HorizonNormalizedTarget, IdentityTarget, MonotoneOnly
from ffdraft.modeling.dataset import TARGET_COLUMN
from ffdraft.modeling.folds import DEFAULT_SEED
from ffdraft.modeling.metrics import QUANTILE_LEVELS
from ffdraft.modeling.production import (
    ARCHITECTURE_DIRECT,
    ARCHITECTURE_HURDLE,
    FeatureSchemaMismatch,
    ProductionModel,
    ProductionSpec,
    train_production_model,
)

__all__ = [
    "DEPTH_COLUMN",
    "DIRECT_BAGS",
    "MODEL_VERSION",
    "QUANTILE_COLUMNS",
    "AnchorBlendModel",
    "DepthStage",
    "fit_depth_stage",
    "member_specs",
    "train_anchor_blend",
    "train_members",
    "train_stage_one",
]

Floats = NDArray[np.float64]

MODEL_VERSION = "intrinsic-anchor-blend-v2"
ARTIFACT_SCHEMA = "anchor_blend_artifact_v1"
METADATA_FILE = "metadata.json"

DIRECT_BAGS = 4
HURDLE_WEIGHT = 0.5

DEPTH_COLUMN = "depth_rank_at_anchor"
#: The deepest slot with its own coefficients; everyone deeper, or absent from every depth
#: chart, shares the next one. Starters plus the first real backup at each position.
DEPTH_SLOTS: Mapping[str, int] = {"QB": 2, "RB": 4, "TE": 3, "WR": 6}
DEPTH_RIDGE = 5.0
#: The players a season's scoring level is measured on: one starter per club, two at receiver.
LEVEL_DEPTH: Mapping[str, int] = {"QB": 32, "RB": 32, "TE": 32, "WR": 64}
_DEPTH_ITERATIONS = 50
_RESIDUAL_FLOOR = 0.3

QUANTILE_COLUMNS: tuple[str, ...] = tuple(
    f"p{int(level * 100):02d}_points" for level in QUANTILE_LEVELS
)
_MEDIAN = QUANTILE_LEVELS.index(0.50)


def member_specs(seed: int = DEFAULT_SEED) -> tuple[ProductionSpec, ...]:
    """The five frozen stage-1 members, hurdle first."""
    calibration = MonotoneOnly().strategy_id
    hurdle = ProductionSpec(
        model_version=f"{MODEL_VERSION}/hurdle",
        architecture=ARCHITECTURE_HURDLE,
        calibration_strategy_id=calibration,
        target_scale_id=IdentityTarget().scale_id,
        seed=seed,
    )
    return (
        hurdle,
        *(
            replace(
                hurdle,
                model_version=f"{MODEL_VERSION}/direct-{bag}",
                architecture=ARCHITECTURE_DIRECT,
                target_scale_id=HorizonNormalizedTarget().scale_id,
                seed=seed + 1000 * bag,
            )
            for bag in range(1, DIRECT_BAGS + 1)
        ),
    )


def _member_weights(count: int) -> Floats:
    direct = count - 1
    return np.array([HURDLE_WEIGHT, *([(1.0 - HURDLE_WEIGHT) / direct] * direct)])


# -- stage 2 ----------------------------------------------------------------------------


def _depth_design(root: Floats, slot: NDArray[np.int64], slots: int) -> Floats:
    """An intercept and a slope per depth slot, on the square-root point scale."""
    bucket = np.clip(slot, 1, slots + 1)
    indicator = np.stack([bucket == k for k in range(1, slots + 2)], axis=1).astype(np.float64)
    return np.hstack([indicator, indicator * ((root - 6.0) / 6.0)[:, None]])


def _slots(frame: pl.DataFrame) -> NDArray[np.int64]:
    return frame[DEPTH_COLUMN].cast(pl.Int64).fill_null(99).to_numpy()


def _has_depth(season: int) -> bool:
    return DepthChartEra.for_season(season).supports_point_in_time_anchor


@dataclass(frozen=True)
class DepthStage:
    """Fitted coefficients per ``position-preset`` group, and the seasons they came from."""

    coefficients: Mapping[str, tuple[float, ...]] = field(default_factory=dict)
    seasons: tuple[int, ...] = ()
    rows: int = 0

    @property
    def fitted(self) -> bool:
        return bool(self.coefficients)

    def apply(self, quantiles: Floats, slot: NDArray[np.int64], position: str, key: str) -> Floats:
        """Shift every quantile by the median's correction on the square-root scale."""
        if key not in self.coefficients:
            return quantiles
        median = np.sqrt(np.maximum(quantiles[:, _MEDIAN], 0.0))
        design = _depth_design(median, slot, DEPTH_SLOTS[position])
        moved = np.maximum(median + design @ np.array(self.coefficients[key]), 0.0)
        shift = (moved - median)[:, None]
        shifted = np.maximum(np.sqrt(np.maximum(quantiles, 0.0)) + shift, 0.0) ** 2
        # A negative total is a real outcome; a downward correction must not raise it to zero.
        return np.sort(np.where((quantiles < 0.0) & (shift <= 0.0), quantiles, shifted), axis=1)


def _season_level(actual: Floats, median: Floats, depth: int) -> float:
    """How far a season's starters ran above stage 1, as a share of the projection.

    This differs from year to year without carrying over: across the 2018-2025 folds its
    lag-one correlation is between -0.42 and 0.19 by position. Learned from one season it
    would be passed on to the next as if it were a fact about depth charts.
    """
    starters = np.argsort(-median, kind="stable")[:depth]
    projected = np.sqrt(np.maximum(median[starters], 1.0))
    return float(np.median(np.sqrt(np.maximum(actual[starters], 0.0)) / projected - 1.0))


def _fit_depth_group(
    actual: Floats,
    median: Floats,
    slot: NDArray[np.int64],
    season: NDArray[np.int64],
    position: str,
) -> Floats:
    """Ridge-penalised median regression by iteratively reweighted least squares.

    The response is what the depth slot explains beyond the season's own scoring level.
    """
    root = np.sqrt(np.maximum(median, 0.0))
    design = _depth_design(root, slot, DEPTH_SLOTS[position])
    level = np.zeros(actual.size)
    for year in np.unique(season):
        own = season == year
        level[own] = _season_level(actual[own], median[own], LEVEL_DEPTH[position])
    response = np.sqrt(np.maximum(actual, 0.0)) - root * (1.0 + level)
    beta = np.zeros(design.shape[1])
    penalty = DEPTH_RIDGE * np.eye(design.shape[1])
    for _ in range(_DEPTH_ITERATIONS):
        weight = 1.0 / np.maximum(np.abs(response - design @ beta), _RESIDUAL_FLOOR)
        weighted = (design * weight[:, None]).T
        beta = np.linalg.solve(weighted @ design + penalty, weighted @ response)
    return beta


def fit_depth_stage(predictions: pl.DataFrame) -> DepthStage:
    """Fit stage 2 on out-of-fold stage-1 predictions joined to outcomes and depth slots.

    ``predictions`` carries ``season``, ``position``, ``scoring_preset``, the stage-1 quantile
    columns, :data:`DEPTH_COLUMN` and the target. Seasons without an anchor-time depth chart
    are ignored rather than trusted to the caller.
    """
    seasons = tuple(s for s in sorted(set(predictions["season"].to_list())) if _has_depth(s))
    usable = predictions.filter(pl.col("season").is_in(seasons))
    if usable.is_empty():
        return DepthStage()
    coefficients: dict[str, tuple[float, ...]] = {}
    for (position, preset), block in sorted(
        usable.group_by(["position", "scoring_preset"]),
        key=lambda item: item[0],
    ):
        block = block.sort("season", "player_id")
        beta = _fit_depth_group(
            block[TARGET_COLUMN].cast(pl.Float64).to_numpy(),
            block[QUANTILE_COLUMNS[_MEDIAN]].to_numpy(),
            _slots(block),
            block["season"].cast(pl.Int64).to_numpy(),
            str(position),
        )
        coefficients[f"{position}-{preset}"] = tuple(float(value) for value in beta)
    return DepthStage(coefficients=coefficients, seasons=seasons, rows=usable.height)


# -- the model --------------------------------------------------------------------------


@dataclass
class AnchorBlendModel:
    """The five stage-1 members and the depth stage, trained together."""

    members: tuple[ProductionModel, ...]
    depth: DepthStage = field(default_factory=DepthStage)
    feature_hash: str = field(default_factory=feature_set_hash)
    provenance: Mapping[str, Any] = field(default_factory=dict)

    @property
    def training_seasons(self) -> tuple[int, ...]:
        return self.members[0].training_seasons

    def assert_compatible(self) -> None:
        if self.feature_hash != feature_set_hash():
            raise FeatureSchemaMismatch(
                f"{MODEL_VERSION} was trained on {FEATURE_SET_VERSION} {self.feature_hash}; "
                f"this code declares {feature_set_hash()}",
            )

    def predict_stage_one(self, frame: pl.DataFrame, *, season: int) -> pl.DataFrame:
        blocks = [
            member.predict(frame, season=season).sort("scoring_preset", "player_id")
            for member in self.members
        ]
        stacked = np.stack([block.select(QUANTILE_COLUMNS).to_numpy() for block in blocks])
        blended = np.tensordot(_member_weights(len(blocks)), stacked, axes=1)
        return blocks[0].with_columns(
            pl.Series(name, blended[:, index]) for index, name in enumerate(QUANTILE_COLUMNS)
        )

    def predict(self, frame: pl.DataFrame, *, season: int) -> pl.DataFrame:
        """Season-total quantiles, in the shape :meth:`ProductionModel.predict` returns."""
        self.assert_compatible()
        stage_one = self.predict_stage_one(frame, season=season)
        if not self.depth.fitted or not _has_depth(season):
            return stage_one
        joined = stage_one.join(
            frame.select("player_id", "scoring_preset", DEPTH_COLUMN),
            on=["player_id", "scoring_preset"],
            how="left",
            validate="1:1",
        )
        blocks: list[pl.DataFrame] = []
        for (position, preset), block in joined.group_by(
            ["position", "scoring_preset"],
            maintain_order=True,
        ):
            quantiles = self.depth.apply(
                block.select(QUANTILE_COLUMNS).to_numpy(),
                _slots(block),
                str(position),
                f"{position}-{preset}",
            )
            blocks.append(
                block.drop(DEPTH_COLUMN).with_columns(
                    pl.Series(name, quantiles[:, index])
                    for index, name in enumerate(QUANTILE_COLUMNS)
                ),
            )
        return pl.concat(blocks).sort("scoring_preset", "player_id")

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        for index, member in enumerate(self.members):
            member.save(directory / f"member-{index}")
        payload = {
            "artifact_schema": ARTIFACT_SCHEMA,
            "model_version": MODEL_VERSION,
            "feature_set_version": FEATURE_SET_VERSION,
            "feature_set_hash": self.feature_hash,
            "training_seasons": list(self.training_seasons),
            "members": len(self.members),
            "hurdle_weight": HURDLE_WEIGHT,
            "depth_stage": {
                "coefficients": {k: list(v) for k, v in sorted(self.depth.coefficients.items())},
                "seasons": list(self.depth.seasons),
                "rows": self.depth.rows,
                "ridge": DEPTH_RIDGE,
                "slots": dict(DEPTH_SLOTS),
                "level_depth": dict(LEVEL_DEPTH),
            },
            "provenance": dict(self.provenance),
        }
        (directory / METADATA_FILE).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load(cls, directory: Path) -> AnchorBlendModel:
        payload = json.loads((directory / METADATA_FILE).read_text(encoding="utf-8"))
        if payload["artifact_schema"] != ARTIFACT_SCHEMA:
            raise FeatureSchemaMismatch(f"unknown artifact schema {payload['artifact_schema']}")
        depth = payload["depth_stage"]
        return cls(
            members=tuple(
                ProductionModel.load(directory / f"member-{index}")
                for index in range(int(payload["members"]))
            ),
            depth=DepthStage(
                coefficients={key: tuple(value) for key, value in depth["coefficients"].items()},
                seasons=tuple(depth["seasons"]),
                rows=int(depth["rows"]),
            ),
            feature_hash=str(payload["feature_set_hash"]),
            provenance=dict(payload["provenance"]),
        )


# -- training ---------------------------------------------------------------------------


def _train_one(job: tuple[pl.DataFrame, ProductionSpec, tuple[str, ...]]) -> ProductionModel:
    frame, spec, features = job
    return train_production_model(frame, spec=spec, features=features)


def _merge(
    parts: Sequence[ProductionModel],
    seasons: tuple[int, ...],
    *,
    v2: bool,
) -> ProductionModel:
    groups = {key: value for part in parts for key, value in part.groups.items()}
    return replace(
        parts[0],
        groups=dict(sorted(groups.items())),
        training_seasons=seasons,
        feature_set_version=FEATURE_SET_VERSION if v2 else parts[0].feature_set_version,
        feature_set_hash=feature_set_hash() if v2 else parts[0].feature_set_hash,
    )


def train_members(
    frame: pl.DataFrame,
    specs: Sequence[ProductionSpec],
    features: Sequence[str],
    *,
    workers: int = 1,
) -> tuple[ProductionModel, ...]:
    """Fit each spec, one process per position x preset group.

    The grouping changes wall-clock time and nothing else: groups never share a statistic, and
    every seed derives from the spec and the group's own name.
    """
    seasons = tuple(sorted(set(frame["season"].to_list())))
    blocks = frame.partition_by("position", "scoring_preset", maintain_order=True)
    jobs = [(block, spec, tuple(features)) for spec in specs for block in blocks]
    if workers <= 1:
        fitted = [_train_one(job) for job in jobs]
    else:
        # ``spawn``: forking after polars has started its thread pool deadlocks the child.
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            fitted = list(pool.map(_train_one, jobs))
    size = len(blocks)
    v2 = tuple(features) == v2_feature_names()
    return tuple(
        _merge(fitted[index * size : (index + 1) * size], seasons, v2=v2)
        for index in range(len(specs))
    )


def train_stage_one(frame: pl.DataFrame, *, workers: int = 1) -> AnchorBlendModel:
    return AnchorBlendModel(
        members=train_members(frame, member_specs(), v2_feature_names(), workers=workers),
    )


def train_anchor_blend(
    frame: pl.DataFrame,
    *,
    out_of_fold: pl.DataFrame,
    workers: int = 1,
    provenance: Mapping[str, Any] | None = None,
) -> AnchorBlendModel:
    """Train on every row of ``frame``; fit the depth stage on ``out_of_fold``.

    ``out_of_fold`` holds stage-1 predictions for training seasons, each made by a model fitted
    only on earlier seasons. In-sample predictions would make stage 1 look better than it is
    and teach the depth stage to trust it.
    """
    trained = set(frame["season"].to_list())
    foreign = sorted(set(out_of_fold["season"].to_list()) - trained)
    if foreign:
        raise ValueError(f"the depth stage was offered seasons outside training: {foreign}")
    model = train_stage_one(frame, workers=workers)
    return replace(model, depth=fit_depth_stage(out_of_fold), provenance=dict(provenance or {}))
