"""Develop, train and score draft model v2.

    python -m ffdraft.draft_v2 develop --work artifacts/draft-v2 --workers 4
    python -m ffdraft.draft_v2 train   --work artifacts/draft-v2 --workers 4
    python -m ffdraft.draft_v2 holdout --work artifacts/draft-v2
    python -m ffdraft.draft_v2 card

``develop`` rebuilds the 2018-2025 folds and leaves the out-of-fold predictions ``train``
needs for the depth stage. ``holdout`` writes both models' 2026 predictions, with their digest,
before it asks for a single 2026 result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import polars as pl

from ffdraft.draft_v2.card import write_card
from ffdraft.draft_v2.dataset import attach_outcomes, load_inputs, outcomes_through_week
from ffdraft.draft_v2.evaluate import (
    BASELINE,
    DEVELOPMENT_FOLDS,
    HOLDOUT_PROTOCOL,
    STAGE_ONE,
    Comparison,
    compare,
    rolling_predictions,
    scale_quantiles,
)
from ffdraft.draft_v2.model import (
    DEPTH_COLUMN,
    MODEL_VERSION,
    QUANTILE_COLUMNS,
    AnchorBlendModel,
    train_anchor_blend,
)
from ffdraft.modeling.dataset import TARGET_COLUMN
from ffdraft.modeling.frozen import PRODUCTION_SPEC
from ffdraft.modeling.production import ProductionModel
from ffdraft.scoring.horizon import fantasy_horizon

_KEYS = ["season", "position", "scoring_preset", "player_id"]


def _folds_path(work: Path, last: int) -> Path:
    return work / f"out-of-fold-{last}.parquet"


def _development_frame(work: Path, last: int) -> pl.DataFrame:
    path = work / f"development-frame-{last}.parquet"
    if path.exists():
        return pl.read_parquet(path)
    inputs = load_inputs(last_season=last, unfinished=False, snapshot_cache=work / "snapshots")
    seasons = sorted(set(inputs.frame["season"].to_list()))
    frame = attach_outcomes(inputs, seasons)
    work.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(path)
    return frame


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _print(title: str, result: Comparison) -> None:
    print(f"{title}: {'PASS' if result.passed else 'FAIL'}")
    for scope, deltas in (("all eligible", result.gate.deltas), ("drafted pool", result.pool)):
        for name, delta in deltas.items():
            print(
                f"  {scope:13} {name:13} {delta.baseline:8.3f} -> {delta.candidate:8.3f} "
                f"({delta.delta:+.3f} [{delta.ci_low:+.3f}, {delta.ci_high:+.3f}])",
            )
    for name, row in result.realized.items():
        print(f"  {name:10}", {key: round(value, 3) for key, value in row.items()})
    print("  right calls", {key: round(value, 4) for key, value in result.right_calls.items()})
    for failure in result.gate.failures:
        print("  failed:", failure)


def _develop(args: argparse.Namespace) -> int:
    frame = _development_frame(args.work, args.last_season)
    path = _folds_path(args.work, args.last_season)
    if not path.exists():
        rolling_predictions(
            frame,
            range(DEVELOPMENT_FOLDS[0], args.last_season + 1),
            workers=args.workers,
        ).write_parquet(path)
    predictions = pl.read_parquet(path)
    folds = sorted(set(predictions["season"].to_list()))
    outcomes = frame.filter(pl.col("season").is_in(folds)).select(*_KEYS, TARGET_COLUMN)
    result = compare(
        predictions.filter(pl.col("model_id") == BASELINE),
        predictions.filter(pl.col("model_id") == STAGE_ONE),
        outcomes,
        model_id=f"{MODEL_VERSION} (stage 1)",
        window=f"rolling origin {folds[0]}-{folds[-1]}",
    )
    _write_json(args.report, result.to_dict())
    _print("development", result)
    return 0


def _train(args: argparse.Namespace) -> int:
    frame = _development_frame(args.work, args.last_season)
    out_of_fold = (
        pl.read_parquet(_folds_path(args.work, args.last_season))
        .filter(pl.col("model_id") == STAGE_ONE)
        .join(
            frame.select(*_KEYS, DEPTH_COLUMN, TARGET_COLUMN),
            on=_KEYS,
            how="inner",
            validate="1:1",
        )
    )
    model = train_anchor_blend(frame, out_of_fold=out_of_fold, workers=args.workers)
    model.save(args.output)
    print(f"{MODEL_VERSION} trained on {model.training_seasons} -> {args.output}")
    print(f"depth stage: seasons {model.depth.seasons}, {model.depth.rows} rows")
    return 0


def _holdout_predictions(args: argparse.Namespace, frame: pl.DataFrame) -> pl.DataFrame:
    season = HOLDOUT_PROTOCOL.season
    challenger = AnchorBlendModel.load(args.model)
    baseline = ProductionModel.load(args.baseline)
    if baseline.spec.model_version != PRODUCTION_SPEC.model_version:
        raise ValueError(f"the baseline must be {PRODUCTION_SPEC.model_version}")
    expected = HOLDOUT_PROTOCOL.last_training_season
    for name, trained in (
        ("baseline", baseline.training_seasons),
        ("challenger", challenger.training_seasons),
    ):
        if max(trained) != expected:
            raise ValueError(f"{name} was trained through {max(trained)}, expected {expected}")
    return pl.concat(
        [
            predicted.select(
                pl.lit(model_id).alias("model_id"),
                pl.lit(season, dtype=pl.Int32).alias("season"),
                "position",
                "scoring_preset",
                "player_id",
                *QUANTILE_COLUMNS,
            )
            for model_id, predicted in (
                (BASELINE, baseline.predict(frame, season=season)),
                (STAGE_ONE, challenger.predict_stage_one(frame, season=season)),
                (MODEL_VERSION, challenger.predict(frame, season=season)),
            )
        ],
    ).sort("model_id", *_KEYS)


def _holdout(args: argparse.Namespace) -> int:
    protocol = HOLDOUT_PROTOCOL
    inputs = load_inputs(
        last_season=protocol.season,
        unfinished=True,
        snapshot_cache=args.work / "snapshots",
    )
    frame = inputs.frame.filter(pl.col("season") == protocol.season)
    path = args.work / "holdout-predictions.csv"
    text = _holdout_predictions(args, frame).write_csv(float_precision=6)
    path.write_text(text, encoding="utf-8")
    digest = hashlib.sha256(text.encode()).hexdigest()
    print(f"{frame.height} rows predicted; sha256 {digest}")
    if args.predict_only:
        return 0

    predictions = pl.read_csv(path, schema_overrides={"season": pl.Int32})
    outcomes = outcomes_through_week(inputs, protocol.season, protocol.last_week).select(
        *_KEYS,
        TARGET_COLUMN,
    )
    if outcomes.height != frame.height:
        raise ValueError(f"{frame.height - outcomes.height} predicted row(s) have no outcome")
    fraction = protocol.last_week / fantasy_horizon(protocol.season).last_week
    scaled = {
        model_id: scale_quantiles(predictions.filter(pl.col("model_id") == model_id), fraction)
        for model_id in (BASELINE, STAGE_ONE, MODEL_VERSION)
    }
    results = {
        model_id: compare(
            scaled[BASELINE],
            scaled[model_id],
            outcomes,
            model_id=model_id,
            window=f"{protocol.season} weeks 1-{protocol.last_week}",
        )
        for model_id in (MODEL_VERSION, STAGE_ONE)
    }
    outcomes.write_parquet(args.work / "holdout-outcomes.parquet")
    _write_json(
        args.report,
        {
            "protocol": {
                "version": protocol.version,
                "rules": list(protocol.rules()),
                "season": protocol.season,
                "weeks_scored": protocol.last_week,
                "projection_scale": fraction,
            },
            "predictions_sha256": digest,
            "result": results[MODEL_VERSION].to_dict(),
            "without_depth_stage": results[STAGE_ONE].to_dict(),
        },
    )
    _print(f"{protocol.season} holdout", results[MODEL_VERSION])
    _print("  same, without the depth stage (not the gate)", results[STAGE_ONE])
    return 0 if results[MODEL_VERSION].passed else 1


def _card(args: argparse.Namespace) -> int:
    write_card(args.model, args.reports, args.output)
    print(f"wrote {args.output}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ffdraft.draft_v2", description=__doc__)
    commands = parser.add_subparsers(required=True)
    shadow = Path("models/shadow") / MODEL_VERSION
    production = Path("models/production") / PRODUCTION_SPEC.model_version
    reports = Path("docs/experiments/draft-v2-2026-12-23")
    for name, handler, summary in (
        ("develop", _develop, "score v1 and v2 stage 1 on the rolling folds"),
        ("train", _train, "fit the production artifact"),
        ("holdout", _holdout, "score the committed artifact on the 2026 holdout"),
    ):
        command = commands.add_parser(name, help=summary)
        command.add_argument("--work", type=Path, required=True, help="intermediate files")
        command.add_argument("--workers", type=int, default=1)
        command.set_defaults(handler=handler)
        if name != "holdout":
            command.add_argument(
                "--last-season",
                type=int,
                default=HOLDOUT_PROTOCOL.last_training_season,
                help="the newest finished season to use",
            )
        if name == "develop":
            command.add_argument("--report", type=Path, default=reports / "development.json")
        elif name == "train":
            command.add_argument("--output", type=Path, default=shadow)
        else:
            command.add_argument("--model", type=Path, default=shadow)
            command.add_argument("--baseline", type=Path, default=production)
            command.add_argument("--report", type=Path, default=reports / "holdout-2026.json")
            command.add_argument(
                "--predict-only",
                action="store_true",
                help="write and digest the predictions without reading any result",
            )
    card = commands.add_parser("card", help="write the model card from the committed reports")
    card.add_argument("--model", type=Path, default=shadow)
    card.add_argument("--reports", type=Path, default=reports)
    card.add_argument("--output", type=Path, default=Path("models/cards") / f"{MODEL_VERSION}.md")
    card.set_defaults(handler=_card)
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
