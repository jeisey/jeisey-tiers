"""The committed card says what the committed reports say."""

from __future__ import annotations

import json
from pathlib import Path

from ffdraft.draft_v2.card import render_card
from ffdraft.draft_v2.evaluate import HOLDOUT_PROTOCOL
from ffdraft.draft_v2.features import feature_set_hash
from ffdraft.draft_v2.model import MODEL_VERSION

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "docs" / "experiments" / "draft-v2-2026-12-23"
ARTIFACT = ROOT / "models" / "shadow" / MODEL_VERSION


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_card_matches_the_committed_evidence() -> None:
    rendered = render_card(
        _read(ARTIFACT / "metadata.json"),
        _read(REPORTS / "development.json"),
        _read(REPORTS / "holdout-2026.json"),
    )
    committed = (ROOT / "models" / "cards" / f"{MODEL_VERSION}.md").read_text(encoding="utf-8")
    assert rendered == committed


def test_the_holdout_was_scored_under_the_committed_protocol() -> None:
    report = _read(REPORTS / "holdout-2026.json")
    assert report["protocol"]["version"] == HOLDOUT_PROTOCOL.version
    assert report["protocol"]["weeks_scored"] == HOLDOUT_PROTOCOL.last_week
    assert report["protocol"]["rules"] == list(HOLDOUT_PROTOCOL.rules())


def test_the_artifact_was_trained_on_this_feature_set_and_never_on_the_holdout() -> None:
    metadata = _read(ARTIFACT / "metadata.json")
    assert metadata["feature_set_hash"] == feature_set_hash()
    assert max(metadata["training_seasons"]) == HOLDOUT_PROTOCOL.last_training_season
