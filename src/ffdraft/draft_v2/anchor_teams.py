"""Which NFL team a player was on at the draft anchor, from timestamped evidence.

ADR-018 and ADR-022 refuse week-1 rosters and depth charts because nothing shows they were
settled by the anchor. This module meets that objection instead of arguing with it: every
snapshot is one Git commit of the dynastyprocess player-id file, the commit time is recorded
in ``config/anchor-team-snapshots.yaml``, and :meth:`AnchorTeamSnapshot.assert_before` raises
if it falls after the season's anchor.
"""

from __future__ import annotations

import hashlib
import io
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import polars as pl
import yaml

from ffdraft.anchors import SeasonAnchor
from ffdraft.paths import repo_root
from ffdraft.sources.nflverse_http import NFLVERSE_RETRY

__all__ = [
    "FREE_AGENT",
    "AnchorTeamSnapshot",
    "AnchorTimingError",
    "SnapshotIntegrityError",
    "anchor_team_frame",
    "fetch_snapshot",
    "load_snapshot_registry",
    "normalize_team",
]

FREE_AGENT = "FA"
_POSITIONS = ("QB", "RB", "WR", "TE")
_COLUMNS = ("mfl_id", "gsis_id", "team", "position", "draft_year", "draft_round", "draft_pick")
_GSIS_ID = r"^00-\d{7}$"

#: Every spelling these sources use for a franchise, mapped to one code. Relocated franchises
#: share a code on purpose: a player who stayed when the Raiders moved did not change teams.
_TEAM_CODES: Mapping[str, str] = {
    "GBP": "GB",
    "JAC": "JAX",
    "KCC": "KC",
    "LAR": "LA",
    "RAM": "LA",
    "STL": "LA",
    "SL": "LA",
    "LVR": "LV",
    "OAK": "LV",
    "NEP": "NE",
    "NOS": "NO",
    "SFO": "SF",
    "TBB": "TB",
    "SDC": "LAC",
    "SD": "LAC",
    "ARZ": "ARI",
    "BLT": "BAL",
    "CLV": "CLE",
    "HST": "HOU",
    "FA*": FREE_AGENT,
}


class AnchorTimingError(ValueError):
    """A snapshot was made after the anchor it claims to describe."""


class SnapshotIntegrityError(ValueError):
    """A downloaded snapshot is not the file that was pinned."""


def normalize_team(column: str) -> pl.Expr:
    return pl.col(column).replace(dict(_TEAM_CODES))


@dataclass(frozen=True, slots=True)
class AnchorTeamSnapshot:
    """One pinned commit of the player-id file."""

    season: int
    commit: str
    committed_at_utc: datetime
    sha256: str
    url: str

    def assert_before(self, anchor: SeasonAnchor) -> None:
        if anchor.season != self.season:
            raise AnchorTimingError(
                f"snapshot for {self.season} compared with the {anchor.season} anchor",
            )
        if self.committed_at_utc > anchor.anchor_at_utc:
            raise AnchorTimingError(
                f"the {self.season} team snapshot was committed at "
                f"{self.committed_at_utc.isoformat()}, after the anchor "
                f"{anchor.anchor_at_utc.isoformat()}",
            )


def load_snapshot_registry(path: Path | None = None) -> dict[int, AnchorTeamSnapshot]:
    source = path or repo_root() / "config" / "anchor-team-snapshots.yaml"
    payload = yaml.safe_load(source.read_text(encoding="utf-8"))
    template = str(payload["url_template"])
    snapshots: dict[int, AnchorTeamSnapshot] = {}
    for item in payload["snapshots"]:
        season = int(item["season"])
        if season in snapshots:
            raise ValueError(f"two anchor-team snapshots are registered for {season}")
        stamp = datetime.fromisoformat(str(item["committed_at_utc"]))
        if stamp.tzinfo is None:
            raise ValueError(f"the {season} snapshot timestamp carries no time zone")
        snapshots[season] = AnchorTeamSnapshot(
            season=season,
            commit=str(item["commit"]),
            committed_at_utc=stamp,
            sha256=str(item["sha256"]),
            url=template.format(commit=item["commit"]),
        )
    return snapshots


