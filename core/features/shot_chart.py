"""Shot chart: (x, y) court position + made/missed per attempt (ROADMAP.md A3).

Not built — needs `stages/positions.py` (court-projected player/ball
coordinates), which needs the homography `stages/court.py` doesn't have yet
(Phase 2).
"""

from __future__ import annotations

REQUIRES = ("events", "positions")
PRODUCES = ("shot_chart",)


def run(ctx) -> None:
    raise NotImplementedError("no court homography yet — see ROADMAP.md Phase 2")
