"""The intrinsic/market firewall, enforced by walking the import graph.

`AGENTS.md` section 1 states the core invariant: the intrinsic model estimates football
value without market or expert inputs, arbitrage may consume intrinsic outputs plus market
data, and information never flows the other way. `docs/ARCHITECTURE.md` 3.1 turns that into
a module layout.

A layout is only a convention until something checks it. The failure this catches is
invisible by inspection and catastrophic in effect: a model trained on ADP still produces
plausible tiers, and the arbitrage product silently becomes circular - it would be
measuring the market against itself. So this walks every module under the intrinsic
packages, parses its imports, and follows them transitively. A market import three levels
down fails exactly as loudly as a direct one.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
PACKAGE = SRC / "ffdraft"

#: Packages that produce intrinsic value. Nothing here may reach market data, directly or
#: through any chain of first-party imports.
INTRINSIC_PACKAGES = (
    "ffdraft.features",
    "ffdraft.labels",
    "ffdraft.modeling",
    "ffdraft.simulation",
    "ffdraft.tiers",
    "ffdraft.scoring",
)

#: Modules that *are* market data, or are built on it.
MARKET_MODULES = (
    "ffdraft.market",
    "ffdraft.sources.market",
    "ffdraft.arbitrage",
)

#: Current player status. Annotation only (ADR-043): it may not reach anything that
#: produces a number, which is every intrinsic package plus the arbitrage score.
STATUS_MODULES = ("ffdraft.status", "ffdraft.sources.sleeper")


def _module_name(path: Path) -> str:
    relative = path.relative_to(SRC).with_suffix("")
    parts = list(relative.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _first_party_imports(path: Path) -> set[str]:
    """Every ``ffdraft.*`` module this file imports, at module scope or inside a function.

    Function-local imports count. A deferred import is still an import, and moving one
    inside a function is exactly how a boundary violation would try to hide.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names if alias.name.startswith("ffdraft"))
        elif (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.level == 0
            and node.module.startswith("ffdraft")
        ):
            found.add(node.module)
            found.update(
                f"{node.module}.{alias.name}"
                for alias in node.names
                if (SRC / Path(*node.module.split("."), f"{alias.name}.py")).is_file()
            )
    return found


def _graph() -> dict[str, set[str]]:
    return {
        _module_name(path): _first_party_imports(path) for path in sorted(PACKAGE.rglob("*.py"))
    }


def _reachable(start: str, graph: dict[str, set[str]]) -> set[str]:
    seen: set[str] = set()
    queue = [start]
    while queue:
        current = queue.pop()
        for target in graph.get(current, set()):
            if target in seen:
                continue
            seen.add(target)
            queue.append(target)
    return seen


def _is_market(module: str) -> bool:
    return any(module == name or module.startswith(f"{name}.") for name in MARKET_MODULES)


def _modules_under(package: str, graph: Iterable[str]) -> list[str]:
    return sorted(name for name in graph if name == package or name.startswith(f"{package}."))


@pytest.fixture(scope="module")
def graph() -> dict[str, set[str]]:
    return _graph()


def test_the_graph_is_not_empty(graph):
    """A boundary test that silently walks nothing would pass forever."""
    assert len(graph) > 50
    assert "ffdraft.market.cohorts" in graph
    assert "ffdraft.arbitrage.baseline" in graph


@pytest.mark.parametrize("package", INTRINSIC_PACKAGES)
def test_no_intrinsic_module_can_reach_market_data(package, graph):
    """ADR-002/AGENTS.md 1: market data may never enter the intrinsic side."""
    offenders: list[str] = []
    for module in _modules_under(package, graph):
        for reached in sorted(_reachable(module, graph)):
            if _is_market(reached):
                offenders.append(f"{module} -> {reached}")
    assert not offenders, (
        "the intrinsic/market firewall is broken; information may flow intrinsic -> market "
        f"and never the reverse: {offenders}"
    )


def test_arbitrage_may_consume_intrinsic_outputs(graph):
    """The allowed direction is real, not merely permitted in prose.

    Asserting this keeps the test honest: a boundary test that only ever forbids could be
    satisfied by a market layer that touches nothing, which would mean the firewall is
    untested rather than intact.
    """
    reachable = _reachable("ffdraft.pipeline.market", graph)
    assert any(_is_market(module) for module in reachable)
    assert "ffdraft.arbitrage.build" in reachable


