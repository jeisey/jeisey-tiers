"""``ffdraft`` command line.

Phase 1 exposes the commands the exit gate needs and nothing more:

``config-check``
    Load and validate every configuration file, and report the secret *presence* the MFL
    client would see. Values are never printed (ADR-017).

``build-fixture-artifacts``
    Run the network-free fixture mini-pipeline and write validated artifacts.

``validate-artifacts``
    Validate a directory of generated artifacts against `schemas/` **and** the semantic
    rules in `docs/DATA_CONTRACTS.md` sections 8 and 12.

Phase 2 adds three:

``build-historical``
    Fetch nflverse history, build the modelling dataset and write it with its quality
    report. This is the only command that touches the network.

``validate-historical``
    Re-run the leakage and semantic audits over an already-written dataset, so a build can
    be checked without rebuilding it.

``feature-dictionary``
    Print the feature dictionary as Markdown or JSON. The dictionary is code, so this is
    how the documentation stays in step with it.

Phase 3 adds one:

``evaluate-intrinsic``
    Run the rolling-origin development experiment over the historical dataset and write the
    machine-readable and human-readable reports. Season 2025 is sealed; the command cannot
    reach it without ``--final-eval`` *and* the exact confirmation token.

Phase 4 adds the development studies that choose the production system, each writing its
own experiment report and each restricted to development folds:

``evaluate-distribution``
    Stage B — the calibration, horizon-sensitivity and Candidate-A-versus-B decisions,
    taken by the rules ADR-030 froze before their evidence existed.

``evaluate-simulation``
    Stage C — the Monte Carlo convergence benchmark and the expected-versus-median VORP
    ranking comparison, over the out-of-fold predictions stage B wrote.

``evaluate-tiers``
    Stage C — tier penalty selection from the frozen grid and the bootstrap stability gate.

``train-production``
    Train the frozen architecture on every allowed season and write a versioned model
    artifact. Runs only after the final holdout has been consumed successfully.

``build-current``
    Build the current season's tier board from that artifact and write the public
    artifacts. Its information cutoff is the build timestamp, not a future draft anchor.

``model-card``
    Generate the intrinsic model card and the tier-method report from the committed
    experiment reports and the model artifact.

Phase 5 adds the market and arbitrage path. Exactly two of its commands touch a vendor
network; everything else reads retained evidence, which is what makes the analysis
reproducible offline and diffable against the commit that captured it:

``snapshot-market`` (network)
    Retrieve every requested MFL cohort plus the player directory and append one immutable
    point-in-time snapshot to the append-only store (ADR-006, ADR-038).

``capture-market-source`` (network)
    Retrieve one Phase-10 market source (Fantasy Football Calculator or FantasyPros) and
    append its own point-in-time snapshot under the same append-only discipline. Separate
    from ``snapshot-market`` because MyFantasyLeague's capture is unchanged by Phase 10 and
    the safest way to keep behaviour identical is not to edit its code path.

``link-market-source`` (network)
    Propose ``FFC id -> canonical player_id`` aliases for a source with no id bridge, write
    the generated alias file and the quarantine review artifact, and report coverage against
    the frozen 90% continuation gate (ADR-061).

``capture-status`` (network)
    Retrieve and normalize Sleeper's current player map and retain it under the same
    append-only discipline (ADR-043).

``validate-market-history``
    Re-hash every retained file against its manifest and check the store's append-only
    invariants.

``measure-market-cohorts``
    Measure every cohort in a retained snapshot against the published fair board, judge it
    with the rule ADR-039 froze *before* the measurement existed, and select one cohort per
    preset. Offline and reproducible.

``build-arbitrage``
    Compute the deterministic A0 baseline from the published tier artifact and a retained
    snapshot, and write the arbitrage artifact (ADR-040).

``arbitrage-card``
    Generate the arbitrage method card from the artifacts and reports that produced it.

Exit status is 0 when the quality gate passes and 1 when a critical check fails, so CI can
branch on it directly.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import polars as pl

from ffdraft import __version__
from ffdraft.artifacts import validate_artifact_directory
from ffdraft.config import ConfigError, load_app_config
from ffdraft.contracts import CheckStatus, QualityCheck
from ffdraft.features.dictionary import (
    FEATURE_SCHEMA_VERSION,
    dictionary_markdown,
    feature_schema_hash,
    to_records,
)
from ffdraft.leakage import validate_historical_directory
from ffdraft.market.capture import capture_market, cohort_set
from ffdraft.market.multisource import MARKET_SOURCE_SPECS
from ffdraft.market.snapshot import MarketSnapshotStore, verify_store
from ffdraft.market.surface import TIER_DEPTH_RULE
from ffdraft.modeling import (
    ExperimentConfig,
    FinalEvalAuthorization,
    HoldoutSealError,
    WindowPolicy,
    core_feature_selection,
    experiment_checks,
    load_modeling_dataset,
    run_experiment,
    write_report,
)
from ffdraft.modeling.cards import CardInputs, write_model_card, write_tier_method_report
from ffdraft.modeling.distribution import (
    DistributionConfig,
    run_distribution_study,
    write_distribution_report,
)
from ffdraft.modeling.experiment import run_final_holdout_evaluation
from ffdraft.modeling.production import train_production_model
from ffdraft.paths import repo_root
from ffdraft.pipeline import (
    DEFAULT_FIRST_SEASON,
    DEFAULT_HISTORICAL_DIR,
    build_fixture_artifacts,
    run_historical_build,
)
from ffdraft.pipeline.current import CurrentBuildConfig, run_current_build
from ffdraft.quality import QualityGate
from ffdraft.ros.baselines import preseason_modelling_frame
from ffdraft.ros.dataset import build_ros_dataset, load_ros_dataset, write_ros_dataset
from ffdraft.ros.experiment import RosExperimentConfig, run_ros_experiment
from ffdraft.ros.folds import (
    ROS_SEED,
    ROS_TRAIN_START_SEASON,
    RosFold,
    ros_development_folds,
    ros_final_fold,
)
from ffdraft.ros.frozen import RosRefitReason
from ffdraft.ros.holdout import RosFinalEvalAuthorization
from ffdraft.ros.report import write_ros_report
from ffdraft.simulation.study import (
    SimulationStudyConfig,
    load_oof_predictions,
    run_simulation_study,
    write_simulation_report,
)
from ffdraft.sources.fantasypros import FANTASYPROS_SOURCE_ID
from ffdraft.sources.ffc import FFC_SOURCE_ID
from ffdraft.sources.nflverse_http import nflverse_loaders
from ffdraft.status.overrides import load_availability_overrides
from ffdraft.tiers.study import TierStudyConfig, run_tier_study, write_tier_report
from ffdraft.timeutil import isoformat_utc, parse_utc, utc_now

__all__ = ["main"]

DEFAULT_FIXTURE_DIR = Path("tests/fixtures/pipeline")
DEFAULT_ARTIFACT_DIR = Path("web/public/data")
DEFAULT_EXPERIMENT_DIR = Path("docs/experiments/phase3-intrinsic-baselines")
DEFAULT_DISTRIBUTION_DIR = Path("docs/experiments/phase4-intrinsic-distribution")
DEFAULT_PHASE4_DATA_DIR = Path("data/phase4")
DEFAULT_SIMULATION_DIR = Path("docs/experiments/phase4-simulation-ranking")
DEFAULT_TIER_DIR = Path("docs/experiments/phase4-tier-segmentation")
DEFAULT_HOLDOUT_DIR = Path("docs/experiments/phase4-final-holdout")
DEFAULT_ROS_DATA_DIR = Path("data/ros")
DEFAULT_ROS_EXPERIMENT_DIR = Path("docs/experiments/phase11-ros")
DEFAULT_ROS_VALUE_DIR = Path("docs/experiments/phase11-ros-value")
DEFAULT_MODEL_DIR = Path("models/production")
DEFAULT_CARD_DIR = Path("models/cards")
#: A checkout of the long-lived `market-data` branch (ADR-038). Defaulted beside the
#: repository rather than inside it: the store is a different branch, not a subdirectory.
DEFAULT_MARKET_STORE = Path("market-data")
DEFAULT_COHORT_DIR = Path("docs/market-cohorts")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        handler = args.handler
    except AttributeError:
        parser.print_help()
        return 2
    try:
        result: int = handler(args)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    except HoldoutSealError as exc:
        # A refusal, not a crash: the seal held, and saying so plainly is the whole point.
        print(f"final holdout is sealed: {exc}", file=sys.stderr)
        return 2
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ffdraft", description=__doc__)
    parser.add_argument("--version", action="version", version=f"ffdraft {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    check = subparsers.add_parser(
        "config-check",
        help="validate configuration and report source policy",
    )
    check.add_argument("--json", action="store_true", help="emit machine-readable output")
    check.set_defaults(handler=_config_check)

    build = subparsers.add_parser(
        "build-fixture-artifacts",
        help="run the network-free fixture pipeline and write artifacts",
    )
    build.add_argument("--fixtures", type=Path, default=None, help="fixture input directory")
    build.add_argument("--out", type=Path, default=None, help="artifact output directory")
    build.add_argument("--build-id", default=None, help="override the deterministic build id")
    build.add_argument("--generated-at", default=None, help="RFC 3339 build timestamp")
    build.add_argument("--git-sha", default=None, help="override the recorded git sha")
    build.set_defaults(handler=_build_fixture)

    validate = subparsers.add_parser(
        "validate-artifacts",
        help="validate generated artifacts against schemas and semantic rules",
    )
    validate.add_argument("directory", type=Path, nargs="?", default=None)
    validate.add_argument("--json", action="store_true", help="emit machine-readable output")
    validate.add_argument(
        "--require-serving",
        action="store_true",
        help=(
            "fail when data/manifest.json is absent; the deploy gate's setting, because the "
            "site loads only the manifest and the files it names (ADR-098)"
        ),
    )
    validate.set_defaults(handler=_validate_artifacts)

    package = subparsers.add_parser(
        "package-site-data",
        help=(
            "derive the served layout (manifest, per-block slices, card shards) from the "
            "artifacts in a directory; run after the last artifact write (ADR-098)"
        ),
    )
    package.add_argument("directory", type=Path, nargs="?", default=None)
    package.add_argument("--json", action="store_true", help="print the size report as JSON")
    package.set_defaults(handler=_package_site_data)

    historical = subparsers.add_parser(
        "build-historical",
        help="build the historical modelling dataset (performs network I/O)",
    )
    historical.add_argument("--out", type=Path, default=None, help="output directory")
    historical.add_argument(
        "--first-season",
        type=int,
        default=DEFAULT_FIRST_SEASON,
        help=f"first target season (default {DEFAULT_FIRST_SEASON})",
    )
    historical.add_argument(
        "--last-season",
        type=int,
        required=True,
        help="last target season; must be a completed season with full labels",
    )
    historical.add_argument("--git-sha", default=None, help="code SHA to record in the manifest")
    historical.add_argument("--generated-at", default=None, help="RFC 3339 build timestamp")
    historical.add_argument(
        "--league-preset",
        action="append",
        default=None,
        help="league preset id to build VORP labels for; repeatable (default: launch presets)",
    )
    historical.add_argument(
        "--no-write",
        action="store_true",
        help="build and validate without writing any file",
    )
    historical.add_argument(
        "--skip-independence-check",
        action="store_true",
        help=(
            "skip the rebuild-with-target-season-deleted leakage proof; for iteration only, "
            "never for a dataset anything downstream will use"
        ),
    )
    historical.set_defaults(handler=_build_historical)

    ros_dataset = subparsers.add_parser(
        "build-ros-dataset",
        help="build the rest-of-season snapshot dataset (performs network I/O)",
    )
    ros_dataset.add_argument("--out", type=Path, default=None, help="output directory")
    ros_dataset.add_argument(
        "--historical",
        type=Path,
        default=None,
        help="directory holding the Phase-2 historical dataset (the preseason feature block)",
    )
    ros_dataset.add_argument(
        "--first-season",
        type=int,
        default=ROS_TRAIN_START_SEASON,
        help=f"first modelled season (default {ROS_TRAIN_START_SEASON})",
    )
    ros_dataset.add_argument(
        "--last-season",
        type=int,
        required=True,
        help="last modelled season; must be a completed season with full weekly stats",
    )
    ros_dataset.add_argument("--git-sha", default=None, help="code SHA to record in the manifest")
    ros_dataset.add_argument("--generated-at", default=None, help="RFC 3339 build timestamp")
    ros_dataset.add_argument(
        "--no-write",
        action="store_true",
        help="build and validate without writing any file",
    )
    ros_dataset.add_argument(
        "--skip-independence-check",
        action="store_true",
        help=(
            "skip the rebuild-with-the-future-deleted cutoff proof; for iteration only, "
            "never for a dataset anything downstream will use"
        ),
    )
    ros_dataset.set_defaults(handler=_build_ros_dataset)

    ros_eval = subparsers.add_parser(
        "evaluate-ros",
        help="run the frozen rest-of-season comparison and write its report",
    )
    ros_eval.add_argument("--data", type=Path, default=None, help="ROS snapshot directory")
    ros_eval.add_argument(
        "--historical",
        type=Path,
        default=None,
        help="Phase-2 historical dataset, read for the preseason baselines",
    )
    ros_eval.add_argument("--out", type=Path, default=None, help="report output directory")
    ros_eval.add_argument("--seed", type=int, default=None, help="override the experiment seed")
    ros_eval.add_argument(
        "--bootstrap-replicates",
        type=int,
        default=None,
        help="override the paired-bootstrap replicate count",
    )
    ros_eval.add_argument(
        "--validation-season",
        type=int,
        action="append",
        default=None,
        help="restrict development validation seasons; repeatable",
    )
    ros_eval.add_argument(
        "--final-eval",
        action="store_true",
        help="evaluate the sealed rest-of-season season; requires the confirmation token",
    )
    ros_eval.add_argument("--confirm-final-eval", default=None, help="the exact seal token")
    ros_eval.add_argument("--final-eval-reason", default=None, help="why the seal was opened")
    ros_eval.add_argument(
        "--predictions",
        type=Path,
        default=None,
        help=(
            "re-score a previously written evaluation frame instead of refitting; applies the "
            "gates to frozen evidence rather than to a fresh fit"
        ),
    )
    ros_eval.add_argument("--json", action="store_true", help="emit machine-readable output")
    ros_eval.set_defaults(handler=_evaluate_ros)

    ros_value = subparsers.add_parser(
        "evaluate-ros-value",
        help="rest-of-season VORP: the replacement decision, convergence and tier stability",
    )
    ros_value.add_argument("--data", type=Path, default=None, help="ROS snapshot directory")
    ros_value.add_argument("--out", type=Path, default=None, help="report output directory")
    ros_value.add_argument("--seed", type=int, default=None, help="override the study seed")
    ros_value.add_argument(
        "--draws",
        type=int,
        default=None,
        help="override the reference Monte Carlo draw count",
    )
    ros_value.add_argument(
        "--stability-replicates",
        type=int,
        default=None,
        help="override the tier bootstrap replicate count",
    )
    ros_value.add_argument("--json", action="store_true", help="emit machine-readable output")
    ros_value.set_defaults(handler=_evaluate_ros_value)

    ros_attribution = subparsers.add_parser(
        "ros-attribution",
        help="offline per-player feature attribution for the rest-of-season model",
    )
    ros_attribution.add_argument("--data", type=Path, default=None, help="ROS snapshot directory")
    ros_attribution.add_argument("--out", type=Path, default=None, help="output directory")
    ros_attribution.add_argument(
        "--season",
        type=int,
        required=True,
        help="validation season to explain; must not be sealed",
    )
    ros_attribution.add_argument("--through-week", type=int, required=True, help="snapshot week")
    ros_attribution.add_argument("--position", default="WR", help="position to explain")
    ros_attribution.add_argument("--scoring-preset", default="PPR", help="STD, HALF or PPR")
    ros_attribution.add_argument(
        "--top-players",
        type=int,
        default=10,
        help="how many players, taken in remaining-points order",
    )
    ros_attribution.add_argument("--top-k", type=int, default=None, help="contributors per side")
    ros_attribution.set_defaults(handler=_ros_attribution)

    ros_card = subparsers.add_parser(
        "ros-model-card",
        help="generate the rest-of-season model card from the committed reports",
    )
    ros_card.add_argument("--experiments", type=Path, default=None, help="report directory")
    ros_card.add_argument("--value", type=Path, default=None, help="value-study directory")
    ros_card.add_argument("--out", type=Path, default=None, help="card output directory")
    ros_card.add_argument("--git-sha", default=None, help="code SHA to record on the card")
    ros_card.add_argument(
        "--model",
        type=Path,
        default=None,
        help=(
            "the fitted production model directory. Its metadata becomes the card's "
            "production-fit section, which carries lineage and no performance claim (ADR-078)"
        ),
    )
    ros_card.set_defaults(handler=_ros_model_card)

    check_historical = subparsers.add_parser(
        "validate-historical",
        help="re-run leakage and semantic audits over a written historical dataset",
    )
    check_historical.add_argument("directory", type=Path, nargs="?", default=None)
    check_historical.add_argument("--json", action="store_true", help="machine-readable output")
    check_historical.set_defaults(handler=_validate_historical)

    evaluate = subparsers.add_parser(
        "evaluate-intrinsic",
        help="run the Phase-3 rolling-origin experiment and write its reports",
    )
    evaluate.add_argument("--data", type=Path, default=None, help="historical dataset directory")
    evaluate.add_argument("--out", type=Path, default=None, help="report output directory")
    evaluate.add_argument(
        "--window",
        action="append",
        choices=[str(policy) for policy in WindowPolicy],
        default=None,
        help="training-window policy; repeatable (default: both)",
    )
    evaluate.add_argument(
        "--model",
        action="append",
        default=None,
        help="model id to run; repeatable (default: B0 B1 Q1)",
    )
    evaluate.add_argument("--seed", type=int, default=None, help="experiment seed")
    evaluate.add_argument(
        "--bootstrap-replicates",
        type=int,
        default=None,
        help="paired bootstrap replicates",
    )
    evaluate.add_argument(
        "--validation-season",
        action="append",
        type=int,
        default=None,
        help="development validation season; repeatable (default: 2020-2024)",
    )
    evaluate.add_argument(
        "--no-diagnostic-folds",
        action="store_true",
        help="skip the W1-only 2017-2019 diagnostic folds",
    )
    evaluate.add_argument(
        "--write-predictions",
        action="store_true",
        help="also write row-level predictions as Parquet for offline inspection",
    )
    evaluate.add_argument("--git-sha", default=None, help="code SHA to record in the report")
    evaluate.add_argument("--generated-at", default=None, help="RFC 3339 report timestamp")
    evaluate.add_argument("--json", action="store_true", help="emit machine-readable output")
    evaluate.add_argument(
        "--final-eval",
        action="store_true",
        help=(
            "evaluate the SEALED final holdout. Requires --confirm-final-eval and "
            "--final-eval-reason. Phase 3 must not use this."
        ),
    )
    evaluate.add_argument(
        "--confirm-final-eval",
        default=None,
        help="the exact confirmation token required to unseal the final holdout",
    )
    evaluate.add_argument(
        "--final-eval-reason",
        default=None,
        help="why the holdout is being consumed; recorded in the report",
    )
    evaluate.set_defaults(handler=_evaluate_intrinsic)

    distribution = subparsers.add_parser(
        "evaluate-distribution",
        help="run the Phase-4 stage-B distribution study and write its reports",
    )
    distribution.add_argument("--data", type=Path, default=None, help="historical dataset dir")
    distribution.add_argument("--out", type=Path, default=None, help="report output directory")
    distribution.add_argument(
        "--predictions-out",
        type=Path,
        default=None,
        help="directory for the promoted architecture's out-of-fold predictions",
    )
    distribution.add_argument("--seed", type=int, default=None, help="study seed")
    distribution.add_argument(
        "--bootstrap-replicates",
        type=int,
        default=None,
        help="paired bootstrap replicates",
    )
    distribution.add_argument(
        "--composition-draws",
        type=int,
        default=None,
        help="Monte Carlo draws used to compose Candidate B's two components",
    )
    distribution.add_argument(
        "--validation-season",
        action="append",
        type=int,
        default=None,
        help="development validation season; repeatable (default: 2020-2024)",
    )
    distribution.add_argument(
        "--no-references",
        action="store_true",
        help="skip the B0 and Q1 reference rows",
    )
    distribution.add_argument("--git-sha", default=None, help="code SHA to record")
    distribution.add_argument("--generated-at", default=None, help="RFC 3339 report timestamp")
    distribution.add_argument("--json", action="store_true", help="machine-readable output")
    distribution.set_defaults(handler=_evaluate_distribution)

    simulation = subparsers.add_parser(
        "evaluate-simulation",
        help="run the Phase-4 Monte Carlo convergence and ranking-statistic study",
    )
    simulation.add_argument("--data", type=Path, default=None, help="historical dataset dir")
    simulation.add_argument(
        "--predictions",
        type=Path,
        default=None,
        help="directory holding the stage-B out-of-fold predictions",
    )
    simulation.add_argument("--out", type=Path, default=None, help="report output directory")
    simulation.add_argument("--seed", type=int, default=None, help="study seed")
    simulation.add_argument("--git-sha", default=None, help="code SHA to record")
    simulation.add_argument("--generated-at", default=None, help="RFC 3339 report timestamp")
    simulation.set_defaults(handler=_evaluate_simulation)

    tiers = subparsers.add_parser(
        "evaluate-tiers",
        help="run the Phase-4 tier penalty selection and stability study",
    )
    tiers.add_argument("--data", type=Path, default=None, help="historical dataset dir")
    tiers.add_argument(
        "--predictions",
        type=Path,
        default=None,
        help="directory holding the stage-B out-of-fold predictions",
    )
    tiers.add_argument("--out", type=Path, default=None, help="report output directory")
    tiers.add_argument(
        "--simulation-report",
        type=Path,
        default=None,
        help="stage-C simulation report the draw count and ranking statistic come from",
    )
    tiers.add_argument("--draws", type=int, default=None, help="override the draw count")
    tiers.add_argument("--statistic", default=None, help="override the ranking statistic")
    tiers.add_argument(
        "--bootstrap-replicates",
        type=int,
        default=None,
        help="tier bootstrap replicates per scenario",
    )
    tiers.add_argument("--seed", type=int, default=None, help="study seed")
    tiers.add_argument("--git-sha", default=None, help="code SHA to record")
    tiers.add_argument("--generated-at", default=None, help="RFC 3339 report timestamp")
    tiers.set_defaults(handler=_evaluate_tiers)

    train = subparsers.add_parser(
        "train-production",
        help="train the frozen architecture and write a versioned model artifact",
    )
    train.add_argument("--data", type=Path, default=None, help="historical dataset directory")
    train.add_argument("--out", type=Path, default=None, help="model artifact root directory")
    train.add_argument(
        "--last-season",
        type=int,
        default=None,
        help="last training season (default: the frozen production window)",
    )
    train.add_argument("--git-sha", default=None, help="code SHA to record in the artifact")
    train.add_argument("--generated-at", default=None, help="RFC 3339 build timestamp")
    train.add_argument(
        "--allow-unsealed",
        action="store_true",
        help=(
            "train through the sealed season. Requires the final holdout to have been "
            "consumed, and the same confirmation token."
        ),
    )
    train.add_argument("--confirm-final-eval", default=None, help="the confirmation token")
    train.add_argument("--final-eval-reason", default=None, help="why the seal is open")
    train.set_defaults(handler=_train_production)

    ros_train = subparsers.add_parser(
        "train-ros-production",
        help="fit the accepted rest-of-season architecture and write its model artifact",
    )
    ros_train.add_argument("--data", type=Path, default=None, help="ROS snapshot directory")
    ros_train.add_argument("--out", type=Path, default=None, help="model artifact root")
    ros_train.add_argument(
        "--last-season",
        type=int,
        default=None,
        help="last training season (default: the frozen production window)",
    )
    ros_train.add_argument(
        "--serving-season",
        type=int,
        default=None,
        help="the season this fit will serve; never a training season",
    )
    ros_train.add_argument(
        "--refit-reason",
        choices=[str(reason) for reason in RosRefitReason],
        default=str(RosRefitReason.INITIAL_PRODUCTION_FIT),
        help="why this fit is being run (ADR-078 permits exactly these)",
    )
    ros_train.add_argument("--git-sha", default=None, help="code SHA to record in the artifact")
    ros_train.add_argument("--generated-at", default=None, help="RFC 3339 fit timestamp")
    ros_train.add_argument(
        "--allow-sealed",
        action="store_true",
        help=(
            "include the sealed season in the training window. Permitted only because its "
            "holdout has been consumed; requires the same confirmation token."
        ),
    )
    ros_train.add_argument("--confirm-final-eval", default=None, help="the confirmation token")
    ros_train.add_argument("--final-eval-reason", default=None, help="why the seal is open")
    ros_train.set_defaults(handler=_train_ros_production)

    current = subparsers.add_parser(
        "build-current",
        help="build the current season's tier board and write the public artifacts",
    )
    current.add_argument("--season", type=int, default=None, help="target season")
    current.add_argument("--model", type=Path, default=None, help="production model directory")
    current.add_argument("--out", type=Path, default=None, help="artifact output directory")
    current.add_argument("--as-of", default=None, help="RFC 3339 build timestamp")
    current.add_argument("--build-id", default=None, help="override the deterministic build id")
    current.add_argument("--git-sha", default=None, help="code SHA to record")
    current.add_argument("--draws", type=int, default=None, help="override the draw count")
    current.add_argument("--statistic", default=None, help="override the ranking statistic")
    current.add_argument("--penalty", type=float, default=None, help="override the tier penalty")
    current.add_argument(
        "--board-depth",
        type=int,
        default=None,
        help="override the published board depth (default: the versioned publication rule)",
    )
    current.add_argument(
        "--full-board",
        type=Path,
        default=None,
        help=(
            "write the untruncated fair-ranked board here for the arbitrage stage's surface "
            "rule; never published"
        ),
    )
    current.add_argument("--no-write", action="store_true", help="build without writing files")
    current.add_argument(
        "--store",
        type=Path,
        default=None,
        help=(
            "market-data checkout supplying the retained Sleeper status capture; without "
            "it the status artifact ships degraded and the board is unaffected (ADR-043)"
        ),
    )
    current.set_defaults(handler=_build_current)

    ros_build = subparsers.add_parser(
        "build-ros",
        help="build the current rest-of-season board and write the in-season artifacts",
    )
    ros_build.add_argument("--season", type=int, default=None, help="target season")
    ros_build.add_argument("--model", type=Path, default=None, help="ROS model directory")
    ros_build.add_argument("--out", type=Path, default=None, help="artifact output directory")
    ros_build.add_argument("--as-of", default=None, help="RFC 3339 build timestamp")
    ros_build.add_argument(
        "--through-week",
        type=int,
        default=None,
        help=(
            "override the derived cutoff week. Still bounded by what the sources actually "
            "contain: a week deeper than the upstream data supports is refused, not built."
        ),
    )
    ros_build.add_argument("--build-id", default=None, help="override the deterministic build id")
    ros_build.add_argument("--git-sha", default=None, help="code SHA to record")
    ros_build.add_argument("--draws", type=int, default=None, help="override the draw count")
    ros_build.add_argument(
        "--preseason-board",
        type=Path,
        default=None,
        help=(
            "published tiers.json supplying preseason fair ranks for the change column; "
            "absent removes one column and no rest-of-season value"
        ),
    )
    ros_build.add_argument(
        "--full-board",
        type=Path,
        default=None,
        help="write the untruncated fair-ranked board here for the opportunity stage",
    )
    ros_build.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="write the inference frame here for offline inspection; never published",
    )
    ros_build.add_argument(
        "--store",
        type=Path,
        default=None,
        help=(
            "market-data checkout supplying the retained Sleeper behaviour capture; without "
            "it the Opportunity Board ships with empty behaviour columns and every "
            "rest-of-season value is unaffected"
        ),
    )
    ros_build.add_argument(
        "--weekly-model",
        type=Path,
        default=None,
        help=(
            "the promoted weekly start/sit artifact (default "
            "models/production/weekly-startsit-v1); without one no weekly_projections.json "
            "is published and every board is unaffected (ADR-096)"
        ),
    )
    ros_build.add_argument(
        "--shadow-out",
        type=Path,
        default=None,
        help=(
            "write the private weekly shadow record (v1 and the shadow v2 side by side, with "
            "every pregame input) here; never into the public data directory (ADR-099)"
        ),
    )
    ros_build.add_argument("--no-write", action="store_true", help="build without writing files")
    ros_build.set_defaults(handler=_build_ros)

    scorecard = subparsers.add_parser(
        "build-scorecard",
        help="grade the served models against the season so far and write scorecard.json",
    )
    scorecard.add_argument("--season", type=int, default=None, help="target season")
    scorecard.add_argument(
        "--out",
        type=Path,
        default=None,
        help=(
            "published data directory: the draft board is read from it and scorecard.json is "
            "written to it"
        ),
    )
    scorecard.add_argument(
        "--store",
        type=Path,
        default=None,
        help=(
            "market-data checkout holding the start/sit projections saved before each kickoff; "
            "without it that model is not graded"
        ),
    )
    scorecard.add_argument("--model", type=Path, default=None, help="ROS model directory")
    scorecard.add_argument("--as-of", default=None, help="RFC 3339 build timestamp")
    scorecard.add_argument("--no-write", action="store_true", help="grade without writing a file")
    scorecard.set_defaults(handler=_build_scorecard)

    season_state = subparsers.add_parser(
        "season-state",
        help="report the deterministic season state and product mode (performs network I/O)",
    )
    season_state.add_argument("--season", type=int, default=None, help="target season")
    season_state.add_argument("--as-of", default=None, help="RFC 3339 timestamp")
    season_state.add_argument("--json", action="store_true", help="emit machine-readable output")
    season_state.set_defaults(handler=_season_state)

    card = subparsers.add_parser(
        "model-card",
        help="generate the intrinsic model card and the tier-method report",
    )
    card.add_argument("--model", type=Path, default=None, help="production model directory")
    card.add_argument("--out", type=Path, default=None, help="card output directory")
    card.add_argument("--data", type=Path, default=None, help="historical dataset directory")
    card.add_argument("--predictions", type=Path, default=None, help="out-of-fold prediction dir")
    card.add_argument("--git-sha", default=None, help="code SHA to record")
    card.set_defaults(handler=_model_card)

    audit = subparsers.add_parser(
        "audit-convergence",
        help="judge simulation convergence at the promoted draw count (ADR-034, Phase 8)",
    )
    audit.add_argument(
        "--report",
        type=Path,
        default=None,
        help="Phase-4 simulation experiment report (defaults to the committed one)",
    )
    audit.add_argument("--out", type=Path, default=None, help="where to write the audit report")
    audit.set_defaults(handler=_audit_convergence)

    snapshot = subparsers.add_parser(
        "snapshot-market",
        help="retrieve MFL cohorts and append one point-in-time snapshot (network)",
    )
    snapshot.add_argument("--season", type=int, default=None, help="market season")
    snapshot.add_argument(
        "--store",
        type=Path,
        default=None,
        help="checkout of the market-data branch (ADR-038)",
    )
    snapshot.add_argument(
        "--cohorts",
        default="production",
        help="'production', 'study', or a comma-separated cohort id list",
    )
    snapshot.add_argument("--as-of", default=None, help="RFC 3339 retrieval timestamp")
    snapshot.add_argument("--git-sha", default=None, help="code SHA to record")
    snapshot.add_argument(
        "--pause",
        type=float,
        default=1.0,
        help="seconds between MFL requests; MFL throttles over-limit clients",
    )
    snapshot.add_argument("--no-write", action="store_true", help="fetch without retaining")
    snapshot.set_defaults(handler=_snapshot_market)

    source_capture = subparsers.add_parser(
        "capture-market-source",
        help="retrieve one Phase-10 market source and append its snapshot (network)",
    )
    source_capture.add_argument(
        "source",
        choices=sorted(MARKET_SOURCE_SPECS),
        help="which market source to capture",
    )
    source_capture.add_argument("--season", type=int, default=None, help="market season")
    source_capture.add_argument(
        "--store",
        type=Path,
        default=None,
        help="checkout of the market-data store (ADR-038, ADR-049)",
    )
    source_capture.add_argument("--as-of", default=None, help="override the retrieval instant")
    source_capture.add_argument("--git-sha", default=None, help="build commit for the manifest")
    source_capture.add_argument("--pause", type=float, default=1.5, help="seconds between calls")
    source_capture.add_argument(
        "--no-write",
        action="store_true",
        help="retrieve and report without appending to the store",
    )
    source_capture.set_defaults(handler=_capture_market_source)

    linkage = subparsers.add_parser(
        "link-market-source",
        help="propose canonical aliases for a source with no id bridge (network)",
    )
    linkage.add_argument(
        "source",
        choices=[FFC_SOURCE_ID],
        default=FFC_SOURCE_ID,
        nargs="?",
        help="which market source to link",
    )
    linkage.add_argument("--season", type=int, default=None, help="market season")
    linkage.add_argument(
        "--out",
        type=Path,
        default=None,
        help="where to write the linkage report and quarantine (default docs/source-probes/)",
    )
    linkage.add_argument(
        "--reviewed-by",
        default="phase10-linkage",
        help="who or what produced the alias file",
    )
    linkage.add_argument(
        "--no-write",
        action="store_true",
        help="measure coverage without writing the alias file",
    )
    linkage.set_defaults(handler=_link_market_source)

    status_capture = subparsers.add_parser(
        "capture-status",
        help="retrieve Sleeper current player status and retain it (network)",
    )
    status_capture.add_argument("--season", type=int, default=None)
    status_capture.add_argument("--store", type=Path, default=None)
    status_capture.add_argument("--as-of", default=None, help="RFC 3339 retrieval timestamp")
    status_capture.add_argument("--git-sha", default=None)
    status_capture.add_argument("--no-write", action="store_true")
    status_capture.set_defaults(handler=_capture_status)

    behavior_capture = subparsers.add_parser(
        "capture-behavior",
        help="retrieve Sleeper trending add/drop counts and retain them (network)",
    )
    behavior_capture.add_argument("--season", type=int, default=None)
    behavior_capture.add_argument("--store", type=Path, default=None)
    behavior_capture.add_argument("--as-of", default=None, help="RFC 3339 retrieval timestamp")
    behavior_capture.add_argument(
        "--lookback-hours",
        type=int,
        default=None,
        help="the window to REQUEST; Sleeper confirms no window, so this is recorded as a request",
    )
    behavior_capture.add_argument("--limit", type=int, default=None, help="rows to request")
    behavior_capture.add_argument("--git-sha", default=None)
    behavior_capture.add_argument("--no-write", action="store_true")
    behavior_capture.set_defaults(handler=_capture_behavior)

    ownership_capture = subparsers.add_parser(
        "capture-espn-ownership",
        help="retrieve ESPN roster/start percentages once a day and retain them (network)",
    )
    ownership_capture.add_argument("--season", type=int, default=None)
    ownership_capture.add_argument("--store", type=Path, default=None)
    ownership_capture.add_argument("--as-of", default=None, help="RFC 3339 retrieval timestamp")
    ownership_capture.add_argument("--git-sha", default=None)
    ownership_capture.add_argument(
        "--force",
        action="store_true",
        help="capture even when a valid capture is already retained for today",
    )
    ownership_capture.add_argument("--no-write", action="store_true")
    ownership_capture.set_defaults(handler=_capture_espn_ownership)

    history = subparsers.add_parser(
        "validate-market-history",
        help="verify the append-only snapshot store against its manifests",
    )
    history.add_argument("store", type=Path, nargs="?", default=None)
    history.add_argument("--season", type=int, default=None)
    history.add_argument("--source", default=None, help="source id to verify")
    history.set_defaults(handler=_validate_market_history)

    cohorts = subparsers.add_parser(
        "measure-market-cohorts",
        help="measure and select MFL cohorts from a retained snapshot (offline)",
    )
    cohorts.add_argument("--season", type=int, default=None)
    cohorts.add_argument("--store", type=Path, default=None)
    cohorts.add_argument("--snapshot", default=None, help="snapshot key; default is latest")
    cohorts.add_argument(
        "--board",
        type=Path,
        default=None,
        help="tier artifact directory supplying the reference fair board",
    )
    cohorts.add_argument("--out", type=Path, default=None, help="report output directory")
    cohorts.add_argument("--git-sha", default=None)
    cohorts.set_defaults(handler=_measure_market_cohorts)

    arbitrage = subparsers.add_parser(
        "build-arbitrage",
        help="build the deterministic A0 arbitrage board from retained prices (offline)",
    )
    arbitrage.add_argument("--season", type=int, default=None)
    arbitrage.add_argument("--store", type=Path, default=None)
    arbitrage.add_argument("--snapshot", default=None, help="snapshot key; default is latest")
    arbitrage.add_argument(
        "--artifacts",
        type=Path,
        default=None,
        help="artifact directory holding tiers.json; also the output directory",
    )
    arbitrage.add_argument(
        "--selection",
        type=Path,
        default=None,
        help="cohort report JSON; default is the newest under docs/market-cohorts",
    )
    arbitrage.add_argument(
        "--full-board",
        type=Path,
        default=None,
        help=(
            "the untruncated board written by `build-current --full-board`; without it no "
            "player is surfaced from beyond the published depth"
        ),
    )
    arbitrage.add_argument("--as-of", default=None, help="RFC 3339 build timestamp")
    arbitrage.add_argument("--git-sha", default=None)
    arbitrage.add_argument("--no-write", action="store_true")
    arbitrage.set_defaults(handler=_build_arbitrage)

    arbitrage_card = subparsers.add_parser(
        "arbitrage-card",
        help="generate the arbitrage method card from the evidence that produced it",
    )
    arbitrage_card.add_argument("--artifacts", type=Path, default=None)
    arbitrage_card.add_argument("--selection", type=Path, default=None)
    arbitrage_card.add_argument("--out", type=Path, default=None)
    arbitrage_card.add_argument("--git-sha", default=None)
    arbitrage_card.set_defaults(handler=_arbitrage_card)

    dictionary = subparsers.add_parser(
        "feature-dictionary",
        help="print the historical feature dictionary",
    )
    dictionary.add_argument(
        "--ros",
        action="store_true",
        help="print the Phase-11 in-season dictionary instead of the preseason one",
    )
    dictionary.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
    )
    dictionary.set_defaults(handler=_feature_dictionary)

    # The weekly start/sit model (ADR-096) keeps its commands in one module of its own.
    from ffdraft.weekly.cli import register as register_weekly

    register_weekly(subparsers, repo_root=repo_root)

    return parser


def _config_check(args: argparse.Namespace) -> int:
    app = load_app_config()
    # Presence only. ADR-017 forbids printing, logging or serializing a secret value.
    presence = app.mfl_client.presence()
    payload = {
        "repo_root": str(app.root),
        "league": {
            "schema_version": app.league.schema_version,
            "default_preset": app.league.default_preset.preset_id,
            "presets": sorted(app.league.presets),
            "scoring_presets": sorted(str(preset) for preset in app.league.scoring),
        },
        "registry": {
            "schema_version": app.registry.schema_version,
            "arbitrage_mode": app.arbitrage_mode,
            "benchmark_only": sorted(app.registry.benchmark_only_sources),
            "policies": {
                source_id: str(entry.policy)
                for source_id, entry in sorted(app.registry.sources.items())
            },
        },
        "mfl_client_secrets_present": presence,
        "mfl_client_registered": app.mfl_client.registered,
        "mfl_client_warnings": list(app.mfl_client.warnings()),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"repo root            {payload['repo_root']}")
        print(f"league config        v{app.league.schema_version}")
        print(f"default preset       {app.league.default_preset.preset_id}")
        print(f"source registry      v{app.registry.schema_version}")
        print(f"arbitrage mode       {app.arbitrage_mode}")
        print(f"benchmark-only       {', '.join(sorted(app.registry.benchmark_only_sources))}")
        rendered = ", ".join(
            f"{name}={'set' if is_present else 'unset'}" for name, is_present in presence.items()
        )
        print(f"mfl client secrets   {rendered}")
    return 0


def _build_fixture(args: argparse.Namespace) -> int:
    root = repo_root()
    fixtures = args.fixtures or (root / DEFAULT_FIXTURE_DIR)
    out_dir = args.out or (root / DEFAULT_ARTIFACT_DIR)
    generated_at = parse_utc(args.generated_at) if args.generated_at else None

    kwargs = {}
    if args.build_id:
        kwargs["build_id"] = args.build_id
    result = build_fixture_artifacts(
        fixture_dir=fixtures,
        out_dir=out_dir,
        generated_at=generated_at,
        git_sha=args.git_sha,
        **kwargs,
    )
    for path in result.written:
        print(f"wrote {path}")
    for artifact, records in sorted(result.records.items()):
        print(f"  {artifact}: {len(records)} record(s)")
    return _report_gate(result.gate)


def _package_site_data(args: argparse.Namespace) -> int:
    from ffdraft.artifacts.serving import package_serving, serving_report

    directory = args.directory or (repo_root() / DEFAULT_ARTIFACT_DIR)
    if not directory.is_dir():
        print(f"no artifact directory at {directory}", file=sys.stderr)
        return 2
    layout = package_serving(directory)
    report = serving_report(directory)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"packaged {len(layout.files)} served files into {directory}")
    manifest = report["manifest"]
    print(f"  manifest.json  {manifest['raw']:>10,} B raw  {manifest['gzip']:>8,} B gzip")
    for family, entry in report["families"].items():
        print(
            f"  {family:<24} {entry['files']:>4} file(s) {entry['raw']:>10,} B raw "
            f"{entry['gzip']:>9,} B gzip  (largest {entry['max_gzip']:,} B)",
        )
    return 0


def _validate_artifacts(args: argparse.Namespace) -> int:
    directory = args.directory or (repo_root() / DEFAULT_ARTIFACT_DIR)
    gate = validate_artifact_directory(directory, require_serving=args.require_serving)
    if args.json:
        print(json.dumps(gate.to_dict(), indent=2))
        return 0 if gate.passed else 1
    print(f"validating {directory}")
    return _report_gate(gate)


def _build_historical(args: argparse.Namespace) -> int:
    out_dir = args.out or (repo_root() / DEFAULT_HISTORICAL_DIR)
    seasons = tuple(range(args.first_season, args.last_season + 1))
    if not seasons:
        print(
            f"empty season range {args.first_season}-{args.last_season}",
            file=sys.stderr,
        )
        return 2
    generated_at = parse_utc(args.generated_at) if args.generated_at else None
    dataset, written = run_historical_build(
        out_dir=out_dir,
        seasons=seasons,
        generated_at=generated_at,
        git_sha=args.git_sha,
        league_preset_ids=args.league_preset,
        write=not args.no_write,
        verify_target_season_independence=not args.skip_independence_check,
    )
    print(
        f"seasons {seasons[0]}-{seasons[-1]}: "
        f"{dataset.features.height} feature row(s), "
        f"{dataset.fantasy_labels.height} fantasy label(s), "
        f"{dataset.vorp_labels.height} VORP label(s)",
    )
    for path in written:
        print(f"wrote {path}")
    return _report_gate(dataset.gate)


def _validate_historical(args: argparse.Namespace) -> int:
    directory = args.directory or (repo_root() / DEFAULT_HISTORICAL_DIR)
    gate = validate_historical_directory(directory)
    if args.json:
        print(json.dumps(gate.to_dict(), indent=2))
        return 0 if gate.passed else 1
    print(f"validating {directory}")
    return _report_gate(gate)


def _ros_sources(seasons: Sequence[int], generated_at: Any) -> Any:
    from ffdraft.features.sources import load_historical_sources

    return load_historical_sources(target_seasons=seasons, as_of=generated_at)


def _build_ros_dataset(args: argparse.Namespace) -> int:
    out_dir = args.out or (repo_root() / DEFAULT_ROS_DATA_DIR)
    historical = args.historical or (repo_root() / DEFAULT_HISTORICAL_DIR)
    seasons = tuple(range(args.first_season, args.last_season + 1))
    if not seasons:
        print(f"empty season range {args.first_season}-{args.last_season}", file=sys.stderr)
        return 2
    features_path = historical / "features.parquet"
    if not features_path.is_file():
        print(
            f"{features_path} not found; run `ffdraft build-historical --last-season "
            f"{args.last_season}` first",
            file=sys.stderr,
        )
        return 2
    generated_at = parse_utc(args.generated_at) if args.generated_at else None
    loaded = _ros_sources(seasons, generated_at)
    dataset = build_ros_dataset(
        loaded.sources,
        pl.read_parquet(features_path),
        config=load_app_config(),
        seasons=seasons,
        generated_at=generated_at,
        git_sha=args.git_sha,
        verify_cutoff_independence=not args.skip_independence_check,
    )
    print(
        f"seasons {seasons[0]}-{seasons[-1]}: {dataset.frame.height} snapshot row(s) across "
        f"{len(dataset.seasons)} season(s)",
    )
    if not args.no_write:
        for path in write_ros_dataset(dataset, out_dir):
            print(f"wrote {path}")
    return _report_gate(QualityGate().extend(dataset.checks))


def _evaluate_ros(args: argparse.Namespace) -> int:
    """The frozen Phase-11 comparison. Development folds unless the seal is opened."""
    data_dir = args.data or (repo_root() / DEFAULT_ROS_DATA_DIR)
    historical = args.historical or (repo_root() / DEFAULT_HISTORICAL_DIR)
    out_dir = args.out or (repo_root() / DEFAULT_ROS_EXPERIMENT_DIR)

    authorization: RosFinalEvalAuthorization | None = None
    if args.final_eval:
        if not args.confirm_final_eval or not args.final_eval_reason:
            print(
                "--final-eval requires both --confirm-final-eval <token> and "
                "--final-eval-reason <why>; refusing to unseal the rest-of-season holdout",
                file=sys.stderr,
            )
            return 2
        authorization = RosFinalEvalAuthorization(
            confirmation=args.confirm_final_eval,
            reason=args.final_eval_reason,
        )

    dataset = load_ros_dataset(data_dir, authorization=authorization)
    preseason = preseason_modelling_frame(
        pl.read_parquet(historical / "features.parquet"),
        pl.read_parquet(historical / "labels_fantasy.parquet"),
        seasons=dataset.seasons,
        authorization=authorization,
    )
    defaults = RosExperimentConfig()
    folds: tuple[RosFold, ...]
    if authorization is not None:
        folds = (ros_final_fold(authorization=authorization),)
    elif args.validation_season:
        folds = ros_development_folds(sorted(args.validation_season))
    else:
        folds = ros_development_folds()
    config = RosExperimentConfig(
        seed=args.seed if args.seed is not None else defaults.seed,
        replicates=(
            args.bootstrap_replicates
            if args.bootstrap_replicates is not None
            else defaults.replicates
        ),
        folds=folds,
        label="final_holdout" if authorization is not None else "development",
    )
    print(
        f"ROS snapshots: {dataset.frame.height} row(s), seasons "
        f"{dataset.seasons[0]}-{dataset.seasons[-1]}; withheld "
        f"{dataset.withheld_rows} sealed row(s) from {list(dataset.withheld_seasons)}",
    )
    predictions_frame = pl.read_parquet(args.predictions) if args.predictions else None
    if predictions_frame is not None:
        print(
            f"re-scoring {predictions_frame.height} frozen prediction row(s) from "
            f"{args.predictions}; no model is refitted",
        )
    result = run_ros_experiment(
        dataset,
        preseason,
        config=config,
        predictions_frame=predictions_frame,
    )
    for path in write_ros_report(
        result,
        out_dir,
        cells_dir=data_dir,
        predictions_dir=data_dir,
    ):
        print(f"wrote {path}")
    if authorization is not None:
        print("ROS FINAL HOLDOUT CONSUMED - it is no longer an untouched holdout")
    if args.json:
        print(json.dumps(result.gate.to_dict(), indent=2, sort_keys=True))
    else:
        print(f"primary baseline: {result.primary_baseline}")
        print(f"promoted (v1)   : {result.gate.promoted}")
        for reason in result.gate.reasons:
            print(f"  v1 failed: {reason}")
        print(f"promoted (v2)   : {result.gate_v2.promoted}")
        for reason in result.gate_v2.reasons:
            print(f"  v2 failed: {reason}")
    return _report_gate(QualityGate().extend(result.checks))


def _evaluate_ros_value(args: argparse.Namespace) -> int:
    """The Phase-11 value study. Development folds only; the sealed season is never loaded."""
    from dataclasses import replace as dataclass_replace

    from ffdraft.ros.study import RosValueStudyConfig, run_ros_value_study
    from ffdraft.ros.value_report import write_ros_value_report

    data_dir = args.data or (repo_root() / DEFAULT_ROS_DATA_DIR)
    out_dir = args.out or (repo_root() / DEFAULT_ROS_VALUE_DIR)
    dataset = load_ros_dataset(data_dir)
    config = RosValueStudyConfig()
    if args.seed is not None:
        config = dataclass_replace(config, seed=args.seed, alternate_seed=args.seed + 1)
    if args.draws is not None:
        config = dataclass_replace(config, draws=args.draws)
    if args.stability_replicates is not None:
        config = dataclass_replace(config, stability_replicates=args.stability_replicates)
    print(
        f"ROS snapshots: {dataset.frame.height} row(s); study fold {config.fold.fold_id}",
    )
    result = run_ros_value_study(dataset, load_app_config().league, config=config)
    for path in write_ros_value_report(result, out_dir):
        print(f"wrote {path}")
    if args.json:
        print(json.dumps(result.to_dict()["replacement"]["decision"], indent=2, sort_keys=True))
    else:
        print(f"replacement rule: {result.replacement_decision.selected}")
        print(f"draws           : {result.convergence_decision.selected}")
        print(f"tier penalty    : {result.tier_decision.selected}")
        print(f"tier stability  : {result.stability_decision.selected}")
    return _report_gate(QualityGate().extend(result.checks))


def _ros_attribution(args: argparse.Namespace) -> int:
    """Fit the candidate on one fold and explain a handful of players. Offline only."""
    from ffdraft.ros.attribution import DEFAULT_TOP_K, attribute_players
    from ffdraft.ros.candidates import RosHurdleCandidate
    from ffdraft.ros.dictionary import ros_feature_selection
    from ffdraft.ros.estimators import ROS_TARGET_COLUMN, RosFitContext

    data_dir = args.data or (repo_root() / DEFAULT_ROS_DATA_DIR)
    out_dir = args.out or (repo_root() / DEFAULT_ROS_EXPERIMENT_DIR / "attribution")
    dataset = load_ros_dataset(data_dir)
    folds = {fold.validation_season: fold for fold in ros_development_folds()}
    fold = folds.get(args.season)
    if fold is None:
        print(
            f"season {args.season} is not a development validation season; choose one of "
            f"{sorted(folds)}",
            file=sys.stderr,
        )
        return 2

    group = (pl.col("position") == args.position) & (
        pl.col("scoring_preset") == args.scoring_preset
    )
    train = dataset.frame.filter(pl.col("season").is_in(list(fold.train_seasons)) & group)
    rows = (
        dataset.frame.filter(
            (pl.col("season") == args.season)
            & (pl.col("through_week") == args.through_week)
            & group,
        )
        .sort(ROS_TARGET_COLUMN, descending=True)
        .head(args.top_players)
    )
    if train.is_empty() or rows.is_empty():
        print("no rows to explain for that season, week, position and preset", file=sys.stderr)
        return 2

    selection = ros_feature_selection()
    context = RosFitContext(
        fold=fold,
        position=args.position,
        scoring_preset=args.scoring_preset,
        features=tuple(name for name in selection.included if name in dataset.frame.columns),
        seed=ROS_SEED,
    )
    candidate = RosHurdleCandidate()
    fitted = candidate.fit_components(train, context)
    attributions = attribute_players(
        fitted,
        rows,
        top_k=args.top_k if args.top_k is not None else DEFAULT_TOP_K,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    path = (
        out_dir
        / f"{args.season}-w{args.through_week:02d}-{args.position}-{args.scoring_preset}.json"
    )
    payload = {
        "fold": fold.to_dict(),
        "components": fitted.describe(),
        "players": [item.to_dict() for item in attributions],
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    for item in attributions[:3]:
        top = item.components["availability"]["top_positive"]
        leading = top[0].feature if top else "none"
        print(f"  {item.display_name or item.player_id}: availability led by {leading}")
    return 0


def _ros_model_card(args: argparse.Namespace) -> int:
    from ffdraft.ros.card import write_ros_card
    from ffdraft.ros.frozen import ROS_MODEL_VERSION

    experiments = args.experiments or (repo_root() / DEFAULT_ROS_EXPERIMENT_DIR)
    value = args.value or (repo_root() / DEFAULT_ROS_VALUE_DIR)
    out_dir = args.out or (repo_root() / DEFAULT_CARD_DIR)
    model_dir = args.model or (repo_root() / DEFAULT_MODEL_DIR / ROS_MODEL_VERSION)
    written = write_ros_card(
        development_path=experiments / "experiment.json",
        final_path=experiments / "final_holdout.json",
        value_path=value / "value_study.json",
        out_dir=out_dir,
        git_sha=args.git_sha or "unknown",
        production_path=model_dir / "metadata.json",
    )
    for path in written:
        print(f"wrote {path}")
    return 0


def _evaluate_intrinsic(args: argparse.Namespace) -> int:
    data_dir = args.data or (repo_root() / DEFAULT_HISTORICAL_DIR)
    out_dir = args.out or (repo_root() / DEFAULT_EXPERIMENT_DIR)
    generated_at = parse_utc(args.generated_at) if args.generated_at else None

    defaults = ExperimentConfig()
    windows = (
        tuple(WindowPolicy(value) for value in args.window) if args.window else defaults.windows
    )
    config = ExperimentConfig(
        windows=windows,
        model_ids=tuple(args.model) if args.model else defaults.model_ids,
        seed=args.seed if args.seed is not None else defaults.seed,
        bootstrap_replicates=(
            args.bootstrap_replicates
            if args.bootstrap_replicates is not None
            else defaults.bootstrap_replicates
        ),
        validation_seasons=(
            tuple(sorted(args.validation_season))
            if args.validation_season
            else defaults.validation_seasons
        ),
        include_w1_diagnostic_folds=not args.no_diagnostic_folds,
    )

    if args.final_eval:
        return _final_holdout_eval(args, data_dir=data_dir, out_dir=out_dir, config=config)

    selection = core_feature_selection()
    dataset = load_modeling_dataset(data_dir, selection=selection)
    print(
        f"modelling frame: {dataset.frame.height} row(s), seasons "
        f"{dataset.seasons[0]}-{dataset.seasons[-1]}; withheld "
        f"{dataset.withheld_rows} sealed row(s) from {list(dataset.withheld_seasons)}",
    )
    print(
        f"feature set {selection.version} ({selection.fingerprint()}): "
        f"{len(selection.included)} input(s), {len(selection.excluded)} excluded",
    )
    result = run_experiment(dataset, config=config)
    written = write_report(
        result,
        out_dir,
        git_sha=args.git_sha,
        generated_at=generated_at,
        write_predictions=args.write_predictions,
    )
    for path in written:
        print(f"wrote {path}")

    gate = QualityGate().extend(experiment_checks(result))
    if args.json:
        print(json.dumps(result.selection, indent=2, sort_keys=True))
    else:
        print(f"training window: {result.window_decision.selected}")
        print(f"promoted model : {result.selection.get('promoted_model') or 'none'}")
        print(f"runtime        : {result.runtime_seconds}s")
    return _report_gate(gate)


def _final_holdout_eval(
    args: argparse.Namespace,
    *,
    data_dir: Path,
    out_dir: Path,
    config: ExperimentConfig,
) -> int:
    """The sealed path. Deliberately verbose and deliberately hard to reach.

    The model set defaults to the permanent baseline plus the *frozen production*
    architecture, not to Phase 3's candidates: the holdout exists to judge what will ship.
    Passing ``--model`` overrides it, which is what the synthetic-data tests do.
    """
    from ffdraft.modeling.frozen import PRODUCTION_MODEL_ID

    if not args.model:
        config = replace(
            config,
            model_ids=(config.criteria.primary_baseline, PRODUCTION_MODEL_ID),
        )
    if not args.confirm_final_eval or not args.final_eval_reason:
        print(
            "--final-eval requires both --confirm-final-eval <token> and "
            "--final-eval-reason <why>; refusing to unseal the final holdout",
            file=sys.stderr,
        )
        return 2
    authorization = FinalEvalAuthorization(
        confirmation=args.confirm_final_eval,
        reason=args.final_eval_reason,
    )
    if len(config.windows) != 1:
        print(
            "the final holdout is evaluated against exactly one frozen training window; "
            "pass a single --window",
            file=sys.stderr,
        )
        return 2
    dataset = load_modeling_dataset(data_dir, authorization=authorization)
    result = run_final_holdout_evaluation(
        dataset,
        authorization=authorization,
        window=config.windows[0],
        config=config,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "final_holdout.json"
    path.write_text(json.dumps(result.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    print("FINAL HOLDOUT CONSUMED — it is no longer an untouched holdout")
    return _report_gate(QualityGate().extend(result.checks))


def _evaluate_distribution(args: argparse.Namespace) -> int:
    """Phase-4 stage B. Development folds only; the sealed season is dropped at load time."""
    data_dir = args.data or (repo_root() / DEFAULT_HISTORICAL_DIR)
    out_dir = args.out or (repo_root() / DEFAULT_DISTRIBUTION_DIR)
    predictions_dir = args.predictions_out or (repo_root() / DEFAULT_PHASE4_DATA_DIR)
    generated_at = parse_utc(args.generated_at) if args.generated_at else None

    defaults = DistributionConfig()
    config = DistributionConfig(
        window=defaults.window,
        validation_seasons=(
            tuple(sorted(args.validation_season))
            if args.validation_season
            else defaults.validation_seasons
        ),
        seed=args.seed if args.seed is not None else defaults.seed,
        bootstrap_replicates=(
            args.bootstrap_replicates
            if args.bootstrap_replicates is not None
            else defaults.bootstrap_replicates
        ),
        composition_draws=(
            args.composition_draws
            if args.composition_draws is not None
            else defaults.composition_draws
        ),
        include_references=not args.no_references,
    )

    selection = core_feature_selection()
    dataset = load_modeling_dataset(data_dir, selection=selection)
    print(
        f"modelling frame: {dataset.frame.height} row(s), seasons "
        f"{dataset.seasons[0]}-{dataset.seasons[-1]}; withheld "
        f"{dataset.withheld_rows} sealed row(s) from {list(dataset.withheld_seasons)}",
    )
    result = run_distribution_study(dataset, config=config)
    written = write_distribution_report(
        result,
        out_dir,
        git_sha=args.git_sha,
        generated_at=generated_at,
        predictions_dir=predictions_dir,
    )
    for path in written:
        print(f"wrote {path}")

    if args.json:
        print(json.dumps(result.selected, indent=2, sort_keys=True, default=str))
    else:
        print(f"calibration    : {result.calibration_decision.selected}")
        print(f"horizon        : {result.horizon_decision.selected}")
        print(f"candidate      : {result.candidate_decision.selected}")
        print(f"promoted       : {result.selected['model_id']}")
        print(f"runtime        : {result.runtime_seconds}s")
    return _report_gate(QualityGate().extend(result.checks))


def _phase4_inputs(args: argparse.Namespace) -> tuple[Any, Any, Any, Any]:
    """The three tables and the league config every stage-C study reads."""
    import polars as pl

    from ffdraft.modeling.distribution import OOF_PREDICTIONS_FILE

    data_dir = args.data or (repo_root() / DEFAULT_HISTORICAL_DIR)
    predictions_dir = args.predictions or (repo_root() / DEFAULT_PHASE4_DATA_DIR)
    predictions = load_oof_predictions(predictions_dir / OOF_PREDICTIONS_FILE)
    dataset = load_modeling_dataset(data_dir, selection=core_feature_selection())
    realized = pl.read_parquet(data_dir / "labels_vorp.parquet")
    return predictions, dataset.frame, realized, load_app_config().league


def _evaluate_simulation(args: argparse.Namespace) -> int:
    """Phase-4 stage C: draw count and ranking statistic. Development folds only."""
    out_dir = args.out or (repo_root() / DEFAULT_SIMULATION_DIR)
    generated_at = parse_utc(args.generated_at) if args.generated_at else None
    predictions, modelling_frame, realized, league = _phase4_inputs(args)

    defaults = SimulationStudyConfig()
    config = SimulationStudyConfig(
        seed=args.seed if args.seed is not None else defaults.seed,
        second_seed=(args.seed + 1) if args.seed is not None else defaults.second_seed,
    )
    print(
        f"out-of-fold predictions: {predictions.height} row(s), seasons "
        f"{sorted(set(predictions['season'].to_list()))}",
    )
    result = run_simulation_study(
        predictions,
        modelling_frame,
        realized,
        league,
        config=config,
    )
    for path in write_simulation_report(
        result,
        out_dir,
        git_sha=args.git_sha,
        generated_at=generated_at,
    ):
        print(f"wrote {path}")
    print(f"draw count     : {result.draws}")
    print(f"rank statistic : {result.statistic}")
    print(f"runtime        : {result.runtime_seconds}s")
    return _report_gate(QualityGate().extend(result.checks))


def _evaluate_tiers(args: argparse.Namespace) -> int:
    """Phase-4 stage C: tier penalty and stability. Development folds only."""
    out_dir = args.out or (repo_root() / DEFAULT_TIER_DIR)
    report_path = args.simulation_report or (
        repo_root() / DEFAULT_SIMULATION_DIR / "experiment.json"
    )
    generated_at = parse_utc(args.generated_at) if args.generated_at else None

    draws, statistic = args.draws, args.statistic
    if (draws is None or statistic is None) and report_path.is_file():
        payload = json.loads(report_path.read_text(encoding="utf-8"))
        draws = draws if draws is not None else int(payload["selected_draws"])
        statistic = statistic or str(payload["selected_ranking_statistic"])
    if draws is None or statistic is None:
        print(
            "the tier study needs a draw count and a ranking statistic; run "
            "`ffdraft evaluate-simulation` first or pass --draws and --statistic",
            file=sys.stderr,
        )
        return 2

    predictions, modelling_frame, realized, league = _phase4_inputs(args)
    defaults = TierStudyConfig(draws=draws, statistic=statistic)
    config = TierStudyConfig(
        draws=draws,
        statistic=statistic,
        seed=args.seed if args.seed is not None else defaults.seed,
        bootstrap_replicates=(
            args.bootstrap_replicates
            if args.bootstrap_replicates is not None
            else defaults.bootstrap_replicates
        ),
    )
    print(f"tier study: {draws} draws, ranked by {statistic}")
    result = run_tier_study(predictions, modelling_frame, realized, league, config=config)
    for path in write_tier_report(
        result,
        out_dir,
        git_sha=args.git_sha,
        generated_at=generated_at,
    ):
        print(f"wrote {path}")
    print(f"penalty        : {result.penalty_decision.selected}")
    print(f"stability      : {result.stability_decision.selected}")
    print(f"runtime        : {result.runtime_seconds}s")
    return _report_gate(QualityGate().extend(result.checks))


def _production_model_dir(root: Path) -> Path:
    from ffdraft.modeling.frozen import PRODUCTION_SPEC

    return root / PRODUCTION_SPEC.model_version


def _train_production(args: argparse.Namespace) -> int:
    """Train the frozen architecture. The seal still has to be opened deliberately."""
    from ffdraft.modeling.frozen import (
        PRODUCTION_LAST_TRAINING_SEASON,
        PRODUCTION_SPEC,
    )

    data_dir = args.data or (repo_root() / DEFAULT_HISTORICAL_DIR)
    root = args.out or (repo_root() / DEFAULT_MODEL_DIR)
    last_season = args.last_season or PRODUCTION_LAST_TRAINING_SEASON
    generated_at = parse_utc(args.generated_at) if args.generated_at else None

    authorization = None
    if args.allow_unsealed:
        if not args.confirm_final_eval or not args.final_eval_reason:
            print(
                "--allow-unsealed requires both --confirm-final-eval <token> and "
                "--final-eval-reason <why>",
                file=sys.stderr,
            )
            return 2
        authorization = FinalEvalAuthorization(
            confirmation=args.confirm_final_eval,
            reason=args.final_eval_reason,
        )

    dataset = load_modeling_dataset(
        data_dir,
        selection=core_feature_selection(),
        authorization=authorization,
    )
    frame = dataset.frame.filter(pl.col("season") <= last_season)
    seasons = sorted(set(frame.get_column("season").to_list()))
    print(
        f"training {PRODUCTION_SPEC.model_version} on {frame.height} row(s), seasons "
        f"{seasons[0]}-{seasons[-1]}",
    )
    model = train_production_model(
        frame,
        spec=PRODUCTION_SPEC,
        dataset_manifest=dataset.dataset_manifest,
        git_sha=args.git_sha or "unknown",
        generated_at=generated_at,
    )
    out_dir = _production_model_dir(root)
    written = model.save(out_dir)
    print(f"wrote {len(written)} file(s) to {out_dir}")
    print(f"groups: {len(model.groups)}; features: {len(model.features)}")
    return 0


def _train_ros_production(args: argparse.Namespace) -> int:
    """Fit the accepted rest-of-season architecture (ADR-078). Not a model change."""
    from ffdraft.ros.cutoff import ROS_CUTOFF_RULE_VERSION
    from ffdraft.ros.frozen import (
        ROS_PRODUCTION_LAST_TRAINING_SEASON,
        ROS_PRODUCTION_SPEC,
        ROS_SERVING_SEASON,
    )
    from ffdraft.ros.labels import ROS_LABEL_VERSION
    from ffdraft.ros.production import train_ros_production_model

    data_dir = args.data or (repo_root() / DEFAULT_ROS_DATA_DIR)
    root = args.out or (repo_root() / DEFAULT_MODEL_DIR)
    last_season = args.last_season or ROS_PRODUCTION_LAST_TRAINING_SEASON
    serving_season = args.serving_season or ROS_SERVING_SEASON
    generated_at = parse_utc(args.generated_at) if args.generated_at else None

    authorization = None
    if args.allow_sealed:
        if not args.confirm_final_eval or not args.final_eval_reason:
            print(
                "--allow-sealed requires both --confirm-final-eval <token> and "
                "--final-eval-reason <why>",
                file=sys.stderr,
            )
            return 2
        authorization = RosFinalEvalAuthorization(
            confirmation=args.confirm_final_eval,
            reason=args.final_eval_reason,
        )

    dataset = load_ros_dataset(data_dir, authorization=authorization)
    frame = dataset.frame.filter(pl.col("season") <= last_season)
    seasons = sorted({int(value) for value in frame.get_column("season").to_list()})
    if not seasons:
        print("no training rows after applying the season window", file=sys.stderr)
        return 2
    print(
        f"fitting {ROS_PRODUCTION_SPEC.model_version} "
        f"({ROS_PRODUCTION_SPEC.configuration_hash()}) on {frame.height} row(s), seasons "
        f"{seasons[0]}-{seasons[-1]}, to serve {serving_season}",
    )
    model = train_ros_production_model(
        frame,
        serving_season=serving_season,
        refit_reason=RosRefitReason(args.refit_reason),
        authorization=authorization,
        dataset_manifest=dataset.manifest,
        cutoff_rule_version=ROS_CUTOFF_RULE_VERSION,
        label_version=ROS_LABEL_VERSION,
        git_sha=args.git_sha or "unknown",
        generated_at=generated_at,
    )
    out_dir = root / ROS_PRODUCTION_SPEC.model_version
    written = model.save(out_dir)
    print(f"wrote {len(written)} file(s) to {out_dir}")
    print(f"groups: {len(model.groups)}; features: {len(model.features)}")
    return 0


def _build_current(args: argparse.Namespace) -> int:
    """Build the current season's board. The cutoff is the build time, not a future anchor."""
    from ffdraft.modeling.frozen import (
        PRODUCTION_BUILD_CONFIG,
        PRODUCTION_SEASON,
    )

    season = args.season or PRODUCTION_SEASON
    root = repo_root() / DEFAULT_MODEL_DIR
    model_dir = args.model or _production_model_dir(root)
    out_dir = args.out or (repo_root() / DEFAULT_ARTIFACT_DIR)
    as_of = parse_utc(args.as_of) if args.as_of else None

    config = CurrentBuildConfig(
        draws=args.draws if args.draws is not None else PRODUCTION_BUILD_CONFIG.draws,
        ranking_statistic=args.statistic or PRODUCTION_BUILD_CONFIG.ranking_statistic,
        tier_algorithm=PRODUCTION_BUILD_CONFIG.tier_algorithm,
        tier_stability_gate=PRODUCTION_BUILD_CONFIG.tier_stability_gate,
        tier_penalty=(
            args.penalty if args.penalty is not None else PRODUCTION_BUILD_CONFIG.tier_penalty
        ),
        # The **published** depth, which is not the modelling constant. `TIER_BOARD_DEPTH`
        # is Phase 4's frozen study depth and every stability figure in the tier method
        # report was measured against it; changing it there would silently restate that
        # evidence. `TIER_DEPTH_RULE` is the publication rule, versioned separately for
        # exactly this reason (ADR-062), and this is the one place the two meet.
        board_depth=args.board_depth if args.board_depth is not None else TIER_DEPTH_RULE.depth,
        seed=PRODUCTION_BUILD_CONFIG.seed,
        league_preset_ids=PRODUCTION_BUILD_CONFIG.league_preset_ids,
        scoring_presets=PRODUCTION_BUILD_CONFIG.scoring_presets,
    )
    result = run_current_build(
        season=season,
        model_dir=model_dir,
        out_dir=out_dir,
        config=config,
        as_of=as_of,
        build_id=args.build_id,
        git_sha=args.git_sha,
        status_store=_market_store(args.store) if args.store is not None else None,
        # ADR-101: reviewed season-ending entries, evidence for the availability policy only.
        availability_overrides=load_availability_overrides(),
        board_out=args.full_board,
        write=not args.no_write,
    )
    print(f"build id       : {result.build_id}")
    print(f"model version  : {result.model_version}")
    print(f"cutoff         : {result.cutoff.rule_version} @ {result.cutoff.anchor_at_utc}")
    for artifact, rows in sorted(result.records.items()):
        print(f"  {artifact}: {len(rows)} record(s)")
    for path in result.written:
        print(f"wrote {path}")
    return _report_gate(result.gate)


