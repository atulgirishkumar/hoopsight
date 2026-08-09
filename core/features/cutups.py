"""Per-event cutups + index JSON (ROADMAP.md E1 — "already 90% there").

`stages/describe.py` already cuts one subclip per candidate event into
`media/clips/event_<i>.mp4` so a made/missed call can be eyeballed. This
feature is just the index over those clips a consumer would actually want:
which file, which time range, what happened.
"""

from __future__ import annotations

REQUIRES = ("events",)
PRODUCES = ("cutups",)


def run(ctx) -> None:
    events = ctx.load("events")

    cutups = [
        {
            "clip": f"media/clips/event_{i}.mp4",
            "start_sec": event["start_sec"],
            "end_sec": event["end_sec"],
            "shooter_track_id": event["shooter_track_id"],
            "result": event["result"],
        }
        for i, event in enumerate(events)
    ]
    ctx.save("cutups", cutups)
