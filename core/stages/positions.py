"""Project tracked pixel positions onto real court coordinates.

Not built — needs `stages/court.py` to grow from today's "ball near hoop"
threshold into an actual homography (ROADMAP.md Phase 2, the other keystone:
gates C2/C3 and D1/D2). `core/specs.py` already has each league's court
dimensions to project onto once this exists.
"""

from __future__ import annotations

REQUIRES = ("tracks", "court")
PRODUCES = ("positions",)


def run(ctx) -> None:
    raise NotImplementedError("no court homography yet — see ROADMAP.md Phase 2")
