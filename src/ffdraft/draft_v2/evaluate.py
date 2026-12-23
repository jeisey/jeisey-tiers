"""How ``intrinsic-anchor-blend-v2`` is compared with ``intrinsic-cb-hurdle-v1``.

Two comparisons use this module and the same arithmetic:

* **development**, rolling-origin folds 2018-2025. Every design choice was made here, so its
  numbers are optimistic and are not the proof;
* **the 2026 holdout**, scored once against points through the last completed week.
  :data:`HOLDOUT_PROTOCOL` was committed before those points were read.

**Intervals resample players, not rows.** A player has one row per scoring preset, and those
rows are nearly the same number three times. :func:`paired_bootstrap` draws each cell
independently, which treats them as three players and makes intervals too narrow, so
:func:`clustered_bootstrap` draws one set of players per season and position and applies it to
every preset. An interval still describes which players a season contained, and says nothing
about how much a different season would have differed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import polars as pl
from numpy.typing import NDArray

from ffdraft.draft_v2.features import v2_feature_names
from ffdraft.draft_v2.model import (
    MODEL_VERSION,
    QUANTILE_COLUMNS,
    AnchorBlendModel,
    member_specs,
    train_members,
)
from ffdraft.modeling.bootstrap import (
    CONFIDENCE,
    LOWER_IS_BETTER,
    BootstrapDelta,
    PairedCell,
    cell_seed,
    cell_statistics,
)
from ffdraft.modeling.dataset import TARGET_COLUMN
from ffdraft.modeling.features import core_feature_selection
from ffdraft.modeling.folds import DEFAULT_SEED
from ffdraft.modeling.frozen import PRODUCTION_SPEC
from ffdraft.modeling.gate import (
    PROMOTION_CRITERIA,
    GateResult,
    PositionalEvidence,
    evaluate_promotion_gate,
)
from ffdraft.modeling.metrics import QUANTILE_LEVELS, coverage, mae, spearman, top_k_recall

__all__ = [
    "BASELINE",
    "DEVELOPMENT_FOLDS",
    "HOLDOUT_PROTOCOL",
    "STAGE_ONE",
    "Comparison",
    "HoldoutProtocol",
    "clustered_bootstrap",
    "compare",
    "draft_pool",
    "paired_cells",
    "right_call_rate",
    "rolling_predictions",
    "scale_quantiles",
]

Floats = NDArray[np.float64]

DEVELOPMENT_FOLDS: tuple[int, ...] = tuple(range(2018, 2026))
BASELINE = PRODUCTION_SPEC.model_version
STAGE_ONE = f"{MODEL_VERSION}/stage-1"
_KEYS = ("season", "position", "scoring_preset", "player_id")
_MEDIAN = QUANTILE_COLUMNS[QUANTILE_LEVELS.index(0.50)]
_METRICS = ("mae", "mean_pinball", "spearman")


@dataclass(frozen=True)
class HoldoutProtocol:
    """Everything decided about the 2026 comparison before 2026 was scored."""

    version: str = "draft_v2_holdout_v1"
    season: int = 2026
    last_training_season: int = 2025
    #: The last week whose games were all final on 2026-12-23. The season runs to week 17, so
    #: both models' season-total quantiles are multiplied by the same 15/17.
    last_week: int = 15
    #: Players per position each model may nominate. The pool is the union of both lists, so
    #: neither model chooses which players it is judged on. About two draft rosters deep.
    pool_depth: Mapping[str, int] = field(
        default_factory=lambda: {"QB": 24, "RB": 60, "TE": 24, "WR": 72},
    )
    #: Starters a 12-team league plays, the flex split between RB and WR.
    replacement_rank: Mapping[str, int] = field(
        default_factory=lambda: {"QB": 12, "RB": 30, "TE": 12, "WR": 30},
    )
    #: Picks counted when asking how much value each board's early picks returned.
    board_picks: int = 100
    replicates: int = 2000
    seed: int = DEFAULT_SEED

    def rules(self) -> tuple[str, ...]:
        """The clauses, all of which must hold."""
        return (
            "every eligible player: phase3_promotion_v1 passes with player-clustered intervals",
            "drafted pool: macro MAE improves",
        )


HOLDOUT_PROTOCOL = HoldoutProtocol()


# -- predictions ------------------------------------------------------------------------


def rolling_predictions(
    frame: pl.DataFrame,
    folds: Sequence[int] = DEVELOPMENT_FOLDS,
    *,
    workers: int = 1,
) -> pl.DataFrame:
    """v1 and v2 stage-1 predictions for each fold, trained only on the seasons before it."""
    blocks: list[pl.DataFrame] = []
    for season in folds:
        train = frame.filter(pl.col("season") < season)
        rows = frame.filter(pl.col("season") == season)
        baseline = train_members(
            train,
            (PRODUCTION_SPEC,),
            core_feature_selection().included,
            workers=workers,
        )[0]
        members = train_members(train, member_specs(), v2_feature_names(), workers=workers)
        for model_id, predicted in (
            (BASELINE, baseline.predict(rows, season=season)),
            (
                STAGE_ONE,
                AnchorBlendModel(members=members).predict_stage_one(rows, season=season),
            ),
        ):
            blocks.append(
                predicted.select(
                    pl.lit(model_id).alias("model_id"),
                    pl.lit(season, dtype=pl.Int32).alias("season"),
                    "position",
                    "scoring_preset",
                    "player_id",
                    *QUANTILE_COLUMNS,
                ),
            )
    return pl.concat(blocks)


def scale_quantiles(predictions: pl.DataFrame, fraction: float) -> pl.DataFrame:
    """Season totals restated for a season that is ``fraction`` complete."""
    return predictions.with_columns(pl.col(name) * fraction for name in QUANTILE_COLUMNS)


def draft_pool(
    predictions: Sequence[pl.DataFrame],
    depth: Mapping[str, int],
) -> pl.DataFrame:
    """Rows inside any model's top ``depth`` by predicted median, as key columns."""
    nominated = [
        block.with_columns(
            pl.col(_MEDIAN)
            .rank("ordinal", descending=True)
            .over("season", "position", "scoring_preset")
            .alias("_rank"),
        )
        .filter(
            pl.col("_rank") <= pl.col("position").replace_strict(depth, return_dtype=pl.UInt32),
        )
        .select(_KEYS)
        for block in predictions
    ]
    return pl.concat(nominated).unique()


