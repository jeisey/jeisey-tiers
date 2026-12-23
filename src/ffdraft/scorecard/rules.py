"""What a "right call" is, and every constant the Scorecard is graded with (ADR-118).

**The measure** (``right_calls_v1``). Take any two players at the same position. If the one we
ranked higher went on to score more fantasy points, that is a right call. The rate over every
such pair is the grade: 50% is a coin flip, 100% is a perfect order. Pairs whose players scored
the same are left out, and a pair we ranked level counts as half.

One measure for three models, because a reader compares them; each against the simple rule a
manager would otherwise use, on **the same players and the same pairs**, because 65% means
nothing alone:

=============  =================================  =============================  ==============
model          what is graded                     what happened                  simple rule
=============  =================================  =============================  ==============
``draft``      the draft board's fair rank        points, week 1 to week *w*     average draft
                                                                                 position
``ros``        the board after week *w*           points after week *w*, to now  points scored
                                                                                 through *w*
``start_sit``  the last projection before         points in that week's game     points per game
               kickoff in week *w*                                               so far
=============  =================================  =============================  ==============

**Which players.** The simple rule picks them — its top 24 QBs, 48 RBs, 60 WRs and 24 TEs, the
decision pool the weekly model was judged on (``DECISION_POOL_DEPTH``)
— so no model chooses its own exam, and pairs nobody would hesitate over do not pad the score.

**Missing a game.** A draft or rest-of-season ranking is about points produced, so a player who
did not play scored nothing and counts. A Start/Sit projection is of a game he plays in, so a
player who did not appear is not graded.

**Close or clear.** ``gap`` is our rate minus the simple rule's. Its interval re-draws the
players 1,000 times (a pair is weighted by how often both its players were drawn), because one
star's season sits in dozens of pairs and pairs are not independent evidence. When the interval
contains zero, or fewer than :data:`MIN_CALLS_FOR_VERDICT` pairs were graded, the verdict is
``too_close``.

Fixed before the tab existed and never tuned to a result. The Scorecard reports; it does not
select, tune or promote a model.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

__all__ = [
    "ALL_POSITIONS",
    "BOOTSTRAP_DRAWS",
    "BOOTSTRAP_INTERVAL",
    "BOOTSTRAP_SEED",
    "DRAFT_LEAGUE_PRESET",
    "MIN_CALLS_FOR_VERDICT",
    "MODELS",
    "POOL_DEPTH",
    "POSITIONS",
    "SCORECARD_RULE_VERSION",
    "YARDSTICKS",
    "verdict_for",
]

SCORECARD_RULE_VERSION = "right_calls_v1"

#: Published order: the season's order of decisions.
MODELS: tuple[str, ...] = ("draft", "ros", "start_sit")
POSITIONS: tuple[str, ...] = ("QB", "RB", "WR", "TE")
#: The published spelling of the pooled row. Its counts are the sums of the four positions'.
ALL_POSITIONS = "ALL"

#: The simple rule each model is compared with.
YARDSTICKS: Mapping[str, str] = MappingProxyType(
    {"draft": "adp", "ros": "season_points", "start_sit": "season_average"},
)

#: How many players per position are graded: the simple rule's top N.
POOL_DEPTH: Mapping[str, int] = MappingProxyType(
    {"QB": 24, "RB": 48, "WR": 60, "TE": 24},
)

#: The draft board graded. A within-position order barely moves with league size, and ADP is one
#: list, so one board is graded and the tab says so.
DRAFT_LEAGUE_PRESET = "redraft-12"

BOOTSTRAP_DRAWS = 1000
BOOTSTRAP_INTERVAL: tuple[float, float] = (0.025, 0.975)
BOOTSTRAP_SEED = 118

#: Below this many graded pairs a re-draw of the players says nothing: a handful of players can
#: only be drawn a handful of ways. A full pool of 24 is 276 pairs, so this holds back a
#: position with few players graded, never an ordinary week.
MIN_CALLS_FOR_VERDICT = 100


def verdict_for(low: float, high: float, calls: int) -> str:
    """``ahead`` or ``behind`` only when the whole interval is on one side of zero."""
    if calls < MIN_CALLS_FOR_VERDICT:
        return "too_close"
    if low > 0:
        return "ahead"
    if high < 0:
        return "behind"
    return "too_close"
