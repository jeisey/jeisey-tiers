"""Draft model v2: nothing the draft could not have known, proved by perturbation."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import polars as pl
import pytest

from ffdraft.anchors import build_season_anchors
from ffdraft.draft_v2.anchor_teams import (
    AnchorTimingError,
    anchor_team_frame,
    load_snapshot_registry,
)
from ffdraft.draft_v2.dataset import V2Inputs, assemble_features, attach_outcomes
from ffdraft.draft_v2.features import v2_feature_names
from ffdraft.features.build import HistoricalSources
from ffdraft.features.sources import FIXTURE_TARGET_SEASONS
from ffdraft.leakage import redact_target_season_statistics
from ffdraft.quality.forbidden import audit_intrinsic_feature_names

SEASON = max(FIXTURE_TARGET_SEASONS)


@pytest.fixture(scope="module")
def sources(historical_sources) -> HistoricalSources:
    return historical_sources.sources


def _snapshot(sources: HistoricalSources, team: str = "KC") -> pl.DataFrame:
    """Every fixture player on one team, in the shape the pinned files are read into."""
    return (
        sources.player_master.filter(pl.col("position").is_in(["QB", "RB", "WR", "TE"]))
        .select("gsis_id", "position")
        .drop_nulls()
        .unique("gsis_id", maintain_order=True)
        .with_row_index("mfl_id")
        .select(
            pl.col("mfl_id").cast(pl.String),
            "gsis_id",
            pl.lit(team).alias("team"),
            "position",
            *[
                pl.lit(None, dtype=pl.String).alias(name)
                for name in ("draft_year", "draft_round", "draft_pick")
            ],
        )
    )


def _build(sources: HistoricalSources, app_config, raw: dict[int, pl.DataFrame]) -> pl.DataFrame:
    return assemble_features(sources, raw, config=app_config, seasons=[SEASON])


def test_deleting_the_target_seasons_statistics_changes_no_v2_feature(sources, app_config) -> None:
    raw = {SEASON: _snapshot(sources)}
    full = _build(sources, app_config, raw)
    redacted = _build(redact_target_season_statistics(sources, SEASON), app_config, raw)
    names = list(v2_feature_names())
    assert full.select("player_id", *names).equals(redacted.select("player_id", *names))


def test_the_proof_can_fail(sources, app_config) -> None:
    """Deleting the season *before* does change the features, so the test above sees them."""
    raw = {SEASON: _snapshot(sources)}
    full = _build(sources, app_config, raw)
    without = _build(redact_target_season_statistics(sources, SEASON - 1), app_config, raw)
    names = ["shrunk_ppg", "shrunk_xfp", "anchor_room_share"]
    assert not full.select(names).equals(without.select(names))


def test_a_target_season_roster_is_never_read(sources, app_config) -> None:
    raw = {SEASON: _snapshot(sources)}
    status = [name for name in v2_feature_names() if name.startswith("prev_status_")]
    rosters = {
        season: (frame.with_columns(pl.lit("RET").alias("status")) if season == SEASON else frame)
        for season, frame in sources.rosters.items()
    }
    full = _build(sources, app_config, raw)
    changed = _build(replace(sources, rosters=rosters), app_config, raw)
    assert full.select(status).equals(changed.select(status))


def test_no_v2_input_is_a_market_proxy() -> None:
    assert not [
        check for check in audit_intrinsic_feature_names(v2_feature_names()) if check.blocking
    ]


def test_every_pinned_snapshot_precedes_the_draft_anchor(sources) -> None:
    anchors = build_season_anchors(sources.schedule, FIXTURE_TARGET_SEASONS)
    registry = load_snapshot_registry()
    for season, anchor in anchors.items():
        registry[season].assert_before(anchor)
        late = replace(
            registry[season],
            committed_at_utc=anchor.anchor_at_utc + timedelta(seconds=1),
        )
        with pytest.raises(AnchorTimingError, match="after the anchor"):
            late.assert_before(anchor)


NO_PICKS = pl.DataFrame(
    schema={
        "draft_year": pl.Int32,
        "draft_round": pl.Int32,
        "draft_overall": pl.Int32,
        "gsis_id": pl.String,
    },
)


def _row(mfl: str, gsis: str | None, team: str = "KC", **draft: str) -> dict[str, str | None]:
    return {
        "mfl_id": mfl,
        "gsis_id": gsis,
        "team": team,
        "position": "WR",
        "draft_year": draft.get("year"),
        "draft_round": draft.get("round"),
        "draft_pick": draft.get("pick"),
    }


def _raw(*rows: dict[str, str | None]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=dict.fromkeys(rows[0], pl.String))


def test_an_id_learned_later_does_not_place_a_player_on_a_team() -> None:
    """A later id would tell training who was still in the league a year on."""
    raw = {2022: _raw(_row("1", None)), 2023: _raw(_row("1", "00-0000001"))}
    early = anchor_team_frame(2022, raw, NO_PICKS)
    assert early is not None
    assert early.is_empty()


def test_an_id_learned_earlier_does() -> None:
    raw = {2022: _raw(_row("1", "00-0000001")), 2023: _raw(_row("1", None, team="NEP"))}
    frame = anchor_team_frame(2023, raw, NO_PICKS)
    assert frame is not None
    assert frame.rows() == [("00-0000001", "NE", "WR")]


@pytest.mark.parametrize("pick", ["2", "66"])
def test_a_rookie_is_identified_by_either_spelling_of_the_draft_slot(pick: str) -> None:
    picks = pl.DataFrame(
        {
            "draft_year": [2024, 2024],
            "draft_round": [3, 3],
            "draft_overall": [65, 66],
            "gsis_id": ["00-0000008", "00-0000009"],
        },
    )
    # The file's own id is a placeholder, as nflverse issues before a player is registered.
    raw = {2024: _raw(_row("7", "WAS569019", year="2024", round="3", pick=pick))}
    frame = anchor_team_frame(2024, raw, picks)
    assert frame is not None
    assert frame["gsis_id"].to_list() == ["00-0000009"]


def test_an_id_two_rows_claim_is_dropped() -> None:
    raw = {2024: _raw(_row("1", "00-0000001"), _row("2", "00-0000001", team="NEP"))}
    frame = anchor_team_frame(2024, raw, NO_PICKS)
    assert frame is not None
    assert frame.is_empty()


def test_an_unfinished_season_has_no_label(sources, app_config) -> None:
    frame = _build(sources, app_config, {SEASON: _snapshot(sources)})
    inputs = V2Inputs(frame=frame, sources=sources, config=app_config, unfinished_season=SEASON)
    with pytest.raises(ValueError, match="not finished"):
        attach_outcomes(inputs, [SEASON])
