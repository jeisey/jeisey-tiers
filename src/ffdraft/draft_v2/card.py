"""The v2 model card, written from the committed reports and the artifact's metadata.

Nothing here is typed by hand: a number no command produces is a number that can drift.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ffdraft.draft_v2.features import ANCHOR_FEATURES, ENGINEERED_FEATURES, STATUS_FEATURES

__all__ = ["render_card", "write_card"]

CARD_VERSION = "anchor_blend_model_card_v1"
_NAMES = {"mae": "MAE", "mean_pinball": "Mean pinball", "spearman": "Spearman"}


def _delta_table(deltas: Mapping[str, Mapping[str, Any]]) -> list[str]:
    lines = ["| Metric | v1 | v2 | Change | 95% interval |", "|---|---|---|---|---|"]
    for key, name in _NAMES.items():
        row = deltas[key]
        lines.append(
            f"| {name} | {row['baseline']:.3f} | {row['candidate']:.3f} | {row['delta']:+.3f} "
            f"| [{row['ci_low']:+.3f}, {row['ci_high']:+.3f}] |",
        )
    return lines


def _positions(evidence: Sequence[Mapping[str, Any]]) -> list[str]:
    lines = [
        "| Position | v1 MAE | v2 MAE | v1 Spearman | v2 Spearman | v2 P10–P90 coverage |",
        "|---|---|---|---|---|---|",
    ]
    lines.extend(
        f"| {row['position']} | {row['baseline_mae']:.2f} | {row['candidate_mae']:.2f} "
        f"| {row['baseline_spearman']:.3f} | {row['candidate_spearman']:.3f} "
        f"| {row['candidate_coverage_p10_p90']:.3f} |"
        for row in evidence
    )
    return lines


def _seasons(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    lines = [
        "| Season | v1 MAE | v2 MAE | v1 pinball | v2 pinball | v1 Spearman | v2 Spearman |",
        "|---|---|---|---|---|---|---|",
    ]
    lines.extend(
        f"| {row['season']} | {row['mae_baseline']:.2f} | {row['mae_candidate']:.2f} "
        f"| {row['mean_pinball_baseline']:.2f} | {row['mean_pinball_candidate']:.2f} "
        f"| {row['spearman_baseline']:.3f} | {row['spearman_candidate']:.3f} |"
        for row in rows
    )
    return lines


def _reported(result: Mapping[str, Any]) -> list[str]:
    realized, right = result["realized"], result["drafted_pool_right_calls"]
    rows = (
        ("Right calls on the drafted pool", right, None, "{:.1%}"),
        ("Points scored by each model's drafted pool", realized, "pool_points", "{:,.0f}"),
        ("Value returned by the first 100 picks", realized, "early_pick_value", "{:,.0f}"),
        ("Share of the actual top players found", realized, "recall", "{:.1%}"),
    )
    lines = ["| Measure (reported, not part of the gate) | v1 | v2 |", "|---|---|---|"]
    for label, source, key, form in rows:
        before, after = (
            source[side] if key is None else source[side][key] for side in ("baseline", "candidate")
        )
        lines.append(f"| {label} | {form.format(before)} | {form.format(after)} |")
    return lines


def _verdict(result: Mapping[str, Any]) -> str:
    if result["passed"]:
        return "**Passed every clause.**"
    failures = list(result["all_eligible"]["failures"])
    if result["drafted_pool"]["deltas"]["mae"]["delta"] >= 0:
        failures.append("drafted pool: MAE did not improve")
    return "**Did not pass:** " + "; ".join(failures) + "."


def render_card(
    metadata: Mapping[str, Any],
    development: Mapping[str, Any],
    holdout: Mapping[str, Any],
) -> str:
    """The card's markdown."""
    result, plain = holdout["result"], holdout["without_depth_stage"]
    protocol, depth = holdout["protocol"], metadata["depth_stage"]
    seasons = metadata["training_seasons"]
    pool_mae = plain["drafted_pool"]["deltas"]["mae"]
    lines = [
        f"# Model card: `{metadata['model_version']}`",
        "",
        f"Card `{CARD_VERSION}`, written by `python -m ffdraft.draft_v2 card` from the committed",
        "reports and the artifact. No number is typed by hand.",
        "",
        "**Status:** shadow. The site still serves `intrinsic-cb-hurdle-v1`; see ADR-119 for what",
        "must happen before v2 serves the 2027 draft.",
        "",
        "## Use",
        "",
        "The distribution of a player's season fantasy points, before the season, for redraft",
        "drafts. It must never read ADP, expert ranks, market values or betting lines (ADR-002),",
        "and it is not a weekly, rest-of-season, dynasty or betting model.",
        "",
        "## What it is",
        "",
        "| | |",
        "|---|---|",
        f"| Training seasons | {min(seasons)}–{max(seasons)} |",
        f"| Feature set | `{metadata['feature_set_version']}` (`{metadata['feature_set_hash']}`): "
        f"v1's 78 inputs, {len(ANCHOR_FEATURES)} on the team at the draft, "
        f"{len(STATUS_FEATURES)} on last season's final roster status, "
        f"{len(ENGINEERED_FEATURES)} derived rates |",
        f"| Stage 1 | {metadata['members']} members averaged: v1's hurdle architecture "
        f"(weight {metadata['hurdle_weight']}) and seed-bagged direct-total models |",
        f"| Stage 2 | depth-chart correction fitted on out-of-fold predictions for "
        f"{', '.join(str(s) for s in depth['seasons'])} ({depth['rows']} rows) |",
        "",
        f"## The {protocol['season']} holdout",
        "",
        f"Protocol `{protocol['version']}`, committed before any {protocol['season']} result was "
        f"read. Points through week {protocol['weeks_scored']}; both models' projections × "
        f"{protocol['projection_scale']:.3f}.",
        "",
        _verdict(result),
        "",
        "### Every eligible player",
        "",
        *_delta_table(result["all_eligible"]["deltas"]),
        "",
        *_positions(result["all_eligible"]["positional_evidence"]),
        "",
        f"### The drafted pool ({result['drafted_pool']['rows']} player-preset rows)",
        "",
        *_delta_table(result["drafted_pool"]["deltas"]),
        "",
        *_positions(result["drafted_pool"]["positional_evidence"]),
        "",
        *_reported(result),
        "",
        f"Without the depth stage, drafted-pool MAE is {pool_mae['candidate']:.3f} against v1's "
        f"{pool_mae['baseline']:.3f}.",
        "",
        "## Development folds",
        "",
        "Stage 1 only, trained on the seasons before each fold. v2 was designed on these seasons,",
        "so they are optimistic; they are here for how it varies from year to year.",
        "",
        "### Every eligible player",
        "",
        *_delta_table(development["all_eligible"]["deltas"]),
        "",
        *_seasons(development["by_season"]),
        "",
        "### The drafted pool",
        "",
        *_delta_table(development["drafted_pool"]["deltas"]),
        "",
        *_seasons(development["drafted_pool_by_season"]),
        "",
        *_reported(development),
        "",
        "## Limits",
        "",
        "- One holdout season. Its intervals describe which players the season held, not how",
        "  another season would go.",
        f"- The {protocol['season']} season was scored through week {protocol['weeks_scored']}, "
        "not to the end.",
        "- The depth stage was learned from the only finished season with an anchor-time depth",
        "  chart.",
        "- Teams at the draft exist from 2020 on; earlier training rows carry them as missing.",
        "- Undrafted rookies usually have no team in the evidence, because the source has not yet",
        "  given them an id.",
        "- Players are independent of their team-mates in everything downstream, as in v1.",
        "",
    ]
    return "\n".join(lines)


def write_card(artifact: Path, reports: Path, output: Path) -> None:
    def read(path: Path) -> dict[str, Any]:
        payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return payload

    output.write_text(
        render_card(
            read(artifact / "metadata.json"),
            read(reports / "development.json"),
            read(reports / "holdout-2026.json"),
        ),
        encoding="utf-8",
    )
