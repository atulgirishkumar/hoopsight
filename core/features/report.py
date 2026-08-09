"""Game recap / coach's notes (ROADMAP.md F2) — an LLM pass over the full
game's JSON. Waits on `play_by_play` (needs `stages/possession.py`, Phase 3)
for anything beyond a bare box score.
"""

from __future__ import annotations

REQUIRES = ("box_score",)
PRODUCES = ("report",)


def run(ctx) -> None:
    raise NotImplementedError("play_by_play not built yet — see ROADMAP.md Phase 3-4")