def test_the_market_package_is_not_reachable_from_the_production_model(graph):
    """`ProductionModel` serves the board; a market import there would poison inference."""
    for module in ("ffdraft.modeling.production", "ffdraft.modeling.features"):
        assert not any(_is_market(name) for name in _reachable(module, graph)), module


def test_the_intrinsic_current_build_stays_market_free(graph):
    """`build-current` writes the Tier board. It must not depend on a market source at all.

    This is what makes "a market failure cannot invalidate the intrinsic model" structural
    rather than a promise: the Tier build has no code path into market data to fail on.
    """
    reachable = _reachable("ffdraft.pipeline.current", graph)
    assert not any(_is_market(module) for module in reachable), sorted(
        module for module in reachable if _is_market(module)
    )


# --------------------------------------------------------------------------------------
# Status is annotation only (ADR-043)
# --------------------------------------------------------------------------------------


def _is_status(module: str) -> bool:
    return any(module == name or module.startswith(f"{name}.") for name in STATUS_MODULES)


@pytest.mark.parametrize("package", INTRINSIC_PACKAGES)
def test_no_intrinsic_module_can_reach_current_status(package, graph):
    """A current-state field has no development-era support and cannot enter a prediction."""
    offenders = [
        f"{module} -> {reached}"
        for module in _modules_under(package, graph)
        for reached in sorted(_reachable(module, graph))
        if _is_status(reached)
    ]
    assert not offenders, (
        f"current status is annotation only and may not reach a model: {offenders}"
    )


def test_the_arbitrage_score_cannot_reach_current_status(graph):
    """An injury badge must not be able to move an arbitrage score, structurally.

    `tests/integration/test_status_annotation_only.py` proves it behaviourally by mutating
    every status field and comparing bytes. This proves the same thing by construction:
    there is no code path from the arbitrage build to a status field to begin with.
    """
    for module in ("ffdraft.arbitrage.build", "ffdraft.pipeline.market", "ffdraft.market.current"):
        offenders = [name for name in _reachable(module, graph) if _is_status(name)]
        assert not offenders, f"{module} -> {offenders}"


# --------------------------------------------------------------------------------------
# ESPN ownership is crowd interest, never a model input (ADR-112)
# --------------------------------------------------------------------------------------

#: ESPN's roster and start percentages, their adapter and everything built on them.
OWNERSHIP_MODULES = ("ffdraft.ownership", "ffdraft.sources.espn")

#: Everything that produces a number a board prints: the intrinsic packages, the rest-of-season
#: and weekly models, the Opportunity Board and the arbitrage score.
VALUE_PACKAGES = (
    *INTRINSIC_PACKAGES,
    "ffdraft.ros",
    "ffdraft.weekly",
    "ffdraft.opportunity",
    "ffdraft.arbitrage",
    "ffdraft.signals",
)


def _is_ownership(module: str) -> bool:
    return any(module == name or module.startswith(f"{name}.") for name in OWNERSHIP_MODULES)


@pytest.mark.parametrize("package", VALUE_PACKAGES)
def test_no_value_producing_module_can_reach_espn_ownership(package, graph):
    """No feature, projection, replacement level, rank, tier or board value can read ESPN."""
    offenders = [
        f"{module} -> {reached}"
        for module in _modules_under(package, graph)
        for reached in sorted(_reachable(module, graph))
        if _is_ownership(reached)
    ]
    assert not offenders, f"ESPN ownership may not reach a value-producing module: {offenders}"


def test_the_in_season_build_does_reach_espn_ownership(graph):
    """The allowed direction is real: the orchestrator publishes it beside the boards."""
    assert any(_is_ownership(name) for name in _reachable("ffdraft.pipeline.ros", graph))


# --------------------------------------------------------------------------------------
# Recent form and breakout categories are descriptive and read by nothing (ADR-113)
# --------------------------------------------------------------------------------------

RECENT_MODULE = "ffdraft.signals.recent"

#: Market, ownership and transaction-behaviour code: none of it may decide a badge.
MARKET_PACKAGES = (
    "ffdraft.ownership",
    "ffdraft.sources.espn",
    "ffdraft.market",
    "ffdraft.behavior",
)