def fetch_snapshot(snapshot: AnchorTeamSnapshot, cache_dir: Path) -> pl.DataFrame:
    """Read one pinned file, downloading it once, and verify it either way."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"db_playerids-{snapshot.season}-{snapshot.commit[:12]}.csv"
    if path.is_file():
        payload = path.read_bytes()
    else:
        import requests

        with requests.Session() as session:
            session.mount("https://", NFLVERSE_RETRY.as_adapter())
            response = session.get(
                snapshot.url,
                timeout=60,
                headers={"User-Agent": "python-requests (pinned file download)"},
            )
            response.raise_for_status()
            payload = response.content
    digest = hashlib.sha256(payload).hexdigest()
    if digest != snapshot.sha256:
        raise SnapshotIntegrityError(
            f"the {snapshot.season} team snapshot does not match its pinned digest "
            f"({digest} != {snapshot.sha256})",
        )
    if not path.is_file():
        path.write_bytes(payload)
    return read_snapshot(payload)


def read_snapshot(payload: bytes) -> pl.DataFrame:
    """The columns this project reads; every other column is dropped at the door."""
    return pl.read_csv(
        io.BytesIO(payload),
        columns=list(_COLUMNS),
        infer_schema_length=0,
        null_values=["NA", ""],
    ).select(_COLUMNS)


def _rookies_by_slot(season: int, raw: pl.DataFrame, draft_picks: pl.DataFrame) -> pl.DataFrame:
    """``mfl_id -> gsis_id`` for that spring's draftees, by the pick they were taken with.

    The August file has usually not received the rookies' GSIS ids yet. A draft slot belongs to
    one player and is known in April. Files number picks within the round, except 2020's, which
    numbers most of them through the draft; both spellings are read from a file that has any
    pick no single round could contain.
    """
    listed = raw.filter(pl.col("draft_year") == str(season)).select(
        "mfl_id",
        pl.col("draft_round").cast(pl.Float64, strict=False).cast(pl.Int64),
        pl.col("draft_pick").cast(pl.Float64, strict=False).cast(pl.Int64),
    )
    drafted = draft_picks.filter(pl.col("draft_year") == season).select(
        pl.col("draft_round").cast(pl.Int64),
        pl.col("draft_overall").cast(pl.Int64).alias("_overall"),
        pl.col("draft_overall").rank("ordinal").over("draft_round").cast(pl.Int64).alias("_inside"),
        pl.col("gsis_id").alias("_drafted"),
    )
    beyond_any_round = (pl.col("draft_round") >= 3) & (pl.col("draft_pick") > 50)
    through_the_draft = not listed.filter(beyond_any_round).is_empty()
    picks = pl.concat(
        [
            drafted.select("draft_round", pl.col(name).alias("draft_pick"), "_drafted")
            for name in (("_overall", "_inside") if through_the_draft else ("_inside",))
        ],
    ).unique()
    return (
        listed.drop_nulls()
        .unique(["draft_round", "draft_pick"], keep="none")
        .join(picks, on=["draft_round", "draft_pick"], validate="1:1")
        .drop_nulls()
        .select("mfl_id", "_drafted")
        .unique("mfl_id", keep="none")
    )


def anchor_team_frame(
    season: int,
    raw: Mapping[int, pl.DataFrame],
    draft_picks: pl.DataFrame,
) -> pl.DataFrame | None:
    """``gsis_id, anchor_team, anchor_position`` for one season, or ``None`` when unpinned.

    A row's GSIS id comes from its draft slot, else from the row, else from the same
    ``mfl_id`` in an **earlier** snapshot. Never from a later one: an id that only turns up
    next year says the player was still around next year, and "has a team here" would then
    tell the model who lasted. An id two rows claim is dropped rather than guessed
    (AGENTS.md section 6).
    """
    if season not in raw:
        return None
    known = pl.when(pl.col("gsis_id").str.contains(_GSIS_ID)).then(pl.col("gsis_id"))
    bridge = (
        pl.concat(
            [raw[key].select("mfl_id", known.alias("_bridged")) for key in raw if key <= season],
        )
        .drop_nulls()
        .unique()
        .unique("mfl_id", keep="none")
    )
    return (
        raw[season]
        .filter(pl.col("position").is_in(_POSITIONS))
        .join(_rookies_by_slot(season, raw[season], draft_picks), on="mfl_id", how="left")
        .join(bridge, on="mfl_id", how="left")
        .with_columns(pl.coalesce("_drafted", known, "_bridged").alias("gsis_id"))
        .drop_nulls(["gsis_id", "team"])
        .unique("gsis_id", keep="none")
        .select(
            "gsis_id",
            normalize_team("team").alias("anchor_team"),
            pl.col("position").alias("anchor_position"),
        )
        .sort("gsis_id")
    )


def load_raw_snapshots(
    registry: Mapping[int, AnchorTeamSnapshot],
    anchors: Mapping[int, SeasonAnchor],
    cache_dir: Path,
    seasons: Sequence[int] | None = None,
) -> dict[int, pl.DataFrame]:
    """Fetch every pinned season that has an anchor to check it against."""
    wanted = sorted(set(registry) & set(anchors if seasons is None else seasons))
    raw: dict[int, pl.DataFrame] = {}
    for season in wanted:
        registry[season].assert_before(anchors[season])
        raw[season] = fetch_snapshot(registry[season], cache_dir)
    return raw