def _build_ros(args: argparse.Namespace) -> int:
    """Build the in-season board. Loads the fitted model; never trains (ADR-078)."""
    from dataclasses import replace as _replace

    from ffdraft.pipeline.ros import run_ros_build
    from ffdraft.ros.frozen import ROS_BUILD_CONFIG, ROS_MODEL_VERSION, ROS_SERVING_SEASON

    season = args.season or ROS_SERVING_SEASON
    model_dir = args.model or (repo_root() / DEFAULT_MODEL_DIR / ROS_MODEL_VERSION)
    out_dir = args.out or (repo_root() / DEFAULT_ARTIFACT_DIR)
    config = ROS_BUILD_CONFIG
    if args.draws:
        config = _replace(config, draws=int(args.draws))

    result = run_ros_build(
        season=season,
        model_dir=model_dir,
        out_dir=out_dir,
        config=config,
        as_of=parse_utc(args.as_of) if args.as_of else None,
        through_week=args.through_week,
        build_id=args.build_id,
        git_sha=args.git_sha,
        store=args.store,
        preseason_board=args.preseason_board,
        full_board_out=args.full_board,
        snapshot_out=args.snapshot,
        weekly_model_dir=args.weekly_model,
        shadow_out=args.shadow_out,
        write=not args.no_write,
    )
    print(f"season state  : {result.state.state} ({result.state.mode})")
    print(f"completed week: {result.state.completed_week}")
    if not result.records:
        print("no rest-of-season board was built")
        return _report_gate(result.gate)
    print(f"build id      : {result.build_id}")
    print(f"through week  : {result.through_week}")
    print(f"model         : {result.model_version}")
    print(f"ros_tiers     : {len(result.records.get('ros_tiers', ()))} record(s)")
    disclosures = result.metadata.get("disclosures", {})
    print(f"long absence  : {disclosures.get('long_absence_players', 0)} player(s) flagged")
    for path in result.written:
        print(f"wrote {path}")
    return _report_gate(result.gate)


