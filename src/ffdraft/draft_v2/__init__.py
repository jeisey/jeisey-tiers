"""The 2027 draft-model candidate, ``intrinsic-anchor-blend-v2`` (ADR-119).

What it adds to ``intrinsic-cb-hurdle-v1``, and nothing else:

* **who the player plays for at the draft anchor**, from Git-timestamped evidence
  (:mod:`ffdraft.draft_v2.anchor_teams`), and what that implies for his role
  (:mod:`ffdraft.draft_v2.features`);
* **a second, bagged direct-total model averaged with v1's hurdle architecture**, and a small
  depth-chart stage learned only from seasons that have a real anchor-time depth chart
  (:mod:`ffdraft.draft_v2.model`);
* **an evaluation that was frozen before 2026 outcomes were read**
  (:mod:`ffdraft.draft_v2.evaluate`).

No market input of any kind is read (ADR-002). v1 and its feature contract are unchanged.
"""
