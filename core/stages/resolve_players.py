"""Resolve a persistent track_id to a jersey number / player identity.

Not built. docs/hoopsight_model_readme.md's own eval numbers (E-BARD,
`action_recognition/metrics/run_output.txt`) show even the best jersey-OCR
model gets the correct player only ~12-36% of the time in broadcast footage —
small, blurry, often-occluded numbers. `stages/teams.py` (team-level, ~78-91%
reliable) is the ceiling for now; this stage is the deliberately-deferred
per-player identity layer, not a missing afterthought.
"""

from __future__ import annotations

REQUIRES = ("tracks",)
PRODUCES = ("identities",)


def run(ctx) -> None:
    raise NotImplementedError("jersey-number/identity resolution not built yet — see docs/hoopsight_model_readme.md")