def _build_scorecard(args: argparse.Namespace) -> int:
    """Grade the served models. Reads both boards; nothing it writes is read by either."""
    from ffdraft.pipeline.scorecard import run_scorecard_build
    from ffdraft.ros.frozen import ROS_MODEL_VERSION, ROS_SERVING_SEASON

    result = run_scorecard_build(
        season=args.season or ROS_SERVING_SEASON,
        out_dir=args.out or (repo_root() / DEFAULT_ARTIFACT_DIR),
        store=args.store,
        ros_model_dir=args.model or (repo_root() / DEFAULT_MODEL_DIR / ROS_MODEL_VERSION),
        as_of=parse_utc(args.as_of) if args.as_of else None,
        write=not args.no_write,
    )
    print(f"through week  : {result.through_week or 'none finished'}")
    for record in result.grades.records:
        if record["position"] == "ALL":
            print(
                f"{record['scoring_preset']:<5}{record['model']:<10}"
                f"right {record['right_rate']:.1%} of {record['calls']} calls; "
                f"{record['yardstick']} {record['yardstick_rate']:.1%}; {record['verdict']}",
            )
    for path in result.written:
        print(f"wrote {path}")
    return _report_gate(result.gate)


def _season_state(args: argparse.Namespace) -> int:
    """Report the season state. The rule is a pure function of the schedule and a timestamp."""
    nflreadpy = nflverse_loaders()

    from ffdraft.ros.frozen import ROS_SERVING_SEASON
    from ffdraft.season.state import season_state_from_schedule

    season = args.season or ROS_SERVING_SEASON
    as_of = parse_utc(args.as_of) if args.as_of else utc_now()
    state = season_state_from_schedule(
        nflreadpy.load_schedules(),
        season=season,
        as_of=as_of,
    )
    if args.json:
        print(json.dumps(state.to_dict(), indent=2, sort_keys=True))
        return 0
    print(f"season        : {state.season}")
    print(f"as of         : {isoformat_utc(state.as_of_utc)}")
    print(f"state         : {state.state} — {state.state.description}")
    print(f"product mode  : {state.mode} ({state.mode.label})")
    print(f"completed week: {state.completed_week}")
    print(f"snapshot week : {state.latest_snapshot_week}")
    transition = state.next_transition_utc
    print(f"next change   : {isoformat_utc(transition) if transition else 'none'}")
    return 0


