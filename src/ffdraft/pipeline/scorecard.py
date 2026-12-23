"""Build ``scorecard.json``: how often each served model's ranking turned out right (ADR-118).

Runs after both boards, reads them and writes one artifact of its own:

* **draft** — the published draft board and its frozen average draft position, straight from
  ``arbitrage.json``;
* **ros** — every past week's board, rebuilt from the committed model with only the weeks that
  were finished at the time. The weekly boards themselves were never retained; the model is
  frozen and its snapshot is a function of the cutoff, so the rebuild is the board. The newest
  one is checked against the published board before any older one is trusted;
* **start_sit** — the projections the retained store saved before each kickoff. A week nobody
  saved is not graded, and nothing is rebuilt afterwards: a projection reads that day's
  forecast, injury report and betting line, which cannot be recovered exactly.

It is not part of ``build-ros`` because the season's final grades arrive after week 17, when
there is no rest-of-season board left to build (ADR-079). A failure costs this artifact only.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from ffdraft.config import AppConfig, load_app_config
from ffdraft.contracts import QualityCheck
from ffdraft.contracts.enums import Severity, normalize_team_code
from ffdraft.identity.ids import IdNamespace, make_player_id
from ffdraft.quality import QualityGate
from ffdraft.scorecard.exams import (
    contiguous_weeks,
    draft_exams,
    ros_exams,
    saved_projections,
    start_sit_exams,
)
from ffdraft.scorecard.grade import GradeResult, grade_exams
from ffdraft.scorecard.rules import DRAFT_LEAGUE_PRESET, POOL_DEPTH, POSITIONS
from ffdraft.timeutil import utc_now

__all__ = ["MIN_BOARD_AGREEMENT", "ScorecardBuildResult", "board_agreement", "run_scorecard_build"]

_STAGE = "scorecard"

#: The rebuilt newest board must order at least this share of its graded pairs the way the
#: published one does. They differ slightly by construction: the published rank is simulated
#: value over replacement, the rebuilt one the median points it is computed from (99.1% on the
#: 2026 week-15 board).
MIN_BOARD_AGREEMENT = 0.95


@dataclass
class ScorecardBuildResult:
    season: int
    through_week: int
    build_id: str
    grades: GradeResult = field(default_factory=GradeResult)
    gate: QualityGate = field(default_factory=QualityGate)
    written: list[Path] = field(default_factory=list)


@dataclass
class _Season:
    """What the season has produced so far, from one load of the nflverse sources."""

    loaded: Any
    points: pl.DataFrame
    weeks: list[int]


def run_scorecard_build(
    *,
    season: int,
    out_dir: Path,
    store: Path | None = None,
    ros_model_dir: Path | None = None,
    as_of: datetime | None = None,
    app: AppConfig | None = None,
    write: bool = True,
) -> ScorecardBuildResult:
    """Grade the season so far and publish it, or publish nothing and say why.

    ``out_dir`` is the published data directory: the draft board is read from it and
    ``scorecard.json`` is written to it. A withheld build removes an earlier ``scorecard.json``,
    so a stale one is never packaged beside today's boards.
    """
    from ffdraft.artifacts.schemas import record_schema_version
    from ffdraft.artifacts.serialize import write_artifact
    from ffdraft.artifacts.spec import spec_for

    stamped = (as_of or utc_now()).astimezone(UTC)
    settings = app or load_app_config()
    result = ScorecardBuildResult(season=season, through_week=0, build_id="")
    try:
        held = _load_season(season, settings, stamped, result.gate)
        if held.weeks:
            result.through_week = held.weeks[-1]
            result.build_id = (
                f"{season}w{held.weeks[-1]:02d}-scorecard-{stamped.strftime('%Y%m%dT%H%M%SZ')}"
            )
            exams, versions = _exams(
                held,
                season=season,
                settings=settings,
                out_dir=out_dir,
                store=store,
                ros_model_dir=ros_model_dir,
                as_of=stamped,
                gate=result.gate,
            )
            result.grades = grade_exams(
                exams,
                season=season,
                through_week=held.weeks[-1],
                model_versions=versions,
                build_id=result.build_id,
                schema_version=record_schema_version("scorecard_record"),
            )
        else:
            _warn(
                result.gate,
                "scorecard.no_finished_week",
                "no week of the season has finished, so there is nothing to grade yet",
                "0 finished weeks",
            )
    except Exception as exc:  # noqa: BLE001 - an enrichment; its failure must not cost a board
        _warn(
            result.gate,
            "scorecard.failed",
            "the scorecard could not be built, so scorecard.json is withheld; every board, "
            "value and rank is unaffected",
            f"{type(exc).__name__}: {exc}",
        )
        result.grades = GradeResult()

    if not write:
        return result
    target = out_dir / spec_for("scorecard").json_filename
    if result.grades.records and result.gate.passed:
        paths, checks = write_artifact(
            "scorecard",
            result.grades.records,
            out_dir=out_dir,
            build_id=result.build_id,
            generated_at=stamped,
        )
        result.gate.extend(checks)
        result.written = list(paths)
    else:
        target.unlink(missing_ok=True)
    return result


def _warn(gate: QualityGate, check_id: str, message: str, observed: str) -> None:
    gate.add(
        QualityCheck.fail(
            check_id,
            stage=_STAGE,
            message=message,
            observed=observed,
            expected="a graded season to date",
            severity=Severity.WARNING,
        ),
    )


# ------------------------------------------------------------------------------- what happened


def _load_season(
    season: int,
    settings: AppConfig,
    as_of: datetime,
    gate: QualityGate,
) -> _Season:
    """Every appearance's points, and the weeks that are over with their results in."""
    from ffdraft.features.sources import load_historical_sources
    from ffdraft.ros.dataset import bridged_snap_counts
    from ffdraft.scoring.horizon import fantasy_horizon
    from ffdraft.season.state import scheduled_kickoff_utc
    from ffdraft.weekly.context import scored_position_rows
    from ffdraft.weekly.dataset import appearances
    from ffdraft.weekly.prospective import complete_weeks

    loaded = load_historical_sources(
        target_seasons=[season],
        as_of=as_of,
        include_target_statistics=True,
    )
    gate.extend(loaded.checks)
    sources = loaded.sources
    snaps = bridged_snap_counts(sources)
    horizon = fantasy_horizon(season)
    games: list[tuple[int, datetime | None, str, str]] = []
    for game in sources.schedule.filter(
        (pl.col("season") == season) & (pl.col("game_type") == "REG"),
    ).iter_rows(named=True):
        home = normalize_team_code(game.get("home_team"))
        away = normalize_team_code(game.get("away_team"))
        if home is not None and away is not None:
            kickoff = scheduled_kickoff_utc(game.get("gameday"), game.get("gametime"))
            games.append((int(game["week"]), kickoff, home, away))
    complete, _ = complete_weeks(
        games,
        stats_teams=_teams_by_week(sources.weekly_stats, season),
        snap_teams=_teams_by_week(snaps, season),
        horizon_weeks=list(horizon.weeks),
        now=as_of,
    )
    weeks = contiguous_weeks(complete, first_week=horizon.first_week, last_week=horizon.last_week)
    scored = scored_position_rows(sources.weekly_stats, settings.league.scoring, [season])
    points = (
        appearances(scored, snaps, [season])
        .filter(pl.col("gsis_id").is_not_null())
        .select(
            pl.col("gsis_id")
            .map_elements(
                lambda gsis: make_player_id(IdNamespace.GSIS, gsis), return_dtype=pl.String
            )
            .alias("player_id"),
            pl.col("week").cast(pl.Int64),
            "scoring_preset",
            pl.col("target_points").cast(pl.Float64).alias("points"),
        )
        .group_by("player_id", "week", "scoring_preset")
        .agg(pl.col("points").sum())
    )
    return _Season(loaded=loaded, points=points, weeks=weeks)


