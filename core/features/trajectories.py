"""Per-event trajectory plots (already working in the POC per ROADMAP.md's
opening line, but as an ad hoc script, not behind this contract). Needs
`stages/positions.py`'s court-projected coordinates to plot in real court
space rather than raw pixels.
"""

from __future__ import annotations

REQUIRES = ("positions",)
PRODUCES = ("trajectories",)


def run(ctx) -> None:
    raise NotImplementedError("not ported behind the stage contract yet — see ROADMAP.md Phase 2")