def _model_card(args: argparse.Namespace) -> int:
    """Generate the model card and tier-method report from the committed reports."""
    root = repo_root()
    model_dir = args.model or _production_model_dir(root / DEFAULT_MODEL_DIR)
    out_dir = args.out or (root / DEFAULT_CARD_DIR)
    data_dir = args.data or (root / DEFAULT_HISTORICAL_DIR)
    predictions_dir = args.predictions or (root / DEFAULT_PHASE4_DATA_DIR)

    inputs = CardInputs.load(
        model_dir,
        distribution=root / DEFAULT_DISTRIBUTION_DIR / "experiment.json",
        simulation=root / DEFAULT_SIMULATION_DIR / "experiment.json",
        tiers=root / DEFAULT_TIER_DIR / "experiment.json",
        final_holdout=root / DEFAULT_HOLDOUT_DIR / "final_holdout.json",
        oof_predictions=predictions_dir / "oof_predictions.parquet",
        fantasy_labels=data_dir / "labels_fantasy.parquet",
        current_build=out_dir / "current_build.json",
        git_sha=args.git_sha or "unknown",
    )
    written = [*write_model_card(inputs, out_dir), *write_tier_method_report(inputs, out_dir)]
    for path in written:
        print(f"wrote {path}")
    return 0


