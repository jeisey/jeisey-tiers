"""The Scorecard (ADR-118): how often each served model's ranking turned out right.

Strictly downstream. It reads what the models already said and what then happened; no model,
board, feature or simulation imports it, and ``tests/contract/test_architecture_boundary.py``
asserts that. Its numbers are never used to select, tune or promote a model.
"""

from ffdraft.scorecard.grade import GradeResult, grade_exams
from ffdraft.scorecard.rules import SCORECARD_RULE_VERSION

__all__ = ["SCORECARD_RULE_VERSION", "GradeResult", "grade_exams"]
