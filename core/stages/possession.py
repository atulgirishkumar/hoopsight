"""Possession segmentation: who has the ball, and when it flips.

Not built — ROADMAP.md calls this the keystone stage ("B1"): A4-A6, B2-B5,
C4, E2, and F1 all hang off it, converting a shot counter into an analytics
product (Phase 3). Needs ball track + player proximity over time, which
`stages/detect_track.py` already produces; this is genuinely new logic on
top of it, not a port of anything in the POC.
"""

from __future__ import annotations

REQUIRES = ("tracks",)
PRODUCES = ("possessions",)


def run(ctx) -> None:
    raise NotImplementedError("possession segmentation not built yet — see ROADMAP.md Phase 3 (B1)")