@pytest.mark.parametrize("package", VALUE_PACKAGES)
def test_no_value_producing_module_can_reach_recent_form(package, graph):
    """No feature, projection, rank, tier, board or pick reads a breakout category."""
    offenders = [
        f"{module} -> {RECENT_MODULE}"
        for module in _modules_under(package, graph)
        if module != RECENT_MODULE and RECENT_MODULE in _reachable(module, graph)
    ]
    assert not offenders, f"recent form may not reach a value-producing module: {offenders}"


def test_recent_form_reads_no_market_ownership_or_behaviour(graph):
    reached = _reachable(RECENT_MODULE, graph)
    offenders = [
        name
        for name in reached
        if any(name == p or name.startswith(f"{p}.") for p in MARKET_PACKAGES)
    ]
    assert not offenders, offenders


def test_the_in_season_build_does_reach_recent_form(graph):
    assert RECENT_MODULE in _reachable("ffdraft.pipeline.ros", graph)


# --------------------------------------------------------------------------------------
# Insights are downstream of everything and read by nothing (ADR-116)
# --------------------------------------------------------------------------------------

INSIGHTS_PACKAGE = "ffdraft.insights"


def _is_insights(name: str) -> bool:
    return name == INSIGHTS_PACKAGE or name.startswith(f"{INSIGHTS_PACKAGE}.")


@pytest.mark.parametrize("package", VALUE_PACKAGES)
def test_no_value_producing_module_can_reach_insights(package, graph):
    """No feature, projection, rank, tier, board, pick or decision tool reads a story."""
    offenders = [
        f"{module} -> {reached}"
        for module in _modules_under(package, graph)
        if not _is_insights(module)
        for reached in sorted(_reachable(module, graph))
        if _is_insights(reached)
    ]
    assert not offenders, f"Insights may not reach a value-producing module: {offenders}"


def test_insights_import_no_market_ownership_or_behaviour_code(graph):
    """Insights reads published records (ESPN, adds) as data, never the capture code."""
    offenders = sorted(
        name
        for module in _modules_under(INSIGHTS_PACKAGE, graph)
        for name in _reachable(module, graph)
        if any(name == p or name.startswith(f"{p}.") for p in MARKET_PACKAGES)
    )
    assert not offenders, offenders


def test_the_validator_does_not_import_the_story_builder(graph):
    """insight_checks re-derives independently; importing the builder would make it circular."""
    reached = _reachable("ffdraft.artifacts.insight_checks", graph)
    assert not any(_is_insights(name) for name in reached), sorted(reached)


def test_the_in_season_build_does_reach_insights(graph):
    assert any(_is_insights(name) for name in _reachable("ffdraft.pipeline.ros", graph))


# --------------------------------------------------------------------------------------
# The Scorecard grades the models and is read by none of them (ADR-118)
# --------------------------------------------------------------------------------------

SCORECARD_MODULES = ("ffdraft.scorecard", "ffdraft.pipeline.scorecard")


def _is_scorecard(name: str) -> bool:
    return any(name == module or name.startswith(f"{module}.") for module in SCORECARD_MODULES)


@pytest.mark.parametrize("package", (*VALUE_PACKAGES, "ffdraft.insights", "ffdraft.pipeline.ros"))
def test_nothing_that_ranks_a_player_can_reach_the_scorecard(package, graph):
    """A grade that fed back into a model would be tuning on the season being graded."""
    offenders = [
        f"{module} -> {reached}"
        for module in _modules_under(package, graph)
        for reached in sorted(_reachable(module, graph))
        if _is_scorecard(reached)
    ]
    assert not offenders, f"the Scorecard may not reach a model or a board: {offenders}"


def test_the_grader_imports_no_market_code(graph):
    """It reads ADP as a published record, so the grader itself stays off the market side."""
    offenders = sorted(
        name
        for module in _modules_under("ffdraft.scorecard", graph)
        for name in _reachable(module, graph)
        if _is_market(name)
    )
    assert not offenders, offenders


def test_the_scorecard_validator_does_not_import_the_grader(graph):
    reached = _reachable("ffdraft.artifacts.scorecard_checks", graph)
    assert not any(_is_scorecard(name) for name in reached), sorted(reached)