# -- comparison -------------------------------------------------------------------------


def paired_cells(
    baseline: pl.DataFrame,
    candidate: pl.DataFrame,
    outcomes: pl.DataFrame,
) -> list[PairedCell]:
    """One cell per season x position x preset, rows in player order.

    Every outcome row must have both predictions: a model that scores nothing for a player has
    failed on that player, and dropping the row would hide it.
    """
    joined = outcomes.select(*_KEYS, TARGET_COLUMN).join(
        baseline.select(*_KEYS, *QUANTILE_COLUMNS),
        on=list(_KEYS),
        how="left",
        validate="1:1",
    )
    joined = joined.join(
        candidate.select(*_KEYS, *QUANTILE_COLUMNS),
        on=list(_KEYS),
        how="left",
        suffix="_candidate",
        validate="1:1",
    )
    candidate_columns = [f"{name}_candidate" for name in QUANTILE_COLUMNS]
    missing = joined.filter(
        pl.any_horizontal(pl.col(*QUANTILE_COLUMNS, *candidate_columns).is_null()),
    ).height
    if missing:
        raise ValueError(f"{missing} evaluation row(s) lack a prediction from one of the models")
    cells: list[PairedCell] = []
    for (season, position, preset), block in sorted(
        joined.group_by(["season", "position", "scoring_preset"]),
        key=lambda item: str(item[0]),
    ):
        rows = block.sort("player_id")
        cells.append(
            PairedCell(
                key=f"{season}|{position}|{preset}",
                actual=rows[TARGET_COLUMN].cast(pl.Float64).to_numpy(),
                baseline_point=rows[_MEDIAN].to_numpy(),
                candidate_point=rows[f"{_MEDIAN}_candidate"].to_numpy(),
                baseline_quantiles=rows.select(QUANTILE_COLUMNS).to_numpy(),
                candidate_quantiles=rows.select(candidate_columns).to_numpy(),
            ),
        )
    return cells