def _teams_by_week(frame: pl.DataFrame, season: int) -> dict[int, set[str]]:
    teams: dict[int, set[str]] = {}
    if frame.is_empty():
        return teams
    for week, team in (
        frame.filter(pl.col("season") == season).select("week", "team").unique().iter_rows()
    ):
        code = normalize_team_code(team)
        if code is not None and week is not None:
            teams.setdefault(int(week), set()).add(code)
    return teams


# --------------------------------------------------------------------------- what the models said


def _exams(
    held: _Season,
    *,
    season: int,
    settings: AppConfig,
    out_dir: Path,
    store: Path | None,
    ros_model_dir: Path | None,
    as_of: datetime,
    gate: QualityGate,
) -> tuple[pl.DataFrame, dict[str, str]]:
    from ffdraft.weekly.frozen import WEEKLY_MODEL_VERSION

    versions = {"start_sit": WEEKLY_MODEL_VERSION}
    frames = []

    arbitrage = _published(out_dir, "arbitrage")
    metadata = json.loads((out_dir / "build_metadata.json").read_text(encoding="utf-8"))
    versions["draft"] = str(metadata["intrinsic_model_version"])
    if int(metadata["season"]) != season:
        raise ValueError(f"the published draft board is for {metadata['season']}, not {season}")
    frames.append(draft_exams(arbitrage, points=held.points, weeks=held.weeks))

    if ros_model_dir is not None:
        boards, versions["ros"] = _rebuild_ros_boards(
            held,
            season=season,
            settings=settings,
            model_dir=ros_model_dir,
            as_of=as_of,
        )
        if _boards_agree(boards, _published(out_dir, "ros_tiers"), held, gate):
            frames.append(ros_exams(boards, points=held.points, weeks=held.weeks))

    if store is not None:
        rows = _saved_rows(store, season)
        frames.append(
            start_sit_exams(saved_projections(rows), points=held.points, weeks=held.weeks),
        )
    return pl.concat(frames), versions


