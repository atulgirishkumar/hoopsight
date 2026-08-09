# core/features/box_score.py
"""Cheap arithmetic over `events` + `teams`: attempts and makes per team.

Ported from the POC's `7_make_stats.py`. This is the whole of A1 on
ROADMAP.md's box-score table today (attempts/makes only) — 2PT/3PT split,
rebounds, assists etc. wait on court homography and possession (Phases 2-3).
"""

from __future__ import annotations

REQUIRES = ("events", "teams")
PRODUCES = ("box_score",)


def run(ctx) -> None:
    events = ctx.load("events")
    teams = ctx.load("teams")

    box_score = {
        "team_A": {"attempts": 0, "makes": 0},
        "team_B": {"attempts": 0, "makes": 0},
        "unassigned": {"attempts": 0, "makes": 0},
    }

    for event in events:
        track_id = event["shooter_track_id"]
        team = teams.get(str(track_id), "unassigned") if track_id is not None else "unassigned"
        box_score[team]["attempts"] += 1
        if event["result"] == "made":
            box_score[team]["makes"] += 1

    ctx.save("box_score", box_score)
    ctx.log.info(str(box_score))