def clustered_bootstrap(
    cells: Sequence[PairedCell],
    *,
    seed: int = DEFAULT_SEED,
    replicates: int = 2000,
) -> dict[str, BootstrapDelta]:
    """Paired macro deltas with intervals that resample whole players.

    Needs cells from :func:`paired_cells` over a universe that is the same in every preset;
    only then does row *i* mean the same player throughout a season and position.
    """
    clusters: dict[str, NDArray[np.int64]] = {}
    observed: dict[str, list[tuple[float, float]]] = {metric: [] for metric in _METRICS}
    resampled: dict[str, list[tuple[Floats, Floats]]] = {metric: [] for metric in _METRICS}
    for cell in cells:
        cluster = cell.key.rsplit("|", 1)[0]
        if cluster not in clusters:
            generator = np.random.default_rng(cell_seed(seed, cluster))
            clusters[cluster] = generator.integers(0, cell.size, size=(replicates, cell.size))
        indices = clusters[cluster]
        if indices.shape[1] != cell.size:
            raise ValueError(f"{cluster}: the presets hold different players")
        drawn = cell_statistics(cell, indices, QUANTILE_LEVELS)
        whole = cell_statistics(cell, np.arange(cell.size)[None, :], QUANTILE_LEVELS)
        for metric in _METRICS:
            resampled[metric].append(drawn[metric])
            observed[metric].append((float(whole[metric][0][0]), float(whole[metric][1][0])))

    tail = (1.0 - CONFIDENCE) / 2.0
    results: dict[str, BootstrapDelta] = {}
    for metric in _METRICS:
        base = np.nanmean(np.vstack([pair[0] for pair in resampled[metric]]), axis=0)
        challenger = np.nanmean(np.vstack([pair[1] for pair in resampled[metric]]), axis=0)
        deltas = challenger - base
        point = np.nanmean(np.array(observed[metric]), axis=0)
        lower = LOWER_IS_BETTER[metric]
        results[metric] = BootstrapDelta(
            metric=metric,
            lower_is_better=lower,
            baseline=float(point[0]),
            candidate=float(point[1]),
            delta=float(point[1] - point[0]),
            ci_low=float(np.quantile(deltas, tail)),
            ci_high=float(np.quantile(deltas, 1.0 - tail)),
            replicates=replicates,
            seed=seed,
            share_favouring_candidate=float(np.mean(deltas < 0 if lower else deltas > 0)),
        )
    return results


def _positional(cells: Sequence[PairedCell]) -> tuple[PositionalEvidence, ...]:
    evidence: list[PositionalEvidence] = []
    low, high = QUANTILE_LEVELS.index(0.10), QUANTILE_LEVELS.index(0.90)
    for position in sorted({cell.key.split("|")[1] for cell in cells}):
        own = [cell for cell in cells if cell.key.split("|")[1] == position]

        def mean(values: list[float]) -> float:
            return float(np.nanmean(np.array(values)))

        evidence.append(
            PositionalEvidence(
                position=position,
                baseline_mae=mean([mae(c.actual, c.baseline_point) for c in own]),
                candidate_mae=mean([mae(c.actual, c.candidate_point) for c in own]),
                baseline_spearman=mean([spearman(c.actual, c.baseline_point) for c in own]),
                candidate_spearman=mean([spearman(c.actual, c.candidate_point) for c in own]),
                candidate_coverage_p10_p90=mean(
                    [
                        coverage(
                            c.actual,
                            c.candidate_quantiles[:, low],
                            c.candidate_quantiles[:, high],
                        )
                        for c in own
                    ],
                ),
            ),
        )
    return tuple(evidence)