def _published(out_dir: Path, artifact: str) -> list[dict[str, Any]]:
    from ffdraft.artifacts.spec import spec_for

    path = out_dir / spec_for(artifact).json_filename
    if not path.is_file():
        return []
    return list(json.loads(path.read_text(encoding="utf-8"))["records"])


def _rebuild_ros_boards(
    held: _Season,
    *,
    season: int,
    settings: AppConfig,
    model_dir: Path,
    as_of: datetime,
) -> tuple[dict[int, pl.DataFrame], str]:
    """Every finished week's board, as ``build-ros`` made it: same model, same snapshot."""
    from ffdraft.anchors import build_season_anchors
    from ffdraft.features.build import build_feature_table
    from ffdraft.pipeline.current import current_cutoff
    from ffdraft.ros.cutoff import RosCutoff
    from ffdraft.ros.dictionary import ros_feature_selection
    from ffdraft.ros.production import RosProductionModel
    from ffdraft.ros.snapshot import build_current_ros_snapshot, strip_target_season_statistics
    from ffdraft.scoring.horizon import fantasy_horizon

    model = RosProductionModel.load(model_dir)
    selection = ros_feature_selection()
    model.assert_compatible(
        feature_set_hash=selection.fingerprint(),
        feature_schema_hash=selection.schema_hash,
    )
    model.assert_serving_season(season)
    sources = held.loaded.sources
    anchor = build_season_anchors(sources.schedule, [season])[season]
    built = build_feature_table(
        strip_target_season_statistics(sources, season),
        config=settings,
        seasons=[season],
        anchors={season: current_cutoff(anchor, as_of)},
    )
    boards: dict[int, pl.DataFrame] = {}
    for week in held.weeks:
        if week >= fantasy_horizon(season).last_week:
            continue
        snapshot = build_current_ros_snapshot(
            sources,
            built.features,
            config=settings,
            cutoff=RosCutoff(season=season, through_week=week),
            positions=POSITIONS,
            scoring_presets=sorted(str(preset) for preset in settings.league.scoring),
        )
        if not snapshot.is_empty:
            boards[week] = model.predict(snapshot.frame).select(
                "player_id",
                "scoring_preset",
                "position",
                pl.col("q50").cast(pl.Float64).alias("projected"),
            )
    return boards, model.spec.model_version