def _audit_convergence(args: argparse.Namespace) -> int:
    """Re-ask ADR-034's question of the promoted configuration only.

    The rule is frozen in :mod:`ffdraft.modeling.convergence_audit` and was committed before
    it was ever pointed at this report. The command reads the committed Phase-4 measurements
    rather than re-running the simulation: re-deriving them would make this a different
    measurement rather than a different question about the same one.

    Exit status is 0 whether or not the audit passes. It is a measurement, not a gate — no
    result of it changes the production draw count, in either direction.
    """
    from ffdraft.modeling.convergence_audit import (
        SIMULATION_CONVERGENCE_AUDIT,
        evidence_from_report,
    )
    from ffdraft.modeling.frozen import PRODUCTION_BUILD_CONFIG

    root = repo_root()
    report_path = args.report or (root / DEFAULT_SIMULATION_DIR / "experiment.json")
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    evidence = evidence_from_report(payload["convergence_measurements"])
    result = SIMULATION_CONVERGENCE_AUDIT.evaluate(
        evidence,
        promoted_draws=PRODUCTION_BUILD_CONFIG.draws,
    )

    print(f"rule              : {result.rule}")
    print(f"promoted draws    : {result.promoted_draws}")
    print(f"comparisons       : {result.comparisons}")
    print(f"simulation verdict: {'converged' if result.converged else 'NOT converged'}")
    print("residual, worst observation per criterion:")
    for name, record in result.residuals.items():
        bound = record["bound"]
        worst = record["worst"]
        upper = record["direction"] > 0
        ok = worst <= bound if upper else worst >= bound
        print(
            f"  {'pass' if ok else 'FAIL'}  {name:<30} {worst:>10.4f} "
            f"{'<=' if upper else '>='} {bound:.4f}",
        )
    for failure in result.failures:
        print(f"  [breach] {failure}")
    print(
        "tier agreement (reported, not decisive; ADR-035 owns it): "
        f"ARI {result.tier_observations['worst_tier_adjusted_rand']:.4f}, "
        f"tier-count difference {result.tier_observations['worst_abs_tier_count_difference']:.0f}",
    )
    for note in result.notes:
        print(f"  [note] {note}")

    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        target = args.out / "convergence_audit.json"
        target.write_text(
            json.dumps(
                {
                    "audit": SIMULATION_CONVERGENCE_AUDIT.to_dict(),
                    "source_report": str(report_path.relative_to(root)),
                    "result": result.to_dict(),
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote {target}")
    return 0


def _market_store(path: Path | None) -> MarketSnapshotStore:
    """Resolve a store directory.

    The default sits *beside* the repository, not inside it: the store is a separate
    long-lived branch (ADR-038), and a default inside the working tree would invite someone
    to commit a day of captures onto a code branch.
    """
    root = path or (repo_root().parent / DEFAULT_MARKET_STORE)
    return MarketSnapshotStore(root=root)


def _snapshot_market(args: argparse.Namespace) -> int:
    """Retrieve MFL cohorts and append one immutable snapshot. **Network I/O.**"""
    from ffdraft.modeling.frozen import PRODUCTION_SEASON

    season = args.season or PRODUCTION_SEASON
    store = _market_store(args.store)
    result = capture_market(
        season=season,
        store=store,
        cohorts=cohort_set(args.cohorts),
        as_of=parse_utc(args.as_of) if args.as_of else None,
        git_sha=args.git_sha,
        write=not args.no_write,
        pause_seconds=args.pause,
    )
    print(f"snapshot       : {result.snapshot_key}")
    print(f"season         : {result.season}")
    print(f"cohorts        : {len(result.manifest.cohorts)}")
    for cohort in result.manifest.cohorts:
        print(
            f"  {cohort.cohort_id:>18}  rows={cohort.row_count:>4}  "
            f"drafts={cohort.total_drafts}  resolved="
            f"{cohort.resolved_players}/{cohort.resolvable_players}",
        )
    print(f"normalized rows: {len(result.rows)}")
    if result.write is not None:
        verb = "already retained (idempotent)" if result.write.idempotent else "retained"
        print(f"{verb}: {result.write.directory}")
    return _report_gate(result.gate)


def _capture_market_source(args: argparse.Namespace) -> int:
    """Retrieve one Phase-10 market source and append its snapshot. **Network I/O.**"""
    import os

    from ffdraft.market.multisource import capture_source, spec_for
    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.secret import secret_from_env

    spec = spec_for(args.source)
    season = args.season or PRODUCTION_SEASON
    store = _market_store(args.store)

    api_key = None
    if spec.source_id == FANTASYPROS_SOURCE_ID:
        # Read here and pass down rather than reaching for the environment inside the
        # adapter: the one place a secret enters the process is easier to audit than three.
        secret = secret_from_env("FANTASYPROS_API_KEY", os.environ)
        if secret is None:
            print("FANTASYPROS_API_KEY is not set; this source can only be captured in Actions")
            return 1
        api_key = secret.reveal()

    result = capture_source(
        source_id=spec.source_id,
        season=season,
        store=store,
        as_of=parse_utc(args.as_of) if args.as_of else None,
        git_sha=args.git_sha,
        api_key=api_key,
        write=not args.no_write,
        pause_seconds=args.pause,
    )
    print(f"source         : {spec.source_id} ({spec.label})")
    print(f"snapshot       : {result.snapshot_key}")
    print(f"season         : {result.season}")
    for cohort in result.manifest.cohorts:
        print(
            f"  {cohort.cohort_id:>22}  rows={cohort.row_count:>4}  resolved="
            f"{cohort.resolved_players}/{cohort.resolvable_players}",
        )
    print(f"normalized rows: {len(result.rows)}")
    print(f"identity       : {result.resolved}/{result.resolvable} ({result.coverage:.1%})")
    if not spec.publishable:
        print(f"NOT PUBLISHED  : {spec.unpublishable_reason}")
    return _report_gate(result.gate)


def _link_market_source(args: argparse.Namespace) -> int:
    """Propose canonical aliases for a source with no id bridge. **Network I/O.**"""
    import json as _json

    from ffdraft.identity.aliases import generated_alias_path
    from ffdraft.identity.linkage import LINKAGE_RULE, SourceRow, link_source_rows
    from ffdraft.market.identity import load_market_identity
    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.sources.base import SourceConfig
    from ffdraft.sources.ffc import FFC_COHORTS, FfcAdpAdapter, _ffc_get

    season = args.season or PRODUCTION_SEASON
    identity = load_market_identity(season)

    # Linkage runs over the union of the scoring cohorts. A player priced only in PPR is
    # still a player, and linking one cohort would leave him unresolved for no reason.
    rows: dict[str, SourceRow] = {}
    adapter = FfcAdpAdapter()
    for cohort in FFC_COHORTS:
        payload = _ffc_get(
            fmt=str(cohort.filters["format"]),
            season=season,
            cohort=cohort,
            config=SourceConfig(season=season),
        )
        batch = adapter.normalize(payload, season=season, cohort=cohort, retrieved_at=utc_now())
        for row in batch.frame.iter_rows(named=True):
            external = str(row["external_player_id"])
            existing = rows.get(external)
            candidate = SourceRow(
                external_player_id=external,
                display_name=str(row["source_display_name"] or ""),
                position=str(row["raw_position"] or ""),
                team=row["source_team"],
                order_key=row["average_pick"],
            )
            # Keep the earliest ADP across cohorts as the rank hint, so the top-300 review
            # list reflects the market that prices him soonest rather than the last one read.
            if existing is None or (candidate.order_key or 1e9) < (existing.order_key or 1e9):
                rows[external] = candidate

    report = link_source_rows(
        list(rows.values()),
        registry=identity.registry,
        source_id=args.source,
        rule=LINKAGE_RULE,
    )
    summary = report.summary()
    print(f"source            : {args.source}")
    print(f"rule              : {LINKAGE_RULE.version}")
    print(f"source rows       : {report.total_rows} ({len(report.excluded)} non-core, excluded)")
    print(f"relevant rows     : {report.relevant}")
    print(f"accepted          : {report.accepted} ({report.coverage:.3%})")
    print(f"quarantined       : {report.quarantined}")
    verdict = "PASS" if report.passes_gate else "FAIL"
    print(f"gate >= {LINKAGE_RULE.min_coverage:.0%}       : {verdict}")
    print(f"top-{LINKAGE_RULE.top_depth} unresolved: {len(report.top_unresolved)}")
    for reason, count in sorted(summary["quarantined_by_reason"].items()):
        print(f"  {reason:>44}  {count}")
    for item in report.top_unresolved[:40]:
        print(
            f"  #{item.rank_hint or '?':>4}  {item.display_name} ({item.position}/{item.team})"
            f"  {item.reason}",
        )

    if args.no_write:
        return 0 if report.passes_gate else 1

    today = utc_now().date().isoformat()
    alias_path = generated_alias_path(args.source)
    alias_path.parent.mkdir(parents=True, exist_ok=True)
    alias_path.write_text(
        _alias_document(report, source_id=args.source, reviewed_by=args.reviewed_by, today=today),
        encoding="utf-8",
    )
    print(f"aliases written   : {alias_path}")

    out_dir = args.out or (Path("docs/source-probes") / today / f"{args.source}-linkage")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        _json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    quarantine = out_dir / "quarantine.csv"
    quarantine.write_text(_quarantine_csv(report), encoding="utf-8")
    print(f"report written    : {out_dir / 'report.json'}")
    print(f"quarantine written: {quarantine}")
    return 0 if report.passes_gate else 1


def _alias_document(report: Any, *, source_id: str, reviewed_by: str, today: str) -> str:
    """The generated alias file, written by hand rather than by a YAML dumper.

    A dumper would produce a valid file with none of the header a reader needs: which rule
    generated it, when, against what coverage, and the standing instruction that a human
    correction belongs in the reviewed file rather than here, where the next run overwrites
    it (ADR-061).
    """
    import yaml as _yaml

    header = (
        f"# GENERATED - do not hand-edit.\n"
        f"#\n"
        f"# Produced by `ffdraft link-market-source {source_id}` under rule "
        f"{report.rule.version} on {today}.\n"
        f"# Coverage: {report.accepted}/{report.relevant} ({report.coverage:.3%}) against a "
        f"{report.rule.min_coverage:.0%} gate.\n"
        f"# Quarantined: {report.quarantined}. Regenerate to refresh; a correction a person\n"
        f"# decides belongs in config/identity-aliases.yaml, which outranks this file and\n"
        f"# which a regeneration cannot overwrite.\n"
    )
    body = _yaml.safe_dump(
        {
            "schema_version": "1.0",
            "aliases": report.alias_entries(reviewed_by=reviewed_by, reviewed_at=today),
        },
        sort_keys=False,
        default_flow_style=False,
        allow_unicode=True,
    )
    return header + body


def _quarantine_csv(report: Any) -> str:
    """The review artifact, with the roadmap's column list verbatim."""
    import csv as _csv
    import io as _io

    rows = [row.to_dict() for row in report.quarantine]
    buffer = _io.StringIO(newline="")
    columns = list(rows[0]) if rows else ["ffc_player_id", "ffc_display_name", "reason"]
    writer = _csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()

    def review_order(item: dict[str, Any]) -> tuple[int, str]:
        return (int(item.get("rank_hint") or 10**9), str(item["ffc_player_id"]))

    for row in sorted(rows, key=review_order):
        writer.writerow(row)
    return buffer.getvalue()


def _capture_status(args: argparse.Namespace) -> int:
    """Retrieve Sleeper current status and retain it. **Network I/O.**"""
    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.status import capture_status, write_status_capture

    season = args.season or PRODUCTION_SEASON
    store = _market_store(args.store)
    gate = QualityGate()
    capture = capture_status(
        season=season,
        as_of=parse_utc(args.as_of) if args.as_of else None,
        git_sha=args.git_sha,
        gate=gate,
    )
    print(f"capture        : {capture.snapshot_key}")
    print(f"rows           : {len(capture.rows)}")
    if not args.no_write:
        for path in write_status_capture(capture, store=store):
            print(f"wrote {path}")
    return _report_gate(gate)


def _capture_behavior(args: argparse.Namespace) -> int:
    """Retrieve Sleeper add/drop behaviour and retain it. **Network I/O.**"""
    from ffdraft.behavior import capture_behavior, write_behavior_capture
    from ffdraft.contracts.enums import BehaviorType
    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.sources.sleeper import TRENDING_LIMIT, TRENDING_LOOKBACK_HOURS

    season = args.season or PRODUCTION_SEASON
    store = _market_store(args.store)
    gate = QualityGate()
    capture = capture_behavior(
        season=season,
        as_of=parse_utc(args.as_of) if args.as_of else None,
        lookback_hours=args.lookback_hours or TRENDING_LOOKBACK_HOURS,
        limit=args.limit or TRENDING_LIMIT,
        git_sha=args.git_sha,
        gate=gate,
    )
    print(f"capture        : {capture.snapshot_key}")
    print(f"window         : {capture.lookback_hours}h requested, limit {capture.request_limit}")
    for behavior, label in ((BehaviorType.ADD, "adds"), (BehaviorType.DROP, "drops")):
        feed = capture.feed(behavior)
        floor = capture.floor(behavior)
        shown = "-" if floor is None else str(floor)
        error = f" ({feed.error})" if feed.error else ""
        print(f"{label:<15}: {feed.status}, {feed.rows} row(s), floor {shown}{error}")
    if not capture.is_usable:
        print("no feed was retrieved; refusing to retain", file=sys.stderr)
        return 1
    if not capture.is_complete:
        # ADR-114: the retrieved side is still an observation. It is retained with the other
        # side marked unavailable, and no net count is computed from this snapshot.
        print("partial capture: one feed failed; retaining the other side only", file=sys.stderr)
    if not args.no_write:
        for path in write_behavior_capture(capture, store=store):
            print(f"wrote {path}")
    return _report_gate(gate)


def _capture_espn_ownership(args: argparse.Namespace) -> int:
    """Retrieve ESPN roster/start percentages and retain them. **Network I/O** (ADR-112).

    At most one retained capture per America/New_York day: a valid capture already retained
    for today is reused and ESPN is not called, so a re-run, the Tuesday second slot or a
    redeploy costs no request. A capture that fails its own validation is never written, so
    the newest good snapshot stays the newest.
    """
    import resource
    import time

    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.ownership import (
        capture_espn_ownership,
        capture_problems,
        same_day_capture,
        write_ownership_capture,
    )
    from ffdraft.timeutil import utc_now

    season = args.season or PRODUCTION_SEASON
    store = _market_store(args.store)
    now = parse_utc(args.as_of) if args.as_of else utc_now()
    if not args.force:
        existing = same_day_capture(store, season=season, now=now)
        if existing is not None:
            print(f"reused         : {existing.snapshot_key} (retained today; ESPN not called)")
            print(f"rows           : {len(existing.rows)} core player(s)")
            return 0
    gate = QualityGate()
    started = time.monotonic()
    try:
        capture = capture_espn_ownership(
            season=season,
            as_of=now,
            git_sha=args.git_sha,
            gate=gate,
        )
    except Exception as exc:  # noqa: BLE001 - reported, and the store is untouched
        print(f"ESPN ownership capture failed; nothing retained: {exc}", file=sys.stderr)
        return 1
    elapsed = time.monotonic() - started
    request = capture.request
    coverage = capture.coverage()
    print(f"capture        : {capture.snapshot_key}")
    print("requests       : 2 (ownership universe, season context)")
    print(
        f"ownership      : {request.get('rows_returned')} row(s), ESPN count "
        f"{request.get('universe_count_header')}, {request.get('wire_bytes')} B wire, "
        f"{request.get('decoded_bytes')} B decoded, {request.get('duration_ms')} ms, "
        f"{request.get('attempts')} attempt(s)",
    )
    print(
        f"core rows      : {coverage['core_rows']} "
        f"(rostered {coverage['rows_with_percent_rostered']}, "
        f"started {coverage['rows_with_percent_started']})",
    )
    print(f"ESPN period    : {capture.espn_current_period} (reported current at retrieval)")
    print(f"elapsed        : {elapsed:.2f} s")
    print(f"peak RSS       : {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f} MB")
    problems = capture_problems(capture)
    if problems:
        for problem in problems:
            print(f"  [critical] {problem}", file=sys.stderr)
        print("refusing to retain an invalid ownership capture", file=sys.stderr)
        return 1
    if not args.no_write:
        result = write_ownership_capture(capture, store=store)
        for path in result.written:
            print(f"wrote {path}")
    return _report_gate(gate)


def _validate_market_history(args: argparse.Namespace) -> int:
    """Re-hash every retained capture and check the store's append-only invariants.

    Every prefix is checked, not just the one a ``--source`` happens to name. A
    validator that reports "pass" for a prefix it never opened is worse than no validator.
    """
    from ffdraft.behavior.capture import verify_behavior_store
    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.ownership import verify_ownership_store
    from ffdraft.sources.market import MFL_SOURCE_ID
    from ffdraft.status.capture import verify_status_store
    from ffdraft.weekly.capture import verify_gameday_store

    store = _market_store(args.store)
    season = args.season or PRODUCTION_SEASON
    market = verify_store(store, source_id=args.source or MFL_SOURCE_ID, season=season)
    captures, status_files, status_problems = verify_status_store(store, season=season)
    behaviors, behavior_files, behavior_problems = verify_behavior_store(store, season=season)
    # ADR-099: forecasts, the injury report and the private weekly shadow record.
    gameday, gameday_files, gameday_problems = verify_gameday_store(store, season=season)
    # ADR-112: ESPN roster/start percentages.
    ownerships, ownership_files, ownership_problems = verify_ownership_store(store, season=season)

    print(f"store          : {store.root}")
    print(f"market         : {market.snapshots} snapshot(s), {market.files_checked} file(s)")
    print(f"status         : {captures} capture(s), {status_files} file(s)")
    print(f"behaviour      : {behaviors} capture(s), {behavior_files} file(s)")
    print(f"game day       : {gameday} capture(s), {gameday_files} file(s)")
    print(f"ownership      : {ownerships} capture(s), {ownership_files} file(s)")
    problems = (
        *market.problems,
        *status_problems,
        *behavior_problems,
        *gameday_problems,
        *ownership_problems,
    )
    for problem in problems:
        print(f"  [critical] {problem}")
    ok = (
        market.ok
        and not status_problems
        and not behavior_problems
        and not gameday_problems
        and not ownership_problems
    )
    if not (market.snapshots or captures or behaviors):
        print("  [warning] the store holds nothing for this source and season")
    print(f"retained history: {'pass' if ok else 'fail'}")
    return 0 if ok else 1


def _reference_board(artifacts: Path, league_preset_id: str) -> Any:
    from ffdraft.market.measure import board_from_tier_records

    payload = json.loads((artifacts / "tiers.json").read_text(encoding="utf-8"))
    return board_from_tier_records(payload["records"], league_preset_id=league_preset_id)


def _board_market_cutoff(artifacts: Path) -> datetime | None:
    """The board's market cutoff from its `build_metadata.json`, if it records one."""
    from ffdraft.market.cutoff import market_cutoff

    path = artifacts / "build_metadata.json"
    if not path.is_file():
        return None
    return market_cutoff(json.loads(path.read_text(encoding="utf-8")))


def _launch_presets(app: Any) -> list[tuple[str, int]]:
    """Every (scoring preset, league size) the launch build publishes."""
    return sorted(
        {
            (str(scoring), preset.teams)
            for preset in app.league.presets.values()
            for scoring in ("STD", "HALF", "PPR")
        },
    )


def _measure_market_cohorts(args: argparse.Namespace) -> int:
    """Measure, judge and select cohorts from a retained snapshot. Offline."""
    from ffdraft.market.measure import measure_cohorts, report_markdown
    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.sources.market import MFL_SOURCE_ID
    from ffdraft.timeutil import utc_now

    app = load_app_config()
    season = args.season or PRODUCTION_SEASON
    store = _market_store(args.store)
    artifacts = args.board or (repo_root() / DEFAULT_ARTIFACT_DIR)
    # The selection is made on the snapshot the arbitrage build will price with, which after
    # the draft anchor is the one at the board's cutoff, not the newest (ADR-094).
    cutoff = _board_market_cutoff(artifacts)
    key = args.snapshot or store.latest_key(MFL_SOURCE_ID, season, at_or_before=cutoff)
    if key is None:
        bound = "" if cutoff is None else f" at or before {cutoff.isoformat()}"
        print(f"no retained snapshot for {MFL_SOURCE_ID}/{season}{bound} under {store.root}")
        return 1
    snapshot = store.read(MFL_SOURCE_ID, season, key)
    board = _reference_board(artifacts, app.league.default_preset.preset_id)

    report = measure_cohorts(
        snapshot,
        board=board,
        presets=_launch_presets(app),
        generated_at=utc_now(),
        git_sha=args.git_sha,
    )
    out_dir = args.out or (repo_root() / DEFAULT_COHORT_DIR / key[:10])
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "cohorts.json").write_text(
        json.dumps(report.to_dict(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "cohorts.md").write_text(report_markdown(report), encoding="utf-8")
    print(f"snapshot       : {key}")
    print(f"board          : {board.league_preset_id}, {', '.join(board.scoring_presets)}")
    for cohort_id in sorted(report.measurements):
        measurement = report.measurements[cohort_id]
        verdict = report.verdicts[cohort_id]
        print(
            f"  {cohort_id:>18}  priced={measurement.priced_players:>4}  "
            f"drafts={measurement.total_drafts}  top100={measurement.top100_board_coverage:.3f}  "
            f"{'SUFFICIENT' if verdict.sufficient else 'insufficient'}",
        )
    for _, assignment in sorted(report.assignments.items()):
        print(
            f"  {assignment.scoring_preset}/{assignment.league_size}: "
            f"{assignment.cohort.cohort_id} "
            f"({'exact' if assignment.exact else 'approximate'}) — {assignment.reason}",
        )
    print(f"wrote {out_dir / 'cohorts.json'}")
    print(f"wrote {out_dir / 'cohorts.md'}")
    return 0


def _newest_selection(root: Path) -> Path | None:
    candidates = sorted(root.glob("*/cohorts.json"))
    return candidates[-1] if candidates else None


def _build_arbitrage(args: argparse.Namespace) -> int:
    """Build the deterministic A0 arbitrage board. Offline."""
    from ffdraft.modeling.frozen import PRODUCTION_SEASON
    from ffdraft.pipeline.market import ArbitrageBuildRequest, run_arbitrage_build

    season = args.season or PRODUCTION_SEASON
    artifacts = args.artifacts or (repo_root() / DEFAULT_ARTIFACT_DIR)
    selection = args.selection or _newest_selection(repo_root() / DEFAULT_COHORT_DIR)
    if selection is None:
        print(
            "no cohort selection found; run `ffdraft measure-market-cohorts` first "
            "(ADR-039 requires the rule to decide before a board is published)",
        )
        return 1
    result = run_arbitrage_build(
        ArbitrageBuildRequest(
            season=season,
            store=_market_store(args.store),
            snapshot_key=args.snapshot,
            artifacts_dir=artifacts,
            selection_path=selection,
            as_of=parse_utc(args.as_of) if args.as_of else None,
            git_sha=args.git_sha,
            write=not args.no_write,
            full_board_path=args.full_board,
        ),
    )
    print(f"build id       : {result.build_id}")
    print(f"snapshot       : {result.snapshot_key}")
    print(f"arbitrage mode : {result.arbitrage_mode} ({result.method_version})")
    print(f"records        : {len(result.records)}")
    print(f"confidence     : {result.confidence_counts}")
    print(f"trend          : {'available' if result.trend_available else 'null (no history)'}")
    for path in result.written:
        print(f"wrote {path}")
    return _report_gate(result.gate)


def _arbitrage_card(args: argparse.Namespace) -> int:
    """Generate the arbitrage method card from committed evidence."""
    from ffdraft.arbitrage.card import write_arbitrage_card

    artifacts = args.artifacts or (repo_root() / DEFAULT_ARTIFACT_DIR)
    selection = args.selection or _newest_selection(repo_root() / DEFAULT_COHORT_DIR)
    out_dir = args.out or (repo_root() / DEFAULT_CARD_DIR)
    written = write_arbitrage_card(
        artifacts_dir=artifacts,
        selection_path=selection,
        out_dir=out_dir,
        git_sha=args.git_sha or "unknown",
    )
    for path in written:
        print(f"wrote {path}")
    return 0


def _feature_dictionary(args: argparse.Namespace) -> int:
    if args.ros:
        from ffdraft.ros.dictionary import (
            ROS_FEATURE_SCHEMA_VERSION,
            ros_dictionary_markdown,
            ros_feature_schema_hash,
            ros_in_season_features,
        )

        if args.format == "json":
            print(
                json.dumps(
                    [spec.to_record() for spec in ros_in_season_features()],
                    indent=2,
                    sort_keys=True,
                ),
            )
            return 0
        print(
            "# Rest-of-season feature dictionary "
            f"({ROS_FEATURE_SCHEMA_VERSION}, {ros_feature_schema_hash()})",
        )
        print()
        print(ros_dictionary_markdown())
        return 0
    if args.format == "json":
        print(json.dumps(to_records(), indent=2, sort_keys=True))
    else:
        print(f"# Feature dictionary ({FEATURE_SCHEMA_VERSION}, {feature_schema_hash()})")
        print()
        print(dictionary_markdown())
    return 0


def _report_gate(gate: QualityGate) -> int:
    failures = [check for check in gate.checks if check.status is CheckStatus.FAIL]
    for check in failures:
        print(f"  [{check.severity}] {check.check_id} ({check.stage}): {_describe(check)}")
    print(
        f"quality gate: {gate.summary()['status']} "
        f"({len(gate.critical_failures)} critical, {len(gate.warnings)} warning)",
    )
    return 0 if gate.passed else 1


def _describe(check: QualityCheck) -> str:
    detail = check.message
    if check.observed:
        detail = f"{detail} — observed: {check.observed}"
    if check.expected:
        detail = f"{detail}; expected: {check.expected}"
    return detail


if __name__ == "__main__":  # pragma: no cover - exercised through the console script
    raise SystemExit(main())