def _by_season(cells: Sequence[PairedCell]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for season in sorted({cell.key.split("|")[0] for cell in cells}):
        own = [cell for cell in cells if cell.key.split("|")[0] == season]
        stats = [cell_statistics(c, np.arange(c.size)[None, :], QUANTILE_LEVELS) for c in own]
        row: dict[str, Any] = {"season": int(season), "rows": sum(c.size for c in own)}
        for metric in _METRICS:
            pairs = np.array([[s[metric][0][0], s[metric][1][0]] for s in stats])
            row[f"{metric}_baseline"], row[f"{metric}_candidate"] = (
                float(value) for value in np.nanmean(pairs, axis=0)
            )
        rows.append(row)
    return rows


def _realized_value(
    predicted: pl.DataFrame,
    outcomes: pl.DataFrame,
    protocol: HoldoutProtocol,
) -> dict[str, float]:
    """What a drafter following ``predicted`` got, averaged over seasons and presets.

    ``pool_points`` is the points scored by its top players at the pool depth.
    ``early_pick_value`` ranks everyone by predicted points over the predicted replacement
    player and totals what the first ``board_picks`` scored over the *actual* replacement
    player, counting a pick below replacement as zero because it would be benched.
    """
    totals: dict[str, list[float]] = {"pool_points": [], "early_pick_value": [], "recall": []}
    joined = predicted.select(*_KEYS, _MEDIAN).join(
        outcomes.select(*_KEYS, TARGET_COLUMN),
        on=list(_KEYS),
        validate="1:1",
    )
    for _, block in joined.group_by(["season", "scoring_preset"], maintain_order=True):
        picks: list[tuple[float, float]] = []
        points = 0.0
        recalls: list[float] = []
        for position, depth in protocol.pool_depth.items():
            rows = block.filter(pl.col("position") == position).sort("player_id")
            fair = rows[_MEDIAN].to_numpy()
            actual = rows[TARGET_COLUMN].cast(pl.Float64).to_numpy()
            points += float(actual[np.argsort(-fair, kind="stable")[:depth]].sum())
            recalls.append(top_k_recall(actual, fair, depth))
            rank = protocol.replacement_rank[position]
            fair_line = np.sort(fair)[::-1][rank - 1]
            actual_line = np.sort(actual)[::-1][rank - 1]
            picks.extend(
                zip(fair - fair_line, np.maximum(actual - actual_line, 0.0), strict=True),
            )
        picks.sort(key=lambda pick: -pick[0])
        totals["pool_points"].append(points)
        totals["early_pick_value"].append(sum(value for _, value in picks[: protocol.board_picks]))
        totals["recall"].append(float(np.mean(recalls)))
    return {name: float(np.mean(values)) for name, values in totals.items()}


def right_call_rate(cells: Sequence[PairedCell]) -> dict[str, float]:
    """Of the pairs that scored differently, the share each model ordered correctly.

    The measure the site's Scorecard uses (``right_calls_v1``), on this comparison's pool: a
    pair predicted level counts as half, and pairs are pooled over positions and presets.
    """
    right = {"baseline": 0.0, "candidate": 0.0}
    decided = 0.0
    for cell in cells:
        order = np.sign(np.subtract.outer(np.round(cell.actual, 2), np.round(cell.actual, 2)))
        held = order != 0
        decided += float(held.sum())
        for name, point in (("baseline", cell.baseline_point), ("candidate", cell.candidate_point)):
            called = np.sign(np.subtract.outer(point, point))
            right[name] += float(np.where(called == 0, 0.5, called == order)[held].sum())
    return {name: value / decided for name, value in right.items()}


@dataclass(frozen=True)
class Comparison:
    """Candidate against baseline on every eligible player and on the drafted pool."""

    gate: GateResult
    pool: Mapping[str, BootstrapDelta]
    pool_positional: tuple[PositionalEvidence, ...]
    seasons: Sequence[Mapping[str, Any]]
    pool_seasons: Sequence[Mapping[str, Any]]
    realized: Mapping[str, Mapping[str, float]]
    right_calls: Mapping[str, float]
    pool_rows: int

    @property
    def passed(self) -> bool:
        """:meth:`HoldoutProtocol.rules`, both clauses."""
        return self.gate.passed and self.pool["mae"].delta < 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "all_eligible": self.gate.to_dict(),
            "drafted_pool": {
                "rows": self.pool_rows,
                "deltas": {name: delta.to_dict() for name, delta in self.pool.items()},
                "positional_evidence": [item.to_dict() for item in self.pool_positional],
            },
            "by_season": [dict(row) for row in self.seasons],
            "drafted_pool_by_season": [dict(row) for row in self.pool_seasons],
            "drafted_pool_right_calls": dict(self.right_calls),
            "realized": {name: dict(row) for name, row in self.realized.items()},
        }


def compare(
    baseline: pl.DataFrame,
    candidate: pl.DataFrame,
    outcomes: pl.DataFrame,
    *,
    model_id: str,
    window: str,
    protocol: HoldoutProtocol = HOLDOUT_PROTOCOL,
) -> Comparison:
    """Run the whole protocol on one pair of prediction frames."""
    cells = paired_cells(baseline, candidate, outcomes)
    positional = _positional(cells)
    gate = evaluate_promotion_gate(
        model_id=model_id,
        window=window,
        deltas=clustered_bootstrap(cells, seed=protocol.seed, replicates=protocol.replicates),
        positional=positional,
        criteria=PROMOTION_CRITERIA,
    )
    # A player in the pool under one preset is scored under all of them, so that a resampled
    # player means the same thing in every preset.
    players = (
        draft_pool([baseline, candidate], protocol.pool_depth)
        .select("season", "position", "player_id")
        .unique()
    )
    pool_outcomes = outcomes.join(players, on=["season", "position", "player_id"], how="semi")
    pool_cells = paired_cells(baseline, candidate, pool_outcomes)
    return Comparison(
        gate=gate,
        pool=clustered_bootstrap(
            pool_cells,
            seed=protocol.seed,
            replicates=protocol.replicates,
        ),
        pool_positional=_positional(pool_cells),
        seasons=_by_season(cells),
        pool_seasons=_by_season(pool_cells),
        realized={
            "baseline": _realized_value(baseline, outcomes, protocol),
            "candidate": _realized_value(candidate, outcomes, protocol),
        },
        right_calls=right_call_rate(pool_cells),
        pool_rows=pool_outcomes.height,
    )