def board_agreement(
    rebuilt: pl.DataFrame,
    published: Sequence[Mapping[str, Any]],
    points: pl.DataFrame,
) -> float | None:
    """The share of graded pairs the rebuilt and the published board put in the same order."""
    rows = [
        {
            "player_id": str(record["player_id"]),
            "scoring_preset": str(record["scoring_preset"]),
            "rank": int(record["ros_position_rank"]),
        }
        for record in published
        if record.get("league_preset_id") == DRAFT_LEAGUE_PRESET
    ]
    if not rows:
        return None
    joined = rebuilt.join(pl.DataFrame(rows), on=["player_id", "scoring_preset"]).join(
        points,
        on=["player_id", "scoring_preset"],
        how="left",
    )
    same = pairs = 0
    for (_, position), block in joined.group_by("scoring_preset", "position"):
        pool = block.with_columns(pl.col("points").fill_null(0.0)).sort(
            "points",
            "player_id",
            descending=[True, False],
        )
        pool = pool.head(POOL_DEPTH[str(position)])
        projected = pool.get_column("projected").to_numpy()
        rank = pool.get_column("rank").to_numpy()
        one, two = np.triu_indices(pool.height, 1)
        same += int(
            (np.sign(projected[one] - projected[two]) == np.sign(rank[two] - rank[one])).sum()
        )
        pairs += one.size
    return same / pairs if pairs else None


def _boards_agree(
    boards: Mapping[int, pl.DataFrame],
    published: Sequence[Mapping[str, Any]],
    held: _Season,
    gate: QualityGate,
) -> bool:
    """Whether the rebuilt boards may be graded as the ones readers saw."""
    week = int(published[0]["through_week"]) if published else None
    if week is None or week not in boards:
        # Nothing published to compare with: after the last scored week, or a stats release
        # the two builds read either side of. The rebuild rule is the same as last time.
        return True
    agreement = board_agreement(
        boards[week],
        published,
        held.points.filter(pl.col("week") <= week)
        .group_by("player_id", "scoring_preset")
        .agg(pl.col("points").sum()),
    )
    if agreement is None:
        return True
    if agreement < MIN_BOARD_AGREEMENT:
        _warn(
            gate,
            "scorecard.rebuilt_board_differs",
            "the rebuilt rest-of-season board is not the published one, so the rest-of-season "
            "model is not graded in this build",
            f"week {week}: {agreement:.1%} of pairs in the same order",
        )
        return False
    gate.add(
        QualityCheck.ok(
            "scorecard.rebuilt_board_matches",
            stage=_STAGE,
            message="the rebuilt rest-of-season board is the published one",
            observed=f"week {week}: {agreement:.1%} of pairs in the same order",
        ),
    )
    return True


def _saved_rows(store: Path, season: int) -> list[Mapping[str, Any]]:
    from ffdraft.retention import SnapshotStore
    from ffdraft.weekly.capture import GAMEDAY_PREFIX, SHADOW_SOURCE_ID, read_gameday_capture

    rows: list[Mapping[str, Any]] = []
    snapshots = SnapshotStore(root=store, prefix="")
    for key in SnapshotStore(root=store, prefix=GAMEDAY_PREFIX).keys(SHADOW_SOURCE_ID, season):
        capture = read_gameday_capture(
            snapshots,
            source_id=SHADOW_SOURCE_ID,
            season=season,
            key=key,
        )
        if capture is not None:
            rows.extend(capture.rows)
    return rows
