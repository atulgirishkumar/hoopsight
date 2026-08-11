# core/stages/events.py
"""Flag candidate shot attempts: plain arithmetic over where the ball, hoop,
and players are across time — no model call in this stage. A window counts
as a candidate shot only if the ball lingers near the hoop for several frames
*and* crosses from above rim level to below it (the motion that separates a
real shot from a rebound, a pass under the basket, or a single noisy
detection). The shooter is guessed as whoever held the ball just before it
reached the hoop, not whoever is standing under the rim when it arrives
(usually a defender or rebounder, not the shooter).

Ported from the POC's `5_find_shots.py`.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from core.util import bbox_center, bbox_width, distance

REQUIRES = ("detections", "court")
PRODUCES = ("candidate_events",)

GAP_TOLERANCE_SEC = 2.0  # merge "near hoop" moments closer together than this
PAD_SEC = 1.5  # extra context before/after each window, for the VLM to see the whole shot
MAX_HOOP_GAP_FRAMES = 5  # if the hoop isn't detected in the ball's frame, look this far
SHOOTER_LOOKBACK_SEC = 1.2  # the shooter held the ball shortly BEFORE it reached the hoop
MIN_NEAR_FRAMES = 4  # a shot lingers near the rim; noise blips for 1-3 frames
REQUIRE_DESCENT = True  # ball must cross from above rim level to below it


def run(ctx) -> None:
    detections = ctx.load("detections")
    court = ctx.load("court")

    balls_by_frame: dict[int, dict] = {}
    hoops_by_frame: dict[int, list[dict]] = defaultdict(list)
    players_by_frame: dict[int, list[dict]] = defaultdict(list)

    for d in detections.to_dict("records"):
        x, y = bbox_center(d["bbox"])
        if d["class_name"] == "basketball":
            prev = balls_by_frame.get(d["frame"])
            if prev is None or d["confidence"] > prev["confidence"]:
                balls_by_frame[d["frame"]] = {"time_sec": d["time_sec"], "x": x, "y": y, "confidence": d["confidence"]}
        elif d["class_name"] == "hoop" and d["confidence"] >= court["min_hoop_conf"]:
            hoops_by_frame[d["frame"]].append({"x": x, "y": y, "w": bbox_width(d["bbox"])})
        elif d["class_name"] == "player":  # referees excluded — they never shoot
            players_by_frame[d["frame"]].append({"track_id": d["track_id"], "x": x, "y": y})

    hoop_frames = sorted(hoops_by_frame)
    fps = _estimate_fps(detections)

    def nearest_hoop(frame: int, x: float, y: float) -> dict | None:
        """Hoop nearest to (x, y) in this frame, or the closest frame within
        the gap tolerance — the camera pans, so the hoop has no fixed position."""
        for candidate in sorted(hoop_frames, key=lambda hf: abs(hf - frame)):
            if abs(candidate - frame) > MAX_HOOP_GAP_FRAMES:
                return None
            return min(hoops_by_frame[candidate], key=lambda h: distance(x, y, h["x"], h["y"]))
        return None

    near_frames = []
    for frame in sorted(balls_by_frame):
        ball = balls_by_frame[frame]
        hoop = nearest_hoop(frame, ball["x"], ball["y"])
        if hoop is None:
            continue
        threshold = max(court["min_near_px"], court["near_factor"] * hoop["w"])
        if distance(ball["x"], ball["y"], hoop["x"], hoop["y"]) <= threshold:
            near_frames.append({"frame": frame, "above_rim": ball["y"] < hoop["y"]})

    windows = _group_into_windows(near_frames, balls_by_frame)
    windows = [w for w in windows if len(w["near"]) >= MIN_NEAR_FRAMES and (not REQUIRE_DESCENT or _descends_through_rim(w))]

    def shooter_track(first_frame: int) -> int | None:
        """Majority vote of nearest-to-ball across the lookback window, starting
        strictly before the ball got near the hoop. `first_frame` itself is the
        contested-rim moment the lookback exists to look past — starting there
        (and stopping at the first frame with any data) made this almost always
        return whoever's boxing out under the rim, not the shooter."""
        lookback = int(SHOOTER_LOOKBACK_SEC * fps)
        votes = []
        for frame in range(first_frame - 1, max(-1, first_frame - 1 - lookback), -1):
            ball = balls_by_frame.get(frame)
            candidates = players_by_frame.get(frame, [])
            if ball is None or not candidates:
                continue
            nearest = min(candidates, key=lambda p: distance(p["x"], p["y"], ball["x"], ball["y"]))
            votes.append(nearest["track_id"])
        if not votes:
            return None
        return Counter(votes).most_common(1)[0][0]

    events = [
        {
            "start_sec": round(max(0, w["start_sec"] - PAD_SEC), 3),
            "end_sec": round(w["end_sec"] + PAD_SEC, 3),
            "shooter_track_id": shooter_track(w["first_frame"]),
        }
        for w in windows
    ]
    ctx.save("candidate_events", events)
    ctx.log.info(f"found {len(events)} candidate shot attempt(s)")


def _estimate_fps(detections) -> float:
    if detections.empty:
        return 30.0
    last = detections.loc[detections["time_sec"].idxmax()]
    return last["frame"] / last["time_sec"] if last["time_sec"] else 30.0


def _group_into_windows(near_frames: list[dict], balls_by_frame: dict[int, dict]) -> list[dict]:
    windows: list[dict] = []
    for near in near_frames:
        time_sec = balls_by_frame[near["frame"]]["time_sec"]
        if windows and time_sec - windows[-1]["end_sec"] <= GAP_TOLERANCE_SEC:
            windows[-1]["end_sec"] = time_sec
            windows[-1]["first_frame"] = min(windows[-1]["first_frame"], near["frame"])
            windows[-1]["near"].append(near)
        else:
            windows.append({"start_sec": time_sec, "end_sec": time_sec, "first_frame": near["frame"], "near": [near]})
    return windows


def _descends_through_rim(window: dict) -> bool:
    """True if the ball is above rim level and then below it, while near the hoop."""
    above = [i for i, n in enumerate(window["near"]) if n["above_rim"]]
    below = [i for i, n in enumerate(window["near"]) if not n["above_rim"]]
    return bool(above) and bool(below) and min(above) < max(below)
